# 2026-12-05 L092 Akcelyan, Lignos and Hikino 2018: register consumer (tested stiffness envelope)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default or output changed.

Source: supplied PDF 2d74f84a-akcelyan2018_2.pdf (15 pages, Soil Dyn. Earthq. Eng. 113, 488-502). Table 1 (p. 498) re-read: nonlinear viscous dampers alpha 0.38, Kd 119 (estimated, footnote a), 193, 438 kN/mm, Ks 60-179 kN/mm; text: Cd 196 kN/(mm/s)^0.38, Kd 438 kN/mm. All five registered values match.

Changed
- `components/sections/devices.py`: `fvd_stiffness_vs_akcelyan2018` (reads akcelyan.*).
- `components/validation/visual_materials.py`: docstring of `fvd` only. It attributed the OpenSees example K = 300 kN/mm, alpha 0.30 to Akcelyan et al.; the PDF prints neither (the index already recorded this). Comment text only, no code change.
- `tests/test_fvd_akcelyan2018_l092_consumer_20261205.py` (4).
- Guide section, index note, regenerated maps.

Status: new function only; no existing output changed. Envelope of one shake-table test frame, not a permissible range. No NLTHA or native acceptance claimed.
