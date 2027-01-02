"""Clause, printed page, title, authors and DOI of every member check in the nonlinear runs.

    python -m components.validation.check_sources

The checks are those of ``record_demands.CHECKS``, and the three that are added after a run: columns in both directions, beam-column joints and axial force.
Pages of NBC 105:2025 and the DOI of a paper come from ``report_sources``, so they stand in one place only. The form, Excel, Word and the guide read this list.
[REF docs/source/components/validation/check_sources.py.md] [REF LITERATURE/SOURCE_LOCATORS.csv]
"""
from __future__ import annotations

from typing import NamedTuple

from components.nbc105.constants import NBC105_2025_SOURCE
from components.validation import report_sources

NBC, ACI, ASCE, AISC341, AISC342, AISC360 = "NBC", "L342", "L347", "L344", "L345", "L346"
IS456, IS13920, IS1786, FEMA356 = "L069", "L078", "L077", "L353"
TBI, SHEGAY, MANDER, NAISH, ASHWIN = "L046", "L073", "L031", "L112", "L323"
# Title, who wrote it, year and link of the standards. Index numbers are those of LITERATURE/MASTER_LITERATURE_INDEX.csv.
STANDARDS = {
    NBC: ("NBC 105:2025 Seismic Design of Buildings in Nepal (Second Revision)", "Department of Urban Development and Building Construction, Government of Nepal", "2025", NBC105_2025_SOURCE),
    ACI: ("ACI CODE-318-25 Building Code for Structural Concrete—Code Requirements and Commentary", "American Concrete Institute", "2025", ""),
    ASCE: ("ASCE/SEI 7-22 Minimum Design Loads and Associated Criteria for Buildings and Other Structures", "American Society of Civil Engineers", "2022", "https://doi.org/10.1061/9780784415788"),
    AISC341: ("ANSI/AISC 341-22 Seismic Provisions for Structural Steel Buildings", "American Institute of Steel Construction", "2022", ""),
    AISC342: ("ANSI/AISC 342-22 Seismic Provisions for Evaluation and Retrofit of Existing Structural Steel Buildings", "American Institute of Steel Construction", "2022", ""),
    AISC360: ("ANSI/AISC 360-22 Specification for Structural Steel Buildings", "American Institute of Steel Construction", "2022", ""),
    IS456: ("IS 456:2000 Plain and Reinforced Concrete - Code of Practice", "Bureau of Indian Standards", "2000", ""),
    IS13920: ("IS 13920:2016 Ductile Design and Detailing of Reinforced Concrete Structures Subjected to Seismic Forces - Code of Practice, with Amendment No. 2", "Bureau of Indian Standards", "2016, 2020", ""),
    IS1786: ("IS 1786:2008 High Strength Deformed Steel Bars and Wires for Concrete Reinforcement — Specification", "Bureau of Indian Standards", "2008", ""),
    FEMA356: ("FEMA 356 Prestandard and Commentary for the Seismic Rehabilitation of Buildings", "American Society of Civil Engineers for the Federal Emergency Management Agency", "2000", ""),
}


class Source(NamedTuple):
    """Where the limit of one check stands, what the limit is, and the documents. [REF docs/source/components/validation/check_sources.py.md]"""

    short: str
    limit: str
    documents: tuple


def _nbc(clause):
    """A clause with its page. The main code and Annex A both have a clause 5.2, so the part is always named."""
    return report_sources.nbc(clause).replace("NBC 105:2025 §", "NBC 105:2025 main code §")


DEFORMATION = "NBC 105:2025 main code §9.3.3.2, p. 48"
WALL_RULE = "ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190"
PLATE_RULE = "ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126"
_CORE = Source("Shegay et al. 2019, Table 1; " + DEFORMATION,
               "Strain at which the first hoop breaks, 0.004 + 0.6 ρ fyh εsu / f'cc, with the confined strength f'cc of Mander et al. and εsu = 0.06 as a project value.", (SHEGAY, MANDER, NBC))
_HOOPS = "The hoops alone at their real yield strength, without safety factors. "
_DESIGN = "Design shear strength of concrete and hoops. It belongs to gravity, ESM and MRSM and stands here for comparison."
_WALL = ("Project screen on total shear with a 1.3 demand factor. For the stiffened plate use 0.90 × 0.6 Fy Asp. "
         "The RC alternative uses 0.75 × 0.9 of expected strength. No sum. Verify H6 detailing and ASCE suite combinations separately.")
