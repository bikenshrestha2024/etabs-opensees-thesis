"""Coupled-wall probes for an isolated storey and the Case 3 W42 beam.

[REF L112 Naish, Fry, Klemencic & Wallace (2013) ACI Struct J 110(6): effective stiffness 0.15 EcIg, FEMA 356 shear 0.4 EcAcw (pointer only, no table value used)]
[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]
[REF L189 Kyoungyeon Lee (2022), UC San Diego, Section 2.6: Case 3 strip and W42 building trial]
Seismic Response of Eighteen-story Core Wall Building with Force-limiting Connections
and Low-damage Coupling Beams. https://escholarship.org/uc/item/2gk8101w
Fig. 2-19 p. 57 and Tables 2-17 and 2-19 pp. 59, 62. The W42 trial retains
the original slab nodes and uses the Floor 17 shear curve as a research transfer.

Isolated storey probe
Geometry is the storey-1 wall line y = 6 m of the V156 export (pier x 6-8 m, opening x 8-10 m, pier x 10-14 m, storey 3.8 m, lintel z 2.3-3.8 m,
t = 0.6 m, E = 33.54 GPa, nu = 0.2). The piers are the same elastic shell mesh in every case; only the lintel changes:
  A  two ShellMITC4 panels sharing nodes with the piers (what the repository does now), optionally with an elastic stiffness factor;
  B  an ElasticTimoshenkoBeam between the pier faces, tied to the pier-edge nodes with rigidLink('beam') (bending factor and shear factor are inputs).
Linear elastic, in-plane, base fixed, lateral load on the top nodes. It tests how the lintel modelling changes lateral stiffness and the coupling
of the two piers. It has no reinforcement, no hinge, no capacity and no damping: not a coupling-beam model for acceptance.
"""
from __future__ import annotations

import json

E_KPA = 33541020.0
NU = 0.2
T_M = 0.6
H_STOREY = 3.8
Z_LEV = (0.0, 1.15, 2.3, 3.05, 3.8)
PIER_A = (6.0, 8.0)
PIER_B = (10.0, 14.0)
LINTEL_DEPTH = 1.5


def _grid(x0, x1, step, refine):
    n = max(1, round((x1 - x0) / step * refine))
    return [x0 + (x1 - x0) * i / n for i in range(n + 1)]


def _zlev(refine):
    out = [Z_LEV[0]]
    for a, b in zip(Z_LEV, Z_LEV[1:]):
        for k in range(1, int(refine) + 1):
            out.append(a + (b - a) * k / int(refine))
    return out


