# =============================================================================
# Part1_Panels_code.py
# Purpose : Locate the panels in Fig 2 and Fig 4 of Wong & Hussain, PLOS One
#           2020 (TRPM4 IHC), measure the scale bars to set the pixel size,
#           define one analysis region per panel that avoids labels and scale
#           bars, and write the QuPath scripts run in Part 2.
# Usage   : python3 Part1_Panels_code.py      (run from the repository root)
# Inputs  : images/TRPM4_Fig2.tif, images/TRPM4_Fig4.tif
# Outputs : Part1_Panels/Part1_Panels_regions.xlsx
#           Part1_Panels/Part1_Panels_overlay.svg / .png
#           Part1_Panels/Part1_Panels_prespecified.txt
#           Part1_Panels/Part1_Panels_log.txt, Part1_Panels_guardrails.txt
#           Part2_QuPath/Part2_QuPath_Fig2.groovy, Part2_QuPath_Fig4.groovy
# =============================================================================

import os
import sys
import datetime
import numpy as np
import pandas as pd
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon
from openpyxl.styles import Font

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT1 = os.path.join(ROOT, "Part1_Panels")
OUT2 = os.path.join(ROOT, "Part2_QuPath")
os.makedirs(OUT1, exist_ok=True)
os.makedirs(OUT2, exist_ok=True)

# ---------------------------------------------------------------- settings
FIGS = {
    "Fig2": dict(file="TRPM4_Fig2.tif", size=(2177, 1683), grid=(2, 2),
                 letters="ABCD", analyse="BCD", bar_um=50.0, bar_panels="BCD",
                 corner=(0.11, 0.11), bottom=0.93),
    "Fig4": dict(file="TRPM4_Fig4.tif", size=(2100, 2149), grid=(3, 4),
                 letters="ABCDEFGHIJKL", analyse="ABCDEFGHIJKL", bar_um=25.0,
                 bar_panels="ABCDEFGHIJKL", corner=(0.14, 0.14), bottom=0.86),
}
EDGE_PX = 8              # inset from the panel frame
WHITE_LEVEL = 235        # grey level counted as white gutter
GUTTER_FRAC = 0.97       # fraction of white pixels that marks a gutter line
DARK_LEVEL = 70          # grey level counted as scale-bar black
BAR_TOL_PX = 3           # panels must agree within this many pixels
ARROW_MARGIN_PX = 12     # margin around a green arrow left out of the analysis
TEXT_LEVEL = 40          # grey level of printed lines (tissue stays above it)
MIN_BAR_PX = 40          # shortest run accepted as a scale bar
TEXT_RUN_PX = 60         # straight run of printed black that marks a label or bar

# Manual scores printed on Fig 4 (frequency %, intensity); role of each panel
MANUAL = [
    ("Fig4", "A", "positive_control", np.nan, "Positive"),
    ("Fig4", "B", "negative_control", 0, "Negative"),
    ("Fig4", "C", "negative_control", 0, "Negative"),
    ("Fig4", "D", "test", 30, "Weak"),
    ("Fig4", "E", "test", 80, "Weak"),
    ("Fig4", "F", "test", 90, "Moderate"),
    ("Fig4", "G", "test", 90, "Moderate"),
    ("Fig4", "H", "test", 100, "Strong"),
    ("Fig4", "I", "test", 100, "Strong"),
    ("Fig4", "J", "test", 70, "Weak"),
    ("Fig4", "K", "test", 80, "Strong"),
    ("Fig4", "L", "test", 90, "Strong"),
    ("Fig2", "B", "positive_control", np.nan, "Positive"),
    ("Fig2", "C", "positive_reference", np.nan, "High"),
    ("Fig2", "D", "positive_reference", np.nan, "High"),
]
MANUAL_NOTE = ("Fig 4J is labelled 70% in the figure; the Results text of the "
               "paper gives 50% for the fibroadenoma. The figure label is used.")