_BARE = "The same rule for the concrete alone, as if the wall had no steel plate. It shows why the plate is there."
_SOLID = _nbc("A 5.2")
SOURCES = {
    "drift": Source(_nbc("5.5.3"), "2.5 % of the storey height at ULS.", (NBC,)),
    "column_core": _CORE, "beam_core": _CORE, "wall_core": _CORE,
    "both_axes_use": Source("NBC 105:2025 Annex A §4.2, pp. 64–67; ACI 318-25 §A.11.3.2, p. 630", "Axial force with bending in both directions against the strength of the column with its confined core and real steel strength.", (NBC, ACI, MANDER)),
    "axial_use": Source("ACI 318-25 §22.4.2, p. 440", "Sampled compression / (0.80 P0). P0 uses unconfined cylinder strength on concrete and installed steel at fy. Confined core strain and biaxial interaction are separate.", (ACI,)),
    "column_axial": Source("IS 13920:2016 §7.1, p. 7, Amendment No. 2", "0.40 fck Ag for factored design forces. Verify those combinations separately. The nonlinear review also checks axial capacity, confined core strain and biaxial interaction.", (IS13920,)),
    "column_shear": Source("IS 456:2000 §40, pp. 72–73", _DESIGN, (IS456,)),
    "column_shear_expected": Source("ACI 318-25 §A.11.3.2, p. 630, and §18.7.6.2.1, p. 340", _HOOPS + "The concrete does not count.", (ACI,)),
    "beam_shear": Source("IS 456:2000 §40, pp. 72–73", _DESIGN, (IS456,)),
    "beam_shear_torsion": Source("IS 456:2000 §41.3.1, p. 75; ACI 318-25 §22.7.3.2, p. 462", "Equivalent shear V + 1.6 T / b against the design shear strength. The torsion counts up to the cracking torque.", (IS456, ACI)),
    "beam_shear_expected": Source("ACI 318-25 §A.11.3.2, p. 630, and §18.6.5.2, p. 333", _HOOPS + "The concrete of a yielding end does not count.", (ACI,)),
    "joint_shear": Source("NBC 105:2025 Annex A §4.4.1, pp. 70–72", "Shear in the middle of the joint against its concrete and its hoops, at every saved step.", (NBC,)),
    "wall_shear_bars": Source("IS 1786:2008 Table 3; " + DEFORMATION, "Yield strain of the horizontal bars, 550 / 200,000 = 0.00275.", (IS1786, NBC)),
    "wall_shear_struts": Source("IS 456:2000 §38.1(b), p. 69; " + DEFORMATION, "0.0035, the largest concrete strain of the code.", (IS456, NBC)),
    "wall_shear_angle": Source("FEMA 356 Table 6-19, p. 6-52; " + DEFORMATION, "0.60 % for life safety.", (FEMA356, NBC)),
    "wall_shear_strength": Source(PLATE_RULE, "These plated planes use nominal 0.6 Fy times the summed plate area. The separate full-pier and storey screens apply reduction and amplification.", (AISC341,)),
    "wall_shear_storey": Source(f"{WALL_RULE}; {PLATE_RULE}", _WALL, (ACI, ASCE, AISC341)),
    "wall_shear_pier": Source(f"{WALL_RULE}; {PLATE_RULE}", _WALL, (ACI, ASCE, AISC341)),
    "wall_shear_storey_concrete": Source(WALL_RULE, _BARE, (ACI, ASCE)),
    "wall_shear_pier_concrete": Source(WALL_RULE, _BARE, (ACI, ASCE)),
    "wall_aci_concrete": Source("ACI 318-25 §A.11.3.2.1(c), p. 630", "0.005. Below it the shear strength of the rule holds.", (ACI,)),
    "wall_aci_bars": Source("ACI 318-25 §A.11.3.2.1(d), p. 630", "0.01. Below it the shear strength of the rule holds.", (ACI,)),
    "wall_concrete_share": Source("ACI 318-25 §A.11.3.2.1.1, p. 630", "Expected strength 1.5 (2 √f'ce + ρ fy) for the shear that the steel plate does not carry at the same moment.", (ACI,)),
    "wall_shear": Source(_SOLID, "0.62 √fck of a solid concrete wall that takes the whole shear. The rule belongs to ULS design, and the steel plate carries this shear in our walls.", (NBC,)),
    "wall_bars": Source(_SOLID, "Least horizontal steel of the wall. Piers with a steel plate need the minimum only.", (NBC,)),
    "wall_bars_concrete": Source(_SOLID, "Horizontal steel of a solid concrete wall without a plate.", (NBC,)),
    "plate_shear": Source(PLATE_RULE, "0.9 × 0.6 Fy of the plate area.", (AISC341,)),
    "plate_strain": Source("ACI 318-25 §A.11.3.2.1(c)–(d), p. 630", "0.005 in compression and 0.01 in tension, the limits of the wall around the plate.", (ACI,)),
    "plate_use": Source("ANSI/AISC 341-22 Table A3.2, p. 9.1-6", "The project uses 1.1 Fy as an expected-strength sensitivity. Review concurrent interaction, restraint and anchorage independently of strain.", (AISC341,)),
    "coupling_shear": Source("NBC 105:2025 Annex A §5.5(2), Eq. 5.5.2(b), p. 79", "Strength of the diagonal bars, 2 Asd fy sin α, without the 0.87 of the design. A yielded beam stays at 1, and its rotation decides.", (NBC,)),
    "coupling_turn": Source("Naish et al. 2013, Table 5, p. 1074", "Rotation at which the strength starts to fall in tests of diagonally reinforced coupling beams.", (NAISH,)),
    "brace_shortening": Source("ANSI/AISC 342-22 Table C3.4, p. 38; " + DEFORMATION, "Shortening after buckling for life safety.", (AISC342, NBC)),
    "brace_extension": Source("ANSI/AISC 342-22 Table C3.4, p. 39; " + DEFORMATION, "Extension after yield for life safety.", (AISC342, NBC)),
    "brace_fracture": Source("Ashwin Kumar and Sahoo 2018, Eqs. 2–3, p. 359", "Expected way to fracture of hollow tubes. Our braces are shorter than the tested ones, so it only informs.", (ASHWIN,)),
    "brace_tension": Source("ANSI/AISC 360-22 §D2(a), Eq. D2-1, p. 16.1-32", "Yield strength Fy Ag without a safety factor. Above 1 the brace yields, and then its extension decides.", (AISC360,)),
    "brace_compression": Source("ANSI/AISC 360-22 §E3, Eq. E3-1, pp. 16.1-40–41", "Buckling strength without a safety factor. Above 1 the brace buckles, and then its shortening decides.", (AISC360,)),
    "damper_force": Source("Project rating 3,000 kN; margin after ASCE/SEI 7-22 §18.2.4.6, p. 207", "Peak force × 1.15 × 1.3^α is a project screen. Check redundancy, MCER speed and §18.6 qualification separately. The rating is a project value until a maker confirms it.", (ASCE,)),
    "damper_stroke": Source("Project rating ±125 mm; margin after ASCE/SEI 7-22 §18.2.4.6, p. 207", "1.3 × terminal travel + 10 mm is a project proxy. Verify piston travel, redundancy and MCER demand. The rating is a project value until a maker confirms it.", (ASCE,)),
}


