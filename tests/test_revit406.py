"""Checks for the temporary Revit 2027 bridge. [REF docs/source/tests/test_revit406.py.md]"""
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest

from components.ui import progress_board as board
from components.ui import revit406 as bridge
from components.ui.r90_revit import Part, box


def _ifc(folder):
    item = Part("BEAM", "F1", 1, "Beam 480*1000", [box((1, 2, 3), (4, 1, 1))])
    return board.write_revit(folder, "M0", [item], {"F1": [.42, "Trial"]})[1]


def test_fix_old_card_and_link_in_memory_only(tmp_path, monkeypatch):
    f = _ifc(tmp_path)
    data = f.read_bytes().replace(b"'Thesis check',$,$,(", b"'Thesis check',$,(")
    f.write_bytes(data.replace(b"'Thesis check',$,(", b"'Thesis check',$,$,("))
    original = f.read_bytes()
    monkeypatch.setattr(bridge, "_expected", lambda layout: {"BEAM": 1})
    assert bridge._checked(f, "M0", "Use") == data
    assert original == f.read_bytes()
    f.write_bytes(data)
    assert bridge._checked(f, "M0", "Use") == data
    for wrong in (data.replace(b"IFCPROPERTYSET", b"INVALID"), data[:-30],
                  data.replace(b"M0 Use", b"M3 Use"), data.replace(b"BEAM'", b"FVD'")):
        f.write_bytes(wrong)
        with pytest.raises(ValueError):
            bridge._checked(f, "M0", "Use")


def test_reject_wrong_group_before_launch(tmp_path):
    for name, colour in [("M-1", "Parts"), ("M0", "../M1"), ("M7", "Use")]:
        with pytest.raises(ValueError):
            bridge.open_revit(tmp_path, name, colour)


def test_reject_metadata_only_sdk_build(tmp_path):
    project = ElementTree.parse(bridge.SOURCE / "ThesisReview.csproj")
    assert project.find(".//Compile[@Include='ThesisReview.cs']") is not None
    dll = tmp_path / bridge.DLL
    dll.write_bytes(b"ThesisReview\x00")
    with pytest.raises(RuntimeError, match="entry point"):
        bridge._verify_entrypoint(dll)


@pytest.mark.parametrize("group,braces,legs", [("M0", 0, 0), ("M2", 0, 20), ("M6", 72, 40)])
def test_mixed_members(group, braces, legs):
    expected = bridge._expected(group)
    assert expected["BRACE"] == braces and expected["FVD"] == legs
    assert expected["WALL"] == expected["PLATE"] == 225


def test_temporary_registration_removed_after_start(tmp_path, monkeypatch):
    session = tmp_path / "view & session"
    session.mkdir()
    addins = tmp_path / "addins"
    exe = tmp_path / "Revit.exe"
    monkeypatch.setattr(bridge, "_addins", lambda: addins)
    monkeypatch.setattr(bridge, "_executable", lambda: exe)
    seen = []

    def start(args, **kwargs):
        seen.append(args)
        [manifest] = addins.glob("*.addin")
        item = ElementTree.parse(manifest).getroot().find("AddIn")
        assert item.attrib["Type"] == "Application"
        assert Path(item.findtext("Assembly")).parent == session
        assert kwargs["env"][bridge.TOKEN] == str(session)
        (session / "started.txt").touch()
        return SimpleNamespace(poll=lambda: None)

    monkeypatch.setattr(bridge.subprocess, "Popen", start)
    bridge._launch(session)
    assert len(seen) == 1
    assert not list(addins.glob("*.addin"))


def test_failure_does_not_remove_user_manifest(tmp_path, monkeypatch):
    own = tmp_path / "user.addin"
    own.write_bytes(b"mine")
    monkeypatch.setattr(bridge, "_addins", lambda: tmp_path)
    monkeypatch.setattr(bridge, "_executable", lambda: tmp_path / "Revit.exe")

    def fail(*args, **kwargs):
        raise OSError("could not start")

    monkeypatch.setattr(bridge.subprocess, "Popen", fail)
    with pytest.raises(OSError):
        bridge._launch(tmp_path)
    assert list(tmp_path.glob("*.addin")) == [own] and own.read_bytes() == b"mine"


def test_low_memory_uses_builtin_ifc_without_revit_start(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "_has_headroom", lambda: False)
    opened = []
    monkeypatch.setattr(bridge.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(bridge, "_build", lambda *_: pytest.fail("Unexpected build"))
    monkeypatch.setattr(bridge.subprocess, "Popen", lambda *_: pytest.fail("Unexpected launch"))
    with pytest.raises(RuntimeError, match="Link IFC"):
        bridge._submit(tmp_path, "M2_Use.ifc")
    assert opened == [tmp_path]
    assert "M2_Use.ifc" in (tmp_path / "Link IFC.txt").read_text(encoding="utf-8")


def test_build_failure_reports_native_link_alternative(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "_has_headroom", lambda: True)
    monkeypatch.setattr(bridge.os, "startfile", lambda _: None, raising=False)

    def fail(*args, **kwargs):
        raise RuntimeError("SDK unavailable")

    monkeypatch.setattr(bridge, "_build", fail)
    with pytest.raises(RuntimeError, match="Link IFC"):
        bridge._submit(tmp_path, "M0_Parts.ifc")
    assert "SDK unavailable" in (tmp_path / "Link IFC.txt").read_text(encoding="utf-8")


def test_native_link_evidence_needs_complete_counts(tmp_path, monkeypatch):
    copy = tmp_path / "M2_Use.ifc"
    copy.write_bytes(b"checked")
    monkeypatch.setattr(bridge, "_checked", lambda *args: b"checked")
    with pytest.raises(ValueError, match="RVT"):
        bridge.check_link(copy)
    (tmp_path / "M2_Use.ifc.RVT").write_bytes(b"local model")
    log = tmp_path / "M2_Use.ifc.log.html"
    rows = {"IfcBeam": 850, "IfcBuildingElementProxy": 20, "IfcPlate": 225,
            "IfcBuildingStorey": 25, "IfcColumn": 450, "IfcSlab": 350, "IfcWall": 225,
            "(Generic Models) DirectShape": 20, "(Columns) DirectShape": 450,
            "(Walls) DirectShape": 225, "(Floors) DirectShape": 350,
            "(Structural Framing) DirectShape": 1075}
    body = "".join(f"<tr><td>{k}<td>{v}\n" for k, v in rows.items())
    log.write_text(body, encoding="utf-8")
    assert bridge.check_link(copy)["objects"] == 2120
    log.write_text(body.replace("DirectShape<td>20", "DirectShape<td>19"), encoding="utf-8")
    with pytest.raises(ValueError, match="Generic Models"):
        bridge.check_link(copy)
