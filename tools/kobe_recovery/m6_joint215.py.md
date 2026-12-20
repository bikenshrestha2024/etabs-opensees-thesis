# Wall 403 to opening 473 at joint 215

## What the building recorded

The revised M6 XY building used a shared header, 32 physical supports and 40 devices. It passed the original XY stopping time of 2.8015625 s. At 2.805 s it recorded an assembled vertical residual of −106.276 kN at node 215. At 2.810 s this reached −115.255 kN. At 2.8375 s three rejected corrections concentrated on node 18659 immediately below 215. The two nodes share panel 118470. The 0.3125 ms line-search step then advanced to 2.8378125 s. These are solver diagnostics. No joint failure or capacity exceedance follows from a rejected correction.

The prior YX assembly separately reached 3.3025 s and 3.31 s after two 0.25 ms rejections in the narrow window from 3.300 to 3.3025 s. Four 0.125 ms steps recovered those two intervals. At 3.31 s the displacement increment norm was 1.568 × 10⁻⁹, the translational residual norm was 212.433 kN and the relative energy discrepancy was 0.0351%. The energy discrepancy through this checkpoint peaked at 0.0862%. The lower jamb strain of wall 405 was 0.00149449 and header 474 recorded 337.629 kN. All 40 device forces were finite. The two building assemblies differ and cannot form an orientation pair. Neither checkpoint proves full-duration acceptance.

## Local force path

At (10, 6, 6.1) m the two wall-panel ends and the bottom arm of the header meet. The script requires these three incident elements in the local native domain and checks the nine header elements. The only added coincident joint is the second side of the shear spring. The opened wall has no parallel spandrel shell.

- Use the two **disjoint** west U and central H wall sections at storey 2. Reproduce the 120 wall panels, 80 confined assignments, six connection arms, two beam halves and shear spring. The header adds 44.9867124 kN of self-weight from sixteen ledger shares.
- The attached variant includes eight ShellDKGQ panels totalling 4 m² around the opening, using the recorded bending factor of 0.25. The patch adds 31.7955708 kN using the seismic mass per square metre of a regular interior slab station. The comparison changes both inertia and stiffness.
- Use the same lower cut fixity, proxy axial load from the storey ledger, wall self-mass, initial-stiffness damping coefficients and relative floor motion as [the prescribed wall tests](m6_pier_dynamic.py.md). Apply the preload over the first second, then subtract that second from the displayed clock. Each top node follows prescribed X, Y and RZ histories. Local vertical and bending responses stay free.
- Log global Z resisting forces at the two panel ends and header arm separately. Their sum omits applied load, inertia and damping. The dynamic reaction uses the native [reactions command](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html). Keep it separate from that sum, the solver RHS and the shear spring force.
- The omitted frame, adjacent floors, supports, dampers, wall overturning and actual axial history limit this test to local sensitivity. No devices are added to these cut specimens. The parent building runs remain unchanged.

## Reproduce

Run one process at a time from the one-metre working folder with the existing study environment. Use the checked-out script path and the frozen RevisionDriver from that study. Each case writes a new folder under M6_Edge_Kobe/Load_Path/Joint215. Existing results remain protected.

```powershell
foreach ($split in 1, 2) {
  foreach ($fit in 'original','core') {
    python m6_joint215.py --split $split --fit $fit
    python m6_joint215.py --split $split --fit $fit --slab
  }
}
```

## Eight OpenSeesPy trials through 2.8375 s

| Attachment | Resolution | Original end (s) | Rejections | Peak free force (kN) | Boundary sensitivity end (s) | Rejections | Peak free force (kN) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Header | Recorded | 2.805 | 64 | 102.34 | 2.8375 | 0 | 3.37 × 10⁻⁷ |
| Header | Half | 2.425 | 64 | 105.31 | 2.8375 | 0 | 1.77 × 10⁻⁴ |
| Header and slab | Recorded | 2.8375 | 49 | 104.34 | 2.8375 | 0 | < 5 × 10⁻⁷ |
| Header and slab | Half | 2.495 | 64 | 105.31 | 2.8375 | 0 | < 5 × 10⁻⁷ |

The original attached model peaked at −6.12 kN at 215 and −15.28 kN at 18659. It did not reproduce the building amplitude. Reducing only the time step did not resolve the problem. The local 64-rejection limit differs from the building solver's cutback rules.

The sensitivity run changed only the concrete matrix of the 80 confined panels, keeping the matched compression peak fit. At the same 322 instants in the two attached runs, the largest shear difference was 5.799 kN, arm force difference 3.242 kN, panel 118470 difference 4.489 kN and slip difference 0.00366 mm.

**This is a diagnostic material change.** [FSAM](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) includes crack-dependent shear transfer. The fitted compression peak cannot establish equivalent cyclic unloading, cracking or energy dissipation. See the [calibration checks](m6_wall_law_calibration.py.md), [independent roof repeats](m6_jambs.py.md) and [spring checks](m6_beam829.py.md). Hold the substitute outside design use until cyclic response and building histories are independently validated.
