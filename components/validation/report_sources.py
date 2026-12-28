"""Sources of the checks and reports: NBC 105:2025 clauses with their printed page, and papers with title, authors and DOI.

    python -m components.validation.report_sources

[REF docs/source/components/validation/report_sources.py.md]
[REF docs/nbc105/normative_register/NORMATIVE_REGISTER.csv, printed page, table and figure of every clause]
[REF LITERATURE/MASTER_LITERATURE_INDEX.csv, title, authors and DOI of every paper]

The Excel and Word reports, the code check table and the results tab of the main GUI and both Studios read this one list.
A test compares it with the two registers above, so a page or a DOI cannot drift.
"""
from __future__ import annotations

import re
from typing import NamedTuple

from components.nbc105.constants import NBC105_2025_SOURCE, PRINTED_PAGE_OFFSET

CODE = "NBC 105:2025"
_PDF_PAGES = {25: (46, 48), 26: (47, 49)}       # the code prints these two page numbers twice
_POST_DUPLICATE_PAGE_OFFSET = PRINTED_PAGE_OFFSET + 2
# First and last printed page. An item in brackets has its own page when the clause runs over two pages.
PAGES = {
    "3.2.1": (17, 17), "3.4": (18, 19), "4.1.2": (22, 24), "5.2": (30, 30), "5.4.1.2": (33, 33), "5.5.3": (37, 37), "5.6": (37, 37), "7": (40, 41), "7.3": (40, 41), "7.5": (41, 41),
    "8": (42, 43), "8.1.1.5": (42, 42), "9.3": (45, 48), "9.3.1.1": (45, 45), "9.3.1.2": (45, 45), "9.3.1.3": (45, 45), "9.3.1.5": (45, 45), "9.3.2.1": (46, 46),
    "9.3.2.2": (46, 47), "9.3.2.3": (47, 47), "9.3.2.4": (47, 47), "9.3.3": (47, 48),
    "A": (53, 80), "A.4.1": (60, 64), "A.4.2": (64, 67), "A.4.3": (67, 70), "A.4.4": (70, 74), "A.5.1": (76, 76), "A.5.2": (76, 77), "A.5.2(3)": (77, 77), "A.5.2(4)": (77, 77),
    "A.5.3": (78, 78), "A.5.4": (78, 78), "A.5.5": (78, 79), "A.5.5(2)": (78, 79), "A.5.6": (79, 80), "A.5.6(1)": (79, 79), "A.5.7": (80, 80)}
_CLAUSE = re.compile(r"(?:Annex )?(?P<annex>A)?\s*§?(?P<first>\d+(?:\.\d+)*)?(?P<item>\([0-9a-z]+\))?(?:-(?P<last>\d+(?:\.\d+)*))?(?: comparison)?")


def source_url(page: int, *, occurrence: int = 1) -> str:
    """Link to the government PDF at a printed page. [REF docs/source/components/validation/report_sources.py.md]"""
    if type(page) is not int or (not 1 <= page <= 114 and page not in _PDF_PAGES):
        raise ValueError("Reference page has no reviewed PDF anchor.")
    offset = PRINTED_PAGE_OFFSET if page < 27 else _POST_DUPLICATE_PAGE_OFFSET
    pages = _PDF_PAGES.get(page, (page + offset,))
    if type(occurrence) is not int or not 1 <= occurrence <= len(pages):
        raise ValueError(f"Invalid occurrence for printed page {page}.")
    return f"{NBC105_2025_SOURCE}#page={pages[occurrence - 1]}"


def _pages(clause):
    found = _CLAUSE.fullmatch(clause.strip())
    if not found or not (found["annex"] or found["first"]):
        return None
    key = lambda number: ".".join(filter(None, (found["annex"], number)))
    first = PAGES.get(key(found["first"]) + (found["item"] or ""), PAGES.get(key(found["first"])))
    last = PAGES.get(key(found["last"])) if found["last"] else first
    return (first[0], last[1]) if first and last else None


