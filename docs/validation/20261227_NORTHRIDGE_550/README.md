# Northridge XY • M0–M6 design check and M6 startup

**Research status • Hold full motions.** Common550_CHS406x20_P36, schedule 20261226_235303. All seven design files have approval set to false. Fixed openings and the same reinforcement across layouts are retained. No foundation design is included.

## Sections used in the checks

| Component | Trial section | Peak saved use |
|---|---|---:|
| M45 beams | 550 × 1,000 mm | 0.999872 |
| M45 columns | 1,100 and 1,250 mm square | 0.990269 |
| Composite wall | 282 mm concrete + 36 mm central steel + 282 mm concrete | 0.702002 |
| Coupling beams | 600 × 1,500 mm explicit beams | 0.999647 |
| M45 slabs | 140 mm, ShellDKGQ | 0.993071 |
| Steel braces | CHS 406.4 × 20 mm with no longitudinal ribs | 0.886650 |
| Damper | Cd 5,200 kN(s/m)^0.4, exponent 0.4, K 362,478.46 kN/m | No full-record sizing |

The force and stroke limits of 3,000 kN and ±125 mm are trial inputs. Retain the target law during a comparison of device ratings. A constant-speed sensitivity exceeds the present force rating. See [the device review](Connections/FVD/README.md). M0 and M2 have no steel braces. M2, M4 and M6 use 20, 20 and 40 proposed dampers.

## Load and verification trail

1. [Source and periods](Basis/README.md) covers 28 directional periods, 343 case receipts, 56 initial P-Delta cases and 84 MRSM scale checks. The 32 physical supports carry the foundation reaction result. The separate full gravity benchmark is D + L. Seismic mass uses NBC 105:2025 §5.2 Table 5-1. Nonlinear preload is recorded independently. ULS ESM is a reference for spectrum scaling. Reconciliation of period and scale does not resolve the remaining modal reaction difference of up to 0.4092%.
2. [Common design checks](Screen_235303.json) summarize first-order actions. [Both tension faces](Hoop_check.csv) were checked in 1,786 zones. [Bending sensitivity](Beam_margin.csv) places 208 to 224 of 1,500 end zones above capacity for a 1% moment increase. A 30% post-buckling residual gives 56 moment, 168 equivalent shear and 168 hoop-area flags under the fixed-action screen. The uncapped Annex B sensitivity has 142 beam and 36 column flags. IS shear separately has 10 pier and 72 coupling-beam flags per common schedule.
3. [Connection loads and detailing](Connections/README.md) trace 752 ends to 364 work points. Verify the embedded vertical plate web, horizontal collectors, boundary members, openings and splices as a system under [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179). The web remains in the wall plane across storeys. A horizontal collector serves a different load path. The saved perfect-bond idealization establishes neither the need for 36 mm nor its adequacy. The slotted CHS, concrete anchorage, welds, damper ends, short piers, cage conflicts and boundary steel remain open. Any added steel requires an updated mass and stiffness check.
4. [Linked samples](Inputs.csv) cover seven layouts and eight pairs. [Three time-step tests](Pilot_QA/README.md) and a separate [base audit](Pilot_QA/Base/FreeBody.csv) cover 20 ms of M6 Northridge XY only. Open [the local playback](M6_Northridge.html) in a browser. Confirm device orientation, work and stroke, residual drift, floor torsion, confinement and component states on a representative strong-motion window before using full records. A passed startup energy check is insufficient for nonlinear calibration.
5. In the Studio run table use **Pause selected** during transient stepping. Wait for **PAUSED LIVE** before hibernating Windows. **Resume selected** requires the same worker process. No restart from a closed worker is supported. Both native Studio copies are review models. The Conda analysis worker is authoritative for this pilot.

## Reproduce

The code in the repository includes the work ledger, live pause controls, frame material checks and base-node audit. Given the original local study, run `python -m components.model.common_sections <study>` and `python -m components.nbc105.net550_screen <outputs> --corrected` before new comparisons. The local download bundle contains the workbook, Word report, connection drawings and additional evidence. Its Studio links require the registered programs and local data. With this repository as the working directory, the archived cut can be recalculated without an earthquake solve.

```python
from components.nonlinear_time_history.energy_balance import base_motion_check
rows = base_motion_check("docs/validation/20261227_NORTHRIDGE_550/Pilot_QA/Base")
print(max(abs(row["residual_kN"]) for row in rows))
```

Method references include the [DUDBC catalogue](https://dudbc.gov.np/pages/building-code/), [NIST diaphragm and collector guide](https://nvlpubs.nist.gov/nistpubs/gcr/2016/NIST.GCR.16-917-42.pdf), [OpenSees uniform excitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html), [Maxwell damper](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) and [energy balance](https://doi.org/10.1002/eqe.4290190108).
