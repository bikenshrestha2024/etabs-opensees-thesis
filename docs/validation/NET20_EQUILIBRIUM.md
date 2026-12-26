# What carries the moment jump at a beam mesh node?

[Reader and independent calculation](../../components/nbc105/net20_equilibrium.py) · [Tests](../../tests/test_net20_equilibrium.py) · [Tcl generation](NET20_TCL.md)

## Result for the original MITC4 mesh

The archived M45, CHS 406.4 × 20 and 28 mm plate runs satisfy local equilibrium within the numerical residuals below. At the two critical beams the slab transfers a large moment through its transverse shear interpolation. This matters because changing the shell mesh or kinematics can change both the beam shear and its moment distribution. A small equilibrium residual alone gives no assurance that the discretization represents the physical transfer correctly.

At M1, storey 13, case `ESM_ULS_E_Y_NEG_PARALLEL_YEplus`, compare the global X nodal moments in kN·m. Each end has its own resisting sign. Rounding can affect the last decimal.

| Beam | Node | Incoming end | Outgoing end | Slab shear term | Slab bending term | Applied |
|---|---:|---:|---:|---:|---:|---:|
| 287 | 3937 | −647.121 | 493.609 | 153.870 | −0.805 | −0.447 |
| 287 | 3938 | −242.852 | 40.511 | 206.050 | −3.709 | 0.000 |
| 287 | 3939 | 462.624 | −714.497 | 258.687 | −6.814 | 0.000 |
| 331 | 6998 | −108.922 | −111.200 | 223.742 | −3.620 | 0.000 |

The CHS legs at 3938 transfer a combined −350.784 kN vertically and zero bending moment. The two beam ends give +168.252 kN and the four slab panels give +132.167 kN. Their sum is the applied −50.365 kN. In the next segment, 100397, the beam J end has −335.423 kN and the two aligned slab edges contribute −183.721 kN. This gives a 35.39% aligned slab share. The share refers to these two edge terms and the beam, while the net slab force at a node includes the incoming, outgoing and perpendicular edges.

For each target beam in each layout select the Y-direction ULS ESM earthquake case with the greatest absolute segment end shear across that beam. Across the four segments per beam the aligned slab shares in those cases span **34.88% to 36.27%**. This concerns the two beam lines in this linear mesh. It is neither a universal slab share nor a design amplification factor.

## Checks and bounds

- Seven layouts × 36 signed static snapshots include full and factored gravity, ULS and SLS preloads, 16 ULS ESM, 8 SLS ESM and 8 signed initial PDelta cases per layout. MRSM peaks combined by CQC lack the concurrent signs needed for this test. NLTHA is outside this audit.
- The physical JSON and generated Tcl agree at every load node to 5.69 × 10⁻¹⁴ in kN or kN·m. The sum includes repeated Self Weight contributions. The sampled cases use the saved D and L factors. Recomputed signed storey forces differ from the static ledger by at most 1.37 × 10⁻¹² kN. The torque lever is `−ecc · 0.05 · width` for X and positive for Y. This comparison checks transmission of the recorded inputs. A load absent from both original definitions would require a separate independent source takeoff.
- The audit sums all incident resisting vectors, subtracts applied loads and transfers slave X, Y and vertical-axis torque residuals to the floor master with the actual plan offset. Slave Z, RX and RY are free. Maximum free residuals are 0.000237 kN and 0.000537 kN·m at diaphragm masters. All 32 support vectors agree to within 1.46 × 10⁻¹¹ kN and zero recorded moment discrepancy in 238 cases. The 14 preload snapshots have no independent support table.
- Across 5,012,856 element-case pairs, the maximum internal resultant imbalance is below 6.06 × 10⁻⁹ kN and 6.72 × 10⁻⁸ kN·m. For an offset-free PDelta member add the displaced axial-force couple `(uJ − uI) × (N e)` to the moment balance about I. Here e is the original unit chord and N the projection of the J end force on e. Linear auxiliary members, embed constraints, links and plates are checked with their original coordinates.
- At 642,600 internal beam stations compare the negative sum of the two frame moments with all other incident resisting moments less the applied moment. Maximum unexplained difference is 7.75 × 10⁻¹¹ kN·m. The largest jump is 612.332 kN·m at M2 beam 281, node 3769, `IS_INITIAL_Y_NEG_Eminus`. The slab term is +611.795 and the applied term −0.537 kN·m.
- A separate shell calculation for the 7,000 panels per snapshot reproduces every saved corner Z force and X/Y moment to within 0.000029 kN and 0.0000071 kN·m. The calculation idealizes coordinate roundoff below 1 µm on rectangular panels.

## Independent shear and curvature calculation

The [OpenSees ShellMITC4 source](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ShellMITC4.cpp) implements a four-node mixed-interpolation shell. The [ElasticMembranePlateSection source](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/ElasticMembranePlateSection.cpp) defines the section coefficients. For an axis-aligned rectangle, take global vertical displacement w and rotations rx, ry. Along +Y let `g = (wJ − wI)/L − (rxI + rxJ)/2`. Along +X use the same displacement slope plus the mean ry. Linear interpolation between opposite edge values gives the Y-aligned contribution at J

```
Qedge = (5/6) G t b (2 g + g_opposite) / 6
```

Here b is the panel dimension perpendicular to the edge. The two Y-edge nodal moments from this contribution are each `−L Qedge / 2`. Independently integrate the curvature terms using 2 × 2 Gauss points and the plate modulus `D = E t³ / [12 (1 − ν²)]`. Both terms are derived from saved displacements before comparison with solver end forces. The section in the ULS export has twice the physical modulus and half the physical thickness. Thus Et and Gt retain their gross products while D becomes one quarter. The physical slab thickness remains 140 mm for mass.

For the 1.5 m beam segments, a cubic, offset-free Euler–Bernoulli element produces a bending shear term `12 EI g / L²` before geometric contributions. The slab and beam therefore share a displacement combination, even if the continuum solution would approach a low transverse shear strain along this line. This explains why an unchanged global equilibrium test cannot resolve the mesh question. Compare the same signed loads with beam and slab refinement together, keep mass, openings and boundaries identical, and inspect end shears, panel terms, periods and drifts before selecting a formulation. Do not transfer this share to another mesh or erase an observed beam demand.

## Reproduce

Run from the repository root with the project Python environment.

```text
python -m components.nbc105.net20_equilibrium ../outputs/Common480_CHS406x20_P28 ../outputs/NET20_406
```

The reader validates archived file hashes and the matched Tcl export. Under `NET20_406/Equilibrium`, `Audit.csv` reports each case, `Members.csv` reports peak internal imbalances per family, and `Trace.csv` separates both sides, applied load and attached components at each of the six target stations and the peak station. `Incidents.csv` contains all branch vectors at all ten target nodes including the physical ends. `Edges.csv` lists each adjacent panel-edge contribution. `Paths.csv` sums both sides once per segment and leaves the fraction blank where signs disagree or either term is zero.