# QuPath detection settings written into the Part 2 scripts
# Nuclei are detected on haematoxylin OD. Optical density sum also picked up
# DAB-stained membranes as nuclei in the strongly stained panels.
# Stain vectors start from the QuPath defaults and are then estimated in each
# figure on its positive-control panel (QuPath estimateStains: min OD 0.05,
# max OD 1.0, 1% extremes ignored). The background stays at 255 255 255; the
# brightest pixels of that panel are checked to be near white.
STAIN_PANEL = {"Fig2": "Fig2B", "Fig4": "Fig4A"}
QP = dict(
    stains='{"Name" : "H-DAB default", "Stain 1" : "Hematoxylin", '
           '"Values 1" : "0.65111 0.70119 0.29049", "Stain 2" : "DAB", '
           '"Values 2" : "0.26917 0.56824 0.77759", "Background" : " 255 255 255"}',
    params='{"detectionImageBrightfield": "Hematoxylin OD", '
           '"requestedPixelSizeMicrons": 0.6, "backgroundRadiusMicrons": 8.0, '
           '"backgroundByReconstruction": true, "medianRadiusMicrons": 0.0, '
           '"sigmaMicrons": 1.5, "minAreaMicrons": 10.0, "maxAreaMicrons": 400.0, '
           '"threshold": 0.1, "maxBackground": 2.0, "watershedPostProcess": true, '
           '"excludeDAB": false, "cellExpansionMicrons": 5.0, "includeNuclei": true, '
           '"smoothBoundaries": true, "makeMeasurements": true, '
           '"thresholdCompartment": "Cell: DAB OD mean", "thresholdPositive1": 0.2, '
           '"thresholdPositive2": 0.4, "thresholdPositive3": 0.6, '
           '"singleThreshold": false}',
    min_cells=30,
)

# ---------------------------------------------------------------- logging
LOG = open(os.path.join(OUT1, "Part1_Panels_log.txt"), "w", encoding="utf-8")
LEDGER = []


def log(msg=""):
    print(msg)
    LOG.write(msg + "\n")
    LOG.flush()


def guard(code, status, msg):
    LEDGER.append((code, status, msg))
    log(f"[{status}] {code}: {msg}")


def write_ledger():
    with open(os.path.join(OUT1, "Part1_Panels_guardrails.txt"), "w",
              encoding="utf-8") as fh:
        fh.write("code\tstatus\tmessage\n")
        for c, s, m in LEDGER:
            fh.write(f"{c}\t{s}\t{m}\n")
        n = {k: sum(1 for x in LEDGER if x[1] == k) for k in ("PASS", "WARN", "FAIL")}
        fh.write(f"# {n['PASS']} PASS / {n['WARN']} WARN / {n['FAIL']} FAIL\n")
    return n


def stop_if_failed():
    if any(s == "FAIL" for _, s, _ in LEDGER):
        n = write_ledger()
        log(f"Stopped after FAIL ({n['FAIL']}). See Part1_Panels_guardrails.txt")
        LOG.close()
        sys.exit(1)


def windows_path(p):
    p = os.path.abspath(p).replace("\\", "/")
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        return p[5].upper() + ":" + p[6:]
    return p


log(f"Part1_Panels_code.py  {datetime.datetime.now():%Y-%m-%d %H:%M}")
log(f"Root: {ROOT}")
log(f"Windows root used in the QuPath scripts: {windows_path(ROOT)}")

# ---------------------------------------------------------------- helpers


def runs(mask):
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def max_dark_run(row, level):
    best = cur = 0
    for v in row < level:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def panel_boxes(grey, ncol, nrow):
    white = grey > WHITE_LEVEL
    cgut = [r for r in runs(white.mean(0) > GUTTER_FRAC)
            if 0 < r[0] and r[1] < grey.shape[1] - 1]
    rgut = [r for r in runs(white.mean(1) > GUTTER_FRAC)
            if 0 < r[0] and r[1] < grey.shape[0] - 1]
    if len(cgut) != ncol - 1 or len(rgut) != nrow - 1:
        return None, cgut, rgut
    xs = [0] + [v for g in cgut for v in (g[0] - 1, g[1] + 1)] + [grey.shape[1] - 1]
    ys = [0] + [v for g in rgut for v in (g[0] - 1, g[1] + 1)] + [grey.shape[0] - 1]
    cols = list(zip(xs[0::2], xs[1::2]))
    rows = list(zip(ys[0::2], ys[1::2]))
    return [(c0, r0, c1, r1) for r0, r1 in rows for c0, c1 in cols], cgut, rgut


