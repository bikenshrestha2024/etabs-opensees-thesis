# Loma Prieta XY startup verification

**The fixed M0 and M1 installation records match the checked common reinforcement and scheduled end zones.** This audit covers the ULS setup for the requested 4.355–9.855 s window at a 0.0025 s analysis step. It excludes response histories, convergence, progress and completion.

| Installed or scheduled item | M0 | M1 |
|---|---:|---:|
| Confined frame segments | 3,750 | 3,750 |
| Coupling hinges | 100 | 100 |
| E-SFI wall panels | 3,200 | 3,200 |
| P36 plate shells | 3,200 | 3,200 |
| End-zone panels | 1,150 | 1,150 |
| Web panels | 2,050 | 2,050 |
| Buckling-enabled CHS braces | 0 | 20 |

The beam, column, joint, wall and diagonal schedules match the earlier audited M0 installation. All recorded section and panel assignments match after excluding the model-specific design hash, which was checked separately. The coordinate check reproduces 225 piers and 100 openings. Installed end strips agree with the scheduled 400, 800 and 1,200 mm lengths. The M1 brace setup uses 406.4 × 20 mm ribless tubes with 4.84149 m work-point length. No damper is present in either model.

The registered source components have 7,996 and 7,997 samples, spaced at 0.005 s. Their one-sample difference is preserved in the source evidence. Both cover the requested window. No conclusion about time integration or structural performance follows from these setup checks.

[Installed.csv](Installed.csv) contains the verified counts and digests. Run [verify.py](verify.py) with Python assertions enabled and the original fixed files available. It uses the geometry and frame checks from the prior WallAudit and reads no live response channels. The evidence leaves cyclic behavior, transfer between plate and concrete, connection detailing and mesh equivalence open.
