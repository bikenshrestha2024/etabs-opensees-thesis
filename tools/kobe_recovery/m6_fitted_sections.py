"""Bind the fitted wall-cut material to the native shared-node tower in a fresh worker.

[REF m6_wall_trial.py.md] [REF m6_fitted_sections.py.md]
"""

from contextlib import contextmanager
from functools import lru_cache
from math import isclose
from pathlib import Path
from unittest.mock import patch

from . import m6_wall_audit as audit
from . import m6_wall_trial as walls
from .m6_direct_trial import DEST, digest, read
from .m6_wall_law_calibration import fit, verify_curve
from .m6_wall_law_trial import LAW, compress

REFERENCE_CARD = "e6931b3f667320327fea7ea9871c85bb3bc94aa05a0964af029f9609a63a3ee3"


@lru_cache(maxsize=64)
def parameters(ec, nu, ft, fc, eps):
    return tuple(fit((1000 * ec, nu, 1000 * ft), fc, eps, bn_bounds=(0.5, 1.49)))


def baseline(h):
    """Read the case-specific research assignment. Never fall back to a specimen."""
    path = DEST / "XY" / audit.GENERIC
    if digest(path) != REFERENCE_CARD:
        raise ValueError("Changed research wall card")
    source = read(path)
    case = h.edge_case("M6")
    rows = [
        e["properties"] for e in case.payload["shells"] if e["category"] == "SHEAR WALL"
    ]
    if len(rows) != 4250 + 400 or any(r != rows[0] for r in rows):
        raise ValueError("Multiple or missing wall properties")
    props = rows[0]
    concrete = source["wall_concrete"]
    if not (
        source["serialized_model_sha256"] == case.model_sha256
        and props["material"] == "M45"
        and concrete["fpcc"] == -45
        and isclose(1000 * concrete["Ec"], props["E"])
    ):
        raise ValueError("Different tower, grade or modulus")
    return props, walls.card(props, None, source, "fitted")


def coupons(op, props, materials):
    """Free transverse strain, both axes. Include every distinct confined envelope."""
    web = materials["wall_concrete"]
    pairs = {(-web["fpcc"], -web["epcc"])}
    panels = read(DEST / "XY" / audit.PANELS)["panel_assignments"]
    pairs.update(
        (r["confined_peak_mpa"], r["confined_peak_strain"]) for r in panels.values()
    )
    if len(panels) != 3000 or len(pairs) != 8:
        raise ValueError("Unexpected confinement inventory")
    evidence = []
    for fc, eps in sorted(pairs):
        args = parameters(web["Ec"], props["nu"], web["ft"], fc, eps)
        for axis in (0, 1):
            steps = (
                4000 if web["fpcc"] == -36 else (2000 if fc == -web["fpcc"] else 200)
            )
            curve, error = compress(op, args, axis, eps, steps)
            result = verify_curve(curve, steps, fc, eps, args[0])
            evidence.append(
                dict(
                    axis=axis,
                    steps_to_peak=steps,
                    target_mpa=fc,
                    target_strain=eps,
                    args_kPa=args,
                    force_error=error,
                    **result,
                )
            )
    return evidence


class LayerFactory:
    """Keep the builder's section tags, distribution of bars, shear modulus and geometry."""

    def __init__(self, api, args, tag, confined):
        self.api, self.args, self.tag, self.confined = api, args, tag, confined
        self.installed = False
        self.staged = False
        self.defined = False

    def uniaxialMaterial(self, kind, tag, *args):
        if self.confined:
            if kind != "ConcreteCM" or tag != self.tag or self.staged:
                raise ValueError("Unexpected confined definition")
            self.staged = True
        elif kind == "SteelMPF" and tag == 1:
            self.api.uniaxialMaterial(kind, tag, *args)
        else:
            raise ValueError("Unexpected reinforcement definition")

    def nDMaterial(self, kind, tag, *args):
        if kind in ("PlateRebar", "PlateFromPlaneStress"):
            return self.api.nDMaterial(kind, tag, *args)
        if (
            tag != self.tag
            or self.installed
            or kind != ("FSAM" if self.confined else LAW)
            or self.staged != self.confined
        ):
            raise ValueError("Unexpected matrix definition")
        self.api.nDMaterial(LAW, tag, *self.args)
        self.installed = True

    def section(self, kind, tag, count, *layers):
        if (
            not self.installed
            or kind != "LayeredShell"
            or tag != self.tag
            or self.defined
            or count != 7
            or len(layers) != 14
            or layers[::2] != layers[::2][::-1]
            or layers[1::2] != layers[1::2][::-1]
            or not min(layers[1::2]) > 0
            or not isclose(sum(layers[1::2]), 0.6)
        ):
            raise ValueError("Changed wall layer sequence")
        self.api.section(kind, tag, count, *layers)
        self.defined = True


@contextmanager
def fitted(h, props, materials, evidence):
    """Scope the two factory adapters to assembly only. No edits to any archived worker."""
    core = h.layered.core
    original, boundary = core._define_layered_wall, h.confined.section
    c = materials["wall_concrete"]
    args = parameters(c["Ec"], props["nu"], c["ft"], -c["fpcc"], -c["epcc"])
    approved = {tuple(entry["args_kPa"]) for entry in evidence}
    counts = {"web_factory": 0, "boundaries": 0}

    def web(api, properties, peer):
        if properties != props or counts["web_factory"] or args not in approved:
            raise ValueError("Unverified web matrix")
        counts["web_factory"] += 1
        adapter = LayerFactory(api, args, 11, False)
        result = original(adapter, properties, materials)
        if not adapter.defined:
            raise ValueError("Missing web section")
        return result

    def panel(api, tag, properties, cage, zone, peer):
        card = parameters(
            props["E"] / 1000,
            props["nu"],
            c["ft"],
            float(cage["confined_fcc_mpa"]),
            float(cage["confined_eps_cc"]),
        )
        if (
            properties != props
            or card not in approved
            or tag != h.confined.OFFSET + 2 * counts["boundaries"]
        ):
            raise ValueError("Unverified boundary matrix")
        adapter = LayerFactory(api, card, tag, True)
        row = boundary(adapter, tag, properties, cage, zone, materials)
        if not adapter.defined:
            raise ValueError("Missing boundary section")
        counts["boundaries"] += 1
        return dict(
            row,
            matrix=LAW,
            parameters_kPa=card,
            post_peak_basis="Fitted damage branch, research only",
        )

    with (
        patch.object(core, "_define_layered_wall", web),
        patch.object(h.confined, "section", panel),
    ):
        yield
    if counts != {"web_factory": 1, "boundaries": 3000}:
        raise ValueError("Incomplete fitted assembly")


def preflight(h, axis, proof, *, sensitivity45=False):
    """Keep source clocks and device inventory independent of the constitutive change."""
    case = h.edge_case("M6")
    (row,) = [r for r in h.driver.linked_gui_pairs(case) if r["pair_id"] == "Kobe"]
    pair, _, steps = h._trial_motion(
        Path(row["x_path"]), Path(row["y_path"]), 40.94, axis
    )
    if (
        steps != 4094
        or proof["motion"] != pair
        or proof["model_sha256"] != case.model_sha256
    ):
        raise ValueError("Different motion or model")
    props, materials = baseline(h)
    if not sensitivity45:
        from .m6_cube_wall import cylinder

        materials = cylinder(materials)
    return props, materials, coupons(h.ops, props, materials)