def scale_bar_px(grey, box):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    reg = grey[y0 + int(0.80 * h): y1 - EDGE_PX, x0 + EDGE_PX: x0 + int(0.30 * w)]
    lens = np.array([max_dark_run(r, DARK_LEVEL) for r in reg])
    cand = [v for v in np.unique(lens) if v >= MIN_BAR_PX]
    if not cand:
        return np.nan, 0
    # the bar is the length shared by the most rows (its thickness)
    counts = [(int((np.abs(lens - v) <= 2).sum()), v) for v in cand]
    thick, v = max(counts)
    return float(np.median(lens[np.abs(lens - v) <= 2])), thick


def region_polygon(box, corner, bottom):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cw, ch = corner[0] * w, corner[1] * h
    yb = y0 + bottom * h
    return [(x0 + cw, y0 + EDGE_PX), (x1 - EDGE_PX, y0 + EDGE_PX),
            (x1 - EDGE_PX, yb), (x0 + EDGE_PX, yb),
            (x0 + EDGE_PX, y0 + ch), (x0 + cw, y0 + ch)]


def polygon_mask(poly, shape):
    from matplotlib.path import Path
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    pts = np.c_[xx.ravel() + 0.5, yy.ravel() + 0.5]
    return Path(poly).contains_points(pts).reshape(shape)


