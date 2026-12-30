# Reading Trial 1 damper histories

[`trial_devices.py`](trial_devices.py) reads the common reinforcement series in
`outputs/OutriggerBeams/T1/Nonlinear_M0_M6/Runs`. It reads only existing M2,
M4 and M6 run folders. It does not operate a queue, poll a worker or write
histories. Run the following from the main checkout in the project environment
with Python 3.12 and bytecode generation disabled.

```python
from pathlib import Path
import sys
sys.path.insert(0, "docs/validation/20261230_FVD_M246")
from trial_devices import sample

rows = sample(Path("../outputs"), cutoff_s=4.45)
for leg in rows:
    print(leg["run"], leg["stage"], leg["time"], leg["device"],
          leg["force_kN"], leg["travel_mm"], leg["speed_m_s"],
          leg["work_kJ"], leg["reason"])
```

Omit `cutoff_s` to read the latest complete common time in each interval.
The reader checks prepared and installed identities, including the model,
reinforcement, interval, host and device assignments. It reads only bytes
available at file open. Each time must have one row per installed leg and the
same time in both energy ledgers. A still-buffered tail can leave this time
behind the solver. One missing or malformed interior state invalidates the
sample. The sum of the signed trapezoidal integrals of force against terminal
displacement must agree within 0.000001 kJ at each step with both
`Energy_Balance.csv` and `Energy_By_Member_Kind.csv`.

* **PARTIAL** covers the common saved prefix, including the initial state.
  A chosen cutoff also gives this status when it precedes the completed time.
* **INTERVAL DONE** requires matching completion and identity receipts, 375
  wall cuts, the final time, the accepted state count and full damper coverage.
  This describes a short interval. It gives no member acceptance.
* **GAP** carries an explanation in `reason` and no demand values. A trial
  without a run folder contributes no rows. Check planned coverage separately.

`axis` gives motion orientation and `leg_axis` the device direction.
`time` and the three peak times are elapsed seconds. Add `start_s` for
record time. Each magnitude has its own signed value and peak time.
Displacement and speed describe terminal motion relative to the gravity
state. Physical piston travel and the independent force sign remain
unverified. Signed terminal work includes spring energy changes.

## Reproduction checks

At 4.45 elapsed seconds the M2 Loma Prieta XY common trial yielded 20 legs
with 1,818 states each. Their total terminal work was 1,421.219821 kJ.
Leg 710007 governed force at 1,750.3514 kN, leg 710002 governed terminal travel
at 23.7105 mm and leg 710018 governed terminal speed at 0.0770214 m/s.
This prefix ends before the target of 5.50 s. The same reader also reproduced
all 520 signed force, travel, velocity and work entries in the independent
[Review 46 baseline](../20261230_REVIEW46/Devices/README.md) to within
0.00000001 in each reported unit. The baseline retains its own P36 model
and completion receipts.
