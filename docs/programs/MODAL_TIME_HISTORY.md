# 45 — Modal time history of all records

Solves the elastic building for **every registered ground-motion pair, in both orientations**, and writes the demands
that component design needs: beams, columns, wall piers, coupling beams, braces, diaphragms, supports and storeys.
It starts from a finished response spectrum run, so the eight pairs (16 analyses, 260,000 steps) take minutes.

**Linear elastic.** No yielding, damper, uplift or strength loss. Not a replacement for the nonlinear time history and
not code acceptance. Method, sources and limits:
[modal_history](../source/components/linear_time_history/modal_history.py.md).

## 1. Run the response spectrum first

Run the model response spectrum (CQC) of the limit state, X and Y. It now also writes
`<state>_X_Modal_Unit_Response.npz` and `<state>_Y_Modal_Unit_Response.npz` (about 3 MB each). A response spectrum folder
made before this version does not have them; run it again.

## 2. Run the records

```powershell
python 45_MODAL_TIME_HISTORY.py --mrsm-dir 'D:\Thesis\Export\MRSM output' --output-dir 'D:\Thesis\Modal LTHA' `
  --model-folder 'D:\Thesis\Export' --r-mu 3.5
```

Or in the main window: **4. Linear → 45 — Modal time history of all records**. The same
window opens from the linear time-history window. In OpenSees Studio choose the numbered operation 45.

| Option | Meaning |
|---|---|
| `--mrsm-dir` | output folder of the response spectrum run (needed) |
| `--r-mu` | ductility factor R_μ that divides the member actions (NBC 105:2025 §8.1.3.2, p. 43; Table 5-2, p. 32). Displacements are not divided |
| `--state` | `ULS` (default) or `SLS` |
| `--damping-percent` | same ratio in every mode, 5 by default, never more (§8.1.1.5, p. 42) |
| `--rayleigh-periods T1 T2` | Rayleigh damping with the ratio at these two periods instead |
| `--events` | some pairs only; default all eight |
| `--max-step-s` | largest step, 0.01 s by default (§9.3.2.4, p. 47); a coarser record is interpolated |
| `--no-static-correction` | leave out the static response of the truncated modes |
| `--suite-tables-only` | no tables per case, only the suite |
| `--model-folder` | assembled project; the suite is then listed in OpenSees Studio under linear time history |
| `--check-only` | check the archives and the record hashes, solve nothing |

## 3. What it writes

| File | Content |
|---|---|
| `ULS_Modal_LTHA_vs_MRSM.png` | storey shear and drift of every pair, the suite and the response spectrum |
| `ULS_Modal_LTHA_vs_MRSM_Storeys.csv`, `…_Components.csv` | the same as tables, and lintels, braces and piers |
| `ULS_Modal_LTHA_Case_Summary.csv` | base shear, roof displacement, drift, floor acceleration and uplift per case |
| `ULS_SUITE_*.csv` | design tables of the suite (mean of the pair maxima for more than seven pairs, else the maximum, §8.1.3 p. 42) |
| `ULS_SUITE_*_Statistics.csv` | mean, largest and smallest pair value of every channel |
| `ULS_<pair>_<XY or YX>_*_Signed_Peaks.csv` | signed peaks with their time, gravity included |
| `ULS_<pair>_<XY or YX>_*_Simultaneous.csv` | N, V, M that act together at each peak |
| `…_Base_Roof_History.npz` | base reactions and roof motion at every step |

The columns are explained in [component_history](../source/components/shared/component_history.py.md).

## How to use the numbers

* Member forces are divided by R_μ. Compare them with the response spectrum forces **before** the §7.5 base shear scaling;
  the figure shows the scaled ones as a dashed line. Clause 8 asks for no such scaling of a time history.
* Drift, elongation, rotation and velocity are the full elastic values. The response spectrum tables give them as design
  values (× R_μ), so the two can be compared directly.
* The matched records follow C(T)/Ω_u (§9.3.2.2, pp. 46–47), so an elastic analysis under them is an analysis under the design
  spectrum before the division by R_μ.
* Brace velocity is the true relative velocity of the elastic building. It is a first estimate for a damper; the final
  velocity comes from the nonlinear history with the dampers in place.
