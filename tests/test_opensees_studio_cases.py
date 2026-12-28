"""[REF docs/source/components/ui/opensees_studio_cases.py.md]"""
import json
from types import SimpleNamespace

import pytest

from components.ui import opensees_studio_cases as cases
from components.ui import opensees_studio_project as project


def _row(method, name, state="ULS", ex=1.0, ey=0.0, status="REQUIRES_RESPONSE_BASIS", system="parallel"):
    return dict(method=method, case=name, state=state, status=status, system=system, note="Review it.",
                load_pattern_factors={"Dead": 1.0, "Live": 0.3, "Roof": 0.0}, Ex_factor=ex, Ey_factor=ey,
                X_eccentricity="Eplus", Y_eccentricity="Eplus")


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    basis = dict(site={})
    monkeypatch.setattr(cases, "latest_static_basis", lambda case, state: (tmp_path / "saved.json", basis) if state == "ULS" else None)
    monkeypatch.setattr(cases, "static_earthquake_patterns", lambda *a: {
        ("X", "Eplus"): {9: [10.0, 0, 0, 0, 0, -2.0]}, ("Y", "Eplus"): {9: [0, 8.0, 0, 0, 0, 3.0]}})
    monkeypatch.setattr(cases, "design_spectrum", lambda state, site: ([0.1, 1.0], [2.0, 1.0]))
    schedule = [_row("ESM", "ESM_ULS_E_X_POS_PARALLEL_XEplus"), _row("ESM", "ESM_ULS_E_X_NEG_PARALLEL_XEplus", ex=-1.0),
                _row("MRSM", "MRSM_ULS_E_X_POS_PARALLEL_XEplus"), _row("MRSM", "MRSM_ULS_E_X_NEG_PARALLEL_XEplus", ex=-1.0),
                _row("ESM", "ESM_SLS_E_X_POS_PARALLEL_XEplus", state="SLS"),
                _row("ESM", "ESM_ULS_VERTICAL_POS", status="REVIEW_VERTICAL_APPLICABILITY")]
    return cases.earthquake_catalog(SimpleNamespace(root=tmp_path), schedule)


def test_catalog_keeps_signed_static_rows_and_lists_what_is_missing(catalog):
    assert [r["earthquake"] for r in catalog["static"]] == [[["ESM ULS EX +5% ecc", 1.0]], [["ESM ULS EX +5% ecc", -1.0]]]
    assert catalog["static"][0]["gravity"] == [["Dead", 1.0], ["Live", 0.3]]
    assert [r["name"] for r in catalog["peaks"]] == ["MRSM_ULS_E_X"]  # a peak has no sign
    assert any(text.startswith("SLS earthquake cases: run the ESM drift stage") for text in catalog["not_exported"])
    assert any("ESM_ULS_VERTICAL_POS" in text for text in catalog["not_exported"])


def test_studio_initial_matches_model_factors_and_esm_basis(tmp_path, monkeypatch):
    from components.nbc105.esm_drift_pdelta import initial_rows
    case = SimpleNamespace(root=tmp_path, model_sha256="m", config_sha256="c", config_path=tmp_path / "cfg",
                           payload=dict(unfactored_patterns={p: {"1": [1]} for p in ("Self Weight", "Live")}))
    case.config_path.write_text("{}")
    drift = tmp_path / "run" / "DRIFT_ULS" / cases.DRIFT_RESULT
    initial = tmp_path / "run" / "IS_INITIAL" / "Initial.json"
    initial.parent.mkdir(parents=True)
    basis = dict(site={}, esm_axes={k: dict(adopted_s=2., base_shear_kN=100.) for k in "XY"})
    monkeypatch.setattr(cases, "latest_static_basis", lambda *args: (drift, basis))
    monkeypatch.setattr(cases, "static_earthquake_patterns", lambda *args: {
        (k, ecc): {} for k in "XY" for ecc in ("Eplus", "Eminus")})
    monkeypatch.setattr(cases, "design_spectrum", lambda *args: ([], []))
    data = dict(**basis, model_sha256="m", config_sha256="c", limit_state="ULS",
                combinations=initial_rows({"Self Weight": "DEAD", "Live": "OTHER_LIVE"}))
    initial.write_text(json.dumps(data))
    schedule = [_row("ESM", "ESM_ULS_E_X_POS_PARALLEL_XEplus")]
    catalog = cases.earthquake_catalog(case, schedule)
    rows = catalog["static"]
    out = cases.portable_fields(catalog, [dict(id=1, name="Self Weight"), dict(id=2, name="Live"),
                                          dict(id=3, name="Dead")], [], [], 4)
    initial_cases = [r for r in out["analyses"] if r["name"].startswith("IS_INITIAL_")]
    assert len(initial_cases) == 8 and all(r["p_delta"] for r in initial_cases)
    assert initial_cases[-1]["pattern_factors"] == [.5, 1.2, -1.5]
    assert len(out["combinations"][0]["terms"]) == 1
    assert len(rows) == 9 and rows[-1]["earthquake"] == [["ESM ULS EY +5% ecc", -1.5]]
    assert dict(rows[-1]["gravity"]) == {"Self Weight": 1.2, "Live": .5}
    data["combinations"][0]["Ex_factor"] = 1
    initial.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="factors"):
        cases.earthquake_catalog(case, schedule)
    data["combinations"][0]["Ex_factor"] = 1.5
    data["esm_axes"] = dict(basis["esm_axes"], X=dict(adopted_s=2., base_shear_kN=99.))
    initial.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="base_shear_kN"):
        cases.earthquake_catalog(case, schedule)


