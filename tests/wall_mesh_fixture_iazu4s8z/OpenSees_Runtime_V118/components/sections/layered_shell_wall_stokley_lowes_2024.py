"""Layered-shell RC wall modelling rules of Stokley and Lowes (PEER 2024, L009).

[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md]
[REF L009]

Published calibrated values (provenance PUBLISHED_CALIBRATED) come from
``verified_source_values``; none is retyped or recalibrated here. Units: MPa,
N/mm, strains dimensionless, lengths in any consistent unit for ratios.
Scope of the source: planar flexure-controlled walls, OpenSees 3.3.0 layered
DKGQ shell, quasi-static cyclic tests. Applying it to the thesis walls with
openings is an extrapolation (APPLICABLE_WITH_LIMITATIONS); it is not a
native ETABS-OpenSees acceptance result. Eq. 3.8 (residual strain) is not
implemented because its printed form could not be read reliably.
"""
from components.sections import verified_source_values as vsv

_P = "stokley_lowes2024."


def unconfined_crushing_energy_n_per_mm(fc_mpa):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Eq. 3.9b: G_fc = 2 f'c (N/mm, f'c in MPa)."""
    if fc_mpa <= 0:
        raise ValueError("fc_mpa must be positive")
    return vsv.value(_P + "unconfined_crushing_energy_coeff", "mm")*fc_mpa


def printed_us_form_k_per_in(fc_psi):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Eq. 3.9a exactly as printed: 0.0134 f'c k/in, f'c in psi.

    DISCREPANCY (recorded, not reconciled): read literally, 5000 psi gives
    67 k/in = 11,733 N/mm, whereas Eq. 3.9b gives 68.9 N/mm for the same
    concrete. The SI form (3.9b) is the one used by this module.
    """
    return 0.0134*fc_psi


def confined_crushing_energy_n_per_mm(fc_mpa, rev=None):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Eq. 3.12: G_fcc = rev * G_fc (rev default: Table 5.2 average)."""
    r = vsv.value(_P + "confined_crushing_energy_ratio") if rev is None else float(rev)
    return r*unconfined_crushing_energy_n_per_mm(fc_mpa)


def cracked_shear_modulus_mpa(Ec_mpa, stc=None):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Eq. 3.13/3.14: G_cracked = stc * Ec / (2 (1 + v)), v = 0.2."""
    s = vsv.value(_P + "shear_retention") if stc is None else float(stc)
    nu = vsv.value(_P + "poisson_ratio")
    return s*Ec_mpa/(2.0*(1.0 + nu))


def cyclic_rupture_strain(eps_fracture_monotonic, srs=None):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Eq. 3.16: eps_cyclic = srs * eps_monotonic."""
    if eps_fracture_monotonic < 0:
        raise ValueError("monotonic fracture strain must be non-negative")
    r = vsv.value(_P + "steel_rupture_strain_ratio") if srs is None else float(srs)
    return r*eps_fracture_monotonic


def mesh_aspect_ok(h, l, element="DKGQ"):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Sec. 3.5.1.1 element height-to-length rule (DKGQ 1..3, MITC4 1..2)."""
    key = {"DKGQ": "dkgq", "MITC4": "mitc4"}.get(str(element).upper())
    if key is None:
        raise ValueError("element must be DKGQ or MITC4")
    if h <= 0 or l <= 0:
        raise ValueError("h and l must be positive")
    ratio = h/l
    return vsv.value(f"{_P}mesh.{key}.hl_min") <= ratio <= vsv.value(f"{_P}mesh.{key}.hl_max")


def steel02_R0_in_recommended_band(R0):
    """[REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md] Sec. 3.3.2: R0 between 10 and 20 recommended."""
    return vsv.value(_P + "steel02_R0.min") <= R0 <= vsv.value(_P + "steel02_R0.max")
