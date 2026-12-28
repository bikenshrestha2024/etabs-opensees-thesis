# Taper17 calculation record

The [workbook and report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17/README.md) compare the original P36 Loma Prieta histories and describe the new section inputs. The original Studio campaign remains on its original model identities. Do not count a P36 interval as a Taper17 result.

## Reading a downloaded copy

Run `python -B docs/validation/20261228_TAPER17/verify.py` from the repository root. It uses the Python standard library. No solver or internet access is required after download. The seven case archives in [Evidence](Taper17/Evidence) contain model data, configuration, a gzipped section map and, for M2, M4 and M6, the proposed replacement devices. The M0 gravity archive includes actions, reactions, load paths and displacements. A file manifest inside each ZIP gives the original and included SHA-256 hashes. Paths to the local output root in text fields are represented by `$OUTPUTS` (JSON-escaped native path) or `$OUTPUTS_FWD` (forward slashes). The model payloads are byte-identical to the models analysed. Use the archived configuration for inspection. For a solver run, regenerate the local identities using the builder.

## Reproduction on a fresh workspace

Use the project environment and an empty sibling output directory. Keep the existing Depth650_4000 model exports and their matching InstalledDesigns.csv in the project output directory. These are the parent geometries, load assignments and damper proposals. The checks reject a mismatched parent. The scripts expect the directory structure below this README copied under outputs, sibling to Depth650_4000. Copy the source scripts and omit Evidence, pre-existing cases, BuiltM*.json and any previous status files when rebuilding. Set CAGE17_REPO to the checkout root. The following commands assume a working directory at the checkout root and a compatible OpenSeesPy environment. Use project components at afb03b70.

```powershell
$env:CAGE17_REPO = (Get-Location).Path
python -B ../outputs/Taper17/Build/isolate.py
python -B ../outputs/Taper17/Build/study.py build 0123456
python -B ../outputs/Cage17/install.py ../outputs/Taper17
python -B ../outputs/Taper17/Build/study.py solve 0135624
```

The build allocates plates by source wall object, validates shells and physical mass, and checks every replacement device against its original host. The isolated elastic engine recognizes the new study, checks the storey-specific plates and reads the object schedule. The 36 mm scalar remains a compatibility field. Do not open the candidate as an ordinary uniform-wall study. The initial attempts rejected the study name and missing isolated dependencies. The corrected M0 computation uses attempt 20261228_222242_771221, with the geometry register present in both the engine and the case. No historical ETABS demand replaces OpenSees forces.

The linear analysis uses gross member geometry and the project's effective stiffness settings. It does not directly use the revised confined bar fibres. The [section processor](Cage17/README.md) applies revised bars to each matching force set, including a separate frame model. The [dual-system audit](Dual17/README.md) describes the 25% force target and period checks. Verify per-case review logs and archives in addition to the 13 linear completion statuses. A new nonlinear section loader and fresh history validation are required before any promotion. The original P36 nonlinear loader intentionally rejects this schedule.

## Loma Prieta

[Audit notes](LP17/Loma_notes.md) describe the saved histories, their locations and reconstruction. Run `python -B LP17/verify_loma.py <original Cases> <empty output>` from this folder with the original matched motions and completed jobs available. CSV outputs identify configurations and orientations separately. The smaller source tables, workbook and Word review accompany the archive in REPORTS. The source of the profile figure is [profiles17.py](LP17/profiles17.py) and expects the published CSVs under a local v17 folder. The original archive hashes are in Loma_manifest.csv.

## M0 static and spectrum combinations

[Download the M0 ULS actions](Taper17/Evidence/M0_ULS_actions.zip) for the revised plates. The ZIP includes the independent [NBC §5.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=51) period calculation. The separate check agreed with the saved equivalent static periods to within 2 × 10⁻¹¹ s. The X period is 1.90405 s. The Y Rayleigh estimate of 2.34239 s is capped at 1.99312 s.

Open Combinations.csv for the case index and Manifest.json for file hashes. There are 16 signed lateral static combinations, a gravity combination and 16 spectrum combinations. Each contains 7,500 frame end rows and 950 wall or coupling rows. The gravity folder includes the separate D + 0.5L member table. MRSM envelopes contain component extrema. Do not treat them as simultaneous axial load and biaxial moments. The archive contains numerical actions. The subsequent drift, modal, spectrum, independent frame and capacity checks remain separate.

After a layout has completed its combination and Rayleigh stages, run `python -B Taper17/Build/archive_linear.py path/to/Taper17 M0 ULS empty-destination` with the appropriate layout and state. The script reads only the matching source records. Existing archives are preserved.
