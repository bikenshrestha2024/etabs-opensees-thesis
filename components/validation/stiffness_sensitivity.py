"""Stiffness modifier sensitivity of an assembled OpenSees model.

Builds the model once, then changes element stiffness properties in place with
OpenSees parameters (ops.parameter / updateParameter), one variant at a time, and
reports how periods, storey drifts, storey stiffness and the base-shear share of each
element family change. Works on any domain: the main building and the M6 study cuts.

Basis (OpenSees source, commit 7c26b36, read 2026-12-21):
- ElasticBeam3d::setParameter accepts E, A, Iz, Iy, G, J; the tangent is formed from
  the current values. ElasticTimoshenkoBeam3d::updateParameter recomputes (setUp()).
- ShellMITC4::setParameter forwards to its four section copies. Its drilling stiffness Ktt is
  set once in setDomain (ShellMITC4.cpp:401) and is not updated, so shell variants keep the
  as-built drilling stiffness (tests/test_stiffness_sensitivity.py bounds the difference).
  ElasticMembranePlateSection accepts E (membrane and bending together, Ep = E * Ep_mod)
  and Ep_mod (plate bending only).
- TwoNodeLink::setParameter forwards to its materials; ViscousDamper accepts K (and C).
- An element that cannot identify a parameter returns value 0 with an OpenSees warning;
  that element and property are reported as unsupported, never scaled.

Code values (single sources; no number is typed here):
- NBC 105:2025 §3.4 Table 3-1 (printed p. 19): components.nbc105.constants.NBC105_TABLE_3_1_FLEXURAL.
- IS 16700:2023 Table 5 slab Ig (project adoption): components.model.analysis_basis.IS16700_SLAB_MODIFIERS.

Diagnostic only, not acceptance. The lateral load is a reference pattern for comparing
variants, not the NBC 105 design load.

[REF docs/source/components/validation/stiffness_sensitivity.py.md]
"""
from __future__ import annotations

import math

from components.validation import nodal_transfer as nt

PARAMETERS = {  # property -> OpenSees parameter names for each element type
    "I": {"ElasticBeam3d": ("Iz", "Iy"), "ElasticTimoshenkoBeam3d": ("Iz", "Iy")},
    "A": {"ElasticBeam3d": ("A",), "ElasticTimoshenkoBeam3d": ("A",)},
    "J": {"ElasticBeam3d": ("J",), "ElasticTimoshenkoBeam3d": ("J",)},
    "E": None,       # any element; shells pass it to their ElasticMembranePlateSection
    "Ep_mod": None,  # shell plate-bending factor
    "K": None,       # TwoNodeLink -> ViscousDamper K
    "C": None,       # TwoNodeLink -> ViscousDamper C
}
SHELLS = ("ShellMITC4", "ShellDKGQ", "ShellNLDKGQ", "ShellMITC4Thermal", "ASDShellQ4")
BEAMS = ("ElasticBeam3d", "ElasticTimoshenkoBeam3d")
REFERENCE_SHEAR_FRACTION = 0.01  # same 1% W perturbation the irregularity review uses


