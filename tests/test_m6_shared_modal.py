"""Reject stale attachment records and incorrect CQC envelopes."""

import pytest

from tools.kobe_recovery.m6_shared_modal import review_demands


def test_shared_demand_fails_closed():
    objects = {
        str(i): {"story": f"Story{i // 4 + 1}", "bay": f"W{i % 4}"} for i in range(100)
    }
    rows = [
        dict(**v, object=k, v_X_kN=10.0, v_Y_kN=1.0, vu_kN=10.0, governing_axis="X")
        for k, v in objects.items()
    ]
    result = {
        "header_attachment": "SHARED_NODES",
        "lintels": rows,
        "modal_mass_gate": "PASS_90_PERCENT",
        "effective_modal_mass_ratio": {"X": 0.95, "Y": 0.92},
        "periods_s": [1.0] * 96,
    }
    assert review_demands(result, objects)["count"] == 100
    with pytest.raises(ValueError):
        review_demands({**result, "top_edge_transfer": {}}, objects)
    with pytest.raises(ValueError):
        review_demands({**result, "lintels": rows[1:] + [rows[-1]]}, objects)
    for invalid in (
        {"header_attachment": "DISTRIBUTED"},
        {"modal_mass_gate": "BELOW_90_PERCENT"},
        {"effective_modal_mass_ratio": {"X": 0.95, "Y": 0.89}},
        {"periods_s": [1.0] * 95},
        {"periods_s": [1.0] * 95 + [float("nan")]},
    ):
        with pytest.raises(ValueError):
            review_demands({**result, **invalid}, objects)
    for invalid in (
        {"governing_axis": "Y"},
        {"story": "Story99"},
        {"bay": "W42"},
        {"v_X_kN": float("nan")},
    ):
        with pytest.raises(ValueError):
            review_demands(
                {**result, "lintels": [{**rows[0], **invalid}, *rows[1:]]}, objects
            )
    rows[3]["vu_kN"] = 11.0
    with pytest.raises(ValueError):
        review_demands(result, objects)


def test_capture_tracks_actual_load_case_and_hinge_only():
    from types import SimpleNamespace

    from tools.kobe_recovery.m6_shared_modal import TracedOps

    backend = SimpleNamespace(
        pattern=lambda *a: None, analyze=lambda n: 0, eleResponse=lambda *a: [0, 0, -7]
    )
    trace = TracedOps(backend)
    trace.pattern("Plain", 8100002, 8100002)
    assert trace.analyze(1) == 0
    assert trace.eleResponse(9000012, "force") == [0, 0, -7]
    assert trace.shears == {(1, "X", 9000012): -7}
    with pytest.raises(ValueError):
        trace.eleResponse(9000012, "force")
    trace.pattern("Plain", 8100003, 8100003)
    trace.analyze(1)
    trace.eleResponse(9000012, "force")
    assert trace.shears[1, "Y", 9000012] == -7


def test_independent_signed_reconstruction(tmp_path):
    import csv

    from tools.kobe_recovery.m6_shared_modal import verify_signed

    tags = {str(i): i + 99 for i in range(100)}
    path = tmp_path / "signed.csv"
    with path.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(("mode", "axis", "object", "spring", "shear_kN"))
        for k in range(1, 97):
            for a in "XY":
                for oid, tag in tags.items():
                    out.writerow(
                        (k, a, oid, tag, (-1 if k == 2 else 1) if k <= 2 else 0)
                    )
    result = {
        "spectrum_config": {"damping": 0.05},
        "periods_s": [1.0] * 96,
        "lintels": [{"object": k, "v_X_kN": 0.0, "v_Y_kN": 0.0} for k in tags],
    }
    assert verify_signed(path, result, tags) == 0
    result["lintels"][1]["v_Y_kN"] = 2.0
    with pytest.raises(ValueError, match="envelope mismatch"):
        verify_signed(path, result, tags)
    with path.open("a") as stream:
        stream.write("1,Y,0,99,1\n")
    with pytest.raises(ValueError, match="signed entry"):
        verify_signed(path, result, tags)


@pytest.mark.parametrize("layout", ["M6", "../M0", "m0", "", "M7"])
def test_fitted_workspace_excludes_existing_m6(tmp_path, layout):
    from tools.kobe_recovery.m6_shared_modal import verify_inputs

    with pytest.raises(ValueError, match="M0"):
        verify_inputs(tmp_path, layout)
    assert not list(tmp_path.iterdir())