def run_case(kind, *, refine=1, lintel_factor=1.0, bending_factor=0.15, shear_factor=1.0, load_kN=1000.0, shear_model="timoshenko"):
    """[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]

    Return roof drift, lateral stiffness and the pier axial couple for one lintel treatment (kind 'A' shell, 'B' beam, 'NONE' no lintel)."""
    import openseespy.opensees as ops
    refine = int(refine)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    zl = _zlev(refine)
    xa, xb = _grid(*PIER_A, 0.5, refine), _grid(*PIER_B, 0.5, refine)
    xl = _grid(8.0, 10.0, 1.0, refine)
    tag = {}

    def node(x, z):
        key = (round(x, 6), round(z, 6))
        if key not in tag:
            tag[key] = len(tag) + 1
            ops.node(tag[key], x, 6.0, z)
        return tag[key]

    ops.section("ElasticMembranePlateSection", 1, E_KPA, NU, T_M, 0.0)
    et = [0]

    def quad(xs, zs):
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                et[0] += 1
                ops.element("ShellMITC4", 10000 + et[0], node(xs[i], zs[j]), node(xs[i + 1], zs[j]), node(xs[i + 1], zs[j + 1]), node(xs[i], zs[j + 1]), 1)

    quad(xa, zl)
    quad(xb, zl)
    z_lint = [z for z in zl if z >= 2.3 - 1e-9]
    zmid = min(zl, key=lambda z: abs(z - 3.05))
    if kind == "A":
        ops.section("ElasticMembranePlateSection", 2, E_KPA * lintel_factor, NU, T_M, 0.0)
        for i in range(len(xl) - 1):
            for j in range(len(z_lint) - 1):
                et[0] += 1
                ops.element("ShellMITC4", 10000 + et[0], node(xl[i], z_lint[j]), node(xl[i + 1], z_lint[j]), node(xl[i + 1], z_lint[j + 1]), node(xl[i], z_lint[j + 1]), 2)
    elif kind == "B":
        g = E_KPA / (2 * (1 + NU))
        area = T_M * LINTEL_DEPTH
        iy = T_M * LINTEL_DEPTH ** 3 / 12.0 * bending_factor
        ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
        ia, ib = node(8.0, zmid), node(10.0, zmid)
        ops.element("ElasticTimoshenkoBeam", 90001, ia, ib, E_KPA, g, area, 1.0e-3 * area, iy, iy, 5.0 / 6.0 * area * shear_factor, 5.0 / 6.0 * area * shear_factor, 1)
        for x, m in ((8.0, ia), (10.0, ib)):
            for z in z_lint:
                if abs(z - zmid) > 1e-9:
                    ops.rigidLink("beam", m, node(x, z))
    for (x, z), n in tag.items():
        if z < 1e-9:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        else:
            ops.fix(n, 0, 1, 0, 1, 0, 1)
    top = [n for (x, z), n in tag.items() if abs(z - H_STOREY) < 1e-9]
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in top:
        ops.load(n, load_kN / len(top), 0, 0, 0, 0, 0)
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Transformation")
    ops.test("NormDispIncr", 1e-12, 20)
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    ok = ops.analyze(1)
    if ok != 0:
        ops.wipe()
        raise RuntimeError("analysis failed")
    ops.reactions()
    ux = sum(ops.nodeDisp(n, 1) for n in top) / len(top)
    ra = rb = 0.0
    for (x, z), n in tag.items():
        if z < 1e-9:
            rz = ops.nodeReaction(n, 3)
            if x <= PIER_A[1] + 1e-9:
                ra += rz
            else:
                rb += rz
    out = dict(kind=kind, refine=refine, lintel_factor=lintel_factor if kind == "A" else None,
               bending_factor=bending_factor if kind == "B" else None, shear_factor=shear_factor if kind == "B" else None,
               roof_ux_m=ux, stiffness_kN_per_m=load_kN / ux, pier_a_axial_kN=ra, pier_b_axial_kN=rb, axial_couple_kNm=_couple(tag, ops), n_nodes=len(tag))
    ops.wipe()
    return out


def _couple(tag, ops):
    """Moment of the base vertical reactions about the global y axis through x = 10 m (kN m)."""
    m = 0.0
    for (x, z), n in tag.items():
        if z < 1e-9:
            m += ops.nodeReaction(n, 3) * (x - 10.0)
    return m


def dispbeam_ignores_shear():
    """[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]

    Cantilever tip deflection with dispBeamColumn for two aggregated shear stiffnesses, and with ElasticTimoshenkoBeam: shows which element sees shear."""
    import openseespy.opensees as ops
    res = {}
    for label, build in (("dispBeamColumn_GAs_x1", ("disp", 1.0)), ("dispBeamColumn_GAs_x0.01", ("disp", 0.01)),
                         ("ElasticTimoshenko_Av_x1", ("tim", 1.0)), ("ElasticTimoshenko_Av_x0.1", ("tim", 0.1))):
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(1, 0, 0, 0); ops.node(2, 2.0, 0, 0); ops.fix(1, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
        b, h = T_M, LINTEL_DEPTH; a = b * h; i = b * h ** 3 / 12; g = E_KPA / (2 * (1 + NU))
        if build[0] == "disp":
            ops.uniaxialMaterial("Elastic", 1, E_KPA); ops.uniaxialMaterial("Elastic", 2, g * a * 5 / 6 * build[1])
            ops.section("Fiber", 1, "-GJ", 1.0e3)
            ops.patch("rect", 1, 4, 20, -b / 2, -h / 2, b / 2, h / 2)
            ops.section("Aggregator", 2, 2, "Vy", 2, "Vz", "-section", 1)
            ops.beamIntegration("Lobatto", 1, 2, 3)
            ops.element("dispBeamColumn", 1, 1, 2, 1, 1)
        else:
            ops.element("ElasticTimoshenkoBeam", 1, 1, 2, E_KPA, g, a, 1e-3 * a, i, i, 5 / 6 * a * build[1], 5 / 6 * a * build[1], 1)
        ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1); ops.load(2, 0, 0, 100.0, 0, 0, 0)
        ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Plain"); ops.test("NormDispIncr", 1e-12, 20)
        ops.algorithm("Linear"); ops.integrator("LoadControl", 1.0); ops.analysis("Static"); ops.analyze(1)
        res[label] = ops.nodeDisp(2, 3)
        ops.wipe()
    res["euler_bernoulli_m"] = 100.0 * 2.0 ** 3 / (3 * E_KPA * T_M * LINTEL_DEPTH ** 3 / 12)
    res["timoshenko_m"] = res["euler_bernoulli_m"] + 100.0 * 2.0 / (5 / 6 * g * T_M * LINTEL_DEPTH)
    return res


