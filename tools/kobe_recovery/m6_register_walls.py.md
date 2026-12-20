# M6 wall, opening, coupling and slab register

The module reads the reviewed Direct XY and YX input pair, the linked wall material audit, detailing tables and isolated test receipts. It neither imports OpenSeesPy nor writes files. The results are private model data. Keep them outside version control.

## Calling the register

From the portable checkout, point `M6_OPENING_ROOT` to the private M6 case directory. Use Python 3.12.

```python
import os
from pathlib import Path
from tools.kobe_recovery.m6_register_walls import catalog, assignments

direct = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
parameters, bibliography = catalog(direct)
schedules = assignments(direct)
```

```powershell
python -B -m pytest -q -p no:cacheprovider tests/test_m6_register_walls.py tests/test_m6_wall_audit.py
```

Without the private environment variable, archive integration checks skip. The register requires the original relative case layout and frozen receipts. It stops on missing evidence, mismatched hashes, unreviewed build sources or failed numerical cross-checks. The geometry reader is intentionally confined to the pinned compact V118 serialization. Recheck source identity before adapting it to another revision.

### Tables

- **Parameters** contain one scalar or text value per row. Join each `refs` list to `bibliography.id`. The local `source` identifies the archive field or implementation. Numerical IDs identify rows in this generated edition. Use group and parameter together for comparisons across editions.
- **Openings** joins each demand object to its physical opening, nominal diagonal sizing, positive Hysteretic points, elastic stiffness and independently saved spring reversal results. Negative input points mirror the positives. The Naish `io`, `ls` and `cp` columns are reference rotations in radians. They do not drive the spring or establish project acceptance.
- **Cages** has one row per source wall. Use `source_wall` to link to Panels. A pier label can repeat. Axis follows the longer horizontal dimension, avoiding misclassification of tiny coordinate offsets. Coordinates describe the model, subject to drawing verification.
- **Panels** contains every assigned boundary element. The integer shell `element` and assigned `section_tag` are different identifiers. Actual effective core and outer depths are in metres. The separate web-only shells use the common web section. The [wall audit](m6_wall_audit.py.md) reconciles all boundary strip areas by source wall.

- **Core fits** appears when the separate `Load_Path/Law/Calibrated.json` receipt exists. It holds seven diagnostic families, distinct from the two fitted core cards used in the three local wall cuts. Each row contains the target, all eight material arguments in native units, the number of matching sections, minimum and maximum section tags, and the largest absolute peak stress and strain errors across four monotonic checks. The two axes and two strain increments give 28 checks in total. An omitted receipt leaves the other schedules available. A present but mismatched receipt or required companion file stops the read.

### Checking the optional fits

The reader checks the pinned `Calibrated.json` digest and its `trial_sha256`, `curves_sha256` and `assignments_sha256` against `Law/Trial.json`, `Law/Calibrated_Curves.csv` and both Direct panel files. It verifies all 3,000 `by_section_tag` argument vectors. Tag bounds overlap across families. To recover exact membership, use each Panels row's `section_tag` in the JSON map or join its confined peak and strain to the family target pair. Do not select a contiguous interval of tags or use the shell element ID.

The [monotonic fit](m6_wall_law_calibration.py.md) yields positive input thresholds of 28,390.44–31,021.71 kPa and Bn of 0.627287–0.714171. These are fitted matrix inputs. The two [local cut](m6_wall_trial.py.md) cards in W240–W242 and W243–W245 match families 3 and 6 respectively. The reader checks each card's full input vector. The remaining five families have no local cut result. These fits do not replace the active ConcreteCM/FSAM core or validate cyclic or biaxial behavior.

## Interpretation

**Assignment spread** gives the minimum and maximum values already present across different objects. It is not a parameter sweep. The minimum of one column and the maximum of another may belong to different objects. Use the schedules for paired values. **Test only** denotes previously saved local calculations. A test of several inputs together cannot isolate their separate effects.

**Direct and target inputs differ.** The builder transfers the web card from [PEER 2015/12, Appendix B.3](https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf). That specimen used an SFI wall model. M6 instead uses [layered shell sections](https://openseespydoc.readthedocs.io/en/latest/src/LayeredShell.html). The active web and outer concrete use the positive compression input of [PlasticDamageConcretePlaneStress](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html). Its value is distinct from the measured compressive peak. In the [saved monotonic coupon](m6_wall_trial.py.md), the unconfined matrix reached about 99.28 MPa. The separate fitted matrix reached 45.00 MPa. Both values are test results for an isolated free-lateral matrix. Neither is a measured project cylinder strength. The confined middle layers use their own archived trial peaks and a different law.

**Steel and confinement.** PEER stress inputs originate in ksi. The source register converts to MPa and the builder multiplies by 1,000 once for kN/m². The project converts PEER A1 to cR1 by dividing by R0. Steel ratios describe total distributed area across both faces. The two embedded FSAM ratios are zero where explicit external plates carry the bars. The cage trial hoop ratios and confined peak calculations are separate. Neither a cage table entry nor a confinement peak verifies bar placement, fracture strain or opening reinforcement.

**Coupling and slabs.** The [TBI guideline, Table 4-3](https://peer.berkeley.edu/sites/default/files/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf) informs the beam stiffness. The [NBC 105:2025 Annex A](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) diagonal rule requires factored shear. Here the builder uses elastic modal shear as a sizing proxy. The default angle and steel yield stress affect the candidate diagonal area but cancel in nominal strength, so the saved spring force alone cannot establish either input. The [Naish paper](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51686161&m=details) metadata was checked at the publisher. Table 5 values follow the existing project transcription. This register does not independently validate that transcription. The slab bending modifier is an explicit project adoption of [IS 16700:2023 Table 5](https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=9), limited to conventional slab bending. Direct uses the physical slab depth with a plate modulus modifier. The modal reference floor has a different shell formulation.

**Evidence boundaries.** The bibliography uses publisher metadata, public reports, standard clauses and command documentation. Crossref API access was unavailable during this review. Context references supply no numerical inputs. The reviewed files lack the original EDB and workbook identities, a complete historical dependency manifest and a live argument trace. No building response, physical equivalence, material validation or code acceptance is inferred. The [controlled wall trials](m6_wall_trial.py.md) identify the original and refined endpoints, failures and limits of the timing comparison.
