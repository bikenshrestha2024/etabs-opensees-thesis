import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_direct_view as view
from tools.kobe_recovery import m6_response_watch as watch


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


def studio(tmp_path, monkeypatch, *, long_page=False):
    home = tmp_path.resolve() / "M 6"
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
