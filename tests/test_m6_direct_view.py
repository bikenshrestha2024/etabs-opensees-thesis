import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_direct_view as view
from tools.kobe_recovery import m6_response_watch as watch
from tools.kobe_recovery import m6_studio_inverted as inverted


def test_studio_trial_link_is_verified_and_idempotent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    base = (view.REF / "Layouts/M6").resolve()
    page = base / "abc/Linked_Analysis_Results.html"
    page.parent.mkdir(parents=True)
    page.write_text("<h1>Results</h1>")
    projects = {}
    for suffix in (".ospj", ".osmodel"):
        file = base / ("Building" + suffix)
        file.write_text("project")
        projects[suffix] = {"file": str(file), "sha256": view.digest(file)}
    studio = {"shared_page": str(page), "projects": projects, "model": "abc"}
    (view.REF / "Studio.json").write_text(json.dumps(studio))
    view.DEST.mkdir(parents=True)
    (view.DEST / "Progress.html").write_text("Progress")
    view.link()
    view.link()
    updated = page.read_text(encoding="utf-8")
    assert updated.count('id="m6-direct"') == 1
    assert (page.parent / updated.split('href="')[1].split('"')[0]).resolve() == (
        view.DEST / "Progress.html"
    ).resolve()
    assert (view.DEST / "Before_Studio_Link.html").read_text() == "<h1>Results</h1>"
    Path(projects[".osmodel"]["file"]).write_text("edited")
    with pytest.raises(ValueError, match="Changed Studio"):
        view.link()


def studio(tmp_path, monkeypatch, *, long_page=False, one_metre=False):
    home = tmp_path.resolve() / "M 6"
    if one_metre:
        home = home / "M6_Edge_Kobe/Load_Path"
    ref = home / "SharedPair"
    monkeypatch.setattr(view, "REF", ref)
    monkeypatch.setattr(view, "DEST", home / "Step_Trials/Direct")
    view.DEST.mkdir(parents=True)
    evidence = view.DEST / "Evidence.html"
    evidence.write_text("Response")
    base = ref / "Layouts/M6"
    model = "abcdef01" * 8
    page = base / model / "Linked_Analysis_Results.html"
    if long_page:
        pad = max(1, 275 - len(str(page)))
        page = base / ("d" * pad) / model / page.name
    page.parent.mkdir(parents=True)
    progress = ref / "Progress.html"
    progress.write_text("Progress")
    url = Path(os.path.relpath(evidence, page.parent)).as_posix()
    page.write_text(
        f'<h1>Results</h1><section id="m6-evidence"><a href="{url}">Live</a>'
        f'<iframe title="M6 histories" src="{url}"></iframe></section>'
        f'<p>{model}</p><a href="{progress.as_uri()}">Progress</a>',
        encoding="utf-8",
    )
    projects = {}
    for name in ("Installed.ospj", "Portable.osmodel"):
        path = base / name
        path.write_text(
            json.dumps({"name": name, "results": page.as_uri(), "nodes": [12, 13]})
        )
        checksum = view.digest(path)
        projects[path.suffix] = {"file": str(path), "sha256": checksum}
        path.with_suffix(".materials.json").write_text(
            json.dumps(
                {
                    "model_sha256": model,
                    "linked_analysis_results": page.as_uri(),
                    "studio_project_sha256": checksum,
                    "support_tags": [32],
                },
                indent=2,
            )
        )
    (ref / "Studio.json").write_text(
        json.dumps(
            {
                "shared_page": str(page),
                "projects": projects,
                "model": model,
            }
        ),
        encoding="utf-8",
    )
    return page, projects


def test_default_preserves_short_verified_page(monkeypatch):
    # A sandbox's temporary directory alone can exceed the path budget.
    original = Path("Layouts/M6") / ("a" * 64) / "Linked_Analysis_Results.html", {}
    monkeypatch.setattr(view, "verify", lambda: original)
    assert view.review_paths() == original


