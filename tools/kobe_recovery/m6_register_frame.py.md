# M6 Direct frame and device parameter register

`catalog(direct)` returns parameter rows and bibliography records for a private Kobe Direct pair. Run from the repository root with that root on the Python import path. The reader opens existing artifacts only. It neither starts OpenSees nor writes analysis files.

```python
import os
from pathlib import Path
from tools.kobe_recovery.m6_register_frame import catalog

rows, references = catalog(Path(os.environ["M6_REGISTER_DIRECT"]))
```

Set `M6_REGISTER_DIRECT` to the directory containing `XY` and `YX` under `Load_Path/Step_Trials`. Keep the matching `Load_Path/SharedPair/Sizing` tree. Run `python -B -m pytest -p no:cacheprovider -q tests/test_m6_register_frame.py` to include the private integration test. With no variable the synthetic tests run independently. Keep generated rows private.

## Traceability and checks

- The reader compares both gravity assemblies, Direct settings, assignments, model and demand digests. [Member inventory](m6_member_history.py) verifies the gravity, replacement tags and native endpoint mapping. The frame counts include subdivisions. The exported material assignment and implementation define the inputs. No live material state is queried. The original EDB digest and project verification remain unavailable.
- Each RC section uses local y and z bar counts. Legacy per-side counts and residual stress fields are inactive in the corresponding Fiber and Concrete04 commands. Compression inputs carry their solver sign in MPa, with 1 MPa equal to 1,000 kN/m². Mander intermediate strengths and strains are positive magnitudes. The [confinement helper](../../components/sections/mander_confinement.py) reproduces every archived intermediate and checks signed peak and limiting strains. The column hoop strain comes from the project default and is checked through those calculations.
- The project applies the weaker-direction pressure to an equal-pressure formula and adopts a wall assessment coefficient for the crushing cutoff. Those choices, torsion, assumed steel properties and trial cages require validation. Preliminary ETABS demand summaries informed the cages. No drawings, capacity or acceptance checks follow from the register.
- The active [native driver](history.py#L300-L305) installs axial Maxwell links in place of the original diagonals. The steel weight proxy is reconstructed from source properties. See [the separate mass ledger](m6_mass_inventory.py.md) before changing gravity or inertia. The archived plan fixes the actual endpoints even where workbook bays differ.
- [Selection](m6_checks.py) and [extender checks](m6_results.py) verify the earlier reduced-model screens. The reader checks series compliance with E in MPa, A in mm² and length in mm. One N/mm equals one kN/m. The screen uses piston speed, applies the allowance to demand and has no bearing on completed Direct response or acceptance. Parameter limits are sizing targets. Defaults are documented values for omitted arguments. The register flags indirect standard and manufacturer references and unverified hardware properties.

Each row links to source IDs in `refs`. The bibliography gives the publication locator and limits of each citation. Group, model and parameter identify a physical quantity. Row IDs are local to this export. Code locators refer to the accompanying checkout. Numerical equivalence of a newer solver build would require a separate check.