# Project comparison links. A maximum in the same run can govern at a different location.
# This lookup does not replace family coverage, design combinations or force transfer checks.
_WALL_CHECKS = "wall_shear_pier", "wall_shear_storey"
DECIDED_BY = {
    "column_axial": ("axial_use", "column_core"),
    "column_shear": ("column_shear_expected",),
    "beam_shear": ("beam_shear_expected",),
    "beam_shear_torsion": ("beam_shear_expected",),
    "wall_shear": _WALL_CHECKS,
    "wall_shear_storey_concrete": ("wall_shear_storey",),
    "wall_shear_pier_concrete": ("wall_shear_pier",),
    "wall_bars_concrete": _WALL_CHECKS,
    "plate_use": ("plate_strain", "plate_shear"),
    "coupling_shear": ("coupling_turn",),
    "brace_tension": ("brace_extension",),
    "brace_compression": ("brace_shortening",),
    "brace_fracture": ("brace_shortening", "brace_extension"),
}


class Reading(NamedTuple):
    """One comparison of the member review that can pass 1 without a failed member. [REF docs/source/components/validation/check_sources.py.md]"""

    name: str
    compares: str
    clause: str
    decides: tuple
    why: str


# The comparisons of the member review that stood above 1 on 2 January 2027. Values stand in docs/validation/20270102_PAIR_BARS/Tables/Readings.csv.
READINGS = (
    Reading("Shear in the net concrete of a wall", "The shear that the concrete beside the plate takes, over 0.62 √fck of its net area with 0.8 of the length.",
            "NBC 105:2025 Annex A §5.2, pp. 76–77. AISC 341-22 §§H6.5b–c and H6.6. ASCE 7-22 §16.4.2.1", (*_WALL_CHECKS, "wall_concrete_share"),
            "Net RC stress is a separate comparison. The project checks 1.3 times full shear against the plate alone. "
            "H6-1 requires verified stiffening. Confirm boundary members, anchors and both ASCE suite combinations."),
    Reading("Steel plate alone, N, M and V", "Axial force, bending and shear of the plate without the wall around it, over its first yield at 1.1 Fy.",
            "ANSI/AISC 341-22 Commentary §H6.3a, p. 9.1-399, and Table A3.2, p. 9.1-6", ("plate_strain", "plate_shear"),
            "Strain is the project deformation screen. Verify simultaneous interaction, buckling, anchors and the separate full shear check."),
    Reading("Whole wall section at 345 MPa", "Axial force and bending of the whole pier over its strength, with the plate at the yield strength of the model.",
            "ACI 318-25 §A.7.2.2(d), p. 624", ("plate_strain", "wall_core", "wall_aci_concrete", "wall_aci_bars"),
            "N and M use a section comparison. Review strains, concurrent shear and transfer. Additional bars require new analysis."),
    Reading("Coupling beam, shear with pull", "Shear and axial pull at one moment over the strength of the diagonals in tension.",
            "ACI 318-25 §A.7.2.2(b) and (e), p. 624, and §R18.10.7, p. 364", ("coupling_turn",),
            "Hinge rotation measures deformation. Axial transfer, diagonal development, compression and cyclic degradation require separate evidence."),
    Reading("Concrete cover of a beam", "Compression strain outside the stirrups over the strain at which the model drops the cover.",
            "ACI 318-25 §A.7.2.2(a), p. 624; " + DEFORMATION, ("beam_core",),
            "Bending of a beam is judged by deformation. The cover can spall, and the confined core inside the stirrups must stay below its own limit."),
)


