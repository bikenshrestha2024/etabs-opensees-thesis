# V125 assembly-warning disposition register (2026-11-28)

**Status: `REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE`.** This register classifies the eleven warnings shown in the V125 assembly panel. It is a reading of evidence, not a model change and not a native ETABS or OpenSees acceptance. Aggregates only: no raw rows, no local paths. Numbers come from [`20261128_V125_ASSEMBLY_LEDGER_RECONCILIATION.json`](20261128_V125_ASSEMBLY_LEDGER_RECONCILIATION.json) (Task 2 aggregates), a later user rebuild run summarised in this register, and the verified rows of `LITERATURE/Codes_Standards/V125_ASSEMBLY_WARNING_REFERENCES_20261128.md`. The physical model keeps 32 physical supports plus 44 inert wall-mesh points (not 76 supports).

Disposition words: `RESOLVED_WITH_EVIDENCE` (a number reproduces), `REFERENCE_CHECKED` (a verified code value was read; no model claim), `OPEN_NEEDS_NATIVE_INPUT` (the named input is required).

## Two cases, two ledgers

The V125 panel and the later rebuild answer different questions. They must not be mixed.

| Item | V125 pre-rebuild ledger (seismic profile) | Full gravity 1.0D + 1.0L |
|---|---|---|
| Purpose | Dead + 0.3 x Live profile as configured (NBC 105:2025 clause 5.2 / Table 5-1 style seismic weight, also the code gravity preload in clauses 8.1.1.2 and 9.3.1.2) | ETABS `1. DL + LL` validation benchmark, a different case |
| Live | 14,400 kN = 0.3 x 48,000 kN (ratio 0.3000 in the JSON) | 48,000 kN |
| Ledger total (downward) | 286,419.758 kN (OpenSees dead 272,019.758 + live 14,400) | pre-rebuild equivalent 320,019.758 kN (272,019.758 + 48,000) |
| ETABS total | Dead 263,367.314 kN (+ 0.3 x 48,000 = 277,767.314 kN) | `1. DL + LL` 311,367.314 kN |
| Gap | Dead gap 8,652.444 kN | 320,019.758 - 311,367.314 = 8,652.444 kN |
| Explanation | Equals the weight of beam length inside column-joint offsets (8,652.444 kN from 750 beams, 1,500 ends, 1,250 ends at a column joint; fraction explained 0.99999997) | Same quantity. It numerically equals the weight of beam length inside column-joint end offsets; the native ETABS Self Weight Option is unverified, so how ETABS treats that length is not shown here |

The committed evidence JSON still carries the older finding text until it is regenerated from the private workbooks.

Post-rebuild (run date 2026-11-28; identifier: `GRAVITY_1.0D_1.0L` clear-beam run, user-supplied evidence bundle; beam policy `ETABS_BEAM_CLEAR_LENGTH`, case `GRAVITY_1.0D_1.0L`, stiffness basis `ETABS_ELASTIC_COMPARISON`, 10 steps): applied 311,367.3139 kN, solved support reaction 311,367.3139 kN (equilibrium error 3.7e-14 percent) against ETABS `1. DL + LL` 311,367.3136 kN; difference 0.0003 kN (1e-7 percent, 9.6e-8). Total gravity therefore closes after the rebuild, and the pre-rebuild gap is the same 8,652.444 kN that the clear-beam policy removes. This is a global weight match only; it says nothing about individual reactions (see "Newly visible").

## What changed since the V125 panel

| # | Item | V125 panel (pre-rebuild) | After the later run |
|---|---|---|---|
| 1 | Beam weight basis | Gross joint-to-joint length | Clear length (`ETABS_BEAM_CLEAR_LENGTH`): gross 53,984.055 kN, selected clear 45,331.611 kN, offset candidate 8,652.444 kN, 0 unresolved offsets, 750 beam IDs; agrees with the exported ETABS beam material list. Caveat: that is an exported table, not a native per-object API extraction (recorded as not performed), and one sidecar JSON still carries `native_etabs_quantity_verified` false |
| 2 | Live factor in the compared case | 0.3 (seismic profile) | 1.0 (full gravity benchmark, separate case) |
| 3 | Joint-volume policy | `AUDIT_ONLY` | Still `AUDIT_ONLY`. RCC gross 208,638.999 kN, geometric-union net 189,280.472 kN, potential overlap 19,358.527 kN (columns 0, shear walls 1,709.495 kN, remainder floor and beams). Sensitivity only, geometry not verified, nothing deducted. Total gravity already matches ETABS with gross RCC plus clear beams, so ETABS does not appear to deduct this overlap in the weights it reports (observation, not a rule) |
| 4 | Wall support mesh | 76 mapped base points | ETABS non-zero-reaction audit: 32 kept, 44 released as zero-reaction mesh points; 32-support match confirmed by the user; status `PRIMARY_GRAVITY_CASE_NATIVE_RESTRAINT_EQUIVALENCE_PENDING` |
| 5 | Load path | Not stated in the panel | Rigid diaphragm on all 8,325 floor nodes (none without), in-plane only, slab vertical bending active. No roof-live area assignment exists in the source audit and none was invented; consistent with the nil roof factor in NBC 105:2025 Table 5-1 |
| 6 | Wall stiffness reference | Tracker versus NBC 2020 conflict suspected | Resolved by reading NBC 105:2025 Table 3-1 (cracked wall 0.50 / 0.70, uncracked 0.80 / 0.90): the tracker pair is the cracked-wall pair. What remains is a modelling decision (row 6) |

