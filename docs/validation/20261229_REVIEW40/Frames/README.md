# Matched RC frame and pier inputs

## What the two arms can share

Use the **matched_id** column in Map.csv for both a uniform 36 mm control on R39 geometry and the 55 mm U55R39 case. All seven layouts use the same 83 mechanical frame templates for 1,778 beam zones and 450 columns. These cover 3,300 beam segments and 450 column elements. The 25-storey wall schedule and diagonal groups are identical between Cage17 and the archived P36 runs after removing demand and plate fields. The 225 piers, 100 header openings and 1,150 boundary panels match the available R39 mesh. Tables/Sources.csv gives the model and input identities.

Do not treat the old P36 runs as that control. The **witness_id** column recreates the earlier nominal assignment. Compared with the matched one, 184 beam zones on 264 elements and 170 columns have changed. Across both families there are 168 dimension changes, 344 changes in bar position, diameter or count and 338 changes in hoop arrangement. The counts overlap. The **trialF_id** column keeps the unadapted parent visible. It does not fit the 40 resized receiver beams.

The common schedule takes these data directly from the project.

- Other than the 120 receiver zones, use the original Trial F positions and tie parameters. The exported fibre centroids reproduce the archived coordinates. A and B column patterns remain unchanged from Trial F. Trial F and historical P36 are different assignments.
- The four 1,168 square receivers use Review 37 RobustFit positions and 40 mm beam cover. Recover the analytic 508/6 mm pitch from the rounded CSV. Top/bottom counts at wall, middle and opposite end are 9/9, 7/13 and 7/7. The 36 square 1,175 receivers use the 72 published Shift55 end profiles, including the eight shifted lower rows, and the 5/13 middle profiles with 25 mm cover. Both families use Ø40 main and three Ø20 side bars per side with eight Ø16 legs at 75. These are local fibre idealizations. No alternate Fe500 receiver, shifted column coordinates or hypothetical support block from the separate routing test was imported.
- Concrete M45 and Fe550 reinforcement are retained. The historical Steel02 modulus is 199,947.9615 MPa with hardening 0.02. This is the actual bar law in the witness scripts. The adapter preserves steel geometry and records the historical material card without assigning a new solver. The separate plate module uses E = 200,000 MPa and Fy = 345 MPa. The arm comparison requires consistent material laws, including CHS_IS800_PIN_V1 for active steel braces.
- For both arms retain the gross 600 mm pier, gross steel ratios, bar sets, assigned end lengths, 40 mm nominal wall cover and the all-ends confinement option. The latter assigned confinement to 132 pier rows without additional end bars. At Y12_Z4-8_X6-12 the end length is 1,200 mm, the end steel is 12Ø25, horizontal reinforcement Ø20 at 125 and web vertical reinforcement Ø12 at 125. The net thicknesses are 564 and 545 mm. Call wall_steel_plates.concrete_only once to scale gross-area steel ratios to net concrete, as DesignedModel.walls does. The verifier checks conserved steel area in both arms.
- Header details are the frozen historical diagonal inputs. Use their own angle and bar area per opening in both arms. Any replacement must be explicit and common to both. A full model comparison also needs matching cracked torsion factors, frame and wall confinement, beam axial multiplier, support and gravity conditions, P–Δ, damper hosts and the same forcing and integration procedure.

## Offline use

From the thesis checkout with Python 3.11+, NumPy, psutil and the original sibling output folders, rebuild into a fresh directory with assertions enabled.

```powershell
$src = '../outputs/Study40/Frames'
python -B "$src/frame40.py" "$src/Recheck"
python -B "$src/verify.py" "$src/Recheck"
```

frame40.py reads archived Depth650_4000 runs, Cage17, Study33/Cages, Study39/U55 and the published Review 37–39 catalogues. verify.py reads saved exports strictly as data. It checks all 42 witness scripts against the section registry, restoring all 99 tagged sections and 1,298 longitudinal fibres per script. It then confirms that changing the plate field in memory leaves RC geometry and panel partitions unchanged, and rejects the historical cage on the R39 dimensions. The probe has no mass or gravity recomputation. A separately assembled control with its own model/configuration hashes, seismic mass and gravity is still required.

In an isolated consumer, make the repository and Frames directory importable. Use the externally verified file digest and actual thickness of each arm. The example returns inputs only.

```python
from pathlib import Path
from frame40 import arm_inputs

tables = Path('../outputs/Study40/Frames/Tables')
frames, rc = arm_inputs(tables, model_file, model_sha256, plate_mm)
# frames maps each zero-based RC element index to eleven positional arguments
# for DesignedModel.section, before its torsion_factor and confined arguments.
# rc['walls'] carries physical reinforcement and arm-specific plate and net sizes.
# rc['boundaries'] is regenerated against the given model. No file is replaced.
```

For a separate historical replay, pass legacy=True explicitly and the original 36 mm model. Map.csv preserves frame list indices, ordered nodes and object identifiers. Sections.csv contains local y and z coordinates in mm and area in mm². The geometry hash excludes torsion and material-law adjustments. The digest manifest checks file consistency, and the caller must independently verify model identity.

## Runtime boundary

The current depth650_sections.build_design binds the original seven-model study and its original 49 load combinations per layout. Its _headers routine requires a 36 mm plate on all 3,200 pier shells. Its _beam provider enforces 25 mm cover and regenerates symmetric layers. Passing the new tables to that function would reject or misrepresent the altered sections. In particular it cannot recreate the special 40 mm cover or the lifted layers. The generic DesignedModel defaults also do not read the explicit CSV positions. Use a distinct isolated provider consuming the returned arguments and test its resulting material cards, element tags, panel partitions, torsion and angular header mapping. Keep the production identity checks intact. The returned data are not a substitute for a solved design, a reinforcement approval or a solver-ready Reinforcement_Design.json.

