"""Literature-backed steel brace options (single source per option).

[REF L053 Uriz & Mahin (2008), PEER 2008/08, chapter 4 modelling recommendations]
[REF L089 Uriz, Filippou & Mahin (2008), model for cyclic inelastic buckling of steel braces]
[REF L090 Karamanci & Lignos (2014), doi:10.1061/(ASCE)ST.1943-541X.0001011]
[REF components/sections/verified_source_values.py]

Two options, never mixed inside one brace:

``URIZ_MAHIN_PEER_2008_08``
    Force-based fibre brace in corotational geometry: 2 elements per brace (3 or 4 if
    asymmetric buckling is likely), midspan camber 0.05 to 0.1 percent of length,
    10 to 15 fibre layers with 5 near each flange, 3 integration points. Steel02 shape
    parameters are the paper's SPECIMEN example; Fy and E are project inputs. The model does
    NOT capture local buckling or fracture (the paper says so).
``KARAMANCI_LIGNOS_2014``
    Menegotto-Pinto parameters and low-cycle fatigue strain for rectangular HSS, valid only
    inside the paper's calibration domain. Its own element discretisation was not read, so
    this option supplies material and fatigue values only and cannot build the elements.

Nothing here is project calibration or engineering acceptance.
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv

URIZ = "URIZ_MAHIN_PEER_2008_08"
KARAMANCI = "KARAMANCI_LIGNOS_2014"
OPTIONS = (URIZ, KARAMANCI)
SOURCE_LABEL = {URIZ: "L053 Uriz & Mahin 2008 PEER 2008/08 (with L089)",
                KARAMANCI: "L090 Karamanci & Lignos 2014"}
KARAMANCI_R2_NOTE = "fatigue fit has R2 0.49 (wide scatter band); use as an indicator, not a limit"


def _check_option(option):
    if option not in OPTIONS:
        raise ValueError(f"unknown brace option {option!r}; choose one of {OPTIONS}")


def discretisation(*, asymmetric_buckling=False, camber_ratio=None, total_layers=14):
    """Uriz & Mahin brace discretisation. [REF L053 chapter 4]"""
    lo, hi = vsv.value("uriz2008.brace.camber_min"), vsv.value("uriz2008.brace.camber_max")
    camber = lo if camber_ratio is None else float(camber_ratio)
    if not math.isfinite(camber) or not (lo <= camber <= hi):
        raise ValueError(f"camber ratio must lie in [{lo:g}, {hi:g}] of the brace length (Uriz & Mahin)")
    nmin, nmax = int(vsv.value("uriz2008.brace.layers_min")), int(vsv.value("uriz2008.brace.layers_max"))
    flange = int(vsv.value("uriz2008.brace.flange_layers"))
    if int(total_layers) != total_layers or not (nmin <= total_layers <= nmax):
        raise ValueError(f"total fibre layers must be an integer in [{nmin}, {nmax}]")
    if total_layers < 2 * flange:
        raise ValueError("total layers must cover the flange layers on both flanges")
    n_el = vsv.value("uriz2008.brace.n_elements_asymmetric" if asymmetric_buckling else "uriz2008.brace.n_elements")
    return dict(option=URIZ, source=SOURCE_LABEL[URIZ], n_elements=int(n_el), camber_ratio=camber,
                total_layers=int(total_layers), flange_layers_each=flange,
                web_layers=int(total_layers) - 2 * flange,
                integration_points=int(vsv.value("uriz2008.brace.integration_points")),
                captures_local_buckling=False, captures_fracture=False)


def steel02_parameters(fy_mpa, e_mpa):
    """Steel02 card: Fy and E are project inputs, shape parameters the Uriz specimen example.

    Returns MPa; convert to model units at the call site (one place, once).
    [REF L053 chapter 4 OpenSees listing; L089]
    """
    fy, e = float(fy_mpa), float(e_mpa)
    if not (math.isfinite(fy) and math.isfinite(e) and fy > 0 and e > 0):
        raise ValueError("Fy and E must be positive and finite (MPa)")
    g = vsv.value
    return dict(fy_mpa=fy, e_mpa=e, b=g("uriz2008.steel02.b"), R0=g("uriz2008.steel02.R0"),
                cR1=g("uriz2008.steel02.cR1"), cR2=g("uriz2008.steel02.cR2"),
                a1=g("uriz2008.steel02.a1"), a2=g("uriz2008.steel02.a2"),
                a3=g("uriz2008.steel02.a3"), a4=g("uriz2008.steel02.a4"),
                source=SOURCE_LABEL[URIZ],
                note="shape parameters are the paper's 4 in. pipe specimen example, not building values")


def menegotto_pinto_parameters():
    """Karamanci & Lignos Table 1 average for rectangular HSS. [REF L090]"""
    g = vsv.value
    return dict(b=g("karamanci2014.mp.b"), R0=g("karamanci2014.mp.R0"), cR1=g("karamanci2014.mp.cR1"),
                cR2=g("karamanci2014.mp.cR2"), source=SOURCE_LABEL[KARAMANCI])


def fatigue_domain_check(kl_over_r, w_over_t, fy_mpa):
    """Return the list of calibration-domain violations (empty when inside). [REF L090]"""
    g = vsv.value
    checks = (("KL/r", kl_over_r, "klr"), ("w/t", w_over_t, "wt"), ("Fy MPa", fy_mpa, "fy"))
    out = []
    for name, x, k in checks:
        lo, hi = g(f"karamanci2014.domain.{k}_min"), g(f"karamanci2014.domain.{k}_max")
        if not (lo <= float(x) <= hi):
            out.append(f"{name} = {float(x):g} outside {lo:g} to {hi:g}")
    return out


def fatigue_parameters(kl_over_r, w_over_t, fy_mpa, e_mpa, *, allow_outside_domain=False):
    """Coffin-Manson eps0 and m for the OpenSees Fatigue wrapper. [REF L090]

    Refuses a section outside the calibration domain unless explicitly allowed (then flagged).
    """
    vals = (float(kl_over_r), float(w_over_t), float(fy_mpa), float(e_mpa))
    if not all(math.isfinite(v) and v > 0 for v in vals):
        raise ValueError("KL/r, w/t, Fy and E must be positive and finite")
    outside = fatigue_domain_check(vals[0], vals[1], vals[2])
    if outside and not allow_outside_domain:
        raise ValueError("outside the Karamanci-Lignos calibration domain: " + "; ".join(outside))
    g = vsv.value
    eps0 = (g("karamanci2014.fatigue.coeff") * vals[0] ** g("karamanci2014.fatigue.exp_klr")
            * vals[1] ** g("karamanci2014.fatigue.exp_wt")
            * (vals[3] / vals[2]) ** g("karamanci2014.fatigue.exp_efy"))
    return dict(E0=eps0, m=g("karamanci2014.fatigue.m"), outside_domain=outside,
                source=SOURCE_LABEL[KARAMANCI], limitation=KARAMANCI_R2_NOTE)


def define_uriz_fiber_brace(ops, *, node_i, node_j, element_tag_start, section_tag, material_tag,
                            transf_tag, depth_m, width_m, wall_m, fy_mpa, e_mpa,
                            asymmetric_buckling=False, camber_ratio=None, total_layers=14,
                            define_material=True, mid_node_tags=None):
    """Build one brace as force-based fibre elements, Uriz & Mahin arrangement (2D, kN-m).

    Rectangular HSS section; flanges are the faces normal to the buckling (local y) direction.
    Explicit tags are supplied by the caller (no automatic allocation). Camber is a quadratic
    midspan offset applied to the interior nodes, perpendicular to the brace axis. The caller
    must already have created node_i and node_j with ``ops.node`` and a Corotational
    ``geomTransf`` (``transf_tag``). Returns tags and the discretisation record.
    [REF L053 chapter 4; L089]
    """
    d = discretisation(asymmetric_buckling=asymmetric_buckling, camber_ratio=camber_ratio,
                       total_layers=total_layers)
    h, b, t = float(depth_m), float(width_m), float(wall_m)
    if not all(math.isfinite(v) and v > 0 for v in (h, b, t)) or 2 * t >= min(h, b):
        raise ValueError("HSS depth, width and wall must be positive with 2*wall < min(depth, width)")
    xi, yi = ops.nodeCoord(node_i)[:2]
    xj, yj = ops.nodeCoord(node_j)[:2]
    length = math.hypot(xj - xi, yj - yi)
    if length <= 0:
        raise ValueError("brace end nodes coincide")
    n_el = d["n_elements"]
    n_mid = n_el - 1
    if mid_node_tags is None or len(mid_node_tags) != n_mid or len(set(mid_node_tags)) != n_mid:
        raise ValueError(f"supply {n_mid} distinct mid_node_tags (explicit tags, no auto allocation)")
    ex, ey = (xj - xi) / length, (yj - yi) / length
    nx, ny = -ey, ex
    delta = d["camber_ratio"] * length
    for k, tag in enumerate(mid_node_tags, start=1):
        s = k / n_el
        offset = delta * 4.0 * s * (1.0 - s)  # quadratic, peak delta at midspan
        ops.node(tag, xi + ex * s * length + nx * offset, yi + ey * s * length + ny * offset)
    sp = steel02_parameters(fy_mpa, e_mpa)
    if define_material:
        ops.uniaxialMaterial("Steel02", material_tag, sp["fy_mpa"] * 1000.0, sp["e_mpa"] * 1000.0, sp["b"],
                             sp["R0"], sp["cR1"], sp["cR2"], sp["a1"], sp["a2"], sp["a3"], sp["a4"])
    nf, nw = d["flange_layers_each"], d["web_layers"]
    ops.section("Fiber", section_tag)
    # flanges: top and bottom walls, thickness t, spanning the width, nf layers each
    ops.patch("rect", material_tag, 20, nf, -b / 2, h / 2 - t, b / 2, h / 2)
    ops.patch("rect", material_tag, 20, nf, -b / 2, -h / 2, b / 2, -h / 2 + t)
    if nw > 0:  # webs: side walls between the flanges, nw layers along the clear height
        ops.patch("rect", material_tag, 2, nw, -b / 2, -h / 2 + t, -b / 2 + t, h / 2 - t)
        ops.patch("rect", material_tag, 2, nw, b / 2 - t, -h / 2 + t, b / 2, h / 2 - t)
    ops.beamIntegration("Lobatto", section_tag, section_tag, d["integration_points"])
    chain = [node_i, *mid_node_tags, node_j]
    elements = []
    for k in range(n_el):
        tag = element_tag_start + k
        ops.element("forceBeamColumn", tag, chain[k], chain[k + 1], transf_tag, section_tag)
        elements.append(tag)
    return dict(elements=elements, mid_nodes=list(mid_node_tags), section_tag=section_tag,
                material_tag=material_tag, discretisation=d, steel02=sp,
                length_m=length, camber_m=delta,
                limitation="Does not capture local buckling or fracture; Steel02 shape parameters are the paper's specimen example.")
