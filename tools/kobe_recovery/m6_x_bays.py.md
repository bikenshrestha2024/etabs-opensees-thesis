# X damper location study for M6

This is a controlled comparison for a thesis. It leaves the two Direct nonlinear runs untouched. The [report generator](m6_x_report.py.md) uses the signed OpenSees geometry and verified motion inputs. ETABS labels provide an optional check. Coordinates and element connectivity choose the devices.

## Matching the layouts

Every case uses 16 X and 24 Y links. For each changed X bay restore the old two steel members, then remove the two alternative hosts from the complete model. Both diagonals are 7.102112 m long. Each level retains 36 steel diagonals. Hold the gravity loads and host weight proxy fixed. Actual manufacturer and connection weights still need verification.

| Case | Storey 13 | Storey 25 | Storey 13 belt |
|---|---|---|---|
| photo | BC and FG on 3, 4 | BC and FG on 3, 4 | intact |
| outer | AB and GH on 3, 4 | AB and GH on 3, 4 | eight diagonals replaced |
| flank | BC and FG on 2, 5 | BC and FG on 2, 5 | eight replaced |
| middle | CD and DF on 2, 5 | CD and DF on 2, 5 | eight replaced |
| low | AB and GH on 3, 4 | BC and FG on 3, 4 | eight replaced |
| high | BC and FG on 3, 4 | AB and GH on 3, 4 | intact |

A/B and G/H are column pairs. C and F on 3 and 4 are core corners, so the photo option already links the core to B and G columns. Moving outward replaces part of a steel belt. Leaving the belt fully steel limits these options to photo and high. Every option needs connection, stiffness, service load and loss-of-device checks.

## Reproduce in the prepared One_Metre folder

Use the existing private runtime, its verified SharedGravity/M6, SharedPair/Sizing, XY and YX device assignments and its waveform register. Set $tool to the full path of this script. A new alphanumeric output name preserves prior trials. Run serially with memory headroom. A standalone process is required per basis.

```powershell
foreach ($layout in 'outer','flank','middle','low','high','screen','suite') {
    python -B $tool $layout --out Bays
    if ($LASTEXITCODE) { throw "Review $layout" }
}
```

The photo basis is checked against its archived receipt and the new 240 Kobe link peaks against the saved results within 0.001 kN. Each independent 96-mode gravity-loaded OpenSees basis uses the replacement topology with no artificial parallel steel at a device. The coupled calculation projects axial deformation and feeds nonlinear Maxwell forces back to the modal equations. It uses 2.5% constant modal damping, K = 362478.461 kN/m, Cd = 5471 kN/(m/s)^0.4 and exponent 0.4. The elastic modal screen omits nonlinear tower degradation and uses different damping from Direct. It cannot establish design acceptance.

Kobe screening uses 0.85, 1.00 and 1.15 times Cd, XY/YX, 40.94 s, fourth-order Runge–Kutta at 2.5 and 1.25 ms. The stability check compares these steps on every device and the floor and roof peaks. The threshold 0.5% is an internal repeatability check. Drift uses consecutive diaphragm centres sampled on the source clock. Device energy is dissipative piston work. Local corner drift, acceleration, residual deformation, connection demands and absolute structural performance need the full histories.

For the suite the source time step and both signed components are retained at nominal Cd. Six events form the main screen. Report Gorkha (322.94 s, original matching session uncertain) and Loma Prieta (common 39.975 s, last B sample excluded) separately. These diagnostics do not clear the nonlinear runbook's record reviews.

## Results and decision rule

For each case minimize the largest peak X centre drift across both orientations. Compare Y drift and roof displacement independently. The photo case had 0.5514% worst X and 0.7934% worst Y for nominal Kobe, compared with 0.5777% and 0.8161% outer. The outer option reduced XY peak X but increased YX peak X. At nominal Cd over the six main motions the X envelopes were 0.6360% and 0.6428% respectively. Outer won Kocaeli and Chi-Chi individually. This small margin does not resolve modelling uncertainty. Check demands under both configurations in nonlinear analyses before changing design. The nominal suite is a sensitivity comparison and cannot replace the complete coefficient and limit checks for each earthquake.

[Smith (2016)](https://doi.org/10.21022/IJHRB.2016.5.1.63) describes relative movement between an outrigger end and a column. [Asadi Ghoozhdi and Mofid](https://doi.org/10.24200/sci.2018.20691) studied peripheral diagonal devices in a different two-storey steel system. [Taylor’s guide](https://www.taylordevices.com/wp-content/uploads/Taylor-Devices_Damped-Outrigger-Design-Guide.pdf) addresses wind. None of these sources specifies an optimum M6 grid.
