# Wall and coupling-beam checks

For plated walls the accepted-step recorder adds `at_peak_shear_kN` to each cut, with signed total, plate, RC and jamb-link contributions at peak absolute total shear. `rc_shear_kN` contains independent signed RC extrema. The two serve different purposes. `Wall_Pier_Checks.csv` identifies the winning cut and simultaneous signed forces when available. The original gross RC columns remain a hypothetical comparison under total shear. Unavailable components stay blank in earlier runs. See the [P36 recovery guide](composite_shear.py.md).

The optional `shared` dictionary receives raw signed force vectors indexed by
element for the [storey recorder](full_recorders.py.md) at this state only.
All six pier actions must be finite before the envelope is updated.

[Source](../../../../components/nonlinear_time_history/wall_coupling_checks.py) · [Runner](damped_outrigger.py.md) · [Beam hinges](../model/lintel_beam_hinge.py.md)

`PierForces` adds up the wall forces of every pier cut at each accepted step. It writes its file every 50 steps and at the end or a stop of the run. `latest` holds six actions of every cut at the current step for the [member histories](member_histories.py.md): in-plane shear, axial force and in-plane moment, then shear and moment across the wall, and torsion. The elastic model splits some shells at the wall edges, and the cut then adds up all their parts. `attach` records the peak force of every wall element and the peak force and rotation of every coupling-beam hinge during a nonlinear run. `review` reads them after the run and writes `Wall_Coupling_Checks.json`, `Wall_Pier_Checks.csv` and `Coupling_Beam_Checks.csv`.

- **Walls with openings.** The signed forces on each cut are summed for each pier between openings and compared with the NBC 105:2025 wall shear review. Web steel is the project layout, two curtains of 20 mm bars at 200 mm, Fe550. Runs with designed steel use the bars of that design.
- **Coupling beams.** Hinge rotation is compared with the plastic rotation limits of the selected backbone.

The coupling-beam links that run beside a pier are part of its cut. Records made before 23 December 2026 have no simultaneous forces. `review` then uses the signed envelope, which is an upper bound for the walls and leaves the links out. `shear_basis` names the source. A short trial does not show the demand of a full record. The rows are a screen and not code acceptance.

## Short trials (22 December 2026)

M2 with 20 FVDs, Kobe XY, ULS, 0.3 s in 30 steps, confined column cores. No step failed or was split. Three runs at once took 12 to 13 s per step and 4.9 GB each.

| Coupling beams | Wall ends | Highest pier stress / limit | Highest beam shear / strength | Beams yielded |
|---|---|---:|---:|---:|
| Hinge | Web | 0.103 | 0.47 | 0 of 100 |
| Wall elements | Web | 0.105 | not measured | not measured |
| Hinge | End zones | 0.105 | 0.46 | 0 of 100 |

All 225 piers stayed within the screen. The motion is still weak at 0.3 s, so these rows show that the checks run and not how the building performs. The pier column uses the signed envelope of these runs. No opening among the 100 has edge steel on file.

## Corrected shear, 23 December 2026

The first version added absolute node peaks. Weight makes a wall panel push sideways on its two lower corners with nearly equal and opposite forces, and the absolute sum counted both as shear. For one base pier it reported 2,119 kN with wall elements and 3,209 kN with hinges. The signed bounds are 459 and 347 kN. **The reported 50 % difference between the two models was not real.** The stress ratios above were 0.27, 0.40 and 0.37 before the correction.

The stiff links made the hinge model look worse. They tie each coupling beam to the pier edge with ten times the beam section and run beside the wall over the beam depth. In the first 0.08 s of a repeated hinge trial the links carried 7,984 of 14,607 kN beside the beams of the central base pier, about 55 %. The peak shear of a side pier was 273 kN on both cuts, below and beside the beams, which confirms the balance. In a five-storey elastic pier test the links raised axial stiffness by 4 % and changed lateral stiffness by about 1 % compared with links that carry no axial force through. They move force locally and have little effect on the building response. Read wall stresses beside the coupling beams with care, because the elements there carry less than the full pier force.

On a small wall with known loads, the new sum returns the applied shear and weight at every cut, including the row beside a stiff link.

## Corrected links, 23 December 2026

The links no longer run load past the wall, so stresses beside the beams can be read again. On a small coupled wall the edge strip was 0.54 to 0.79 of a fine shell mesh before and is 1.10 to 1.12 now. Pier totals stay the better number for design checks. The pier cut counts the shear tie as well. See the [validation note](../../../validation/20261223_JAMB_LINK_LOAD_SHEDDING.md).

## Recorder audit and stiffness review

The section file is read once per review. Shear continues to use the largest absolute accepted-step cut value for the matching pier, including all elevations. An incomplete cut file is an error. With `save=False` the review returns data without replacing saved checks.

## Whole walls on the planes through their openings, 24 December 2026

NBC 105:2025 Annex A §5.6(1), printed p. 79, asks for the shear strength of a wall with openings at the critical horizontal planes through the openings. `plane_rows` makes this check beside the check of every single pier. NBC does not say how a single pier between two openings is graded, so both results are shown.

- `wall_planes` joins the piers of one wall that an opening separates. A wall without openings is a plane of one pier.
- The shear is the sum of the piers at one instant. `PierForces` updates the sum at every accepted step. Older runs use the saved member histories, which hold one value every 0.02 s.
- The stress is this shear over 0.8 times the net area of the piers (Annex A §5.2(1), printed p. 76). The limit is the one of the piers (Annex A §5.2(3), printed p. 77).
- A cut at the top of the openings runs through the coupling beams and is left out.

`Wall_Plane_Checks.csv` holds the table. The summary adds `planes`, `plane_screens` and `highest_plane_stress_ratio`.

`Wall_Shear_ACI_Checks.csv` compares the same run with the [wall shear rule of ACI 318-25](aci_wall_shear.py.md), for all walls of a direction in a storey and for every pier. The summary adds `aci_wall_shear_use`. The mean of the records decides, so one run gives no verdict.

M6 with FVDs, Kobe XY, ULS, first 9 s, M45 walls. These are trials and not an acceptance.

| Walls | Highest pier ratio | Piers above the limit | Highest wall ratio | Walls above the limit |
|---|---:|---:|---:|---:|
| All 600 mm (14 s of the record) | 1.90 | 75 of 225 | 1.42 | 32 of 125 |
| 500 mm end piers, 1,000 mm middle piers, 800 mm Y walls | 2.14 | 56 of 225 | 1.19 | 13 of 125 |
| All 600 mm, coupling beams with half the strength | 1.64 | 59 of 225 | 1.30 | 24 of 125 |

The side pier in compression takes most of the shear while the pier on the other side is in tension. The sum over the wall does not depend on how the piers share it.

## Plate forces

`PierForces.latest` ends with the shear, axial force and in-plane moment of the steel plate, then its shear across the wall, its moment across the wall and its torsion. `PLATE_PEAKS` names their peaks. Runs that started before 28 December 2026 have the first three only. The moment is taken about the middle of the pier, as for the whole pier. `Wall_Pier_Section_Forces.json` keeps the lowest and highest value of each as `plate_shear_kN`, `plate_vertical_kN` and `plate_moment_kNm`. The [test](../../../../tests/test_wall_steel_plates.py) compares them with the node forces of the plate elements.