def test_fitted_gravity_and_signed_demand_join(tmp_path):
    """Use a synthetic steel M0 case with two equal periods and cancelling signed shears."""
    import csv
    import json

    from components.model.lintel_beam_hinge import lintel_objects
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.shared.file_hashing import sha256_file
    from tools.kobe_recovery.m6_shared_modal import verify_inputs

    def write(path, data):
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(data), encoding="utf8")
        return sha256_file(path)

    one = tmp_path / "outputs" / "core" / "soil" / "One_Metre"
    inputs = one / "Fitted_Kobe/Inputs/M0"
    root = inputs / "Gravity"
    dest = inputs / "Modal_96"
    rd = one.parents[2] / "Export5_RC_Detailing"
    cfg = {"soil": "C", "I": 1, "Z": 0.35, "rmu": 3.5, "omegau": 1.4, "omegas": 1.2}
    site = write(
        rd / "Storey13_OpenSeesPy_ESM_MRSM/run/MRSM/Linear_Combination_Source.json",
        {"model_sha256": "parent", "stiffness_basis": "OPENING_CORNERS", "site": cfg},
    )
    controls = write(rd / "Kobe_Coupling_Wall_Corner_Transfer_Trial.json", {})
    data = "OpenSees_Complete_Model_Data_V118.json"
    source = {"variant": "M0", "source_sha256": {data: "parent"}}
    model = write(root / "model" / data, {})
    config = write(
        root / "model/OpenSees_Complete_Model_Config_V118.json",
        {"outrigger_layout": source},
    )
    identity = {"layout": "M0", "model_sha256": model, "config_sha256": config}
    write(one / "Edge_Beams/Gravity/M0/Verified.json", identity)
    base = {"anchors": PROJECT_PRIMARY_32, "model": model, "stations": list(range(23))}
    write(root / "Base_Transfer.json", base)
    write(dest / "Base_Transfer.json", base)
    write(root / "Devices.json", {"model_sha256": model, "links": []})
    ids = {"n_storeys": 25}
    write(
        root / "model/OpenSees_Complete_Export_Report_V118.json",
        {"input_identity": ids},
    )
    objects = lintel_objects()
    tags = {oid: i + 100 for i, oid in enumerate(objects)}
    write(
        root / "model/OpenSees_Complete_Element_Map_V118.json",
        {"AREA:" + oid: [1, 2, tag, 3, 4, 5, 6, 7, 8] for oid, tag in tags.items()},
    )
    states = {}
    for name in ("Full", "Self", "Edge", "Slab", "Seismic"):
        states[name] = {"applied_kN": 32, "error_kN_kNm": [0] * 6}
        write(root / f"{name}.json", states[name])
        (root / f"{name}_Supports.csv").write_text(
            "tag,Fz_kN\n" + "".join(f"{t},1\n" for t in PROJECT_PRIMARY_32)
        )
    record = dict(
        **identity,
        supports=32,
        mapped=23,
        devices=0,
        header_attachment="SHARED_NODES",
        states=states,
        artifacts={
            p.relative_to(root).as_posix(): sha256_file(p)
            for p in root.rglob("*")
            if p.is_file()
        },
    )
    gravity = write(root / "Verified.json", record)
    signed = dest / "Signed_Modal_Shears.csv"
    with signed.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(("mode", "axis", "object", "spring", "shear_kN"))
        for k in range(1, 97):
            for a in "XY":
                for oid, tag in tags.items():
                    out.writerow((k, a, oid, tag, {1: 5, 2: -2}.get(k, 0)))
    demand = {
        "basis": "TBI",
        "nmodes": 96,
        "input_identity": ids,
        "gravity_patterns_removed": True,
        "jamb_connection": "DETERMINATE_JAMB_LINKS",
        "shared_gravity_sha256": gravity,
        "site_reference_sha256": site,
        "model_data_sha256": model,
        "model_config_sha256": config,
        "support_case": "PHYSICAL_32",
        "seismic_mass_policy": "SOURCE_DISTRIBUTED",
        "header_attachment": "SHARED_NODES",
        "spectrum_config": dict(**cfg, damping=0.05, limit_state="ULS"),
        "geometry_and_detailing_controls_sha256": controls,
        "engineering_acceptance": "RESEARCH_ONLY",
        "wall_slab_links": 0,
        "wall_corner_links": 0,
        "wall_return_stations": 0,
        "modal_mass_gate": "PASS_90_PERCENT",
        "effective_modal_mass_ratio": {"X": 0.94, "Y": 0.93},
        "periods_s": [1.0] * 96,
        "signed_shears_sha256": sha256_file(signed),
        "lintels": [
            {
                "object": k,
                "story": v["story"],
                "bay": v["bay"],
                "v_X_kN": 3.0,
                "v_Y_kN": 3.0,
                "governing_axis": "X",
                "vu_kN": 3.0,
            }
            for k, v in objects.items()
        ],
    }
    path = dest / "Demand.json"
    digest = write(path, demand)
    write(
        dest / "Shared_Review.json",
        {
            "gravity_sha256": gravity,
            "demand_sha256": digest,
            "signed_shears_sha256": sha256_file(signed),
            "count": 100,
            "static_solves": 192,
            "modal_mass_ratio": demand["effective_modal_mass_ratio"],
        },
    )
    write(dest / "Verified.json", {"demand": digest, "layout": "M0"})
    assert verify_inputs(one, "M0") == path
    write(dest / "Verified.json", {"demand": digest, "layout": "M1"})
    with pytest.raises(ValueError, match="receipt"):
        verify_inputs(one, "M0")
    write(dest / "Verified.json", {"demand": digest, "layout": "M0"})
    write(root / "Verified.json", dict(**record, note="changed"))
    with pytest.raises(ValueError, match="gravity"):
        verify_inputs(one, "M0")
    write(root / "Verified.json", record)
    with signed.open("a") as stream:
        stream.write("1,X,474,999,1\n")
    with pytest.raises(ValueError, match="signed"):
        verify_inputs(one, "M0")
    path = root / "Full_Supports.csv"
    path.write_text(path.read_text().replace("76,1", "1,1"))
    record["artifacts"][path.name] = sha256_file(path)
    write(root / "Verified.json", record)
    with pytest.raises(ValueError, match="Support reaction"):
        verify_inputs(one, "M0")


