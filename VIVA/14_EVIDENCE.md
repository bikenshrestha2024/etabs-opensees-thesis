# 14 · From the papers to the M0–M6 comparison

[Linear findings](../docs/validation/CHS457.md) · [Connection calculations](../docs/validation/CHS457_CONNECTIONS.md) · [Source ledger](../LITERATURE/CHS457_EVIDENCE.csv) · [DOIs for import](14_DOIs.txt) · [Our numbers against these papers](../docs/validation/20261226_PAPERS_AGAINST_DESIGN/README.md)

**Thesis question.** When a rigid outrigger leg becomes a viscous link, how much drift and damage does it prevent, and where does the load go? A lower roof displacement is only one result. A credible answer also tracks the shear reaching the core, the unbalanced force at the chevron beam and the motion actually reaching the damper.

## Start with comparable models

| Layout | Steel legs | FVD legs | Comparison to report |
|---|---:|---:|---|
| M0 | 0 | 0 | RC reference |
| M1 | 20 | 0 | Compare with M0 and M2 |
| M2 | 0 | 20 | Compare the device and rigid paths at the single outrigger |
| M3 | 56 | 0 | Compare with M4, retaining the shared 36 steel legs |
| M4 | 36 | 20 | Check force redistribution into the shared steel and core |
| M5 | 112 | 0 | Compare with M6, retaining the shared 72 steel legs |
| M6 | 72 | 40 | Check interaction and per-level device demand |

These counts come from [the build receipts](../REPORTS/STUDIES/CHS457/Forces/Layouts.csv). Check at each end the elevation, node, local axis, connection and bay before attributing a difference to damping. For example, M1 has no fluid dampers. A completed M1 run cannot demonstrate the adequacy of Cd in M2. The comparison changes the stiffness and steel mass as well as the energy dissipation. A separate stiffness-controlled sensitivity is needed to isolate those effects.

### What to keep fixed across Claude and Codex

1. **Identify the model.** The saved nonlinear work uses R84, 350 × 350 × 16 mm SHS with four 84 × 15 mm ribs. CHS457 uses rib-free circular 457.2 × 19.05 mm steel. Keep their model, reinforcement and source checksums distinct. Hold the 28 mm central web, 600 mm wall, openings, beam schedule, two column sizes, 140 mm slab and explicit coupling beams fixed during this comparison. Use 32 physical supports. Derive other mesh nodes from geometry.
2. **Name the action.** Distinguish D + L, the seismic mass source, initial IS P-Delta, signed ESM, scaled MRSM forces, and synchronous LTHA or NLTHA histories. Keep state, direction, eccentricity, scale, load combination, section, station, end, units and force sign with every result. Separate Annex B and IS sensitivities. Never pair independently maximized P, V, M and T as if they occurred at one committed time.
3. **Keep joint equilibrium observable.** At a common station sum signed forces and translate moments by r × F. Include rod, collector, beam, column, concrete, plate and boundary contributions exactly once. Reconcile opposite member faces before combining modes. Track slip, opening and anchorage as unknown where the model imposes perfect compatibility.
4. **Separate input, response and qualification.** For an input parameter cite the paper ID, specimen, location in the source, measured value and units, transformation to this section and range of applicability. For a response record the analysis receipt and time or mode. For acceptance cite the governing provision, resistance calculation and limit. An experimental comparison cannot remove a design exception.
5. **Keep incomplete histories identifiable.** Compare the same two components, preprocessing hashes, scale, gravity state, damping, window, start state, integration step and output interval. Preserve the exact failed step and solver history. A converged retry on a short segment helps debug convergence. The full record and the required suite remain separate milestones.

## What the evidence changes

