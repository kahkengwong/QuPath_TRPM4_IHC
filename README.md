# QuPath quantification of TRPM4 immunohistochemistry

This repository applies QuPath to the TRPM4 immunohistochemistry (IHC) images in Wong KK and Hussain FA, *PLOS One* 2020;15(6):e0233884 ([doi:10.1371/journal.pone.0233884](https://doi.org/10.1371/journal.pone.0233884)). In that paper, I scored the TRPM4 staining manually. Here, QuPath scores the same figure panels, and its results are compared with the manual frequency and intensity scores printed on Fig 4. The positivity threshold was fixed on control tissues before any test panel was scored.

## Images

| File | Content | Pixel size |
|---|---|---|
| `images/TRPM4_Fig2.tif` | Fig 2: appendix (positive control, panel B) and two breast cancers with high TRPM4 (panels C, D) | 0.591 µm, from the 50 µm scale bars |
| `images/TRPM4_Fig4.tif` | Fig 4: appendix (A), normal breast tissue (B, C), and breast cancers with manual scores (D-L) | 0.302 µm, from the 25 µm scale bars |

Both figures were downloaded at original size from the journal and are reused under the CC BY 4.0 licence of the paper.

## Pipeline

The pipeline has four Parts. Parts 1, 3, and 4 run in Python, and Part 2 runs QuPath on Windows.

| Part | Script | Runs in | Output folder | Description |
|---|---|---|---|---|
| 1 | `Part1_Panels_code.py` | WSL2 or Linux (Python 3) | `Part1_Panels/` | Finds the panels and measures the scale bars. Defines one analysis region per panel that avoids labels and scale bars. Writes the pre-specified readings and the QuPath scripts |
| 2 | `Part2_QuPath_run.ps1` | Windows PowerShell (QuPath 0.7.1) | `Part2_QuPath/` | Runs QuPath positive cell detection in every region through the QuPath console and exports one row per cell |
| 3 | `Part3_Agreement_code.py` | WSL2 or Linux (Python 3) | `Part3_Agreement/` | Sets the positivity threshold on the negative controls, checks the controls, scores each region, and compares QuPath with the manual scores |
| 4 | `Part4_Validation_code.py` | WSL2 or Linux (Python 3) | `Part4_Validation/` | Draws close-ups of the cell calls and Bland-Altman plots. Fits a cell-level mixed model of DAB OD on manual intensity, with a permutation test and simulation controls |

Each Part writes a log (`*_log.txt`) and a guardrail ledger (`*_guardrails.txt`) with PASS, WARN, or FAIL for each check. A Part stops at the first FAIL. Figures are saved as SVG and PNG, and the plotted data for each figure are in a sheet of the Part's Excel workbook.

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

## Settings

- Stain vectors: QuPath default H-DAB, with background 255 255 255.
- Cell detection: positive cell detection on haematoxylin OD, with requested pixel size 0.6 µm, detection threshold 0.1, and cell expansion 5 µm. Cells are scored on Cell: DAB OD mean.
- Positivity threshold: the 99th percentile of Cell: DAB OD mean over all cells in the two negative controls (Fig 4B and 4C, normal breast tissue scored negative in the paper).
- The readings that decide whether the comparison is reported are listed in `Part1_Panels/Part1_Panels_prespecified.txt`. Part 1 writes this file before QuPath is run.

## Controls

- **Negative controls.** Fig 4B and 4C. Each is also scored with the threshold taken from the other control (leave-one-out) and must have 5% positive cells or fewer.
- **Positive controls.** Fig 4A and Fig 2B (appendix glands). Both must have a higher positive % than either negative control.
- **Positive references.** Fig 2C and 2D, the breast cancers described in the paper as having high TRPM4 expression.
- **Planted control for scoring.** In the negative-control cells, 40% are given high DAB values, and the scoring step must return 40% positive.
- **Planted control for regions.** A region drawn over a whole panel, including its label, must be caught by the label check.
- **QuPath default threshold.** As a sensitivity analysis, positive % is also reported at the QuPath default threshold of 0.2.
- **Technical control (Part 4).** The Bland-Altman values recomputed in Part 4 must match those from Part 3.
- **Planted control for the mixed model.** In 40 simulated data sets with a known slope, the model must recover the slope.
- **Null control for the mixed model.** In 40 simulated data sets with no grade effect, the share with p < 0.05 is reported for the mixed model and for a regression that treats cells as independent.

## Limitations

- The images are single microscope fields resized for publication. In the paper, I scored whole tissue microarray cores.
- The manual frequency is the percentage of tumour cells. Each analysis region also contains stromal and inflammatory cells, which lowers the QuPath positive %.
- Some pale tumour nuclei are not detected (see the Fig 4H close-up).
- With nine scored panels, the agreement statistics are descriptive.
- Part 4 was added after Part 3, and its results are reported as observed.
- Fig 4J is labelled 70% in the figure, but the Results text of the paper gives 50% for this fibroadenoma. I used the figure label.

## Change from version 1

Version 1 of this repository (commit 1468cbe) detected nuclei on optical density sum. The close-ups added in Part 4 showed that this setting also detected brown membranes and cytoplasm as nuclei, mainly in the strongly stained panels. Version 2 detects nuclei on haematoxylin OD. I chose this setting by checking where the detections fell on zoomed crops of Fig 4B, 4D, and 4H for six candidate settings. The choice rested on whether detections fell on nuclei, and agreement with the manual scores played no part in it. Cell positions now mark nucleus centres. The calibration rule, controls, readings, and statistics did not change. The version 1 results remain in the commit history.

## Results

QuPath reproduced the published intensity grades. No single threshold reproduced the published frequencies. All guardrails passed.

In this section, "Fig 2" and "Fig 4" always refer to the figures of the paper.

### Analysis regions

Part 1 drew one analysis region in each of the 15 panels. Each region leaves out the panel letter, the box with the manual scores, and the scale bar. I did not analyse Fig 2A, which is a low-power view of the area enlarged in Fig 2B. The green arrow in Fig 2C was boxed, and the 11 cells under it were left out.

![Analysis regions](Part1_Panels/Part1_Panels_overlay.png)

**Analysis regions.** Black outlines show the analysis regions in Fig 2 (left) and Fig 4 (right). The grey dashed box marks the green arrow in Fig 2C.

### Controls and threshold

The positivity threshold was the 99th percentile of the 330 negative-control cells, a Cell: DAB OD mean of 0.059. At this threshold: (i) the negative controls Fig 4B and 4C had 1.0% and 1.5% positive cells, with the same values in the leave-one-out check; (ii) the positive controls Fig 4A and Fig 2B had 47.6% and 46.7%; (iii) the two tumours with high TRPM4 in Fig 2 had 69.0% (2C) and 41.2% (2D); and (iv) the planted control returned 40.5% positive cells against the 40% planted.

The negative-control cells form a narrow peak just above zero. Test-panel cells spread from near zero to above 0.4, and many of them lie between the calibrated threshold and the QuPath default. The positive controls also have a peak below zero, which comes mainly from the unstained lymphoid cells in Fig 2B.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_DABhist.png" width="600" alt="DAB OD distribution"></p>

**DAB OD distribution.** Cell: DAB OD mean in the negative controls (purple), positive controls (green), and test panels (grey). The dashed line is the calibrated threshold (0.059), and the dotted line is the QuPath default (0.2).

### Cell calls

The cell maps give an overview of the calls in all 15 regions. The close-ups below show five of them at full size.

![Cell maps](Part3_Agreement/Part3_Agreement_cellmaps.png)

**Cell maps.** QuPath cell calls at the calibrated threshold in all 15 regions. Green dots are positive cells, and purple dots are negative cells. Each panel title gives the positive % and the number of cells.

### Close-ups

Each close-up shows the original panel next to the QuPath calls. Dots mark nucleus centres.

![Fig 2B close-up](Part4_Validation/Part4_Validation_closeup_Fig2B.png)

**Fig 2B, positive control (appendix).** The epithelial cells of the glands are positive, and the lymphoid cells around them are negative (46.7% positive).

![Fig 4B close-up](Part4_Validation/Part4_Validation_closeup_Fig4B.png)

**Fig 4B, negative control (normal breast tissue).** Two of 195 cells (1.0%) are positive.

![Fig 4D close-up](Part4_Validation/Part4_Validation_closeup_Fig4D.png)

**Fig 4D, manual 30% and weak.** Positive calls fall on tumour cells with faint brown staining, and stromal cells are negative (39.9% positive).

![Fig 4H close-up](Part4_Validation/Part4_Validation_closeup_Fig4H.png)

**Fig 4H, manual 100% and strong.** The stained tumour cells are positive. Negative calls cluster in the pale area at the lower right, where small unstained cells lie (78.7% positive).

![Fig 4K close-up](Part4_Validation/Part4_Validation_closeup_Fig4K.png)

**Fig 4K, manual 80% and strong.** The tumour cells on the left are positive, and the stroma on the right is negative. This stroma lowers the positive % of the region (43.2%) below the manual tumour-cell frequency.

### Intensity

The mean DAB OD of QuPath-positive cells rose from the weak to the moderate to the strong panels (Spearman rho 0.94, p = 0.0002; exact one-sided Jonckheere-Terpstra p = 0.0008; n = 9). The three groups did not overlap: weak panels ranged from 0.07 to 0.10, both moderate panels were about 0.12, and strong panels ranged from 0.15 to 0.39.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_intensity.png" width="440" alt="Intensity"></p>

**Intensity.** Mean DAB OD of QuPath-positive cells in the tumour panels of Fig 4, grouped by the published manual intensity. Black lines mark the group medians. The plot title gives the Jonckheere-Terpstra p rounded to three decimals.

### Cell-level mixed model

Cells from the same panel share staining and imaging conditions. They are therefore not independent observations. A linear mixed model with a random intercept for each panel tested the intensity trend in the 1,153 QuPath-positive cells of the nine tumour panels: (i) DAB OD rose by 0.077 per grade step (95% CI 0.022 to 0.133; Wald p = 0.007); (ii) an exact permutation test, which refits the model for all 1,260 ways of assigning the published grades to the nine panels, gave p = 0.0008; and (iii) 56% of the DAB OD variance lay between panels, and the published grade explained 45% of this between-panel variance.

Both simulation controls used the panel sizes and variance components of the fitted model: (i) with a planted slope of 0.05, the mean estimate was 0.050, and the 95% CI contained 0.05 in 38 of 40 data sets; and (ii) with no grade effect, the mixed model gave p < 0.05 in 2 of 40 data sets. A regression that treats cells as independent gave p < 0.05 in 31 of 40 of these null data sets, and p = 5 x 10^-73 on the real data.

<p align="center"><img src="Part4_Validation/Part4_Validation_MixedModel.png" width="760" alt="Mixed model"></p>

**Cell-level mixed model.** Left, DAB OD of QuPath-positive cells in each tumour panel (boxes span the quartiles, and whiskers the 5th to 95th percentiles), with the mixed model fit and its 95% CI. Right, share of null simulated data sets with p < 0.05 for a cell-level regression and for the mixed model. The dashed line marks 5%.

### Frequency

Neither threshold reproduced the manual frequencies: (i) at the calibrated threshold, tumour panels had 29% to 84% positive cells, and the ranking did not follow the manual frequency (Spearman rho 0.50, p = 0.17); and (ii) at the QuPath default of 0.2, the ranking followed the manual frequency (rho 0.86, p = 0.003), but the three weak panels (D, E, and J) had 0% positive cells against manual frequencies of 30% to 80%.

The calibrated threshold was set on pale normal breast tissue and also counts weakly stained cells. By contrast, the default threshold counts mainly moderately and strongly stained cells. Its ranking therefore follows intensity as much as frequency.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_scatter.png" width="460" alt="Frequency"></p>

**Frequency.** QuPath positive % at the calibrated threshold against the published manual frequency for the tumour panels of Fig 4. Grey shades show the manual intensity, and open purple circles are the negative controls. The dashed line marks equal values.

### Agreement with the manual frequency

At the calibrated threshold, QuPath gave values 19.9 percentage points lower than the manual frequency on average, with 95% limits of agreement from -59.6 to 19.7. The largest gaps were in Fig 4E (-51.4) and 4K (-36.8). At the QuPath default, the mean difference was -65.8, with limits from -105.8 to -25.7.

<p align="center"><img src="Part4_Validation/Part4_Validation_BlandAltman.png" width="760" alt="Bland-Altman"></p>

**Bland-Altman plots.** Difference between QuPath and the manual frequency against their mean, at the calibrated threshold (left) and at the QuPath default (right). Solid lines mark the mean difference, and dashed lines the 95% limits of agreement.

Full results are in `Part3_Agreement/Part3_Agreement_results.xlsx` and `Part4_Validation/Part4_Validation_results.xlsx`. Each plot has its plotted data in a sheet of these workbooks.

## Citation

Wong KK, Hussain FA. TRPM4 is overexpressed in breast cancer associated with estrogen response and epithelial-mesenchymal transition gene sets. *PLOS One* 2020;15(6):e0233884.
