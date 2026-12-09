# 03 — ETABS ↔ OpenSees integration

This is an **adapter and comparison layer**, not a second numerical solver.

Existing authoritative paths: `components/model/assembly.py` (source-to-model conversion), `components/gravity/` (32-primary versus 76/97-mesh support checks), `components/equivalent_static/` (original workbook-based Aw/T1 and ESM), `components/validation/` (saved native CSI/ETABS evidence), `tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py` (guarded source regeneration).

The native model, workbook, model configuration and output must all match by source identity before comparing gravity, modal, ESM, RSA, PDelta or NLTHA. A prior gross beam-weight mismatch of approximately 8,652.444 kN is not deemed fixed until the **new** corrected model is solved and compared to original ETABS supports.

## Find a saved comparison

Open **ETABS comparison — modal / ESM / MRSM** in the main workbench. A manifested run and its `02_RESULTS` folder use the same comparison destination under `08_ETABS_COMPARISONS/RUNS/<source stage>/<state>/<run path>/`. Here, `<run path>` is either the compact run ID or `<case>/<run ID>`. Look for `Comparison.csv` and, when a native reference is loaded, `ETABS_OpenSees_Equivalence.xlsx`. Existing nested comparison folders and explicit external destinations remain supported.

An explicitly selected modal run must have a completed solver manifest and matching state and assembled-model identities. The comparison records executed support and mass evidence separately from native equivalence. A manually edited `ETABS_Normalized_Input.csv` can be loaded in place. Choose a dedicated reference CSV when importing from outside the template.

[Comparison contracts and output paths](../docs/source/components/validation/etabs_comparison.py.md) · [Output review checkpoint](../engineering/agent_edits/2026-12-06/03-integration-comparison-output.json)

## Trace an NLTHA comparison to the model transfer

1. Start with the [ETABS import and handoff](../01_ETABS/README.md). Use ETABS to transfer the source model and keep its existing FNA analysis as reference evidence.
2. Follow the [OpenSeesPy Stage 38 workflow](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) for the registered A/B record. ("Stage 38" is the historical guide label; the current launcher is `31_DIRECT_EXISTING_NLTHA.py`, see the [ETABS note](../01_ETABS/README.md#hand-off-a-completed-transfer-to-openseespy).) Check both XY and YX in the run's `02_RESULTS`. An available ETABS import completion record links the source EDB and assembly report to the saved model.
3. Use [Module 33](../docs/source/components/nonlinear_time_history/lot_comparison.py.md) to publish one completed lot or compare conventional, FVD and BRB lots. Select the same variant, limit state, record pair and run scope. Keep the reviewed ETABS role map and each lot's device placement evidence with the comparison. Use the workbook for envelopes and the response ZIP for accepted histories and synchronized curves.
4. Use the [thesis delivery register](../docs/00_THESIS_DELIVERY_INDEX.md) to find the run, transfer evidence, reports and literature. Keep a short diagnostic window labeled with its analyzed duration.

The comparison checks recorded EDB fingerprints wherever they are available. Different recorded EDBs stop publication. The summary leaves missing fingerprints blank for older evidence. Source fingerprint agreement establishes file identity. The [source and physics gates](../engineering/topics/INTEGRATION.md) cover engineering validation.

[Source and physics gates](../engineering/topics/INTEGRATION.md) · [exact source acceptance](../engineering/rules/ENGINEERING_GATES.md)