| Question | Best evidence in this batch | Implication for this tower |
|---|---|---|
| Will the plate reduce the concrete demand? | [14A · Eight wall and joint studies](14A_WALL_EVIDENCE.md) | Demand can move into the plate only through a credible force path. Verify anchorage, connectors, restraint and foundations. The effective web and concrete-only checks remain visible. |
| Is the coupling beam strong enough? | [14B · Seven wall, coupling, frame and support studies](14B_COUPLING_EVIDENCE.md) | Check axial restraint, probable beam action and adjacent pier demand together. Use explicit beam kinematics, preserve the difference between rotation and normalized utilization, and verify pinching against comparable tests. |
| Can the circular brace replace the ribbed tube? | [14C · Seven brace and boundary studies](14C_BRACE_EVIDENCE.md) | The trial has D/t = 24 but a slenderness outside one cited fracture study. Check actual restraint, fracture, unbalanced force, gusset rotation and RC seat resistance. |
| Does the selected device work at each height? | [14D · Four system, motion and device studies](14D_SYSTEM_EVIDENCE.md) | Retain Cd 5200 and exponent 0.4 as comparison inputs. Check effective series stiffness, velocity, energy, stroke, support transfer and end stops against supplier data. |

## What the completed analyses show

[The CHS457 trial](../REPORTS/STUDIES/CHS457/README.md) has seven linear builds. The screened ULS MRSM member indices are below one. The largest coupling-beam index is about **0.994**, leaving little room for modelling uncertainty. ULS ESM, initial IS axial sensitivity, the wall proportions and the connection force path all leave open issues. No part of this reading review modifies a material backbone, resistance factor, acceptance limit or motion.

The [history register](../REPORTS/STUDIES/CHS457/History/Runs.csv) contains older models and incomplete attempts. Filter to `current_R84=True` and `status=WINDOW`. The three completed M1 nonlinear XY ULS windows in this snapshot have the following outcomes.

| Record | Window | Coupling beams yielding / 100 | Peak rotation, mrad | Peak brace shortening / limit | Main flags | Separate sensitivity rows |
|---|---:|---:|---:|---:|---:|---:|
| Chi-Chi | 5.5 s | 94 | 3.602 | 1.245 | 3 | 171 |
| Kocaeli | 3.5 s | 94 | 2.557 | 1.624 | 4 | 163 |
| Loma Prieta | 7.0 s | 95 | 2.044 | 1.729 | 3 | 177 |

Three brace-shortening flags occur in each window. Kocaeli also has a pier plate-shear flag at about 1.021. The [flag table](../REPORTS/STUDIES/CHS457/History/Flags.csv) keeps the separate comparisons visible. Counts describe rows, which may repeat a member. No hinge passed the start of strength loss in these windows. A reported 0.07 for beam 841 is a rounded **ratio** to 35 mrad. See [the two slip calculations](14B_COUPLING_EVIDENCE.md). These tests leave full-duration assessment open.

## How to cite this batch

The 26 supplied files comprise 511 PDF pages. The reviews cover the papers and identify the relevant equations, specimens, figures or tables. The [ledger](../LITERATURE/CHS457_EVIDENCE.csv) records the file digest, local page count and source identity. It distinguishes the Ji manuscript and Rui preprint from final published pagination. Crossref matched the 24 journal DOIs. Use the two 14WCEE proceedings numbers where no DOI was verified. PDF redistribution is excluded. This is a review for defined engineering questions and does not reproduce every author's experiment or verify every equation independently.

