# modal_history.py — exact modal time history of every record pair

**Python source:** [components/linear_time_history/modal_history.py](../../../../components/linear_time_history/modal_history.py)
**Program:** [launcher 45](../../../programs/MODAL_TIME_HISTORY.md) · **Window:** [modal_history_gui.py](../ui/modal_history_gui.py.md)
**Evidence:** [modal time history of V156](../../../validation/modal_time_history/README.md)
**Status:** linear elastic solver output for design comparison. Not code acceptance.

## Why

A direct integration of the elastic building solves 38,040 equations at every step. The eight registered pairs in two
orientations have about 260,000 steps, some 80 hours. The response of a linear building is the sum of its modes, and an MRSM run
already recovers every mode once. This module keeps that recovery and superposes it, so the whole suite takes minutes and every
channel of [component_history.py](../shared/component_history.py.md) is available at every step.

## Method

1. **Unit response.** During the modal recovery of an MRSM run (`model_analysis.py`), `UnitResponse` stores every channel per
   unit modal displacement, participation included, for the X and the Y excitation.
2. **Truncated modes.** The inertia that the retained modes leave out, p = −M (r − Σ Γ_m φ_m), is applied once as a static load
   on the gravity-loaded building. Its response times the ground acceleration is the mode-acceleration (static) correction of
   Cornwell, Craig and Johnson (1983), EESD 11(5), 679–688, [doi:10.1002/eqe.4290110507](https://doi.org/10.1002/eqe.4290110507).
3. **Oscillators.** D″ + 2ζωD′ + ω²D = −a(t) is solved exactly for an acceleration that is a straight line between samples, the
   assumption of Nigam and Jennings (1969), BSSA 59(2), 909–922, [doi:10.1785/bssa0590020909](https://doi.org/10.1785/bssa0590020909).
   With λ = −ζω + iω_d and s = D′ − λ̄D the equation becomes s′ = λs − a, a first-order recursion with constant coefficients.
4. **Sum.** R(t) = Σ r_m D_m(t) + r_static a(t). Rate channels use D_m′ and total floor acceleration uses D_m″ plus the ground
   acceleration.
5. **Suite.** Both orientations of every pair (NBC 105:2025 §9.3.2.3, p. 47), envelope of the two, then the mean of the pairs for more than
   seven records and the maximum for fewer (§8.1.3, pp. 42–43; §9.3.3, p. 47). Forces are divided by R_μ (§8.1.3.2, p. 43).

Both papers were checked as bibliographic records only; the equations above are derived in the code and tested, not copied.

## Rules built in

| Rule | Source | In the code |
|---|---|---|
| damping at most 5 % | §8.1.1.5, p. 42 | `MAX_DAMPING`; more is refused |
| step at most that of the record, T₁/100, T_n, 0.01 s | §9.3.2.4, p. 47 | `MAX_STEP_S`; a coarser record is interpolated linearly |
| gravity before the record, P-Delta | §8.1.1.2 and §8.1.1.3, p. 42 | the modes belong to the gravity-loaded P-Delta stiffness of the MRSM run |
| no accidental eccentricity | §8.1.1.4, p. 42 | archives of the case without it (E0) |
| registered matched records only | [register](../../../ground_motions/seismomatch_20261104/matched_component_register.csv) | SHA-256 of both components is checked |

## Comparison with the response spectrum

`compare_with_mrsm` writes the storey and component tables and the figure. The matched records follow C(T)/Ω_u, so elastic forces
divided by R_μ stand against the response spectrum forces before the §7.5 base shear scaling (p. 41). Drift, elongation and rotation
are not divided; the response spectrum gives them × R_μ (§5.5.1.1, p. 36).

## Limits

- No yielding, no damper, no uplift, no strength loss. With dampers the modes of this building no longer describe it.
- Rate channels of the static correction are left out (they would need the derivative of the record).
- The P-Delta stiffness is that of the gravity state and does not change with the drift.
- Peaks of different channels are not simultaneous, except in the `_Simultaneous` files.

## Tests

`tests/test_component_history.py`: oscillators against `scipy.signal.lsim`, the whole chain against Newmark integration of a small
building with Rayleigh damping, static correction with half of the modes, suite rules, record hashes and the launcher arguments.
[`tools/verify_modal_history.py`](../../tools/verify_modal_history.py.md) repeats the comparison on V156.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md)
