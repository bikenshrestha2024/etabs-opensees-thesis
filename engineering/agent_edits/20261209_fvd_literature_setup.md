# Edit evidence: FVD setup for the damped outrigger (2026-12-09)

- Model: UNKNOWN (not observed). Preflight acknowledged (32 supports + 44 shear-wall mesh points; 1.0D+1.0L gravity separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched).
- Status: LITERATURE_PROCEDURE_RESULT; SOURCE_CHECKED only; no native run.

## Change
- `components/sections/damped_outrigger_analysis.py`: `fvd_setup_from_literature(...)` composes existing published procedures: alpha bracket 0.3-1.0 (L115), Tan 2014 optimum Cd (L116), energy-equivalent Cd at the chosen exponent, K = rho*Cd from L158 Eq. 12-15. Returns K, Cd, alpha (kN, m, s), peak force, stroke, Yang 2021 comparison, sources, status.
- `tests/test_fvd_literature_setup_20261209.py` (written first; 10 failed, then pass).
- Docs: `docs/source/components/sections/damped_outrigger_analysis.py.md` paragraph added.
- Not changed: devices.py, assembly.py, GUI, any default. The user enters the returned K, Cd, alpha in the FVD_MAXWELL mapping.

## Ruling
L158 Eq. 15 needs a total elongation u_tot from an assumption not reproduced there; this function uses u_tot = device amplitude (keq = force / total deformation at the design amplitude). Cost if wrong: K shifts; check against `maxwell_harmonic_cycle` and the native run.

## Pending native inputs
Core EI, mass per height, column EA, outrigger arm r, outrigger position ratio, omega1, device amplitude from the native analysis, brace axial stiffness. Capacity, stroke and temperature checks not covered.
