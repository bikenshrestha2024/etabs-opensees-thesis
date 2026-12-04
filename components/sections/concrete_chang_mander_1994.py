"""Concrete stress-strain basis of Chang and Mander (1994), the source of the OpenSees Concrete07 and ConcreteCM family, for comparison only.

Covers the monotonic Tsai-form curve for unconfined concrete (Eqs. 3-17, 3-42 to 3-45, 3-128), tensile strength (Eqs. 3-83 to 3-85), the Vecchio-Collins Model B
softening factor (Eq. 3-89) and the confinement strength relations (Eqs. 3-47, 3-73 to 3-81). The scanned report was read through OCR: values are those
the OCR returned clearly and that reproduce independently (psi and MPa forms agree); the dynamic factor (Eq. 3-90) and the cyclic compression and tension unloading regression (Eqs. 3-150 to 3-169) are added below; the rule-by-rule state machine of Sec. 3.9 and the remaining chapters are not.
Nothing here is applied to the building model. [REF L060 Chang and Mander 1994, NCEER-94-0006]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v

_PSI_PER_MPA = 145.0377


def _k(name: str) -> float:
    return _v.value("chang_mander1994." + name)


def initial_modulus(fc_mpa: float) -> float:
    """Ec = 8200 f'c^0.375 (MPa). [REF L060 Eq. 3-43]"""
    return _k("unconfined.Ec_coeff_mpa") * fc_mpa ** _k("unconfined.Ec_exponent")


def secant_modulus_045(fc_mpa: float) -> float:
    """E045 = 7200 f'c^0.375 (MPa), secant to 0.45 f'c. [REF L060 Eq. 3-42]"""
    return _k("unconfined.E045_coeff_mpa") * fc_mpa ** _k("unconfined.Ec_exponent")


def strain_at_peak(fc_mpa: float) -> float:
    """eps_c = (f'c in psi)^(1/4) / 4000, evaluated from the MPa strength. [REF L060 Eq. 3-44]"""
    return (fc_mpa * _PSI_PER_MPA) ** 0.25 / _k("unconfined.eps_c.psi_divisor")


def tsai_n(fc_mpa: float) -> float:
    """n = Ec eps_c / f'c of Tsai's equation. [REF L060 Eq. 3-128]"""
    return initial_modulus(fc_mpa) * strain_at_peak(fc_mpa) / fc_mpa


def tsai_r(fc_mpa: float) -> float:
    """r = f'c/5.2 - 1.9 (MPa) for unconfined concrete; the psi form f'c/750 - 1.9 gives the same value. [REF L060 Eq. 3-45]"""
    return fc_mpa / _k("unconfined.r.mpa_divisor") - _k("unconfined.r.offset")


def tsai_stress(strain: float, fc_mpa: float, eps_c: float | None = None, n: float | None = None, r: float | None = None) -> float:
    """f = f'c n x / (1 + (n - r/(r-1)) x + x^r/(r-1)), x = strain/eps_c (Tsai's equation, passes through the peak with zero slope). [REF L060 Eq. 3-17, 3-124 to 3-126]"""
    e0 = strain_at_peak(fc_mpa) if eps_c is None else eps_c
    nn = tsai_n(fc_mpa) if n is None else n
    rr = tsai_r(fc_mpa) if r is None else r
    x = strain / e0
    return fc_mpa * nn * x / (1.0 + (nn - rr / (rr - 1.0)) * x + x ** rr / (rr - 1.0))


def tensile_strength(fc_mpa: float, basis: str = "collins_mitchell") -> float:
    """ft = 0.33 sqrt(f'c) (Collins and Mitchell, softened-truss) or 0.5 sqrt(f'c) (Carreira and Chu), MPa. [REF L060 Eqs. 3-84, 3-85]"""
    key = {"collins_mitchell": "tension.ft_collins_mitchell_mpa", "carreira_chu": "tension.ft_carreira_chu_mpa"}[basis]
    return _k(key) * math.sqrt(fc_mpa)


