# =============================================================================
# Part3_Agreement_code.py
# Purpose : Score each analysis region from the QuPath cell tables, set the
#           positivity threshold on the negative controls, check the controls,
#           and compare QuPath with the published manual scores (Fig 4D-L).
# Usage   : python3 Part3_Agreement_code.py      (run from the repository root)
# Inputs  : Part1_Panels/Part1_Panels_regions.xlsx
#           Part2_QuPath/Part2_QuPath_Fig2_cells.tsv, Part2_QuPath_Fig4_cells.tsv
# Outputs : Part3_Agreement/Part3_Agreement_results.xlsx
#           Part3_Agreement/Part3_Agreement_scatter.svg / .png
#           Part3_Agreement/Part3_Agreement_intensity.svg / .png
#           Part3_Agreement/Part3_Agreement_DABhist.svg / .png
#           Part3_Agreement/Part3_Agreement_cellmaps.svg / .png
#           Part3_Agreement/Part3_Agreement_log.txt, _guardrails.txt
#           (input also read: Part2_QuPath/Part2_QuPath_<fig>_stains.tsv)
# =============================================================================

import os
import sys
import datetime
import itertools
import numpy as np
import pandas as pd
from PIL import Image
from scipy import stats
from matplotlib.path import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl.styles import Font

ROOT = os.path.dirname(os.path.abspath(__file__))
IN1 = os.path.join(ROOT, "Part1_Panels", "Part1_Panels_regions.xlsx")
IN2 = os.path.join(ROOT, "Part2_QuPath")
OUT = os.path.join(ROOT, "Part3_Agreement")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- settings
NEG = ["Fig4B", "Fig4C"]                 # negative controls (calibration)
POS = ["Fig4A", "Fig2B"]                 # positive controls
TEST = [f"Fig4{x}" for x in "DEFGHIJKL"] # panels with manual scores
CAL_PCTL = 99.0                          # percentile of negative-control cells
LOO_MAX_FP = 5.0                         # reading 1: max % positive, leave-one-out
N_BOOT = 2000                            # bootstrap resamples for the threshold CI
SEED_BOOT = 874032                       # drawn at random before the first run
J_TEXT_PCT = 50                          # Fig 4J frequency in the Results text
DEFAULT_TIERS = (0.2, 0.4, 0.6)          # QuPath default 1+/2+/3+ thresholds
INTENSITY_RANK = {"Weak": 1, "Moderate": 2, "Strong": 3}
COL_POS, COL_NEG, COL_TEST = "#00A651", "#7B3FA0", "#555555"
GREYS = {"Weak": "#BBBBBB", "Moderate": "#777777", "Strong": "#000000"}
REQ = ["name", "centroid_x_px", "centroid_y_px", "cell_dab_od_mean",
       "nucleus_dab_od_mean", "cytoplasm_dab_od_mean"]

# ---------------------------------------------------------------- logging
LOG = open(os.path.join(OUT, "Part3_Agreement_log.txt"), "w", encoding="utf-8")
LEDGER = []


def log(msg=""):
    print(msg)
    LOG.write(msg + "\n")
    LOG.flush()


def guard(code, status, msg):
    LEDGER.append((code, status, msg))
    log(f"[{status}] {code}: {msg}")


