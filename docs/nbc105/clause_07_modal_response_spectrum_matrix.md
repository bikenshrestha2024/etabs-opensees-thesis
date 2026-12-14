# Clause 7 compliance and integration matrix — NBC 105:2025

Source: user-supplied official Second Revision, printed pp. 40–41 (PDF pp. 63–64).

| Requirement | Printed page | Calculation or check | Verification scope |
|---|---|---|---|
| §7.1 ULS modal design coefficient | 40, Eq. 7.1(1) | `modal_design_coefficient` with the reviewed dynamic C(Ti), Rμ and Ωu | Desktop and existing MRSM coefficient calculation |
| §7.2 effective modal weight, base shear and signed floor forces | 40, Eqs. 7.1(2)–(3) | `modal_effective_weight`, `modal_story_forces` | Hand calculation and desktop verification |
| §7.3 directional mass and horizontal-mode selection | 40–41 | `modal_mass_participation_profile` and explicit reviewed modal eligibility | Participation from supplied modes below the frequency cutoff |
| §7.3 high-frequency missing mass | 41 | `split_modes_by_cutoff`, `missing_mass_gate` | Flag and exclude eligible modes at or above 33 Hz. Native correction remains open. |
| §7.4 CQC or SRSS | 41 | Production equal-damping CQC and `srss_close_mode_groups` for review SRSS | Production CQC parity and 15% boundary tests |
| §7.5 force-only scaling | 41 | `force_scale_factor`, `force_only_scale` | No drift or displacement multiplier |

The [shared desktop review](../source/components/ui/nbc105_section7.py.md) is available in the converter, MRSM controls, and both Studio analysis selectors. The §7.1 overstrength definition cites §5.4. The applicable overstrength provisions appear in §5.3.3 and Table 5-2.

CQC correlation is an established method and its coefficients are not printed by NBC. For the SRSS review, use the lower of two adjacent frequencies as the 15% denominator, merge overlapping clusters, and sum absolute effects within each cluster. This convention avoids counting an effect twice. The production solver continues to use CQC. At exactly 33 Hz the existing missing-mass convention excludes the mode from direct combination.

See `tests/test_nbc105_gui_clause_routing.py`, `tests/test_nbc105_followup_modal_mass.py`, `tests/test_nbc105_followup_missing_mass.py`, and `tests/test_nbc105_source_numerical_integrity_v2.py`. Native model equivalence, solver-level treatment of residual dynamic response, and project acceptance require engineering evidence.

## §7.4 canonical CQC routing and limits (2026-11-21)

NBC §7.4 printed p.41 allows established CQC or SRSS modal combinations. The CQC *correlation equation itself* is **not tabulated in NBC**: the canonical helper `clause_07_modal_response_spectrum.cqc_correlation_matrix` preserves the previously active solver's equal-damping CQC ratio formula, adds finite positive frequency/damping validation, and is now the sole source for `components/response_spectrum/model_analysis.cqc_matrix`. This is a refactor of an accepted dynamics algorithm, not a claim that NBC explicitly prints its coefficients. Tests confirm diagonal unity, symmetry, near-degenerate modal frequencies, invalid input refusal and production numerical parity.

Still not proven: native modal shape identity, cumulative 90% directional mass and 33 Hz cutoff/missing-mass correction, source-bound ETABS/OpenSees modal equivalence and appropriate damping for the model.

## Owner ruling 6 (2026-11-26)

7.3, p. 40: cumulative modal mass per direction to 100 percent with `reached_90_at_mode`, `reached_100_at_mode` and highlighted 90 percent region (`modal_mass_participation_profile`); compliance threshold remains 90 percent. Tests `tests/test_nbc105_followup_modal_mass.py`.

## Owner ruling 9a: 33 Hz missing-mass correction (2026-11-26)

7.3, p. 41: `components/nbc105/clause_07_missing_mass.py` (residual rigid mass x ZPA coefficient at T = 1/33 s, SRSS with the modal response, gate). Guide `docs/source/components/nbc105/clause_07_missing_mass.py.md`; tests `tests/test_nbc105_followup_missing_mass.py`. Open: passing storey mode shapes and the ZPA coefficient from the eigen solve into `run_model_spectrum` (the engine stays closed for modes at or above 33 Hz and lists the missing inputs).