def softening_factor_model_b(eps1_over_eps0: float) -> float:
    """beta = 1 / (1 + Kc), Kc = 0.27 (eps1/eps0 - 0.37), Vecchio and Collins 1993 Model B, applied to strength only; adopted by the report. [REF L060 Eq. 3-89]"""
    kc = _k("softening.model_B.k_coeff") * (eps1_over_eps0 - _k("softening.model_B.k_offset"))
    return 1.0 / (1.0 + max(kc, 0.0))


def mander_K_symmetric(x: float) -> float:
    """Symmetric triaxial confinement coefficient K = f'cc/f'c = -1.254 + 2.254 sqrt(1 + 7.94 x) - 2 x, x = fl/f'c. [REF L060 Eq. 3-73]"""
    return _k("confinement.mander_K_const") + _k("confinement.mander_K_a") * math.sqrt(1.0 + _k("confinement.mander_K_b") * x) - _k("confinement.mander_K_c") * x


def balmer_K(x: float) -> float:
    """Balmer: f'cc/f'c = (1 + 9.175 x)^0.73. [REF L060 Eq. 3-47]"""
    return (1.0 + _k("confinement.balmer_coeff") * x) ** _k("confinement.balmer_exponent")


def richart_K(x: float) -> float:
    """Richart et al.: f'cc/f'c = 1 + 4.1 x. [REF L060 Eq. 3-75]"""
    return 1.0 + _k("confinement.richart_k1") * x


def confined_peak_strain(eps_co: float, k1: float, x: float, k2_over_k1: float | None = None) -> float:
    """eps_cc = eps_co (1 + k2 x), k2 = 5 k1 (Richart et al.); Zahn et al. found 1.7 to 5 k1 for high-strength hoops and 3 was used. [REF L060 Eq. 3-81]"""
    ratio = _k("confinement.k2_over_k1") if k2_over_k1 is None else k2_over_k1
    return eps_co * (1.0 + ratio * k1 * x)


# ---- dynamic strength factor and cyclic unloading regression (Sec. 3.7, 3.9)
def dynamic_strength_factor(fc_mpa: float, strain_rate: float) -> float:
    """Df = f'cd/f'c = (1+|rate/(0.035 f'c^2)|^(1/6)) / (1+|1e-5/(0.035 f'c^2)|^(1/6)), f'c in MPa, rate in 1/s. [REF L060 Eq. 3-90]"""
    scale = _k("concrete.dynamic.rate_scale_coeff") * fc_mpa ** 2
    e = _k("concrete.dynamic.exponent")
    return (1.0 + abs(strain_rate / scale) ** e) / (1.0 + abs(_k("concrete.dynamic.rate_quasistatic") / scale) ** e)


def compression_unloading(e_un: float, f_un: float, e_cc: float, e_c: float) -> dict:
    """Unloading from the compression envelope at (e_un, f_un), magnitudes. Returns Esec, Epl, df, de, e_pl, f_new, E_new, e_re. [REF L060 Eq. 3-150 to 3-157]"""
    xu = abs(e_un / e_cc)
    e_sec = e_c * (abs(f_un / (e_c * e_cc)) + _k("concrete.cyclic.comp.sec_offset")) / (xu + _k("concrete.cyclic.comp.sec_offset"))
    e_pl = _k("concrete.cyclic.comp.Epl_coeff") * e_c * math.exp(_k("concrete.cyclic.comp.Epl_exp") * xu)
    df = _k("concrete.cyclic.comp.df_coeff") * f_un * math.sqrt(xu)
    de = e_un / (_k("concrete.cyclic.comp.de_den_const") + _k("concrete.cyclic.comp.de_den_slope") * xu)
    eps_pl = e_un - f_un / e_sec
    f_new = f_un - df
    return {"E_sec": e_sec, "E_pl": e_pl, "df": df, "de": de, "e_pl": eps_pl, "f_new": f_new, "E_new": f_new / (e_un - eps_pl), "e_re": e_un + de}


