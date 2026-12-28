# Taper17 M1 elastic review

[Report and tables](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_M0_FVD/README.md) · [Earlier 17-window P36 report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/e1e57292/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_M0_FVD)

Run `python -B docs/validation/20261228_TAPER20/M1Review/verify21.py` at the project root. The verifier uses the archived tables and digests and starts no solver. The scripts for producing new data use sibling study folders in the local workspace.

## What changed

All 13 M1 stages completed. [Gravity](Dual/Gravity.csv) equilibrated on 32 supports. [Loaded spectra](Dual/MRSM.csv) show M1 peak ULS drift of 0.5482% X and 0.6553% Y and SLS drift of 0.1079% X and 0.1324% Y. The six SLS cases and 48-mode data are archived here with a relative path to the mode shapes. The M1 ULS and first-order actions are in [Taper17](../Taper17). Signed contributions to CQC include constraints. Column and wall percentages alone need not sum to 100%.

[Frame results](FrameMethods.csv) use 41 grouped actions per layout including 16 independent frame actions. The two M0 ESM flags remain on the original candidate. M1 beam 402 at floor 14 governs the link envelope at 0.999750. A [fixed-force sensitivity](LinkSensitivity.csv) changes the middle spacing from 250 to 200 mm for this zone, giving 0.799800. [M1 floor 20 trials](BarTrials/Trial.csv) use the same two zones as M0. The trial with four Ø40 bars per face and six-leg Ø12 links at 300 mm has two link exceedances. No trial was installed.

[Elastic screens](Elastic/ByMethod.csv) cover 225 pier-storeys and 100 coupling beams per model and 20 CHS braces in M1. Read [assumptions](Elastic/Assumptions.csv) with the results. The 100 short pier-storeys per layout require separate geometry review. The full 4.8415 m CHS workpoint check uses K = 1. The 210 GPa model and 200 GPa strength assumptions remain distinct. Composite transfer, buckling restraint, anchorage and joint detailing require independent checks.

## Isolated M6 comparison

The first 1.0 attempt stopped in gravity setup when a second OpenMP runtime initialized. It produced no accepted transient step. The replacement [Study21 watcher](Axial/global_pair.py) matches Studio's sequential MKL environment, refuses duplicate launches and checks the original [XY](Axial/XY.json) and [YX](Axial/YX.json) inputs. The new [XY run](Axial/XY_started.json) completed gravity and began transient analysis. Its only numerical change is the axial multiplier. The 40 dampers retain Cd 5,200. YX follows after XY and a new memory check. These are P36 short windows. Neither a final axial comparison nor a Taper17 NLTHA pass is available.
