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


# ------------------------------------------------------------------ L053 full read (2026-12-05): fatigue, BRB, SDOF and FEMA/SAC relations
# Pure functions on the report's own equations, for comparison and for sourcing an OpenSees Fatigue wrapper; none is applied to the building model.
_URIZ_FATIGUE = {"wide_flange": "wf", "hss_brace_reinforced": "hss_reinforced",
                 "hss_net_section_unreinforced": "hss_net_unreinforced",
                 "brb_single_test": "brb_single_test", "rebar_brown_kunnath": "rebar_brown_kunnath"}


def uriz_fatigue_parameters(component):
    """Coffin-Manson (E0, m) for the OpenSees Fatigue wrapper, one Uriz-Mahin calibration per component.

    Components: wide_flange, hss_brace_reinforced, hss_net_section_unreinforced, brb_single_test,
    rebar_brown_kunnath. HSS values come from 6x6x3/8 tubes only, and the BRB value from one test.
    [REF L053 Sec. 5.4, Table 6.16] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    if component not in _URIZ_FATIGUE:
        raise ValueError(f"unknown component {component!r}; choose one of {tuple(_URIZ_FATIGUE)}")
    k = "uriz2008.fatigue." + _URIZ_FATIGUE[component]
    return dict(E0=vsv.value(k + ".eps0"), m=vsv.value(k + ".m"), component=component,
                source=SOURCE_LABEL[URIZ], locator=vsv.get(k + ".eps0").locator,
                limitation="calibrated on limited specimens; not scaled to other sizes or shapes (L053 Sec. 9.3)")


def coffin_manson_cycles_to_failure(strain_range, eps0, m):
    """Nf = (eps_i / eps0)^(1/m), the inverse of Eq. 5.5 eps_i = eps0 Nf^m (strain range peak to peak, as in Appendix A).

    [REF L053 Eq. 5.5, Appendix A] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    x, e0, mm = float(strain_range), float(eps0), float(m)
    if not (x > 0 and e0 > 0 and mm < 0 and math.isfinite(x)):
        raise ValueError("strain range and eps0 must be positive and m negative")
    return (x / e0) ** (1.0 / mm)


def uriz_miner_damage(full_cycle_ranges, half_cycle_ranges, eps0, m):
    """Miner damage DI = sum 1/Nf (full cycles) + sum 0.5/Nf (half cycles); failure at DI >= 1.

    Cycle extraction (the modified rainflow of Sec. 5.3.3) is the caller's or OpenSees' task.
    [REF L053 Eqs. 5.6 to 5.8] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    f = lambda x: 1.0 / coffin_manson_cycles_to_failure(x, eps0, m)
    return sum(f(x) for x in full_cycle_ranges) + 0.5 * sum(f(x) for x in half_cycle_ranges)


def brb_cycles_to_failure_cumulative(mu, cumulative_capacity=None):
    """Constant-amplitude cycles to failure of the conventional BRB rule: capacity / (4 (mu - 1)).

    Capacity defaults to 300 dby. The printed example 300/(4(4-1)) = 25 is ambiguous between 4(mu-1) and mu(mu-1);
    4(mu-1) follows from Tables 6.9 to 6.13 (documented discrepancy).
    [REF L053 Sec. 5.4 p. 124] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    mu = float(mu)
    cap = vsv.value("uriz2008.brb.cumulative_capacity_over_dby") if cumulative_capacity is None else float(cumulative_capacity)
    if not (mu > 1.0 and cap > 0 and math.isfinite(mu)):
        raise ValueError("ductility must exceed 1 and capacity be positive")
    return cap / (4.0 * (mu - 1.0))


def normalized_section_damage(fiber_areas, fiber_damages):
    """D = sum(Ai Di) / Atot with 0 <= Di <= 1. [REF L053 Eq. 8.1] [REF docs/source/components/sections/steel_brace_models.py.md]"""
    a = [float(x) for x in fiber_areas]
    d = [float(x) for x in fiber_damages]
    if len(a) != len(d) or not a or any(x <= 0 for x in a) or any(not (0.0 <= x <= 1.0) for x in d):
        raise ValueError("equal-length areas > 0 and damages in [0, 1] are required")
    return sum(x * y for x, y in zip(a, d)) / sum(a)


