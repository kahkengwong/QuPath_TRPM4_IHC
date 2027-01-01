# QuPath quantification of TRPM4 immunohistochemistry

This repository applies QuPath to the TRPM4 immunohistochemistry (IHC) images in Wong KK and Hussain FA, *PLOS One* 2020;15(6):e0233884 ([doi:10.1371/journal.pone.0233884](https://doi.org/10.1371/journal.pone.0233884)). I scored the TRPM4 staining manually for that paper. Here, QuPath scores the same figure panels, and I compare its results with the manual frequency and intensity scores printed on Fig 4. The positivity threshold was set on control tissues before any test panel was scored.

## Images

| File | Content | Pixel size |
|---|---|---|
| `images/TRPM4_Fig2.tif` | Fig 2: appendix (positive control, panel B) and two breast cancers with high TRPM4 (panels C, D) | 0.591 µm, from the 50 µm scale bars |
| `images/TRPM4_Fig4.tif` | Fig 4: appendix (A), normal breast tissue (B, C), and breast cancers with manual scores (D-L) | 0.302 µm, from the 25 µm scale bars |

Both figures were downloaded at original size from the journal and are reused under the CC BY 4.0 licence of the paper.

## Pipeline

The pipeline has four Parts. Part 2 runs QuPath on Windows, and the other three run in Python.

| Part | Script | Runs in | Output folder | Description |
|---|---|---|---|---|
| 1 | `Part1_Panels_code.py` | WSL2 or Linux (Python 3) | `Part1_Panels/` | Finds the panels, measures the scale bars, and draws one analysis region per panel clear of labels and scale bars. Writes the pre-specified readings and the QuPath scripts |
| 2 | `Part2_QuPath_run.ps1` | Windows PowerShell (QuPath 0.7.1) | `Part2_QuPath/` | Estimates the stain vectors of each figure, runs QuPath positive cell detection in each region, and exports one row per cell |
| 3 | `Part3_Agreement_code.py` | WSL2 or Linux (Python 3) | `Part3_Agreement/` | Sets the positivity threshold and its bootstrap CI on the negative controls, checks the controls, and compares QuPath with the manual scores |
| 4 | `Part4_Validation_code.py` | WSL2 or Linux (Python 3) | `Part4_Validation/` | Draws close-ups of the cell calls and Bland-Altman plots. Fits cell-level mixed models with permutation and simulation controls |

Each Part writes a log and a guardrail ledger with PASS, WARN, or FAIL for each check, and stops at the first FAIL. Figures are saved as SVG and PNG, and the data behind each figure are in the Part's Excel workbook.

## How to run

I ran the pipeline with QuPath 0.7.1 on Windows 11 and Python 3.14 in WSL2.

```bash
# Step 1. WSL2, from the repository root
python3 -m venv ~/venv_qupath && source ~/venv_qupath/bin/activate
pip install numpy pandas pillow scipy matplotlib openpyxl statsmodels
python3 Part1_Panels_code.py
```

```powershell
# Step 2. Windows PowerShell, from the repository root
powershell -ExecutionPolicy Bypass -File .\Part2_QuPath_run.ps1
```

```bash
# Steps 3 and 4. WSL2, from the repository root
python3 Part3_Agreement_code.py
python3 Part4_Validation_code.py
```

## Controls

| Control | Panels or data | Check |
|---|---|---|
| Negative controls | Fig 4B and 4C | 5% positive cells or fewer, also when each is scored with the threshold from the other control (leave-one-out). |
| Positive controls | Fig 4A and Fig 2B (appendix glands) | Higher positive % than either negative control. |
| Positive references | Fig 2C and 2D | Breast cancers with high TRPM4 in the paper. |
| Planted DAB | Negative-control cells | 40% of cells are given high DAB values, and scoring must return 40% positive. |
| Planted panel region | A region drawn over a whole panel, including its label | Must be caught by the label check. |
| Threshold uncertainty | Fig 4B and 4C | The threshold is bootstrapped 2,000 times within each negative control. The frequency comparison is repeated at both ends of its 95% CI. |
| Default threshold | All panels | Positive % is also reported at the QuPath default of 0.2 as a sensitivity analysis. |
| Slope recovery (Part 4) | 40 simulated data sets with a known slope | The mixed model must recover the slope. |
| False-positive rate (Part 4) | 40 simulated data sets with no grade effect | Reported for the mixed model and for a regression that treats cells as independent. |
| Consistency with Part 3 (Part 4) | Bland-Altman values | Must match those from Part 3. |

## Limitations

| Topic | Limitation |
|---|---|
| Image source | The images are single microscope fields resized for publication. In the paper, I scored whole tissue microarray cores. |
| Panel selection | The panels were chosen for the paper to illustrate each grade. Agreement is likely higher than on a random set of cores. |
| Cell types | The manual frequency counts tumour cells only. Stromal and inflammatory cells in each region lower the QuPath positive %. |
| Threshold | The threshold is set in Fig 4. Unstained cells in the positive controls, mostly from Fig 2B, have lower DAB OD than the Fig 4 negative-control cells (peaks near 0.01 and 0.05). The threshold is therefore conservative for Fig 2. |
| Nucleus detection | Some pale tumour nuclei are not detected (Fig 4H close-up). Detection was checked visually on the close-ups but not against a manual nucleus count. |
| Measurement area | `Cell: DAB OD mean` covers the nucleus and 5 µm around it. In large tumour cells, part of the membrane may lie beyond this and be missed. |
| Sample size | With nine scored panels, the agreement statistics are descriptive. |
| Part 4 | Part 4 was added after Part 3, and its results are reported as observed. |
| Fig 4J label | The figure gives 70%, but the Results text of the paper gives 50% for this fibroadenoma. I used the figure label. Setting it to 50% does not change its rank or any Spearman result. |

## Limitations

- The images are single microscope fields resized for publication. In the paper, I scored whole tissue microarray cores.
- The panels were chosen for the paper to illustrate each grade. Agreement on these examples is likely to be higher than on a random set of cores.
- The manual frequency counts tumour cells only. Each region also contains stromal and inflammatory cells, which lowers the QuPath positive %.
- The threshold is set in Fig 4. Unstained cells in the positive controls, mostly from Fig 2B, have lower DAB OD than the Fig 4 negative-control cells (peaks near 0.01 and 0.05). The threshold is therefore conservative for Fig 2.
- Some pale tumour nuclei are not detected (see the Fig 4H close-up). Detection was checked visually on the close-ups but not against a manual nucleus count.
- Cell: DAB OD mean covers the nucleus and 5 µm around it. In large tumour cells, part of the membrane may lie beyond this and be missed.
- With nine scored panels, the agreement statistics are descriptive.
- Part 4 was added after Part 3, and its results are reported as observed.
- Fig 4J is labelled 70% in the figure, but the Results text of the paper gives 50% for this fibroadenoma. I used the figure label. Setting it to 50% does not change its rank or any Spearman result.

## Results

QuPath DAB intensity ranked the tumour panels in the same order as the published intensity grades. No single threshold reproduced the published frequencies. All guardrails passed.

Below, "Fig 2" and "Fig 4" always refer to the figures of the paper.

### Analysis regions

Part 1 drew one region in each of the 15 panels, leaving out the panel letter, the score box, and the scale bar. I did not analyse Fig 2A, which is a low-power view of the area shown in Fig 2B. The 11 cells under the green arrow in Fig 2C were also left out.

![Analysis regions](Part1_Panels/Part1_Panels_overlay.png)

**Analysis regions.** Black outlines mark the regions in Fig 2 (left) and Fig 4 (right). The grey dashed box marks the green arrow in Fig 2C.

### Controls and threshold

The estimated haematoxylin vectors differed from the QuPath default by 15° (Fig 2) and 15° (Fig 4), and the DAB vectors by 10° and 8°. The threshold was the 99th percentile of the 331 negative-control cells, a Cell: DAB OD mean of 0.105 (bootstrap 95% CI 0.090 to 0.122). At this threshold: (i) the negative controls Fig 4B and 4C had 1.0% and 1.5% positive cells, with the same values in the leave-one-out check; (ii) the positive controls Fig 4A and Fig 2B had 50.7% and 48.2%; (iii) the high-TRPM4 tumours Fig 2C and 2D had 72.5% and 49.6%; and (iv) the planted control returned 40.5% positive cells, compared with the 40% planted.

The negative-control cells form a narrow peak near 0.05. Test-panel cells spread from near zero to above 0.4, and 36.7% of them lie between the calibrated threshold and the QuPath default. Each negative-control cell is worth 0.5% to 0.7% of its panel. The leave-one-out check can therefore detect only clear failures.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_DABhist.png" width="600" alt="DAB OD distribution"></p>

**DAB OD distribution.** Cell: DAB OD mean in the negative controls (purple), positive controls (green), and test panels (grey). The dashed line is the calibrated threshold (0.105), the grey band is its 95% CI, and the dotted line is the QuPath default (0.2).

### Cell calls

The cell maps give an overview of all 15 regions. The close-ups below show five of them at full size.

![Cell maps](Part3_Agreement/Part3_Agreement_cellmaps.png)

**Cell maps.** Green dots are positive cells and purple dots are negative cells at the calibrated threshold. Each panel title gives the positive % and the number of cells.

### Close-ups

Each close-up shows the original panel beside the QuPath calls. Dots mark nucleus centres.

![Fig 2B close-up](Part4_Validation/Part4_Validation_closeup_Fig2B.png)

**Fig 2B, positive control (appendix).** The gland epithelium is positive, and the lymphoid cells around it are negative (48.2% positive).

![Fig 4B close-up](Part4_Validation/Part4_Validation_closeup_Fig4B.png)

**Fig 4B, negative control (normal breast tissue).** Two of 196 cells (1.0%) are positive.

![Fig 4D close-up](Part4_Validation/Part4_Validation_closeup_Fig4D.png)

**Fig 4D, manual 30% and weak.** Tumour cells with faint brown staining are called positive, and stromal cells are negative (38.6% positive).

![Fig 4H close-up](Part4_Validation/Part4_Validation_closeup_Fig4H.png)

**Fig 4H, manual 100% and strong.** The stained tumour cells are positive. Negative calls cluster in the pale area at the lower right, where small unstained cells lie (79.4% positive).

![Fig 4K close-up](Part4_Validation/Part4_Validation_closeup_Fig4K.png)

**Fig 4K, manual 80% and strong.** The stained tumour cells on the left are positive, and the stroma on the right is negative. This stroma brings the positive % of the region (48.4%) below the manual tumour-cell frequency.

### Intensity

The mean DAB OD of QuPath-positive cells rose from the weak to the moderate to the strong panels (Spearman rho 0.94, exact p = 0.002; exact one-sided Jonckheere-Terpstra p = 0.0008; n = 9). The three groups did not overlap: weak panels ranged from 0.12 to 0.13, both moderate panels were about 0.15, and strong panels ranged from 0.19 to 0.40. A Jonckheere-Terpstra p of 0.0008 equals 1/1,260, the smallest value possible with 1,260 arrangements. It means the grades separated completely.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_intensity.png" width="440" alt="Intensity"></p>

**Intensity.** Mean DAB OD of QuPath-positive cells in each tumour panel of Fig 4, grouped by the published intensity. Black lines mark the group medians. The plot title shows the Jonckheere-Terpstra p rounded to three decimals.

### Cell-level mixed model

Cells from the same panel share staining and imaging conditions and are not independent. I therefore fitted a linear mixed model with a random intercept for each panel to the 1,116 QuPath-positive cells in the nine tumour panels: (i) DAB OD rose by 0.073 per grade (95% CI 0.023 to 0.123; Wald p = 0.004); (ii) an exact permutation test over all 1,260 ways of assigning the grades to the panels gave p = 0.0008, again the smallest possible value; and (iii) 54% of the variance lay between panels, and the published grade explained 48% of this between-panel variance.

This model uses positive cells only, whose values all lie above the threshold. A second model on all 1,856 cells gave a smaller slope of 0.053 per grade (95% CI 0.014 to 0.092; permutation p = 0.004). The Spearman, Jonckheere-Terpstra, and mixed model tests all rest on the same nine panels and are not independent confirmations.

Both simulation controls used the panel sizes and variances of the fitted model: (i) with a planted slope of 0.05, the mean estimate was 0.049, and the 95% CI contained 0.05 in 39 of 40 data sets; and (ii) with no grade effect, the mixed model gave p < 0.05 in 5 of 40 data sets, compared with 31 of 40 for a regression that treats cells as independent. The Wald p of the mixed model may therefore be somewhat liberal with nine panels, and the permutation p is the one to rely on. These simulations use normally distributed data. They check the code and the effect of clustering, but not robustness to the skewed and uneven spread of the real panels.

<p align="center"><img src="Part4_Validation/Part4_Validation_MixedModel.png" width="760" alt="Mixed model"></p>

**Cell-level mixed model.** The left panel shows the DAB OD of QuPath-positive cells in each tumour panel, with the model fit and its 95% CI. Boxes span the quartiles, and whiskers span the 5th to 95th percentiles. The right panel shows the share of null data sets with p < 0.05 for the cell-level regression and the mixed model. The dashed line marks 5%.

### Frequency

Neither threshold reproduced the manual frequencies: (i) at the calibrated threshold, tumour panels had 26% to 85% positive cells, and the ranking partly followed the manual frequency (Spearman rho 0.68, exact p = 0.047); (ii) this ranking depended on the threshold, with rho of 0.27 and 0.75 at the two ends of its 95% CI; and (iii) at the QuPath default of 0.2, the ranking followed the manual frequency (rho 0.85, p = 0.006), but the three weak panels (D, E, and J) had 0% to 1.3% positive cells, compared with manual frequencies of 30% to 80%.

The calibrated threshold was set on pale normal breast tissue and also counts weakly stained cells. The default threshold counts mainly moderately and strongly stained cells. Its ranking therefore follows intensity as much as frequency.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_scatter.png" width="460" alt="Frequency"></p>

**Frequency.** QuPath positive % at the calibrated threshold, compared with the published frequency for the tumour panels of Fig 4. Grey shades show the manual intensity, and open purple circles are the negative controls. The dashed line marks equal values.

### Agreement with the manual frequency

At the calibrated threshold, QuPath gave values 22.2 percentage points below the manual frequency on average, with 95% limits of agreement from -61.4 to 17.0. The largest gaps were in Fig 4E (-54.1) and 4G (-42.9). At the QuPath default, the mean difference was -60.4. The lower limit there (-102.5) falls below -100, which cannot occur. Normal-based limits fit poorly when most differences come from a fixed bias.

<p align="center"><img src="Part4_Validation/Part4_Validation_BlandAltman.png" width="760" alt="Bland-Altman"></p>

**Bland-Altman plots.** The difference between QuPath and the manual frequency (y-axis), compared with their mean (x-axis), at the calibrated threshold (left) and the QuPath default (right). Solid lines mark the mean difference, and dashed lines mark the 95% limits of agreement.

Full results are in `Part3_Agreement/Part3_Agreement_results.xlsx` and `Part4_Validation/Part4_Validation_results.xlsx`, with the data behind each plot in its own sheet.

## Citation

Wong KK, Hussain FA. TRPM4 is overexpressed in breast cancer associated with estrogen response and epithelial-mesenchymal transition gene sets. *PLOS One* 2020;15(6):e0233884.
