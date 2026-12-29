# Storey 13 core section trials

New templates pairing `--inverted-v-steel` and `--steel-round-mm` carry [the pinned CHS basis](../../../validation/20261228_TAPER17/BraceBasis/README.md). Historical configurations remain untagged. Regenerate the model and loads under a distinct study identity.

The alternative `--v-steel` replaces `--inverted-v-steel` and connects steel pairs to the lower beam. Use a separate directory for each. [Wall area](outrigger_storey_sweep.py.md) uses first-storey pier thicknesses, with 12 m X and 6 m Y line lengths.

## Matched 1.5 m opening trial

For V450 use `--v-steel --steel-width-mm 450` and the common concrete schedule below. Add `--narrow` to a second build from the **same original source**. The assembly transforms the inner jambs from x = 10 and 14 to 9.5 and 14.5 m before load and mass integration. The outer jambs, 6 m frame grid, device and steel midpoints, and Y return remain in place. Coordinates vary linearly between fixed cuts at x = 9, 12 and 15 m and the moved jambs. This keeps the slab voids fixed and retains 480 m² per floor. Wall foot nodes follow the central pier. The source ETABS geometry remains unchanged.

The opening is 2.3 m high. The central pier is 5 m long in the sensitivity. Keep its thickness at 1 m and the end piers and header width at 0.5 m. Recalculate first-storey Aw from the new mesh under [NBC §5.1.2](../../../nbc105/WALL_GROUPING_AW_METHOD.md). Save a full report on the 2 m control first. Run the same linear stages for the narrow study, then add `--opening-reference "$control"` to its `linear_layout_matrix` command. [Compare member flags and forces](core_review.py.md). Do not infer construction clearances, anchorage or nonlinear suitability from this test.

## Reproduce the common-size steel comparison

Use the verified clear-beam export as the input. Choose an unused output directory. Keep the approved project declarations, matched records and common device evidence in their respective folders. Start from the project root in the analysis environment.

```powershell
python -m components.model.core_trial "$source" "$study" --widths .5 1 .8 .5 --transfer-y 1.2 --fixed --compatibility-torsion --trial-slab .15 --deep-beams --inverted-v-steel --declarations "$settings" --motions "$matched" --sizing-archive "$archive"
$cases = 0..6 | ForEach-Object { Join-Path $study "M$_" }
python -m components.model.run_all_checks @cases --stages GRAVITY COMBINATIONS DRIFT MODAL MRSM IS_INITIAL DESIGN CHECK --states ULS SLS --workers 2 --update-case-code
python -m components.model.linear_domain "$study"
python -m components.model.linear_layout_matrix "$study" --core --reports
python -m components.nbc105.sizing_schedule "$study"
python -m components.ui.opensees_studio_run_all "$study"
```

For a second study add `--steel-width-mm 450` to the first command and repeat in another directory. For the original X control replace `--inverted-v-steel` with `--common-shs`. Use the same input evidence in all three runs. See [leg geometry](outrigger_layout.py.md) and [member checks](core_review.py.md).

## One wall thickness

`--widths` may repeat one value for the X end piers, X middle piers and coupling beams and another for the Y walls, for example `--widths .6 .6 .8 .6 --transfer-y .8`. The length rule of NBC 105:2025 Annex A §5.1(3), printed p. 76, then uses the connected 12 m and 6 m walls. Mixed X thicknesses keep the stricter rule for each pier.

Every brace type takes the same tubes. Combine `--common-shs` (X), `--v-steel` or `--inverted-v-steel` with `--steel-width-mm 400 --steel-wall-mm 16`. The allowed tubes are in `TUBES` of [outrigger_layout](outrigger_layout.py.md). The brace behind a damper keeps 400 × 400 × 20 mm for its weight.

`--steel-wall-mm 16 --steel-rib-mm 90 14` adds one flat rib of that depth and thickness along the middle of each tube face of the steel braces. Dampers get no ribs. It needs a resized tube.

`--steel-round-mm 457.2 19.05` uses one round tube of that outer diameter and wall instead. It cannot be combined with a square tube size or ribs.

`--deep-beams` gives 480 × 1,000 mm beams on every floor and `--beam-mm 550 1000` another size, up to 0.55 m². The current building uses 550 × 1,000 mm. Use one size over the full height and in every layout, so that outrigger positions stay comparable. `--shallow-floors` keeps 600 × 800 mm beams on named floors and breaks that rule. It is only for tests. `--columns-mm 1100 1250` sets the small and large square columns.