def clause_page(clause):
    """Printed page of an NBC 105:2025 clause, such as ``p. 37``. Text that is not an NBC clause gives an empty string.

    [REF docs/source/components/validation/report_sources.py.md]
    """
    first, *others = clause.split(", ")
    if others:
        found = [clause_page(c) for c in (first, *("A " * first.startswith("A ") + c for c in others))]
        return " and ".join(found) if all(found) else ""
    pages = _pages(clause)
    return "" if pages is None else f"p. {pages[0]}" if pages[0] == pages[1] else f"pp. {pages[0]}–{pages[1]}"


def _label(clause):
    return f"Annex A §{clause[2:]}" if clause.startswith("A ") else f"§{clause}"


def clause_name(clause):
    """Clause for a table that mixes both parts of the code: ``main code §5.2`` is the seismic weight, ``Annex A §5.2`` the wall shear.

    [REF docs/source/components/validation/report_sources.py.md]
    """
    return _label(clause) if clause.startswith("A ") else f"main code §{clause}" if clause[:1].isdigit() else clause


def nbc(clause):
    """Full citation of a clause, with the printed page. [REF docs/source/components/validation/report_sources.py.md]"""
    page = clause_page(clause)
    if not page:
        raise ValueError(f"No printed page is listed for clause {clause}.")
    return f"{CODE} {_label(clause)}, {page}"


class Clause(NamedTuple):
    """One clause that a check or a setting of the run follows. [REF docs/source/components/validation/report_sources.py.md]"""

    use: str
    clause: str
    title: str
    item: str = ""      # table, figure or equation, with its printed page

    @property
    def label(self):
        return _label(self.clause)

    @property
    def page(self):
        return clause_page(self.clause)

    @property
    def link(self):
        return source_url(_pages(self.clause)[0])


class Paper(NamedTuple):
    """One paper, report or book. ``where`` is the part that was used. [REF docs/source/components/validation/report_sources.py.md]"""

    use: str
    key: str            # row of LITERATURE/MASTER_LITERATURE_INDEX.csv
    authors: str
    year: str
    title: str
    published: str
    where: str
    doi: str
    url: str = ""       # only for a source without a DOI

    @property
    def link(self):
        return f"https://doi.org/{self.doi}" if self.doi else self.url

    @property
    def citation(self):
        return f"{self.authors} ({self.year}). {self.title}. {self.published}."

    @property
    def short(self):
        names = [n.rsplit(" ", 1)[0] for n in self.authors.split(", ")]
        return f"{names[0] if len(names) == 1 else ' and '.join(names) if len(names) == 2 else names[0] + ' et al.'} ({self.year})"


CLAUSES = (
    Clause("Static method permitted", "3.2.1", "Equivalent Static Method (ESM)"),
    Clause("Cracked stiffness in the elastic runs", "3.4", "Effective Stiffness of Cracked Sections", "Table 3-1, p. 19"),
    Clause("Target spectrum of the ground motions", "4.1.2", "Spectral Shape Factor, Ch(T)", "Figure 4-1, p. 22; Figure 4-2, p. 23; Table 4-1, p. 24"),
    Clause("Seismic weight, separate from full gravity 1.0D + 1.0L", "5.2", "Seismic Weight", "Table 5-1, p. 30"),
    Clause("Soft storey check of the storey stiffness", "5.4.1.2", "Soft Story"),
    Clause("Storey drift limits of ULS and SLS", "5.5.3", "Inter-Story Deflections"),
    Clause("Accidental eccentricity of the static and spectrum runs", "5.6", "Accidental Eccentricity"),
    Clause("Modal mass of the spectrum runs", "7.3", "Number of Modes to be Considered"),
    Clause("Base shear of the spectrum against the static method", "7.5", "Scale Factor for Design Values of the Combined Response"),
    Clause("Inherent damping of at most 5 %", "8.1.1.5", "Damping"),
    Clause("Nonlinear hysteretic members with pinching, in a three-dimensional model", "9.3.1.1", "Modeling"),
    Clause("Gravity on the building during the earthquake", "9.3.1.2", "Gravity Load"),
    Clause("P-Delta", "9.3.1.3", "P-Delta Effect"),
    Clause("Hysteretic energy and inherent damping", "9.3.1.5", "Damping"),
    Clause("At least three pairs of ground motions", "9.3.2.1", "Number of Ground Motions"),
    Clause("Scaling of the ground motions", "9.3.2.2", "Scaling of Ground Motions"),
    Clause("Both directions of a pair", "9.3.2.3(c)", "Application of Ground Motions"),
    Clause("Time step", "9.3.2.4", "Analysis time step"),
    Clause("Largest response of the ground motions", "9.3.3", "Evaluation of response quantities"),
    Clause("Beam reinforcement and hoops", "A 4.1", "Beams"),
    Clause("Column reinforcement and hoops", "A 4.2", "Columns"),
    Clause("Hoops of the confined column core", "A 4.3", "Special Confining Reinforcement"),
    Clause("Strong column, weak beam and joint shear", "A 4.4", "Beam-Column Joints"),
    Clause("Wall length over thickness of at least 4", "A 5.1(3)", "General Requirements"),
    Clause("Wall shear stress limit", "A 5.2(3)", "Design for Shear Force", "Eq. 5.2.3, p. 77"),
    Clause("Horizontal steel of the walls", "A 5.2(4)", "Design for Shear Force", "Eq. 5.2.4, p. 77"),
    Clause("Confined wall ends", "A 5.3", "Boundary Elements"),
    Clause("Wall axial force and bending", "A 5.4", "Design for Axial Force and Bending Moment"),
    Clause("Diagonal steel of the coupling beams", "A 5.5(2)", "Coupling Beams", "Eq. 5.5.2(b), p. 79; Annex A Figure 5-1, p. 80"),
)

