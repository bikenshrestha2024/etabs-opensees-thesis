"""Shear-wall effective flexural stiffness factor for the elastic OpenSees model.

NBC 105:2025 §3.4 Table 3-1 (printed p. 19) gives wall EI as a fraction of gross:
cracked 0.50 (ULS) / 0.70 (SLS), uncracked 0.80 / 0.90. Values come from the single
source components.nbc105.constants.NBC105_TABLE_3_1_FLEXURAL; no number is typed here.

The builder multiplies the wall shell E by this factor, so in-plane and out-of-plane
stiffness both take it; thickness, mass and self-weight stay physical. Basis "GROSS"
(factor 1.0) keeps the earlier behaviour of saved exports that have no setting.

[REF docs/source/components/model/wall_effective_stiffness.py.md]
"""
from __future__ import annotations

from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL

BASES = {
    "GROSS": None,
    "NBC_TABLE_3_1_CRACKED": "wall_cracked",
    "NBC_TABLE_3_1_UNCRACKED": "wall_uncracked",
}
DEFAULT_NEW_EXPORT_BASIS = "NBC_TABLE_3_1_CRACKED"  # user decision 2026-12-21


def compatibility_candidates(data, *, section="Beam 600*800"):
    """Screen whole beams against a common section name or names keyed by object ID.

    [REF NBC105-2025 §3.4, printed p. 19]
    """
    from collections import Counter, defaultdict

    edges = Counter()
    excluded = set()
    columns = set()
    beams = defaultdict(list)
    for shell in data["shells"]:
        nodes = shell["nodes"]
        if shell["category"] == "FLOOR":
            edges.update(tuple(sorted(pair)) for pair in zip(nodes, nodes[1:] + nodes[:1]))
        else:
            excluded.update(nodes)
    for f in data["frames"]:
        if f["category"] == "BEAM":
            beams[str(f["object"])].append(f)
        elif f["category"] == "COLUMN":
            columns.update(f["nodes"])
        else:
            excluded.update(f["nodes"])
    # Protect the same transfer storeys when the building height changes.
    levels = sorted(round(g["master_xyz"][2] - data["base_z_m"], 6)
                    for g in data.get("diaphragms", ()))
    protected = {levels[i-1] for i in (12, 13, 24, 25)} if len(levels) == 25 else {45.6, 49.4, 91.2, 95.0}
    selected = []
    for obj, segments in beams.items():
        degree = Counter(n for f in segments for n in f["nodes"])
        ends = {n for n, count in degree.items() if count == 1}
        if len(ends) != 2 or not ends <= columns or excluded.intersection(degree):
            continue
        # Keep both ends of the storey 13 and 25 transfer bays gross in every layout.
        elevations = {round(data["nodes"][str(n)][2] - data["base_z_m"], 6) for n in degree}
        if len(elevations) != 1 or elevations & protected:
            continue
        expected = section[obj] if isinstance(section, dict) else section
        if all(f["properties"]["section"] == expected and 0 < f["properties"]["E"] < 1e8
               and f["properties"]["J"] > 0 and not f.get("release_i") and not f.get("release_j")
               and edges[tuple(sorted(f["nodes"]))] == 2 for f in segments):
            selected.append(obj)
    return sorted(selected)


def replaced_openings(cfg, coupling_beams):
    """Number of opening shells with a stiffness factor that explicit coupling beams replace. A beam carries its own effective stiffness.

    [REF docs/source/components/model/wall_effective_stiffness.py.md]
    """
    ids = set((cfg.get("core_trial") or {}).get("beam_shell_objects") or ())
    if ids - set(coupling_beams):
        raise ValueError("The explicit coupling beams do not replace every opening shell of the size study.")
    return len(ids)


def _selected_sections(cfg, data, dims):
    """Check the ordinary size and every object override before screening for torsion."""
    from components.model.common_sections import _depths, _widths

    widths = _widths(cfg)
    depths = _depths(cfg, widths)
    beams = [f for f in data["frames"] if f["category"] == "BEAM"]
    if dims != [.65, 1.05] or set(widths) != {str(f["object"]) for f in beams}:
        raise ValueError("The beam width schedule must cover every object with a 650 × 1050 mm base section.")
    sections = {key: f"Beam {w}*{depths[key]}" for key, w in widths.items()}
    for frame in beams:
        key = str(frame["object"])
        if (frame["properties"]["section"] != sections[key] or frame.get("physical_width_m") != widths[key]/1000
                or frame.get("physical_depth_m") != depths[key]/1000):
            raise ValueError(f"Beam {key} segment differs from its width or depth schedule.")
    return sections


