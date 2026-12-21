# M6 device layouts in the gravity worker

The common [comparison](inverted_design.py.md) uses C = 5200 throughout. Preload and dynamic tests have dedicated directories to avoid mixing them with the previous assignments.

[Implementation](nodal_devices.py) · [Nodal audit](nodal_phases.py.md) · [Selection](diagonal_select.py) · [Tests](../../tests/test_nodal_phases.py)

The worker first builds the complete fitted research tower. The parent model and staged `Domain/Native_Device_Assignment.json` describe the original 40 diagonal links. When a study replaces them, `Schedule.json` preserves the exact selected bytes. The selection receipt and schedule digest in `Capture.json` and `Report.json` identify the active alternative. The adapter checks the model and Taylor workbook digests, original tag and frame identities, ordered endpoints, Maxwell cards and retained steel. The 72 conventional steel diagonals must form 36 full X pairs at the four distinct corners of their vertical bays.

## Inverted V

`capture --inverted` uses the [inverted-V design](inverted_design.py) in `Layouts_Study/Common/Selected/M6.json`. At levels 13 and 25, each of 20 bays retains both lower corners. The two legs keep distinct original tags and source frames, and meet at a common existing upper beam node. Each leg spans 3 m horizontally and 3.8 m vertically, giving a 4.84149 m work-point distance. The selected M6 study uses Cd = 6200 kN·(s/m)^0.4 for each leg. The schedule carries the individual K and α values.

The adapter traces each 6 m upper beam from one original column joint to the other across six unique one-metre force-based frame elements. The third segment must terminate at the exact shared apex node. A coincident disconnected point fails this check. The receipt stores each apex, its two device tags and the ordered six beam tags in `beam_paths`. The audit retraces the beams from the post-gravity inventory, verifies the active link ends and rebuilds the per-node FVD lists from the copied schedule. The earlier source chords remain traceable in the staged files.

## Archived diagonal alternatives

`capture --selected` uses `Layouts_Study/Diagonal/Selected/M6.json`. The adapter regenerates the selected links using [the screen](diagonal_screen.py) on actual native work points. Each of the 20 bays uses a single source diagonal. A Single case retains one device on that line. A Twin case has two independent links and two materials in parallel, with the second element tag offset by 800000. The original opposite position stays empty.

## Scope and limitations

Before gravity, the experimental worker removes the 40 original axial links and uses the [existing device factory](../../components/sections/devices.py) to attach Maxwell devices along the selected chords. Each card supplies K in kN/m, Cd in kN·(s/m)^α and dimensionless α. Each material has zero gap. Each link uses local direction 1 and excludes Rayleigh damping. The worker verifies all retained elements, types and ordered endpoints after replacement and the auditor repeats the checks from the gravity capture. The archived model, source maps and production configuration remain unchanged.

The original diagonal weights and masses remain proxies in both studies. Actual device and extender weights are unresolved. The inverted-V geometry can transfer unbalanced vertical forces into the upper beam. Checking continuity alone cannot establish beam, joint or connection capacity. Offsets, eccentric forces, connection plates, clearances and support flexibility require physical detailing. The earlier Twin layout idealizes two parallel units with coincident ends. Static agreement cannot verify peak device velocity, force, stroke, thermal performance or optimality. See [baseline diagonal load paths](m6_diagonal_paths.py.md) and [device units and validation](../../docs/source/components/sections/devices.py.md).
