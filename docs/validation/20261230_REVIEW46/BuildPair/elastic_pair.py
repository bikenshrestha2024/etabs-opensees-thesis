"""One isolated M5 export and phase per invocation. Default inspection never runs a solver."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from build_pair import (CONFIG, ENGINE, HERE, INPUTS, MODEL, PAIR, PARENT, SOURCE,
                        digest, guard, match, read, table)

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use Windows and enabled assertions")
import msvcrt
import psutil

STUDY = HERE.parents[1] / "Study42"
BASE = HERE / "v1"
RT = "OpenSees_Runtime_V118"
CS = "components/model/common_sections.py"
SITE = "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/Site_Values.json"
LAYOUT = "Outrigger_Layout.json"
PIN = "c757e96f46263e108938d768ae8dd846837a5f723c0d20d3c5dea61a90efcbf5"
CS_PIN = "3dff13c1eec1cbe0ca08addbdd57e3600a217f6a6e737f97900d6f75c10c6bda"
MATRIX = "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
RUNNER = "37fce75f2f2dc746a4660cfeb6fbb8c444749a97b05cc091c3fc51d513434f05"
ENTRIES = {
    "A": ("1b5c18d1d9f8da1a2b14b7807a379f31b84a5664358cdfed0636f1457eab6c2a",
          "f82c91139142164c5f72122208e2d1b503d3c88d297e9ce500fa4be37da2a421"),
    "B": ("cc76f98e2b000d03c3c2938dccbbb759c6b5bde577327eaccdac757e495da014",
          "785ee63659ee789fdd897af5c9c14a135dc3211ee17b86748b85139d840bcb64"),
}
PHASES = dict(baseline=["GRAVITY", "MODAL"],
              spectrum=["IS_INITIAL", "COMBINATIONS", "RAYLEIGH", "DRIFT", "MRSM"])
assert Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
assert digest(STUDY/"Wide/l5_gate.py") == "4ffc3bfafb713880f429bc54bc1bafbcef6c9e610264e1845137e7e6ac630bef"
sys.path.insert(0, str(STUDY / "Wide"))
import l5_gate as gate


def variant_code(label):
    """Same native inventory audit with this variant's exact sections and no other exceptions."""
    gate.check(ENGINE / CS, CS_PIN)
    text = (ENGINE / CS).read_text("utf8")
    substitutions = [
        ('CURRENT_STUDY = "L5R40"', f'CURRENT_STUDY = "L5Pair46{label}"'),
        ('"Beam 1250*1250": 1.5625, "Beam 1168*1168": 1.168**2, "Beam 1175*1175": 1.175**2',
         '"Beam 1400*1250": 1.4*1.25, "Beam 1375*1168": 1.375*1.168, "Beam 1375*1175": 1.375*1.175'),
        ('if plates != {PLATE,.040,.045,.050,.055}:', 'if plates != {PLATE,.055}:'),
        ('instead of {1e3 * PLATE:g} mm', 'instead of 36 and 55 mm'),
        ('or widths[key] > d', 'or (key not in TRIAL_SPANS and widths[key] > d)'),
        ('value not in ((REQUIRED[key],) if key in TRIAL_SPANS',
         'value not in ((1400 if REQUIRED[key] == 1250 else 1375,) if key in TRIAL_SPANS'),
        ('56 specific square section beams', '56 specific wide receivers'),
        ('Every beam needs its actual depth and width <= depth', 'Check all scheduled widths and depths'),
    ]
    if label == "B":
        substitutions += [('ROUND_MM = 406.4, 20', 'ROUND_MM = 508, 18'), ('406.4 × 20 mm', '508 × 18 mm')]
    for old, new in substitutions:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    compile(text, CS, "exec")
    return text.encode("utf8")


def check_inputs(label, case, pin):
    assert case.resolve() == case and case.is_relative_to(HERE)
    for file, key in ((MODEL, "model_sha256"), (CONFIG, "config_sha256")):
        gate.check(case / file, pin[key])
    for typ, sha in zip(("Gravity", "Linear"), ENTRIES[label]):
        gate.check(case / f"OpenSees_Complete_{typ}_Model.py", sha)