# DOI, title and authors were checked on Crossref on 24 December 2026. "Not read here" means that the text itself was not opened for this project.
PAPERS = (
    Paper("Axial buffer for fibre beams under a rigid floor", "L293", "Barbagallo F., Bosco M., Marino E.M., Rossi P.P.", "2020", "On the fibre modelling of beams in RC framed buildings with rigid diaphragm",
          "Bulletin of Earthquake Engineering 18(1), 189–210", "Abstract", "10.1007/s10518-019-00723-z"),
    Paper("Axial release at the middle of the beam", "L097", "Tura C., Orakcal K., Gullu M.F., Ilki A.", "2026",
          "A new layered shell model for reinforced concrete walls I: model description and dynamic response simulations", "Bulletin of Earthquake Engineering 24(1), 43–92", "Section 4.1",
          "10.1007/s10518-025-02148-3"),
    Paper("Axial release in the model of a tested ten-storey building", "L150", "Sun L., Ji X., Zhuang Y., Kajiwara K., Kang J.-D., Nagae T.", "2023",
          "Nonlinear modeling of the ten-story RC building structure of 2015 E-Defense shaking table tests", "Bulletin of Earthquake Engineering 21(15), 6647–6666", "Full reading pending",
          "10.1007/s10518-022-01611-9"),
    Paper("Axial buffer with low axial and high shear and bending stiffness", "L294", "Barbagallo F., Bosco M., Licciardello E., Marino E.M., Rossi P.P.", "2022",
          "Design of Steel Exoskeleton Equipped with BRBs for Seismic Upgrading of RC Frames", "The Open Construction & Building Technology Journal 16, e187483682201060", "Section 2.1",
          "10.2174/18748368-v16-e2201060"),
    Paper("Axial buffer as a zero-length element in OpenSees", "L295", "Bruschi E., Quaglini V.", "2024",
          "Assessment of Non-Linear Analyses of RC Buildings Retrofitted with Hysteretic Dampers According to the Italian Building Code", "Applied Sciences 14(7), 2684", "Section 4",
          "10.3390/app14072684"),
    Paper("Effect of beam lengthening on a frame", "L296", "Kim J.H., Choi S.-H., Han S.-J., Hwang J.-H., Jeong H., Kim K.S.", "2023",
          "Effect of beam elongation phenomenon on lateral load resistance of RC frame", "Journal of Building Engineering 65, 105764", "Abstract", "10.1016/j.jobe.2022.105764"),
    Paper("Tests of beam lengthening", "L297", "Fenwick R.C., Megget L.M.", "1993", "Elongation and load deflection characteristics of reinforced concrete members containing plastic hinges",
          "Bulletin of the New Zealand Society for Earthquake Engineering 26(1), 28–41", "Abstract", "10.5459/bnzsee.26.1.28-41"),
    Paper("Model of beam lengthening", "L298", "Peng B.H.H., Dhakal R.P., Fenwick R.C., Carr A.J., Bull D.K.", "2011", "Elongation of Plastic Hinges in Ductile RC Members: Model Development",
          "Journal of Advanced Concrete Technology 9(3), 315–326", "Abstract", "10.3151/jact.9.315"),
    Paper("Strength and strain of confined concrete", "L031", "Mander J.B., Priestley M.J.N., Park R.", "1988", "Theoretical stress-strain model for confined concrete",
          "Journal of Structural Engineering 114(8), 1804–1826", "Eqs. 5, 22–24 and 29", "10.1061/(ASCE)0733-9445(1988)114:8(1804)"),
    Paper("Strain limit of the confined core, 0.004 + 0.6 ρ f_yh ε_su / f'cc", "L073", "Shegay A.V., Motter C.J., Elwood K.J., Henry R.S.", "2019",
          "Deformation Capacity Limits for Reinforced Concrete Walls", "Earthquake Spectra 35(3), 1189–1212", "Table 1, NZ Assessment Guideline", "10.1193/080118EQS193M"),
    Paper("Wall element E-SFI-MVLEM-3D", "L007", "Kolozvari K., López C.N., Massone L.M.", "2023", "Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls",
          "Engineering Structures 294, 116700", "Whole paper", "10.1016/j.engstruct.2023.116700"),
    Paper("Shape of the wall concrete and bar curves", "L006", "Kolozvari K., Orakcal K., Wallace J.W.", "2015",
          "Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading", "PEER Report 2015/12", "Appendix B.3", "",
          "https://peer.berkeley.edu/publications/2015-12"),
    Paper("Rotation limits a, b and residual strength of the coupling beams", "L112", "Naish D., Fry A., Klemencic R., Wallace J.", "2013", "Reinforced Concrete Coupling Beams—Part II: Modeling",
          "ACI Structural Journal 110(6), 1067–1076", "Table 5 and Fig. 5(b)", "10.14359/51686161"),
    Paper("Pinching of the coupling beams", "L304", "Koh H., Han S.W., Heo C.D., Lee C.S.", "2017",
          "Calibration of Parameters for Predicting Hysteretic Behavior of Diagonally Reinforced Concrete Coupling Beams", "Journal of the Earthquake Engineering Society of Korea 21(6), 303–310",
          "Section 4.1.2, p. 306, and Table 2, p. 308, specimen P07", "10.5000/EESK.2017.21.6.303"),
    Paper("Stiffness of the coupling beams, and 2.5 % inherent damping", "L046", "PEER Tall Buildings Initiative", "2017",
          "Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03", "PEER Report 2017/06", "Table 4-3, p. 4-24; Section 4.2.7, p. 4-7", "",
          "https://peer.berkeley.edu/publications/2017-06"),
    Paper("Steel braces that buckle, element", "L089", "Uriz P., Filippou F.C., Mahin S.A.", "2008", "Model for Cyclic Inelastic Buckling of Steel Braces",
          "Journal of Structural Engineering 134(4), 619–628", "Whole paper", "10.1061/(ASCE)0733-9445(2008)134:4(619)"),
    Paper("Steel braces that buckle, camber and fibres", "L053", "Uriz P., Mahin S.A.", "2008", "Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures", "PEER Report 2008/08",
          "Chapter 4", "", "https://peer.berkeley.edu/publications/2008-08"),
    Paper("Dampers between outrigger and column, F = C v^α", "L001", "Smith R.J., Willford M.R.", "2007", "The damped outrigger concept for tall buildings",
          "The Structural Design of Tall and Special Buildings 16(4), 501–517", "Section 2", "10.1002/tal.413"),
    Paper("Damper material of OpenSees with its arm in series", "L092", "Akcelyan S., Lignos D.G., Hikino T.", "2018",
          "Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading", "Soil Dynamics and Earthquake Engineering 113, 488–502", "Eq. 10",
          "10.1016/j.soildyn.2018.06.021"),
    Paper("Rayleigh damping forces in a yielding building", "L045", "Charney F.A.", "2008", "Unintended Consequences of Modeling Damping in Structures", "Journal of Structural Engineering 134(4), 581–592",
          "pp. 585–586, Figs. 4 and 6", "10.1061/(ASCE)0733-9445(2008)134:4(581)"),
    Paper("Rayleigh damping only on part of the model", "L301", "Zareian F., Medina R.A.", "2010",
          "A practical method for proper modeling of structural damping in inelastic plane structural systems", "Computers & Structures 88(1–2), 45–53", "Not read here", "10.1016/j.compstruc.2009.08.001"),
    Paper("Energy balance of a building in an earthquake", "L299", "Uang C.-M., Bertero V.V.", "1990", "Evaluation of seismic energy in structures",
          "Earthquake Engineering & Structural Dynamics 19(1), 77–90", "Relative energy equation. Not read here", "10.1002/eqe.4290190108"),
    Paper("Energy that dampers take", "L300", "Christopoulos C., Filiatrault A.", "2006", "Principles of Passive Supplemental Damping and Seismic Isolation", "IUSS Press, Pavia, ISBN 88-7358-037-8",
          "Energy formulation. Not read here", "", "https://bookstore.eucentre.it/prodotto/principles-of-passive-supplemental-damping-and-seismic-isolation/?lang=en"),
    Paper("Time integration with constant average acceleration, γ = 1/2 and β = 1/4", "L302", "Newmark N.M.", "1959", "A Method of Computation for Structural Dynamics",
          "Journal of the Engineering Mechanics Division 85(3), 67–94", "Not read here", "10.1061/JMCEA3.0000098"),
    Paper("Iterations of each step, Newton with Krylov acceleration", "L303", "Scott M.H., Fenves G.L.", "2010",
          "Krylov Subspace Accelerated Newton Algorithm: Application to Dynamic Progressive Collapse Simulation of Frames", "Journal of Structural Engineering 136(5), 473–480", "Not read here",
          "10.1061/(ASCE)ST.1943-541X.0000143"),
)
# The printed locators refer to the identified copies, including two manuscripts.
# [REF LITERATURE/CHS457_EVIDENCE.csv] [REF VIVA/14_EVIDENCE.md]
PAPERS += (
    Paper("Channel and web force transfer", "L317", "Gan C.J., Lu X.L., Wang W.", "2008",
          "Seismic Behavior of Steel Plate Reinforced Concrete Shear Walls",
          "14th World Conference on Earthquake Engineering, Beijing, paper 05-06-0059", "§3.1.4 p. 5, Table 1 p. 7, Fig. 5 p. 9", "", "https://www.iitk.ac.in/nicee/wcee/article/14_05-06-0059.pdf"),
    Paper("Stiffener and connector layout", "L316", "Jiang D., Xiao C., Chen T., Zhang Y.", "2019",
          "Experimental Study of High-Strength Concrete-Steel Plate Composite Shear Walls",
          "Applied Sciences 9(14), 2820", "Tables 1–2 p. 6, 3–4 pp. 25–26, Fig. 18 p. 30", "10.3390/app9142820"),
    Paper("Cyclic damage around embedded steel", "L330", "Wang H., Mao X., Gu Q., Ding X., Dong J., Wu N., Qi Y.", "2026",
          "Experimental Study on the Cyclic Behavior of Composite Plate Shear Walls-Concrete Encased",
          "Buildings 16(3), 657", "Fig. 1 pp. 4–5, Tables 4–5 pp. 14–16", "10.3390/buildings16030657"),
    Paper("Dynamic wall shear reliability", "L331", "Kim S., Wallace J.W.", "2022",
          "Reliability of structural wall shear design for tall reinforced-concrete core wall buildings",
          "Engineering Structures 252, 113492", "Table 1 p. 2 and building comparisons", "10.1016/j.engstruct.2021.113492"),
    Paper("Flanged wall kinematics", "L173", "Kolozvari K., Kalbasi K., Orakcal K., Wallace J.", "2021",
          "Three-dimensional model for nonlinear analysis of slender flanged reinforced concrete walls",
          "Engineering Structures 236, 112105", "Fig. 4 p. 8 and wall comparisons", "10.1016/j.engstruct.2021.112105"),
    Paper("RC panel hysteresis", "L332", "Orakcal K., Massone L.M., Ulugtekin D.", "2019",
          "A Hysteretic Constitutive Model for Reinforced Concrete Panel Elements",
          "International Journal of Concrete Structures and Materials 13(1)", "Fig. 1 p. 4, calibration pp. 10–11", "10.1186/s40069-019-0365-9"),
    Paper("Inverted-V beam imbalance", "L333", "Asada H., Sen A.D., Li T., Berman J.W., Lehman D.E., Roeder C.W.", "2020",
          "Seismic performance of chevron-configured special concentrically braced frames with yielding beams",
          "Earthquake Engineering & Structural Dynamics 49(15), 1619-1639", "Fig. 2, Eqs. 6–7a p. 5", "10.1002/eqe.3320"),
    Paper("Axial restraint in diagonal coupling beams", "L224", "Tsai R.J., Henry R.S., Elwood K.J., Hwang S.J., Cheng M.Y.", "2026",
          "Dataset of diagonally reinforced coupling beams: Axial restraint and strength design",
          "Engineering Structures 349, 121759", "Tables 1–2 pp. 4–8, Figs. 7–10 pp. 10–12", "10.1016/j.engstruct.2025.121759"),
    Paper("FVD support flexibility", "L287", "Xie R., Rodgers G.W., Sullivan T.J.", "2022",
          "Effect of Damper Sub-System Stiffness on the Response of a Single Degree of Freedom System Equipped with a Viscous Damper",
          "Journal of Earthquake Engineering 26(11), 5907-5926", "Fig. 3, PDF p. 5 and parametric study", "10.1080/13632469.2021.1911879"),
    Paper("Wall web stress comparison", "L175", "Tobber L., Yang T.Y., Najam F.A.", "2025",
          "Seismic performance of reinforced concrete (RC) shear walls with and without damped outriggers and controlled rocking",
          "Engineering Structures 330, 119899", "Tables 2–3 pp. 4–6, §4.3, Fig. 12 p. 11", "10.1016/j.engstruct.2025.119899"),
    Paper("Outrigger height and energy", "L190", "Morales‐Beltran M., Turan G., Yildirim U., Paul J.", "2018",
          "Distribution of strong earthquake input energy in tall buildings equipped with damped outriggers",
          "The Structural Design of Tall and Special Buildings 27:e1463", "Eqs. 2–12 pp. 8–9, Figs. 25–26 p. 20", "10.1002/tal.1463"),
    Paper("Ground motion matching audit", "L329", "Al Atik L., Abrahamson N.", "2010",
          "An Improved Method for Nonstationary Spectral Matching",
          "Earthquake Spectra 26(3), 601-617", "Eqs. 13–18 pp. 608–611, Fig. 11 p. 616", "10.1193/1.3459159"),
    Paper("FVD stroke, force loss and series stiffness", "L328", "Miyamoto H.K., Gilani A.S.J., Wada A., Ariyaratana C.", "2010",
          "Limit states and failure mechanisms of viscous dampers and the implications for large earthquakes",
          "Earthquake Engineering & Structural Dynamics 39(11), 1279-1297", "Fig. 7 p. 1283, Figs. 11–12 pp. 1287–89, Figs. 19–20", "10.1002/eqe.993"),
    Paper("Postbuckling transfer at a chevron", "L327", "Sen A.D., Roeder C.W., Berman J.W., Lehman D.E., Li C.H., Wu A.C., Tsai K.C.", "2016",
          "Experimental Investigation of Chevron Concentrically Braced Frames with Yielding Beams",
          "Journal of Structural Engineering 142(12)", "Figs. 1–3, Table 1 pp. 2–4, Table 5 p. 8", "10.1061/(ASCE)ST.1943-541X.0001597"),
    Paper("Gusset freedom to rotate", "L326", "Lehman D.E., Roeder C.w., Herman D., Johnson S., Kotulka B.", "2008",
          "Improved Seismic Performance of Gusset Plate Connections",
          "Journal of Structural Engineering 134(6), 890-901", "Tables 1–2 pp. 894–895", "10.1061/(ASCE)0733-9445(2008)134:6(890)"),
    Paper("Circular brace end connection", "L325", "Martinez-Saucedo G., Packer J.A., Christopoulos C.", "2008",
          "Gusset Plate Connections to Circular Hollow Section Braces under Inelastic Cyclic Loading",
          "Journal of Structural Engineering 134(7), 1252-1258", "Eq. 1 p. 1252, Figs. 1–3", "10.1061/(ASCE)0733-9445(2008)134:7(1252)"),
    Paper("Residual brace compression", "L324", "Tremblay R.", "2002",
          "Inelastic seismic response of steel bracing members",
          "Journal of Constructional Steel Research 58(5-8), 665-701", "Table 1 pp. 671–675", "10.1016/S0143-974X(01)00104-3"),
    Paper("Brace fracture under cyclic reversal", "L322", "Fell B.V., Kanvinde A.M., Deierlein G.G., Myers A.T.", "2009",
          "Experimental Investigation of Inelastic Cyclic Buckling and Fracture of Steel Braces",
          "Journal of Structural Engineering 135(1), 19-32", "Fig. 1 and Table 1 p. 20", "10.1061/(ASCE)0733-9445(2009)135:1(19)"),
    Paper("Hollow brace fracture ductility", "L323", "Ashwin Kumar P.C., Sahoo D.R.", "2018",
          "Fracture ductility of hollow circular and square steel braces under cyclic loading",
          "Thin-Walled Structures 130, 347-361", "Table 1 p. 348", "10.1016/j.tws.2018.06.005"),
    Paper("Steel boundary transfer", "L321", "Cho S.H., Tupper B., Cook W.D., Mitchell D.", "2004",
          "Structural Steel Boundary Elements for Ductile Concrete Walls",
          "Journal of Structural Engineering 130(5), 762-768", "Figs. 1–2 pp. 763–764", "10.1061/(ASCE)0733-9445(2004)130:5(762)"),
    Paper("Embedded plate shear mechanism", "L320", "Wang J.J., Tao M.X., Fan J.S., Nie X.", "2018",
          "Seismic Behavior of Steel Plate Reinforced Concrete Composite Shear Walls under Tension-Bending-Shear Combined Cyclic Load",
          "Journal of Structural Engineering 144(7), 04018075", "Table 1, Fig. 2 pp. 2–3, Figs. 9–10 pp. 7–8", "10.1061/(ASCE)ST.1943-541X.0002073"),
    Paper("Concrete-encased plate shear", "L319", "Ji X., Zhang S., Cheng X., Jia X., Xu M.", "2023",
          "Cyclic In-Plane Shear Behavior of Composite Plate Shear Walls-Concrete Encased",
          "Journal of Structural Engineering 149(11), 04023146", "Manuscript Table 2 p. 31, Figs. 13–17 pp. 47–51", "10.1061/JSENDH.STENG-11803"),
    Paper("Outrigger collector connections", "L318", "Li X., Wang W., Lü H., Zhang G.", "2016",
          "Seismic behavior of outrigger truss-wall shear connections using multiple steel angles",
          "Earthquake Engineering and Engineering Vibration 15(2), 197-208", "Tables 1 and 3 pp. 4, 7, Eqs. 12–16 pp. 10–11", "10.1007/s11803-016-0316-2"),
    Paper("Cyclic truss to wall transfer", "L227", "Rui J., Xian W., Wang W.D., Zhu Y.P., Wang J.X.", "2022",
          "Experimental study on seismic behaviour of the outrigger truss-core wall spatial joints with peripheral CFST columns",
          "Structures 41, 1014-1026", "Preprint Tables 3–4 p. 29, Figs. 8–9 pp. 35–36", "10.1016/j.istruc.2022.05.066"),
    Paper("K-truss to core joint", "L245", "Nie J.G., Ding R., Fan J.S., Tao M.X.", "2014",
          "Seismic Performance of Joints between Steel K-Style Outrigger Trusses and Concrete Cores in Tall Buildings",
          "Journal of Structural Engineering 140(12), 04014100", "Fig. 2 p. 2, Tables 4–5 pp. 8–10", "10.1061/(asce)st.1943-541x.0001028"),
    Paper("Composite core torsion", "L334", "Cao W., Chang W., Zhang J.", "2008",
          "Study on Seismic Behavior of RC Composite Core Walls with Concealed Steel Truss Subjected to Combined Action",
          "14th World Conference on Earthquake Engineering, Beijing, paper 05-01-0554", "Figs. 1–4 PDF pp. 2–3", "", "https://www.iitk.ac.in/nicee/wcee/article/14_05-01-0554.PDF"),
    Paper("Local buckling and cyclic degradation of circular braces", "L335", "Elchalakani M., Zhao X.L., Grzebieta R.", "2003",
          "Tests of Cold-Formed Circular Tubular Braces under Cyclic Axial Loading",
          "Journal of Structural Engineering 129(4), 507–514", "Table 2 p. 509, Figs. 5–8 pp. 511–512", "10.1061/(ASCE)0733-9445(2003)129:4(507)"),
    Paper("Normalized hoop pitch and chord rotation capacity", "L336", "Lepage A., Lequesne R.D., Weber-Kamin A.S., Ameen S.", "2022",
          "Chord Rotation Capacity of Diagonally-Reinforced Concrete Coupling Beams",
          "12th National Conference on Earthquake Engineering, Salt Lake City, paper 10806", "Table 1 and note (a) p. 2, Eqs. (2)–(3) p. 3, Figs. 2–4 p. 4", "", "https://ceae.ku.edu/sites/ceae/files/attached-files/Lequesne%20CV%202024.01.pdf#page=11"),
    Paper("Conditioning and variability in record selection", "L337", "Baker J.W.", "2011",
          "Conditional Mean Spectrum: Tool for Ground-Motion Selection",
          "Journal of Structural Engineering 137(3), 322–331", "Fig. 6 p. 325, Fig. 8 p. 327, Figs. 9–10 pp. 328–329", "10.1061/(ASCE)ST.1943-541X.0000215"),
    Paper("Sensitivity of damping forces to softening and stiffness assumptions", "L280", "Hall J.F.", "2006",
          "Problems encountered from the use (or misuse) of Rayleigh damping",
          "Earthquake Engineering & Structural Dynamics 35(5), 525–545", "Figs. 3–6 pp. 532–534, Figs. 11–12 pp. 542–543", "10.1002/eqe.541"),
    Paper("Restraint, diagonal buckling and beam strength", "L259", "Poudel A., Ameen S., Lequesne R.D., Lepage A.", "2021",
          "Diagonally Reinforced Concrete Coupling Beams: Effects of Axial Restraint",
          "ACI Structural Journal 118(6), 293–304", "Table 1 p. 294, Tables 4–5 p. 300, conclusions p. 302", "10.14359/51732991"),
    Paper("Stud forces at a buckling half-wave", "L338", "Qi Y., Gu Q., Sun G., Zhao B., Wang H.", "2019",
          "Tensile Force and Bending Moment Demands on Headed Stud for the Design of Composite Steel Plate Shear Wall",
          "Advanced Steel Construction 15(4), 338–348", "Eqs. (3), (5), (7), (11) and Tables 2–3 pp. 339–347", "10.18057/IJASC.2019.15.4.5"),
    Paper("Force transfer through a flexible support in series with a damper", "L339", "Londoño J.M., Wagg D.J., Neild S.A.", "2014",
          "Supporting brace sizing in structures with added linear viscous fluid dampers: A filter design solution",
          "Earthquake Engineering & Structural Dynamics 43(13), 1999–2013", "Fig. 1 p. 2001, Eqs. (7)–(8) p. 2003, Tables II–III pp. 2009–2010", "10.1002/eqe.2433"),
)

_BY_KEY = {p.key: p for p in PAPERS}


def paper(key):
    """The paper with this index number. [REF docs/source/components/validation/report_sources.py.md]"""
    return _BY_KEY[key]


def markdown():
    """Both lists as Markdown tables, for the guide. [REF docs/source/components/validation/report_sources.py.md]"""
    lines = ["| Used for | Clause | Printed page | Title | Table, figure or equation |", "|---|---|---|---|---|"]
    lines += [f"| {c.use} | {c.label} | {c.page} | {c.title} | {c.item or '–'} |" for c in CLAUSES]
    lines += ["", "| Index | Used for | Authors and year | Title | Published in | Part used | Link |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {p.key} | {p.use} | {p.authors} ({p.year}) | {p.title} | {p.published} | {p.where} | <{p.link}> |" for p in PAPERS]
    return "\n".join(lines)


if __name__ == "__main__":
    print(markdown())
