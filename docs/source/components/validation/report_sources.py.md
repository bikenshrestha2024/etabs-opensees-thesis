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

`clause_name(clause)` writes `main code §5.2` or `Annex A §5.2` for tables that mix both parts of the code. The first is the seismic weight, the second the wall shear.