def von_mises_web_shear_yield(fy, sigma_axial=0.0):
    """tau_w = sqrt(fy^2 - sigma_w^2) / sqrt(3), any consistent stress unit. [REF L053 Eqs. 6.1, 6.3] [REF docs/source/components/sections/steel_brace_models.py.md]"""
    fy, s = float(fy), float(sigma_axial)
    if not (fy > 0 and abs(s) <= fy):
        raise ValueError("fy must be positive and |sigma| <= fy")
    return math.sqrt(fy * fy - s * s) / math.sqrt(3.0)


def aisc1993_critical_stress(kl_over_r, fy, e):
    """AISC (1993) Fcr as printed: 0.658^(lambda^2) Fy for lambda <= 1.5, 0.877/lambda^2 Fy above, lambda = kl/(pi r) sqrt(Fy/E).

    [REF L053 Eq. 7.1] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    s, fy, e = float(kl_over_r), float(fy), float(e)
    if not (s > 0 and fy > 0 and e > 0):
        raise ValueError("kl/r, Fy and E must be positive")
    lam = s / math.pi * math.sqrt(fy / e)
    return (0.658 ** (lam * lam) if lam <= 1.5 else 0.877 / (lam * lam)) * fy


def sdof_buckling_brace(kl_over_r, period, sd_elastic, r_factor, fcr, e):
    """Chapter 7 SDOF brace sizing: L = Sd E/(R Fcr) (Eq. 7.2b), A = 12 (L / (kl/r))^2 for a square bar (Eq. 7.3b),
    mass = T^2/(4 pi^2) 2 A E / L for two braces (Eq. 7.4). Units must be consistent (report: in, ksi, kip s2/in).

    [REF L053 Eqs. 7.2 to 7.4] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    s, t, sd, r, f, e = map(float, (kl_over_r, period, sd_elastic, r_factor, fcr, e))
    if not all(v > 0 for v in (s, t, sd, r, f, e)):
        raise ValueError("all inputs must be positive")
    length = sd * e / (r * f)
    area = 12.0 * (length / s) ** 2
    return dict(L=length, A=area, mass=t * t / (4.0 * math.pi ** 2) * 2.0 * area * e / length)


def edp_exceedance_probability(im, m, b, sigma, edp_star):
    """P[EDP > edp* | IM] with ln(EDP) = m ln(IM) + b and lognormal dispersion sigma. [REF L053 Eq. 7.7] [REF docs/source/components/sections/steel_brace_models.py.md]"""
    im, sg, x = float(im), float(sigma), float(edp_star)
    if not (im > 0 and sg > 0 and x > 0):
        raise ValueError("IM, sigma and edp* must be positive")
    z = (math.log(x) - (float(m) * math.log(im) + float(b))) / sg
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def fema_sac_factor(beta, *, resistance=False, k=None, b=None):
    """exp(+k/(2b) beta^2) (demand factors gamma, gamma_a with C_B = 1) or exp(-k/(2b) beta^2) (phi_R, phi_U). k = 3, b = 1 by default.

    [REF L053 Eqs. 3.2 to 3.5] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    k = vsv.value("uriz2008.fema_sac.k") if k is None else float(k)
    b = vsv.value("uriz2008.fema_sac.b") if b is None else float(b)
    x = k / (2.0 * b) * float(beta) ** 2
    return math.exp(-x if resistance else x)


def fema_sac_confidence(median_demand, median_capacity, gamma, gamma_a, phi, beta_ut, *, k=None, b=None):
    """lambda = gamma gamma_a D / (phi C) (Eq. 3.1); KX = k beta_UT/(2b) - ln(lambda)/(b beta_UT) (Eq. 3.6); confidence = Phi(KX).

    [REF L053 Eqs. 3.1, 3.6] [REF docs/source/components/sections/steel_brace_models.py.md]
    """
    k = vsv.value("uriz2008.fema_sac.k") if k is None else float(k)
    b = vsv.value("uriz2008.fema_sac.b") if b is None else float(b)
    d, c, g, ga, p, bu = map(float, (median_demand, median_capacity, gamma, gamma_a, phi, beta_ut))
    if not all(v > 0 for v in (d, c, g, ga, p, bu)):
        raise ValueError("all inputs must be positive")
    lam = g * ga * d / (p * c)
    kx = k * bu / (2.0 * b) - math.log(lam) / (b * bu)
    return dict(**{"lambda": lam}, KX=kx, confidence=0.5 * math.erfc(-kx / math.sqrt(2.0)))
