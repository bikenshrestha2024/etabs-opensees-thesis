# Coupling beams in the R90 standalone model

Use **Run beam model…** for gravity, initial P-Delta, ESM and scaled MRSM. **Run shell reference** keeps the historical workflow and its member design tables separate. To regenerate all layouts use **Model & sizes → Write beam scripts + Studios**. Open the new **Studio · Py** or **Studio · Tcl** project or the matching .cmd file. [Studio instructions](../ui/studio_line_beams.py.md)

## Linear element choice

The 2.0 m clear span and 1.5 m depth give a ratio of 1.33. Each of the 100 physical beams is 600 mm wide. The [builder](../../../../components/model/lintel_beam_hinge.py) removes the two registered header panels before creating two 1 m [ElasticTimoshenkoBeam elements](https://openseespydoc.readthedocs.io/en/latest/src/ElasticTimoshenkoBeam.html) along the beam centreline. Local z is vertical. In-plane bending uses Iy and in-plane shear uses Avz. The existing TBI option preserves axial area and applies the following stiffnesses to both linear states.

| Property | Value |
|---|---:|
| Axial | Ec Ag |
| In-plane bending | 0.09333 Ec Ig |
| In-plane shear | 0.4 Ec Ag |

The flexural factor is min(0.07 L/h, 0.3). These are research inputs from the Tall Buildings Initiative Working Group, Hamburger and Moehle, co-chairs, *Guidelines for Performance-Based Seismic Design of Tall Buildings*, version 2.03 (2017), [Table 4-3 and commentary, PDF pp. 73–74](https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73). Using them in the NBC load cases is a sensitivity choice. The table assumes explicit bending and shear deformations. Do not multiply by the previous shell modulus modifiers. Torsion still uses the existing builder approximation J = 0.001 m² × Ag. It requires a separate review. This run does not establish NBC stiffness compliance.

The two coincident centre nodes are joined by a stiff elastic [zeroLength](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/zeroLength.html) spring in linear builds. Six transfer arms and two embedded ties per beam connect the beam to its wall and floor interfaces. These are analysis components. The [inventory check](../../../../components/model/r90_line_beams.py) verifies coordinates, midpoints, tags, transfer connectivity and element type against the actual domain. Original nodal loads and seismic masses remain in place. The section has no additional self-mass.

## Nonlinear interpretation

The damped-outrigger **Nonlinear RC** path already defaults to **HINGE** with TBI elastic beam halves. It uses the [existing shear spring and cyclic material](../sections/coupling_beam_hinge.py.md) at midspan. Other historical configurations can still select wall elements. A time history must record its actual choice. No NLTHA was run for this change.

For a flexure-controlled or diagonally reinforced beam, assess concentrated flexural hinges with effective elastic beam stiffness. For shear-controlled failure, assess an inelastic shear spring. This distinction comes from [NIST GCR 10-917-5, *Nonlinear Structural Analysis for Seismic Design*, §3.4.2, pp. 16–17](https://www.nehrp.gov/pdf/nistgcr10-917-5.pdf#page=20). The span ratio alone cannot establish failure mode. Compare against measured loops for similar diagonal reinforcement, anchorage, axial restraint and span ratio. Include bar slip and avoid counting the same flexibility in both spring and member. See [Naish, Fry, Klemencic and Wallace (2013), *Reinforced Concrete Coupling Beams—Part II: Modeling*](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?ID=51686161&m=details) and the [2017 shear and reinforcement slip model, Engineering Structures 153, pp. 191–204](https://doi.org/10.1016/j.engstruct.2017.10.035).

The existing candidate derives nominal strength from demand. A force-based reinforcement capacity check and cyclic calibration for the selected cages are still required. The numerical spring stiffness, pinching and post-yield law are outside the linear verification.

## Verification

The seven layouts matched between native Tcl and Python for all element tags and ordered node lists in gravity, ULS and SLS. The M6 gravity comparison used full D + L and balanced 308,460.98 kN in each engine. The M6 Python run included initial IS P-Delta sensitivity, signed ESM and scaled MRSM. The [results](../../../../REPORTS/STUDIES/R90/Standalone/Beam_M6.csv) use peak drift percentages across eccentricities. The twelve MRSM archives contained all 200 beam halves with twelve finite end-force components each. Modal envelopes do not preserve concomitant signs. No member design pass has been transferred from the older shell run. Other layouts have assembly checks only for this export.
