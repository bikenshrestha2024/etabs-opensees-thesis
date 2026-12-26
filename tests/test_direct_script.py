"""The plain OpenSeesPy script of a nonlinear run gives the same building and the same response on its own.

[REF docs/source/components/model/direct_script.py.md]
"""
import csv
import math
import os
from pathlib import Path
import subprocess
import sys

import openseespy.opensees as ops
import pytest

from components.model import direct_script as ds

MOTION = [round(12.0 * math.sin(0.35 * i) + 4.0 * math.sin(0.9 * i), 6) for i in range(60)]          # m/s2, strong enough to yield


def frame():
    """Two columns and a floor of four shells on a rigid diaphragm, with gravity held constant."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, (x, y) in enumerate(((0, 0), (3, 0), (6, 0), (0, 3), (3, 3), (6, 3), (0, 6), (3, 6), (6, 6)), 1):
        ops.node(tag, float(x), float(y), 3.0)
        ops.mass(tag, 4.0, 4.0, 4.0, 0.0, 0.0, 0.0)
    ops.section("ElasticMembranePlateSection", 1, 3.0e7, 0.2, 0.15, 0.0)
    for tag, nodes in enumerate(((1, 2, 5, 4), (2, 3, 6, 5), (4, 5, 8, 7), (5, 6, 9, 8)), 1):
        ops.element("ShellMITC4", tag, *nodes, 1)
    ops.uniaxialMaterial("Steel02", 1, 420.0e3, 2.0e8, 0.01, 18.0, 0.925, 0.15)
    ops.uniaxialMaterial("Concrete02", 2, -30.0e3, -0.002, -6.0e3, -0.006, 0.1, 2.5e3, 2.0e6)
    ops.geomTransf("PDelta", 1, 1.0, 0.0, 0.0)
    for corner in (1, 3, 7, 9):
        ops.node(100 + corner, *ops.nodeCoord(corner)[:2], 0.0)
        ops.fix(100 + corner, *[1] * 6)
        ops.section("Fiber", 10 + corner, "-GJ", 1.0e5)
        ops.patch("rect", 2, 6, 6, -0.2, -0.2, 0.2, 0.2)
        ops.layer("straight", 1, 3, 5.0e-4, -0.16, -0.16, -0.16, 0.16)
        ops.layer("straight", 1, 3, 5.0e-4, 0.16, -0.16, 0.16, 0.16)
        ops.beamIntegration("Lobatto", corner, 10 + corner, 5)
        ops.element("forceBeamColumn", 20 + corner, 100 + corner, corner, 1, corner)
    ops.node(50, 3.0, 3.0, 3.0)
    ops.fix(50, 0, 0, 1, 1, 1, 0)
    ops.rigidDiaphragm(3, 50, *range(1, 10))
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for tag in range(1, 10):
        ops.load(tag, 1.0, 0.0, -30.0, 0.0, 0.0, 0.0)            # a small sway that stays after gravity
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-8, 30, 0)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.25)
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(4) == 0
    ops.loadConst("-time", 0.0)
    ops.wipeAnalysis()


def shake():
    ops.rayleigh(0.2, 0.0, 0.0, 0.001)
    ops.timeSeries("Path", 7, "-dt", 0.01, "-values", *MOTION, "-factor", 1.0)
    ops.pattern("UniformExcitation", 7, 1, "-accel", 7)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-8, 45, 0)
    ops.algorithm("KrylovNewton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient", "-noWarnings")


METHODS = ((("KrylovNewton", "-iterate", "current", "-increment", "current", "-maxDim", 20), 45),)


def written(folder):
    script = ds.Script(ops).start()
    try:
        frame()
        shake()
        return script.write(folder / "model.py", title="Test frame", dt=0.01, end=0.6, tolerance=1e-8, methods=METHODS, floors={"Storey 1": 50})
    finally:
        script.stop()


def run(path, *arguments):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run([sys.executable, path.name, *arguments], cwd=path.parent, env=env, capture_output=True, text=True, timeout=90)


def test_the_script_alone_repeats_the_response(tmp_path):
    path = written(tmp_path)
    ops.test("NormDispIncr", 1e-8, 45, 0)
    ops.algorithm(*METHODS[0][0])
    expected, rest = [], [ops.nodeDisp(50, d) for d in (1, 2, 6)]        # floors count from their position after gravity
    assert abs(rest[0]) > 1e-5
    for _ in range(60):
        assert ops.analyze(1, min(0.01, 0.6 - ops.getTime())) == 0           # the runner ends on the last record time too
        expected.append([ops.getTime(), *(ops.nodeDisp(50, d) - r for d, r in zip((1, 2, 6), rest))])
    ops.wipe()
    done = run(path)
    assert done.returncode == 0, done.stderr[-800:]
    rows = [[float(v) for v in row] for row in list(csv.reader((tmp_path / "model_floors.csv").open()))[1:]]
    assert max(abs(r[1]) for r in expected) > 5e-3
    assert rows == expected


def test_the_script_uses_only_openseespy_and_the_standard_library(tmp_path):
    text = written(tmp_path).read_text(encoding="utf-8")
    ops.wipe()
    imports = [line for line in text.splitlines() if line.startswith(("import ", "from "))]
    assert imports == ["import csv", "import sys", "import openseespy.opensees as ops"]
    for line in ("ops.node(1, 0.0, 0.0, 3.0)", "ops.element('ShellMITC4', 1, 1, 2, 5, 4, 1)", "ops.rigidDiaphragm(3, 50, 1, 2, 3, 4, 5, 6, 7, 8, 9)"):
        assert line in text.splitlines()
    assert str(Path.home()) not in text and "components" not in text


def test_zero_seconds_stops_after_gravity_and_counts_the_model(tmp_path):
    path = written(tmp_path)
    ops.wipe()
    done = run(path, "0")
    assert done.returncode == 0, done.stderr[-800:]
    assert "14 nodes, 8 elements" in done.stdout
    assert "270.0 kN" in done.stdout                                  # nine loads of 30 kN reach the four supports
    assert not (tmp_path / "model_floors.csv").exists()


def test_a_wipe_starts_the_script_again():
    script = ds.Script(ops).start()
    try:
        ops.wipe()
        ops.model("basic", "-ndm", 2, "-ndf", 3)
        ops.node(1, 0.0, 0.0)
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
    finally:
        script.stop()
        ops.wipe()
    assert script.lines == ["ops.wipe()", "ops.model('basic', '-ndm', 3, '-ndf', 6)"]


def test_a_solver_object_becomes_the_built_in_solver():
    script = ds.Script(ops)
    script.add("system", ("PythonSparse", {"solver": object(), "scheme": "CSR"}))
    assert script.lines[-1] == "ops.system('UmfPack')"


def test_stop_gives_the_original_commands_back():
    before = {name: getattr(ops, name) for name in ds.COMMANDS if hasattr(ops, name)}
    script = ds.Script(ops).start()
    assert ops.node is not before["node"]
    script.stop()
    script.stop()
    assert {name: getattr(ops, name) for name in before} == before


def test_a_command_that_cannot_be_written_is_named_not_dropped():
    script = ds.Script(ops)
    with pytest.raises(ValueError, match="region"):
        script.add("region", (1, "-ele", object()))


def test_the_building_runner_records_the_model_and_stops_before_the_first_step():
    text = (Path(ds.__file__).parents[1] / "nonlinear_time_history/building_exploratory.py").read_text(encoding="utf-8")
    places = [text.index(part) for part in ("direct_script.begin()", "assembled_report=build_complete_model(", "case/direct_script.NAME",
                                            "while ops.getTime()<end-1e-10:")]
    assert places == sorted(places)


def test_node_speeds_that_were_put_back_are_left_out(tmp_path):
    script = ds.Script(ops)
    script.add("node", (1, 0.0, 0.0, 0.0))
    for value in (0.3, 0.0):
        script.add("setNodeVel", (1, 2, value, "-commit"))
    script.add("setNodeVel", (1, 3, 0.5, "-commit"))
    path = script.write(tmp_path / "model.py", title="x", dt=0.01, end=1.0, tolerance=1e-5, methods=METHODS, floors={})
    model = path.read_text(encoding="utf-8").split("# Earthquake.")[0]
    lines = [line for line in model.splitlines() if line.startswith("ops.")]
    assert lines == ["ops.node(1, 0.0, 0.0, 0.0)", "ops.setNodeVel(1, 3, 0.5, '-commit')"]


class Solver:
    """Accepts any region command."""

    def region(self, *arguments):
        return None


def test_an_unwritable_command_never_stops_the_run(tmp_path, capsys, monkeypatch):
    solver = Solver()
    script = ds.Script(solver).start()
    solver.region(1, "-ele", object())
    monkeypatch.setattr(ds, "_current", script)
    settings = dict(title="x", dt=0.01, end=1.0, tolerance=1e-5, methods=METHODS, floors={})
    assert ds.finish(tmp_path / "model.py", **settings) is None
    assert "region" in capsys.readouterr().err and not (tmp_path / "model.py").exists()


def test_numbers_of_numpy_are_written_as_plain_numbers():
    np = pytest.importorskip("numpy")
    script = ds.Script(ops)
    script.add("node", (np.int64(4), np.float64(0.1), *np.array([1.5, 2.5])))
    assert script.lines == ["ops.node(4, 0.1, 1.5, 2.5)"]


def test_portable_model_rebuilds_without_project(tmp_path):
    """Exercise the generated code with just OpenSeesPy and the standard library."""
    import runpy
    from components.model.linear_domain import write_native
    recorder = ds.Script(ops).start()
    try:
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n in range(1, 50):
            ops.node(n, 0., 0., float(n))
        ops.fix(1, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("PDelta", 1, 1., 0., 0.)
        ops.element("elasticBeamColumn", 100, 1, 2, .1, 1e6, 4e5, .01, .02, .03, 1)
        ops.mass(2, 1., 1., 1., 0., 0., 0.)
        models = {}
        for key, factor in (("gravity", 1.), ("uls", .3), ("sls", .3)):
            lines = recorder.lines.copy()
            lines += ["ops.timeSeries('Linear', 700001)", "ops.pattern('Plain', 700001, 700001)",
                      f"ops.load(2, 0.0, 0.0, {-factor}, 0.0, 0.0, 0.0)"]
            models[key] = lines
    finally:
        recorder.stop()
    device = ["ops.uniaxialMaterial('ViscousDamper', 20, 1000., 25., 0.4, 0.)",
              "ops.element('twoNodeLink', 20, 2, 3, '-mat', 20, '-dir', 1)"]
    path = tmp_path / "M2.py"
    write_native(path, models, device, {"layout": "M2", "patterns": {700001: "Live"}})
    tcl = path.with_suffix(".tcl").read_text(encoding="utf-8")
    assert "pattern Plain 700001 700001 {" in tcl
    assert "        load 2 0.0 0.0 -1.0 0.0 0.0 0.0" in tcl
    assert "if {!$linearOnly}" in tcl and "element twoNodeLink 20 2 3" in tcl
    build = runpy.run_path(str(path))["build"]
    build()
    assert ops.getEleTags() == [20, 100]
    assert ops.getNodeLoadData(700001)[2] == -1.
    assert ops.nodeMass(2, 1) == 1.
    assert len(ops.getNodeTags()) == 49
    build("sls", linear=True)
    assert ops.getEleTags() == [100]
    assert ops.getNodeLoadData(700001)[2] == -.3
    with pytest.raises(ValueError):
        build("wrong")
    ops.wipe()

def test_portable_index_requires_both_intact_scripts(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from components.model.linear_domain import verified_script
    from components.sections import retained_fvd
    from components.shared.file_hashing import sha256_file

    monkeypatch.setattr(retained_fvd, "study_layout", lambda case: True)
    case = SimpleNamespace(root=tmp_path / "M2", model_sha256="model", config_sha256="config")
    folder = tmp_path / "OpenSees_Python" / "latest"
    folder.mkdir(parents=True)
    py, tcl = folder / "M2.py", folder / "M2.tcl"
    py.write_text("model")
    tcl.write_text("domain")
    index = folder / "Domains.csv"
    data = "layout,model,config,coupling,script_sha256,tcl_sha256\n"
    data += "".join(f"M{i},model,config,TBI,{sha256_file(py)},{sha256_file(tcl)}\n" for i in range(7))
    index.write_text(data)
    assert verified_script(case) == py
    index.write_text(data.replace(",TBI,", ",shell,"))
    assert verified_script(case) is None
    index.write_text(data)
    tcl.write_text("modified")
    assert verified_script(case) is None
    tcl.write_text("domain")
    case.model_sha256 = "new"
    assert verified_script(case) is None

def test_the_written_scripts_take_the_floor_weights_of_table_5_1():
    """Dead load in full, 0.3 of the ordinary live load and 0.6 of storage, read with the column names of the saved story table."""
    from components.model.linear_domain import floor_weights

    row = dict(dead_load_kN="1000", other_live_load_kN="200", storage_live_load_kN="50")
    assert floor_weights([row, dict(row, dead_load_kN="0")]) == pytest.approx([1000 + 60 + 30, 90])


def test_plated_walls_take_the_weights_of_their_own_study_and_no_other(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from components.model import linear_domain as domain
    from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
    from components.sections import retained_fvd
    from components.shared.file_hashing import sha256_file

    weights = tmp_path / "Weights.csv"
    weights.write_text("floor,kN\n1,1000\n", encoding="utf-8")
    case = SimpleNamespace(root=tmp_path / "M1", model_sha256="new building", config_sha256="its settings")
    folder = case.root / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS/a/b/02_RESULTS"
    folder.mkdir(parents=True)
    receipt = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256, story_weight_sha256=sha256_file(weights),
                   method="ESM", limit_state="ULS", coupling_beam_basis="TBI", physical_supports=list(range(32)),
                   site=dict(soil="C"), esm_axes={a: dict(seismic_weight_kN=1000.) for a in "XY"})
    (folder / FOUNDATION_RECEIPT).write_text(json.dumps(receipt), encoding="utf-8")

    monkeypatch.setattr(retained_fvd, "study_layout", lambda case: dict(layout="M1"))
    assert domain._plated_reference(case, "ULS", weights) == (dict(soil="C"), 1000.)
    case.model_sha256 = "another building"
    with pytest.raises(ValueError, match="No matched ULS"):
        domain._plated_reference(case, "ULS", weights)
    # A study with other sizes stays refused.
    monkeypatch.setattr(retained_fvd, "study_layout", lambda case: None)
    with pytest.raises(ValueError, match="Unverified"):
        domain._plated_reference(case, "ULS", weights)


def test_portable_spectrum_scaling_and_eligibility():
    from components.model.portable_linear import coefficient, cqc, scale_forces
    import numpy as np
    assert coefficient(2, "uls") == pytest.approx(1.25*.35/(3.5*1.4))
    assert coefficient(2, "sls") == pytest.approx(.2*1.25*.35/1.2)
    assert coefficient(.05, "uls", dynamic=True) == pytest.approx(1.75*.35/4.9)
    assert scale_forces(100, 80) == 1.25 and scale_forces(100, 120) == 1
    with pytest.raises(ValueError):
        scale_forces(10, 0)
    assert cqc(np.array([2., -1.]), np.ones((2, 2))) == pytest.approx(1)


def test_portable_program_solves_both_states(tmp_path):
    """Independent 25-mass oscillator chain, exercising the generated entry point."""
    import json
    import numpy as np
    from components.model.linear_domain import write_native
    lines = ["ops.wipe()", "ops.model('basic', '-ndm', 3, '-ndf', 6)",
             "ops.node(1, 0, 0, 0)", "ops.fix(1, 1, 1, 1, 1, 1, 1)"]
    for tag, stiffness in enumerate((27000, 28000, 33000), 1):
        lines.append(f"ops.uniaxialMaterial('Elastic', {tag}, {stiffness})")
    for n in range(2, 27):
        lines += [f"ops.node({n}, 0, 0, {(n-1)*3.8})", f"ops.mass({n}, 50, 50, 50, 0, 0, 0)",
                  f"ops.fix({n}, 0, 0, 0, 1, 1, 1)",
                  f"ops.element('twoNodeLink', {n}, {n-1}, {n}, '-mat', 1, 2, 3, '-dir', 1, 2, 3, "
                  "'-orient', 1, 0, 0, 0, 1, 0)"]
    patterns = dict(enumerate(("Floor Finish", "Live", "Partition", "Wall", "Self Weight"), 700001))
    models = {}
    for state in ("gravity", "uls", "sls"):
        commands = models[state] = lines.copy()
        for tag, label in patterns.items():
            f = -.3 if label == "Live" and state != "gravity" else -1.
            commands.extend([f"ops.timeSeries('Linear', {tag})", f"ops.pattern('Plain', {tag}, {tag})",
                             f"ops.load(26, 0, 0, {f}, 0, 0, 0)"])
    inputs = dict(masters=list(range(2, 27)), z=[3.8*i for i in range(1, 26)], width=[18., 36.],
                  weights=[490.5]*25, aw=[2., 2.], driftLimit=dict(uls=.025, sls=.006), strengthGravity=[1.2, 1.5], fullWeight=5., liveWeight=1., preloadWeight=4.3,
                  schedule={s: [[s+a, a, 1., 1, 1., .3] for a in "XY"] for s in ("uls", "sls")})
    path = tmp_path / "M0.py"
    write_native(path, models, [], dict(layout="M0", supports=[1], patterns=patterns, model_sha256="toy"),
                 analysis=inputs)
    subprocess.run([sys.executable, str(path), "--run", "all"], cwd=tmp_path, check=True, timeout=100)
    results = next(tmp_path.glob("M0_py_*"))
    summary = json.loads((results/"complete.json").read_text())
    assert summary["gravity_kN"] == pytest.approx(5.)
    assert [summary[s]["limit"] for s in ("uls", "sls")] == [.025, .006]
    for state in ("uls", "sls"):
        spectra = summary[state]["mrsm"]
        assert len(spectra) == 6
        assert spectra["X_E0"]["mass_pct"] >= 90
        assert spectra["X_E0"]["displacement_factor"] == 1.
        assert np.loadtxt(results/f"{state}_X_E0_stories.csv", delimiter=",").shape == (25, 5)
    assert spectra["X_E0"]["raw_kN"] == pytest.approx(336.63977833, rel=1.e-6)
    tcl = path.with_suffix(".tcl").read_text(encoding="utf8")
    assert "timeSeries Linear 700002 -factor $live" in tcl
    assert "proc spectrum95" in tcl and "proc esm95" in tcl
    assert "set strengthGravity {1.2 1.5}" in tcl and "{*}$strengthGravity" in tcl
    assert "set driftLimit {uls 0.025 sls 0.006}" in tcl and "[dict get $driftLimit $state]" in tcl
    assert "eigen -genBandArpack 67" in tcl and "set lam [lrange $solved 0 39]" in tcl
    assert "partiMassRatiosCumuM$a] 39]" in tcl
    assert "partiMassRatiosCumuM$a] end]" not in tcl
    assert "end95 $out $state" in tcl and "_scaled_elements.bin" in tcl