def stage(label, root, case, eng, pin, create):
    original = BASE / label / "Cases/M5"
    check_inputs(label, original, pin)
    gate.check(SOURCE / MODEL, PARENT)
    gate.check(SOURCE / SITE, "5c4b0ee4a91a2e8fe4269d19f9efcfd38c82e3862bb85a5783c0bbbe033170d4")
    gate.check(SOURCE / LAYOUT, "0c8ec2681af22a3f21b333f45151096b5e28789f20f986f4bbda2a7e5fc7e539")
    for file, sha in INPUTS.items():
        gate.check(PAIR / file, sha)
    assert gate.code(ENGINE) == "486af275e3112427cca7f7a4d3f74ea1ced2739176b00c6546eabace2c630bec"
    assert gate.code(original / RT) == "bed2716cc84914b695624b51f466f67736f6234c134239dc9ea3ebceff580141"
    code = variant_code(label)
    layout = dict(read(SOURCE / LAYOUT), model_sha256=pin["model_sha256"], trial_parent=PARENT)
    if create:
        root.mkdir(parents=True, exist_ok=False)
        assert not gate.status(original) and not (original / LAYOUT).exists()
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "common_sections.py")
        shutil.copytree(ENGINE, eng, ignore=ignore)
        shutil.copytree(original, case, ignore=ignore)
        for obj in (eng / CS, case / RT / CS):
            with obj.open("xb") as fp:
                fp.write(code)
        gate.save(case / LAYOUT, layout)
        (case / SITE).parent.mkdir(parents=True, exist_ok=True)
        with (case / SITE).open("xb") as fp:
            fp.write((SOURCE / SITE).read_bytes())
        (root / "Elastic").mkdir()
        (root / "Scratch").mkdir()
    check_inputs(label, case, pin)
    assert read(case / LAYOUT) == layout and read(case / SITE) == read(SOURCE / SITE)
    for old, new in [(ENGINE, eng), (original / RT, case / RT)]:
        assert (new / CS).read_bytes() == code
        def tree(src):
            return {p.relative_to(src).as_posix(): digest(p) for p in src.rglob("*")
                    if p.suffix in (".py", ".json", ".dll", ".pyd") and p.is_file()
                    and "__pycache__" not in p.parts and p != src / CS and not p.name.endswith(".processing.json")}
        assert tree(old) == tree(new), new


def inspect(label, eng, case, pin):
    sys.path.insert(0, str(eng))
    from components.model import common_sections as sections, run_all_checks as rc
    from components.model.wall_effective_stiffness import torsion_trial
    from components.model.lintel_beam_hinge import linear_coupling_beams
    from components.model.headless_stage_runs import SUPPORT, MASS, GRAVITY
    from components.nbc105.reinforcement_design import chs_resistance
    assert Path(sections.__file__).resolve() == eng / CS
    assert (SUPPORT, MASS, GRAVITY) == ("PHYSICAL_32", "SOURCE_DISTRIBUTED", "SEISMIC_SOURCE")
    sections.require_current(case)
    cfg, payload = read(case / CONFIG), read(case / MODEL)
    assert cfg["member_scope"]["study"] == "L5Pair46" + label
    assert cfg["core_trial"]["steel_round_mm"] == list(sections.ROUND_MM)
    assert torsion_trial(cfg, payload) and linear_coupling_beams(case) == "TBI"
    checks = [chs_resistance(f, payload["nodes"]) for f in payload["frames"] if f["category"] == "BRACE"]
    assert len(checks) == 112 and all(c["nbc_klr_pass"] and c["K"] == 1 for c in checks)
    assert len(cfg["core_trial"]["beam_shell_objects"]) == 100
    for phase, stages in PHASES.items():
        _, jobs, info = rc.prepare(case, preview=True, site=rc.study_site_values(case), stages=stages, states=["ULS"])
        assert all(info[k] == pin[k] for k in ("config_sha256", "model_sha256"))
        assert {job["key"] for job in jobs} == (gate.BASEJOBS if phase == "baseline" else gate.SPECTRUM)
    print(label, "checked both plans, native inventory, torsion, TBI, CHS and 32-support selection",
          checks[0], flush=True)


def holds(root):
    gate.holds()
    for folder in (HERE, root, HERE.parent, gate.TRIALS, gate.KO, STUDY / "Wide", gate.OUT / "Study40/Studio"):
        assert not any((folder / stop).exists() for stop in ("Pause", "STOP", "PAUSE_STARTS")), folder
    gate.check(gate.TRIALS / "Matrix.json", MATRIX)
    gate.check(gate.TRIALS / "runner.py", RUNNER)
    gate.check(gate.TRIALS / "m5_batch.py", "dcd6c17e2fe5b5ee169dd99668f7fd7840a094f660821567796807e350e17217")


