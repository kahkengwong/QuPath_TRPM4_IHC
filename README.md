# QuPath quantification of TRPM4 immunohistochemistry

This repository applies QuPath to the TRPM4 immunohistochemistry (IHC) images in Wong KK and Hussain FA, *PLOS One* 2020;15(6):e0233884 ([doi:10.1371/journal.pone.0233884](https://doi.org/10.1371/journal.pone.0233884)). In that paper, I scored the TRPM4 staining manually. Here, QuPath scores the same figure panels, and its results are compared with the manual frequency and intensity scores printed on Fig 4. The QuPath settings and the positivity threshold were fixed on control tissues before any test panel was scored.

## Images

| File | Content | Pixel size |
|---|---|---|
| `images/TRPM4_Fig2.tif` | Fig 2: appendix (positive control, panel B) and two breast cancers with high TRPM4 (panels C, D) | 0.589 µm, from the 50 µm scale bars |
| `images/TRPM4_Fig4.tif` | Fig 4: appendix (A), normal breast tissue (B, C), and breast cancers with manual scores (D-L) | 0.302 µm, from the 25 µm scale bars |

Both figures were downloaded at original size from the journal and are reused under the CC BY 4.0 licence of the paper.

## Pipeline

The pipeline has three Parts. Parts 1 and 3 run in Python, and Part 2 runs QuPath on Windows.

| Part | Script | Runs in | Output folder | Description |
|---|---|---|---|---|
| 1 | `Part1_Panels_code.py` | WSL2 or Linux (Python 3) | `Part1_Panels/` | Finds the panels and measures the scale bars. Defines one analysis region per panel that avoids labels and scale bars. Writes the pre-specified readings and the QuPath scripts |
| 2 | `Part2_QuPath_run.ps1` | Windows PowerShell (QuPath 0.7.1) | `Part2_QuPath/` | Runs QuPath positive cell detection in every region through the QuPath console and exports one row per cell |
| 3 | `Part3_Agreement_code.py` | WSL2 or Linux (Python 3) | `Part3_Agreement/` | Sets the positivity threshold on the negative controls, checks the controls, scores each region, and compares QuPath with the manual scores |

Each Part writes a log (`*_log.txt`) and a guardrail ledger (`*_guardrails.txt`) with PASS, WARN, or FAIL for each check. A Part stops at the first FAIL. Figures are saved as SVG and PNG, and the plotted data for each figure are in a sheet of the Part's Excel workbook.

## How to run

I ran the pipeline with QuPath 0.7.1 on Windows 11 and Python 3.14 in WSL2.

```bash
# Step 1. WSL2, from the repository root
python3 -m venv ~/venv_qupath && source ~/venv_qupath/bin/activate
pip install numpy pandas pillow scipy matplotlib openpyxl
python3 Part1_Panels_code.py
```

```powershell
# Step 2. Windows PowerShell, from the repository root
powershell -ExecutionPolicy Bypass -File .\Part2_QuPath_run.ps1
```

```bash
# Step 3. WSL2, from the repository root
python3 Part3_Agreement_code.py
```

## Settings fixed before analysis

- Stain vectors: QuPath default H-DAB, with background 255 255 255.
- Cell detection: positive cell detection on optical density sum, with requested pixel size 0.6 µm and cell expansion 5 µm. Cells are scored on Cell: DAB OD mean.
- Positivity threshold: the 99th percentile of Cell: DAB OD mean over all cells in the two negative controls (Fig 4B and 4C, normal breast tissue scored negative in the paper).
- The readings that decide whether the comparison is reported are listed in `Part1_Panels/Part1_Panels_prespecified.txt`. Part 1 writes this file before QuPath is run.

## Controls

- **Negative controls.** Fig 4B and 4C. Each is also scored with the threshold taken from the other control (leave-one-out) and must have 5% positive cells or fewer.
- **Positive controls.** Fig 4A and Fig 2B (appendix glands). Both must have a higher positive % than either negative control.
- **Positive references.** Fig 2C and 2D, the breast cancers described in the paper as having high TRPM4 expression.
- **Planted control for scoring.** In the negative-control cells, 40% are given high DAB values, and the scoring step must return 40% positive.
- **Planted control for regions.** A region drawn over a whole panel, including its label, must be caught by the label check.
- **QuPath default threshold.** As a sensitivity analysis, positive % is also reported at the QuPath default threshold of 0.2.

## Limitations

- The images are single microscope fields resized for publication. In the paper, I scored whole tissue microarray cores.
- The manual frequency is the percentage of tumour cells. Each analysis region also contains stromal and inflammatory cells, which lowers the QuPath positive %.
- With nine scored panels, the agreement statistics are descriptive.
- Fig 4J is labelled 70% in the figure, but the Results text of the paper gives 50% for this fibroadenoma. I used the figure label.

## Results

QuPath reproduced the published intensity grades. No single threshold reproduced the published frequencies. All guardrails passed.

In this section, "Fig 2" and "Fig 4" always refer to the figures of the paper.

### Analysis regions

Part 1 drew one analysis region in each of the 15 panels. Each region leaves out the panel letter, the box with the manual scores, and the scale bar. I did not analyse Fig 2A, which is a low-power view of the area enlarged in Fig 2B. The green arrow in Fig 2C was boxed, and the 11 cells under it were left out.

![Analysis regions](Part1_Panels/Part1_Panels_overlay.png)

**Analysis regions.** Black outlines show the analysis regions in Fig 2 (left) and Fig 4 (right). The grey dashed box marks the green arrow in Fig 2C.

### Controls and threshold

The positivity threshold was the 99th percentile of the 422 negative-control cells, a Cell: DAB OD mean of 0.045. At this threshold: (i) the negative controls Fig 4B and 4C had 0.9% and 1.5% positive cells, with the same values in the leave-one-out check; (ii) the positive controls Fig 4A and Fig 2B had 60.1% and 58.3%; (iii) the two tumours with high TRPM4 in Fig 2 had 76.6% (2C) and 56.6% (2D); and (iv) the planted control returned 40.2% positive cells against the 40% planted.

The negative-control cells form a narrow peak just above zero. Test-panel cells spread from near zero to above 0.4, and many of them lie between the calibrated threshold and the QuPath default. The positive controls also have a peak below zero, which comes mainly from the unstained lymphoid cells in Fig 2B.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_DABhist.png" width="600" alt="DAB OD distribution"></p>

**DAB OD distribution.** Cell: DAB OD mean in the negative controls (purple), positive controls (green), and test panels (grey). The dashed line is the calibrated threshold (0.045), and the dotted line is the QuPath default (0.2).

### Cell calls

The cell maps show which cells QuPath called positive. In the appendix (Fig 2B), the stained glands are green and the lymphoid cells around them are purple. For the tumour panels, the calibrated threshold also calls weakly stained tumour cells positive (e.g., Fig 4D and 4J).

![Cell maps](Part3_Agreement/Part3_Agreement_cellmaps.png)

**Cell maps.** QuPath cell calls at the calibrated threshold in all 15 regions. Green dots are positive cells, and purple dots are negative cells. Each panel title gives the positive % and the number of cells.

### Intensity

The mean DAB OD of QuPath-positive cells rose from the weak to the moderate to the strong panels (Spearman rho 0.94, p = 0.0002; exact one-sided Jonckheere-Terpstra p = 0.0008; n = 9). The three groups did not overlap: weak panels ranged from 0.07 to 0.10, moderate panels from 0.12 to 0.13, and strong panels from 0.15 to 0.39.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_intensity.png" width="440" alt="Intensity"></p>

**Intensity.** Mean DAB OD of QuPath-positive cells in the tumour panels of Fig 4, grouped by the published manual intensity. Black lines mark the group medians. The plot title gives the Jonckheere-Terpstra p rounded to three decimals.

### Frequency

Neither threshold reproduced the manual frequencies: (i) at the calibrated threshold, every tumour panel had 49% to 86% positive cells, and the ranking did not follow the manual frequency (Spearman rho 0.24, p = 0.54); (ii) at the QuPath default of 0.2, the ranking followed the manual frequency (rho 0.80, p = 0.009), but the three weak panels (D, E, and J) had only 0% to 0.8% positive cells against manual frequencies of 30% to 80%.

The calibrated threshold was set on pale normal breast tissue and also counts weakly stained cells. By contrast, the default threshold counts mainly moderately and strongly stained cells. Its ranking therefore follows intensity as much as frequency.

<p align="center"><img src="Part3_Agreement/Part3_Agreement_scatter.png" width="460" alt="Frequency"></p>

**Frequency.** QuPath positive % at the calibrated threshold against the published manual frequency for the tumour panels of Fig 4. Grey shades show the manual intensity, and open purple circles are the negative controls. The dashed line marks equal values.

Full results are in `Part3_Agreement/Part3_Agreement_results.xlsx`. Each plot has its plotted data in a sheet of this workbook.

## Citation

Wong KK, Hussain FA. TRPM4 is overexpressed in breast cancer associated with estrogen response and epithelial-mesenchymal transition gene sets. *PLOS One* 2020;15(6):e0233884.
