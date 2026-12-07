# Nonlinear time-history review

The reviewed nonlinear runner now publishes its workbook directly to `03_EXCEL` for a manifest-backed run. Linear and nonlinear history use the same publisher and saved-workbook checks. A failed save preserves the previous workbook and accepted CSV histories. The viewer uses the current summary’s publication status and SHA-256 to avoid opening an earlier workbook as the current report. [Reviewed runner guide](../../docs/programs/16_NONLINEAR_REVIEWED_MODEL.md) · [Verification checkpoint](../../engineering/agent_edits/2026-12-07/06-nltha-workbook-publication.json)

The 7 December 2026 review traced the direct runner from the source preflight to the saved XY/YX result and case manifest. The runner now saves the verified result before publishing solver completion. If writing failure evidence also fails, the original solver error remains available. [Direct NLTHA output guide](../../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) · [Review checkpoint](../../engineering/agent_edits/2026-12-07/06-nltha-status-publication.json)

The Gorkha and Kobe source recheck verifies the registered 322.940 s and 40.940 s matched pairs. Gorkha still requires processing review for the duration extension. The fresh Kobe 0.050 s diagnostic reached its endpoint in XY and YX. [Source checks and short-run results](../../docs/validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#follow-up-on-the-matched-gorkha-and-kobe-records)

The study ETABS workbook resolves 20 Storey 3 outrigger braces, 36 Storey 3 belt-truss braces and 56 Storey 25 cap-truss braces. The V138 archive matches all 112 brace IDs, sections and endpoints and contains short conventional Kobe XY/YX histories with elastic walls. The V156-derived diagnostics have Storey 23 braces in the lower tier. The study needs the three missing V138 handoff files or a current same-source export, and complete conventional, FVD and BRB XY/YX results. [Storey 3 source reconciliation](../../docs/validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#storey-3-v138-archive-recheck)

**RV-NLTH-001:** P0 OPEN_BLOCKER — first-step X wall nonfinite response
**RV-NLTH-002:** P0 OPEN_BLOCKER — project wall/frame/device calibration
**RV-NLTH-003:** P0 OPEN_HIGH — full Soil C XY/YX record suite and source provenance

Historical first X transient failed near t=0.005 s. Element tags 110280 / 112778 were seen with bad wall outputs *after solver failure*; postfailure nonfinite localForce is a localization clue, not proof of causation. Need exact mapping to ETABS AREA:354 / AREA:482, four-node quad orientation, FSAM material, boundary conditions, diaphragm, gravity and numerical algorithm state.

**Required minimum cases:** fresh-domain ZERO, X, Y, XY and YX at identical gravity/mass/stiffness/material settings; capture last ACCEPTED-step element forces, energy, strains, gap, nodal displacements, solver error and source hashes. Compare smaller dt and compatible solver fallback without hiding physically invalid model. Do not relabel successful zero motion as validated earthquake response.

**Materials:** actual reinforced-concrete wall opening geometry, wall vertical/horizontal rebar, coupling beams, confinement, boundary elements, verified ConcreteCM/SteelMPF/FSAM behavior, axial load variation, device FVD/BRB calibration. IS 13920 detailing and NBC 105:2025 structural performance must be reviewed independently; generic PEER research parameters are not automatically acceptable for this structure.

**Ground motions:** eight Soil C paired records (six research near-field, two far-field), both orthogonal XY/YX orientations; matched inputs already Acc(g) and nominal additional scale 1.0. Verify historical SeismoMatch factor logs, 0.33–3 constraints, Gorkha 322.94-s versus original 120-s provenance and Loma Prieta one-sample mismatch. Full M0–M6 112 configurations ×2 orientations=224 intended analyses, none inferred complete from existing trial logs.

**Acceptance:** full converged paired histories, actual validated material/geometry, drift/strain/energy/device demands, code acceptance review and reproducible signed evidence. No automatic solver convergence = design pass.