def longest_text_run(grey, poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
    sub = grey[y0:y1, x0:x1]
    mask = polygon_mask([(x - x0, y - y0) for x, y in poly], sub.shape)
    sub = np.where(mask, sub, 255)
    return max(max_dark_run(r, TEXT_LEVEL) for r in sub)


# ---------------------------------------------------------------- panels
images, region_rows, bar_rows = {}, [], []
for tag, cfg in FIGS.items():
    path = os.path.join(ROOT, "images", cfg["file"])
    if not os.path.exists(path):
        guard("GR-P1-01", "FAIL", f"{cfg['file']} not found in images/")
        continue
    rgb = np.asarray(Image.open(path).convert("RGB"))
    grey = np.asarray(Image.open(path).convert("L")).astype(int)
    images[tag] = rgb
    h, w = grey.shape
    if (w, h) != cfg["size"]:
        guard("GR-P1-01", "FAIL", f"{tag} is {w} x {h}; expected "
              f"{cfg['size'][0]} x {cfg['size'][1]} (the published figure)")
        continue
    guard("GR-P1-01", "PASS", f"{tag} loaded, {w} x {h} px")

    boxes, cgut, rgut = panel_boxes(grey, *cfg["grid"])
    if boxes is None:
        guard("GR-P1-02", "FAIL", f"{tag}: found {len(cgut)} column and "
              f"{len(rgut)} row gutters; expected {cfg['grid'][0] - 1} and "
              f"{cfg['grid'][1] - 1}")
        continue
    guard("GR-P1-02", "PASS", f"{tag}: {len(boxes)} panels found "
          f"({cfg['grid'][0]} columns x {cfg['grid'][1]} rows)")

    for letter, box in zip(cfg["letters"], boxes):
        if letter in cfg["bar_panels"]:
            L, thick = scale_bar_px(grey, box)
            bar_rows.append(dict(figure=tag, panel=letter, bar_px=L,
                                 bar_thickness_rows=thick))
        if letter in cfg["analyse"]:
            poly = region_polygon(box, cfg["corner"], cfg["bottom"])
            region_rows.append(dict(figure=tag, panel=letter, name=f"{tag}{letter}",
                                    box=box, polygon=poly))
stop_if_failed()

# ---------------------------------------------------------------- pixel size
bars = pd.DataFrame(bar_rows)
pixel_um = {}
for tag, cfg in FIGS.items():
    b = bars[(bars.figure == tag) & (bars.bar_thickness_rows >= 4)]
    if b.empty:
        guard("GR-P1-03", "FAIL", f"{tag}: no scale bar found")
        continue
    med = float(np.median(b.bar_px))
    agree = b[(b.bar_px - med).abs() <= BAR_TOL_PX]
    frac = len(agree) / len(bars[bars.figure == tag])
    pixel_um[tag] = cfg["bar_um"] / float(agree.bar_px.mean())
    sel = bars.figure == tag
    bars.loc[sel, "used"] = ((bars.loc[sel, "bar_px"] - med).abs() <= BAR_TOL_PX) & \
        (bars.loc[sel, "bar_thickness_rows"] >= 4)
    status = "PASS" if frac >= 0.75 else "WARN"
    guard("GR-P1-03", status, f"{tag}: scale bar {agree.bar_px.mean():.1f} px = "
          f"{cfg['bar_um']:.0f} um in {len(agree)} of "
          f"{len(bars[bars.figure == tag])} panels; pixel size "
          f"{pixel_um[tag]:.4f} \u00b5m")
stop_if_failed()

# ---------------------------------------------------------------- regions
for r in region_rows:
    grey = np.asarray(Image.fromarray(images[r["figure"]]).convert("L")).astype(int)
    r["longest_dark_run_px"] = longest_text_run(grey, r["polygon"])
    xs = [p[0] for p in r["polygon"]]
    ys = [p[1] for p in r["polygon"]]
    r["area_px"] = 0.5 * abs(sum(xs[i] * ys[i - 1] - xs[i - 1] * ys[i]
                                 for i in range(len(xs))))
    r["area_um2"] = r["area_px"] * pixel_um[r["figure"]] ** 2
bad = [r["name"] for r in region_rows if r["longest_dark_run_px"] >= TEXT_RUN_PX]
if bad:
    guard("GR-P1-04", "FAIL", "regions overlap a label, scale bar or frame "
          f"(straight dark run >= {TEXT_RUN_PX} px): {', '.join(bad)}")
else:
    longest = max(r["longest_dark_run_px"] for r in region_rows)
    guard("GR-P1-04", "PASS", f"{len(region_rows)} regions clear of labels, "
          f"scale bars and frames (longest dark run {longest} px)")

# Planted check: a region that includes the Fig 4A label must be caught
box = next(r["box"] for r in region_rows if r["name"] == "Fig4A")
grey4 = np.asarray(Image.fromarray(images["Fig4"]).convert("L")).astype(int)
planted = region_polygon(box, (0.0, 0.0), 0.99)
pl_run = longest_text_run(grey4, planted)
status = "PASS" if pl_run >= TEXT_RUN_PX else "FAIL"
guard("GR-P1-05", status, f"planted check: a full-panel region on Fig4A gives a "
      f"dark run of {pl_run} px and is {'caught' if pl_run >= TEXT_RUN_PX else 'missed'}")
stop_if_failed()

# ---------------------------------------------------------------- green arrows
from scipy import ndimage
excl_rows = []
for r in region_rows:
    rgb = images[r["figure"]].astype(int)
    x0, y0, x1, y1 = r["box"]
    sub = rgb[y0:y1, x0:x1]
    green = (sub[..., 1] - np.maximum(sub[..., 0], sub[..., 2]) > 50) & (sub[..., 1] > 80)
    lab, nlab = ndimage.label(green)
    for sl in ndimage.find_objects(lab):
        if sl is None:
            continue
        ys_, xs_ = sl
        if (ys_.stop - ys_.start) * (xs_.stop - xs_.start) < 50:
            continue
        excl_rows.append(dict(name=r["name"], reason="green arrow",
                              x0=x0 + xs_.start - ARROW_MARGIN_PX,
                              y0=y0 + ys_.start - ARROW_MARGIN_PX,
                              x1=x0 + xs_.stop + ARROW_MARGIN_PX,
                              y1=y0 + ys_.stop + ARROW_MARGIN_PX))
excl_df = pd.DataFrame(excl_rows, columns=["name", "reason", "x0", "y0", "x1", "y1"])
guard("GR-P1-07", "PASS", f"{len(excl_df)} green arrow area(s) inside regions "
      f"({', '.join(excl_df.name) if len(excl_df) else 'none'}); cells there are "
      "left out in Part 3")

# ---------------------------------------------------------------- overlay figure
fig, axes = plt.subplots(1, 2, figsize=(14, 8), constrained_layout=True)
for ax, tag in zip(axes, ["Fig2", "Fig4"]):
    ax.imshow(images[tag])
    for r in region_rows:
        if r["figure"] != tag:
            continue
        ax.add_patch(MplPolygon(r["polygon"], closed=True, fill=False,
                                edgecolor="black", linewidth=1.6))
        cx = np.mean([p[0] for p in r["polygon"]])
        cy = np.mean([p[1] for p in r["polygon"]])
        ax.text(cx, cy, r["name"], color="black", fontsize=9, ha="center",
                va="center", fontweight="bold",
                bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=1))
    for _, e in excl_df[excl_df.name.str.startswith(tag)].iterrows():
        ax.add_patch(MplPolygon([(e.x0, e.y0), (e.x1, e.y0), (e.x1, e.y1), (e.x0, e.y1)],
                                closed=True, fill=False, edgecolor="#777777",
                                linewidth=1.4, linestyle="--"))
    ax.set_title(f"{tag}: analysis regions (pixel size {pixel_um[tag]:.3f} \u00b5m)",
                 fontsize=10)
    ax.axis("off")