def test_recorder_companion_rejects_cross_case_or_stale_results(tmp_path):
    from components.ui.opensees_studio_runs import _recorder_links
    case = SimpleNamespace(root=tmp_path / "M3", model_sha256="m", config_sha256="c")
    path = tmp_path / "Linear_review" / "20261224"
    path.mkdir(parents=True)
    for name in ("Review.html", "Storeys.csv", "Recorders.csv"):
        (path / name).touch()
    src = path / "Sources.csv"
    src.write_text(f"layout,model,config,ESM\nM3,m,c,{case.root / 'drift.json'}\n", encoding="utf8")
    assert "#Storeys" in _recorder_links(case) and "#Recorders" in _recorder_links(case)
    assert "#ShearChanges" not in _recorder_links(case)
    (path / "ShearChanges.csv").touch()
    assert "#ShearChanges" in _recorder_links(case)
    (path / "ShearSummary.csv").touch()
    assert "#ShearSummary" in _recorder_links(case)
    (path / "Locations.csv").touch()
    assert "#Locations" in _recorder_links(case)
    assert "#References" not in _recorder_links(case)
    for name in ("ShearByMethod.csv", "Recorders.xlsx", "Recorders.docx", "References.csv"):
        (path / name).touch()
    links = _recorder_links(case)
    assert all(s in links for s in ("#ShearByMethod", "Recorders.xlsx", "Recorders.docx", "#References", "#Sources"))
    case.config_sha256 = "stale"
    assert not _recorder_links(case)
    case.config_sha256 = "c"
    src.write_text(f"layout,model,config,ESM\nM3,m,c,{tmp_path / 'M4' / 'drift.json'}\n", encoding="utf8")
    assert not _recorder_links(case)


def test_portable_fields_reference_existing_cases(catalog):
    patterns = [dict(id=1, name="Dead"), dict(id=2, name="Live")]
    excitation = [dict(id=i, name=f"Kobe {c} → {a}") for i, (c, a) in enumerate((c, a) for c in "AB" for a in "XY")]
    for row in excitation:
        row["id"] += 3
    motions = [dict(event="Kobe", component=c, dt=0.01, npts=n) for c, n in (("A", 5), ("B", 4))]
    out = cases.portable_fields(catalog, patterns, excitation, motions, 4)
    ids = [p["id"] for p in patterns + excitation + out["load_patterns"]]
    assert len(set(ids)) == len(ids)
    by_id = {a["id"]: a for a in out["analyses"]}
    assert min(by_id) == 4 and len(by_id) == len(out["analyses"])
    combos = {c["name"]: c for c in out["combinations"]}
    assert set(combos) == {"ESM_ULS_ENVELOPE", "MRSM_ULS_E_X"}
    assert {by_id[t["ref_id"]]["type"] for t in combos["ESM_ULS_ENVELOPE"]["terms"]} == {"Static"}
    assert [by_id[t["ref_id"]]["name"] for t in combos["MRSM_ULS_E_X"]["terms"]] == ["SEISMIC_GRAVITY_1", "MRSM_ULS_X_CENTRED"]
    names = {row["id"]: row["name"] for row in excitation}
    history = {a["name"]: a for a in out["analyses"] if a["type"] == "Transient"}
    assert [names[i] for i in history["LTHA_Kobe_XY"]["pattern_ids"]] == ["Kobe A → X", "Kobe B → Y"]
    assert [names[i] for i in history["LTHA_Kobe_YX"]["pattern_ids"]] == ["Kobe B → X", "Kobe A → Y"]
    assert history["LTHA_Kobe_XY"]["n_steps"] == 3 and history["LTHA_Kobe_XY"]["modal_damping"] <= 0.05


