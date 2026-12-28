# Taper17 signed actions and M4 ULS spectra

[Reports and data](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_23/README.md) · [Previous five layouts and 19 P36 windows](../20261229_TAPER22/README.md)

Run `python -B docs/validation/20261229_TAPER23/verify23.py` at the repository root with Python 3.11 or later and assertions enabled. It reads the archived files offline. It checks source hashes, stage completion and model identities, recalculates peak drifts and signed beam ratios, and verifies report indexes and Office files. Keep the preceding archive alongside it. The generation scripts depend on the original study workspace. They are retained for audit and must be kept separate from solver control.

- **M2** adds all 13 completed elastic stages, modal results, frame actions and reinforcement checks. The ULS Y modal mass is 90.006762%. The independent quarter-load frame check includes P–Δ. No static damper force is credited.
- **M0 and M2** each add 64 signed cuts at storey 20. The verifier also revisits 64 M6 cuts in the preceding archive. The two allowances apply to bending only. Torsion stays paired with the bending from that cut. The 1.05 study factor and 1.005 selector are calculation settings, not code acceptance limits.
- **M4** has a separate six-case ULS spectrum table, model identity and archived modal inputs. The snapshot excludes M4 from the six-layout member totals. The M4 preparation files contain no completed member review.
- **P36** uses the original 19-window records, fingerprints and repeat remarks. No Taper17 nonlinear results are inferred from them.

The plates still require verification of force transfer, connectors, anchorage and cyclic behavior. The bar trials reuse existing forces. Reanalysis with a separate design identity and joint and wall detailing checks are required before adopting any change.
