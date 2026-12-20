"""Exercise complete synthetic screens without tower files or solver imports."""

import csv
import hashlib
import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from tools.kobe_recovery import m6_x_report as report


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.x = self.root / "XBayCheck"
        self.direct = self.root / "Step_Trials/Direct"
        self.direct.mkdir(parents=True)
        (self.direct / "Level_Layout.html").touch()
        self.screen = self.fixture(False)

    def fixture(self, suite, missing=False):
        folder = self.x / "Bays" / ("Suite6" if suite else "Screen6")
        folder.mkdir(parents=True, exist_ok=True)
        events = report.MAIN + report.EXTRA if suite else ("Kobe",)
        scales = (1.0,) if suite else (0.85, 1.0, 1.15)
        with report.REGISTER.open(encoding="utf-8-sig", newline="") as f:
            reg = {(r["event"], r["component"]): r for r in csv.DictReader(f)}
        proof = {
            "scope": "ELASTIC_TOWER_NONLINEAR_MAXWELL_SCREEN",
            "solver": "test",
            "bases": dict.fromkeys(report.LAYOUTS, "test"),
            "motion": {e: [reg[e, c]["matched_sha256"] for c in "AB"] for e in events},
        }
        rows, devices = [], []
        for e, n, a, c in product(events, report.LAYOUTS, ("XY", "YX"), scales):
            key = {"layout": n, "axis": a, "C_scale": c}
            if suite:
                key.update(event=e, duration_s=reg[e, "A"]["matched_end_time_s"])
            drift = 9 if e in report.EXTRA else (0.42 if n == "photo" else 0.54)
            rows.append(
                dict(
                    key,
                    drift_X_pct=drift,
                    drift_Y_pct=0.74,
                    roof_X_mm=402,
                    roof_Y_mm=492,
                    X_energy_kJ=13000,
                    max_step_change_pct=0.1,
                    all_force_kN=2000,
                    all_piston_mm=30,
                )
            )
            devices.extend(
                dict(
                    key,
                    tag=i,
                    force_kN=2000,
                    piston_mm=30,
                    velocity_m_s=0.25 if c == 0.85 else 0.02,
                )
                for i in range(40)
            )
        if missing:
            devices.pop()
        for name, data in [("Summary", rows), ("Devices", devices)]:
            path = folder / (name + ".csv")
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, data[0])
                writer.writeheader()
                writer.writerows(data)
            proof[name.lower()] = hashlib.sha256(path.read_bytes()).hexdigest()
        (folder / "Receipt.json").write_text(json.dumps(proof))
        return folder

    def test_pending_and_device_limits(self):
        page = report.publish(self.root).read_text(encoding="utf-8")
        self.assertIn("Awaiting", page)
        self.assertNotIn("Kobe report", page)
        self.assertIn("Exceeds", page)
        self.assertIn("40.0", page)

    def test_suite_excludes_sensitivities_and_links(self):
        self.fixture(True)
        for path in report.FILES.values():
            file = self.x / path
            file.parent.mkdir(exist_ok=True, parents=True)
            file.touch()
        page = report.render(self.root)
        self.assertEqual(page.count("0.4200%"), 2)
        self.assertNotIn("9.0000", page.split("Sensitivity only")[0])
        self.assertIn("9.0000", page)
        for path in report.FILES.values():
            self.assertIn(f' href="../../XBayCheck/{path}"', page)

    def test_bad_hash_does_not_replace_page(self):
        target = report.publish(self.root)
        old = target.read_bytes()
        (self.screen / "Summary.csv").write_text("replaced")
        with self.assertRaisesRegex(ValueError, "Summary"):
            report.publish(self.root)
        self.assertEqual(target.read_bytes(), old)

    def test_incomplete_device_set(self):
        self.fixture(True, missing=True)
        with self.assertRaisesRegex(ValueError, "Loma Prieta"):
            report.render(self.root)
