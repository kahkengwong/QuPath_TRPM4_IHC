# QuPath quantification of TRPM4 immunohistochemistry

This repository quantifies TRPM4 immunohistochemistry (IHC) with QuPath in the published figures of Wong KK and Hussain FA, *PLOS One* 2020;15(6):e0233884 ([doi:10.1371/journal.pone.0233884](https://doi.org/10.1371/journal.pone.0233884)). The QuPath results are compared with the manual frequency and intensity scores printed on Fig 4 of the paper. The QuPath settings and the positivity threshold are fixed on control tissues before the test panels are scored.

## Images

| File | Content | Pixel size |
|---|---|---|
| `images/TRPM4_Fig2.tif` | Fig 2: appendix (positive control, panel B) and two breast cancers with high TRPM4 (panels C, D) | 0.589 µm, from the 50 µm scale bars |
| `images/TRPM4_Fig4.tif` | Fig 4: appendix (A), normal breast tissue (B, C), breast cancers with manual scores (D-L) | 0.302 µm, from the 25 µm scale bars |

Both figures were downloaded at original size from the journal and are reused under the CC BY 4.0 licence of the paper.

## Pipeline

| Part | Script | Runs in | Output folder | What it does |
|---|---|---|---|---|
| 1 | `Part1_Panels_code.py` | WSL2 or Linux (Python 3) | `Part1_Panels/` | Finds the panels, measures the scale bars, defines one analysis region per panel that avoids labels and scale bars, writes the pre-specified readings and the QuPath scripts |
| 2 | `Part2_QuPath_run.ps1` | Windows PowerShell (QuPath 0.7.1) | `Part2_QuPath/` | Runs QuPath positive cell detection in every region through the QuPath console, and exports one row per cell |
| 3 | `Part3_Agreement_code.py` | WSL2 or Linux (Python 3) | `Part3_Agreement/` | Sets the positivity threshold on the negative controls, checks the controls, scores each region, and compares QuPath with the manual scores |

Each Part writes a log (`*_log.txt`) and a guardrail ledger (`*_guardrails.txt`, PASS/WARN/FAIL). A Part stops at the first FAIL. Every figure is saved as SVG and PNG, and its plotted data are in a sheet of the Part's Excel workbook.

## How to run

Tested with QuPath 0.7.1 on Windows 11 and Python 3.14 in WSL2.

```bash
# WSL2, from the repository root
python3 -m venv ~/venv_qupath && source ~/venv_qupath/bin/activate
pip install numpy pandas pillow scipy matplotlib openpyxl
python3 Part1_Panels_code.py
```

```powershell
# Windows PowerShell, from the repository root
powershell -ExecutionPolicy Bypass -File .\Part2_QuPath_run.ps1
```

```bash
# WSL2, from the repository root
python3 Part3_Agreement_code.py
```

## Settings fixed before analysis

- QuPath default H-DAB stain vectors, background 255 255 255.
- Positive cell detection on optical density sum, requested pixel size 0.6 µm, cell expansion 5 µm, scored on Cell: DAB OD mean.
- Positivity threshold: 99th percentile of Cell: DAB OD mean over all cells in the two negative controls (Fig 4B and 4C, normal breast tissue scored negative in the paper).
- The readings that decide whether the comparison is reported are listed in `Part1_Panels/Part1_Panels_prespecified.txt`, which is written before QuPath is run.

## Controls

- **Negative controls.** Fig 4B and 4C. Each is scored with the threshold taken from the other (leave-one-out), and must have at most 5% positive cells.
- **Positive controls.** Fig 4A and Fig 2B (appendix glands). Both must have a higher positive % than either negative control.
- **Positive references.** Fig 2C and 2D, breast cancers described in the paper as having high TRPM4 expression.
- **Planted control (scoring step).** Negative-control cells with 40% replaced by high DAB values must return 40% positive.
- **Planted control (regions).** A region drawn over a whole panel, including its label, must be caught by the label check.
- **QuPath default threshold.** Positive % is also reported at the QuPath default of 0.2 as a sensitivity analysis.

## Limitations

- The images are single microscope fields resized for publication. The manual scores in the paper were made on whole tissue microarray cores.
- The manual frequency is the percentage of tumour cells. Each analysis region also contains stromal and inflammatory cells, which lowers the QuPath positive %.
- Nine panels have manual scores, so the agreement statistics are descriptive.
- Fig 4J is labelled 70% in the figure, while the Results text of the paper gives 50% for this fibroadenoma. The figure label is used.

## Results

QuPath reproduced the published intensity grades. No single threshold reproduced the published frequencies.

- **Controls.** All guardrails passed. At the calibrated threshold (Cell: DAB OD mean 0.045), the negative controls Fig 4B and 4C had 0.9% and 1.5% positive cells. Scored with the threshold from the other control, they had 0.9% and 1.5%. The positive controls Fig 4A and Fig 2B had 60.1% and 58.3%. The two tumours with high TRPM4 in Fig 2 had 76.6% (2C) and 56.6% (2D).
- **Intensity.** The mean DAB OD of QuPath-positive cells rose from weak to moderate to strong panels (Spearman rho 0.94, p = 0.0002; Jonckheere-Terpstra exact one-sided p = 0.0008; n = 9).
- **Frequency.** At the calibrated threshold, 49% to 86% of cells were positive in every tumour panel, and the ranking did not follow the manual frequency (Spearman rho 0.24, p = 0.54). This threshold was set on pale normal breast tissue and counts weakly stained cells. At the QuPath default of 0.2, the ranking followed the manual frequency (rho 0.80, p = 0.009). However, the default threshold counts mainly moderately and strongly stained cells: the three weak panels (D, E, and J) had 0% to 0.8% positive cells against manual frequencies of 30% to 80%. The ranking at 0.2 therefore follows intensity as much as frequency.

Full results are in `Part3_Agreement/Part3_Agreement_results.xlsx`, and the cell-by-cell calls are shown in `Part3_Agreement/Part3_Agreement_cellmaps.png`.

## Citation

Wong KK, Hussain FA. TRPM4 is overexpressed in breast cancer associated with estrogen response and epithelial-mesenchymal transition gene sets. *PLOS One* 2020;15(6):e0233884.