def tension_unloading(e_un: float, f_un: float, e_o: float, e_t: float, e_c: float) -> dict:
    """Unloading from the tension envelope at (e_un, f_un); e_o = shifted origin, e_t = strain at peak tension stress. [REF L060 Eq. 3-160 to 3-167]"""
    xu = abs((e_un - e_o) / e_t)
    e_sec = e_c * (abs(f_un / (e_c * e_t)) + _k("concrete.cyclic.tens.sec_offset")) / (xu + _k("concrete.cyclic.tens.sec_offset"))
    e_pl = e_c / (xu ** _k("concrete.cyclic.tens.Epl_exponent") + 1.0)
    df = _k("concrete.cyclic.tens.df_coeff") * f_un
    de = _k("concrete.cyclic.tens.de_coeff") * e_un
    eps_pl = e_un - f_un / e_sec
    f_new = f_un - df
    return {"E_sec": e_sec, "E_pl": e_pl, "df": df, "de": de, "e_pl": eps_pl, "f_new": f_new, "E_new": f_new / (e_un - eps_pl), "e_re": e_un + de}


def transition_curve_stress(e: float, e_i: float, f_i: float, e_f: float, f_f: float, slope_i: float, slope_f: float) -> float:
    """f = fI + (e-eI)[E_I + A|e-eI|^R], R = (E_F-E_SEC)/(E_SEC-E_I), A = (E_SEC-E_I)/|eF-eI|^R. [REF L060 Eq. 3-145 to 3-149]"""
    if e == e_i:
        return f_i
    e_sec = (f_f - f_i) / (e_f - e_i)
    r = (slope_f - e_sec) / (e_sec - slope_i)
    a = (e_sec - slope_i) / abs(e_f - e_i) ** r
    return f_i + (e - e_i) * (slope_i + a * abs(e - e_i) ** r)


# ---- L060 complete-read additions (2026-12-04). Review forms (Sec. 3.2), confinement mechanics (Sec. 3.4), partial loops (Sec. 3.8.2.1-2), energy balance (Sec. 3.11).
# All constants come from the registry; comparison only, nothing is applied to the building model.
_DOC = "docs/source/components/sections/concrete_chang_mander_1994.py.md"


def saenz_stress(x: float, n: float) -> float:
    """Saenz (Eq. 3-8): y = f/f'c = n x / (1 + (n-2) x + x^2), x = eps/eps'c, n = Ec eps'c/f'c; the Tsai form with r = 2. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-8]"""
    return n * x / (1.0 + (n - 2.0) * x + x * x)


def popovics_stress(x: float, n: float) -> float:
    """Popovics (Eq. 3-12): y = n x / (n - 1 + x^n); equals Tsai with r = n and Tsai n = n/(n-1). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-12]"""
    return n * x / (n - 1.0 + x ** n)


def tulin_gerstle_stress(x: float) -> float:
    """Tulin and Gerstle (Eq. 3-10): y = 3 x / (2 + x^3). This is Popovics with n = 3 (Tsai n = 1.5), not Saenz Eq. 3-8 as the report text says (documented discrepancy). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-10]"""
    return 3.0 * x / (2.0 + x ** 3)


def kabaila_stress(x: float) -> float:
    """Kabaila (Eq. 3-6): y = 2x - 1.189 x^2 + 0.1763 x^3 + 0.0027 x^4; peaks at x = 1.1333, not at 1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-6]"""
    return (_k("review.forms.kabaila_a1") * x - _k("review.forms.kabaila_a2") * x ** 2
            + _k("review.forms.kabaila_a3") * x ** 3 + _k("review.forms.kabaila_a4") * x ** 4)