| File | Master ID | Paper | Question |
|---:|---|---|---|
| 1 | L317 | [Gan C.J. (2008)](<https://www.iitk.ac.in/nicee/wcee/article/14_05-06-0059.pdf>) | [Channel and web force transfer](14A_WALL_EVIDENCE.md) |
| 2 | L316 | [Jiang D. (2019)](<https://doi.org/10.3390/app9142820>) | [Stiffener and connector layout](14A_WALL_EVIDENCE.md) |
| 3 | L330 | [Wang H. (2026)](<https://doi.org/10.3390/buildings16030657>) | [Cyclic damage around embedded steel](14A_WALL_EVIDENCE.md) |
| 4 | L331 | [Kim S. (2022)](<https://doi.org/10.1016/j.engstruct.2021.113492>) | [Dynamic wall shear reliability](14B_COUPLING_EVIDENCE.md) |
| 5 | L173 | [Kolozvari K. (2021)](<https://doi.org/10.1016/j.engstruct.2021.112105>) | [Flanged wall kinematics](14B_COUPLING_EVIDENCE.md) |
| 6 | L332 | [Orakcal K. (2019)](<https://doi.org/10.1186/s40069-019-0365-9>) | [RC panel hysteresis](14B_COUPLING_EVIDENCE.md) |
| 7 | L333 | [Asada H. (2020)](<https://doi.org/10.1002/eqe.3320>) | [Inverted-V beam imbalance](14B_COUPLING_EVIDENCE.md) |
| 8 | L224 | [Tsai R.J. (2026)](<https://doi.org/10.1016/j.engstruct.2025.121759>) | [Axial restraint in diagonal coupling beams](14B_COUPLING_EVIDENCE.md) |
| 9 | L287 | [Xie R. (2022)](<https://doi.org/10.1080/13632469.2021.1911879>) | [FVD support flexibility](14B_COUPLING_EVIDENCE.md) |
| 10 | L175 | [Tobber L. (2025)](<https://doi.org/10.1016/j.engstruct.2025.119899>) | [Wall web stress comparison](14D_SYSTEM_EVIDENCE.md) |
| 11 | L190 | [Morales‐Beltran M. (2018)](<https://doi.org/10.1002/tal.1463>) | [Outrigger height and energy](14D_SYSTEM_EVIDENCE.md) |
| 12 | L329 | [Al Atik L. (2010)](<https://doi.org/10.1193/1.3459159>) | [Ground motion matching audit](14D_SYSTEM_EVIDENCE.md) |
| 13 | L328 | [Miyamoto H.K. (2010)](<https://doi.org/10.1002/eqe.993>) | [FVD stroke, force loss and series stiffness](14D_SYSTEM_EVIDENCE.md) |
| 14 | L327 | [Sen A.D. (2016)](<https://doi.org/10.1061/(ASCE)ST.1943-541X.0001597>) | [Postbuckling transfer at a chevron](14C_BRACE_EVIDENCE.md) |
| 15 | L326 | [Lehman D.E. (2008)](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)>) | [Gusset freedom to rotate](14C_BRACE_EVIDENCE.md) |
| 16 | L325 | [Martinez-Saucedo G. (2008)](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)>) | [Circular brace end connection](14C_BRACE_EVIDENCE.md) |
| 17 | L324 | [Tremblay R. (2002)](<https://doi.org/10.1016/S0143-974X(01)00104-3>) | [Residual brace compression](14C_BRACE_EVIDENCE.md) |
| 18 | L322 | [Fell B.V. (2009)](<https://doi.org/10.1061/(ASCE)0733-9445(2009)135:1(19)>) | [Brace fracture under cyclic reversal](14C_BRACE_EVIDENCE.md) |
| 19 | L323 | [Ashwin Kumar P.C. (2018)](<https://doi.org/10.1016/j.tws.2018.06.005>) | [Hollow brace fracture ductility](14C_BRACE_EVIDENCE.md) |
| 20 | L321 | [Cho S.H. (2004)](<https://doi.org/10.1061/(ASCE)0733-9445(2004)130:5(762)>) | [Steel boundary transfer](14C_BRACE_EVIDENCE.md) |
| 21 | L320 | [Wang J.J. (2018)](<https://doi.org/10.1061/(ASCE)ST.1943-541X.0002073>) | [Embedded plate shear mechanism](14A_WALL_EVIDENCE.md) |
| 22 | L319 | [Ji X. (2023)](<https://doi.org/10.1061/JSENDH.STENG-11803>) | [Concrete-encased plate shear](14A_WALL_EVIDENCE.md) |
| 23 | L318 | [Li X. (2016)](<https://doi.org/10.1007/s11803-016-0316-2>) | [Outrigger collector connections](14A_WALL_EVIDENCE.md) |
| 24 | L227 | [Rui J. (2022)](<https://doi.org/10.1016/j.istruc.2022.05.066>) | [Cyclic truss to wall transfer](14A_WALL_EVIDENCE.md) |
| 25 | L245 | [Nie J.G. (2014)](<https://doi.org/10.1061/(asce)st.1943-541x.0001028>) | [K-truss to core joint](14A_WALL_EVIDENCE.md) |
| 26 | L334 | [Cao W. (2008)](<https://www.iitk.ac.in/nicee/wcee/article/14_05-01-0554.PDF>) | [Composite core torsion](14B_COUPLING_EVIDENCE.md) |