## Register of the 11 V125 warnings

| # | Warning | What the evidence shows | Reference (verified rows only) | Disposition | Exact missing native input |
|---|---|---|---|---|---|
| 1 | Joint-volume ownership `AUDIT_ONLY` | Policy still `AUDIT_ONLY`. Potential overlap 19,358.527 kN of 208,638.999 kN gross RCC (net 189,280.472 kN); sensitivity only, geometry not verified. Total gravity matches ETABS at 0.0003 kN without any deduction | CSI Analysis Reference Rev. 15 (2016), ch. VII (verified, 2016 text): self weight spread over the full element length at its own section area | OPEN_NEEDS_NATIVE_INPUT | ETABS native joint-volume or overlap treatment for columns, beams, walls and slabs, and verified solid geometry of the union |
| 2 | Slab self weight and beam 800-150 net depth, conditional overlap | The overlap exists only if the slab shell and the beam stem both carry weight over the same volume. The beam clear-length quantity is confirmed against an ETABS table; the floor/beam share of the 19,358.527 kN potential overlap is unsplit and not verified | CSI Analysis Reference Rev. 15 (verified, 2016 text): frame weight taken at full section; no opened source states a beam/slab double-count rule (the literature note records this as a finding; only the ACI flange row is pending) | OPEN_NEEDS_NATIVE_INPUT | ETABS per-object slab and beam weight quantities (native API) with the slab thickness and beam 800-150 depth treatment, and the floor-versus-beam split of the overlap |
| 3 | `SOURCE_ONLY` wall supports | 76 mapped base points: 32 non-zero-reaction kept, 44 zero-reaction mesh points released; the user confirmed 32. Native restraint propagation is still pending | CSI ETABS help, Wall Auto Mesh Options and Auto Edge Constraints (verified): edge mesh joints may inherit corner restraints by option | OPEN_NEEDS_NATIVE_INPUT | Native restraint and edge-constraint report for the 44 mesh points (which option was on, and how reactions are relocated to the 32 supports) |
| 4 | Storey gravity CSV/JSON reconciled; mesh-level Excel formulas deferred | Aggregate level reproduces: the ledger (286,419.758 kN) is identified as the seismic profile (Live 14,400 = 0.3 x 48,000) and the full-gravity total closes to 0.0003 kN after the clear-beam rebuild. Mesh-level Excel formulas are not part of this evidence | NBC 105:2025 clause 5.2 / Table 5-1 and clauses 8.1.1.2, 9.3.1.2 (verified, primary): seismic weight is D + lambda L (storage 0.60, other 0.30, roof nil); the code gravity preload is that profile | RESOLVED_WITH_EVIDENCE (aggregate totals and seismic-profile identification only; mesh-level formulas remain deferred) | For the deferred part: the mesh-level Excel workbook formulas and its source hash, checked against the same ETABS case |
| 5 | Nonlinear brace response unavailable | 112 brace elements are in the solver count; the assembly provides no nonlinear brace response here, so no brace qualification follows | Terzic OpenSees workshop (2013) (verified): force-based fibre braces, Steel02 with Fatigue, imperfection; OpenSees Steel02, Fatigue, corotTruss pages (verified); Uriz and Mahin PEER 2008/08 (verified, abstract only) | OPEN_NEEDS_NATIVE_INPUT | Project brace sections, steel properties and connection data, plus a native nonlinear brace definition to compare against; no parameter is adopted from literature |
| 6 | Core walls at gross stiffness | The repo analyses walls at gross stiffness unless a modifier is set. The code fallback for cracked walls is 0.50 (ultimate) and 0.70 (serviceability); uncracked 0.80 / 0.90. The tracker pair 0.50 / 0.70 is the cracked-wall pair, so there is no code conflict | NBC 105:2025 Table 3-1 (verified, primary) | OPEN_NEEDS_NATIVE_INPUT (modelling decision: gross versus cracked 0.50 at ULS) | Project decision on wall modifiers, and the ETABS wall property modifiers actually assigned in the source model |
| 7 | Elastic ULS frame EI: beam 0.35, column 0.70 | Values read in the code table match the model values | NBC 105:2025 Table 3-1 (verified, primary): beam 0.35 / 0.70, column 0.70 / 0.90 (ultimate / serviceability); IS 16700:2023 Table 5 (verified) gives the same beam and column strength-level pair; the IS 16700 Amendment No. 1 (2025) content is unread (as the literature note says) | REFERENCE_CHECKED | None for the value check; the ETABS modifiers assigned in the source EDB still need reading to confirm the model used them |
| 8 | Floor bending uses the IS 16700 slab factor | NBC 2025 flat slab 0.25 / 0.50; IS 16700 slab 0.25 / 0.35 (strength / serviceability). They agree at 0.25 for strength and differ at serviceability. The project uses IS 16700 by decision | NBC 105:2025 Table 3-1 (verified, primary); IS 16700:2023 Table 5 (verified); the IS 16700 Amendment No. 1 (2025) content is unread (as the literature note says) | REFERENCE_CHECKED | None for the value; the ETABS slab modifier in the source model, for comparison |
| 9 | Joint-volume policy separate from geometric end offsets | The Dead gap of 8,652.444 kN reproduces from beam end offsets alone (fraction 0.99999997); the joint-volume overlap (19,358.527 kN potential) is a different, untouched quantity. The two mechanisms are separate | CSI ETABS help End Length Offsets (verified): rigid-zone factor 0 to 1, default 0; CSI Rev. 15 (verified, 2016 text): self weight over the full length including offsets | RESOLVED_WITH_EVIDENCE (separation of the two mechanisms; the Dead gap reproduces) | The ETABS Self Weight Option setting is not read from the EDB (see "Newly visible"); the rigid-zone factor assigned in the source model |
| 10 | Only distributed frame and area loads assembled | Point, temperature, prestress and link loads are not transferred unless explicitly assembled; the total gravity match covers the loads that are present, so none of those four is needed for that case only if the source has none | None (no verified literature row bears on this) | OPEN_NEEDS_NATIVE_INPUT | ETABS load-assignment inventory by type (point, temperature, prestress, link) for each case, with magnitudes |
| 11 | 112 frame release warnings (ETABS IDs 1308-1423) | My and Mz end releases with zero torsional transfer on the braces. No opened source addresses torsion of pinned brace ends in a 3D model | CSI ETABS help, Frame Releases and Partial Fixity (verified): torsion released at both ends is flagged unstable; moment releases are flagged only with the matching shear release | OPEN_NEEDS_NATIVE_INPUT | Native release assignments for IDs 1308-1423 (R1, R2, R3 at each end), and the torsional restraint that the ETABS model gives these braces |

