"""Verify placements independently of installation labels."""

import json
import os
from collections import Counter
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_x_bays as xb
from tools.kobe_recovery.m6_response_watch import active_elapsed


def test_laptop_sleep_must_be_bracketed_and_cannot_be_counted_twice():
    event = {
        "previous": {"wall": 100, "t": 3.11, "elapsed_s": 10},
        "following": {"wall": 160, "t": 3.115, "elapsed_s": 70},
        "source": "Windows Power-Troubleshooter, event 1",
        "sleep_utc_s": 105,
        "wake_utc_s": 155,
    }
    state = {"accepted_s": 3.12, "elapsed_dynamic_s": 80}
    assert active_elapsed(state, [event]) == 30
    assert active_elapsed(dict(state, accepted_s=3.11), [event]) == 80
    for bad in [
        [event, event],
        [dict(event, sleep_utc_s=95)],
        [dict(event, source="guess")],
    ]:
        with pytest.raises(ValueError):
            active_elapsed(state, bad)
    with pytest.raises(ValueError):
        active_elapsed(dict(state, elapsed_dynamic_s=65), [event])


def test_unique_diagonals_and_regression_on_y():
    m = {"nodes": {}, "frames": []}
    mapping = {}
    baseline = []
    for level in (13, 25):
        for xs, ys in xb.BAYS.values():
            for x in xs:
                for y in ys:
                    for u, v in [(x, x + 6), (x + 6, x)]:
                        n = len(m["frames"])
                        tags = [2 * n, 2 * n + 1]
                        m["nodes"][str(tags[0])] = [u, y, (level - 1) * 3.8]
                        m["nodes"][str(tags[1])] = [v, y, level * 3.8]
                        m["frames"].append(
                            {"nodes": tags, "object": str(n), "category": "BRACE"}
                        )
                        mapping["FRAME:" + str(n)] = [n + 1]
        for i in range(24):
            n = len(m["frames"])
            tags = [2 * n, 2 * n + 1]
            m["nodes"][str(tags[0])] = [i, 0, (level - 1) * 3.8]
            m["nodes"][str(tags[1])] = [i, 6, level * 3.8]
            m["frames"].append({"nodes": tags, "object": str(n), "category": "BRACE"})
            mapping["FRAME:" + str(n)] = [n + 1]
            if i < 12:
                baseline.append(
                    {
                        "nodes": tags,
                        "source_frame": str(n),
                        "group": "D" if level == 13 else "F",
                        "level": level,
                        "bay": str(i),
                        "axis": "Y",
                        "tag": n + 1,
                    }
                )
    seen = set()
    for name in xb.LAYOUTS:
        rows = xb.select(m, mapping, baseline, name)
        seen.add(tuple(sorted(r["tag"] for r in rows)))
        assert Counter(r["group"] for r in rows) == {"C": 8, "D": 12, "E": 8, "F": 12}
        assert [r for r in rows if r["axis"] == "Y"] == baseline
    assert len(seen) == 6
    m["frames"].append(m["frames"][0])
    with pytest.raises(ValueError, match="Duplicate"):
        xb.select(m, mapping, baseline, "photo")


def test_current_geometries_and_bidirectional_screens():
    if "M6_OPENING_ROOT" not in os.environ:
        pytest.skip("Local tower study")
    root = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path"
    dest = root / "XBayCheck/Bays"
    if not (dest / "Suite6/Receipt.json").exists():
        pytest.skip("Private comparisons not staged")
    ref = root / "SharedPair/Sizing"
    model = xb.read(
        root / "SharedGravity/M6/model/OpenSees_Complete_Model_Data_V118.json"
    )
    mapping = xb.read(ref / "model" / xb.sizing.MAP)
    baseline = xb.read(ref / "Plan.json")["links"]
    for name in xb.LAYOUTS:
        selected = xb.select(model, mapping, baseline, name)
        folder = ref if name == "photo" else dest / name
        links = xb.read(folder / "Plan.json")["links"]
        assert {e["tag"]: e["nodes"] for e in selected} == {
            e["tag"]: e["nodes"] for e in links
        }
        assert (
            abs(
                xb.read(folder / "Gravity.json")["support_vertical_reaction_kN"]
                - 290018.695223
            )
            < 1e-4
        )
    for tab, count in (("Screen6", 36), ("Suite6", 96)):
        passage = dest / tab
        receipt = json.loads((passage / "Receipt.json").read_bytes())
        for label, n in (("summary", count), ("devices", 40 * count)):
            path = passage / (label.title() + ".csv")
            assert receipt[label] == xb.digest(path)
            assert len(path.read_text().splitlines()) == n + 1
