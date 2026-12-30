# =============================================================================
# Part4_Validation_code.py
# Purpose : Follow-up checks on the Part 3 results. Draws close-ups of the cell
#           calls in five panels, a Bland-Altman plot of QuPath against the
#           manual frequency, and a cell-level linear mixed model of DAB OD on
#           manual intensity with cells nested in panels. The mixed model is
#           tested by an exact permutation of panel labels and checked with
#           planted and null simulations.
# Usage   : python3 Part4_Validation_code.py     (run from the repository root)
# Inputs  : Part3_Agreement/Part3_Agreement_results.xlsx
#           Part1_Panels/Part1_Panels_regions.xlsx, images/TRPM4_Fig2.tif, _Fig4.tif
# Outputs : Part4_Validation/Part4_Validation_results.xlsx
#           Part4_Validation/Part4_Validation_closeup_<panel>.svg / .png (5 panels)
#           Part4_Validation/Part4_Validation_BlandAltman.svg / .png
#           Part4_Validation/Part4_Validation_MixedModel.svg / .png
#           Part4_Validation/Part4_Validation_log.txt, _guardrails.txt
# =============================================================================

import os
import sys
import time
import datetime
import warnings
import itertools
import numpy as np
import pandas as pd
from PIL import Image
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from openpyxl.styles import Font

warnings.simplefilter("ignore")
ROOT = os.path.dirname(os.path.abspath(__file__))
IN1 = os.path.join(ROOT, "Part1_Panels", "Part1_Panels_regions.xlsx")
IN3 = os.path.join(ROOT, "Part3_Agreement", "Part3_Agreement_results.xlsx")
OUT = os.path.join(ROOT, "Part4_Validation")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- settings
CLOSEUPS = ["Fig2B", "Fig4B", "Fig4D", "Fig4H", "Fig4K"]
TEST = [f"Fig4{x}" for x in "DEFGHIJKL"]
INTENSITY_RANK = {"Weak": 1, "Moderate": 2, "Strong": 3}
DEFAULT_T = 0.2
N_SIM = 40                     # simulated data sets for each simulation control
PLANT_SLOPE = 0.05             # planted DAB OD increase per intensity grade
SEED_PLANT = 856329            # drawn at random before the first run
SEED_NULL = 710436             # drawn at random before the first run
COL_POS, COL_NEG = "#00A651", "#7B3FA0"
GREYS = {"Weak": "#BBBBBB", "Moderate": "#777777", "Strong": "#000000"}
FORMULA = "dab ~ rank"

# ---------------------------------------------------------------- logging
LOG = open(os.path.join(OUT, "Part4_Validation_log.txt"), "w", encoding="utf-8")
LEDGER = []


def log(msg=""):
    print(msg, flush=True)
    LOG.write(msg + "\n")
    LOG.flush()


def guard(code, status, msg):
    LEDGER.append((code, status, msg))
    log(f"[{status}] {code}: {msg}")


