# 06 — Research, literature, standards and verification

The thesis compares M0–M6 outrigger configurations in an asymmetric-plan reinforced-concrete high-rise, including conventional and damped, belt and cap trusses. [Modelling basis](../Research_Components/02_MODELLING_BASIS.md) · [Scientific source register](../docs/00_RESEARCH_REFERENCES.md) · [Engineering acceptance gates](../docs/00_THESIS_ACCEPTANCE_GATES.md) · [Six-stage NLTHA guide](../docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md)

Current scientific blockers include source-specific native 32-support gravity equivalence, actual ETABS-native EQX/EQY PDelta result matching, SFI-MVLEM/FSAM project calibration, and element 110280 first-step failure. Soil C 112-config/224 XY/YX suite remains **planned unless verified solver evidence exists**.

Use the EDB-linked NBC 105:2025 workbook for the adopted Aw/T1 inputs. Record source editions, verifiable clauses, DOI links and specimen data. Preserve the original matched-record scaling and mark missing verification `NOT_VERIFIED`. [Literature inventory and source policy](../LITERATURE/README.md)

Create a project literature inventory from the repository root.

```powershell
python tools/audit_literature_code_map.py --project "D:/Thesis/PrivateExport"
```

Each run writes a manifest, an Excel-readable CSV, a JSON inventory and a summary under `09_SOFTWARE_DIAGNOSTICS`. Filter the CSV by `reading_evidence` to find explicit full-text notes, inherited reading markers, scope-limited reading or sources with no full-text reading recorded. The JSON and summary give the corresponding counts. The reports also track citation coverage, numerical evidence and project acceptance. [Audit guide](../docs/source/tools/audit_literature_code_map.py.md) · [Folder review and findings](../engineering/agent_edits/2026-12-08/06-research-reading-evidence.json)