## Isolating M3 sizing effects

Start from the original clear-beam wall-edge export. In a new folder use `--fixed --compatibility-torsion --widths .6 .6 .6 .6 --transfer-y .6 --trial-slab .15 --source-600 --layouts M3` and the same project declarations. As separate studies use `--deep-beams` for 480 × 1,000 mm at unchanged area, or replace the slab value with .13 for the slab-only test. Keep the reference options and add one `--m3-factor` per fresh folder for the following studies.

| Factor | Change |
|---|---|
| transfer | Three storey 13 Y webs at 700 mm |
| coupling | 500 mm wide coupling beams centred on 600 mm walls |
| braces | 400 × 400 × 20 mm square tubes |
| column-control | Reference columns, gross beam weight |
| columns | 1,250 and 1,400 mm square columns, gross beam weight |

Use `--stages COMBINATIONS DESIGN --states ULS` on each pilot. Use the separate column control because the original clear lengths cannot validate enlarged supports. The common-size comparison uses the reference options with `--common-shs --deep-beams` across all layouts. Omit `--layouts M3` and supply both the sizing archive and registered motions. Run all linear stages for both states. Review every flag separately.

## Fixed opening comparison

To compare the [guided header sensitivity](wall_effective_stiffness.py.md) with the beam-shell reference, repeat the BEAM build below in a fresh GUIDED folder with `--guided-header` replacing `--beam-shell-trial`. Run the same stages on GUIDED/M0 through GUIDED/M6, then use `python -m components.model.linear_layout_matrix GUIDED --core --baseline BEAM --open`. Retain the same source export, inputs, 32 supports and all M0–M6 framing layouts.

For a matched pair use the same original export, declarations, motions and sizing archive on both builds. The second build adds only the header sensitivity. Keep outputs in separate folders.

```powershell
python -m components.model.core_trial ORIGINAL WALL --fixed --widths .50 .75 .70 .50 --transfer-y 1 --declarations INPUTS.json --motions MATCHED --sizing-archive STUDY_ROOT
python -m components.model.core_trial ORIGINAL BEAM --fixed --widths .50 .75 .70 .50 --transfer-y 1 --declarations INPUTS.json --motions MATCHED --sizing-archive STUDY_ROOT --beam-shell-trial
python -m components.model.run_all_checks BEAM/M0 BEAM/M1 BEAM/M2 BEAM/M3 BEAM/M4 BEAM/M5 BEAM/M6 --states ULS SLS --stages GRAVITY COMBINATIONS DRIFT MRSM DESIGN IS_INITIAL CHECK --workers 1 --update-case-code
python -m components.model.linear_layout_matrix BEAM --core --baseline WALL --open
```

Run the same stages for WALL if there are no saved results. Use the project declarations only where the load exclusions are confirmed. See the [header model limitations](wall_effective_stiffness.py.md).

[Source](../../../../components/model/core_trial.py) · [Result review](core_review.py.md)

[Seven-layout comparison and verified load-case inventory](../../../validation/20261223_CORE_TRIAL/README.md)

Run from the repository in the thesis environment. Use the original 95 m clear-beam export with its wall-edge plan. Use a new short output path for each sensitivity. These are research parameters in metres.

```powershell
python -m components.model.core_trial ORIGINAL NEW --widths .50 .75 .70 1.60 --transfer-y 1.00 --motions REGISTERED_FOLDER --sizing-archive STUDY_ROOT
python -m components.model.run_all_checks NEW/M3 NEW/M5 NEW/M0 NEW/M1 NEW/M2 NEW/M4 NEW/M6 --states ULS SLS --stages GRAVITY COMBINATIONS DRIFT MRSM DESIGN IS_INITIAL CHECK --workers 1 --update-case-code
python -m components.model.linear_layout_matrix NEW --core --open
```

The four values give X end, X centre, Y and header thickness. The optional transfer override covers all three Y panels at 45.6–49.4 m. Check the local thickness transition for stiffness irregularity and force transfer. No new supports, opening relocations or extra links are introduced. The template keeps source hashes and original section API results. It rebuilds member weights and mass, verifies centreline topology and reuses the unchanged corner and slab connection scheme. Recheck physical overlap, usable floor area, offsets, beam clear lengths, bearing and joint reinforcement for a real revision.

