# M5 coupling beams for the lower-five wall study

The governing scaled shear for each model occurs at the left end of object 719 on storey 4 under X with negative eccentricity. The transferred diagonal schedule provides 4,437.50 kN of design resistance at this location. All 100 openings per model are within that shear screen.

| Model | Peak shear (kN) | Peak shear ratio | Peak midspan ratio | Peak amplified rotation (rad) |
|---|---:|---:|---:|---:|
| L5R40 parent | 3,832.73 | 0.863715 | 0.863462 | 0.007699 |
| A | 3,841.60 | 0.865713 | 0.865459 | 0.007723 |
| B | 3,860.23 | 0.869913 | 0.869657 | 0.007764 |

Each envelope considers six ULS MRSM cases. The script reads 96 signed modal results for every opening in every case, reconstructs the 5% CQC correlation matrix and verifies 20 component channels against each native table. It applies the saved force scale to forces and moments. The reported design rotation uses the saved displacement factor. Rotation, midspan shear and governing end shear can come from different cases. The gravity column is a separate signed midspan response to full dead and live loads.

The strength calculation uses the L5R40 M5 diagonal schedule, mapped by geometry onto each assembly. Both variants have 100 beams measuring 600 × 1,500 mm over a 2,000 mm clear span. For each opening, the nominal shear is twice the steel area in one diagonal group multiplied by 550 MPa and the sine of its angle. The design resistance is 0.87 times nominal. The two prepared parameter files bind the four angle groups, element locations, native Pinching4 parameters and section properties to the individual model and configuration hashes.

These tables address the elastic shear screen only. They do not establish combined-action resistance, nonlinear rotation acceptance or a completed nonlinear run. The separate unloaded TBI proxy removes gravity patterns and omits P–Delta, accidental eccentricity and base shear scaling. Parent periods illustrate the distinction, with 2.212930 s in the unloaded proxy and 2.225754 s in the MRSM model. Both variants still need their own unloaded proxy and runtime check for the existing nonlinear adapter. The parameter files must remain separate from its demand receipts.

## Reproduction

Run in the original study tree using the thesis Python environment. Running without arguments reads completed evidence and prints results. Passing a fresh folder name writes CSV and JSON under this directory. No solver is started.

```powershell
& D:/condaenvs/etabs_env312/python.exe -B -X utf8 ../outputs/Study47/Header/headers47.py
```

`Verified/HeaderSources.csv` lists source hashes relative to each M5 case. The parent case is in `Study40/Lower5/Cases/M5`. Trial cases are in `Study46/BuildPair/EA/{A,B}/Cases/M5`. `Verified/HeaderEnvelope.csv` contains one row per opening and model. The files `AHinges.json` and `BHinges.json` contain offline section parameters, each with the parent bar schedule digest.
