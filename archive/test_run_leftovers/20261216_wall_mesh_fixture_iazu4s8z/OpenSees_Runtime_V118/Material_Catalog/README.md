# Material reference profiles

The [catalog index](index.json) lists 17 profiles across eight OpenSees formulations. It identifies nominal research cards, published numerical examples, specimen inputs, a fitted Steel02 coupon and a wall patch with assumed setup details. Read each card's source and basis before selecting it. Production material selection and model approval require separate project evidence.

Open **Module 07** to inspect a profile, export its inputs or run an isolated component study. For a selected project export, new bundles are saved under `09_SOFTWARE_DIAGNOSTICS/RUNS/MATERIAL_LAB/literature_material_profiles/<profile-id>/Export_<timestamp>/`. Standalone use starts from the repository root. [Module 07 guide](../docs/programs/04_LITERATURE_MATERIAL_PROFILES.md)

| File | Contents |
| --- | --- |
| `Selected_Card.json` | Copy of the selected reference card |
| `Parameter_Provenance.csv` | Effective inputs, units and source locators in Excel-compatible UTF-8 |
| `Native_Materials_kN_m.py` | OpenSees definitions in kN–m–s |
| `Basis.md` | Formulation, source and scope of use |
| `BUNDLE_MANIFEST.json` | SHA-256 for the four export files and the export-only status |

The manifest is published last. If export fails, the new folder may lack a completion manifest. Keep any existing evidence and use a new export for the retry. Component-study results such as `report.json` and `run.log` are generated separately in the same folder when **Run selected native profile** is used. Historical bundles remain readable through their original filenames. [Catalog source guide](../docs/source/components/validation/material_catalog.py.md)

Review the card basis, manifest and study results separately. An export or short coupon check leaves engineering acceptance unverified. [Engineering acceptance gates](../engineering/rules/ENGINEERING_GATES.md)
