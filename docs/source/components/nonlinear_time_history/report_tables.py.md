# Tables of a run

The Braces table for [tagged CHS models](../../../validation/20261228_TAPER17/BraceBasis/README.md) shows design T and C separately from nonlinear nominal force ratios. Near-reference flags do not establish actual instability or cyclic deformation acceptance.

Plated piers retain the gross RC columns as comparisons. For new recorded splits the Wall piers sheet also lists signed total, plate, RC and jamb forces at the same peak, along with cut height and time from the start of the analysis window. See [composite shear](composite_shear.py.md).

[Source](../../../../components/nonlinear_time_history/report_tables.py) · [Run report](run_report.py.md) · [Recorders](full_recorders.py.md)

`build` turns the saved files of one run into the tables of the [Excel and Word report](run_report.py.md). It reads the native peaks, the [member histories](member_histories.py.md), the [material states](material_states.py.md) and the [wall and coupling-beam checks](wall_coupling_checks.py.md). It runs no solver.

| Table | One row for each |
|---|---|
| Storeys, Slabs | Storey |
| Beams, Columns, Walls | Element |
| Wall piers, Openings, Coupling beams, Braces, Dampers | Member |
| Wall planes | Whole wall on the planes through its openings, with the summed shear and the net area |
| Wall shear ACI | All walls of a direction in a storey, then every pier, against [ACI 318-25](aci_wall_shear.py.md). Runs before 25 December 2026 do not have it |
| Steel plates | Pier with a plate: shear, axial force and moment in the plane, shear and moment out of the plane, torsion, and shear against 0.90 × 0.60 Fy A, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126. The three forces together are compared with the real yield strength, 1.1 Fy without a safety factor (Table A3.2, p. 9.1-6). At 1 the plate yields and its strain decides. Runs that started before 23:36 on 27 December 2026 saved the in-plane forces only, and the first of them only the shear |
| Concrete strengths, Section strengths | Member type and size: [unconfined and confined strength](../nbc105/member_strengths.py.md) |
| Material states, Material state count, State timeline | Element, storey, time |
| Building history, Storey histories, Histories, Energy | Time step |
| Run time | 5 s of the record: steps, iterations, solving and recording time from [`Step_Performance.csv`](step_performance.py.md). Runs before 24 December 2026 do not have it |
| Checks | Check with its value, limit and basis. Piers above the stress limit and piers with too few horizontal bars are two rows |

Signs: the axial force of a table is given as separate tension and compression, both positive. Shear, moment and torsion are the largest absolute values of both ends. A pier has its out-of-plane shear and moment and its torsion as well. The end moment of a coupling beam is its mid-span moment plus or minus shear times half its length at the same time step.

Long histories are shortened for Excel. Every peak step is kept. The note above the table says how many steps are left out.

The energy error is the largest error divided by the peak input energy, as in [energy balance](energy_balance.py.md). The Energy sheet divides the error of every step by the same peak. The recorder file divides by the input so far, so its first steps can read up to 50 % for an error of 0.0001 kJ. Storey shear and support reactions differ by the inherent damping forces, see [recorders](full_recorders.py.md), so their check uses a limit of 10 %.

A table without data is left out, and `missing` names it. A layout without braces or dampers does not count as missing them.

The elastic tower saves forces but no rotations. Its critical beam and column are then the ones with the widest moment range, and its braces are listed without a strength or an extension.

**Storeys** gives the peak drift at the floor edges, the drift at the floor centre and the peak floor twist. **Storey histories** follows the drift and the twist of every storey in time. The difference between edge and centre shows how much the asymmetric building turns.

## Members past yield

`Yielding` lists every member type with its number, the number past yield, the first time, the time when half of them had yielded, and the roof displacement and base shear at the first yield. The rules are in [first_yield](result_book.py.md). `Dampers` also gives the movement of the stiff arm alone, which is the largest force divided by the arm stiffness. That movement takes no energy.

`dampers` gives the damper table alone. The [page of a run](run_page.py.md) uses it.

## Review 53

The earlier brace force table reports axial action. Bending releases at the ends of a bowed fibre brace permit internal bending. The older caption no longer implies zero bending throughout.

## Review 54

The assignment row now states its scope and calls for separate verification of plate bindings and response.
