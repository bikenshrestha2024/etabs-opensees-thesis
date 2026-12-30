"""Read-only calculator checks for compare49.py. All default tests are synthetic."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import compare49 as g
import finish49
import numpy as np

g.np = np


class TestComparison(unittest.TestCase):
    def test_pending_bundle_creates_no_files_or_column_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "future"
            with (
                patch.object(g, "compare", return_value={"pending": [g.BASE]}),
                patch.object(finish49.subprocess, "run") as run,
            ):
                self.assertEqual(finish49.build(dest), 2)
                run.assert_not_called()
                self.assertFalse(dest.exists())

    def test_waits_on_both_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            roots = {s: root / s for s in g.STUDIES}
            for p in roots.values():
                p.mkdir()
            self.assertEqual(g.pending(roots), list(roots))
            (roots[g.BASE] / "Finished.json").touch()
            self.assertEqual(g.pending(roots), [g.FIRST])
            (roots[g.FIRST] / "Failed.json").touch()
            with self.assertRaises(ValueError):
                g.pending(roots)

    def test_conflicting_completion_and_failure_are_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / g.RUN).mkdir()
            (root / "Finished.json").touch()
            (root / g.RUN / "Failed.json").touch()
            with self.assertRaises(ValueError):
                g.pending({g.FIRST: root})

    def test_pending_never_reads_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(g, "input_card", return_value=({"binding": {}}, {})),
                patch.object(g, "paired"),
                patch.object(g, "changes", return_value={}),
                patch.object(g, "prepare") as loader,
                patch.object(g, "run_result") as history,
            ):
                self.assertEqual(g.compare(Path(tmp))["status"], "PENDING")
                loader.assert_not_called()
                history.assert_not_called()

    def test_frozen_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "Identity.json"
            p.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                g.read(p, g.STUDIES[g.FIRST][1])

    def test_mismatch(self):
        p = dict(plan={"start_s": 41.785}, records=[])
        i = dict(
            config=dict(expected_model_sha256="a", dt_s=0.0025),
            solver_sha256="q",
            engine_sha256="r",
            cuts=375,
            actions_per_cut=24,
            job=dict(motion_x_sha256="x", motion_y_sha256="y", intervals_sha256="z"),
        )
        b = dict(i, config=dict(i["config"], expected_model_sha256="b"))
        g.paired([(i, p), (b, p)])
        b["config"]["dt_s"] = 0.005
        with self.assertRaises(ValueError):
            g.paired([(i, p), (b, p)])
        with self.assertRaises(ValueError):
            g.paired([(i, p), (i, dict(p, records=["other"]))])

    def test_clocks(self):
        a, b = g.aligned([0, 0.5, 0.75, 1], [0, 0.25, 0.5, 1])
        self.assertEqual((list(a), list(b)), ([0, 1, 3], [0, 2, 3]))
        for invalid in ([0, 1, 1], [0, float("nan"), 1], [0, 0.9]):
            with self.assertRaises(ValueError):
                g.aligned([0, 1], invalid)

    def test_same_cut_only_at_same_step(self):
        labels = [str(i) for i in range(375)]
        x = np.zeros((3, 375, 4, 6))
        y = x.copy()
        x[1, 0, 0, 0] = 101
        y[1, 0, 0, 0] = 350
        x[2, 1, 0, 0] = 10
        y[2, 1, 0, 0] = 8
        h = {g.BASE: (np.array([0, 0.1, 0.2]), x, labels), g.FIRST: (np.array([0, 0.15, 0.2]), y, labels)}
        case = {"signed": {"whole_pier": {"cut": "0", "total_record_s": 0.1}}}
        sync = g.simultaneous(h, case, case, 0)
        self.assertEqual(sync["common_states"], 2)
        self.assertFalse(sync["at_governing_piers"][0]["shared"])
        self.assertEqual(sync["largest_signed_total_shear_change"]["delta_kN"], -2)

    def test_faces_and_side_bars(self):
        fibres = [(y, z, 200) for y in (-100, 100) for z in (-525, -475, -250, 0, 250, 525)]
        faces = g.layers(fibres, 1150)
        self.assertEqual(faces, [(1075.0, 800), (1100.0, 400)])
        with self.assertRaises(ValueError):
            g.layers(fibres[:-1], 1150)

    def test_separate_reference(self):
        r = dict(storey=13, object="1", member="Brace", ratio=1.1, time_s="", unit="ratio")
        a = g.aggregate(dict(one=[dict(r, role="Comparison")], two=[dict(r, role="Screen")]))
        self.assertEqual(a["one"]["status"], "REVIEW")
        self.assertEqual(a["two"]["status"], "OVER")
        with self.assertRaises(ValueError):
            g.aggregate(dict(one=[r, r]))


@unittest.skipUnless(
    os.environ.get("REPLAY49") == "1", "Set REPLAY49=1 for the archived Kocaeli YX control"
)
class TestArchived(unittest.TestCase):
    def test_archived_yx(self):
        o = Path("../outputs").resolve()
        g.prepare(o)
        job = "L5R40_M5_Kocaeli_YX_ULS_1"
        root = o / "Study42/Trials/Runs" / job
        identity = g.read(
            root / "Identity.json", "822f430928bad95f1b5860036940c0a2167c2caeda655baa9a38b6dfe81d2452"
        )
        end = g.read(root / "Finished.json")
        folder = root / end["run"]
        data = folder / "NONLINEAR_RC/YX"
        model = data.parent / "isolated_model/OpenSees_Complete_Model_Data_V118.json"
        clock = g.inventory(data)
        g.finish_check(end, identity, folder, data)
        values, members, frame, design = g.screens(
            folder, data, identity["job"], model, o / "Study42/Adapter/L5R40/HeaderMap.csv"
        )
        self.assertEqual(sum(map(len, values.values())), 39409)
        signed, positions, stream, labels = g.signed_check(
            root, folder, data, identity, end, clock, members, design, values
        )
        self.assertAlmostEqual(signed["whole_pier"]["pier_screen"], 0.6825772189086516)
        checks = g.aggregate(values)
        self.assertEqual(len(checks), 33)
        rows = g.rows(o / "Study45/Members" / job / "Inventory.csv")
        self.assertEqual(len(rows), 28)
        for row in rows:
            actual = checks[row["key"]]
            self.assertEqual(int(row["entries"]), actual["entries"])
            self.assertEqual(int(row["above_one"]), actual["above"])
            self.assertAlmostEqual(float(row["peak"]), actual["ratio"], places=11)
        pairs, first = g.actions(data, g.read(model), clock, members, positions, frame, 2.125)
        self.assertEqual(len(pairs), 56)
        histories = {k: (clock, stream, labels) for k in g.STUDIES}
        sync = g.simultaneous(histories, {"signed": signed}, {"signed": signed}, 2.125)
        self.assertEqual(sync["common_states"], 2359)
        self.assertEqual(sync["largest_signed_total_shear_change"]["delta_kN"], 0.0)
        json.dumps([pairs, signed, first, checks, sync], allow_nan=False, default=g.scalar)
        self.assertFalse(any(k.startswith("openseespy") for k in sys.modules))


if __name__ == "__main__":
    unittest.main()