def run_all(refines=(1, 2)):
    """[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md] Run the original elastic reference suite."""
    cases = []
    for r in refines:
        cases.append(run_case("NONE", refine=r))
        cases.append(run_case("A", refine=r, lintel_factor=1.0))
        cases.append(run_case("A", refine=r, lintel_factor=0.15))
        cases.append(run_case("B", refine=r, bending_factor=1.0, shear_factor=1.0))
        cases.append(run_case("B", refine=r, bending_factor=0.15, shear_factor=1.0))
        cases.append(run_case("B", refine=r, bending_factor=0.15, shear_factor=0.1))
    return dict(status="ELASTIC_DIAGNOSTIC_NOT_ACCEPTANCE", cases=cases, element_check=dispbeam_ignores_shear())


def run_hinge_pushover(vn_kN, *, refine=1, basis="TBI", target_drift=0.02, steps=400, fc_cylinder_mpa=55.8):
    """[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]

    Monotonic displacement-controlled pushover of the probe with the lintel as beam + mid-span shear hinge (literature backbone, Vn an input).

    Elastic stiffness from a published rule (TBI or Naish), post-yield from Naish 2013 Table 5 (diagonally reinforced, ln/h <= 2.0).
    Returns roof drift, base shear, hinge force and hinge plastic chord rotation at each step. Piers stay elastic; no damping; not acceptance.
    """
    import openseespy.opensees as ops
    from components.sections import coupling_beam_hinge as H
    ln = 2.0
    bf, sf = H.stiffness_factors(ln / LINTEL_DEPTH, basis)
    kb = H.beam_shear_stiffness(e_kpa=E_KPA, nu=NU, ln_m=ln, depth_m=LINTEL_DEPTH, tw_m=T_M, bending_factor=bf, shear_factor=sf)
    bb = H.shear_hinge_backbone(vn_kN=vn_kN, ln_m=ln, depth_m=LINTEL_DEPTH, tw_m=T_M, fc_cylinder_mpa=fc_cylinder_mpa, k_beam_kN_per_m=kb)
    (s1, f1), (s2, f2), (s3, f3) = bb["points"]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    refine = int(refine)
    zl = _zlev(refine)
    xa, xb = _grid(*PIER_A, 0.5, refine), _grid(*PIER_B, 0.5, refine)
    tag = {}

    def node(x, z, extra=False):
        key = (round(x, 6), round(z, 6), extra)
        if key not in tag:
            tag[key] = len(tag) + 1
            ops.node(tag[key], x, 6.0, z)
        return tag[key]

    ops.section("ElasticMembranePlateSection", 1, E_KPA, NU, T_M, 0.0)
    et = [0]
    for xs in (xa, xb):
        for i in range(len(xs) - 1):
            for j in range(len(zl) - 1):
                et[0] += 1
                ops.element("ShellMITC4", 10000 + et[0], node(xs[i], zl[j]), node(xs[i + 1], zl[j]), node(xs[i + 1], zl[j + 1]), node(xs[i], zl[j + 1]), 1)
    zmid = min(zl, key=lambda z: abs(z - 3.05))
    z_lint = [z for z in zl if z >= 2.3 - 1e-9]
    g = E_KPA / (2 * (1 + NU)); area = T_M * LINTEL_DEPTH
    iy = T_M * LINTEL_DEPTH ** 3 / 12.0 * bf
    ga = (sf * E_KPA * area) if sf is not None else 5.0 / 6.0 * g * area
    av = ga / g
    ia, ib = node(8.0, zmid), node(10.0, zmid)
    m1, m2 = node(9.0, zmid), node(9.0, zmid, True)
    ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ops.element("ElasticTimoshenkoBeam", 90001, ia, m1, E_KPA, g, area, 1.0e-3 * area, iy, iy, av, av, 1)
    ops.element("ElasticTimoshenkoBeam", 90002, m2, ib, E_KPA, g, area, 1.0e-3 * area, iy, iy, av, av, 1)
    ext = bb["residual_extent_m"]
    # Hysteretic envelope; beyond the third point the material is extended by a flat residual leg
    ops.uniaxialMaterial("Hysteretic", 1, f1, s1, f2, s2, f3, s3, -f1, -s1, -f2, -s2, -f3, -s3, 1.0, 1.0, 0.0, 0.0, 0.0)
    ops.element("zeroLength", 90003, m1, m2, "-mat", 1, "-dir", 3)
    for dof in (1, 2, 4, 5, 6):
        ops.equalDOF(m1, m2, dof)
    for x, m in ((8.0, ia), (10.0, ib)):
        for z in z_lint:
            if abs(z - zmid) > 1e-9:
                ops.rigidLink("beam", m, node(x, z))
    for key, n in tag.items():
        x, z, ex = key
        if z < 1e-9:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        else:
            ops.fix(n, 0, 1, 0, 1, 0, 1)
    top = [n for (x, z, ex), n in tag.items() if abs(z - H_STOREY) < 1e-9 and not ex]
    ctrl = max(top, key=lambda n: ops.nodeCoord(n, 1))
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in top:
        ops.load(n, 1.0 / len(top), 0, 0, 0, 0, 0)
    ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Penalty", 1e12, 1e12)   # DisplacementControl fails with Transformation here
    ops.test("NormDispIncr", 1e-8, 60); ops.algorithm("Newton")
    d_total = target_drift * H_STOREY
    ops.integrator("DisplacementControl", ctrl, 1, d_total / steps)
    ops.analysis("Static")
    rows = []
    base_nodes = [n for (x, z, ex), n in tag.items() if z < 1e-9]
    for _ in range(steps):
        if ops.analyze(1) != 0:
            rows.append(dict(failed=True)); break
        ops.reactions()
        ux = ops.nodeDisp(ctrl, 1)
        vb = -sum(ops.nodeReaction(n, 1) for n in base_nodes)
        fh = ops.eleResponse(90003, "force")[2]
        dh = ops.nodeDisp(m1, 3) - ops.nodeDisp(m2, 3)
        rows.append(dict(drift=ux / H_STOREY, base_shear_kN=vb, hinge_force_kN=abs(fh), hinge_defl_mm=abs(dh) * 1000, hinge_rot=abs(dh) / ln))
    ops.wipe()
    return dict(vn_kN=vn_kN, basis=basis, backbone=bb, k_beam_kN_per_m=kb, history=rows, status="ELASTIC_PIERS_LITERATURE_HINGE_DIAGNOSTIC_NOT_ACCEPTANCE")