def test_direct_dashboard_opens_current_pair_and_rejects_an_edited_project(
    tmp_path, monkeypatch
):
    studio(tmp_path, monkeypatch)
    page, projects = view.review_paths(short=True)
    for row in projects.values():
        row["materials_sha256"] = view.digest(
            Path(row["file"]).with_suffix(".materials.json")
        )
    model = view.read(view.REF / "Studio.json")["model"]
    receipt = view.REF / view.CURRENT_STUDIO
    receipt.write_text(
        json.dumps({"page": str(page), "model": model, "projects": projects})
    )
    assert view.studio_paths() == (page, projects)
    Path(projects[".osmodel"]["file"]).write_text("edited")
    with pytest.raises(ValueError, match="Current Studio project changed"):
        view.studio_paths()


@pytest.mark.parametrize("portable", [True, False])
def test_current_fvd_card_and_endpoints_are_saved_in_each_studio_format(portable):
    tag, foot, parent, apex = 10, 1, 2, 3
    key = "id" if portable else "tag"
    element = {key: tag, "nodes": [foot, parent]}
    coords = {foot: (0, 0, 0), parent: (4, 0, 3), apex: (2, 0, 3)}
    if portable:
        element.update(type="TwoNodeLink", material_ids=[11])
        nodes = [{key: n, "coords": p} for n, p in coords.items()]
        materials = [{key: 11, "type": "ViscousDamper", "Cd": 5471, "NM": 1}]
    else:
        element.update(kind="damper", device={"cd": 345.197, "nm": 1})
        nodes = [
            {key: n, **dict(zip("xyz", (1000 * x for x in p), strict=True))}
            for n, p in coords.items()
        ]
        materials = []
    project = {
        "elements": [element],
        "nodes": nodes,
        "materials": materials,
        "meta": {"description": "Linked analysis"},
    }
    reference = {
        "studio_element": tag,
        "nodes": [foot, parent],
        "source_frame": "42",
        "portable_material_tag": 11,
    }
    evidence = {
        "fvd_reference_materials": [reference],
        "fvd_placement_locations": [{"solver_tag": tag, "nodes": [foot, parent]}],
    }
    legs = {
        tag: {
            "nodes": [foot, apex],
            "node_i": foot,
            "node_j": apex,
            "parent_nodes": [foot, parent],
            "source_frame": "42",
            "length_m": 13**0.5,
            "parameters": {"K": 350000, "Cd": 5200, "alpha": 0.4},
        }
    }
    inverted.adapt(project, evidence, legs, "verified", portable=portable)
    assert element["nodes"] == reference["nodes"] == [foot, apex]
    assert reference["Cd_kN_s_m_alpha"] == 5200
    assert evidence["native_device_assignment_sha256"] == "verified"
    if portable:
        assert materials[0]["Cd"] == 5200 and materials[0]["NM"] == 1
    else:
        assert element["device"]["cd"] == pytest.approx(5200 / 1000**0.4)
        assert element["device"]["nm"] == 1


def test_long_path_switches_automatically_only_on_windows(tmp_path, monkeypatch):
    original = studio(tmp_path, monkeypatch, long_page=True)
    assert len(str(original[0]).encode("utf-16-le")) >= 520
    result = view.review_paths()
    if os.name == "nt":
        assert result != original
        assert result == view.review_paths(short=True)
    else:
        assert result == original
        assert not (view.REF / "StudioLinks").exists()


