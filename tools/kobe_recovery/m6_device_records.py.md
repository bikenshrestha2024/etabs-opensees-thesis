# M6 recorder histories for the live display

[read_devices](m6_device_records.py) reads one committed Kobe prefix using the Python standard library. It opens no solver, launches no workers and writes no files.

```python
from pathlib import Path
from tools.kobe_recovery.m6_device_records import read_devices

folder = Path("M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY")
data = read_devices(folder, 0.10)
first = data["devices"][0]
loop = list(zip(first["link_mm"], first["force_kN"], strict=True))
```

Choose an accepted `end` in seconds, including an adaptive subdivision if desired. All channels share `time_s`, starting at zero. Plot in sample order to preserve reversals. The return value is JSON-ready and includes `orientation`, `end_s`, `sign_convention`, `qualification`, `devices`, `energy` and `max_work_difference_kJ`. The latter is the largest absolute difference across all checked times.

## Record checks

- The reader checks matching progress and gravity assembly scopes, Kobe orientation, accepted state counts, step sizes, iteration limits and tolerance. It requires one complete energy row and one complete row per active tag at every requested time. A later partial write is outside the requested prefix.
- Keep each case in its original `M6_Edge_Kobe` tree. The [sizing checks](m6_checks.py) verify the selected groups against the nominal plan and bounded screen. Shared-node cases use `Load_Path/SharedSizing`. The earlier YX case uses `Sizing`. Sizing peaks never supply plotted data.
- The assignment must match the plan, model digest, damping tags and native frame map. The reader checks ordered nodes, level, direction, bay, pair and chord against original native coordinates. Only brace geometry is cached by file identity, size, timestamp and expected digest. Histories are read afresh.
- If a requested row is unfinished, [IncompleteTail](m6_committed_summary.py) is a `ValueError`. A display can retain its last complete snapshot with its original timestamp and report the pending update. Treat mismatched files or invalid records as unavailable. Avoid filling a gap with zeros or a value from another run.

## Device channels

The 40 entries are sorted by `level`, `group` and solver `tag`. Each has `source_frame`, `nodes` in i–j order, `xyz_m`, `axis`, `bay`, `pair`, `K` in kN/m, `Cd` in kN/(m/s)^α, `alpha`, `force_limit_kN` and `travel_limit_mm`. The nominal M6 cards use K = 362478.46104403114, Cd = 5471 and α = 0.4. The recorded qualification is **DEMAND_ONLY** and the recorder's sign convention remains **UNVERIFIED**.

| List | Meaning at each accepted time |
|---|---|
| `force_kN` | Signed native scalar basic force F |
| `link_mm` | Axial relative displacement u from the gravity baseline, converted to mm |
| `velocity_m_s` | Recorded relative nodal velocity projected on the original link axis |
| `piston_mm` | Inferred piston stroke 1000 × (u − F/K), using u in metres |
| `piston_velocity_m_s` | Inferred dashpot velocity sign(F) × (abs(F)/Cd)^(1/α) |
| `work_kJ` | Cumulative link work W from trapezoidal force times signed displacement increments, in kN·m |
| `stored_kJ` | Reversible spring energy F²/(2K) |
| `dissipated_kJ` | Estimated dashpot work W − F²/(2K), signed and unclipped |

The [native recorder](../../components/nonlinear_time_history/device_recording.py) supplies the first three quantities. The remaining channels assume the [OpenSees zero-gap Maxwell spring and nonlinear dashpot in series](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) and zero initial force. The native solver's internal dashpot trajectory is unavailable. Finite-step quadrature can give local decreases in estimated dashpot work. A partial force–deformation path can retain spring energy. Compare travel limits to piston stroke.

## Building energy

The `energy` dictionary contains each [accepted energy recorder](../../components/nonlinear_time_history/energy_balance.py) channel on the common clock. These are `input_kJ`, `gravity_work_kJ`, `kinetic_kJ`, `rayleigh_kJ`, `strain_hysteretic_kJ`, `device_kJ`, `sum_kJ`, `error_kJ` and dimensionless `relative_error`. The residual equals input plus gravity work minus total. Relative error uses the absolute residual divided by peak absolute input to date, with zero when that peak is zero.

The reader adds the 40-device sums `integrated_device_kJ`, `stored_kJ` and `dissipated_kJ`, and the signed difference `device_work_difference_kJ` between integrated link work and native element work. The ledger already includes device work. Do not add those diagnostic sums to it. Work matching uses relative tolerance 1e−9 and absolute tolerance 1e−8 kJ for numerical consistency. Agreement checks recorder synchronization and arithmetic only. It confers no physical sign qualification, local equilibrium verification or design acceptance.

Run `python -B -m pytest -q tests/test_m6_device_records.py` for synthetic tests including a reversal, a nonuniform clock, partial writes and source mismatches.
