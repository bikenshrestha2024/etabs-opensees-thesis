"""Exact Mander comparison-kernel regression; not native material qualification."""

import math
import random
import struct

import pytest

from components.sections import mander_confinement as mc


FIXTURES = [
    (0.012, 24.0, 36.0, 0.006, 27000.0, 0.02, 500.0, 200000.0),
    (0.018, 32.0, 44.0, 0.007, 29000.0, 0.025, 500.0, 200000.0),
    (0.025, 40.0, 55.0, 0.008, 32000.0, 0.03, 500.0, 200000.0),
]


def _reference(rho_s, fco, fcc, ecc, ec, rho_cc=0.0, fyl=0.0,
               es=200000.0, *, strain_limit=0.5,
               hoop_fracture_energy=110.0, unconfined_energy_coefficient=0.017):
    """Frozen pre-change quadrature with public stress validation per point."""
    rho_s = mc._pos(rho_s, "volumetric_hoop_ratio")
    fco = mc._pos(fco, "unconfined_strength")
    fcc = mc._pos(fcc, "confined_strength")
    ecc = mc._pos(ecc, "confined_peak_strain_value")
    ec = mc._pos(ec, "elastic_modulus")
    rho_cc = mc._nonneg(rho_cc, "longitudinal_ratio_core")
    fyl = mc._nonneg(fyl, "longitudinal_yield")
    es = mc._pos(es, "longitudinal_modulus")
    target = (mc._pos(hoop_fracture_energy, "hoop_fracture_energy") * rho_s
              + mc._pos(unconfined_energy_coefficient,
                         "unconfined_energy_coefficient") * math.sqrt(fco))
    ey = fyl / es

    def work(eps):
        n = max(200, int(eps / 2.0e-5))
        h = eps / n
        total = prev = 0.0
        for i in range(1, n + 1):
            # Frozen original stress expression independent of new helper.
            e = mc._nonneg(i * h, "strain")
            c = mc._pos(fcc, "confined_strength")
            peak = mc._pos(ecc, "confined_peak_strain_value")
            modulus = mc._pos(ec, "elastic_modulus")
            esec = c / peak
            if modulus <= esec:
                raise ValueError("Ec must exceed Esec = f'cc / eps_cc")
            r = modulus / (modulus - esec)
            x = e / peak
            cur = c * x * r / (r - 1.0 + x ** r)
            total += 0.5 * (prev + cur) * h
            prev = cur
        steel = 0.5 * es * min(eps, ey) ** 2 + fyl * max(eps - ey, 0.0)
        return total + rho_cc * steel

    lo, hi = 1.0e-4, float(strain_limit)
    if work(hi) < target:
        return None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if work(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _outcome(fn, args, kwargs):
    try:
        value = fn(*args, **kwargs)
        return ("value", None if value is None else struct.pack("!d", value))
    except (ValueError, TypeError, OverflowError) as exc:
        return type(exc).__name__, str(exc)


def test_energy_balance_exact_for_fixed_and_random_inputs():
    cases = [(f, {"strain_limit": 0.08}) for f in FIXTURES]
    rng = random.Random(1209)
    for _ in range(24):
        fco = rng.uniform(20, 48)
        fcc = fco * rng.uniform(1.1, 1.7)
        ecc = rng.uniform(0.004, 0.01)
        ec = rng.uniform(24000, 36000)
        cases.append(((rng.uniform(0.004, 0.03), fco, fcc, ecc, ec,
                       rng.uniform(0, 0.04), 500.0, 200000.0),
                      {"strain_limit": rng.uniform(0.005, 0.06)}))
    for args, kwargs in cases:
        assert _outcome(mc.ultimate_strain_numerical_energy_balance, args, kwargs) == (
            _outcome(_reference, args, kwargs))


def test_energy_balance_preserves_no_root_and_error_precedence():
    cases = [(FIXTURES[0], {"strain_limit": v})
             for v in (0.0, 0.0001, -0.01, math.nan, math.inf)]
    cases += [
        ((0.01, 24.0, 36.0, 0.006, 5000.0), {}),
        ((0.0, 24.0, 36.0, 0.006, 27000.0), {}),
        ((True, 24.0, 36.0, 0.006, 27000.0), {}),
        ((0.01, 24.0, 36.0, 0.006, 27000.0, -0.01), {}),
        ((0.01, 24.0, 36.0, 0.006, 5000.0), {"strain_limit": -0.01}),
    ]
    for args, kwargs in cases:
        assert _outcome(mc.ultimate_strain_numerical_energy_balance, args, kwargs) == (
            _outcome(_reference, args, kwargs))


def test_explicit_energy_parameters_and_public_stress_contract():
    args = FIXTURES[0]
    kwargs = {"strain_limit": 0.08, "hoop_fracture_energy": 90.0,
              "unconfined_energy_coefficient": 0.02}
    assert _outcome(mc.ultimate_strain_numerical_energy_balance, args, kwargs) == (
        _outcome(_reference, args, kwargs))
    assert mc.popovics_confined_stress(0.0, 36.0, 0.006, 27000.0) == 0.0
    with pytest.raises(ValueError, match="strain must be"):
        mc.popovics_confined_stress(-0.01, 36.0, 0.006, 5000.0)
    with pytest.raises(ValueError, match="Ec must exceed Esec"):
        mc.popovics_confined_stress(0.001, 36.0, 0.006, 5000.0)
