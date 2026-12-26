# Reference register and interpretation notes

[Contents](README.md) · [Linear checks](03_LINEAR_AND_CODES.md) · [Member checks](05_MEMBERS_AND_DETAILS.md)

The locators below identify the provisions and primary works used in this guide. Verification covers selected passages, tables and model records. A complete design review still needs the applicable editions, amendments, approved design basis and professional judgment. Printed page numbers can differ from the PDF viewer. The local PDFs are identified for reproducibility and are not redistributed here.

## National codes

**Government of Nepal, Department of Urban Development and Building Construction.** *NBC 105:2025, Seismic Design of Buildings in Nepal.* Owner-supplied PDF NBC_105_2025_Seismic Design of Buildings in Nepal_lqqvx6a_3.pdf, SHA-256 9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e.

| Printed pages | Locator | What to verify at the defence |
|---|---|---|
| 3, 17 | Dual system definition and §3.2 | Independent frame capacity for at least 25% of design base shear and permitted analysis methods |
| 18–21 | §§3.4, 3.6 and Table 3-1 | Effective stiffness, scope of torsion reduction, combinations by material |
| 22–27 | §4, Figures 4-1 and 4-2, Table 4-1 | Distinct spectral shape for the analysis method, soil and hazard basis |
| 28–32 | §§5.1–5.3, Tables 5-1 and 5-2 | Period cap, imposed load fraction, system factors |
| 33–37 | §§5.4, 5.5.3 and 5.6 | Stiffness irregularity, drift and accidental eccentricity |
| 38–41 | §§6 and 7, especially §7.5 | ESM reference, cumulative modal mass, 33 Hz provision, missing mass and force scaling |
| 42–48 | §§8 and 9, especially §9.3 | Linear and nonlinear records, scaling and interpretation of response statistics |
| 60–74 | Annex A §§4.1–4.4, Eqs. 4.4.1.2 and 4.4.1.3 | RC frame, capacity shear, anchorage, confinement and joints |
| 76–80 | Annex A §§5.1–5.6, Eqs. 5.2.1–5.2.4, §5.5.2(a)–(b) and Fig. 5-1 | Wall dimensions, shear, boundaries, coupling steel and openings |
| 93–94 | Annex B §§6.1–6.2 | Brace arrangement and adjoining-member force sensitivity |

**Bureau of Indian Standards.** *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings.* Owner-supplied PDF 16700_2023 (3).pdf, SHA-256 prefix caf8f0d6b1b41. See §7.2(d), printed p. 7, PDF p. 9 for the initial P–Δ combination. Keep §8.5.8, printed p. 13, PDF p. 15 as an explicitly labelled supplemental screen in this thesis. Its formal applicability needs a decision on the governing project requirements.

### Read past the cross-references

- NBC §§8.1.3.1 and 9.3.3.1 refer to §5.6 in the supplied copy. The actual drift limits appear under §5.5.3, printed p. 37. §5.6 deals with eccentricity.
- NBC §9.3.3, p. 47, uses wording for fewer than seven and more than seven. Exactly seven deserves written clarification. Show individual values, maximum and mean. Avoid relying on an unconfirmed averaging permission.
- IS §7.2(c) refers to Table 6 in this copy. The stiffness values are in Table 5, p. 7, also addressed by §7.3.6, p. 8. The ordinary slab entries are 0.25 ultimate and 0.35 service. Document any choice of a different governing source. Do not mix stiffness tables silently.
- A 25 mm embedded plate, an assumed load-sharing fraction, a fitted pinching law and a proposed FVD constant are study inputs. The citations here do not prescribe those values.

## Modelling guidance and research

- Tall Buildings Initiative Working Group, co-chaired by Ron Hamburger and Jack Moehle (2017). [*Guidelines for Performance-Based Seismic Design of Tall Buildings*, PEER Report 2017/06](https://peer.berkeley.edu/publications/2017-06), version 2.03, Table 4-3, printed p. 4-24, PDF p. 73. Used for the coupling stiffness comparison. State the hazard level and applicable row. This guidance does not override the adopted national code.
- Rob Smith (2016). [*The Damped Outrigger – Design and Implementation*](https://global.ctbuh.org/resources/papers/download/2740-the-damped-outrigger-design-and-implementation.pdf#page=2), International Journal of High-Rise Buildings 5(1), 63–70, §1.1 and Fig. 1. Use for the interaction of perimeter motion, core rotation and damping. Compare its device orientation to this project's diagonal pins.
- Xintao Wang, Yi Qi, Huafei Wang and Dingxin Chen (2024). [*Study on the Shear Behaviors and Capacity of Double-Sided Concrete-Encased Composite Steel Plate Shear Walls by Experiment and Finite Element Analysis*](https://doi.org/10.3390/buildings14071972), Buildings 14(7), 1972. Relevant to composite action and failure mechanisms. Compare the tested connections, boundary conditions and wall details before transferring a capacity model to this tower.
- Ryan A. Kersting, Larry A. Fahnestock and Walterio A. Lopez (2015). [*Seismic Design of Steel Buckling-Restrained Braced Frames: A Guide for Practicing Engineers*](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=919849), NIST GCR 15-917-34, Fig. 1-3 and capacity-design discussion. Use for BRB components, yielding and adjusted strengths in the proposed research extension.

## OpenSees implementation references

| Primary documentation | Check in the exported model |
|---|---|
| [ElasticTimoshenkoBeam](https://openseespydoc.readthedocs.io/en/latest/src/ElasticTimoshenkoBeam.html) | Verify 3D argument order, shear areas, local axes, torsion and optional mass |
| [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) | Spring, coefficient, exponent, gap and material integration controls |
| [UniformExcitation](https://openseespydoc.readthedocs.io/en/latest/src/uniformExcitation.html) | Ground motion direction and relative response convention |

Record the local interpreter, solver version and script revision with each analysis. A command page documents software behaviour. Device capacity and model validation need separate evidence.