def test_saved_basis_must_match_this_model(tmp_path):
    case = SimpleNamespace(root=tmp_path, model_sha256="a", config_sha256="c")
    folder = tmp_path / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/run/DRIFT_ULS"
    folder.mkdir(parents=True)
    saved = dict(model_sha256="b", config_sha256="c", limit_state="ULS")
    (folder / cases.DRIFT_RESULT).write_text(json.dumps(saved), encoding="utf-8")
    assert cases.latest_static_basis(case, "ULS") is None
    (folder / cases.DRIFT_RESULT).write_text(json.dumps(dict(saved, model_sha256="a")), encoding="utf-8")
    assert cases.latest_static_basis(case, "ULS")[1]["model_sha256"] == "a"


def test_released_supports_carry_mass_and_fixed_ones_do_not():
    payload = dict(supports={"1": [1] * 6}, nodal_mass={"1": 2.0, "2": 3.0})
    assert cases.horizontal_masses(payload) == {1: (0.0, 2.0), 2: (3.0, 3.0)}


def _studio_copy():
    copy = dict(nodes=[dict(tag=n) for n in (1, 2, 3)], settings={},
                elements=[dict(tag=100001, nodes=[1, 2], mat=4, sec=7, kind="truss")])
    evidence = dict(fvd_reference_materials=[], fvd_override_problems=[],
                    element_assignments=[dict(studio_element=100001, source_object="12")])
    return copy, evidence


def test_sized_legs_replace_their_host_braces(monkeypatch):
    size = dict(K=2000.0, Cd=1000.0, alpha=0.5)
    leg = dict(tag=710001, node_i=1, node_j=3, storey=13, bay="4-FG", source_frame="12", parameters=size)
    copy, evidence = _studio_copy()
    lines = []
    monkeypatch.setattr(cases, "sized_dampers", lambda case: dict(legs=[leg], hosts=[100001], nominal=size))
    project._apply_sized_dampers(copy, lines, evidence, None)
    (damper,) = copy["elements"]
    assert (damper["kind"], damper["nodes"], damper["device"]["k_el"]) == ("damper", [1, 3], 2.0)
    assert damper["device"]["cd"] == pytest.approx(1000 / 1000 ** 0.5)
    assert evidence["fvd_replaced_braces"][0]["source_object"] == "12"
    assert "ViscousDamper" in lines[-1] and copy["settings"]["thesis_fvd_labels"] == {"710001": "FVD · Storey 13 · 4-FG"}


def test_layout_without_dampers_gets_only_the_reference_size(monkeypatch):
    size = dict(K=2000.0, Cd=1000.0, alpha=0.5)
    copy, evidence = _studio_copy()
    monkeypatch.setattr(cases, "sized_dampers", lambda case: dict(legs=[], hosts=[], nominal=size))
    project._apply_sized_dampers(copy, [], evidence, None)
    assert [e["kind"] for e in copy["elements"]] == ["truss"]
    assert copy["settings"]["thesis_fvd_reference"] == size
    assert evidence["fvd_nominal_size"]["applied_to_studio_assembly"] is False


def test_studio_trees_show_combinations_and_the_reference_damper():
    widgets = pytest.importorskip("PySide6.QtWidgets")
    core = pytest.importorskip("PySide6.QtCore")
    from components.ui import opensees_studio_native as native

    app = widgets.QApplication.instance() or widgets.QApplication([])

    class Explorer(widgets.QTreeWidget):
        def refresh(self, project):
            pass

    native._ogunc_combination_tree(Explorer)
    tree = Explorer()
    row = SimpleNamespace(id=1, name="MRSM_ULS_E_X", combination_type="LinearAdd",
                          terms=[SimpleNamespace(source="case", ref_id=4, factor=1.0)])
    shown = SimpleNamespace(combinations=[row], analyses=[SimpleNamespace(id=4, name="GRAVITY")])
    for _ in range(2):  # a second refresh must not repeat the branch
        tree.refresh(shown)
    seen = [item for i in range(tree.topLevelItemCount()) if not (item := tree.topLevelItem(i)).isHidden()]
    assert [item.text(0) for item in seen] == ["Combinations (1)"]      # a project without member groups shows no empty branch
    assert seen[0].child(0).toolTip(0) == "1 × GRAVITY"
    tree.refresh(None)
    assert [item.text(0) for i in range(tree.topLevelItemCount()) if not (item := tree.topLevelItem(i)).isHidden()] == ["Combinations (0)"]

    tcl = widgets.QTreeWidget()
    materials = widgets.QTreeWidgetItem(widgets.QTreeWidgetItem(tcl, ["Model"]), ["Materials"])
    materials.setData(0, core.Qt.UserRole, ("materials", None))
    native._tcl_fvd_material_tree(tcl, SimpleNamespace(
        elements={}, settings={"thesis_fvd_reference": dict(K=2000.0, Cd=1000.0, alpha=0.5)}))
    assert materials.child(0).text(0).startswith("FVD reference size")
    assert app is not None