def lee_pinching4_arguments(*, half_span_slip=False):
    """[REF L189 pp. 59, 62] Numerical specimen transfer, in kN and m."""
    from components.sections.verified_source_values import value

    scale = 0.5 if half_span_slip else 1.0
    envelope = [
        number
        for index in range(1, 5)
        for number in (value(f"lee2022.hinge_force_{index}", "kN"),
                       scale * value(f"lee2022.hinge_stroke_{index}", "m"))
    ]
    cycle_values = [value(f"lee2022.{name}", "1") for name in
                    ("rDisp", "rForce", "uForce", "gK1", "gK2", "gK3", "gK4", "gKLim")]
    # Symmetric branches; the table does not report gD, gF, gE or damage type.
    # Disable deformation and strength damage and use cycle-based stiffness degradation.
    return [*envelope, *cycle_values, *([0.0] * 10), 10.0, "cycle"]


def _case3_strip(data):
    """Select W42 object 831, its two adjacent piers, and four shared-edge floor cells."""
    from math import isclose

    coords = {int(tag): xyz for tag, xyz in data["nodes"].items()}
    shells = data["shells"]
    lintel = [e for e in shells if e["object"] == "831" and e["category"] == "SHEAR WALL"]
    lintel_nodes = {n for e in lintel for n in e["nodes"]}
    if len(lintel) != 2 or len(lintel_nodes) != 6:
        raise ValueError("Expected two Case 3 lintel quads for AREA:831")
    top_z = max(coords[n][2] for n in lintel_nodes)
    top = sorted((n for n in lintel_nodes if isclose(coords[n][2], top_z, abs_tol=1e-7)),
                 key=lambda n: coords[n][0])
    bottom = sorted(lintel_nodes.difference(top), key=lambda n: coords[n][0])
    if (len(top) != 3 or len(bottom) != 3
            or any(not all(isclose(v, target, abs_tol=1e-7)
                           for v, target in zip(coords[n], (14.0 + i, 12.0, z)))
                   for nodes, z in ((top, 64.6), (bottom, 63.1)) for i, n in enumerate(nodes))):
        raise ValueError("AREA:831 does not match the Storey 17 W42 source geometry")
    floor = [e for e in shells if e["category"] == "FLOOR"
             and len(set(e["nodes"]).intersection(top)) == 2]
    piers = {
        name: [e for e in shells if e["object"] == source and e["category"] == "SHEAR WALL"]
        for name, source in (("pier_left", "541"), ("pier_right", "565"))
    }
    if len(floor) != 4 or {e["object"] for e in floor} != {"153", "876"}:
        raise ValueError("The four slab-to-lintel edge cells do not match the Case 3 export")
    cuts = {"slab_outer": sorted({n for e in floor for n in e["nodes"]}.difference(top))}
    for side, panel in enumerate(piers.values()):
        nodes = {n for e in panel for n in e["nodes"]}
        if not {top[2 * side], bottom[2 * side]} <= nodes:
            raise ValueError("The adjacent wall pier does not share the full lintel end edge")
    for name, panel in piers.items():
        cuts[name] = sorted({n for e in panel for n in e["nodes"]
                             if isclose(coords[n][2], 60.8, abs_tol=1e-7)})
        if len(cuts[name]) < 2:
            raise ValueError("Missing Storey 17 pier cut")
    return coords, lintel, floor, piers, cuts, top, bottom