The original NBC §5.1.2 grouping uses four 6 m X lines and three 6 m Y walls. Net first-storey areas are 8(t_end + t_centre) and 18t_Y in m². Multiply each by 0.2 + (6/95)² for the trial period input. No higher header or local thirteenth-storey thickening enters this first-storey area. The selected grouping remains a research interpretation.

Use `--declarations FILE` for a documented project combination mapping in new copies. See the [schedule](../nbc105/linear_combination_schedule.py.md). Keep undeclared actions pending. Use the linked GUI to run all linear stages. Time histories require their own assignments and verification. M2, M4 and M6 omit the damper host braces without supplemental damping in this elastic comparison.

For both Studio files use `python -m components.ui.opensees_studio --save-case-projects NEW/M3 --project-name CoreC_M3` for each layout. Open the generated launchers to use the thesis dock. Native project files contain review geometry and loads. The shared OpenSeesPy runner owns the audited analysis.

Pass both `--motions REGISTERED_FOLDER --sizing-archive STUDY_ROOT` to recheck the eight waveform pairs and rebuild the common inverted-V sizing review in each damped case. Alternatively use the linked device workflow to save that review before starting. The elastic comparison keeps host weight, omits host stiffness and adds no supplemental damping.

## Fixed core and initial analysis

Use `--widths .50 .75 .70 .50 --transfer-y 1 --fixed` in place of the projected header trial above. Keep all 100 openings, pier centre lines and support coordinates. Add `--declarations FILE` for the project-specific §3.6 and §4.3 applicability decisions. Pass both motion and sizing inputs when preparing the damped layouts. The trial template clears prior nonlinear assignments.

In two additional, empty output folders repeat with `--frame-trial control` and `--frame-trial larger`. Compare these two gross-weight models to each other only. Revised dimensions have no new native beam quantity proof. The larger set uses 700 × 1050 mm beams and 1250 and 1400 mm square columns. All frame nodes, end releases, material moduli and unit weights must match the parent. Trial selection requires new offsets, native quantities and detailing.

## Recorder audit and stiffness review

Use `--compatibility-torsion` together with `--fixed` to make a new seven-layout comparison with the same beam-shell reference. The selected 42 objects are a project-specific test. This option excludes the guided shell and enlarged frame alternatives.

## Section sizing and source wall

Use `--source-600 --widths .60 .60 .60 .60 --transfer-y .60 --trial-slab .15 --fixed --compatibility-torsion` with the original clear-beam export, declarations, motion directory and sizing archive for the source wall reference. The builder keeps every original wall assignment including transfer storey and coupling widths. The review retains flags on 2 m piers under the project interpretation of [NBC Annex A §5.1(3)](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=98). The older 500 mm end pier trial used 2000 mm divided by 4. This was a sensitivity assumption. The original wall remains 600 mm.

For separate pilots choose `--layouts M5`. Optional `--deep-beams` keeps 0.48 m² gross beam area with a 480 × 1000 mm rectangle. The research slab range of 125–150 mm and the selected sections have no design approval. Recheck clearance, joint geometry, axial load, anchorage, punching and deflection before selection.

## Wall area for the empirical period

`build_template` measures Aw from the first-storey piers with [`pier_wall_areas`](../inputs/grouped_wall_aw.py.md): two connected 12 m X walls and three 6 m Y walls. Trials built from 23 to 24 December 2026 used `Lwi` = 6 m for the X walls. Their Aw X is 5.5 % too low, so their ULS ESM base shear in X is too low. Rebuild those trials before using their ESM or MRSM results.

## Inverted-V centre wall study

The `--centre-y` option applies the thicker Y line at x = 12 m for 25 storeys. The equal outer Y lines stay at x = 6 and 18 m. Set the 13th-storey thickness to the outer value. All X piers and headers must match. This option requires inverted-V steel. Use separate destinations for M30, M35, M40 and the M45 control. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Exported-size control and coupling check

A column-only resize can retain the 600 × 800 frame beams. The clear-beam length deductions still come from the original export. Check revised face offsets and overlapping volumes before detailed design.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

## Steel plates in the walls

`--wall-plate-mm 25` puts a steel plate of 25 mm into every wall pier at every storey, and none above the doors. The built model is read back and must hold exactly this plate. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).