def write_ledger():
    with open(os.path.join(OUT, "Part3_Agreement_guardrails.txt"), "w",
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
        log(f"Stopped after FAIL ({n['FAIL']}). See Part3_Agreement_guardrails.txt")
        LOG.close()
        sys.exit(1)


def save_fig(fig, stem):
    for ext in ("svg", "png"):
        fig.savefig(os.path.join(OUT, f"{stem}.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)
    log(f"Figure written: {stem}.svg / .png")


log(f"Part3_Agreement_code.py  {datetime.datetime.now():%Y-%m-%d %H:%M}")

# ---------------------------------------------------------------- inputs
if not os.path.exists(IN1):
    guard("GR-P3-01", "FAIL", "Part1_Panels_regions.xlsx not found (run Part 1)")
stop_if_failed()
regions = pd.read_excel(IN1, "Regions")
manual = pd.read_excel(IN1, "Manual_scores")
excl = pd.read_excel(IN1, "Exclusions")
cells = []
for tag in ("Fig2", "Fig4"):
    f = os.path.join(IN2, f"Part2_QuPath_{tag}_cells.tsv")
    if not os.path.exists(f):
        guard("GR-P3-01", "FAIL", f"{os.path.basename(f)} not found (run Part 2)")
        continue
    d = pd.read_csv(f, sep="\t")
    missing = [c for c in REQ if c not in d.columns]
    if missing:
        guard("GR-P3-01", "FAIL", f"{tag} cell table lacks columns: {', '.join(missing)}")
        continue
    d["figure"] = tag
    cells.append(d)
stop_if_failed()
cells = pd.concat(cells, ignore_index=True)
for c in REQ[1:]:
    cells[c] = pd.to_numeric(cells[c], errors="coerce")
guard("GR-P3-01", "PASS", f"{len(cells)} cells read from {cells.name.nunique()} regions")

expected = set(regions.name)
found = set(cells.name.dropna())
if found != expected:
    guard("GR-P3-02", "FAIL", f"region names differ; missing {sorted(expected - found)}, "
          f"unexpected {sorted(found - expected)}")
else:
    guard("GR-P3-02", "PASS", "every region in Part 1 has cells, and no others appear")
stop_if_failed()

nan_frac = cells.cell_dab_od_mean.isna().mean()
status = "PASS" if nan_frac <= 0.01 else "FAIL"
guard("GR-P3-03", status, f"{100 * nan_frac:.2f}% of cells lack Cell: DAB OD mean")
cells = cells.dropna(subset=["cell_dab_od_mean"])
stop_if_failed()

# each cell must lie inside the region QuPath assigned it to
inside = np.zeros(len(cells), bool)
for _, r in regions.iterrows():
    poly = Path(list(zip(map(float, r.polygon_x.split()), map(float, r.polygon_y.split()))))
    sel = (cells.name == r["name"]).to_numpy()
    pts = cells.loc[sel, ["centroid_x_px", "centroid_y_px"]].to_numpy()
    inside[sel] = poly.contains_points(pts, radius=2.0)
out_frac = 1 - inside.mean()
status = "PASS" if out_frac <= 0.01 else "FAIL"
guard("GR-P3-04", status, f"{100 * out_frac:.2f}% of cells lie outside their region "
      "polygon (QuPath assignment check)")
stop_if_failed()

# green arrow areas
drop = np.zeros(len(cells), bool)
for _, e in excl.iterrows():
    drop |= ((cells.name == e["name"]) & cells.centroid_x_px.between(e.x0, e.x1) &
             cells.centroid_y_px.between(e.y0, e.y1)).to_numpy()
cells = cells[~drop].copy()
guard("GR-P3-05", "PASS", f"{int(drop.sum())} cells under green arrows left out")

# ---------------------------------------------------------------- calibration
neg_vals = {n: cells.loc[cells.name == n, "cell_dab_od_mean"].to_numpy() for n in NEG}
t_cal = float(np.percentile(np.concatenate(list(neg_vals.values())), CAL_PCTL))
loo = []
for a, b in [(NEG[0], NEG[1]), (NEG[1], NEG[0])]:
    t = float(np.percentile(neg_vals[a], CAL_PCTL))
    fp = 100 * float((neg_vals[b] > t).mean())
    loo.append(dict(threshold_from=a, threshold=t, scored=b, positive_pct=fp))
loo = pd.DataFrame(loo)
log(f"Calibrated threshold (P{CAL_PCTL:.0f} of {len(np.concatenate(list(neg_vals.values())))} "
    f"negative-control cells): {t_cal:.4f}")
reading1 = bool((loo.positive_pct <= LOO_MAX_FP).all())
guard("GR-P3-06", "PASS" if reading1 else "WARN",
      "reading 1, leave-one-out on the negative controls: " +
      "; ".join(f"{r.scored} scored with the {r.threshold_from} threshold = "
                f"{r.positive_pct:.1f}% positive" for r in loo.itertuples()) +
      f" (limit {LOO_MAX_FP:.0f}%)")

# planted control for the scoring step
rng = np.random.default_rng(seed=731905)
base = rng.choice(np.concatenate(list(neg_vals.values())), size=400, replace=True)
planted_n = 160
high = float(np.median(cells.loc[cells.name == "Fig4A", "cell_dab_od_mean"]))
high = max(high, 2 * t_cal + 0.05)
base[:planted_n] = high
planted_pct = 100 * float((base > t_cal).mean())
expected_pct = 100 * planted_n / 400
status = "PASS" if abs(planted_pct - expected_pct) <= 2.0 else "FAIL"
guard("GR-P3-07", status, f"planted control: {expected_pct:.0f}% positive cells planted, "
      f"{planted_pct:.1f}% recovered (seed 731905)")
stop_if_failed()

# bootstrap CI of the threshold, resampling cells within each negative control
rng_b = np.random.default_rng(seed=SEED_BOOT)
boot = np.array([np.percentile(np.concatenate([rng_b.choice(v, size=len(v), replace=True)
                                               for v in neg_vals.values()]), CAL_PCTL)
                 for _ in range(N_BOOT)])
t_lo, t_hi = (float(x) for x in np.percentile(boot, [2.5, 97.5]))
status = "PASS" if t_lo <= t_cal <= t_hi else "FAIL"
guard("GR-P3-11", status, f"threshold 95% bootstrap CI {t_lo:.4f} to {t_hi:.4f} "
      f"({N_BOOT} resamples, seed {SEED_BOOT}); point estimate {t_cal:.4f}")
stop_if_failed()
stain_rows = []
for tag in ("Fig2", "Fig4"):
    f = os.path.join(IN2, f"Part2_QuPath_{tag}_stains.tsv")
    if os.path.exists(f):
        stain_rows.append(pd.read_csv(f, sep="\t").assign(figure=tag))
stains_df = pd.concat(stain_rows, ignore_index=True) if stain_rows else pd.DataFrame()
if len(stains_df):
    log("Stain vectors used: " + "; ".join(
        f"{r.figure} {r.stain} ({r.r:.3f}, {r.g:.3f}, {r.b:.3f})" for r in stains_df.itertuples()))

# ---------------------------------------------------------------- per-region scores
t1, t2, t3 = DEFAULT_TIERS
rows = []
for name, g in cells.groupby("name"):
    v = g.cell_dab_od_mean.to_numpy()
    pos = v > t_cal
    p1 = ((v > t1) & (v <= t2)).mean()
    p2 = ((v > t2) & (v <= t3)).mean()
    p3 = (v > t3).mean()
    rows.append(dict(name=name, n_cells=len(v),
                     positive_pct=100 * pos.mean(),
                     positive_pct_t_lo=100 * (v > t_lo).mean(),
                     positive_pct_t_hi=100 * (v > t_hi).mean(),
                     positive_pct_default=100 * (v > t1).mean(),
                     mean_dab_all=v.mean(),
                     mean_dab_positive=v[pos].mean() if pos.any() else np.nan,
                     median_dab_all=np.median(v),
                     hscore_default=100 * (p1 + 2 * p2 + 3 * p3)))
panels = pd.DataFrame(rows).merge(manual, on="name", how="left")
panels["intensity_rank"] = panels.manual_intensity.map(INTENSITY_RANK)
order = list(regions.name)
panels = panels.set_index("name").loc[order].reset_index()
log(panels[["name", "role", "n_cells", "positive_pct", "positive_pct_default",
            "mean_dab_positive", "hscore_default", "manual_frequency_pct",
            "manual_intensity"]].round(3).to_string(index=False))

negmax = panels.loc[panels.name.isin(NEG), "positive_pct"].max()
posmin = panels.loc[panels.name.isin(POS), "positive_pct"].min()
reading2 = bool(posmin > negmax)
guard("GR-P3-08", "PASS" if reading2 else "WARN",
      f"reading 2, positive controls: lowest {posmin:.1f}% against highest negative "
      f"control {negmax:.1f}%")
refs = panels[panels.role == "positive_reference"]
log("Positive references (Fig 2C, 2D, tumours with high TRPM4): " +
    ", ".join(f"{r.name} {r.positive_pct:.1f}%" for r in refs.itertuples()))

# ---------------------------------------------------------------- agreement


def jt_exact(values, ranks):
    values, ranks = np.asarray(values, float), np.asarray(ranks)
    levels = sorted(set(ranks))
    sizes = [int((ranks == k).sum()) for k in levels]

    def jt(v, r):
        s = 0.0
        for i, a in enumerate(levels):
            for b in levels[i + 1:]:
                x, y = v[r == a], v[r == b]
                s += (x[:, None] < y[None, :]).sum() + 0.5 * (x[:, None] == y[None, :]).sum()
        return s

    obs = jt(values, ranks)
    idx = np.arange(len(values))
    count = total = 0
    for first in itertools.combinations(idx, sizes[0]):
        rest = [i for i in idx if i not in first]
        for second in itertools.combinations(rest, sizes[1]):
            lab = np.empty(len(values), int)
            lab[list(first)] = levels[0]
            lab[list(second)] = levels[1]
            lab[[i for i in rest if i not in second]] = levels[2]
            total += 1
            count += jt(values, lab) >= obs - 1e-12
    return obs, count / total, total


def spearman_exact(x, y):
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    obs = float(np.corrcoef(rx, ry)[0, 1])
    perms = np.array(list(itertools.permutations(range(len(ry)))))
    ryp = ry[perms]
    a = rx - rx.mean()
    b = ryp - ryp.mean(axis=1, keepdims=True)
    r = (b @ a) / (np.sqrt((a ** 2).sum()) * np.sqrt((b ** 2).sum(axis=1)))
    return obs, float(np.mean(np.abs(r) >= abs(obs) - 1e-12))


test = panels[panels.name.isin(TEST)].copy()
if len(test) != len(TEST):
    guard("GR-P3-09", "FAIL", f"{len(test)} of {len(TEST)} test panels present")
stop_if_failed()
rho, p_rho = spearman_exact(test.positive_pct, test.manual_frequency_pct)
rho_d, p_rho_d = spearman_exact(test.positive_pct_default, test.manual_frequency_pct)
rho_lo, p_lo = spearman_exact(test.positive_pct_t_lo, test.manual_frequency_pct)
rho_hi, p_hi = spearman_exact(test.positive_pct_t_hi, test.manual_frequency_pct)
man_j = test.manual_frequency_pct.where(test.name != "Fig4J", J_TEXT_PCT)
rho_j, p_j = spearman_exact(test.positive_pct, man_j)
rho_jd, p_jd = spearman_exact(test.positive_pct_default, man_j)
tv = cells.loc[cells.name.isin(TEST), "cell_dab_od_mean"]
between = 100 * float(((tv > t_cal) & (tv <= t1)).mean())
log(f"Test-panel cells between the calibrated threshold and {t1}: {between:.1f}%")
diff = test.positive_pct - test.manual_frequency_pct
ba_mean, ba_sd = float(diff.mean()), float(diff.std(ddof=1))
rho_i, p_rho_i = spearman_exact(test.mean_dab_positive, test.intensity_rank)
jt_obs, jt_p, jt_n = jt_exact(test.mean_dab_positive, test.intensity_rank)
agree = pd.DataFrame([
    dict(measure="Spearman rho, QuPath positive % (calibrated) vs manual frequency "
                 "(exact two-sided permutation p)", n=len(test), value=rho, p=p_rho),
    dict(measure="Spearman rho, QuPath positive % (default 0.2) vs manual frequency",
         n=len(test), value=rho_d, p=p_rho_d),
    dict(measure="Spearman rho at the lower bootstrap threshold vs manual frequency",
         n=len(test), value=rho_lo, p=p_lo),
    dict(measure="Spearman rho at the upper bootstrap threshold vs manual frequency",
         n=len(test), value=rho_hi, p=p_hi),
    dict(measure=f"Spearman rho (calibrated), Fig 4J set to {J_TEXT_PCT}%",
         n=len(test), value=rho_j, p=p_j),
    dict(measure=f"Spearman rho (default 0.2), Fig 4J set to {J_TEXT_PCT}%",
         n=len(test), value=rho_jd, p=p_jd),
    dict(measure="Mean difference, QuPath minus manual frequency (percentage points)",
         n=len(test), value=ba_mean, p=np.nan),
    dict(measure="Lower 95% limit of agreement", n=len(test),
         value=ba_mean - 1.96 * ba_sd, p=np.nan),
    dict(measure="Upper 95% limit of agreement", n=len(test),
         value=ba_mean + 1.96 * ba_sd, p=np.nan),
    dict(measure="Spearman rho, mean DAB OD of positive cells vs manual intensity",
         n=len(test), value=rho_i, p=p_rho_i),
    dict(measure=f"Jonckheere-Terpstra statistic, weak < moderate < strong "
                 f"(exact one-sided p over {jt_n} arrangements)",
         n=len(test), value=jt_obs, p=jt_p),
])
log(agree.round(4).to_string(index=False))
guard("GR-P3-10", "PASS", f"agreement computed for {len(test)} test panels "
      f"(reported as observed; readings 1 and 2 "
      f"{'met' if reading1 and reading2 else 'NOT met'})")

# ---------------------------------------------------------------- figures
# scatter
fig, ax = plt.subplots(figsize=(5.2, 5))
ax.plot([0, 100], [0, 100], color="#999999", lw=1, ls="--", zorder=1)
for r in test.itertuples():
    ax.scatter(r.manual_frequency_pct, r.positive_pct, s=60, color=GREYS[r.manual_intensity],
               edgecolor="black", lw=0.6, zorder=3)
    ax.annotate(r.name.replace("Fig4", ""), (r.manual_frequency_pct, r.positive_pct),
                xytext=(5, 4), textcoords="offset points", fontsize=8)
for k, r in enumerate(panels[panels.name.isin(NEG)].itertuples()):
    ax.scatter(0, r.positive_pct, s=60, facecolor="white", edgecolor=COL_NEG, lw=1.4, zorder=3)
    ax.annotate(r.name.replace("Fig4", ""), (0, r.positive_pct), xytext=(6, 4 + 9 * k),
                textcoords="offset points", fontsize=8, color=COL_NEG)
for k, c in GREYS.items():
    ax.scatter([], [], s=50, color=c, edgecolor="black", lw=0.6, label=f"{k} (manual)")
ax.scatter([], [], s=50, facecolor="white", edgecolor=COL_NEG, lw=1.4,
           label="Negative control")
ax.set_xlim(-5, 105)
ax.set_ylim(-5, 105)
ax.set_xlabel("Manual TRPM4 frequency (% of tumour cells, published)")
ax.set_ylabel("QuPath positive cells (% of cells in region)")
ax.set_title(f"Fig 4D-L: Spearman rho {rho:.2f} (p = {p_rho:.3f}, n = {len(test)})",
             fontsize=10)
ax.legend(fontsize=7, frameon=False, loc="upper left")
save_fig(fig, "Part3_Agreement_scatter")
scatter_data = pd.concat([test[["name", "manual_frequency_pct", "positive_pct",
                                "manual_intensity"]],
                          panels[panels.name.isin(NEG)][["name", "positive_pct"]]
                          .assign(manual_frequency_pct=0, manual_intensity="Negative")])

# intensity
fig, ax = plt.subplots(figsize=(4.6, 4.4))
for k, lev in INTENSITY_RANK.items():
    g = test[test.manual_intensity == k]
    jit = np.linspace(-0.12, 0.12, len(g)) if len(g) > 1 else [0]
    ax.scatter(lev + np.asarray(jit), g.mean_dab_positive, s=55, color=GREYS[k],
               edgecolor="black", lw=0.6, zorder=3)
    ax.hlines(g.mean_dab_positive.median(), lev - 0.25, lev + 0.25, color="black", lw=1.6)
    for x, r in zip(lev + np.asarray(jit), g.itertuples()):
        ax.annotate(r.name.replace("Fig4", ""), (x, r.mean_dab_positive), xytext=(5, 2),
                    textcoords="offset points", fontsize=8)
ax.set_xticks(list(INTENSITY_RANK.values()))
ax.set_xticklabels(list(INTENSITY_RANK.keys()))
ax.set_xlabel("Manual TRPM4 intensity (published)")
ax.set_ylabel("Mean DAB OD of QuPath-positive cells")
ax.set_title(f"Jonckheere-Terpstra exact p = {jt_p:.3f}", fontsize=10)
save_fig(fig, "Part3_Agreement_intensity")
intensity_data = test[["name", "manual_intensity", "intensity_rank", "mean_dab_positive"]]

# DAB histogram
groups = [("Negative controls (4B, 4C)", cells[cells.name.isin(NEG)], COL_NEG),
          ("Positive controls (4A, 2B)", cells[cells.name.isin(POS)], COL_POS),
          ("Test panels (4D-L)", cells[cells.name.isin(TEST)], COL_TEST)]
hi = float(np.percentile(cells.cell_dab_od_mean, 99.5))
lo = float(min(0, cells.cell_dab_od_mean.min()))
bins = np.linspace(lo, hi, 60)
fig, ax = plt.subplots(figsize=(6, 3.8))
hist_rows = []
for lab, g, col in groups:
    h, _ = np.histogram(g.cell_dab_od_mean, bins=bins, density=True)
    ax.stairs(h, bins, color=col, lw=1.6, label=f"{lab}, n = {len(g)}")
    ax.stairs(h, bins, color=col, alpha=0.25, fill=True)
    hist_rows += [dict(group=lab, bin_left=bins[i], bin_right=bins[i + 1], density=h[i])
                  for i in range(len(h))]
ax.axvspan(t_lo, t_hi, color="black", alpha=0.15, lw=0, label="Threshold 95% CI")
ax.axvline(t_cal, color="black", ls="--", lw=1.2, label=f"Calibrated threshold {t_cal:.3f}")
ax.axvline(t1, color="#999999", ls=":", lw=1.2, label=f"QuPath default {t1}")
ax.set_xlabel("Cell: DAB OD mean")
ax.set_ylabel("Density")
ax.legend(fontsize=7, frameon=False)
save_fig(fig, "Part3_Agreement_DABhist")
hist_data = pd.DataFrame(hist_rows)

# cell maps
imgs = {t: np.asarray(Image.open(os.path.join(ROOT, "images", f"TRPM4_{t}.tif")).convert("RGB"))
        for t in ("Fig2", "Fig4")}
fig, axes = plt.subplots(3, 5, figsize=(15, 8.6))
map_rows = []
for ax, r in zip(axes.ravel(), regions.itertuples()):
    img = imgs[r.figure]
    ax.imshow(img[r.panel_y0:r.panel_y1, r.panel_x0:r.panel_x1])
    xs = np.array(list(map(float, r.polygon_x.split()))) - r.panel_x0
    ys = np.array(list(map(float, r.polygon_y.split()))) - r.panel_y0
    ax.plot(np.r_[xs, xs[0]], np.r_[ys, ys[0]], color="black", lw=0.8)
    g = cells[cells.name == r.name]
    ispos = g.cell_dab_od_mean > t_cal
    ax.scatter(g.centroid_x_px[~ispos] - r.panel_x0, g.centroid_y_px[~ispos] - r.panel_y0,
               s=4, color=COL_NEG, lw=0)
    ax.scatter(g.centroid_x_px[ispos] - r.panel_x0, g.centroid_y_px[ispos] - r.panel_y0,
               s=4, color=COL_POS, lw=0)
    pr = panels.set_index("name").loc[r.name]
    ax.set_title(f"{r.name}: {pr.positive_pct:.0f}% positive (n = {int(pr.n_cells)})",
                 fontsize=8)
    ax.axis("off")
    map_rows.append(g.assign(positive=ispos.to_numpy()))
for ax in axes.ravel()[len(regions):]:
    ax.axis("off")
fig.suptitle("QuPath cells: green = positive, purple = negative (calibrated threshold)",
             fontsize=10)
save_fig(fig, "Part3_Agreement_cellmaps")
cells_out = pd.concat(map_rows)

# ---------------------------------------------------------------- tables
calib = pd.DataFrame([dict(item="calibration percentile", value=CAL_PCTL),
                      dict(item="calibrated threshold (Cell: DAB OD mean)", value=t_cal),
                      dict(item="QuPath default thresholds 1+/2+/3+",
                           value=" / ".join(map(str, DEFAULT_TIERS))),
                      dict(item="planted positive % expected", value=expected_pct),
                      dict(item="planted positive % recovered", value=planted_pct),
                      dict(item="threshold 95% bootstrap CI lower", value=t_lo),
                      dict(item="threshold 95% bootstrap CI upper", value=t_hi),
                      dict(item="bootstrap resamples and seed", value=f"{N_BOOT}, {SEED_BOOT}"),
                      dict(item=f"test-panel cells between calibrated threshold and {t1} (%)",
                           value=between)])
controls = pd.DataFrame([
    dict(reading="1) negative controls, leave-one-out, <= 5% positive", met=reading1,
         detail="; ".join(f"{r.scored} {r.positive_pct:.1f}%" for r in loo.itertuples())),
    dict(reading="2) positive controls above both negative controls", met=reading2,
         detail=f"lowest positive control {posmin:.1f}%, highest negative {negmax:.1f}%")])
with pd.ExcelWriter(os.path.join(OUT, "Part3_Agreement_results.xlsx"), engine="openpyxl") as xw:
    for name, df in [("Panels", panels), ("Agreement", agree), ("Controls", controls),
                     ("Calibration", calib), ("Leave_one_out", loo), ("Stains", stains_df),
                     ("Bootstrap_thresholds", pd.DataFrame(dict(threshold=boot))),
                     ("Scatter_data", scatter_data), ("Intensity_data", intensity_data),
                     ("DABhist_data", hist_data), ("Cells", cells_out)]:
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True)
log("Table written: Part3_Agreement_results.xlsx")

n = write_ledger()
log(f"Done: {n['PASS']} PASS / {n['WARN']} WARN / {n['FAIL']} FAIL")
LOG.close()