def _slab_strip_loads(floor, audit, data):
    """Integrate original full slab pressures and physical slab self-weight once."""
    from collections import defaultdict
    from math import isclose

    floor_objects = {cell["object"] for cell in floor}
    pressures = defaultdict(dict)
    for row in audit["applied_area_loads"]:
        key = str(row["object"])
        if key not in floor_objects:
            continue
        if row["coordinate_system"].lower() != "global" or row["direction_code"] not in (6, 10):
            raise ValueError("The bay probe requires global vertical area pressure")
        pattern = row["pattern"]
        pressures[key][pattern] = pressures[key].get(pattern, 0.0) + (
            row["value"] if row["direction_code"] == 10 else -row["value"])
    weight = [(r["pattern"], r["multiplier"]) for r in audit["etabs_load_pattern_self_weight_multipliers"]
              if r["multiplier"]]
    if not audit["units_requested"].startswith("kN-m") or len(weight) != 1:
        raise ValueError("A kN-m source audit and one self-weight multiplier are required")
    weight_pattern, multiplier = weight[0]
    loads = defaultdict(float)
    by_pattern = defaultdict(float)
    for cell in floor:
        key = cell["object"]
        if not pressures[key]:
            raise ValueError(f"No uniform pressure assignments for source floor {key}")
        pressure = pressures[key].copy()
        p = cell["properties"]
        pressure[weight_pattern] = pressure.get(weight_pattern, 0) + multiplier * p["thickness"] * p["weight"]
        for pattern, q in pressure.items():
            force = q * cell["area"]
            by_pattern[pattern] += force
            for tag in cell["nodes"]:
                loads[tag] -= force / 4.0

    # An independent full area-per-pattern reconciliation catches duplicated pressures or
    # different source units before extracting the selected cells from that area.
    area_by_object = defaultdict(float)
    for cell in data["shells"]:
        if cell["category"] == "FLOOR":
            area_by_object[cell["object"]] += cell["area"]
    ledger = defaultdict(float)
    for row in data["load_provenance"]:
        if row["component"] == "area_load":
            ledger[row["source"], row["pattern"]] += row["downward_kN"]
    for key, pattern_values in pressures.items():
        for pattern, q in pattern_values.items():
            if not isclose(q * area_by_object[key], ledger["AREA:" + key, pattern], abs_tol=1e-6):
                raise ValueError(f"Source pressure differs from assembled load ledger for AREA:{key} {pattern}")
    return dict(loads), dict(by_pattern)


def _trial_wall_steel(ops, steel):
    from components.validation.parameter_studies import MPF

    ops.uniaxialMaterial("SteelMPF", 1, *(steel[k] * (1000.0 if k in ("fyp", "fyn", "E0") else 1) for k in MPF))


def _trial_wall_material(ops, assignment, property_name):
    from components.validation.parameter_studies import CM

    concrete = assignment["wall_concrete"]
    steel = assignment["wall_steel"]
    fsam = assignment["fsam"]
    ratios, = [row["reinforcement"] for row in assignment["wall_regions"]
               if row["property"] == property_name]
    _trial_wall_steel(ops, steel)
    ops.uniaxialMaterial("ConcreteCM", 2, *(concrete[k] * (1000.0 if k in ("fpcc", "Ec", "ft") else 1) for k in CM))
    ops.nDMaterial("FSAM", 3, 0.0, 1, 1, 2, ratios["fsam_rouX_horizontal"],
                   ratios["fsam_rouY_vertical"], fsam["nu"], fsam["alpha"])


