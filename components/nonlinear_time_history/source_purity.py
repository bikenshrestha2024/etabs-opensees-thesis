"""Per-component literature source ledger and single-source gate for NLTHA material assignment.

[REF L006 Kolozvari, Orakcal and Wallace 2015, PEER 2015/12 Appendix B.3]
[REF L094 Kolozvari et al. 2019 doi:10.1007/s10518-019-00658-5]
[REF L068 EN 1992-1-1:2023]
[REF L031 Mander, Priestley and Park 1988]
[REF L074 Scott, Park and Priestley 1982]
[REF components/sections/verified_source_values.py]

A modelling component (wall panel, frame concrete and rebar, brace, damper) must take
its parameters from ONE source. ``assess`` lists, for the options a run selected, which
source supplies each component and whether any component draws on more than one source
(``mixed``). Different components may use different papers; the ledger names each.
``enforce`` raises when OPENSEES_REQUIRE_SINGLE_SOURCE=1 and a component is mixed.
The ledger reads choices only; it changes no value.
"""
from __future__ import annotations

import os

from components.sections import verified_source_values as _vsv
from components.sections.mapping_audit import ENV_REQUIRE_SINGLE_SOURCE as ENV_REQUIRE
from components.sections.column_confinement_option import (
    CORE_MODEL_CONCRETE01, CORE_MODEL_CONCRETE04, MODE_CONSISTENT, MODE_LITERATURE,
    MODE_UNCONFINED, MODE_UNCONFINED_CONSISTENT,
)

PEER = "L006 PEER 2015/12 Appendix B.3 (RW-A15-P10-S78)"
OPENSEES_DOC = "L093 OpenSees SteelMPF documented transition"
OPENSEES_PRIMER = "OpenSees primer Example 3.1 (Concrete01)"
NOMINAL = "NOMINAL_ASSUMPTION (M30/Fe500, not a paper)"
EN2023 = "L068 EN 1992-1-1:2023 (grade driver)"
MANDER = "L031 Mander et al. 1988 (confined core)"
DESIGNED = "CALCULATED_DESIGN NBC 105:2025 Annex A (export concrete grade, Fe500, designed steel ratios)"
SCOTT = "L074 Scott et al. 1982 (core peak strain or Concrete01 residual)"
USER = "USER_OVERRIDE (not a paper)"
NONE = "NOT_IN_SOURCE (separate cited device card required)"


def _unique(items):
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def wall_card_vs_kolozvari2019() -> dict:
    """Pairs (PEER 2015/12 B.3 card value, Kolozvari 2019 value) of the FSAM and SteelMPF numbers that differ or agree between the two sources, from the register.

    [REF L094 Kolozvari et al. 2019 Sections 5.2.1 and 5.2.3; L006 PEER 2015/12 Appendix B.3] The papers disagree on the FSAM shear-friction coefficient
    (0.8 against 1.0 for slender walls) and on SteelMPF a2 (0.0015 against 0.15 for this specimen), flagged DIFFERS_DOCUMENTED in the register builder; the
    dowel coefficient alpha agrees (0.01). Reading only: the wall card stays the PEER one and nothing is mixed.
    """
    v = _vsv.value
    return {"fsam_nu_or_eta": (v("peer_b3.fsam.nu"), v("kolozvari2019.fsam.eta_slender")),
            "fsam_alpha": (v("peer_b3.fsam.alfadow"), v("kolozvari2019.fsam.alpha_slender")),
            "steelmpf_a2": (v("peer_b3.steel.A2"), v("kolozvari2019.steel.a2_default"))}


BRACE_OPTION_SOURCES = {
    "URIZ_MAHIN_PEER_2008_08": "L053 Uriz & Mahin 2008 PEER 2008/08 (with L089), components/sections/steel_brace_models.py",
    "KARAMANCI_LIGNOS_2014": "L090 Karamanci & Lignos 2014 (material and fatigue only), components/sections/steel_brace_models.py",
}


