"""Shared Annex A reinforced-concrete review. [REF docs/source/components/ui/nbc105_annex_a.py.md]"""
from __future__ import annotations

from components.ui.nbc105_reference import calculate_annex, open_annex_review


TITLE = "NBC 105:2025 Annex A · Reinforced concrete detailing"
ACTION = "NBC105_ANNEX_A_RC_DETAILING"
STUDIO_DESCRIPTION = "Review reinforced-concrete materials, column confinement, walls and coupling beams."

# The dispatcher remains the authority for arguments and numerical rules.
_CHECKS = {
    "rc_material_review": ("A.2 · Material grades and test strengths", 58,
                           "Use the declared grades and the actual steel strengths from a mill or test certificate."),
    "rc_column_confinement_requirement": ("A.4.2–4.3 · Rectangular column confinement", 68,
                                          "Use clear cover to the outside of the hoops. The area check uses a 300 mm link dimension."),
    "rc_wall_detailing_screen": ("A.5.1 · Special wall detailing", 76,
                                "Use the largest longitudinal bar and the larger bar spacing across both directions. Ratios are fractions."),
    "rc_wall_shear_design": ("A.5.2 · Wall shear reinforcement", 77,
                            "Enter factored shear magnitude. For a rectangular wall, the code permits effective depth of 0.8 times wall length."),
    "rc_wall_boundary_element_requirement": ("A.5.3 · Wall boundary elements", 78,
                                             "Use extreme compression from the gross-section linear elastic gravity-plus-earthquake result."),
    "coupling_beam_diagonal_required": ("A.5.5.2(a) · Coupling beam diagonal trigger", 78,
                                      "Use earthquake-induced coupling-beam shear stress and overall beam depth."),
    "coupling_beam_diagonal_area": ("A.5.5.2(b) · Coupling beam diagonal steel", 79,
                                  "Use after the diagonal reinforcement decision. Enter the independently calculated tension development length."),
    "rc_wall_opening_rebar_review": ("A.5.6 · Reinforcement around wall openings", 79,
                                   "Enter the lesser additional area on the two opposite sides in each direction."),
    "rc_wall_construction_joint": ("A.5.7 · Horizontal construction joints", 80,
                                  "Enter factored axial force with compression positive. Crossing vertical bars are required."),
}
_REFERENCES = (
    ("A.1 · Scope and definitions", "frames walls infill", "Applies to reinforced-concrete members of the listed seismic-force-resisting systems. Terms, symbols and units follow on printed pages 53–57.", 53),
    ("A.2 · Materials", "concrete yield proof strength elongation", _CHECKS["rc_material_review"][2], 58),
    ("A.3 · Plastic hinge locations", "beam column wall capacity design", "Review the expected yielding locations at beam ends, permitted column locations and wall bases. Gravity may cause unidirectional beam hinges away from the face.", 59),
    ("A.4.1 · Beams", "width depth bending shear stirrup", "Verify beam applicability, dimensions, face steel, anchorage and capacity-based shear on the project member drawings and load results.", 60),
    ("A.4.2 · Columns", "bar sizing transverse reinforcement", "Review column dimensions and capacity-based shear together with longitudinal bar and hoop detailing.", 64),
    ("A.4.3 · Special confining reinforcement", "confinement hoops circular rectangular", "The calculator checks selected rectangular-link minima. Review circular hoops, footing extensions and zones that require full-height confinement separately.", 67),
    ("A.4.4 · Beam-column joints", "joint shear strength development length strong column", "Check joint shear and transverse reinforcement, bar anchorage and development, and column-to-beam flexural capacity ratios.", 70),
    ("A.4.5 · Splicing of bars", "wet splice lap coupler welding", "Check splice locations and detailing at the actual member sections and critical yielding zones.", 74),
    ("A.5.1 · Special structural walls", "wall thickness curtains ratios bar spacing", _CHECKS["rc_wall_detailing_screen"][2], 76),
    ("A.5.2 · Wall shear", "factored shell pier", _CHECKS["rc_wall_shear_design"][2], 77),
    ("A.5.3 · Boundary elements", "extreme fiber gross section", "Check the gross-section stress triggers and the separate axial capacity and special confinement of the boundary elements.", 78),
    ("A.5.4 · Wall axial force and bending", "strain compatibility interaction", "Evaluate combined factored axial force and bending using project reinforcement, strain compatibility and section equilibrium.", 78),
    ("A.5.5 · Coupling beams", "diagonal steel confinement anchorage", "Check the trigger and required area per diagonal. Verify special confining reinforcement and anchorage in adjacent walls.", 78),
    ("A.5.6 · Wall openings", "critical shear interrupted steel", "Verify critical horizontal shear planes through openings and reinforcement on every edge, including development and storey extension.", 79),
    ("A.5.5 · Figure 5-1 spacing", "stirrup 100 350", "The text specifies 100 mm for special confinement. Figure 5-1 labels 350 mm perpendicular to the diagonal bars. The calculation reports the text limit. Reconcile the drawing note with the reviewer.", 80),
    ("A.5.7 · Construction joints", "crossing reinforcement axial compression", _CHECKS["rc_wall_construction_joint"][2], 80),
    ("A.5.8–5.9 · Wall anchorage and splices", "horizontal reinforcement boundary", "Verify anchorage into the wall edges or confined boundary and check splices under A.4.5.", 80),
)

_DECISIONS = {"": None, "Yes": True, "No": False}
_BOOLEAN_FIELDS = {
    "deformed_tmt", "coupled", "rectangular", "boundary_below", "vertical_bars_full_storey",
    "horizontal_bars_development_length", "critical_opening_plane_shear_checked",
}
_INTEGERS = {"reinforcement_curtains", "longitudinal_bar_count"}
_LABELS = {
    "actual_yield_or_proof_mpa": "Actual yield or 0.2% proof strength (MPa)",
    "actual_ultimate_mpa": "Actual ultimate strength (MPa)",
    "boundary_below": "Boundary element at level below",
    "coupled": "Building with coupled walls",
    "deformed_tmt": "Deformed and thermo-mechanically treated",
    "fck_mpa": "Characteristic concrete cube strength (MPa)",
    "fy_mpa": "Reinforcement yield strength (MPa)",
    "fy_hoop_mpa": "Hoop 0.2% proof strength (MPa)",
}


_CHOICES = {key: _DECISIONS for key in _BOOLEAN_FIELDS}
_REQUIRED_EVIDENCE = {"boundary_below"}


def calculate(operation, fields, evidence=""):
    """Evaluate a shared Annex A review. [REF docs/source/components/ui/nbc105_annex_a.py.md]"""
    result = calculate_annex("A", _CHECKS, _CHOICES, _LABELS, _INTEGERS, _REQUIRED_EVIDENCE,
                             operation, fields, evidence)
    if operation == "coupling_beam_diagonal_required":
        result["result"] = {"diagonal_reinforcement_required": result["result"]}
    return result


def launch(parent=None):
    """Open the same Annex A review in all three interfaces. [REF docs/source/components/ui/nbc105_annex_a.py.md]"""
    return open_annex_review(parent, annex="A", title=TITLE, checks=_CHECKS, references=_REFERENCES,
                             choices=_CHOICES, labels=_LABELS, required_overrides=_REQUIRED_EVIDENCE,
                             evaluate=calculate)


if __name__ == "__main__":
    launch().mainloop()