def _check_newmark(rows, channels):
    """Numerical consistency only. Never smooth, replace or resample accepted accelerations.

    [REF OpenSees Newmark average acceleration and UniformExcitation relative response]
    https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html
    https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html
    """
    import math

    if len(rows) < 2 or not channels:
        raise ValueError("Newmark check requires recorded translations and at least one step")
    peak_a = peak_u = peak_ground = 0.
    previous = None
    for row in rows:
        if previous is not None:
            h = row["time_s"] - previous["time_s"]
            if not math.isfinite(h) or h <= 0:
                raise ValueError("Invalid Newmark history clock")
        for name in channels:
            accel = name + "_relative_accel_m_s2"
            ground = row["ground_Accel" + name[-1] + "_m_s2"]
            gap = abs(row[name + "_absolute_accel_m_s2"] - (row[accel] + ground))
            if not gap <= 1e-10:
                raise ValueError(f"Inconsistent absolute acceleration at {name}, t={row['time_s']}")
            peak_ground = max(peak_ground, gap)
            if previous is None:
                continue
            velocity = name + "_velocity_m_s"
            v, v0 = row[velocity], previous[velocity]
            delta_a = abs(2*(v-v0)/h - previous[accel] - row[accel])
            delta_u = abs(row[name+"_m"] - previous[name+"_m"] - .5*h*(v+v0))
            # Arithmetic checks on full-precision kN-m-s output, not response acceptance limits.
            if not (delta_a <= 1e-7 and delta_u <= 1e-10):
                raise ValueError(f"Inconsistent Newmark kinematics at {name}, t={row['time_s']}")
            peak_a, peak_u = max(peak_a, delta_a), max(peak_u, delta_u)
        previous = row
    # Recovered Kobe steps can satisfy every identity and still diverge between grids.
    retry = next((r["time_s"] for r in rows if r.get("step_failed_attempts_total", 0) > 0), None)
    return dict(first_accepted_after_retry_s=retry,
                review="REPLAY_FROM_START_WITH_SMALLER_STEPS_BEFORE_RETRY" if retry is not None
                       else "INDEPENDENT_STEP_REFINEMENT_REQUIRED",
                max_acceleration_mismatch_m_s2=peak_a, max_displacement_mismatch_m=peak_u,
                max_absolute_conversion_error_m_s2=peak_ground, checked_steps=len(rows)-1,
                checked_channels=len(channels), accuracy_verified=False)


def _building_w42(ops, data):
    """[REF L189 Lee (2022), §2.6, Tables 2-17 and 2-19] Storey 17 only."""
    from components.model.lintel_beam_hinge import ELEMENT_TAG_BASE, RIGID_LINK_TAG_BASE
    coords, panels, _, _, _, top, bottom = _case3_strip(data)
    for node in top + bottom:
        owners = [g["storey_number"] for g in data["diaphragms"] if node in g["slave_node_tags"]]
        if owners != ([17] if node in top else []) or str(node) in data.get("supports", {}):
            raise ValueError("W42 diaphragm or support membership changed")
    prop = panels[0]["properties"]
    if panels[1]["properties"] != prop:
        raise ValueError("W42 panel properties differ")
    start = ELEMENT_TAG_BASE + 1
    springs, factor = _case3_beam(ops, coords, top, bottom, prop, max(ops.getNodeTags()) + 1,
                                 start, building=True)
    labels = {}
    for tag in [start, start + 1, *springs, *range(RIGID_LINK_TAG_BASE, RIGID_LINK_TAG_BASE + 6)]:
        kind = ("LINTEL_SHEAR_HINGE" if tag in springs else
                "LINTEL_RIGID_LINK" if tag >= RIGID_LINK_TAG_BASE else "LINTEL_BEAM")
        labels[tag] = dict(source_object="831", category=kind, nodes=list(ops.eleNodes(tag)),
                           property="Pinching4" if tag in springs else "elasticBeamColumn",
                           flexural_factor=factor if kind == "LINTEL_BEAM" else None,
                           status="W42_STOREY_17_LEE_RESEARCH_ONLY")
    return labels