def owner(root, phase):
    holds(root)
    # This optional concurrent elastic slot is specific to a single advancing M5 interval.
    sample = gate.sample()
    assert len(sample["workers"]) == 1, "Expected a single admitted M5 process"
    pid, birth = sample["workers"][0]
    proc = psutil.Process(pid)
    args = proc.cmdline()
    assert proc.create_time() == birth and args[-1] == "--run-one"
    assert (Path(proc.cwd()) / args[-3]).resolve() == gate.TRIALS / "runner.py"
    parent = proc.parent()
    assert parent and parent.create_time() < birth
    controller = parent.cmdline()
    assert (Path(parent.cwd()) / controller[-2]).resolve() == gate.TRIALS / "m5_batch.py" and controller[-1] == "--start"
    job, = [j for j in read(gate.TRIALS / "Matrix.json") if j["id"] == args[-2] and j["layout"] == "M5"]
    assert job["model_sha256"] == PARENT and job["plan"]["tolerance"] == 1e-7
    target = gate.TRIALS / "Runs" / job["id"]
    identity = read(target / "Identity.json")
    assert identity["job"] == job and identity["script_sha256"] == RUNNER
    assert not (target / "Finished.json").exists()
    file, = target.glob("*/Control/Progress.json")
    clock = read(file)
    plan = job["plan"]
    assert clock["pid"] == pid and clock["status"] == "RUNNING" and clock["stage"] == "STEP"
    assert clock["event"] == plan["event"] and clock["orientation"] == plan["orientation"]
    assert clock["target_s"] == plan["duration_s"] and 0 < clock["time_s"] < clock["target_s"]
    assert 0 <= time.time() - clock["updated"] < 120
    remaining = (clock["target_s"] / clock["time_s"] - 1) * (clock["updated"] - birth)
    assert remaining > (600 if phase == "baseline" else 2400), "Defer near M5 transition"
    sample.update(owner=[parent.pid, parent.create_time()], job=job["id"], clock=clock, estimate_s=remaining)
    return sample


def baseline(case, pin, record):
    modal_sha = gate.modal(record, case, pin)
    path, = case.glob("02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json")
    g = read(path)
    assert g["ok"] and g["profile"] == "GRAVITY_1.0D_1.0L"
    assert g["support_case"] == "PHYSICAL_32" and g["support_count"] == 32
    match(g["applied_downward_load_kN"], float(pin["full_D_L_kN"]), 1e-5)
    match(g["global_vertical_residual_kN"], 0, 1e-4)
    return dict(gravity_sha256=digest(path), modal_sha256=modal_sha)


def spectrum(case, pin, record, status):
    gate.verify_jobs(record, case, pin, gate.SPECTRUM)
    drift = status.parent / "DRIFT_ULS/ESM_Drift_and_PDelta.json"
    esm = read(drift)
    assert all(esm[k] == pin[k] for k in ("model_sha256", "config_sha256"))
    assert esm["combinations"] == 16 and esm["limit_state"] == "ULS" and not esm["damper_hosts_left_out"]
    for axis in "XY":
        match(esm["esm_axes"][axis]["seismic_weight_kN"], float(pin["active_Table5_kN"]), 1e-5)
    for folder, count in (("03_ESM", 17), ("05_MRSM", 16)):
        sources = list(case.glob(folder + "/RUNS/LINEAR_FOUNDATION_ULS/*/*/02_RESULTS/Linear_Combination_Source.json"))
        assert len(sources) == count == len({s.parents[2] for s in sources})
        for p in sources:
            source = read(p)
            assert all(source[k] == pin[k] for k in ("model_sha256", "config_sha256"))
            assert len(set(source["physical_supports"])) == 32 and source["coupling_beam_basis"] == "TBI"
    mrsm, = case.glob("05_MRSM/RUNS/ULS/*/02_RESULTS/MRSM_Results_V132.json")
    rows = read(mrsm)
    assert set(rows) == {x + "_" + e for x in "XY" for e in ("E0", "Eminus", "Eplus")}
    for key, row in rows.items():
        assert row["model_sha256"] == pin["model_sha256"] and row["limit_state"] == "ULS"
        assert row["support_case"] == "PHYSICAL_32" and row["support_case_evidence"]["actual_supports"] == 32
        assert row["seismic_mass_policy"] == "SOURCE_DISTRIBUTED" and row["gravity_profile"] == "SEISMIC_SOURCE"
        assert len(row["modal_rows"]) == 96 and 90 <= row["mass_participation_percent"] <= 100.0001
        assert len(row["stories"]) == 25 and all(math.isfinite(r["design_drift_ratio"]) for r in row["stories"])
        assert row["displacement_scale_from_7_5"] == 1.0 and row["force_scale"] >= 1.0
        v = row["reference_ESM_base_shear_kN"]
        match(v, esm["esm_axes"][key[0]]["base_shear_kN"], 1e-4)
        match(row["scaled_modal_base_shear_kN"], max(row["unscaled_modal_base_shear_kN"], v), 1e-4)
    return dict(esm_sha256=digest(drift), mrsm_sha256=digest(mrsm))