def mirza_hsu_stress(x: float) -> float:
    """Mirza and Hsu (Eq. 3-13): ascending sin(pi x/2) + 0.2 x (x-1)(e^(1-x) - 1) for x <= 1, quartic for 1 < x <= 3.4, zero beyond (not stated; returned as the end value). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-13]"""
    if x <= 1.0:
        return math.sin(math.pi * x / 2.0) + _k("review.forms.mirza_hsu_a") * x * (x - 1.0) * (math.exp(1.0 - x) - 1.0)
    xx = min(x, _k("review.forms.mirza_hsu_x_end"))
    return (_k("review.forms.mirza_hsu_b0") + _k("review.forms.mirza_hsu_b1") * xx - _k("review.forms.mirza_hsu_b2") * xx ** 2
            + _k("review.forms.mirza_hsu_b3") * xx ** 3 - _k("review.forms.mirza_hsu_b4") * xx ** 4)


_EC_FORMS = ("aci1956", "aci_asce323", "jensen", "lyse", "pauw", "aci_sqrt", "pauw2", "pauw3", "saenz", "carrasquillo", "klink")


def ec_review_mpa(name: str, fc_mpa: float, w_pcf: float | None = None) -> float:
    """Initial-modulus review formulas of Sec. 3.2.2 (Eqs. 3-18 to 3-28) in MPa; psi forms are evaluated with f'c and w converted, w default 145 pcf. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-18 to 3-28]"""
    w = _k("review.Ec.reference_unit_weight_pcf") if w_pcf is None else w_pcf
    fpsi = fc_mpa * _PSI_PER_MPA
    if name == "aci1956":
        return _k("review.Ec.aci1956_slope") * fc_mpa
    if name == "aci_asce323":
        return _k("review.Ec.aci_asce323_const") + _k("review.Ec.aci_asce323_slope") * fc_mpa
    if name == "jensen":
        return _k("review.Ec.jensen_num") / (1.0 + _k("review.Ec.jensen_fc_ref") / fc_mpa)
    if name == "lyse":
        return _k("review.Ec.lyse_const") + _k("review.Ec.lyse_slope") * fc_mpa
    if name == "aci_sqrt":
        return _k("review.Ec.aci_sqrt") * math.sqrt(fc_mpa)
    if name == "saenz":
        s = math.sqrt(fc_mpa)
        return _k("review.Ec.saenz_num") * s / (1.0 + _k("review.Ec.saenz_den") * s)
    if name == "carrasquillo":
        return _k("review.Ec.carrasquillo_sqrt") * math.sqrt(fc_mpa) + _k("review.Ec.carrasquillo_const")
    psi = {
        "pauw": lambda: _k("review.Ec.pauw_w_coeff") * w ** _k("review.Ec.pauw_w_exp") * math.sqrt(fpsi),
        "pauw2": lambda: _k("review.Ec.pauw2_coeff") * w ** _k("review.Ec.pauw2_w_exp") * fpsi ** _k("review.Ec.pauw2_f_exp"),
        "pauw3": lambda: _k("review.Ec.pauw3_coeff") * w ** _k("review.Ec.pauw3_w_exp") * fpsi ** _k("review.Ec.pauw3_f_exp"),
        "klink": lambda: _k("review.Ec.klink_coeff") * w ** _k("review.Ec.klink_w_exp") * math.sqrt(fpsi),
    }[name]
    return psi() / _PSI_PER_MPA


def klink_unit_weight_pcf(fc_mpa: float) -> float:
    """w = 98.55 f'c^0.0489 (pcf, f'c psi), used with Eq. 3-28 to obtain the Chang-Mander Ec. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-41]"""
    return _k("review.Ec.klink_w_coeff") * (fc_mpa * _PSI_PER_MPA) ** _k("review.Ec.klink_w_f_exp")