for ext in ("svg", "png"):
    fig.savefig(os.path.join(OUT1, f"Part1_Panels_overlay.{ext}"), dpi=200)
plt.close(fig)
log("Overlay figure written: Part1_Panels_overlay.svg / .png "
    "(black = analysis region, grey dashed = left out)")

# ---------------------------------------------------------------- tables
reg_df = pd.DataFrame([{
    "figure": r["figure"], "panel": r["panel"], "name": r["name"],
    "panel_x0": r["box"][0], "panel_y0": r["box"][1],
    "panel_x1": r["box"][2], "panel_y1": r["box"][3],
    "polygon_x": " ".join(f"{p[0]:.1f}" for p in r["polygon"]),
    "polygon_y": " ".join(f"{p[1]:.1f}" for p in r["polygon"]),
    "area_px": round(r["area_px"], 1), "area_um2": round(r["area_um2"], 1),
    "pixel_um": round(pixel_um[r["figure"]], 5),
    "longest_dark_run_px": r["longest_dark_run_px"]} for r in region_rows])
man_df = pd.DataFrame(MANUAL, columns=["figure", "panel", "role",
                                       "manual_frequency_pct", "manual_intensity"])
man_df["name"] = man_df.figure + man_df.panel
pix_df = pd.DataFrame([{"figure": k, "pixel_um": round(v, 5),
                        "scale_bar_um": FIGS[k]["bar_um"]} for k, v in pixel_um.items()])
settings_df = pd.DataFrame([{"setting": "stain_vectors", "value": QP["stains"]},
                            {"setting": "positive_cell_detection", "value": QP["params"]},
                            {"setting": "manual_note", "value": MANUAL_NOTE}])
with pd.ExcelWriter(os.path.join(OUT1, "Part1_Panels_regions.xlsx"),
                    engine="openpyxl") as xw:
    for name, df in [("Regions", reg_df), ("Manual_scores", man_df),
                     ("Exclusions", excl_df),
                     ("Scale_bars", bars), ("Pixel_size", pix_df),
                     ("QuPath_settings", settings_df)]:
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True)
log("Table written: Part1_Panels_regions.xlsx")

# ---------------------------------------------------------------- pre-specified readings
with open(os.path.join(OUT1, "Part1_Panels_prespecified.txt"), "w",
          encoding="utf-8") as fh:
    fh.write(f"Written {datetime.datetime.now():%Y-%m-%d %H:%M}, before QuPath was run.\n\n")
    fh.write("Settings fixed before analysis\n")
    fh.write("- Stain vectors estimated by QuPath on the positive-control panel of each "
             "figure (Fig2B, Fig4A), starting from the H-DAB defaults; background "
             "255 255 255.\n")
    fh.write("- Positive cell detection as in Part1_Panels_regions.xlsx "
             "(score compartment Cell: DAB OD mean).\n")
    fh.write("- Positivity threshold = 99th percentile of Cell: DAB OD mean over "
             "all cells in the two negative controls (Fig4B, Fig4C).\n\n")
    fh.write("Readings that decide whether the comparison is reported\n")
    fh.write("1) Each negative control, scored with the threshold from the other, "
             "has at most 5% positive cells.\n")
    fh.write("2) Both positive controls (Fig4A, Fig2B) have a higher positive % "
             "than either negative control.\n\n")
    fh.write("Reported as observed\n")
    fh.write("- Spearman correlation between QuPath positive % and the manual "
             "frequency for Fig4D-L (n = 9), at the calibrated threshold and at the "
             "QuPath default of 0.2.\n")
    fh.write("- Jonckheere-Terpstra trend of mean DAB OD of positive cells across "
             "manual intensity (weak < moderate < strong).\n")
    fh.write(f"\nNote: {MANUAL_NOTE}\n")
log("Pre-specified readings written: Part1_Panels_prespecified.txt")

