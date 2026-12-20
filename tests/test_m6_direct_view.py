import json
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_direct_view as view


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
        projects[suffix] = dict(file=str(file), sha256=view.digest(file))
    studio = dict(shared_page=str(page), projects=projects, model="abc")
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