## Newly visible, not in the V125 warnings

1. **Per-support reaction redistribution (case `1. DL + LL`, 32 supports).** Sums agree (311,367.314 kN both) and the sum of signed deltas is 0.0003 kN, so this is a redistribution between supports, not a weight error. The largest absolute delta is 768.045 kN (6.41 percent of 11,988.873 kN) at 4 supports. Deltas by group: -768.0 (x4), -151.2 (x4), -115.5 (x4), -113.4 (x2), -97.2 (x4), -70.5 (x4), +381.7 (x4), +382.8 (x2), +685.9 (x4); 22 negative, 10 positive. Scorecard: `NOT_STRUCTURALLY_VALIDATED`; individual reactions `NOT_VALIDATED`. This 768.045 kN is not the 3,041.266 kN gross-shell discrepancy of an earlier configuration. Cause not established. Unverified candidates only: joint-volume or overlap ownership; shell/wall meshing stiffness versus ETABS auto-mesh; cracked-stiffness settings; support restraint conditions. Missing input: ETABS native per-joint reactions for the same case with the same stiffness modifiers, and a mesh and restraint report.
2. **Native Self Weight Option versus CSI Rev. 15 text.** The clear-length quantity agrees with an ETABS table, while the Rev. 15 (2016) text says self weight goes over the full length including offsets. The ETABS Self Weight Option setting is not read from the EDB, so this stays an open documentation conflict. Missing input: the setting read natively, and the current-version ETABS manual text.

## Not established

* Native ETABS acceptance, and native OpenSees acceptance, of the model.
* Per-support (individual joint reaction) equivalence between ETABS and OpenSees.
* NBC 105:2025 certification of the model or analyses; no code-compliance claim.
* Nonlinear brace qualification (and FVD or BRB qualification).
* That 1.0D + 1.0L results transfer to the NBC Table 5-1 seismic-weight case, or the reverse.

## Missing native inputs

- [ ] ETABS native per-joint reactions for `1. DL + LL` with the same stiffness modifiers, plus a mesh and restraint report (new redistribution item; row 3).
- [ ] Native restraint and edge-constraint report for the 44 wall-mesh points (row 3).
- [ ] ETABS Self Weight Option read from the EDB, and the current-version manual text (row 9, new item 2).
- [ ] ETABS native joint-volume or overlap treatment and per-object slab and beam weight quantities (rows 1, 2).
- [ ] Wall, slab, beam and column property modifiers actually assigned in the source EDB, and the project decision on wall stiffness (rows 6, 7, 8).
- [ ] Rigid-zone factor assigned in the source model (row 9).
- [ ] Project brace sections, steel data and a native nonlinear brace definition (row 5).
- [ ] ETABS load inventory by type: point, temperature, prestress, link (row 10).
- [ ] Native release assignments for ETABS IDs 1308-1423 (row 11).
- [ ] Mesh-level Excel formulas and source hash for the storey gravity ledger (row 4).
