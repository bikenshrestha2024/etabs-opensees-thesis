"""Wall scan shape, coverage and change detection. [REF wall_scan.py.md]"""

import csv

import pytest

from tools.kobe_recovery.wall_scan import WallScan


class Domain:
    clock = 0.0

    def __init__(self):
        self.values = {}

    def getTime(self):
        return self.clock

    def getEleTags(self):
        return range(4251)

    def eleType(self, tag):
        return "ShellMITC4" if tag else "ShellDKGQ"

    def eleNodes(self, tag):
        return (tag, tag + 1, tag + 2, tag + 3)

    def eleResponse(self, tag, section, point, fiber, layer, which):
        assert section == "material" and fiber == "fiber"
        return self.values.get((tag, point, layer, which), [0.0] * 5)


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_full_inventory_and_last_component(tmp_path):
    op = Domain()
    scan = WallScan(op, tmp_path)
    key = (4250, 4, 7, "stress")
    op.values[key] = [0] * 4 + [-299.0]
    scan.capture(op)
    op.values[key] = [0] * 4 + [12.0]
    report = scan.verify(op)
    assert report["wall_panels"] == 4250 and report["vectors"] == 119000
    assert report["wall_nodes"] == 4253 and report["affected_nodes"] == 4
    assert report["changed_vectors"] == 1 and not report["passed"]
    assert report["max_stress_change_kPa"] == 311.0
    assert [
        report[k]
        for k in ("element", "point", "layer", "component", "before_kPa", "after_kPa")
    ] == [4250, 4, 7, 5, -299.0, 12.0]
    assert len(read(scan.details)) == 4


def test_shared_nodes_thresholds_and_repeated_steps(tmp_path):
    op = Domain()
    scan = WallScan(op, tmp_path, [2, 1])
    scan.capture(op)
    assert scan.verify(op)["passed"] and not scan.details.exists()
    op.clock = 0.5
    scan.capture(op)
    op.values[1, 2, 3, "stress"] = [0.0, -1.0e-7, 0.0, 0.0, 0.0]
    assert scan.verify(op)["passed"]
    op.clock = 1.0
    scan.capture(op)
    op.values[1, 2, 3, "strain"] = [0.0, 1e-20, 0.0, 0.0, 0.0]
    op.values[2, 1, 1, "stress"] = [1e-8] * 5
    report = scan.verify(op)
    assert (
        report["affected_nodes"] == 5
        and report["changed_vectors"] == 2
        and not report["passed"]
    )
    assert len(read(scan.summary)) == 3
    nodes = read(scan.details)
    assert len(nodes) == 9
    assert nodes[5]["node"] == "2"
    assert nodes[5]["stress_kPa_element"] == "2" and nodes[5]["strain_element"] == "1"
    with pytest.raises(FileExistsError):
        WallScan(op, tmp_path, [1])


@pytest.mark.parametrize(
    "values", [[], [0.0], [0.0] * 6, [float("nan")] * 5, [float("inf")] * 5]
)
def test_bad_layer(tmp_path, values):
    op = Domain()
    scan = WallScan(op, tmp_path, [1])
    scan.capture(op)
    op.values[1, 4, 3, "strain"] = values
    with pytest.raises(ValueError, match="wall data"):
        scan.verify(op)
    assert not scan.summary.exists()


def test_wrong_domain_or_clock(tmp_path):
    op = Domain()
    for tags in ([], [0], [2, 2]):
        with pytest.raises(ValueError):
            WallScan(op, tmp_path, tags)
    scan = WallScan(op, tmp_path, [1])
    with pytest.raises(ValueError, match="Missing"):
        scan.verify(op)
    scan.capture(op)
    with pytest.raises(ValueError, match="Unverified"):
        scan.capture(op)
    op.clock = 1
    with pytest.raises(ValueError, match="clock"):
        scan.verify(op)