def test_review_copy_rebases_both_links_and_preserves_projects(tmp_path, monkeypatch):
    page, originals = studio(tmp_path, monkeypatch)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    target, copies = view.review_paths(short=True)
    assert target.parent.parent == view.REF / "StudioLinks"
    assert target.name == page.name and len(str(target)) < len(str(page))
    evidence = view.DEST / "Evidence.html"
    expected = page.read_text().replace(
        Path(os.path.relpath(evidence, page.parent)).as_posix(), evidence.as_uri()
    )
    assert expected.count(evidence.as_uri()) == 2
    assert target.read_text() == expected
    assert copies.keys() == originals.keys()
    old, new = page.as_uri().encode(), target.as_uri().encode()
    for ext, item in copies.items():
        original = Path(originals[ext]["file"])
        path = Path(item["file"])
        assert path == target.parent / original.name
        assert path.read_bytes() == before[original].replace(old, new)
        assert view.digest(path) == item["sha256"]
        metadata = before[original.with_suffix(".materials.json")]
        assert path.with_suffix(".materials.json").read_bytes() == metadata.replace(
            old, new
        ).replace(originals[ext]["sha256"].encode(), item["sha256"].encode())

    stamps = {p: p.stat().st_mtime_ns for p in target.parent.iterdir()}
    assert view.review_paths(short=True) == (target, copies)
    assert {p: p.stat().st_mtime_ns for p in target.parent.iterdir()} == stamps
    assert all(p.read_bytes() == content for p, content in before.items())
    assert view.verify() == (page, originals)


@pytest.mark.parametrize("kind", ["page", "project", "sidecar"])
def test_changed_review_copy_is_never_overwritten(tmp_path, monkeypatch, kind):
    studio(tmp_path, monkeypatch)
    target, copies = view.review_paths(short=True)
    project = Path(copies[".osmodel"]["file"])
    file = {
        "page": target,
        "project": project,
        "sidecar": project.with_suffix(".materials.json"),
    }[kind]
    file.write_bytes(b"edited")
    with pytest.raises(ValueError, match="Changed Studio review copy"):
        view.review_paths(short=True)
    assert file.read_bytes() == b"edited"


@pytest.mark.parametrize(
    "key", ["model_sha256", "linked_analysis_results", "studio_project_sha256"]
)
def test_bad_original_receipt_blocks_both_copies(tmp_path, monkeypatch, key):
    _, originals = studio(tmp_path, monkeypatch)
    receipt = Path(originals[".osmodel"]["file"]).with_suffix(".materials.json")
    info = json.loads(receipt.read_bytes())
    info[key] = "changed"
    receipt.write_text(json.dumps(info))
    with pytest.raises(ValueError, match="material receipt"):
        view.review_paths(short=True)
    assert not (view.REF / "StudioLinks").exists()


def test_missing_relative_result_prevents_broken_review_link(tmp_path, monkeypatch):
    studio(tmp_path, monkeypatch)
    (view.DEST / "Evidence.html").unlink()
    with pytest.raises(ValueError, match="Missing or external"):
        view.review_paths(short=True)


def test_updated_results_get_a_fresh_copy_and_preserve_prior_review(
    tmp_path, monkeypatch
):
    page, _ = studio(tmp_path, monkeypatch)
    first, _ = view.review_paths(short=True)
    snapshot = {p: p.read_bytes() for p in first.parent.iterdir()}
    with page.open("a", encoding="utf-8") as stream:
        stream.write("<p>Updated results</p>")
    second, projects = view.review_paths(short=True)
    assert second.parent != first.parent
    assert "Updated results" in second.read_text(encoding="utf-8")
    for item in projects.values():
        path = Path(item["file"])
        assert json.loads(path.read_bytes())["results"] == second.as_uri()
    assert all(p.read_bytes() == raw for p, raw in snapshot.items())


def test_register_links_both_studios_without_touching_live_pages(tmp_path, monkeypatch):
    page, originals = studio(tmp_path, monkeypatch)
    monkeypatch.setattr(watch, "DEST", view.DEST)
    old, _ = view.review_paths(short=True)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    materials = view.DEST / "Materials.html"
    assert view.material_file(view.DEST) is None
    assert "Materials.html" not in watch.trial_links({})
    with pytest.raises(ValueError, match="Materials.html"):
        view.link_materials()
    materials.write_text("M6 register")
    assert view.material_file(view.DEST) == materials
    assert 'href="Materials.html"' in watch.trial_links({})
    assert "Materials.html" not in watch.trial_links({"candidate": "GuardedPlan"})
    view.link_materials()
    watch.link_studios()
    view.link_materials()
    assert (view.DEST / "Before_Material_Link.html").read_bytes() == before[page]
    assert page.read_text(encoding="utf8").count("Materials.html") == 1
    target, copies = view.review_paths(short=True)
    assert old != target
    assert target.read_text(encoding="utf8").count(materials.as_uri()) == 1
    assert (
        target.read_text(encoding="utf8").count((view.DEST / "Evidence.html").as_uri())
        == 2
    )
    for ext in originals:
        assert (
            json.loads(Path(copies[ext]["file"]).read_bytes())["results"]
            == target.as_uri()
        )
    assert all(p.read_bytes() == raw for p, raw in before.items() if p != page)


