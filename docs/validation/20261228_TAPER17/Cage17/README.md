# Taper17 frame inputs and static checks

The separate M0–M6 models use 4,000 mm storeys, with 3,800 mm at levels 13 and 25. Every layout has the same reinforcement schedule. RC strength inputs use M45 and Fe550.

| Cage | Longitudinal bars | Hoops and pitch | Column storeys |
|---|---|---|---:|
| A | 20Ø36 | 6 legs Ø12 at 75 mm | 276 |
| B | 28Ø36 | 8 legs Ø12 at 75 mm | 112 |
| C | 48Ø36 | 8 legs Ø12 at 75 mm | 48 |
| D | 44Ø40 + 12Ø36 | 8 legs Ø10 at 60 mm | 14 |

The revision changes 170 of 450 column storeys and 22 of 1,778 beam zones. The highest steel fraction is 3.99447%. The section schedule retains 650–1,100 mm beam widths and 1,050 or 1,150 mm depths. Beam width never exceeds depth.

## Reproduction

Set `CAGE17_REPO` to the repository root when running from a separate directory. From the isolated Taper17/Engine folder on this workstation use the following commands.

```powershell
& $py -B ../../Cage17/install.py ..
& $py -B ../../Cage17/check.py ..
```

An optional list of layout names after the study path limits either command to those cases. Full runs produce combined tables. Each script reads the candidate study, writes only beside its own file and uses one numerical thread. Both need the project components and Material_Catalog from the repository. The static check requires the new model's 49 result folders and the isolated quarter-frame archive and receipt in `Frame/Common/Inputs`.

## Evidence and limits

- `install.py` verifies build identity, dimensions, cage locations, steel areas, header strength inputs, exact pier plate placement and confined material generation. It captures section commands without launching OpenSees or editing a queue. `CandidateSections.json.gz` contains section inputs only. The confinement table lists material definitions. Its torsion factors are dry-run defaults and may differ from the final element assembly.
- Each 600 mm thick wall includes one plate. Steel takes 55 mm at storeys 1–2, 45 mm at 3–4 and 36 mm at 5–25, leaving 545, 555 or 564 mm net concrete. The 3,200 plated shells exclude coupling headers. The material mapping assumes composite action. Shear transfer, anchorage and constructability need separate evidence.
- `check.py` pairs signed static cases and uses independent modal signs for different force components. The 25 full-building action sets and 16 isolated frame sets include the separate gravity case. Frame checks retain the project's 1.05 moment and shear allowances, 1.4 sway term and 30% post-buckling residual for nominal chevron imbalance. The additional 2.75 adjacent-RC sensitivity is outside the requested research check. The beam force calculation rejects non-negligible beam axial resultants. A rigid diaphragm can suppress beam axial deformation.
- The P–M–M check uses the actual cage coordinates with minimum eccentricity. The strong-column check uses minimum column strengths over non-gravity action sets and the sum of opposing beam capacities. The project uses a strict ratio over 1.2 at 864 nonroof joint directions and reports 36 roof waivers separately. The joint link use measures reinforcement for demand above nominal concrete resistance.
- The static frame summaries exclude brace member strength, wall and coupling beam demand, damper performance and nonlinear histories. No table here establishes design acceptance. Candidate serviceability, frame participation, displacement histories, detailing and load transfer remain separate checks.

The repository inputs are under `docs/validation/20261227_DEPTH650_4000` in ResearchBasis.json, Frame/Nominal/DirectPull and MemberChecks/Common.json. The revised schedules are under `REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050` in SECTION_RECHECK/Static_columns.csv and LOMA_YX_REVIEW/Beam_bars.csv. The scripts check source digests and regenerate candidate actions from matching result files. No old analysis forces feed the new static check.