def eps_peak_review(name: str, fc_mpa: float) -> float:
    """Strain-at-peak review formulas of Sec. 3.2.3 (Eqs. 3-29 to 3-35), f'c in MPa. Saenz uses the psi form (the printed MPa form is inconsistent). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-29 to 3-35]"""
    if name == "park_paulay":
        return _k("review.eps.park_paulay_constant")
    if name == "saenz":
        q = (fc_mpa * _PSI_PER_MPA) ** 0.25
        return (_k("review.eps.saenz_a_psi") - q) * q * _k("review.eps.saenz_scale")
    if name == "ros":
        return _k("review.eps.ros_const") + _k("review.eps.ros_slope_mpa") * fc_mpa
    if name == "brandtzaeg":
        return fc_mpa / (_k("review.eps.brandtzaeg_const") + _k("review.eps.brandtzaeg_slope") * fc_mpa)
    if name == "jager":
        return _k("review.eps.jager_mpa") * math.sqrt(fc_mpa)
    if name == "hungarian":
        return fc_mpa / (_k("review.eps.hungarian_const") + _k("review.eps.hungarian_slope") * fc_mpa)
    if name == "carreira_chu":
        return _k("review.eps.carreira_chu_const") + _k("review.eps.carreira_chu_slope") * fc_mpa
    if name == "sulayfani":
        return _k("review.eps.sulayfani_coeff") * fc_mpa ** _k("review.eps.sulayfani_exp")
    raise KeyError(name)


def confined_circular_effectiveness(s_clear: float, ds: float, rho_cc: float, spiral: bool = False) -> float:
    """ke = (1 - 0.5 s'/ds)^k / (1 - rho_cc), k = 2 for circular hoops and 1 for spirals; ds = hoop diameter, s' clear spacing. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-59 to 3-62]"""
    k = _k("confinement.effective_area.arching_exponent_spiral" if spiral else "confinement.effective_area.arching_exponent_hoops")
    return (1.0 - _k("confinement.effective_area.clear_spacing_factor") * s_clear / ds) ** k / (1.0 - rho_cc)


def confined_rect_effectiveness(bc: float, dc: float, clear_widths: list[float], s_clear: float, rho_cc: float) -> float:
    """ke = Ae/Acc, Ae = (bc dc - sum w'^2/6)(1 - 0.5 s'/bc)(1 - 0.5 s'/dc), Acc = bc dc (1 - rho_cc). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-65 to 3-69]"""
    half = _k("confinement.effective_area.clear_spacing_factor")
    ae = (bc * dc - sum(w * w for w in clear_widths) / _k("confinement.effective_area.rect_divisor")) * (1.0 - half * s_clear / bc) * (1.0 - half * s_clear / dc)
    return ae / (bc * dc * (1.0 - rho_cc))


def surface_A(r: float) -> float:
    """A(r) = 6.8886 - (0.6069 + 17.275 r) exp(-4.989 r), r = fl1/fl2 <= 1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70d]"""
    return _k("confinement.surface.A0") - (_k("confinement.surface.A1") + _k("confinement.surface.A2") * r) * math.exp(-_k("confinement.surface.A3") * r)


def surface_B(r: float) -> float:
    """B(r) = 4.5/((5/A)(0.9849 - 0.6306 exp(-3.8939 r)) - 0.1) - 5. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70e]"""
    a = surface_A(r)
    b1 = _k("confinement.surface.B1")
    return _k("confinement.surface.B0") / ((b1 / a) * (_k("confinement.surface.B2") - _k("confinement.surface.B3") * math.exp(-_k("confinement.surface.B4") * r)) - _k("confinement.surface.B5")) - b1


def confined_strength_ratio_approx(x: float, r: float = 1.0) -> float:
    """K = f'cc/f'c = 1 + A x (0.1 + 0.9/(1 + B x)), x = fl1/f'c, r = fl1/fl2: the report's approximation of the five-parameter failure surface. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70]"""
    a, b = surface_A(r), surface_B(r)
    return 1.0 + a * x * (_k("confinement.surface.K0") + _k("confinement.surface.K1") / (1.0 + b * x))


def k1_from_ratio(k_ratio: float, x: float) -> float:
    """k1 = (K - 1)/x so that K = 1 + k1 x (Richart-type form, Eqs. 3-74 and 3-76). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-74, 3-76]"""
    return (k_ratio - 1.0) / x