# ---------------------------------------------------------------- QuPath scripts
GROOVY = r'''// =============================================================================
// Part2_QuPath_{TAG}.groovy  (written by Part1_Panels_code.py)
// Purpose : Positive cell detection in the analysis regions of TRPM4 {TAG}
// Usage   : run by Part2_QuPath_run.ps1 through the QuPath console
// Outputs : Part2_QuPath_{TAG}_cells.tsv, _panels.tsv, _cells_qupath.tsv
// =============================================================================
import qupath.lib.objects.PathObjects
import qupath.lib.roi.ROIs
import qupath.lib.regions.ImagePlane
import qupath.lib.regions.RegionRequest
import qupath.lib.analysis.algorithms.EstimateStainVectors

def OUT_DIR = "{OUT_DIR}"
def TAG = "{TAG}"
def MIN_CELLS = {MIN_CELLS}

def server = getCurrentImageData().getServer()
if (server.getWidth() != {W} || server.getHeight() != {H})
    throw new RuntimeException("FAIL GR-P2-01: image is " + server.getWidth() + " x " +
                               server.getHeight() + "; expected {W} x {H}")
println "[PASS] GR-P2-01: image size {W} x {H}"

setImageType('BRIGHTFIELD_H_DAB')
setColorDeconvolutionStains('{STAINS}')
setPixelSizeMicrons({PIX}, {PIX})
removeAllObjects()

// stain vectors and background estimated on the positive-control panel
def EST = {EST}
def img = server.readRegion(RegionRequest.createInstance(server.getPath(), 1.0,
                            EST[1] as int, EST[2] as int, EST[3] as int, EST[4] as int))
def rgb = img.getRGB(0, 0, img.getWidth(), img.getHeight(), null, 0, img.getWidth())
def bright = (0..2).collect {{ ch -> def v = rgb.collect {{ (it >> (16 - 8 * ch)) & 0xff }}.sort()
                                     v[(int) Math.floor(0.999 * (v.size() - 1))] }}
if (bright.any {{ it < 240 }})
    throw new RuntimeException("FAIL GR-P2-07: brightest pixels " + bright + " are not near white")
def bg = [255, 255, 255]
def s0 = getCurrentImageData().getColorDeconvolutionStains()
def st = EstimateStainVectors.estimateStains(img, s0, 0.05, 1.0, 1.0, true)
def angle = {{ a, b -> Math.toDegrees(Math.acos(Math.min(1.0d, (0..2).sum {{ a[it] * b[it] }} as double))) }}
def rows = []
for (k in [1, 2]) {{
    def v = st.getStain(k).getArray()
    def v0 = s0.getStain(k).getArray()
    def ang = angle(v, v0)
    rows << [st.getStain(k).getName(), v[0], v[1], v[2], ang]
    if (ang > 30)
        throw new RuntimeException("FAIL GR-P2-07: " + st.getStain(k).getName() +
                                   " vector is " + String.format("%.1f", ang) + " degrees from the default")
}}
getCurrentImageData().setColorDeconvolutionStains(st)
new File(OUT_DIR + "/Part2_QuPath_" + TAG + "_stains.tsv").withWriter("UTF-8") {{ w ->
    w.println("stain\tr\tg\tb\tdegrees_from_default\testimated_on\tbackground_rgb\tbrightest_rgb_p99.9")
    for (r in rows) w.println((r + [EST[0], bg.join(" "), bright.join(" ")]).join("\t"))
}}
println "[PASS] GR-P2-07: stain vectors estimated on " + EST[0] + " (brightest pixels " + bright.join(" ") + "; " +
        rows.collect {{ it[0] + " " + String.format("%.1f", it[4]) + " deg from default" }}.join(", ") + ")"

def plane = ImagePlane.getDefaultPlane()
def regions = [
{REGIONS}
]
for (r in regions) {{
    def roi = ROIs.createPolygonROI(r[1] as double[], r[2] as double[], plane)
    def ann = PathObjects.createAnnotationObject(roi)
    ann.setName(r[0])
    addObject(ann)
}}
println "[PASS] GR-P2-02: " + regions.size() + " regions added"

selectAnnotations()
runPlugin('qupath.imagej.detect.cells.PositiveCellDetection', '{PARAMS}')

def cells = getCellObjects() as List
def measure = {{ ml, k -> try {{ ml.get(k) }} catch (MissingMethodException e) {{ ml.getMeasurementValue(k) }} }}
def failed = []
for (r in regions) {{
    def n = cells.count {{ it.getParent()?.getName() == r[0] }}
    println "  " + r[0] + ": " + n + " cells"
    if (n < MIN_CELLS) failed << r[0]
}}
if (failed)
    throw new RuntimeException("FAIL GR-P2-03: fewer than " + MIN_CELLS + " cells in " + failed.join(", "))
println "[PASS] GR-P2-03: at least " + MIN_CELLS + " cells in every region (" + cells.size() + " in total)"

def keys = ["Cell: DAB OD mean", "Nucleus: DAB OD mean", "Cytoplasm: DAB OD mean",
            "Nucleus: Hematoxylin OD mean"]
def missing = keys.findAll {{ k -> Double.isNaN(measure(cells[0].getMeasurementList(), k)) }}
if (missing) {{
    def ml0 = cells[0].getMeasurementList()
    def names = {{ try {{ ml0.getNames() }} catch (MissingMethodException e) {{ ml0.getMeasurementNames() }} }}
    println "Available measurements: " + names()
    throw new RuntimeException("FAIL GR-P2-04: measurements missing: " + missing.join(", "))
}}
println "[PASS] GR-P2-04: DAB and haematoxylin measurements present"

new File(OUT_DIR + "/Part2_QuPath_" + TAG + "_cells.tsv").withWriter("UTF-8") {{ w ->
    w.println("name\tcentroid_x_px\tcentroid_y_px\tnucleus_area_px\tcell_dab_od_mean\t" +
              "nucleus_dab_od_mean\tcytoplasm_dab_od_mean\tnucleus_haem_od_mean\tqupath_class")
    for (c in cells) {{
        def ml = c.getMeasurementList()
        def nroi = c.getNucleusROI()
        def croi = nroi ?: c.getROI()
        w.println([c.getParent()?.getName(), croi.getCentroidX(), croi.getCentroidY(),
                   nroi == null ? "" : nroi.getArea(),
                   measure(ml, keys[0]), measure(ml, keys[1]), measure(ml, keys[2]),
                   measure(ml, keys[3]),
                   c.getPathClass() == null ? "" : c.getPathClass().toString()].join("\t"))
    }}
}}
saveAnnotationMeasurements(OUT_DIR + "/Part2_QuPath_" + TAG + "_panels.tsv")
saveDetectionMeasurements(OUT_DIR + "/Part2_QuPath_" + TAG + "_cells_qupath.tsv")
println "[PASS] GR-P2-05: tables written to " + OUT_DIR
'''

