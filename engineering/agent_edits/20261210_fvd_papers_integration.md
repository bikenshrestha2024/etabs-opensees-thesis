# 2026-12-10 FVD literature integration check for NLTHA
- Model label: UNKNOWN (not observed in session).
- Read-first contract: 32 physical supports + 44 mesh points, gravity 1.0D+1.0L and Table 5-1 seismic weight untouched; no solver, converter, register value or damping-model change.
- L035 (Chopra and McKenna 2016): an attempt to register its study numbers (2 % damping, 10 modes, 15 % fibre share) was BACKED OUT before commit. The repository already holds L035 as a complete-read, QUALITATIVE_ONLY record (tests/test_chopra_mckenna_2016_l035_20261204.py), and those numbers come from a 20-storey frame without supplemental dampers. The existing decision stands.
- L004 and L029: registered printed numbers searched in the uploaded PDF text (L029 39/39, L004 204/208; the 4 Fig. 21 panel titles are graphics, unchecked). Recorded in the index as CHECKED, not a full read.
- NLTHA --check-only on Worked_Example_V138/XY_StartUp/isolated_model (Gorkha X/Y pair) stops with FileNotFoundError for OpenSees_Load_Conversion_Audit.json. V138 lacks 3 of the 6 required files: OpenSees_Load_Conversion_Audit.json, OpenSees_Source_Model_Metadata_V118.json, OpenSees_Element_Connectivity.json. They need a fresh native conversion and were not fabricated. Native NLTHA stays PENDING.
- Engineering-Validation: SOURCE_CHECKED (no native run).