def _case3_beam(ops, coords, top, bottom, properties, first_node, first_element, *, building=False, research_tag_offset=0):
    """Two Lee shear springs in series, with a retained central slab load node."""
    from components.sections.definitions import rectangular_torsion_J
    from components.sections.verified_source_values import value

    left, right, center, mid_left, mid_right = range(first_node, first_node + 5)
    level = (coords[top[1]][2] + coords[bottom[1]][2]) / 2.0
    for node, original in ((left, top[0]), (right, top[2]), (center, top[1]),
                           (mid_left, top[1]), (mid_right, top[1])):
        ops.node(node, *coords[original][:2], level)
    transf, material = 1 + research_tag_offset, 4 + research_tag_offset
    if building:
        # [REF OpenSees Transformation handler] Floor nodes are diaphragm slaves.
        # Use massless offsets, including the lower midpoint with its original mass/load.
        from components.model.lintel_beam_hinge import (
            TRANSF_TAG_BASE, MATERIAL_TAG_BASE, RIGID_LINK_TAG_BASE, RIGID_AREA_M2, RIGID_INERTIA_M4)
        transf, material = TRANSF_TAG_BASE, MATERIAL_TAG_BASE
        ops.geomTransf("Linear", transf + 1, 1., 0., 0.)
        elastic = properties["E"]
        shear = elastic / (2 * (1 + properties["nu"]))
        for i, axis in enumerate((left, center, right)):
            for j, pair in enumerate(((bottom[i], axis), (axis, top[i]))):
                ops.element("elasticBeamColumn", RIGID_LINK_TAG_BASE + 2*i + j, *pair,
                            RIGID_AREA_M2, elastic, shear, *([RIGID_INERTIA_M4]*3), transf + 1)
    else:
        for retained, constrained in ((left, top[0]), (left, bottom[0]), (right, top[2]),
                                      (right, bottom[2]), (center, top[1])):
            ops.rigidLink("beam", retained, constrained)
    for node in (mid_left, mid_right):
        ops.equalDOF(center, node, 1, 2, 4, 5, 6)
    depth = coords[top[1]][2] - coords[bottom[1]][2]
    span = coords[top[2]][0] - coords[top[0]][0]
    thick, elastic, nu = (properties[key] for key in ("thickness", "E", "nu"))
    bending = value("lee2022.flexure_coefficient", "1") * span / depth
    ops.geomTransf("Linear", transf, 0.0, 1.0, 0.0)  # local z is global Y
    ops.uniaxialMaterial("Pinching4", material, *lee_pinching4_arguments(half_span_slip=True))
    tags = tuple(range(first_element, first_element + 4))
    for tag, i, j in ((tags[0], left, mid_left), (tags[1], mid_right, right)):
        ops.element("elasticBeamColumn", tag, i, j, thick * depth, elastic, elastic / (2 * (1 + nu)),
                    rectangular_torsion_J(thick, depth), depth * thick**3 / 12,
                    bending * thick * depth**3 / 12, transf)
    for tag, i, j in ((tags[2], mid_left, center), (tags[3], center, mid_right)):
        ops.element("zeroLength", tag, i, j, "-mat", material, "-dir", 3)
    return tags[2:], bending