def default_variants(as_built, limit_state="ULS"):
    """One-at-a-time variants to NBC Table 3-1 and IS 16700 Table 5 targets, plus an all-SLS case.

    as_built gives the modifier the model was built with, e.g.
    {"wall": 1.0, "column": 0.70, "beam": 0.35, "slab": 0.25}. A target equal to the
    as-built value is skipped. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    from components.model.analysis_basis import IS16700_SLAB_MODIFIERS
    from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as T31

    nbc = "NBC 105:2025 §3.4 Table 3-1 (printed p. 19)"
    is_ = "IS 16700:2023 Table 5 (project-adopted slab Ig)"
    slab = IS16700_SLAB_MODIFIERS["inertia_Ig"]
    groups = {
        "wall": (tuple(f"{s}:vertical_plate" for s in SHELLS), "E"),
        "column": (tuple(f"{b}:vertical" for b in BEAMS), "I"),
        "beam": (tuple(f"{b}:horizontal" for b in BEAMS), "I"),
        "slab": (tuple(f"{s}:horizontal_plate" for s in SHELLS), "Ep_mod"),
    }
    targets = [
        ("WALL_CRACKED_ULS", "wall", T31["wall_cracked"][0], nbc + " cracked wall, ultimate"),
        ("WALL_CRACKED_SLS", "wall", T31["wall_cracked"][1], nbc + " cracked wall, serviceability"),
        ("WALL_UNCRACKED_ULS", "wall", T31["wall_uncracked"][0], nbc + " uncracked wall, ultimate"),
        ("WALL_UNCRACKED_SLS", "wall", T31["wall_uncracked"][1], nbc + " uncracked wall, serviceability"),
        ("COLUMN_ULS", "column", T31["column"][0], nbc + " column, ultimate"),
        ("COLUMN_SLS", "column", T31["column"][1], nbc + " column, serviceability"),
        ("BEAM_ULS", "beam", T31["beam"][0], nbc + " beam, ultimate"),
        ("BEAM_SLS", "beam", T31["beam"][1], nbc + " beam, serviceability"),
        ("SLAB_STRENGTH", "slab", slab["strength"], is_ + ", strength"),
        ("SLAB_SERVICEABILITY", "slab", slab["serviceability"], is_ + ", serviceability"),
    ]
    variants = []
    for name, group, target, basis in targets:
        base = as_built.get(group)
        if base is None or math.isclose(target, base):
            continue
        families, prop = groups[group]
        variants.append(dict(name=name, basis=basis, changes=[dict(
            families=list(families), property=prop, factor=target / base, target_modifier=target,
            as_built_modifier=base)]))
    sls = {"wall": T31["wall_cracked"][1], "column": T31["column"][1], "beam": T31["beam"][1],
           "slab": slab["serviceability"]}
    changes = [dict(families=list(groups[g][0]), property=groups[g][1], factor=t / as_built[g],
                    target_modifier=t, as_built_modifier=as_built[g])
               for g, t in sls.items() if as_built.get(g) is not None and not math.isclose(t, as_built[g])]
    if changes and str(limit_state).upper() == "ULS":
        variants.append(dict(name="ALL_SLS", basis=nbc + " and " + is_ + ", serviceability set", changes=changes))
    return variants


def as_built_from_config(cfg, limit_state="ULS", mode="elastic", research_profile=None):
    """Modifiers build_complete_model applied, read from its config; None where unknown.

    Mirrors, without changing, components/model/assembly.py: frames 0.7/0.35 Ig ULS and
    0.9/0.7 SLS (equal to NBC Table 3-1); FLOOR shells cfg slab_bending_factor(_sls);
    SHEAR WALL shells: cfg wall_flexural_stiffness_basis (NBC Table 3-1; GROSS when absent), or 0.5/0.7
    for research profile LITERATURE_FRAME_NL_ELASTIC_WALL_V138;
    tabulated shells (TABULATED_REVIEWED_THIN_SHELL) carry ETABS vectors, so walls and slabs
    are unknown. Nonlinear mode: no defaults. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as T31
    if mode != "elastic":
        return {}
    i = 1 if str(limit_state).upper() == "SLS" else 0
    out = {"column": T31["column"][i], "beam": T31["beam"][i]}
    if cfg.get("linear_shell_stiffness_policy", "LEGACY_GROSS_SHELL") == "LEGACY_GROSS_SHELL":
        key = "slab_bending_factor_sls" if i else "slab_bending_factor"
        if cfg.get(key) is not None:
            out["slab"] = float(cfg[key])
        from components.model.wall_effective_stiffness import wall_stiffness_factor
        out["wall"] = (T31["wall_cracked"][i] if research_profile == "LITERATURE_FRAME_NL_ELASTIC_WALL_V138"
                       else wall_stiffness_factor(cfg.get("wall_flexural_stiffness_basis", "GROSS"),
                                                  "SLS" if i else "ULS"))
    return out


def _geometry(ops, families=None):
    nodes = {int(n): list(ops.nodeCoord(n)) for n in ops.getNodeTags()}
    elements = {int(t): dict(type=str(ops.eleType(t)), nodes=[int(n) for n in ops.eleNodes(t)], force=[])
                for t in ops.getEleTags()}
    return dict(nodes=nodes, elements=elements, families={int(k): str(v) for k, v in (families or {}).items()})


def _parameter_names(etype, prop):
    table = PARAMETERS.get(prop, "missing")
    if table == "missing":
        raise ValueError(f"Unknown property {prop!r}; use one of {sorted(PARAMETERS)}")
    if table is None:
        return (prop,)
    return table.get(etype, ())


