# 03 — ETABS ↔ OpenSees integration

This is an **adapter and comparison layer**, not a second numerical solver.

Existing authoritative paths: `components/model/assembly.py` (source-to-model conversion), `components/gravity/` (32-primary versus 76/97-mesh support checks), `components/equivalent_static/` (original workbook-based Aw/T1 and ESM), `components/validation/` (saved native CSI/ETABS evidence), `tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py` (guarded source regeneration).

The native model, workbook, model configuration and output must all match by source identity before comparing gravity, modal, ESM, RSA, PDelta or NLTHA. A prior gross beam-weight mismatch of approximately 8,652.444 kN is not deemed fixed until the **new** corrected model is solved and compared to original ETABS supports.

## Find a saved comparison

Open **ETABS comparison — modal / ESM / MRSM** in the main workbench. A manifested run and its `02_RESULTS` folder use the same comparison destination under `08_ETABS_COMPARISONS/RUNS/<source stage>/<state>/<run path>/`. Here, `<run path>` is either the compact run ID or `<case>/<run ID>`. Look for `Comparison.csv` and, when a native reference is loaded, `ETABS_OpenSees_Equivalence.xlsx`. Existing nested comparison folders and explicit external destinations remain supported.

An explicitly selected modal run must have a completed solver manifest and matching state and assembled-model identities. The comparison records executed support and mass evidence separately from native equivalence. A manually edited `ETABS_Normalized_Input.csv` can be loaded in place. Choose a dedicated reference CSV when importing from outside the template.

[Comparison contracts and output paths](../docs/source/components/validation/etabs_comparison.py.md) · [Output review checkpoint](../engineering/agent_edits/2026-12-06/03-integration-comparison-output.json)

[Source and physics gates](../engineering/topics/INTEGRATION.md) · [exact source acceptance](../engineering/rules/ENGINEERING_GATES.md)