# What each check of a finished run compares, in one plain sentence. The exact limit and its clause stand in SOURCES.
_HOOP = "{} is compared with the strain at which the first {} would break."
_PIER = "1.3 times the shear of {} is compared with the reduced strength of the steel plate or of the concrete. Both are never added."
MEANING = {
    "beam_core": "Beam corner-bar compression divided by the core strain limit. See Native strains for concrete.",
    "beam_shear_expected": "Shear and twist together are compared with what the stirrups carry at their real strength. The concrete of a yielding end is not counted.",
    "column_core": "Column corner-bar compression divided by the core strain limit. See Native strains for concrete.",
    "both_axes_use": "Axial force with bending in X and Y together is compared with the strength of the column, with confined concrete and the real strength of the bars.",
    "axial_use": "Compression is compared with 0.80 P0 using plain cylinder strength and the installed bars. Confinement enters the core strain and biaxial checks.",
    "column_shear_expected": "The resultant combines local shear component envelopes, possibly at different times, against the hoop capacity.",
    "joint_shear": "The shear where beam and column cross is compared with the strength of the joint concrete and its hoops.",
    "wall_core": "Combined concrete index including web panels. Verify confined boundaries and unconfined webs separately.",
    "wall_aci_concrete": "The vertical strain of the wall concrete is compared with 0.005. Up to there the shear strength of the wall holds.",
    "wall_aci_bars": "The vertical strain of the wall bars is compared with 0.01. Up to there the shear strength of the wall holds.",
    "wall_shear_pier": _PIER.format("one pier"),
    "wall_concrete_share": "The steel plate carries most of the shear. What is left for the concrete of the wall is compared with its expected shear strength.",
    "wall_shear_storey": _PIER.format("all walls of one direction in a storey"),
    "wall_shear_strength": "The plated wall plane uses the nominal strength of its steel plates.",
    "wall_shear_struts": "The sloping compression in the wall concrete is compared with a strain of 0.0035.",
    "wall_shear_bars": "The strain of the horizontal wall bars is compared with the strain at which they start to yield.",
    "wall_shear_angle": "The sideways distortion of a pier is compared with 0.60 %.",
    "wall_bars": "The least horizontal steel that the wall needs is compared with the steel in place.",
    "plate_strain": "The vertical strain of the steel plate is compared with the limits of the wall around it.",
    "plate_shear": "The shear of the steel plate is compared with its shear strength, reduced by a safety factor.",
    "coupling_turn": "The rotation of the coupling beam is compared with the rotation at which tested beams start to lose strength.",
    "drift": "The sideways movement between two floors is compared with 2.5 % of the storey height.",
    "brace_shortening": "The shortening of the brace is compared with the life safety limit after buckling.",
    "brace_extension": "The extension of the brace is compared with the life safety limit after yielding.",
    "damper_force": "The damper force of the earthquake, raised for 30 % more speed and a 15 % project margin, is compared with the assumed 3,000 kN rating.",
    "damper_stroke": "1.3 times the movement of the damper and 10 mm more are compared with the assumed 125 mm each way.",
}