def torsion_trial(cfg, data):
    """Return J multipliers of the compatibility beams for the elastic model and the designed nonlinear sections. [REF NBC105-2025 §3.4, printed p. 19]"""
    from components.equivalent_static.code_basis import NBC105_NLTHA_STIFFNESS_POLICY
    from components.model.common_sections import SCHEDULES
    trial = cfg["core_trial"]
    ids = trial["compatibility_candidates"]
    dims = list(trial.get("resize", {}).get("beam_m", [.6, .8]))
    section = "Beam {:.0f}*{:.0f}".format(*(1e3 * v for v in dims))
    if dims not in ([.6, .8], [.48, 1.]):
        override = cfg.get("section_overrides", {}).get("Beam 600*800", {})
        if (override.get("assigned_section") != section or
                [override.get("width_m"), override.get("depth_m")] != dims):
            raise ValueError("The trial beam does not match the section override.")
    if (cfg.get("member_scope") or {}).get("study") in SCHEDULES:
        section = _selected_sections(cfg, data, dims)
    elif "beam_widths_mm" in cfg or "beam_depths_mm" in cfg:
        raise ValueError("An object width or depth schedule requires a recognized beam study.")
    if (not trial.get("fixed_footprint") or not trial.get("beam_shell_objects") or trial.get("guided_header")
            or not ids or ids != compatibility_candidates(data, section=section)):
        raise ValueError("Check the compatibility torsion candidate IDs and NBC beam shell reference.")
    return dict.fromkeys(ids, NBC105_NLTHA_STIFFNESS_POLICY["beam_compatibility_torsion_only"])


def wall_stiffness_factor(basis, limit_state):
    """Return the wall E multiplier for basis ("GROSS", cracked or uncracked) and ULS/SLS.

    [REF NBC105-2025 §3.4 Table 3-1, printed pp. 18–19] [REF docs/source/components/model/wall_effective_stiffness.py.md]
    """
    if basis not in BASES:
        raise ValueError(f"wall_flexural_stiffness_basis must be one of {sorted(BASES)}")
    state = str(limit_state).upper()
    if state not in ("ULS", "SLS"):
        raise ValueError("limit_state must be ULS or SLS")
    key = BASES[basis]
    if key is None:
        return 1.0
    uls, sls = NBC105_TABLE_3_1_FLEXURAL[key]
    return float(uls if state == "ULS" else sls)


def guided_factor():
    """Match one transverse stiffness on the verified 2x1 patch, not EA or EI separately.

    [REF L046 Table 4-3, docs/source/components/model/wall_effective_stiffness.py.md]
    """
    from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors
    flex, shear = stiffness_factors(2. / 1.5, "TBI")
    target_per_e = beam_shear_stiffness(e_kpa=1., nu=.2, ln_m=2., depth_m=1.5, tw_m=.5,
                                       bending_factor=flex, shear_factor=shear)
    # Measured K/E in m, reproduced in tests/test_core_trial.py::guided with both local axes.
    return target_per_e / .1173143262987013


def check_guided_geometry(data, indices, splits):
    """Only two adjacent 1 by 1.5 m X-Z panels may use the measured compliance.

    [REF docs/source/components/model/wall_effective_stiffness.py.md]
    """
    shells = [data["shells"][i] for i in indices]
    if len(shells) != 2 or len({e["object"] for e in shells}) != 1:
        raise ValueError("Expected one two-panel coupling beam per opening")
    nodes = {n: tuple(round(c, 7) for c in data["nodes"][str(n)])
             for e in shells for n in e["nodes"]}
    x, y, z = map(min, zip(*nodes.values()))
    def point(dx, dz):
        return round(x+dx, 7), y, round(z+dz, 7)
    expected = set()
    for a, b in ((0,1), (1,2)):
        expected.add((point(a,0), point(b,0), point(b,1.5), point(a,1.5)))
        expected.add((point(b,0), point(a,0), point(a,1.5), point(b,1.5)))
    for e in shells:
        p = e["properties"]
        if (len(nodes) != 6 or len(set(nodes.values())) != 6 or frozenset(e["nodes"]) in splits or
                tuple(nodes[n] for n in e["nodes"]) not in expected or
                (p["material"], p["thickness"], p["nu"]) != ("M45", .5, .2)):
            raise ValueError("Guided sensitivity requires the tested unsplit M45 2x1 header mesh")


def header_trial(cfg, data, state, model_sha256):
    """Validate fixed opening IDs and return the scalar shell sensitivity.

    [REF NBC105-2025 §3.4 Table 3-1, printed pp. 18–19, docs/source/components/model/wall_effective_stiffness.py.md]
    """
    trial = cfg.get("core_trial") or {}
    if "beam_shell_objects" not in trial:
        return {}
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    ids = trial["beam_shell_objects"]
    layout = node_derived_pier_layout(data, model_sha256)
    expected = {str(data["shells"][i]["object"]) for o in layout["openings"] for i in o["header_shell_indices"]}
    piers = {str(data["shells"][i]["object"]) for p in layout["piers"] for i in p["source_shell_indices"]}
    if (not trial.get("fixed_footprint") or len(layout["openings"]) != 100 or len(expected) != 100
            or ids != sorted(expected) or piers & expected or state not in ("ULS", "SLS")):
        raise ValueError("Beam shell sensitivity requires all 100 fixed headers and no pier objects.")
    if trial.get("guided_header"):
        splits = {frozenset(s["parent_nodes"]) for s in cfg["elastic_wall_edge_plan"]["splits"]}
        for opening in layout["openings"]:
            check_guided_geometry(data, opening["header_shell_indices"], splits)
        return dict.fromkeys(ids, guided_factor())
    return dict.fromkeys(ids, NBC105_TABLE_3_1_FLEXURAL["beam"][int(state == "SLS")])
