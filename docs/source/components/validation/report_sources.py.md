# Sources of the checks and reports

[Source](../../../../components/validation/report_sources.py) · [Test](../../tests/test_report_sources.py.md) · [Results tab](../ui/studio_results.py.md) · [Run report](../nonlinear_time_history/run_report.py.md) · [Code check](../nbc105/case_check.py.md)

One list of the NBC 105:2025 clauses and the papers behind the settings and checks. The Excel and Word reports, the code check table and the results tab all read it.

| Name | Gives |
|---|---|
| `clause_page("5.5.3")` | `p. 37` |
| `nbc("A 5.2(3)")` | `NBC 105:2025 Annex A §5.2(3), p. 77` |
| `source_url(37)` | Link to the government PDF at that printed page |
| `CLAUSES`, `PAPERS` | Rows of the two tables below |

Pages are the printed page numbers. Tests compare them with the [normative register](../../../nbc105/normative_register/NORMATIVE_REGISTER.csv) and compare title, authors and DOI with the [literature index](../../../../LITERATURE/MASTER_LITERATURE_INDEX.csv). `Not read here` means that the text itself was not opened for this project.

Print the tables again with `python -m components.validation.report_sources`.

| Used for | Clause | Printed page | Title | Table, figure or equation |
|---|---|---|---|---|
| Static method permitted | §3.2.1 | p. 17 | Equivalent Static Method (ESM) | – |
| Cracked stiffness in the elastic runs | §3.4 | pp. 18–19 | Effective Stiffness of Cracked Sections | Table 3-1, p. 19 |
| Target spectrum of the ground motions | §4.1.2 | pp. 22–24 | Spectral Shape Factor, Ch(T) | Figure 4-1, p. 22; Figure 4-2, p. 23; Table 4-1, p. 24 |
| Seismic weight, separate from full gravity 1.0D + 1.0L | §5.2 | p. 30 | Seismic Weight | Table 5-1, p. 30 |
| Soft storey check of the storey stiffness | §5.4.1.2 | p. 33 | Soft Story | – |
| Storey drift limits of ULS and SLS | §5.5.3 | p. 37 | Inter-Story Deflections | – |
| Accidental eccentricity of the static and spectrum runs | §5.6 | p. 37 | Accidental Eccentricity | – |
| Modal mass of the spectrum runs | §7.3 | pp. 40–41 | Number of Modes to be Considered | – |
| Base shear of the spectrum against the static method | §7.5 | p. 41 | Scale Factor for Design Values of the Combined Response | – |
| Inherent damping of at most 5 % | §8.1.1.5 | p. 42 | Damping | – |
| Nonlinear hysteretic members with pinching, in a three-dimensional model | §9.3.1.1 | p. 45 | Modeling | – |
| Gravity on the building during the earthquake | §9.3.1.2 | p. 45 | Gravity Load | – |
| P-Delta | §9.3.1.3 | p. 45 | P-Delta Effect | – |
| Hysteretic energy and inherent damping | §9.3.1.5 | p. 45 | Damping | – |
| At least three pairs of ground motions | §9.3.2.1 | p. 46 | Number of Ground Motions | – |
| Scaling of the ground motions | §9.3.2.2 | pp. 46–47 | Scaling of Ground Motions | – |
| Both directions of a pair | §9.3.2.3(c) | p. 47 | Application of Ground Motions | – |
| Time step | §9.3.2.4 | p. 47 | Analysis time step | – |
| Largest response of the ground motions | §9.3.3 | pp. 47–48 | Evaluation of response quantities | – |
| Beam reinforcement and hoops | Annex A §4.1 | pp. 60–64 | Beams | – |
| Column reinforcement and hoops | Annex A §4.2 | pp. 64–67 | Columns | – |
| Hoops of the confined column core | Annex A §4.3 | pp. 67–70 | Special Confining Reinforcement | – |
| Strong column, weak beam and joint shear | Annex A §4.4 | pp. 70–74 | Beam-Column Joints | – |
| Wall length over thickness of at least 4 | Annex A §5.1(3) | p. 76 | General Requirements | – |
| Wall shear stress limit | Annex A §5.2(3) | p. 77 | Design for Shear Force | Eq. 5.2.3, p. 77 |
| Horizontal steel of the walls | Annex A §5.2(4) | p. 77 | Design for Shear Force | Eq. 5.2.4, p. 77 |
| Confined wall ends | Annex A §5.3 | p. 78 | Boundary Elements | – |
| Wall axial force and bending | Annex A §5.4 | p. 78 | Design for Axial Force and Bending Moment | – |
| Diagonal steel of the coupling beams | Annex A §5.5(2) | pp. 78–79 | Coupling Beams | Eq. 5.5.2(b), p. 79; Annex A Figure 5-1, p. 80 |

