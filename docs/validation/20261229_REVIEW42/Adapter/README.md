# Study 42 | Matched reinforcement input

`Profiles.csv` lists 15 checked exports. The L5 frame uses a 55 mm embedded plate at storeys 1–5 and 36 mm above. U55 uses 55 mm throughout. C36 uses 36 mm throughout on the revised frame. Each gross wall is 600 mm. The assignments reserve 545 or 564 mm for the concrete shell and pair it with the steel shell at common nodes. This idealises full compatibility. The resulting share of shear must be recovered from concurrent, signed responses at the same cut and time.

## Evidence

- All 15 profiles use the same verified Study 40 frame signature. The adapter reads the individual bar coordinates and transfers all 3,300 beam segments and 450 columns, including the reduced torsional stiffness at 42 beam objects. The 83 section templates produce 90 distinct installed frame sections.
- The three M5 profiles with model-specific ULS coupling demand files also passed the offline declaration checks and a separate runtime input check. The header tables compare the existing elastic CQC demand to the assigned diagonal strength for each of the 100 openings. The hinge strength derives from the bars at the actual diagonal angle of each opening.
- The other 12 profiles have geometry coverage only. Their input packs require a separately verified, matching 96-mode ULS coupling demand file. No M5 demand is substituted for a missing layout.
- The command recorder checks native section and panel declarations without importing OpenSeesPy. No gravity or earthquake steps were solved by these tests. They establish neither dynamic response nor member resistance. The all-ends confinement assumption extends beyond the designated zones at 132 pier ends and should be identified with the analysis settings.
- The schedule deliberately omits legacy frame capacity results. Recover beam and column demands separately and use matching reinforcement, depths and transverse steel for resistance checks. An absent resistance or recorder is an open check.

## Reproducing the checks

Use the thesis environment with the original `outputs` tree and unchanged study engines, exports and `Study40/Frames` tables. Keep one model per interpreter. From this directory run the following commands to build a new M5 pack into an unused directory and verify it.

```powershell
python -B check_adapter.py L5R40 M5 checks/L5R40
python -B verify_profile.py L5R40 M5 --packs checks
python -B verify_profile.py L5R40 M6
```

Replace `L5R40` with `C36R40` or `U55R39` for the M5 comparisons. Pass `--outputs` with the source outputs directory if relocated. A reviewed M5 pack can also be checked directly with `python -B verify_profile.py L5R40 M5`. Rebuild packs after changes to source files or line endings and independently verify their provenance. A mismatch in a pinned source halts the check.

## Isolated worker integration

The context manager binds the pinned engine inside a fresh process. Import engine modules inside this context. Keep the existing dispatcher and other workers separate.

```python
from pathlib import Path
from matched_sections import runtime

with runtime("L5R40", "M5", Path("L5R40")) as ctx:
    from components.ui.opensees_studio_case import load_case
    case = load_case(ctx.arm.case)
    assert ctx.runner.coupling_demand(case, "ULS") == ctx.arm.header
```

The outer worker handles motion orientation, duration and initial state, resource limits, the output directory, all member recorders, analysis steps and result validation. The adapter starts no worker.