def test_prepare_only_runs_missing_stages_and_rechecks_receipts(tmp_path, monkeypatch):
    import subprocess
    import sys

    from tools.kobe_recovery import m6_shared_modal as shared

    (tmp_path / "edge_modal.py").touch()
    gravity, _ = shared._folders(tmp_path, "M0")
    gravity.mkdir(parents=True)
    (gravity / "Verified.json").touch()
    calls = []
    checked = []

    def worker(args, *, cwd, check):
        assert check and cwd == tmp_path
        assert args[:5] == [sys.executable, "-B", "-u", "-m", shared.__name__]
        layout, stage = args[-3], args[-1]
        calls.append((layout, stage))
        root, dest = shared._folders(cwd, layout)
        target = root if stage == "gravity" else dest
        target.mkdir(parents=True)
        (target / "Verified.json").touch()

    def verify(one, layout):
        checked.append(layout)
        _, dest = shared._folders(one, layout)
        assert (dest / "Verified.json").is_file()
        return dest / "Demand.json"

    monkeypatch.setattr(shared, "verify_inputs", verify)
    monkeypatch.setattr(subprocess, "run", worker)
    monkeypatch.setattr(
        shared,
        "_fitted_gravity",
        lambda one, layout, root: (root / "Verified.json").read_bytes(),
    )
    shared.prepare(tmp_path)
    expected = [
        (layout, stage)
        for layout in shared.FITTED_LAYOUTS
        for stage in ("gravity", "modal")
    ]
    assert calls == expected[1:]
    assert checked == list(shared.FITTED_LAYOUTS)
    calls.clear()
    shared.prepare(tmp_path)
    assert not calls
    assert checked == list(shared.FITTED_LAYOUTS) * 2


def test_prepare_stops_on_partial_folder(tmp_path):
    from tools.kobe_recovery import m6_shared_modal as shared

    (tmp_path / "edge_modal.py").touch()
    root, _ = shared._folders(tmp_path, "M0")
    root.mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        shared.prepare(tmp_path)
    assert not list(root.iterdir())


def test_wait_for_worker_memory(monkeypatch):
    import time
    from types import SimpleNamespace

    import psutil

    from tools.kobe_recovery.m6_shared_modal import _wait_for_ram

    available = iter((2, 2.9, 3))
    waits = []
    monkeypatch.setattr(
        psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=next(available) * 2**30),
    )
    monkeypatch.setattr(time, "sleep", waits.append)
    _wait_for_ram()
    assert waits == [30, 30]