def select(geometry, change):
    """Element tags a change applies to, from families and/or explicit tags. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    wanted = set(change.get("families", ()))
    tags = {int(t) for t in change.get("tags", ())}
    if wanted:
        tags |= {t for t in geometry["elements"] if nt.family(geometry, t) in wanted}
    return sorted(tags)


class Parameters:
    """OpenSees parameters for every (element, name) a set of variants touches, with base values. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""

    def __init__(self, ops, geometry, variants):
        self.ops, self.base, self.handle, self.unsupported, failed = ops, {}, {}, [], set()
        existing = list(ops.getParamTags()) if hasattr(ops, "getParamTags") else []
        tag = max(existing, default=900000) + 1
        for v in variants:
            for change in v["changes"]:
                for ele in select(geometry, change):
                    etype = geometry["elements"][ele]["type"]
                    names = _parameter_names(etype, change["property"])
                    if not names:
                        self.unsupported.append(dict(variant=v["name"], element=ele, type=etype,
                                                     property=change["property"], reason="no parameter mapping"))
                    for name in names:
                        if (ele, name) in self.handle or (ele, name) in failed:
                            continue
                        ops.parameter(tag, "element", ele, name)
                        value = float(ops.getParamValue(tag))
                        if value == 0.0 or not math.isfinite(value):
                            ops.remove("parameter", tag)
                            failed.add((ele, name))
                            self.unsupported.append(dict(variant=v["name"], element=ele, type=etype,
                                                         property=change["property"], name=name,
                                                         reason="element did not identify the parameter"))
                        else:
                            self.handle[(ele, name)], self.base[(ele, name)] = tag, value
                        tag += 1

    def apply(self, geometry, variant):
        """Set every touched value to base * factor. Returns the count of updated values."""
        count = 0
        for change in variant["changes"]:
            for ele in select(geometry, change):
                for name in _parameter_names(geometry["elements"][ele]["type"], change["property"]):
                    if (ele, name) in self.handle:
                        self.ops.updateParameter(self.handle[(ele, name)], self.base[(ele, name)] * change["factor"])
                        count += 1
        return count

    def restore(self):
        """Put every value back to the as-built base."""
        for key, tag in self.handle.items():
            self.ops.updateParameter(tag, self.base[key])

    def remove(self):
        """Restore and delete the parameters."""
        self.restore()
        for tag in self.handle.values():
            self.ops.remove("parameter", tag)
        self.handle.clear()


def storeys_from_domain(ops):
    """Diaphragm masters (retained nodes) sorted by height, and the base level from the fixed nodes. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    masters = sorted({int(n) for n in ops.getRetainedNodes()}, key=lambda n: ops.nodeCoord(n)[2])
    base = min(ops.nodeCoord(n)[2] for n in ops.getFixedNodes() if n not in masters)
    return dict(nodes=masters, base_z=float(base))


def _analysis(ops):
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")


def periods(ops, modes, solver="PythonSparse"):
    """Natural periods (s) through the repository's solve_eigen. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    from components.shared.eigen_solver import solve_eigen
    _analysis(ops)
    values = [float(v) for v in solve_eigen(ops, modes, solver)]
    return [2.0 * math.pi / math.sqrt(v) if v > 0 else math.inf for v in values]