win_out = windows_path(OUT2)
for tag, cfg in FIGS.items():
    regs = [r for r in region_rows if r["figure"] == tag]
    lines = []
    for r in regs:
        xs = ", ".join(f"{p[0]:.1f}" for p in r["polygon"])
        ys = ", ".join(f"{p[1]:.1f}" for p in r["polygon"])
        lines.append(f'    ["{r["name"]}", [{xs}], [{ys}]]')
    er = next(r for r in region_rows if r["name"] == STAIN_PANEL[tag])
    ex = [p[0] for p in er["polygon"]]
    ey = [p[1] for p in er["polygon"]]
    est = (f'["{er["name"]}", {int(min(ex))}, {int(min(ey))}, '
           f'{int(max(ex) - min(ex))}, {int(max(ey) - min(ey))}]')
    text = GROOVY.format(TAG=tag, OUT_DIR=win_out, MIN_CELLS=QP["min_cells"],
                         W=cfg["size"][0], H=cfg["size"][1], STAINS=QP["stains"], EST=est,
                         PIX=f"{pixel_um[tag]:.5f}", REGIONS=",\n".join(lines),
                         PARAMS=QP["params"])
    with open(os.path.join(OUT2, f"Part2_QuPath_{tag}.groovy"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    log(f"QuPath script written: Part2_QuPath/Part2_QuPath_{tag}.groovy "
        f"({len(regs)} regions)")
guard("GR-P1-06", "PASS", "QuPath scripts written for Fig2 and Fig4")

n = write_ledger()
log(f"Done: {n['PASS']} PASS / {n['WARN']} WARN / {n['FAIL']} FAIL")
LOG.close()