def assess(basis, *, grade_selected=False, confinement_mode=MODE_UNCONFINED,
           confinement_core_model=CORE_MODEL_CONCRETE01, material_overrides=None,
           transition_profile="OPENSEES_DOCUMENTED", boundary_plan=False, brace_option=None,
           device_catalog=(), designed=False):
    """Source ledger for the selected options. [REF docs/source/components/nonlinear_time_history/source_purity.py.md]"""
    overrides = dict(material_overrides or {})
    if brace_option is not None and brace_option not in BRACE_OPTION_SOURCES:
        raise ValueError(f"unknown brace option {brace_option!r}; choose one of {sorted(BRACE_OPTION_SOURCES)}")
    wall_overrides = any(k.startswith("wall.") for k in overrides)
    frame_overrides = any(not k.startswith(("wall.", "brace.")) for k in overrides)
    brace_overrides = any(k.startswith("brace.") for k in overrides)
    wall, frame = [], []
    if basis == "PEER_2015_12_SINGLE_SOURCE":
        wall.append(PEER)
        frame.append(PEER + " transferred (post-peak terms are assumptions)")
    elif basis == "PUBLISHED_REFERENCE":
        wall.append(PEER)
        if transition_profile != "PEER_APPENDIX_EXACT":
            wall.append(OPENSEES_DOC)
        frame += [OPENSEES_PRIMER, NOMINAL]
    elif basis == "M30_FE500_SENSITIVITY":
        wall.append(NOMINAL)
        frame.append(NOMINAL)
    else:
        raise ValueError("Unknown material basis: " + str(basis))
    if grade_selected:
        wall.append(EN2023)
        if basis != 'PEER_2015_12_SINGLE_SOURCE':
            frame.append(EN2023)
    if designed:
        # Grades and steel ratios come from the calculated NBC 105 design; the curve shapes stay with the basis above.
        wall += [DESIGNED, MANDER]
        frame += [DESIGNED, EN2023]
        wall.append(EN2023)
    if wall_overrides:
        wall.append(USER)
    if frame_overrides:
        frame.append(USER)
    beam_sources = _unique(frame)
    mode = str(confinement_mode).upper()
    if mode not in (MODE_UNCONFINED, MODE_UNCONFINED_CONSISTENT):
        frame.append(MANDER)
    uses_scott_peak = mode == MODE_LITERATURE and (
        confinement_core_model == CORE_MODEL_CONCRETE04 or "frame.core_epsc0" not in overrides)
    uses_scott_residual = (mode in (MODE_LITERATURE, MODE_CONSISTENT)
                           and confinement_core_model == CORE_MODEL_CONCRETE01
                           and "frame.core_fpcu_mpa" not in overrides)
    if uses_scott_peak or uses_scott_residual:
        frame.append(SCOTT)
    brace = [BRACE_OPTION_SOURCES[brace_option]] if brace_option else [USER]
    if brace_option and brace_overrides:
        brace.append(USER)
    brace_label = "brace steel (literature option)" if brace_option else "brace steel (Steel01)"
    components = {
        "wall panel (ConcreteCM, SteelMPF, FSAM, web rho)": _unique(wall),
        "frame concrete and rebar (Concrete01/04, Steel02)": _unique(frame),
        brace_label: brace,
    }
    rows = []
    for name, sources in components.items():
        literature = [s for s in sources if s not in (USER, NONE) and not s.startswith("NOMINAL")]
        rows.append(dict(component=name, sources=sources, literature_sources=literature,
                         mixed=len(sources) > 1))
    for device in device_catalog:
        provenance = device['source_provenance']
        sources = _unique([group['source'] for group in provenance['groups']])
        rows.append(dict(component=f"{device['kind']} at {device['source_frame']}",
                         element_tag=device['tag'], sources=sources or [provenance['status']],
                         mixed=provenance['mixed'], source_provenance=provenance))
    if not device_catalog:
        rows.append(dict(component='FVD and BRB', sources=[NONE], literature_sources=[], mixed=False))
    notes = []
    if basis == "PEER_2015_12_SINGLE_SOURCE" and boundary_plan:
        notes.append("Boundary FSAM panel is the same PEER specimen source, region taken from the user's map.")
    nu_peer, nu_l094 = wall_card_vs_kolozvari2019()["fsam_nu_or_eta"]
    notes.append("Kolozvari 2019 (L094) values are recorded in verified_source_values but are NOT applied; "
                 f"the wall card is PEER 2015/12 (FSAM nu {nu_peer!r} vs {nu_l094!r} in L094).")
    unclassified = any(device['source_provenance']['status'] == 'LEGACY_UNCLASSIFIED'
                       for device in device_catalog)
    return dict(basis=basis, components=rows, mixed=any(r["mixed"] for r in rows), notes=notes,
                has_unclassified_devices=unclassified,
                section_sources={'beam': beam_sources, 'column': _unique(frame)})


def enforce(ledger, *, require=None):
    """Raise ValueError naming each mixed component when single-source is required. [REF docs/source/components/nonlinear_time_history/source_purity.py.md]"""
    if require is None:
        require = os.environ.get(ENV_REQUIRE, "") == "1"
    if require and ledger["mixed"]:
        bad = "; ".join(f"{r['component']}: " + " + ".join(r["sources"]) for r in ledger["components"] if r["mixed"])
        raise ValueError("Single-source gate failed (" + ENV_REQUIRE + "=1): " + bad)
    return ledger