def confined_descending_drop(k_ratio: float, d_fc: float) -> float:
    """Dfcc = K Dfc (0.8/K^5 + 0.2): drop of the confined stress below its peak at the point where the unconfined drop is Dfc; equals Dfc at K = 1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-82]"""
    return k_ratio * d_fc * (_k("confinement.descending.drop_coeff") / k_ratio ** _k("confinement.descending.drop_power") + _k("confinement.descending.drop_const"))


def softening_model_1986(eps1_over_eps0: float) -> float:
    """beta = 1/(0.80 + 0.34 eps1/eps0) (Vecchio and Collins 1986); beta = 1 is not imposed. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89b]"""
    return 1.0 / (_k("softening.model_1986.a") + _k("softening.model_1986.b") * eps1_over_eps0)


def softening_mikame(eps1_over_eps0: float) -> float:
    """beta = 1/(0.27 + 0.96 (eps1/eps0)^0.167) (Mikame et al.). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89e]"""
    return 1.0 / (_k("softening.mikame.a") + _k("softening.mikame.b") * eps1_over_eps0 ** _k("softening.mikame.p"))


def tension_vecchio_collins(eps_t: float, ft: float, eps_cr: float) -> float:
    """Tensile stress beyond cracking, f = ft/(1 + sqrt(500 eps_t)) (a1 = a2 = 1); ascending branch f = Ec eps_t for eps_t <= eps_cr is the caller's. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-86]"""
    return ft / (1.0 + math.sqrt(_k("tension.vecchio_collins.sqrt_coeff") * eps_t)) if eps_t > eps_cr else 0.0


def partial_unloading_shift(x_un: float, x_ro: float, x_ta: float, dx0: float) -> float:
    """dx1 = (xun - xro)/(xun - xta) dx0, modified returning shift after an incomplete unloading; xre1 = xun + dx1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-91 to 3-98]"""
    return (x_un - x_ro) / (x_un - x_ta) * dx0


def partial_reloading_unloading_point(x_un: float, x_ro: float, x_rb: float, x_re1: float, dx1: float) -> float:
    """dx2 = (xrb - xro)/(xre1 - xro) dx1 and xun2 = xun + dx2, the new unloading abscissa after an incomplete reloading ending at xrb. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-99 to 3-103]"""
    return x_un + (x_rb - x_ro) / (x_re1 - x_ro) * dx1


def unconfined_energy_capacity(fc_mpa: float) -> float:
    """Uco = 0.017 sqrt(f'c) MJ/m3, strain energy per unit volume of unconfined concrete to spalling. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-203]"""
    return _k("energy.Uco_coeff") * math.sqrt(fc_mpa)


def hoop_fracture_energy_density(rho_sh: float) -> float:
    """Usf = rho_sh x 110 MJ/m3 per unit core volume: fracture energy of the hoop steel (16 ksi = 110 MPa). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-205]"""
    return rho_sh * _k("energy.Usf_hoop")


def first_hoop_fracture_strain(rho_sh: float, rho_cc: float, fc_mpa: float, fcc, fsl, eps_max: float = 0.2, steps: int = 400) -> float:
    """Ultimate confined-concrete strain from the energy balance Usf = integral(fcc d eps) - Uco + rho_cc integral(fsl d eps) (Eqs. 3-202 to 3-208). fcc(eps), fsl(eps) are caller-supplied stress functions (MPa); bisection on eps, trapezoid integral. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-208]"""
    target = hoop_fracture_energy_density(rho_sh) + unconfined_energy_capacity(fc_mpa)

    def cap(e: float) -> float:
        h = e / steps
        tot = 0.0
        for i in range(steps):
            a, b = i * h, (i + 1) * h
            tot += 0.5 * h * ((fcc(a) + rho_cc * fsl(a)) + (fcc(b) + rho_cc * fsl(b)))
        return tot

    lo, hi = 0.0, eps_max
    if cap(hi) < target:
        return float("nan")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if cap(mid) < target else (lo, mid)
    return 0.5 * (lo + hi)
