# Review 58. Trial 3 M4 under Loma Prieta XY

**The 5.5 s window converged. All 22 numerical screens stayed within their limits, but eight of ten separate reference checks exceeded one.** No all-member acceptance follows. The most important findings are the net RC shear reference, the combined coupling and plate checks, and the six storey-25 column ends. No other Trial 3 history enters these results.

[Reviewed Word report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_58/Depth650_Review_58.docx) • [Excel workbook](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_58/Depth650_Review_58.xlsx) • [All 16 tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_58) • [Original histories, reports and figures](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1_7acaad769cdb.zip) • [Verification receipt](Archive.json)

## What the numbers mean

This is M4 with the [Trial 3 schedule](../20261230_REVIEW57/README.md), 36 steel braces and 20 Maxwell dampers on storey 13. The eight-motion ranking identified this interval from the earlier P36 beam screen. The new result cannot rank the other layouts or establish full-record performance. Station times below refer to the original record.

| Quantity | Governing result | Interpretation |
| --- | ---: | --- |
| Drift X and Y | 0.72062% and 0.91472% | Storeys 17 and 22, inside the project 2.5% screen |
| Beam shear with concurrent torsion | 0.76357 | Beam 471, storey 22. Receiver 321 gives 0.68451 across 28 installed receivers |
| Column shear and confined core strain | 0.51516 and 0.14136 | Distinct from the gross axial reference of 1.25197 at column 1010 |
| Sampled column axial and biaxial bending | 1.22619 | Column 193 end J at 9.795 s. The other flagged columns are 199, 195, 200, 197 and 194, all at storey 25 |
| Wall and plate shear | 0.66399 and 0.29033 | Whole pier and steel layer have separate peaks |
| Net RC shear stress | 1.58112 | Storey 2, 8.360 s. 56 cuts on 55 piers reached or exceeded the stress reference |
| Plate interaction | 1.16410 | Storey 1, 8.420 s. Six of 375 cuts exceeded the reference in the all-state recovery |
| Coupling hinge rotation | 0.17196 | Beam 594, 6.019 mrad. 79 of 100 hinges entered the reported yield state |
| Diagonal shear and sampled combined action | 1.14944 and 1.43926 | 82 shear and 83 combined references above one. Beams 594 and 715 govern respectively |
| Brace nominal compression and tension | 1.07719 and 1.02114 | Braces 1289 and 1243. Deformation screens stayed within limits |
| Damper force and terminal travel with margins | 0.72613 and 0.31734 | Device 710013. Raw peaks of 1,705.54 kN at 9.170 s and 22.82 mm at 9.685 s occurred separately |

The 29,495 check rows reduce to 32 maxima in M4Peaks58. The local summary shows seven references over unity and one rounded to 1.000. The full nominal hinge shear ratio is 1.00001667. A yield flag and a strict force excess use different tests. The separate reduced diagonal reference uses 0.87 of nominal shear. Supplemental all-step results and sampled interactions do not enter the original 32 maxima.

The automatic Word summary counted obsolete brace state labels. The corrected Word copy uses the force ratios already in the original Excel workbook. Eight braces reached 95% of nominal compression resistance and four reached 95% of nominal tension resistance. Six and two respectively reached 100%. Do not infer buckling damage or fracture from crossing an axial reference. The original Office files are retained in the ZIP for traceability. Use the reviewed Word copy here or under **Reports and sources** in the T3 Studios.

## Equilibrium and coverage

At record time 7.675 s the governing storey 6 pier carried −20,553.45 kN in total. The plate contributed −5,789.90 kN, the net RC contributed −14,763.55 kN and the link contributed zero. The 28.17% plate fraction applies only at that cut and instant. The maximum signed shear imbalance over 848,250 state–cut pairs was 1.46 × 10⁻¹¹ kN. The assumed common motion of the layers gives ideal bond. Balance cannot establish physical transfer or buckling restraint. Three of the original above-unity comparisons assign all shear to gross concrete and bars. The net RC comparison uses the recorded share.

The accepted clock spans 4.355–9.855 s, part 1 of Loma Prieta XY. The controller progress file ended at 5.4975 s elapsed. The final recorder, energy account and termination receipt agree on 5.5000 s. There were 2,261 accepted steps plus gravity equilibrium at time zero and 61 bisections, with tolerance 10⁻⁷ m throughout. The maximum relative energy imbalance was 0.00481%. The archived member histories have 276 simultaneous frame samples. They cannot exclude a higher interaction between samples. The end-force screen found 61 exceedances among 248,400 column end-time points.

Dynamic joint response, internal piston travel and independent device sign verification remain open. The model retains the reduced beam axial stiffness factor of 10⁻⁵. Direct receiver actions, the elastic zero-residual sensitivity and the other building variants remain distinct. Both Studio models and the Revit IFC match the hashes in Review 57. No native Revit or ETABS change is implied. Source EDB and original design workbook identity have not been independently established here. Full dead plus live gravity, seismic weight and transient preload remain distinct. No native equivalence, experimental validation, code compliance or construction acceptance is claimed.

## Offline tools

| File | Purpose |
| --- | --- |
| [cuts58.py](cuts58.py) | Check six signed action components, recover plate and net RC references and compare diagonal shear and hinge rotations |
| [members58.py](members58.py) | Recover beam, receiver, column, brace and device tables. See [methods](M4Methods58.md) |
| [stage58.py](stage58.py) | Reproduce the local archive under the original hashes. No network access or new analysis |
| [review58.py](review58.py) | Reconcile the native check rows and assemble a separate reviewed copy in a fresh directory |
| [verify58.py](verify58.py) | Check the published digests, receipt, tables, Excel ratios and corrected Word narrative offline |

Run `python -B -X utf8 docs/validation/20261231_REVIEW58/verify58.py` from the repository root. Recovery scripts require the original local output tree and project helpers. The public files omit source records, model inputs and the receiver node column. The [evidence manifest](Evidence.csv) records SHA-256 values. Python and Markdown use LF for comparison across platforms.