| Index | Used for | Authors and year | Title | Published in | Part used | Link |
|---|---|---|---|---|---|---|
| L293 | Axial buffer for fibre beams under a rigid floor | Barbagallo F., Bosco M., Marino E.M., Rossi P.P. (2020) | On the fibre modelling of beams in RC framed buildings with rigid diaphragm | Bulletin of Earthquake Engineering 18(1), 189–210 | Abstract | <https://doi.org/10.1007/s10518-019-00723-z> |
| L097 | Axial release at the middle of the beam | Tura C., Orakcal K., Gullu M.F., Ilki A. (2026) | A new layered shell model for reinforced concrete walls I: model description and dynamic response simulations | Bulletin of Earthquake Engineering 24(1), 43–92 | Section 4.1 | <https://doi.org/10.1007/s10518-025-02148-3> |
| L150 | Axial release in the model of a tested ten-storey building | Sun L., Ji X., Zhuang Y., Kajiwara K., Kang J.-D., Nagae T. (2023) | Nonlinear modeling of the ten-story RC building structure of 2015 E-Defense shaking table tests | Bulletin of Earthquake Engineering 21(15), 6647–6666 | Full reading pending | <https://doi.org/10.1007/s10518-022-01611-9> |
| L294 | Axial buffer with low axial and high shear and bending stiffness | Barbagallo F., Bosco M., Licciardello E., Marino E.M., Rossi P.P. (2022) | Design of Steel Exoskeleton Equipped with BRBs for Seismic Upgrading of RC Frames | The Open Construction & Building Technology Journal 16, e187483682201060 | Section 2.1 | <https://doi.org/10.2174/18748368-v16-e2201060> |
| L295 | Axial buffer as a zero-length element in OpenSees | Bruschi E., Quaglini V. (2024) | Assessment of Non-Linear Analyses of RC Buildings Retrofitted with Hysteretic Dampers According to the Italian Building Code | Applied Sciences 14(7), 2684 | Section 4 | <https://doi.org/10.3390/app14072684> |
| L296 | Effect of beam lengthening on a frame | Kim J.H., Choi S.-H., Han S.-J., Hwang J.-H., Jeong H., Kim K.S. (2023) | Effect of beam elongation phenomenon on lateral load resistance of RC frame | Journal of Building Engineering 65, 105764 | Abstract | <https://doi.org/10.1016/j.jobe.2022.105764> |
| L297 | Tests of beam lengthening | Fenwick R.C., Megget L.M. (1993) | Elongation and load deflection characteristics of reinforced concrete members containing plastic hinges | Bulletin of the New Zealand Society for Earthquake Engineering 26(1), 28–41 | Abstract | <https://doi.org/10.5459/bnzsee.26.1.28-41> |
| L298 | Model of beam lengthening | Peng B.H.H., Dhakal R.P., Fenwick R.C., Carr A.J., Bull D.K. (2011) | Elongation of Plastic Hinges in Ductile RC Members: Model Development | Journal of Advanced Concrete Technology 9(3), 315–326 | Abstract | <https://doi.org/10.3151/jact.9.315> |
| L031 | Strength and strain of confined concrete | Mander J.B., Priestley M.J.N., Park R. (1988) | Theoretical stress-strain model for confined concrete | Journal of Structural Engineering 114(8), 1804–1826 | Eqs. 5, 22–24 and 29 | <https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)> |
| L073 | Strain limit of the confined core, 0.004 + 0.6 ρ f_yh ε_su / f'cc | Shegay A.V., Motter C.J., Elwood K.J., Henry R.S. (2019) | Deformation Capacity Limits for Reinforced Concrete Walls | Earthquake Spectra 35(3), 1189–1212 | Table 1, NZ Assessment Guideline | <https://doi.org/10.1193/080118EQS193M> |
| L007 | Wall element E-SFI-MVLEM-3D | Kolozvari K., López C.N., Massone L.M. (2023) | Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls | Engineering Structures 294, 116700 | Whole paper | <https://doi.org/10.1016/j.engstruct.2023.116700> |
| L006 | Shape of the wall concrete and bar curves | Kolozvari K., Orakcal K., Wallace J.W. (2015) | Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading | PEER Report 2015/12 | Appendix B.3 | <https://peer.berkeley.edu/publications/2015-12> |
| L112 | Rotation limits a, b and residual strength of the coupling beams | Naish D., Fry A., Klemencic R., Wallace J. (2013) | Reinforced Concrete Coupling Beams—Part II: Modeling | ACI Structural Journal 110(6), 1067–1076 | Table 5 and Fig. 5(b) | <https://doi.org/10.14359/51686161> |
| L304 | Pinching of the coupling beams | Koh H., Han S.W., Heo C.D., Lee C.S. (2017) | Calibration of Parameters for Predicting Hysteretic Behavior of Diagonally Reinforced Concrete Coupling Beams | Journal of the Earthquake Engineering Society of Korea 21(6), 303–310 | Section 4.1.2, p. 306, and Table 2, p. 308, specimen P07 | <https://doi.org/10.5000/EESK.2017.21.6.303> |
| L046 | Stiffness of the coupling beams, and 2.5 % inherent damping | PEER Tall Buildings Initiative (2017) | Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03 | PEER Report 2017/06 | Table 4-3, p. 4-24; Section 4.2.7, p. 4-7 | <https://peer.berkeley.edu/publications/2017-06> |
| L089 | Steel braces that buckle, element | Uriz P., Filippou F.C., Mahin S.A. (2008) | Model for Cyclic Inelastic Buckling of Steel Braces | Journal of Structural Engineering 134(4), 619–628 | Whole paper | <https://doi.org/10.1061/(ASCE)0733-9445(2008)134:4(619)> |
| L053 | Steel braces that buckle, camber and fibres | Uriz P., Mahin S.A. (2008) | Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures | PEER Report 2008/08 | Chapter 4 | <https://peer.berkeley.edu/publications/2008-08> |
| L001 | Dampers between outrigger and column, F = C v^α | Smith R.J., Willford M.R. (2007) | The damped outrigger concept for tall buildings | The Structural Design of Tall and Special Buildings 16(4), 501–517 | Section 2 | <https://doi.org/10.1002/tal.413> |
| L092 | Damper material of OpenSees with its arm in series | Akcelyan S., Lignos D.G., Hikino T. (2018) | Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading | Soil Dynamics and Earthquake Engineering 113, 488–502 | Eq. 10 | <https://doi.org/10.1016/j.soildyn.2018.06.021> |
| L045 | Rayleigh damping forces in a yielding building | Charney F.A. (2008) | Unintended Consequences of Modeling Damping in Structures | Journal of Structural Engineering 134(4), 581–592 | pp. 585–586, Figs. 4 and 6 | <https://doi.org/10.1061/(ASCE)0733-9445(2008)134:4(581)> |
| L301 | Rayleigh damping only on part of the model | Zareian F., Medina R.A. (2010) | A practical method for proper modeling of structural damping in inelastic plane structural systems | Computers & Structures 88(1–2), 45–53 | Not read here | <https://doi.org/10.1016/j.compstruc.2009.08.001> |
| L299 | Energy balance of a building in an earthquake | Uang C.-M., Bertero V.V. (1990) | Evaluation of seismic energy in structures | Earthquake Engineering & Structural Dynamics 19(1), 77–90 | Relative energy equation. Not read here | <https://doi.org/10.1002/eqe.4290190108> |
| L300 | Energy that dampers take | Christopoulos C., Filiatrault A. (2006) | Principles of Passive Supplemental Damping and Seismic Isolation | IUSS Press, Pavia, ISBN 88-7358-037-8 | Energy formulation. Not read here | <https://bookstore.eucentre.it/prodotto/principles-of-passive-supplemental-damping-and-seismic-isolation/?lang=en> |
| L302 | Time integration with constant average acceleration, γ = 1/2 and β = 1/4 | Newmark N.M. (1959) | A Method of Computation for Structural Dynamics | Journal of the Engineering Mechanics Division 85(3), 67–94 | Not read here | <https://doi.org/10.1061/JMCEA3.0000098> |
| L303 | Iterations of each step, Newton with Krylov acceleration | Scott M.H., Fenves G.L. (2010) | Krylov Subspace Accelerated Newton Algorithm: Application to Dynamic Progressive Collapse Simulation of Frames | Journal of Structural Engineering 136(5), 473–480 | Not read here | <https://doi.org/10.1061/(ASCE)ST.1943-541X.0000143> |
| L317 | Channel and web force transfer | Gan C.J., Lu X.L., Wang W. (2008) | Seismic Behavior of Steel Plate Reinforced Concrete Shear Walls | 14th World Conference on Earthquake Engineering, Beijing, paper 05-06-0059 | §3.1.4 p. 5, Table 1 p. 7, Fig. 5 p. 9 | <https://www.iitk.ac.in/nicee/wcee/article/14_05-06-0059.pdf> |
| L316 | Stiffener and connector layout | Jiang D., Xiao C., Chen T., Zhang Y. (2019) | Experimental Study of High-Strength Concrete-Steel Plate Composite Shear Walls | Applied Sciences 9(14), 2820 | Tables 1–2 p. 6, 3–4 pp. 25–26, Fig. 18 p. 30 | <https://doi.org/10.3390/app9142820> |
| L330 | Cyclic damage around embedded steel | Wang H., Mao X., Gu Q., Ding X., Dong J., Wu N., Qi Y. (2026) | Experimental Study on the Cyclic Behavior of Composite Plate Shear Walls-Concrete Encased | Buildings 16(3), 657 | Fig. 1 pp. 4–5, Tables 4–5 pp. 14–16 | <https://doi.org/10.3390/buildings16030657> |
| L331 | Dynamic wall shear reliability | Kim S., Wallace J.W. (2022) | Reliability of structural wall shear design for tall reinforced-concrete core wall buildings | Engineering Structures 252, 113492 | Table 1 p. 2 and building comparisons | <https://doi.org/10.1016/j.engstruct.2021.113492> |
| L173 | Flanged wall kinematics | Kolozvari K., Kalbasi K., Orakcal K., Wallace J. (2021) | Three-dimensional model for nonlinear analysis of slender flanged reinforced concrete walls | Engineering Structures 236, 112105 | Fig. 4 p. 8 and wall comparisons | <https://doi.org/10.1016/j.engstruct.2021.112105> |
| L332 | RC panel hysteresis | Orakcal K., Massone L.M., Ulugtekin D. (2019) | A Hysteretic Constitutive Model for Reinforced Concrete Panel Elements | International Journal of Concrete Structures and Materials 13(1) | Fig. 1 p. 4, calibration pp. 10–11 | <https://doi.org/10.1186/s40069-019-0365-9> |
| L333 | Inverted-V beam imbalance | Asada H., Sen A.D., Li T., Berman J.W., Lehman D.E., Roeder C.W. (2020) | Seismic performance of chevron-configured special concentrically braced frames with yielding beams | Earthquake Engineering & Structural Dynamics 49(15), 1619-1639 | Fig. 2, Eqs. 6–7a p. 5 | <https://doi.org/10.1002/eqe.3320> |
| L224 | Axial restraint in diagonal coupling beams | Tsai R.J., Henry R.S., Elwood K.J., Hwang S.J., Cheng M.Y. (2026) | Dataset of diagonally reinforced coupling beams: Axial restraint and strength design | Engineering Structures 349, 121759 | Tables 1–2 pp. 4–8, Figs. 7–10 pp. 10–12 | <https://doi.org/10.1016/j.engstruct.2025.121759> |
| L287 | FVD support flexibility | Xie R., Rodgers G.W., Sullivan T.J. (2022) | Effect of Damper Sub-System Stiffness on the Response of a Single Degree of Freedom System Equipped with a Viscous Damper | Journal of Earthquake Engineering 26(11), 5907-5926 | Fig. 3, PDF p. 5 and parametric study | <https://doi.org/10.1080/13632469.2021.1911879> |
| L175 | Wall web stress comparison | Tobber L., Yang T.Y., Najam F.A. (2025) | Seismic performance of reinforced concrete (RC) shear walls with and without damped outriggers and controlled rocking | Engineering Structures 330, 119899 | Tables 2–3 pp. 4–6, §4.3, Fig. 12 p. 11 | <https://doi.org/10.1016/j.engstruct.2025.119899> |
| L190 | Outrigger height and energy | Morales‐Beltran M., Turan G., Yildirim U., Paul J. (2018) | Distribution of strong earthquake input energy in tall buildings equipped with damped outriggers | The Structural Design of Tall and Special Buildings 27:e1463 | Eqs. 2–12 pp. 8–9, Figs. 25–26 p. 20 | <https://doi.org/10.1002/tal.1463> |
| L329 | Ground motion matching audit | Al Atik L., Abrahamson N. (2010) | An Improved Method for Nonstationary Spectral Matching | Earthquake Spectra 26(3), 601-617 | Eqs. 13–18 pp. 608–611, Fig. 11 p. 616 | <https://doi.org/10.1193/1.3459159> |
| L328 | FVD stroke, force loss and series stiffness | Miyamoto H.K., Gilani A.S.J., Wada A., Ariyaratana C. (2010) | Limit states and failure mechanisms of viscous dampers and the implications for large earthquakes | Earthquake Engineering & Structural Dynamics 39(11), 1279-1297 | Fig. 7 p. 1283, Figs. 11–12 pp. 1287–89, Figs. 19–20 | <https://doi.org/10.1002/eqe.993> |
| L327 | Postbuckling transfer at a chevron | Sen A.D., Roeder C.W., Berman J.W., Lehman D.E., Li C.H., Wu A.C., Tsai K.C. (2016) | Experimental Investigation of Chevron Concentrically Braced Frames with Yielding Beams | Journal of Structural Engineering 142(12) | Figs. 1–3, Table 1 pp. 2–4, Table 5 p. 8 | <https://doi.org/10.1061/(ASCE)ST.1943-541X.0001597> |
| L326 | Gusset freedom to rotate | Lehman D.E., Roeder C.w., Herman D., Johnson S., Kotulka B. (2008) | Improved Seismic Performance of Gusset Plate Connections | Journal of Structural Engineering 134(6), 890-901 | Tables 1–2 pp. 894–895 | <https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)> |
| L325 | Circular brace end connection | Martinez-Saucedo G., Packer J.A., Christopoulos C. (2008) | Gusset Plate Connections to Circular Hollow Section Braces under Inelastic Cyclic Loading | Journal of Structural Engineering 134(7), 1252-1258 | Eq. 1 p. 1252, Figs. 1–3 | <https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)> |
| L324 | Residual brace compression | Tremblay R. (2002) | Inelastic seismic response of steel bracing members | Journal of Constructional Steel Research 58(5-8), 665-701 | Table 1 pp. 671–675 | <https://doi.org/10.1016/S0143-974X(01)00104-3> |
| L322 | Brace fracture under cyclic reversal | Fell B.V., Kanvinde A.M., Deierlein G.G., Myers A.T. (2009) | Experimental Investigation of Inelastic Cyclic Buckling and Fracture of Steel Braces | Journal of Structural Engineering 135(1), 19-32 | Fig. 1 and Table 1 p. 20 | <https://doi.org/10.1061/(ASCE)0733-9445(2009)135:1(19)> |
| L323 | Hollow brace fracture ductility | Ashwin Kumar P.C., Sahoo D.R. (2018) | Fracture ductility of hollow circular and square steel braces under cyclic loading | Thin-Walled Structures 130, 347-361 | Table 1 p. 348 | <https://doi.org/10.1016/j.tws.2018.06.005> |
| L321 | Steel boundary transfer | Cho S.H., Tupper B., Cook W.D., Mitchell D. (2004) | Structural Steel Boundary Elements for Ductile Concrete Walls | Journal of Structural Engineering 130(5), 762-768 | Figs. 1–2 pp. 763–764 | <https://doi.org/10.1061/(ASCE)0733-9445(2004)130:5(762)> |
| L320 | Embedded plate shear mechanism | Wang J.J., Tao M.X., Fan J.S., Nie X. (2018) | Seismic Behavior of Steel Plate Reinforced Concrete Composite Shear Walls under Tension-Bending-Shear Combined Cyclic Load | Journal of Structural Engineering 144(7), 04018075 | Table 1, Fig. 2 pp. 2–3, Figs. 9–10 pp. 7–8 | <https://doi.org/10.1061/(ASCE)ST.1943-541X.0002073> |
| L319 | Concrete-encased plate shear | Ji X., Zhang S., Cheng X., Jia X., Xu M. (2023) | Cyclic In-Plane Shear Behavior of Composite Plate Shear Walls-Concrete Encased | Journal of Structural Engineering 149(11), 04023146 | Manuscript Table 2 p. 31, Figs. 13–17 pp. 47–51 | <https://doi.org/10.1061/JSENDH.STENG-11803> |
| L318 | Outrigger collector connections | Li X., Wang W., Lü H., Zhang G. (2016) | Seismic behavior of outrigger truss-wall shear connections using multiple steel angles | Earthquake Engineering and Engineering Vibration 15(2), 197-208 | Tables 1 and 3 pp. 4, 7, Eqs. 12–16 pp. 10–11 | <https://doi.org/10.1007/s11803-016-0316-2> |
| L227 | Cyclic truss to wall transfer | Rui J., Xian W., Wang W.D., Zhu Y.P., Wang J.X. (2022) | Experimental study on seismic behaviour of the outrigger truss-core wall spatial joints with peripheral CFST columns | Structures 41, 1014-1026 | Preprint Tables 3–4 p. 29, Figs. 8–9 pp. 35–36 | <https://doi.org/10.1016/j.istruc.2022.05.066> |
| L245 | K-truss to core joint | Nie J.G., Ding R., Fan J.S., Tao M.X. (2014) | Seismic Performance of Joints between Steel K-Style Outrigger Trusses and Concrete Cores in Tall Buildings | Journal of Structural Engineering 140(12), 04014100 | Fig. 2 p. 2, Tables 4–5 pp. 8–10 | <https://doi.org/10.1061/(asce)st.1943-541x.0001028> |
| L334 | Composite core torsion | Cao W., Chang W., Zhang J. (2008) | Study on Seismic Behavior of RC Composite Core Walls with Concealed Steel Truss Subjected to Combined Action | 14th World Conference on Earthquake Engineering, Beijing, paper 05-01-0554 | Figs. 1–4 PDF pp. 2–3 | <https://www.iitk.ac.in/nicee/wcee/article/14_05-01-0554.PDF> |

`clause_name(clause)` writes `main code §5.2` or `Annex A §5.2` for tables that mix both parts of the code. The first is the seismic weight, the second the wall shear.
