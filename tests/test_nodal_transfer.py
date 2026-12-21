"""Node-to-node and element-to-element transfer check on hand-solved statics cases."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from components.validation import nodal_transfer as nt

ROOT = Path(__file__).resolve().parents[1]


def _cantilever():
    """Column 1-2 (3 m), top load P = (10, 0, -50). Base end = -(top end) moved by d = (0, 0, 3)."""
    top = [10.0, 0.0, -50.0, 0.0, 0.0, 0.0]
    base = [-10.0, 0.0, 50.0, 0.0, -30.0, 0.0]  # -(d x F_top) = -(0, 30, 0)
    return dict(
        nodes={1: [0, 0, 0], 2: [0, 0, 3]}, ndf={1: 6, 2: 6}, fixed={1: [1, 2, 3, 4, 5, 6]}, mp=[],
        elements={7: dict(type="ElasticBeam3d", nodes=[1, 2], force=base + top)},
        applied={2: top}, reaction={1: base, 2: [0.0] * 6})


def _diaphragm_frame():
    """Two pinned-top columns under a rigid diaphragm. Master 10 at (2, 0, 3), fixed in UZ, RX, RY.

    Column tops carry (4, 2) and (6, 4) kN. Transfer: Fx 10, Fy 6, Mz = (-2)(2) + (2)(4) = 4 kN m.
    """
    def column(fx, fy):
        top = [fx, fy, 0.0, 0.0, 0.0, 0.0]
        base = [-fx, -fy, 0.0, 3 * fy, -3 * fx, 0.0]  # -(d x F_top), d = (0, 0, 3)
        return base, top
    a_base, a_top = column(4.0, 2.0)
    b_base, b_top = column(6.0, 4.0)
    master_load = [10.0, 6.0, 0.0, 0.0, 0.0, 4.0]
    zero = [0.0] * 6
    return dict(
        nodes={1: [0, 0, 0], 2: [0, 0, 3], 3: [4, 0, 0], 4: [4, 0, 3], 10: [2, 0, 3]},
        ndf={n: 6 for n in (1, 2, 3, 4, 10)},
        fixed={1: [1, 2, 3, 4, 5, 6], 3: [1, 2, 3, 4, 5, 6], 10: [3, 4, 5]},
        mp=[dict(retained=10, constrained=2, dofs=[1, 2, 6]), dict(retained=10, constrained=4, dofs=[1, 2, 6])],
        elements={1: dict(type="ElasticBeam3d", nodes=[1, 2], force=a_base + a_top),
                  2: dict(type="ElasticBeam3d", nodes=[3, 4], force=b_base + b_top)},
        applied={10: master_load},
        reaction={1: a_base, 3: b_base, 2: a_top, 4: b_top, 10: [-v for v in master_load]})


def test_cantilever_balances_and_reaction_matches():
    r = nt.analyse(_cantilever())
    assert r["status"] == "BALANCED_WITHIN_SCREENING_TOLERANCE"
    assert r["support_reaction_total"]["UZ"] == pytest.approx(50.0)
    assert r["support_reaction_total"]["RY"] == pytest.approx(-30.0)


def test_free_dof_imbalance_is_located():
    s = _cantilever()
    s["elements"][7]["force"][6] -= 0.5  # top Fx short by 0.5 kN
    s["reaction"][2] = [-0.5, 0, 0, 0, 0, 0]
    r = nt.analyse(s)
    assert r["status"] == "FREE_DOF_IMBALANCE"
    assert r["free_dof_imbalance"][0] == dict(node=2, dof="UX", residual=pytest.approx(-0.5),
                                              gross=pytest.approx(19.5), incomplete=False)


def test_wrong_reaction_reports_inconsistent_snapshot():
    s = _cantilever()
    s["reaction"][1][2] = 40.0
    r = nt.analyse(s)
    assert r["status"] == "SNAPSHOT_INCONSISTENT"
    assert r["consistency"][0]["node"] == 1 and r["consistency"][0]["dof"] == "UZ"


def test_unresolved_element_force_length():
    s = _cantilever()
    s["elements"][8] = dict(type="Mystery", nodes=[1, 2], force=[0.0] * 9)
    r = nt.analyse(s)
    assert r["status"] == "INCOMPLETE_ELEMENT_FORCES"
    assert r["unresolved_elements"] == [dict(element=8, type="Mystery", nodes=2, force_components=9, expected=12,
                                             problem="force length differs from node DOFs")]


def test_rigid_diaphragm_transfer_closes_with_torsion():
    r = nt.analyse(_diaphragm_frame())
    assert r["status"] == "BALANCED_WITHIN_SCREENING_TOLERANCE"
    (row,) = r["retained"]
    assert row["kinds"] == "rigid_diaphragm" and row["closes"]
    assert row["sum_RZ"] == pytest.approx(0.0, abs=1e-12)


def test_rigid_diaphragm_transfer_open_when_torsion_missing():
    s = _diaphragm_frame()
    s["applied"][10][5] = 0.0
    s["reaction"][10][5] = 0.0
    r = nt.analyse(s)
    assert r["status"] == "CONSTRAINT_TRANSFER_OPEN"
    assert r["retained"][0]["max_free_dof"] == "RZ"
    assert r["retained"][0]["max_free_residual"] == pytest.approx(4.0)


def test_transfer_kinds():
    assert nt.transfer_to_retained([1, 2, 3, 4, 5, 6], "coincident", [0, 0, 0], [1, 2, 3]) == [1, 2, 3, 0, 0, 0]
    beam = nt.transfer_to_retained([0, 1, 0, 0, 0, 0], "rigid_link_beam_assumed", [2, 0, 0], [1, 2, 3, 4, 5, 6])
    assert beam == [0, 1, 0, 0, 0, 2]
    assert nt.transfer_to_retained([1] * 6, "unresolved", [1, 1, 0], [1, 4]) is None


def test_orientation_classes():
    s = nt.normalise(dict(
        nodes={1: [0, 0, 0], 2: [0, 0, 3], 3: [4, 0, 0], 4: [4, 0, 3], 5: [4, 3, 3], 6: [0, 3, 3], 7: [0, 0, 0]},
        ndf={}, elements={
            1: dict(type="C", nodes=[1, 2], force=[]), 2: dict(type="B", nodes=[2, 4], force=[]),
            3: dict(type="D", nodes=[1, 4], force=[]), 4: dict(type="W", nodes=[1, 3, 4, 2], force=[]),
            5: dict(type="S", nodes=[2, 4, 5, 6], force=[]), 6: dict(type="Z", nodes=[1, 7], force=[])}))
    got = {t: nt.orientation(s, t) for t in s["elements"]}
    assert got == {1: "vertical", 2: "horizontal", 3: "inclined", 4: "vertical_plate",
                   5: "horizontal_plate", 6: "zero_length"}


def test_family_interfaces_and_support_share():
    s = _diaphragm_frame()
    s["families"] = {2: "wall pier"}
    r = nt.analyse(s)
    shares = {row["family"]: row for row in r["support_share"]}
    assert set(shares) == {"ElasticBeam3d:vertical", "wall pier"}
    total = sum(row["UX"] for row in r["support_share"])
    assert total == pytest.approx(r["support_reaction_total"]["UX"]) == pytest.approx(-10.0)
    # Add a beam joining both column tops: node 2 and 4 become shared family nodes.
    s["elements"][3] = dict(type="ElasticBeam3d", nodes=[2, 4], force=[0.0] * 12)
    r = nt.analyse(s)
    assert {p["families"] for p in r["family_pairs"]} == {
        "ElasticBeam3d:horizontal | ElasticBeam3d:vertical", "ElasticBeam3d:horizontal | wall pier"}
    top = [d for d in r["interfaces"] if d["node"] == 4 and d["family"] == "wall pier"][0]
    assert top["UX"] == pytest.approx(6.0) and top["force_resultant"] == pytest.approx(52 ** 0.5)


def test_json_round_trip_keeps_result():
    s = _diaphragm_frame()
    again = json.loads(json.dumps(s))
    assert nt.analyse(again)["retained"] == nt.analyse(s)["retained"]


class FakeOps:
    """Minimal domain matching the cantilever case."""

    def __init__(self):
        self.case = _cantilever()
        self.reactions_called = False

    def reactions(self):
        self.reactions_called = True

    def getNodeTags(self):
        return [1, 2]

    def nodeCoord(self, n):
        return self.case["nodes"][n]

    def getFixedNodes(self):
        return [1]

    def getFixedDOFs(self, n):
        return [1, 2, 3, 4, 5, 6]

    def getRetainedNodes(self):
        return []

    def getEleTags(self):
        return [7]

    def eleType(self, t):
        return "ElasticBeam3d"

    def eleNodes(self, t):
        return [1, 2]

    def eleForce(self, t):
        return self.case["elements"][7]["force"]

    def getNDF(self, n):
        return [6]

    def nodeUnbalance(self, n):
        return self.case["applied"].get(n, [0.0] * 6)

    def nodeReaction(self, n):
        return self.case["reaction"][n]


def test_snapshot_from_domain_reads_every_part():
    ops = FakeOps()
    snap = nt.snapshot_from_domain(ops, label="fake", families={7: "column"})
    assert ops.reactions_called
    assert snap["ndf"] == {1: 6, 2: 6} and snap["families"] == {7: "column"}
    assert nt.analyse(snap)["status"] == "BALANCED_WITHIN_SCREENING_TOLERANCE"


def test_launcher_runs_on_saved_snapshot(tmp_path):
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps(_diaphragm_frame()), encoding="utf-8")
    groups = tmp_path / "groups.json"
    groups.write_text(json.dumps({"2": "wall pier"}), encoding="utf-8")
    out = tmp_path / "out"
    done = subprocess.run([sys.executable, str(ROOT / "39_NODAL_TRANSFER.py"), "--snapshot", str(snap),
                           "--groups", str(groups), "--out", str(out)],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert "[39] BALANCED_WITHIN_SCREENING_TOLERANCE" in done.stdout
    payload = json.loads((out / "Nodal_Transfer.json").read_text(encoding="utf-8"))
    assert {r["family"] for r in payload["result"]["support_share"]} == {"ElasticBeam3d:vertical", "wall pier"}
    for name in ("Free_DOF_Imbalance.csv", "Constraint_Transfer.csv", "Family_Interfaces.csv",
                 "Support_Share.csv", "Nodal_Transfer.png"):
        assert (out / name).is_file()


def test_launcher_snapshot_requires_out(tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "39_NODAL_TRANSFER.py"), "--snapshot", "x.json"],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    assert done.returncode == 2 and "--snapshot requires --out" in done.stderr


def test_analyse_does_not_mutate_input():
    s = _diaphragm_frame()
    before = copy.deepcopy(s)
    nt.analyse(s)
    assert s == before


def test_unloaded_domain_is_not_reported_balanced():
    s = _cantilever()
    s["applied"] = {}
    s["reaction"] = {1: [0.0] * 6, 2: [0.0] * 6}
    s["elements"][7]["force"] = [0.0] * 12
    assert nt.analyse(s)["status"] == "NO_LOAD_STATE"


def test_nonfinite_values_are_reported_not_hidden():
    s = _cantilever()
    s["elements"][7]["force"][0] = float("nan")
    s["reaction"][2] = [float("nan")] * 6
    r = nt.analyse(s)
    assert r["status"] == "NONFINITE_VALUES"
    assert r["nonfinite_nodes"] == [2]
    assert r["unresolved_elements"][0]["problem"] == "nonfinite force"


def test_real_openseespy_domain_balances():
    """Diaphragm, wall shells, column, embedded node, zeroLength and an inclined twoNodeLink (FVD type)."""
    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    pts = {1: (0, 0, 0), 2: (4, 0, 0), 9: (2, 0, 0), 5: (0, 0, 3), 6: (4, 0, 3), 10: (2, 0, 3),
           20: (1, 0, 1.5), 40: (4, 3, 0), 41: (4, 3, 3)}
    for n, p in pts.items():
        ops.node(n, *p)
    for n in (1, 2, 9, 40):
        ops.fix(n, 1, 1, 1, 1, 1, 1)
    ops.node(100, 2, 1.5, 3)
    ops.fix(100, 0, 0, 1, 1, 1, 0)
    ops.rigidDiaphragm(3, 100, 5, 6, 10, 41)
    ops.geomTransf("Linear", 1, 1, 0, 0)
    ops.element("elasticBeamColumn", 1, 40, 41, 0.16, 2.5e7, 1.04e7, 0.004, 0.002, 0.002, 1)
    ops.section("ElasticMembranePlateSection", 1, 2.5e7, 0.2, 0.2, 0.0)
    ops.element("ShellMITC4", 2, 1, 9, 10, 5, 1)
    ops.element("ShellMITC4", 3, 9, 2, 6, 10, 1)
    ops.element("ASDEmbeddedNodeElement", 4, 20, 1, 9, 10, "-rot", "-K", 1e8)
    ops.uniaxialMaterial("Elastic", 1, 1e5)
    ops.element("twoNodeLink", 5, 2, 41, "-mat", *[1] * 6, "-dir", 1, 2, 3, 4, 5, 6)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in (5, 6, 41):
        ops.load(n, 0, 0, -100, 0, 0, 0)
    ops.load(20, 4, 0, -7, 0, 0, 0)
    ops.load(100, 50, 20, 0, 0, 0, 15)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-12, 10)
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    r = nt.analyse(nt.snapshot_from_domain(ops, families={5: "FVD link"}))
    ops.wipe()
    assert r["status"] == "BALANCED_WITHIN_SCREENING_TOLERANCE", r
    assert r["retained"][0]["kinds"] == "rigid_diaphragm"
    total = r["support_reaction_total"]
    assert total["UX"] == pytest.approx(-54.0, abs=1e-3)
    assert total["UY"] == pytest.approx(-20.0, abs=1e-3)
    assert total["UZ"] == pytest.approx(307.0, abs=1e-3)
    shares = {row["family"]: row for row in r["support_share"]}
    assert "FVD link" in shares
    assert sum(row["UX"] for row in r["support_share"]) == pytest.approx(total["UX"], abs=1e-6)
