"""Shell resultants: statics of one wall panel and one slab, file output."""
import json
import math

import numpy as np
import pytest

from components.shared import shell_actions as sa

ops = pytest.importorskip("openseespy.opensees")


def test_batched_shell_means_match_scalar_recovery_across_block_boundary():
    rng = np.random.default_rng(22)
    responses = rng.normal(size=(1027, 32)).tolist()
    responses[0], responses[511], responses[512] = [], [1.0] * 16, [1.0] * 7
    responses[513], responses[-1] = ["bad"] * 32, None

    class Domain:
        refreshed = False

        def reactions(self):
            self.refreshed = True

        def eleResponse(self, tag, response):
            assert self.refreshed and response == "stresses"
            if responses[tag] is None:
                raise ValueError("missing")
            return responses[tag]

    actual = sa.capture_resultants(Domain(), [{"tag": i} for i in range(len(responses))])
    expected = np.full_like(actual, np.nan)
    for i, row in enumerate(responses):
        if i not in (0, 512, 513, len(responses)-1):
            expected[i] = np.mean(np.asarray(row).reshape(-1, 8), axis=0)
    np.testing.assert_array_equal(actual, expected)


def _panel(vertical=True):
    ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
    for i, (a, b) in enumerate([(0, 0), (2, 0), (2, 3), (0, 3)], 1):
        ops.node(i, a, 0, b) if vertical else ops.node(i, a, b, 0)
    ops.fix(1, 1, 1, 1, 1, 1, 1); ops.fix(2, 1, 1, 1, 1, 1, 1)
    ops.section("ElasticMembranePlateSection", 1, 3e7, .2, .3, 0.)
    ops.element("ShellMITC4", 5, 1, 2, 3, 4, 1)
    ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
    up = 2 if not vertical else 3
    for n in (3, 4):
        load = [0.] * 6; load[0] = 10.; load[up - 1] = -50.; ops.load(n, *load)
    ops.system("UmfPack"); ops.numberer("Plain"); ops.constraints("Plain")
    ops.integrator("LoadControl", 1.); ops.algorithm("Linear"); ops.analysis("Static")
    assert ops.analyze(1) == 0


def test_wall_panel_membrane_resultants_balance_the_load():
    _panel(vertical=True)
    shells = sa.shell_elements(ops)
    assert [s["category"] for s in shells] == ["WALL"]
    assert np.allclose(shells[0]["e1"], [1, 0, 0]) and np.allclose(shells[0]["e2"], [0, 0, 1])
    assert math.isclose(shells[0]["area_m2"], 6.0)
    v = sa.capture_resultants(ops, shells)[0]
    # Mean axial flow over the 2 m width carries the 100 kN exactly. One bilinear element carries the
    # 20 kN shear only in the weak (nodal) sense: its centre shear flow is within 15 %.
    assert math.isclose(v[1] * 2.0, -100.0, rel_tol=1e-6)
    assert math.isclose(v[2] * 2.0, 20.0, rel_tol=0.15)
    ops.wipe()


def test_slab_category_and_files(tmp_path):
    _panel(vertical=False)
    shells = sa.shell_elements(ops)
    assert shells[0]["category"] == "SLAB"
    values = sa.capture_resultants(ops, shells)
    paths = sa.write_shell_actions(tmp_path, "T", shells, values, case="C", state="ULS", method="ESM", basis="B")
    index = json.loads(paths[1].read_text(encoding="utf-8"))
    assert index["shells_reported"] == 1 and index["shells_missing"] == []
    assert math.isclose(index["category_peak_abs"]["SLAB"]["Nyy_kN_m"], abs(values[0, 1]))
    assert paths[0].read_text(encoding="utf-8-sig").count("\n") == 2
    ops.wipe()
