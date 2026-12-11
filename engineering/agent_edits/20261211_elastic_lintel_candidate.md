# Elastic lintel candidate switch (default off)

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user ("do it", lintel panels as main suspected cause).
- Edited `components/model/assembly.py` (new `lintel_elastic_candidate_factors()`, shell loop uses an elastic `ShellMITC4` for the listed lintel objects only when `OPENSEES_LINTEL_ELASTIC_FACTOR` is set); added `engineering/model_candidates/lintel_wall_objects.json` (100 ETABS wall object ids read from the user's ETABS export), `tests/test_lintel_elastic_candidate.py`, a section in `docs/source/components/model/assembly.py.md`.
- Default behaviour unchanged (variable unset). Factor 0.15 is the L112 full-scale effective bending stiffness; lintel ln/h = 1.33 is outside the paper's tested range; membrane and shear stiffness are scaled by the same factor; no nonlinear capacity.
- Not run to completion: the 3.0 s comparison replay was started and is in progress; no result, no acceptance claim, no nonlinear coupling-beam representation yet.
