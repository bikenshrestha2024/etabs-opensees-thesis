# Results needed from the nonlinear runs of a damped-outrigger building

This list names every result that NBC 105:2025, PEER 2017/06 (Tall Buildings Initiative), ASCE 7-22 and the damped-outrigger papers ask for, and where the run form (program 46) shows it. 28 of 31 results are shown. Three are open, with the reason in the table.

The form reads the list from [Outputs.csv](Outputs.csv) and shows it in the tab *Response curves*. A click on a line draws that curve for the marked run.

| Group | Result | State | Code, guideline or paper | Curve | Also in |
|---|---|---|---|---|---|
| Earthquake | Ground acceleration applied in X and in Y | Shown | NBC 105:2025 main code §9.3.2.3, p. 47 | Earthquake, spectrum and scale factor | Run queue |
| Earthquake | Record spectrum against the code target, and the scale factor | Shown | NBC 105:2025 main code §9.3.2.2, pp. 46–47; PEER 2017/06 §7.4, p. 7-2 | Earthquake, spectrum and scale factor | docs/validation/20270102_RECORD_SCALING |
| Movement | Storey drift in X and Y at the floor edges, over the height | Shown | NBC 105:2025 main code §5.5.3, p. 37 and §9.3.3.1, p. 48; PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Peak storey drift at the floor edges | Results |
| Movement | Top storey displacement in X and Y over time | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Top storey displacement, velocity and acceleration over time | Results |
| Movement | Top storey velocity and acceleration over time | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Top storey displacement, velocity and acceleration over time | — |
| Movement | Largest floor displacement over the height | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Peak floor displacement | — |
| Movement | Storey drift of M0 to M6 side by side | Shown | Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19 ([DOI](https://doi.org/10.1016/j.istruc.2025.110897)) | M0 to M6: storey drift | Results |
| Movement | Residual drift after the shaking | Open | PEER 2017/06 §6.7.3, p. 6-7. The short runs stop while the building still moves, so this needs a full record | Residual drift after a full record | Full-length runs, later |
| Acceleration | Largest floor acceleration over the height | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4; Yang et al. 2025, §§5.5–7, pp. 8–13 ([DOI](https://doi.org/10.1016/j.engstruct.2024.119083)) | Peak absolute floor acceleration | — |
| Acceleration | Floor response spectra | Shown | Extra result for equipment on the floors | Floor response spectra | — |
| Force | Base shear in X and Y over time | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Base shear and overturning moment over time | Results |
| Force | Overturning moment over time and over the height | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Base shear and overturning moment over time | — |
| Force | Storey shear over the height, by member group | Shown | PEER 2017/06 §7.8, p. 7-3; Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19 ([DOI](https://doi.org/10.1016/j.istruc.2025.110897)) | Peak storey shear, total and by member group | — |
| Force | Storey shear of M0 to M6 side by side | Shown | Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19 ([DOI](https://doi.org/10.1016/j.istruc.2025.110897)) | M0 to M6: storey shear | — |
| Force | Base shear against roof displacement (hysteresis of the building) | Shown | Usual figure for the building response | Base shear against roof displacement | — |
| Energy | Input energy and the share of damping, dampers and yielding members | Shown | PEER 2017/06 §7.8, p. 7-4, asks for the energy-dissipating elements | Energy balance | Dampers M2 / M4 / M6 |
| Dampers | Force against stroke and against speed (hysteresis) | Shown | Yang et al. 2025, §§5.5–7, pp. 8–13; Liu et al. 2026, §§2–6, pp. 3–12 ([DOI](https://doi.org/10.1016/j.engstruct.2024.119083)) ([DOI](https://doi.org/10.1016/j.istruc.2026.112056)) | Damper force, displacement and velocity | Dampers M2 / M4 / M6 |
| Dampers | Largest force and stroke of every damper against its rating | Shown | ASCE 7-22 §18.2.4.6, p. 207 | Peak force and displacement of every damper | Dampers M2 / M4 / M6 |
| Dampers | Force, stroke, speed and energy over time | Shown | Yang et al. 2025, §§5.5–7, pp. 8–13 ([DOI](https://doi.org/10.1016/j.engstruct.2024.119083)) | — | Dampers M2 / M4 / M6 |
| Dampers | Force, stroke, speed and heat proved by tests of the maker | Open | The rating of 3,000 kN and 125 mm is an assumption until a maker confirms it | — | Maker of the dampers |
| Members | Shear and moment of the core walls | Shown | Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19; Tobber, Yang and Najam 2025, §§2–4.3, PDF pp. 3–10 ([DOI](https://doi.org/10.1016/j.istruc.2025.110897)) ([DOI](https://doi.org/10.1016/j.engstruct.2025.119899)) | Wall pier shear stress ratio | Member review |
| Members | Axial force and moment of the wall piers | Shown | PEER 2017/06 §7.8, p. 7-4 | Axial force and moment of the pier with the largest moment | Member review |
| Members | Axial force of the columns that the outriggers load | Shown | Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19 ([DOI](https://doi.org/10.1016/j.istruc.2025.110897)) | Column axial force range | Member review |
| Members | Strain at the wall edges | Shown | NBC 105:2025 main code §9.3.3.2, p. 48 | Vertical strain at the wall edges | Member review |
| Members | Rotation of beams and columns | Shown | NBC 105:2025 main code §9.3.3.2, p. 48 | Beam and column plastic rotation | Member review |
| Members | Rotation of the coupling beams | Shown | NBC 105:2025 main code §9.3.3.2, p. 48 | Coupling-beam hinge rotation by storey | Member review |
| Members | Hysteresis curve of beam, column, wall, coupling beam, brace and damper | Shown | Tobber, Yang and Najam 2025, §§2–4.3, PDF pp. 3–10 ([DOI](https://doi.org/10.1016/j.engstruct.2025.119899)) | Moment and rotation of the beam with the widest rotation range | Members |
| Members | Order in which the members yield | Shown | PEER 2017/06 §7.8, pp. 7-3 to 7-4 | Order in which the members yield | — |
| Members | Steel braces, plates and joints of the outriggers | Shown | PEER 2017/06 §7.8, p. 7-4 | — | Interaction and joints |
| Judgement | Every earthquake inside the limits, one by one | Shown | Decision of this project, stricter than NBC 105:2025 main code §9.3.3, p. 47 | — | Results |
| Judgement | Mean of all eight earthquakes | Open | NBC 105:2025 main code §9.3.3, p. 47: average with more than 7 records, largest value with fewer. Needs all eight finished | — | Results |

## Notes

- NBC 105:2025 main code §9.3.3 (p. 47) takes the largest value when fewer than 7 records are used, and the average when more than 7 are used. This project has eight records and still asks every single earthquake to pass.
- The page numbers are printed page numbers, except where the table says PDF page. Each page was read before it was listed.
- The top storey velocity is the slope of the recorded displacement. All other curves are recorded values.
- NLTHA uses confined concrete and the real strength of the steel. Gravity, ESM and MRSM use the unconfined design strength. The tab *Results* states the values above each table.
- This is research output and no design approval.