def _solve_slab_strip(ops, strip, config, assignment, loads, *, separate, tolerance):
    from math import dist, sqrt

    coords, lintel, floor, piers, cuts, top, bottom = strip
    wall = piers["pier_left"] + piers["pier_right"] + ([] if separate else lintel)
    shell_nodes = sorted({n for e in floor + wall for n in e["nodes"]})
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n in shell_nodes:
        ops.node(n, *coords[n])
    for n in sorted({n for group in cuts.values() for n in group}):
        ops.fix(n, 1, 1, 1, 1, 1, 1)
    p = lintel[0]["properties"]
    if assignment["wall_boundary_mapping"] or any(e["properties"]["property"] != p["property"] for e in wall):
        raise ValueError("This trial supports homogeneous archived FSAM web panels only")
    _trial_wall_material(ops, assignment, p["property"])
    fibers = int(config.get("wall_macro_fibers", 5))
    for tag, e in enumerate(wall, 1):
        nodes = e["nodes"]
        widths = [dist(coords[nodes[0]], coords[nodes[1]]) / fibers] * fibers
        ops.element("E_SFI_MVLEM_3D", tag, *nodes, fibers, "-thick", *([p["thickness"]] * fibers),
                    "-width", *widths, "-mat", *([3] * fibers), "-Density", 0.0)
    root = sqrt(config["slab_bending_factor"])
    slab_elements = {}
    for tag, e in enumerate(floor, 1 + len(wall)):
        props = e["properties"]
        ops.section("ElasticMembranePlateSection", tag, props["E"] / root, props["nu"],
                    root * props["thickness"], 0.0)
        ops.element("ShellMITC4", tag, *e["nodes"], tag)
        slab_elements[tag] = e["nodes"]

    hinge_tags, bending = ((), None)
    if separate:
        hinge_tags, bending = _case3_beam(ops, coords, top, bottom, p,
                                         max(shell_nodes) + 1, max(slab_elements) + 1)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", tolerance, 40)
    ops.algorithm("Newton")
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n, z in loads.items():
        ops.load(n, 0.0, 0.0, z, 0.0, 0.0, 0.0)
    ops.integrator("LoadControl", 0.1)
    ops.analysis("Static")
    iterations = []
    for step in range(10):
        if ops.analyze(1) != 0:
            raise RuntimeError(f"Bay gravity failed at step {step + 1}, separate={separate}, tol={tolerance}")
        iterations.append(ops.testIter())
    ops.reactions()
    reactions = {name: {n: list(ops.nodeReaction(n)) for n in nodes} for name, nodes in cuts.items()}
    bearing = {name: sum(r[2] for r in group.values()) for name, group in reactions.items()}
    delivery = dict.fromkeys(top, 0.0)
    for elem, nodes in slab_elements.items():
        forces = ops.eleForce(elem)
        for i, n in enumerate(nodes):
            if n in delivery:
                delivery[n] += forces[6 * i + 2]
    delivery = {n: z - loads[n] for n, z in delivery.items()}
    applied = -sum(loads.values())
    return dict(tolerance=tolerance, iterations_by_step=iterations, beam_flexural_factor=bending,
                Fz_kN_by_cut=bearing, reactions_kN_kNm=reactions, applied_down_kN=applied,
                slab_to_lintel_edge_kN=delivery, global_Fz_error_kN=sum(bearing.values()) - applied,
                interface_Fz_error_kN=sum(delivery.values()) - bearing["pier_left"] - bearing["pier_right"],
                edge_Uz_m={n: ops.nodeDisp(n, 3) for n in top},
                hinge_end_1_Fz_kN={tag: ops.eleForce(tag, 3) for tag in hinge_tags})


def case3_slab_transfer(folder, material_assignment):
    """[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]

    Run the two source-mesh bay alternatives against the same local 1D+1L slab load."""
    from hashlib import sha256
    from pathlib import Path
    import openseespy.opensees as ops

    root = Path(folder)
    paths = [root / name for name in ("OpenSees_Complete_Model_Data_V118.json",
                                     "OpenSees_Complete_Model_Config_V118.json",
                                     "OpenSees_Load_Conversion_Audit.json")]
    paths.append(Path(material_assignment))
    raw = [p.read_bytes() for p in paths]
    data, config, audit, assignment = (json.loads(b) for b in raw)
    digests = [sha256(b).hexdigest() for b in raw]
    if data["config_sha256"] != digests[1]:
        raise ValueError("The selected model JSON and slab configuration do not match")
    if assignment["serialized_model_sha256"] != digests[0]:
        raise ValueError("Wall material assignment is not bound to the selected model JSON")
    strip = _case3_strip(data)
    loads, by_pattern = _slab_strip_loads(strip[2], audit, data)
    results = {}
    try:
        for tolerance in (1e-6, 1e-5):
            results[str(tolerance)] = {
                name: _solve_slab_strip(ops, strip, config, assignment, loads,
                                        separate=separate, tolerance=tolerance)
                for name, separate in (("existing_E_SFI_panels", False), ("separate_Pinching4_beam", True))
            }
    finally:
        ops.wipe()
    return dict(scope="CASE_3_W42_STATIC_SLAB_STRIP_RESEARCH_ONLY", units="kN-m-s",
                source_sha256={p.name: digest for p, digest in zip(paths, digests)},
                included_floor_source_objects=sorted({e["object"] for e in strip[2]}),
                slab_area_m2=sum(e["area"] for e in strip[2]), slab_down_kN_by_pattern=by_pattern,
                retained_slab_node_tags=strip[5], fixed_cut_nodes=strip[4], solver=ops.version(),
                results=results)


def _main():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case3-model", type=Path)
    parser.add_argument("--material-assignment", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.case3_model:
        if not args.material_assignment or not args.output:
            parser.error("--case3-model requires --material-assignment and --output")
        result = case3_slab_transfer(args.case3_model, args.material_assignment)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
    else:
        print(json.dumps(run_all(), indent=1))


if __name__ == "__main__":
    _main()
