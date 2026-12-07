# readiness_dashboard_gui.py — project review UI

**Code:** [`components/model/readiness_dashboard_gui.py`](../../../../components/model/readiness_dashboard_gui.py)

This module is part of the model-specific, read-only nonlinear readiness tool. It discovers candidate evidence and SHA256 fingerprints or displays the evidence dashboard. It does not modify source ETABS exports, apply material profiles, approve nonlinear analyses or bypass the existing model-bound readiness criteria.

Units are not inferred from filenames. Reviewer claims and actual native solver/experimental validation remain different categories.

**Tests:** `tests/verify_readiness_dashboard.py` checks missing evidence, stale model hash, nonpromotion of candidate files and report export.

The **OpenSees B01–B12 verification** action resolves the stable Studio ID in the workflow registry and runs its numbered launcher in the existing diagnostic process. [Verification Studio guide](../../../programs/35_VERIFICATION_STUDIO.md)

**Export evidence** passes the current project and model selection with the displayed assessment to the backend. A changed selection or builder fingerprint prompts the user to refresh. A successful export shows the matching JSON and Markdown paths from a fresh software diagnostics run. [Readiness backend](readiness_dashboard.py.md)

**Import B01–B12 evidence** passes the selected run and project folder to the [shared Studio importer](../../tools/verification_studio/import_verified_runs.py.md). The importer resolves run layouts and publishes the summary in the owning export's `REVIEW_MAIN/VERIFICATION_STUDIO/` directory. The child log lives under `09_SOFTWARE_DIAGNOSTICS/RUNS/READINESS_TOOL_LOGS/`.

**References:** [NBC105 seismic index](https://dudbc.gov.np/pages/24231978/), PEER 2015/12 and [thesis gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-12 responsive evidence refresh

**What:** audit work is moved off Tk's single UI thread. **When:** opening dashboard, changing project/model or clicking Refresh evidence. **Why:** repeated hashing of evidence files can pause scrolling and interactions.

**How:** worker thread performs `audit()` on captured folder/model string inputs; a 100-ms GUI-thread polling callback applies the result. Each refresh increments a request ID and discards results from older scans, preventing stale model evidence being shown after changing projects. Tk widgets are never accessed from workers. The old evidence is cleared while a scan is in progress; Export refuses to save an incomplete/stale report.

**Where:** `components/model/readiness_dashboard_gui.py`; state remains in this window. **Which:** source model hash, twelve review workstreams, evidence SHA and review status. **Who:** UI maintainer verifies responsiveness; structural engineer approves actual source evidence.

**Limitations:** no cancellation of an already-started disk hash (stale results are discarded). No native Windows/Tk benchmark has been performed; solver performance is unchanged by this UI implementation. No model/material approval is automated.

**Refresh backpressure:** A 100-ms Tk poll applies results. A single per-window daemon worker coalesces queued refreshes to the latest selection; obsolete completed results are discarded. The worker exits when the window is destroyed. No background thread touches Tk widgets.

**In-app documentation:** the `Knowledge base — 5W1H` action opens the repository's offline `KNOWLEDGE_BASE/README.md` using the OS default handler. It never modifies any analysis source or readiness claim.


### Combined reference selector

Select ETABS reference opens the explicit index selector. The existing coalescing worker verifies reference fingerprints and adds stage coverage; changing project via its picker clears selection. Legacy indexes require explicit beam paths via CLI or a new combined import. No automatic approval or EDB association.
