"""Small independent wall checks. Native analysis requires explicit private opt-in."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_wall_trial as w


class Recorder:
    def __init__(self):
        self.layers = {}
        self.nd = {}
        self.uni = {}

    def section(self, law, tag, count, *layers):
        assert law == "LayeredShell" and count == 7 and tag not in self.layers
        self.layers[tag] = list(zip(layers[::2], layers[1::2], strict=True))

    def nDMaterial(self, kind, tag, *args):
        assert tag not in self.nd
        self.nd[tag] = (kind, args)

    def uniaxialMaterial(self, kind, tag, *args):
        assert tag not in self.uni
        self.uni[tag] = (kind, args)


def source():
    peer = w.wa.cards.peer_single_source()
    assignment = {
        "wall_steel": dict(peer["wall_steel"], fyp=415.0, fyn=415.0),
        "wall_concrete": dict(
            peer["wall_concrete"], fpcc=-45.0, epcc=-0.002683, Ec=33541.02
        ),
        "fsam": peer["fsam"],
        "wall_regions": [
            {
                "property": "Wall 600",
                "thickness_m": 0.6,
                "reinforcement": {
                    "fsam_rouX_horizontal": 0.008,
                    "fsam_rouY_vertical": 0.005,
                },
            }
        ],
    }
    props = {"property": "Wall 600", "thickness": 0.6, "nu": 0.2, "E": 33541020.0}
    panel = {
        "confined_peak_mpa": 63.1888948990272,
        "confined_peak_strain": 0.009552470805285332,
        "confined_initial_modulus_mpa": 33541.02,
        "compression_shape": 1.2456697568396253,
        "effective_core_depth_m": 0.24,
        "total_thickness_m": 0.6,
        "outer_concrete_each_m": 0.17556,
    }
    return props, peer, assignment, {80: panel}


@pytest.mark.parametrize("variant", w.VARIANTS)
def test_exact_layer_and_steel_accounting(variant):
    recorder = Recorder()
    props, peer, assignment, panels = source()
    web, index = w.sections(recorder, props, peer, assignment, variant, panels)
    assert list(index) == [80] and len(recorder.layers) == 2
    ratios = (0.0074, 0.0074) if variant == "direct" else (0.008, 0.005)
    for sec in (web, index[80]):
        layers = recorder.layers[sec]
        assert layers == list(reversed(layers))
        assert sum(t for _, t in layers) == pytest.approx(0.6)
        for i, angle in enumerate((0.0, 90.0), 1):
            mt, thick = layers[i]
            assert thick == pytest.approx(0.3 * ratios[i - 1])
            kind, (rebar, a) = recorder.nd[mt]
            assert kind == "PlateRebar" and a == angle
            law, args = recorder.uni[rebar]
            assert law == "SteelMPF" and args[0] == pytest.approx(
                402724.841921 if variant == "direct" else 415000
            )
    core, thick = recorder.layers[index[80]][3]
    assert thick == pytest.approx(0.24)
    for tag, is_fsam in (
        (core, variant != "fitted"),
        (recorder.layers[web][0][0], variant == "fsam"),
        (recorder.layers[web][3][0], variant in ("fsam", "split")),
    ):
        law, (material, _) = recorder.nd[tag]
        assert law == "PlateFromPlaneStress"
        name, args = recorder.nd[material]
        if is_fsam:
            assert name == "FSAM" and args[4:6] == (0.0, 0.0)
            assert recorder.uni[args[3]][0] == "ConcreteCM"
        else:
            assert name == "PlasticDamageConcretePlaneStress"
            assert len(args) == (4 if variant == "direct" else 8)
            if variant == "direct":
                assert args[3] == pytest.approx(55778.5865)
            elif tag != core:
                assert args[3] == pytest.approx(42615.104845)


def test_invalid_input_fails():
    props, peer, assigned, panels = source()
    with pytest.raises(ValueError):
        w.sections(Recorder(), props, peer, assigned, "bad", panels)
    panels[80]["effective_core_depth_m"] = 0.61
    with pytest.raises(ValueError):
        w.sections(Recorder(), props, peer, assigned, "matched", panels)
    with pytest.raises(ValueError):
        w.sections(Recorder(), dict(props, thickness=0.5), peer, assigned, "direct", {})


def test_compare_uses_signed_pairs_on_the_same_path():
    coarse = [(0.0, 0.0, 0.0), (1.0, 0.001, 100.0), (2.0, 0.0, -5.0)]
    half = [coarse[0], (0.5, 0.0005, 50.0), coarse[1], (1.5, 0.0005, 47.5), coarse[2]]
    metrics = w.compare(coarse, half, 2)
    assert metrics["work_change_kNm"] == pytest.approx(0.0)
    assert metrics["max_history_difference_pct_of_peak"] == 0.0
    with pytest.raises(ValueError, match="Incomplete"):
        w.compare(coarse, half[:-1], 2)
    with pytest.raises(ValueError, match="displacement"):
        w.compare(coarse, [*coarse[:-1], (2.0, 0.01, -5.0)])
    reversed_sign = [(t, u, -v) for t, u, v in coarse]
    assert (
        w.compare(coarse, reversed_sign)["max_history_difference_pct_of_peak"] == 200.0
    )


@pytest.mark.skipif(
    os.getenv("M6_WALL_TRIAL_TEST") != "1",
    reason="Opt in from a fresh private interpreter",
)
def test_archived_cuts_native():
    direct = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
    data = w.load_inputs(direct, Path(os.environ["KOBE_WORKER_REPO"]))
    assert len(data["panels"]) == 3000 and len(data["shells"]) == 4250
    cases = w.cases(direct, data)
    assert [c["node"] for c in cases] == [18676, 18787, 19514]
    api = w.native()
    prefix = dict(cases[0], path=[p for p in cases[0]["path"] if p[0] <= 2.2])
    for v in w.VARIANTS:
        r = w.run(api, data, prefix, v, 1)
        if v == "fsam":
            assert r["status"] == "gravity_rejected" and r["gravity_failed_step"] == 1
            continue
        assert r["complete"] and r["peak_shear_kN"] > 0
        assert r["residual_screen"] == (v != "split")
        if v == "direct":
            assert r["peak_shear_kN"] == pytest.approx(445.9272618)
    verification = w.coupons(api, data, cases)
    assert verification["direct_web"]["peak_mpa"] == pytest.approx(99.27768)
    assert len(verification["fitted"]) == 3
    assert verification["fitted"][0]["peak_mpa"] == pytest.approx(45.0)