def lateral_response(ops, storeys, direction, *, pattern_tag, series_tag, families=None):
    """Reference lateral load F_i proportional to m_i h_i at the diaphragm masters, linear static.

    Returns per-storey displacement, drift ratio, storey shear and secant storey stiffness, and
    each element family's share of the base shear (launcher 39 transfer check). series_tag names
    an existing time series with factor 1 (run() creates a Constant one). The domain is reverted
    to its start state afterwards. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    from components.nbc105.constants import GRAVITY_M_S2
    dof = {"X": 1, "Y": 2}[direction]
    nodes, base = storeys["nodes"], storeys["base_z"]
    heights = [ops.nodeCoord(n)[2] - base for n in nodes]
    masses = [float(ops.nodeMass(n, dof)) for n in nodes]
    weight = sum(masses) * GRAVITY_M_S2
    basis = "m_i h_i" if weight > 0 else "h_i (no nodal mass at masters)"
    weights = [m * h for m, h in zip(masses, heights)] if weight > 0 else list(heights)
    total = REFERENCE_SHEAR_FRACTION * weight if weight > 0 else 100.0
    forces = [total * w / sum(weights) for w in weights]
    ops.pattern("Plain", pattern_tag, series_tag)
    for n, f in zip(nodes, forces):
        load = [0.0] * 6
        load[dof - 1] = f
        ops.load(n, *load)
    _analysis(ops)
    ops.test("NormDispIncr", 1e-10, 10)
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1) != 0:
        raise RuntimeError(f"Reference lateral analysis failed in {direction}")
    disp = [float(ops.nodeDisp(n, dof)) for n in nodes]
    rows, below_u, below_h = [], 0.0, 0.0
    for i, (n, h, u) in enumerate(zip(nodes, heights, disp)):
        shear = sum(forces[i:])
        du = u - below_u
        rows.append(dict(storey=i + 1, node=n, height=h, force=forces[i], displacement=u,
                         drift_ratio=du / (h - below_h), shear=shear,
                         stiffness=shear / du if du else math.inf))
        below_u, below_h = u, h
    share = nt.analyse(nt.snapshot_from_domain(ops, families=families))
    base_shear = {r["family"]: -r[nt.DOF_NAMES[dof - 1]] for r in share["support_share"]}
    ops.remove("loadPattern", pattern_tag)
    ops.reset()
    ops.wipeAnalysis()
    return dict(direction=direction, load_basis=basis, total_shear=total, storeys=rows,
                base_shear_share=base_shear, transfer_status=share["status"])


def run(ops, variants, *, modes=6, solver="PythonSparse", families=None, storeys=None,
        directions=("X", "Y"), keep_patterns=False):
    """Base model plus each variant. Removes existing load patterns unless keep_patterns. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    removed = []
    if not keep_patterns:
        for p in list(ops.getPatterns()):
            ops.remove("loadPattern", int(p))
            removed.append(int(p))
    geometry = _geometry(ops, families)
    storeys = storeys or storeys_from_domain(ops)
    params = Parameters(ops, geometry, variants)
    pattern_tag = series_tag = 990001
    ops.timeSeries("Constant", series_tag)  # removed again in the finally block below

    def evaluate(name, variant=None):
        updated = params.apply(geometry, variant) if variant else 0
        out = dict(name=name, updated_values=updated, periods=periods(ops, modes, solver) if modes else [],
                   lateral={d: lateral_response(ops, storeys, d, pattern_tag=pattern_tag,
                                                series_tag=series_tag, families=families)
                            for d in directions})
        params.restore()
        return out

    try:
        cases = [evaluate("BASE")] + [evaluate(v["name"], v) for v in variants]
    finally:
        params.remove()
        ops.remove("timeSeries", series_tag)
    return dict(variants=variants, cases=cases, unsupported=params.unsupported, removed_patterns=removed,
                storeys=storeys, comparison=compare(cases))


def _change(value, base):
    if not base or not math.isfinite(base) or not math.isfinite(value):
        return None
    return 100.0 * (value - base) / base


def compare(cases):
    """Percent change of each case against BASE. [REF docs/source/components/validation/stiffness_sensitivity.py.md]"""
    base = cases[0]
    rows = []
    for case in cases:
        row = dict(variant=case["name"], updated_values=case["updated_values"])
        for i, t in enumerate(case["periods"][:3], 1):
            row[f"T{i}_s"] = t
            row[f"T{i}_change_pct"] = _change(t, base["periods"][i - 1])
        for d, lat in case["lateral"].items():
            b = base["lateral"][d]
            peak = max(lat["storeys"], key=lambda r: abs(r["drift_ratio"]))
            bpeak = max(b["storeys"], key=lambda r: abs(r["drift_ratio"]))
            row[f"{d}_max_drift_ratio"] = peak["drift_ratio"]
            row[f"{d}_max_drift_storey"] = peak["storey"]
            row[f"{d}_max_drift_change_pct"] = _change(abs(peak["drift_ratio"]), abs(bpeak["drift_ratio"]))
            row[f"{d}_roof_change_pct"] = _change(lat["storeys"][-1]["displacement"], b["storeys"][-1]["displacement"])
            for fam, v in lat["base_shear_share"].items():
                row[f"{d}_share_pct:{fam}"] = 100.0 * v / lat["total_shear"]
        rows.append(row)
    return rows
