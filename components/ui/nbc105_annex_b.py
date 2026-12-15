"""Shared Annex B structural-steel detailing review. [REF docs/source/components/ui/nbc105_annex_b.py.md]"""
from __future__ import annotations

from components.ui.nbc105_reference import calculate_annex, open_annex_review


TITLE = "NBC 105:2025 Annex B · Steel detailing"
ACTION = "NBC105_ANNEX_B_STEEL_DETAILING"
STUDIO_DESCRIPTION = "Review seismic steel materials, connections, brace slenderness and eccentric I-link rotation."

_CHECKS = {
    "seismic_steel_material_review": ("B.2 · Grade and expected yield strength", 86,
        "Use section class and material evidence for the same seismic steel member. For an equivalent grade, enter its test values."),
    "connection_overstrength_review": ("B.3.1 · Bolted or fillet-weld overstrength", 87,
        "Enter connection and connected-member plastic resistance in the same units for one force component."),
    "concentric_brace_slenderness": ("B.6.1.1 · Ordinary concentric brace slenderness", 93,
        "Use governing effective length and radius of gyration for the ordinary concentric brace."),
    "seismic_link_rotation_review": ("B.7.1.4 · Eccentric seismic I-link rotation", 97,
        "Verify the link is an eccentric-brace I-section and enter the applicable capacities after any axial reduction."),
}
_REFERENCES = (
    ("B.1 · General scope, definitions and units", "steel seismic members", "Identify the steel seismic-force-resisting system and the components intended to deform inelastically.", 81),
    ("B.2 · Material grades and expected strength", "test elongation toughness", "Review material grades, test evidence, expected yield and the plastic or compact section requirement.", 86),
    ("B.3.1 · Bolted and welded connections", "overstrength plastic resistance", _CHECKS["connection_overstrength_review"][2], 87),
    ("B.3.2 · Column splices", "splice middle half partial penetration", "Review splice location, web plates on both sides and resistance of any partial-joint penetration splice.", 87),
    ("B.3.3 · Column bases", "axial shear pinned ductile limit state", "Confirm whether the base is pinned or moment-resisting and check the applicable axial, shear and flexural resistances.", 88),
    ("B.4 · Plastic hinge locations", "yielding frame brace link", "Review the governing hinge locations for moment, concentrically braced and eccentrically braced systems.", 89),
    ("B.5.1–5.2 · Moment-frame beams and columns", "buckling axial interaction", "Check member stability and applicable capacity-design load effects using the reviewed moment-frame model.", 90),
    ("B.5.3–5.4 · Joint panel and moment capacity", "panel zone continuity plates strong column", "Verify connection, panel-zone, continuity-plate and column-to-beam moment capacity requirements.", 91),
    ("B.6.1 · Concentric brace layout and members", "x v inverted v slenderness k", "Verify brace layout, slenderness and connections, including built-up member stitches where applicable.", 93),
    ("B.6.2 · Members adjacent to concentric braces", "capacity load combinations", "Check adjacent beam and column effects from the prescribed capacity-based combinations.", 94),
    ("B.7.1.1 · Seismic link section and resistance", "i section axial reduction", "Identify the eccentric-brace I-link and evaluate axial, shear and moment resistance and the axial-load-dependent limits.", 95),
    ("B.7.1.2–7.1.4 · Link types and rotation", "short intermediate long horizontal vertical", "Classify the link using its orientation and applicable plastic moment and shear capacities, then compare its rotation.", 96),
    ("B.7.1.5 · Link web stiffeners", "web stiffeners brace ends", "Review full-depth and intermediate stiffener dimensions, spacing and weld resistance.", 98),
    ("B.7.2–7.3 · Adjacent members and link connections", "diagonals connection overstrength", "Verify the members outside the link and its connections under the capacity-based design actions.", 99),
)
_BOOL = {"Yes": True, "No": False}
_CHOICES = {
    "compact_or_plastic": _BOOL,
    "inelastic_action": _BOOL,
    "bolts_and_welds_share_force": _BOOL,
    "brace_type": {"X": "X", "V": "V", "Inverted V": "Inverted V", "K": "K"},
    "orientation": {"Horizontal": "horizontal", "Vertical": "vertical"},
    "section_type": {"Verified eccentric-brace I-link": "I", "Other or unverified": "OTHER"},
}
_LABELS = {
    "compact_or_plastic": "Verified plastic or compact section",
    "fy_mpa": "Specified yield strength (MPa)",
    "E_mpa": "Young’s modulus (MPa)",
    "charpy_at_0c_j": "Charpy V-notch impact at 0 °C (J)",
    "gamma_ov": "Material overstrength factor",
    "bolts_and_welds_share_force": "Bolts and welds share this force component",
    "mp_kNm": "Applicable plastic moment (kN·m)",
    "vp_kN": "Applicable plastic shear (kN)",
    "alpha": "Smaller / larger end moment for vertical link",
    "rotation_rad": "Signed link rotation demand (rad)",
}


def calculate(operation, fields, evidence=""):
    """Evaluate a shared Annex B review. [REF docs/source/components/ui/nbc105_annex_b.py.md]"""
    return calculate_annex("B", _CHECKS, _CHOICES, _LABELS, (), (), operation, fields, evidence)


def launch(parent=None):
    """Open Annex B in any desktop route. [REF docs/source/components/ui/nbc105_annex_b.py.md]"""
    return open_annex_review(parent, annex="B", title=TITLE, checks=_CHECKS, references=_REFERENCES,
                             choices=_CHOICES, labels=_LABELS, required_overrides=(), evaluate=calculate)


if __name__ == "__main__":
    launch().mainloop()