def document(key):
    """Title, authors, year and link of one document. [REF docs/source/components/validation/check_sources.py.md]"""
    if key in STANDARDS:
        return STANDARDS[key]
    paper = report_sources.paper(key)
    return paper.title, paper.authors, paper.year, paper.link


def short(key):
    """The clause with its printed page, for one table cell. [REF docs/source/components/validation/check_sources.py.md]"""
    return SOURCES[key].short


def documents(key):
    """Title, authors, year and link of all documents of one check, in one text. [REF docs/source/components/validation/check_sources.py.md]"""
    return "; ".join(f"{title}, {who} ({year})" + (f", {link}" if link else "") for title, who, year, link in map(document, SOURCES[key].documents))


def meaning(key):
    """What the check compares, in one plain sentence. Empty for a check that is no result of a run. [REF docs/source/components/validation/check_sources.py.md]"""
    return MEANING.get(key, "")


def text(key):
    """Plain sentence, clause, limit and documents, for the line below a table. [REF docs/source/components/validation/check_sources.py.md]"""
    plain = meaning(key)
    return (plain + "\n" if plain else "") + f"{short(key)}. {SOURCES[key].limit}\n{documents(key)}"


def rows():
    """One line per check, for Excel, Word and the guide. [REF docs/source/components/validation/check_sources.py.md]"""
    from components.nonlinear_time_history import record_demands
    from components.ui import size_results, trial_t3_reports

    added = {k: v[:2] for k, v in trial_t3_reports._MEASURED.items()}
    added["axial_use"] = "Columns", size_results.PLAIN["axial_use"]
    out = []
    for key, source in SOURCES.items():
        spec = record_demands.CHECKS.get(key)
        member, check = (spec.member, spec.title) if spec else added[key]
        out.append(dict(key=key, member=member, check=check, role="Comparison" if spec and spec.side else "Decides", source=source.short, limit=source.limit, documents=documents(key)))
    return out


def used():
    """Title, authors, year and link of every document, each one once. [REF docs/source/components/validation/check_sources.py.md]"""
    return [(t, w, y, u or "Private copy, not in the repository") for t, w, y, u in map(document, dict.fromkeys(d for s in SOURCES.values() for d in s.documents))]


def markdown():
    """The list as a Markdown table, for the guide. [REF docs/source/components/validation/check_sources.py.md]"""
    lines = ["| Member | Check | Role | Clause and page | Limit |", "|---|---|---|---|---|"]
    lines += [f"| {r['member']} | {r['check']} | {r['role']} | {r['source']} | {r['limit']} |" for r in rows()]
    lines += ["", "| Document | Authors or publisher | Year | Link |", "|---|---|---|---|"]
    lines += [f"| {t} | {w} | {y} | {'<' + u + '>' if u.startswith('http') else u} |" for t, w, y, u in used()]
    return "\n".join(lines)


if __name__ == "__main__":
    print(markdown())
