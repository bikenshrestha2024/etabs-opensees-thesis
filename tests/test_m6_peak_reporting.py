"""Exercise opt-in M6 reports using only local synthetic receipts and Studio writers."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_live as live
from tools.kobe_recovery import m6_studio as studio


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf8")
    return path


def study(tmp_path):
    home = tmp_path / "M6_Edge_Kobe"
    for path in (
        "Joint_Review.html",
        "Corner_2434.html",
        "SharedPair/Progress.html",
        "PeakPair/Wall_Fit.json",
    ):
        save(home / "Load_Path" / path, {})
    return home


def test_peak_identity_and_queued_slots(tmp_path):
    home = study(tmp_path)
    root = live.report_root(home, peak=True)
    assert root == home / "Load_Path/PeakPair"
    with pytest.raises(ValueError):
        live.report_root(home, shared=True, peak=True)
    assert live.inspect_run(root, "YX", "YX", {}, [])["stage"] == "NOT STARTED"
    save(root / "Queued.json", {"YX": "YX"})
    assert live.inspect_run(root, "YX", "YX", {}, [])["stage"] == "WAITING FOR SLOT"
    (root / "YX").mkdir()
    assert live.inspect_run(root, "YX", "YX", {}, [])["stage"] == "STARTING"
    schedule = save(root / "XY/FVD_Sizing.json", {"Cd": 5471})
    identity = {"model": "abc", "screen": live.sha(schedule), **live.wall_binding(root)}
    scope = {
        "model_sha256": "abc",
        "physical_supports": list(range(32)),
        "active_fvd_tags": list(range(40)),
        "edge_members": 50,
        "header_attachment": "SHARED_NODES",
        **live.wall_binding(root),
    }

    def inspect(payload):
        save(
            root / "XY/Progress.json",
            {
                "layout": "M6",
                "orientation": "XY",
                "target_s": 40.94,
                "accepted_s": 1.0,
                "status": "FAILED",
                "worker_pid": 1,
                "scope": payload,
            },
        )
        return live.inspect_run(root, "XY", "XY", identity, [])

    assert inspect(scope)["stage"] == "FAILED"
    for bad in (
        {},
        {**scope, "header_attachment": None},
        {**scope, "wall_control": "FSAM"},
        {**scope, "wall_fit_sha256": "other"},
        {**scope, "physical_supports": [1] * 32},
        {**scope, "active_fvd_tags": list(range(40)) + [1]},
        {**scope, "edge_members": 49},
    ):
        with pytest.raises(ValueError):
            inspect(bad)
    for original in home, live.report_root(home, shared=True):
        live.check_wall(original, {})
        with pytest.raises(ValueError):
            live.check_wall(original, scope)
    save(root / "Wall_Fit.json", {"revision": 2})
    with pytest.raises(ValueError, match="compression peak"):
        inspect(scope)


def test_navigation_and_labels(tmp_path):
    home = study(tmp_path)
    peak = live.report_root(home, peak=True)
    assert "PeakPair/Progress.html" not in studio.review_header(home)
    save(peak / "Progress.html", {})
    (peak / "End_Transfer").mkdir()
    for root in (home, live.report_root(home, shared=True), peak):
        save(root / "Sizing/Plan.json", {"links": []})
        state = {
            "updated": "test",
            "available_gib": 2.0,
            "runs": [],
            **live.report_metadata(root),
        }
        live.publish(root, state)
        for text in (
            studio.review_header(root),
            (root / "Progress.html").read_text(encoding="utf8"),
        ):
            assert "FSAM" in text and "cracking" in text
            assert (
                "Joint_Review.html" in text
                and "Corner_2434.html" in text
                and "SharedPair only" in text
            )
            if root == peak:
                assert "Diagnostic only" in text and "No engineering acceptance" in text
                assert "Wall_Fit.json" in text and "End_Transfer" in text
            else:
                assert "PeakPair/Progress.html" in text
        assert live.read(root / "Live.json") == state


def test_studio_projects_stay_in_selected_folder(tmp_path, monkeypatch):
    home = study(tmp_path)
    save(home / "Layouts/M6/Outrigger_Layout.json", {})
    book = save(tmp_path / "book", {})
    links = [{"tag": i, "nodes": [i, i + 40], "group": "C", "bay": "test"} for i in range(40)]

    def case(folder):
        return SimpleNamespace(
            root=folder, model_sha256="abc", payload={"supports": list(range(32))}
        )

    def page(c):
        path = c.root / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/abc/results.html"
        path.parent.mkdir(parents=True)
        path.write_text("<h1>abc</h1>")
        return path

    def review(c, _):
        return save(
            c.root / "review.json",
            {
                "assignments": {
                    f"SOLVER:{i['tag']}": {
                        "source_nodes": i["nodes"],
                        "parameters": {
                            "K": 1.0,
                            "alpha": 0.4,
                            "source_provenance": {"groups": [{}]},
                        },
                    }
                    for i in links
                }
            },
        )

    def project(c, suffix, *, output_dir, linked_results):
        assert output_dir.is_relative_to(c.root)
        portable = suffix == ".osmodel"
        path = save(
            output_dir / ("model" + suffix),
            {
                "url": linked_results.as_uri(),
                ("diaphragms" if portable else "constraints"): list(range(25)),
                "elements": [
                    {
                        "type": "TwoNodeLink",
                        "nodes": r["nodes"],
                        "id": r["tag"],
                        "tag": r["tag"],
                    }
                    for r in links
                ],
            },
        )
        save(
            path.with_suffix(".materials.json"),
            {
                "studio_project_sha256": live.sha(path),
                "fvd_override_problems": [],
                "fvd_reference_materials": [
                    {
                        "studio_element": r["tag"],
                        "nodes": r["nodes"],
                        "Cd_kN_s_m_alpha": 5471,
                        "alpha": 0.4,
                    }
                    for r in links
                ],
            },
        )
        return path

    modules = {
        "modal": SimpleNamespace(
            edge_case=lambda _: case(home / "Layouts/M6"),
            load_case=case,
            BOOK=book,
            stage_existing_model_sources=lambda _, folder, **kw: folder.mkdir(parents=True),
            digest=live.sha,
            read=live.read,
            atomic_json=save,
        ),
        "components.nonlinear_time_history.source_model_handoff": SimpleNamespace(
            source_file_fingerprints=lambda _: {}
        ),
        "components.ui.opensees_studio_fvd": SimpleNamespace(link_taylor_fvd_review=review),
        "components.ui.opensees_studio_project": SimpleNamespace(write_case_project=project),
        "components.ui.opensees_studio_runs": SimpleNamespace(publish_results_page=page),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(
        studio,
        "check_selection",
        lambda *_: {
            "model": "abc",
            "source": live.sha(book),
            "groups": {"C": {"K": 1.0, "alpha": 0.4, "Cd": 5471}},
        },
    )
    checked = []
    monkeypatch.setattr(studio, "verify_revision", lambda path, _: checked.append(path))
    files = set()
    for variant in ({}, {"shared": True}, {"peak": True}):
        root = live.report_root(home, **variant)
        save(root / "Sizing/Plan.json", {"links": links, "source_sha256": {}})
        save(root / "Sizing/Selected/Sizing.json", {})
        studio.publish(**variant)
        data = live.read(root / "Studio.json")
        live.check_wall(root, data)
        if variant.get("peak"):
            assert data["engineering_acceptance"] is False
            assert data["header_attachment"] == "SHARED_NODES"
        else:
            assert "wall_fit_sha256" not in data
        assert set(data["projects"]) == {".ospj", ".osmodel"}
        for item in data["projects"].values():
            path = Path(item["file"])
            assert (
                path.is_relative_to(root / "Layouts/M6") and live.sha(path) == item["sha256"]
            )
            files.add(path)
        assert (root / "Progress.html").as_uri() in Path(data["shared_page"]).read_text(
            encoding="utf8"
        )
    assert len(files) == 6
    assert [p.parents[1].name for p in checked] == ["SharedPair", "PeakPair"]