def launch(label, root, eng, case, pin, phase):
    dest = root / "Elastic"
    before = gate.status(case)
    if phase == "baseline":
        assert not before and not (case / "02_GRAVITY").exists() and not (case / "04_MODAL").exists()
    else:
        old, = before
        assert digest(old) == digest(dest / "baselineReceipt.json")
        assert baseline(case, pin, read(old)) == read(dest / "baselineChecks.json")
        assert not (case / "05_MRSM").exists() and not (case / "03_ESM").exists()
    for suffix in ("Resources.json", ".log", "Receipt.json", "Checks.json"):
        assert not (dest / (phase + suffix)).exists()
    # The old queue does not see this new variant. Take its existing admission mutex, never its worker lock.
    shared = STUDY / "Admission.lock"
    assert shared.resolve() == shared and shared.is_file()
    with shared.open("rb") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        samples = []
        for i in range(3):
            if i:
                time.sleep(30)
            samples.append(owner(root, phase))
        for s in samples[1:]:
            assert all(s[k] == samples[0][k] for k in ("workers", "owner", "job"))
            assert s["clock"]["run_id"] == samples[0]["clock"]["run_id"]
        assert samples[0]["clock"]["time_s"] < samples[1]["clock"]["time_s"] < samples[2]["clock"]["time_s"]
        assert gate.status(case) == before
        check_inputs(label, case, pin)
        holds(root)
        gate.save(dest / (phase + "Resources.json"), dict(samples=samples, pid=os.getpid(),
                  started=psutil.Process().create_time(), script_sha256=digest(Path(__file__)),
                  model=pin["model_sha256"], section_sha256=digest(eng / CS)))
        cmd = [sys.executable, "-B", "-m", "components.model.run_all_checks", str(case),
               "--stages", *PHASES[phase], "--states", "ULS", "--workers", "1"]
        with (dest / (phase + ".log")).open("xb") as stream:
            subprocess.run(cmd, cwd=eng, stdout=stream, stderr=subprocess.STDOUT, check=True,
                           creationflags=subprocess.IDLE_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    status, = gate.status(case) - before
    record = read(status)
    check_inputs(label, case, pin)
    checks = baseline(case, pin, record) if phase == "baseline" else spectrum(case, pin, record, status)
    gate.save(dest / (phase + "Checks.json"), checks)
    with (dest / (phase + "Receipt.json")).open("xb") as f:
        f.write(status.read_bytes())
    print("Verified", label, phase, checks, "Solver stages only. No member approval.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("variant", choices=("A", "B"))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true")
    mode.add_argument("--resources", choices=PHASES)
    mode.add_argument("--launch", choices=PHASES)
    args = p.parse_args()
    guard()
    gate.check(BASE / "Summary.csv", PIN)
    label = args.variant
    pin, = [r for r in table(BASE / "Summary.csv") if r["variant"] == label]
    root = HERE / "EA" / label
    assert root.resolve() == root
    case, eng = root / "Cases/M5", root / "Engine"
    stage(label, root, case, eng, pin, args.stage)
    os.chdir(eng)
    for k in ("MPLCONFIGDIR", "TMP", "TEMP", "TMPDIR"):
        os.environ[k] = str(root / "Scratch")
    inspect(label, eng, case, pin)
    if args.resources:
        print(owner(root, args.resources))
    elif args.launch:
        launch(label, root, eng, case, pin, args.launch)
    else:
        print("Inspected only. No solve requested.")


if __name__ == "__main__":
    main()
