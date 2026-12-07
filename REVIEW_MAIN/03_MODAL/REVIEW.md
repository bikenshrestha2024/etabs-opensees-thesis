# Modal analysis review

New modal case manifests record the SHA-256 of the completed result JSON. The saved viewer, period autofill, ETABS comparison, and evidence ZIP verify that checksum before using the result. Earlier cases without the field remain readable under their existing completion and source checks. A changed result stays on disk for investigation, and a refused ZIP export preserves the previous latest locator. [Result checksum guide](../../docs/source/components/modal/gui_and_reports.py.md#completed-result-checksum) · [Verification checkpoint](../../engineering/agent_edits/2026-12-07/03-modal-saved-result-digest.json)

The 7 December 2026 review traced modal results from the case manifest to the viewer, period autofill, and review ZIP. Compact runs and earlier runs with a case manifest are eligible only after their same-state manifest records solver completion. ZIP publication binds the archived manifest and result to the exact bytes checked for that export. [Output guide](../../docs/programs/11_MODAL_ULS_SLS.md) · [Review checkpoint](../../engineering/agent_edits/2026-12-07/03-modal-output-completion.json)

**RV-MOD-001:** P0 OPEN_HIGH — eigenperiod and stiffness equivalence
**RV-MOD-002:** P1 INVESTIGATE — X/Y mass participation, damping and GUI period sourcing

## Observed
40 sparse eigensolutions: 11097 nodes, 14262 elements, 37776 equations; relative residual about 1.28e-07; UX 91.24498698% and UY 90.77458703% reported, both >90%. These support numerical coverage for this model, NOT independent ETABS modal equivalence nor valid section stiffness. The screenshot shows mode 1 ~2.38391394 s with negligible X effective mass and ~66.96435% Y; mode 2 ~1.66933390 s with ~67.39647% X. X/Y governing periods must be assigned by modal participation and shape, not arbitrary first/second mode numbers.

The NLTHA UI showed blank NBC T1-X/T1-Y despite available design periods; the modal UI must expose **separately labeled** observed eigenperiods, NBC adopted action periods and Rayleigh damping calibration periods. Do not substitute the 20th mode for Tn90.

## Engineering investigation
Compare stiffness modifiers including wall effective EI (NBC Table 3-1 as applicable), columns, beams, slab membrane/bending, P-Delta tangent stiffness, support boundary, diaphragm constraints and mass normalization. Verify mass totals and centers of mass at EVERY storey; use participation-weighted MAC/shape pairing when matching ETABS modes, not mode number only. Export X/Y/torsional mode plots and sign-normalized modal shape vectors. Audit 40-mode frequency cutoff and required number for 90% participation in each axis.

**Signoff:** independent native ETABS period/shape/mass comparators with identical saved stiffness, loading and constraints; damping ratio across inspected bands and valid Tn90.