def test_material_link_refuses_wrong_evidence_or_conflicting_anchor(
    tmp_path, monkeypatch
):
    page, _ = studio(tmp_path, monkeypatch)
    (view.DEST / "Materials.html").write_text("M6 register")
    original = page.read_text()
    for invalid in (
        original.replace("Evidence.html", "Other.html"),
        original + '<a id="m6-materials" href="elsewhere">stale</a>',
    ):
        page.write_text(invalid)
        with pytest.raises(ValueError, match="Studio"):
            view.link_materials()
        assert page.read_text() == invalid
        assert not (view.DEST / "Before_Material_Link.html").exists()


def test_watcher_adds_available_register_to_already_linked_page(tmp_path, monkeypatch):
    page, _ = studio(tmp_path, monkeypatch)
    monkeypatch.setattr(watch, "DEST", view.DEST)
    (view.DEST / "Materials.html").write_text("M6 register")
    (view.DEST / "Solver_Review.html").write_text("Review")
    watch.link_studios()
    watch.link_studios()
    assert page.read_text(encoding="utf8").count('id="m6-materials"') == 1
    assert "Solver_Review.html" in watch.trial_links({})
    assert "Materials.html" in watch.trial_links({})


def test_missing_sandbox_path_falls_back_only_for_installed_studio(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    exe = tmp_path / "AppData/Local/Programs/OpenSees Studio/OpenSeesStudio.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"test")
    configured = tmp_path / "missing.exe"
    assert view.studio_executable(configured, ".ospj") == exe
    assert view.studio_executable(configured, ".osmodel") is None
    configured.write_bytes(b"preferred")
    assert view.studio_executable(configured, ".ospj") == configured
    assert view.studio_executable(configured, ".osmodel") == configured


def test_add_layout_screening_after_materials_keeps_both_studio_versions(
    tmp_path_factory, monkeypatch
):
    tmp_path = tmp_path_factory.mktemp("links")
    page, originals = studio(tmp_path, monkeypatch, one_metre=True)
    monkeypatch.setattr(watch, "DEST", view.DEST)
    register = view.DEST / "Materials.html"
    register.write_text("Register")
    view.link_materials()
    first, _ = view.review_paths(short=True)
    initial = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    comparison = view.DEST.parents[3] / "Layouts_Study/Comparison.html"
    assert view.comparison_file(view.DEST) is None
    comparison.parent.mkdir()
    comparison.touch()
    assert "Comparison.html" not in watch.trial_links({})
    comparison.write_text("Layout results")
    assert view.comparison_file(view.DEST) == comparison
    assert view.comparison_file(view.DEST.with_name("GuardedPlan")) is None
    assert 'href="../../../../Layouts_Study/Comparison.html"' in watch.trial_links({})
    assert "M0–M6 screening" in watch.trial_links({})
    assert "Comparison.html" not in watch.trial_links({"candidate": "GuardedPlan"})
    view.link_materials()
    stamp = page.stat().st_mtime_ns
    watch.link_studios()
    assert page.stat().st_mtime_ns == stamp
    assert (view.DEST / "Before_Comparison_Link.html").read_bytes() == initial[page]
    text = page.read_text(encoding="utf8")
    assert text.count("Materials.html") == text.count("Comparison.html") == 1
    assert text.count("M0–M6 screening") == 1
    target, projects = view.review_paths(short=True)
    assert first != target
    short = target.read_text(encoding="utf8")
    assert short.count(comparison.as_uri()) == short.count(register.as_uri()) == 1
    for ext in originals:
        project = Path(projects[ext]["file"])
        assert json.loads(project.read_bytes())["results"] == target.as_uri()
    assert all(p.read_bytes() == raw for p, raw in initial.items() if p != page)


def test_screening_without_register_and_external_sibling_rejected(
    tmp_path_factory, monkeypatch
):
    tmp_path = tmp_path_factory.mktemp("links")
    page, _ = studio(tmp_path, monkeypatch, one_metre=True)
    monkeypatch.setattr(watch, "DEST", view.DEST)
    comparison = view.DEST.parents[3] / "Layouts_Study/Comparison.html"
    comparison.parent.mkdir()
    comparison.write_text("Screen")
    watch.link_studios()
    assert page.read_text(encoding="utf8").count("Comparison.html") == 1
    assert "Materials.html" not in watch.trial_links({})
    comparison.with_name("Other.html").write_text("Other")
    invalid = page.read_text(encoding="utf8").replace("Comparison.html", "Other.html")
    page.write_text(invalid, encoding="utf8")
    with pytest.raises(ValueError, match="Studio"):
        view.link_materials()
    with pytest.raises(ValueError, match="external"):
        view.review_paths(short=True)
    assert page.read_text(encoding="utf8") == invalid


def test_screening_conflicting_backup_never_overwrites_registered_results(
    tmp_path, monkeypatch
):
    page, _ = studio(tmp_path, monkeypatch, one_metre=True)
    original = page.read_bytes()
    comparison = view.DEST.parents[3] / "Layouts_Study/Comparison.html"
    comparison.parent.mkdir()
    comparison.write_text("Screen")
    backup = view.DEST / "Before_Comparison_Link.html"
    backup.write_bytes(b"previous version")
    with pytest.raises(ValueError, match="backup changed"):
        view.link_materials()
    assert page.read_bytes() == original
    assert backup.read_bytes() == b"previous version"


def test_unrecognized_layout_link_stops_both_additions(tmp_path, monkeypatch):
    page, _ = studio(tmp_path, monkeypatch, one_metre=True)
    comparison = view.DEST.parents[3] / "Layouts_Study/Comparison.html"
    comparison.parent.mkdir()
    comparison.write_text("Screen")
    (view.DEST / "Materials.html").write_text("Register")
    url = Path(os.path.relpath(comparison, page.parent)).as_posix()
    with page.open("a", encoding="utf8") as stream:
        stream.write(f'<a href="{url}">Previous saved report</a>')
    original = page.read_bytes()
    with pytest.raises(ValueError, match="Studio link m6-comparison"):
        view.link_materials()
    assert page.read_bytes() == original
    assert not list(view.DEST.glob("Before_*_Link.html"))


@pytest.mark.parametrize(
    ("relative", "resolve", "title", "backup"),
    [
        (
            "Layouts_Study/Mesh.html",
            view.mesh_file,
            "Mesh check",
            "Before_Mesh_Link.html",
        ),
        (
            "Joint_Review/Consistency/Review.html",
            view.stress_file,
            "Stress checks",
            "Before_Stress_Link.html",
        ),
        (
            "Joint_Review/Consistency/NodePhases/Interface.html",
            view.direct_kobe_file,
            "Direct Kobe pilots",
            "Before_Native_Kobe_Link.html",
        ),
    ],
)
def test_study_link_reaches_both_edited_projects_once(
    tmp_path_factory, monkeypatch, relative, resolve, title, backup
):
    tmp_path = tmp_path_factory.mktemp("mesh")
    page, originals = studio(tmp_path, monkeypatch, one_metre=True)
    monkeypatch.setattr(watch, "DEST", view.DEST)
    report = view.DEST.parents[3] / relative
    report.parent.mkdir(parents=True, exist_ok=True)
    report.touch()
    assert resolve(view.DEST) is None
    assert relative not in watch.trial_links({})
    report.write_text("Current basis")
    assert resolve(view.DEST) == report
    assert resolve(view.DEST.with_name("EarlyCutback")) is None
    assert watch.trial_links({}).count(f'href="../../../../{relative}"') == 1
    assert title not in watch.trial_links({"candidate": "GuardedPlan"})
    before = page.read_bytes()
    watch.link_studios()
    assert (view.DEST / backup).read_bytes() == before
    a, _ = view.review_paths(short=True)
    assert a.read_text(encoding="utf8").count(report.as_uri()) == 1
    other = view.DEST.parents[3] / "Layouts_Study/Comparison.html"
    other.parent.mkdir(exist_ok=True)
    other.write_text("Review")
    (view.DEST / "Materials.html").write_text("Register")
    view.link_materials()
    unchanged = page.read_bytes()
    watch.link_studios()
    assert page.read_bytes() == unchanged
    target, copies = view.review_paths(short=True)
    assert target != a
    links = target.read_text(encoding="utf8")
    assert (
        links.count(report.as_uri())
        == links.count(other.as_uri())
        == links.count(title)
        == 1
    )
    for suffix in originals:
        assert (
            json.loads(Path(copies[suffix]["file"]).read_bytes())["results"]
            == target.as_uri()
        )
    report.write_bytes(b"")
    with pytest.raises(ValueError, match="external"):
        view.review_paths(short=True)


def test_mesh_conflict_preserves_shared_directory(tmp_path, monkeypatch):
    page, _ = studio(tmp_path, monkeypatch, one_metre=True)
    mesh = view.DEST.parents[3] / "Layouts_Study/Mesh.html"
    mesh.parent.mkdir()
    mesh.write_text("Current")
    (view.DEST / "Before_Mesh_Link.html").write_bytes(b"changed")
    original = page.read_bytes()
    with pytest.raises(ValueError, match="backup changed"):
        view.link_materials()
    assert page.read_bytes() == original


def test_historical_status_masks_estimates_without_altering_receipts(tmp_path):
    source = tmp_path / "Evidence.json"
    source.write_text("{}")
    now = source.stat().st_mtime
    assert not view.historical(source, {}, now)
    assert view.historical(source, {}, now + 91)
    assert view.historical(source, {"historical": True}, now)
    (tmp_path / "Exit.json").write_text("{}")
    assert view.historical(source, {}, now)
    rows = [
        ["Trial XY", "DYNAMIC", "3.4", "122", "5", "72", "ETA"],
        ["Trial YX", "FAILED", "3", "22", "5", "33", "ETA"],
    ]
    result = view.snapshot_rows(rows)
    assert result[0][1] == "Historical" and result[1][1] == "FAILED"
    assert all(r[-1] == "—" for r in result)
    assert rows[0][1] == "DYNAMIC" and rows[0][-1] == "ETA"


def test_latest_tab_prevents_partial_or_mixed_assignments():
    items = [
        {
            "event": "Kobe",
            "layout": f"M{i}",
            "assignment": axis,
            "roof_X_mm": -123.45,
            "roof_Y_mm": 2,
            "drift_X_pct": -0.65,
            "drift_Y_pct": 1.0,
            "base_X_kN": -13000,
            "base_Y_kN": 300,
            "max_force_kN": 0,
        }
        for i in range(7)
        for axis in ("XY", "YX")
    ]
    data = view.screened_rows(items, "Kobe")
    assert len(data) == 14 and data[-1][:2] == ("M6", "YX")
    assert data[0][4] == "0.6500" and data[0][6] == "13,000"
    with pytest.raises(ValueError, match="both assignments"):
        view.screened_rows(items[:-1], "Kobe")
    with pytest.raises(ValueError, match="Duplicate"):
        view.screened_rows(items + [items[0]], "Kobe")
    items[2]["base_Y_kN"] = float("nan")
    with pytest.raises(ValueError, match="nonfinite"):
        view.screened_rows(items, "Kobe")