def write_ledger():
    with open(os.path.join(OUT, "Part4_Validation_guardrails.txt"), "w",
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
        log(f"Stopped after FAIL ({n['FAIL']}). See Part4_Validation_guardrails.txt")
        LOG.close()
        sys.exit(1)


def save_fig(fig, stem, dpi=300):
    for ext in ("svg", "png"):
        fig.savefig(os.path.join(OUT, f"{stem}.{ext}"), dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    log(f"Figure written: {stem}.svg / .png")


def fit_lmm(df):
    return smf.mixedlm(FORMULA, df, groups=df["name"]).fit(reml=True)


log(f"Part4_Validation_code.py  {datetime.datetime.now():%Y-%m-%d %H:%M}")
log("Part 4 was added after Part 3. Its results are reported as observed.")

# ---------------------------------------------------------------- inputs
missing = [p for p in (IN1, IN3, os.path.join(ROOT, "images", "TRPM4_Fig2.tif"),
                       os.path.join(ROOT, "images", "TRPM4_Fig4.tif")) if not os.path.exists(p)]
guard("GR-P4-01", "FAIL" if missing else "PASS",
      "missing: " + ", ".join(os.path.relpath(p, ROOT) for p in missing) if missing
      else "Part 1 regions, Part 3 workbook, and both images found")
stop_if_failed()
regions = pd.read_excel(IN1, "Regions").set_index("name")
panels = pd.read_excel(IN3, "Panels").set_index("name")
cells = pd.read_excel(IN3, "Cells")
agree = pd.read_excel(IN3, "Agreement")
calib = pd.read_excel(IN3, "Calibration").set_index("item")["value"]
t_cal = float(calib["calibrated threshold (Cell: DAB OD mean)"])
log(f"Calibrated threshold from Part 3: {t_cal:.4f}")

counts = cells.groupby("name").size()
bad_n = [n for n in panels.index if counts.get(n, 0) != panels.loc[n, "n_cells"]]
bad_call = int((cells.positive != (cells.cell_dab_od_mean > t_cal)).sum())
guard("GR-P4-02", "FAIL" if (bad_n or bad_call) else "PASS",
      f"cell counts match the Part 3 panel table for {len(panels) - len(bad_n)}/{len(panels)} "
      f"panels; {bad_call} positive calls disagree with the threshold")
stop_if_failed()

# ---------------------------------------------------------------- close-ups
imgs = {t: np.asarray(Image.open(os.path.join(ROOT, "images", f"TRPM4_{t}.tif")).convert("RGB"))
        for t in ("Fig2", "Fig4")}
close_rows = []
for nm in CLOSEUPS:
    r = regions.loc[nm]
    crop = imgs[r.figure][r.panel_y0:r.panel_y1, r.panel_x0:r.panel_x1]
    h, w = crop.shape[:2]
    xs = np.array(list(map(float, r.polygon_x.split()))) - r.panel_x0
    ys = np.array(list(map(float, r.polygon_y.split()))) - r.panel_y0
    g = cells[cells.name == nm]
    pos = g.positive.to_numpy()
    figw = 11.0
    fig, axes = plt.subplots(1, 2, figsize=(figw, figw * h / (2 * w) + 0.9))
    spacing_px = np.sqrt(r.area_px / max(len(g), 1))
    pt_per_px = figw * 0.45 * 72 / w
    s = float(np.clip((0.45 * spacing_px * pt_per_px) ** 2, 4, 60))
    for k, ax in enumerate(axes):
        ax.imshow(crop)
        ax.plot(np.r_[xs, xs[0]], np.r_[ys, ys[0]], color="black", lw=0.8)
        ax.axis("off")
    axes[1].scatter(g.centroid_x_px[~pos] - r.panel_x0, g.centroid_y_px[~pos] - r.panel_y0,
                    s=s, color=COL_NEG, edgecolor="white", lw=0.3, label="Negative")
    axes[1].scatter(g.centroid_x_px[pos] - r.panel_x0, g.centroid_y_px[pos] - r.panel_y0,
                    s=s, color=COL_POS, edgecolor="white", lw=0.3, label="Positive")
    axes[0].set_title("Original", fontsize=10)
    axes[1].set_title(f"QuPath calls: {panels.loc[nm, 'positive_pct']:.0f}% positive "
                      f"(n = {len(g)})", fontsize=10)
    handles = [Line2D([], [], marker="o", ls="", color=c, markeredgecolor="white", markersize=8,
                      label=lab) for c, lab in [(COL_POS, "Positive"), (COL_NEG, "Negative")]]
    axes[1].legend(handles=handles, fontsize=8, loc="upper right", framealpha=0.9)
    pr = panels.loc[nm]
    desc = (f"manual {pr.manual_frequency_pct:.0f}%, {pr.manual_intensity.lower()}"
            if pr.role == "test" else pr.role.replace("_", " "))
    fig.suptitle(f"Fig {nm[3:]} ({desc})", fontsize=11)
    fig.tight_layout()
    save_fig(fig, f"Part4_Validation_closeup_{nm}", dpi=200)
    close_rows.append(g.assign(closeup=nm))
close_df = pd.concat(close_rows)
guard("GR-P4-03", "PASS", f"{len(CLOSEUPS)} close-ups drawn ({', '.join(CLOSEUPS)})")


# ---------------------------------------------------------------- Bland-Altman
test = panels.loc[TEST].copy()
ba_rows, ba_sum = [], []
for lab, col in [("Calibrated threshold", "positive_pct"),
                 (f"QuPath default {DEFAULT_T}", "positive_pct_default")]:
    diff = test[col] - test.manual_frequency_pct
    mean = (test[col] + test.manual_frequency_pct) / 2
    bias, sd = diff.mean(), diff.std(ddof=1)
    ba_sum.append(dict(threshold=lab, n=len(diff), mean_difference=bias,
                       lower_loa=bias - 1.96 * sd, upper_loa=bias + 1.96 * sd))
    ba_rows += [dict(threshold=lab, name=n, manual_intensity=test.loc[n, "manual_intensity"],
                     mean_of_methods=mean[n], qupath_minus_manual=diff[n]) for n in test.index]
ba_sum = pd.DataFrame(ba_sum)
ba_data = pd.DataFrame(ba_rows)
ref = agree.set_index("measure")["value"]
ref3 = [ref.filter(like="Mean difference").iloc[0], ref.filter(like="Lower 95%").iloc[0],
        ref.filter(like="Upper 95%").iloc[0]]
mine = ba_sum.iloc[0][["mean_difference", "lower_loa", "upper_loa"]].astype(float).to_numpy()
gap = float(np.max(np.abs(mine - np.array(ref3, dtype=float))))
guard("GR-P4-04", "PASS" if gap < 1e-6 else "FAIL",
      f"Bland-Altman values at the calibrated threshold match Part 3 (largest gap {gap:.2e})")
stop_if_failed()
for r in ba_sum.itertuples():
    log(f"Bland-Altman, {r.threshold}: mean difference {r.mean_difference:.1f} points, "
        f"limits of agreement {r.lower_loa:.1f} to {r.upper_loa:.1f}")

fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
for ax, r in zip(axes, ba_sum.itertuples()):
    g = ba_data[ba_data.threshold == r.threshold]
    for q in g.itertuples():
        ax.scatter(q.mean_of_methods, q.qupath_minus_manual, s=55, color=GREYS[q.manual_intensity],
                   edgecolor="black", lw=0.6, zorder=3)
        ax.annotate(q.name.replace("Fig4", ""), (q.mean_of_methods, q.qupath_minus_manual),
                    xytext=(5, 3), textcoords="offset points", fontsize=8)
    ax.axhline(0, color="#999999", lw=1, ls=":")
    ax.axhline(r.mean_difference, color="black", lw=1.4)
    for v in (r.lower_loa, r.upper_loa):
        ax.axhline(v, color="black", lw=1, ls="--")
    ax.text(1.01, r.mean_difference, f"mean {r.mean_difference:.1f}",
            transform=ax.get_yaxis_transform(), fontsize=7, va="center")
    ax.text(1.01, r.lower_loa, f"{r.lower_loa:.1f}", transform=ax.get_yaxis_transform(),
            fontsize=7, va="center")
    ax.text(1.01, r.upper_loa, f"{r.upper_loa:.1f}", transform=ax.get_yaxis_transform(),
            fontsize=7, va="center")
    ax.set_title(r.threshold, fontsize=10)
    ax.set_xlabel("Mean of QuPath and manual frequency (%)")
axes[0].set_ylabel("QuPath minus manual frequency (percentage points)")
for k, c in GREYS.items():
    axes[0].scatter([], [], s=45, color=c, edgecolor="black", lw=0.6, label=f"{k} (manual)")
axes[0].legend(fontsize=7, frameon=False, loc="lower left")
fig.tight_layout()
save_fig(fig, "Part4_Validation_BlandAltman")

# ---------------------------------------------------------------- mixed model
d = cells[cells.name.isin(TEST) & cells.positive].copy()
d["rank"] = d.name.map(test.manual_intensity.map(INTENSITY_RANK))
d["dab"] = d.cell_dab_od_mean
m = fit_lmm(d)
m0 = smf.mixedlm("dab ~ 1", d, groups=d["name"]).fit(reml=True)
guard("GR-P4-05", "PASS" if (m.converged and m0.converged) else "FAIL",
      f"mixed models converged on {len(d)} positive cells in {d.name.nunique()} panels")
stop_if_failed()
slope = float(m.params["rank"])
ci = m.conf_int().loc["rank"].astype(float).tolist()
wald_p = float(m.pvalues["rank"])
vb0 = float(m0.cov_re.iloc[0, 0])
icc0 = vb0 / (vb0 + m0.scale)
vb1 = float(m.cov_re.iloc[0, 0])
naive = smf.ols(FORMULA, d).fit()
log(f"Mixed model: slope {slope:.4f} DAB OD per grade (95% CI {ci[0]:.4f} to {ci[1]:.4f}), "
    f"Wald p = {wald_p:.4f}")
log(f"Share of DAB OD variance between panels (ICC, intercept-only model): {icc0:.2f}")
log(f"Between-panel variance explained by intensity grade: {1 - vb1 / vb0:.2f}")
log(f"Cell-level OLS, cells treated as independent: p = {naive.pvalues['rank']:.2e}")

# exact permutation of grade labels across the nine panels
names = list(test.index)
obs_ranks = test.manual_intensity.map(INTENSITY_RANK).to_numpy()
arrangements = []
for w_idx in itertools.combinations(range(9), 3):
    rest = [i for i in range(9) if i not in w_idx]
    for m_idx in itertools.combinations(rest, 2):
        a = np.full(9, 3)
        a[list(w_idx)] = 1
        a[list(m_idx)] = 2
        arrangements.append(a)
log(f"Permutation test: refitting the mixed model for {len(arrangements)} arrangements")
perm_slopes, t0, last = [], time.time(), time.time()
for k, a in enumerate(arrangements, 1):
    dd = d.assign(rank=d.name.map(dict(zip(names, a))))
    perm_slopes.append(float(fit_lmm(dd).params["rank"]))
    if time.time() - last > 30 or k == len(arrangements):
        log(f"  {k}/{len(arrangements)} arrangements done ({time.time() - t0:.0f} s)")
        last = time.time()
perm_slopes = np.array(perm_slopes)
perm_p = float(np.mean(perm_slopes >= slope - 1e-12))
n_obs = int(sum(np.array_equal(a, obs_ranks) for a in arrangements))
guard("GR-P4-06", "PASS" if (len(arrangements) == 1260 and n_obs == 1) else "FAIL",
      f"{len(arrangements)} arrangements, observed arrangement found {n_obs} time(s); "
      f"exact one-sided permutation p = {perm_p:.4f}")
stop_if_failed()

# sensitivity: all cells in the tumour panels, not only QuPath-positive cells
da = cells[cells.name.isin(TEST)].copy()
da["rank"] = da.name.map(test.manual_intensity.map(INTENSITY_RANK))
da["dab"] = da.cell_dab_od_mean
ma = fit_lmm(da)
slope_a = float(ma.params["rank"])
ci_a = ma.conf_int().loc["rank"].astype(float).tolist()
log(f"Permutation test, all cells: refitting the mixed model for {len(arrangements)} arrangements")
perm_a, t0, last = [], time.time(), time.time()
for k, a in enumerate(arrangements, 1):
    perm_a.append(float(fit_lmm(da.assign(rank=da.name.map(dict(zip(names, a))))).params["rank"]))
    if time.time() - last > 30 or k == len(arrangements):
        log(f"  {k}/{len(arrangements)} arrangements done ({time.time() - t0:.0f} s)")
        last = time.time()
perm_a = np.array(perm_a)
perm_p_a = float(np.mean(perm_a >= slope_a - 1e-12))
guard("GR-P4-07", "PASS" if ma.converged else "FAIL",
      f"all-cell mixed model ({len(da)} cells): slope {slope_a:.4f} per grade "
      f"(95% CI {ci_a[0]:.4f} to {ci_a[1]:.4f}), exact permutation p = {perm_p_a:.4f}")
stop_if_failed()

# simulation controls with the observed panel sizes and variance components
sizes = d.groupby("name").size().reindex(names).to_numpy()
rank_cells = np.repeat(obs_ranks, sizes)
grp = np.repeat(names, sizes)
sd_b, sd_e, b0 = np.sqrt(vb1), np.sqrt(m.scale), float(m.params["Intercept"])


def simulate(rng, true_slope):
    u = rng.normal(0, sd_b, len(names))
    y = b0 + true_slope * rank_cells + np.repeat(u, sizes) + rng.normal(0, sd_e, len(grp))
    return pd.DataFrame(dict(name=grp, rank=rank_cells, dab=y))


sim_rows = []
for label, seed, true_slope in [("planted", SEED_PLANT, PLANT_SLOPE), ("null", SEED_NULL, 0.0)]:
    rng = np.random.default_rng(seed)
    for i in range(N_SIM):
        sd_ = simulate(rng, true_slope)
        f = fit_lmm(sd_)
        lo, hi = f.conf_int().loc["rank"].astype(float)
        sim_rows.append(dict(simulation=label, replicate=i + 1, true_slope=true_slope,
                             lmm_slope=float(f.params["rank"]), lmm_ci_low=lo, lmm_ci_high=hi,
                             lmm_p=float(f.pvalues["rank"]),
                             ols_p=float(smf.ols(FORMULA, sd_).fit().pvalues["rank"])))
sims = pd.DataFrame(sim_rows)
pl = sims[sims.simulation == "planted"]
cover = int(((pl.lmm_ci_low <= PLANT_SLOPE) & (pl.lmm_ci_high >= PLANT_SLOPE)).sum())
rel_bias = abs(pl.lmm_slope.mean() - PLANT_SLOPE) / PLANT_SLOPE
guard("GR-P4-08", "PASS" if (cover >= 0.75 * N_SIM and rel_bias <= 0.20) else "FAIL",
      f"planted slope {PLANT_SLOPE}: mean estimate {pl.lmm_slope.mean():.4f}, "
      f"95% CI covered it in {cover}/{N_SIM} data sets")
nu = sims[sims.simulation == "null"]
fp_lmm = int((nu.lmm_p < 0.05).sum())
fp_ols = int((nu.ols_p < 0.05).sum())
guard("GR-P4-09", "PASS" if fp_lmm <= 0.15 * N_SIM else "WARN",
      f"null simulations (no grade effect): p < 0.05 in {fp_lmm}/{N_SIM} for the mixed model "
      f"and {fp_ols}/{N_SIM} for cell-level OLS (reported as observed)")
stop_if_failed()

# figure
xpos = {}
for k, lev in INTENSITY_RANK.items():
    members = [n for n in names if test.loc[n, "manual_intensity"] == k]
    offs = np.linspace(-0.27, 0.27, len(members)) if len(members) > 1 else [0.0]
    xpos.update({n: lev + o for n, o in zip(members, offs)})
xx = np.linspace(0.6, 3.4, 100)
X = np.column_stack([np.ones_like(xx), xx])
V = m.cov_params().loc[["Intercept", "rank"], ["Intercept", "rank"]].to_numpy()
fit_y = X @ m.params[["Intercept", "rank"]].to_numpy()
se_y = np.sqrt(np.einsum("ij,jk,ik->i", X, V, X))
fit_df = pd.DataFrame(dict(grade_position=xx, fitted_dab=fit_y,
                           ci_low=fit_y - 1.96 * se_y, ci_high=fit_y + 1.96 * se_y))

fig, (axA, axB) = plt.subplots(1, 2, figsize=(10.5, 4.6),
                               gridspec_kw=dict(width_ratios=[2.1, 1]))
for n in names:
    v = d.loc[d.name == n, "dab"]
    bp = axA.boxplot(v, positions=[xpos[n]], widths=0.12, showfliers=False, patch_artist=True,
                     whis=(5, 95), medianprops=dict(color="black", lw=1.2))
    bp["boxes"][0].set(facecolor=GREYS[test.loc[n, "manual_intensity"]], alpha=0.6)
    axA.text(xpos[n], np.percentile(v, 95) + 0.02, n.replace("Fig4", ""), ha="center", fontsize=8)
axA.plot(xx, fit_y, color="black", lw=1.6, label="Mixed model fit")
axA.fill_between(xx, fit_df.ci_low, fit_df.ci_high, color="black", alpha=0.15, lw=0,
                 label="95% CI")
axA.set_xticks(list(INTENSITY_RANK.values()))
axA.set_xticklabels(list(INTENSITY_RANK.keys()))
axA.set_xlim(0.55, 3.45)
top = max(np.percentile(d.loc[d.name == n, "dab"], 95) for n in names)
axA.set_ylim(top=top + 0.09)
axA.set_xlabel("Manual TRPM4 intensity (published)")
axA.set_ylabel("Cell: DAB OD mean of QuPath-positive cells")
axA.set_title(f"Slope {slope:.3f} per grade (95% CI {ci[0]:.3f} to {ci[1]:.3f}); "
              f"permutation p = {perm_p:.4f}", fontsize=9)
axA.legend(fontsize=7, frameon=False, loc="upper left")
labs = ["Cell-level OLS", "Mixed model"]
vals = [fp_ols / N_SIM, fp_lmm / N_SIM]
axB.bar(labs, vals, color=["#BBBBBB", "#000000"], width=0.55)
for i, (v, c) in enumerate(zip(vals, [fp_ols, fp_lmm])):
    axB.text(i, v + 0.02, f"{c}/{N_SIM}", ha="center", fontsize=8)
axB.axhline(0.05, color="black", ls="--", lw=1)
axB.text(1.45, 0.05, "5%", fontsize=7, va="center")
axB.set_ylim(0, 1.05)
axB.set_ylabel("Share of null data sets with p < 0.05")
axB.set_title("Null simulations (no grade effect)", fontsize=9)
fig.tight_layout()
save_fig(fig, "Part4_Validation_MixedModel")

# ---------------------------------------------------------------- tables
mm_sum = pd.DataFrame([
    dict(item="positive cells in model", value=len(d)),
    dict(item="panels (groups)", value=d.name.nunique()),
    dict(item="slope, DAB OD per intensity grade", value=slope),
    dict(item="slope 95% CI lower", value=ci[0]),
    dict(item="slope 95% CI upper", value=ci[1]),
    dict(item="Wald p", value=wald_p),
    dict(item="exact one-sided permutation p (1260 arrangements)", value=perm_p),
    dict(item="ICC, intercept-only model", value=icc0),
    dict(item="between-panel variance explained by grade", value=1 - vb1 / vb0),
    dict(item="cell-level OLS p (cells treated as independent)", value=float(naive.pvalues["rank"])),
    dict(item="planted control: true slope", value=PLANT_SLOPE),
    dict(item="planted control: mean estimate", value=float(pl.lmm_slope.mean())),
    dict(item="planted control: CI coverage", value=f"{cover}/{N_SIM}"),
    dict(item="null control: mixed model p < 0.05", value=f"{fp_lmm}/{N_SIM}"),
    dict(item="null control: cell-level OLS p < 0.05", value=f"{fp_ols}/{N_SIM}"),
    dict(item="seeds (planted, null)", value=f"{SEED_PLANT}, {SEED_NULL}"),
    dict(item="all-cell model: cells", value=len(da)),
    dict(item="all-cell model: slope per grade", value=slope_a),
    dict(item="all-cell model: slope 95% CI lower", value=ci_a[0]),
    dict(item="all-cell model: slope 95% CI upper", value=ci_a[1]),
    dict(item="all-cell model: exact one-sided permutation p", value=perm_p_a),
    dict(item="smallest possible permutation p (1/1260)", value=1 / len(arrangements))])
perm_df = pd.DataFrame(dict(arrangement=np.arange(1, len(arrangements) + 1),
                            **{n: [a[i] for a in arrangements] for i, n in enumerate(names)},
                            lmm_slope=perm_slopes, lmm_slope_all_cells=perm_a))
with pd.ExcelWriter(os.path.join(OUT, "Part4_Validation_results.xlsx"), engine="openpyxl") as xw:
    for name, df in [("MixedModel_summary", mm_sum), ("BlandAltman_summary", ba_sum),
                     ("BlandAltman_data", ba_data),
                     ("MixedModel_cells", d[["name", "rank", "dab"]]),
                     ("MixedModel_fit", fit_df), ("Permutation", perm_df),
                     ("Simulations", sims), ("Closeup_cells", close_df)]:
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True)
log("Table written: Part4_Validation_results.xlsx")

n = write_ledger()
log(f"Done: {n['PASS']} PASS / {n['WARN']} WARN / {n['FAIL']} FAIL")
LOG.close()
