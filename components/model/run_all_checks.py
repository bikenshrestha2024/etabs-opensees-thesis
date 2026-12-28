"""Run gravity, load combinations, reinforcement design, drift and P-Delta, modal, MRSM, LTHA, NLTHA and the code check.

[REF docs/source/components/model/run_all_checks.py.md]

This starts the same programs as the separate forms, in the right order, and keeps one status table and one log
per stage. A finished stage is solver output. It is not design acceptance.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.grouped_wall_aw import pier_wall_areas
from components.inputs.output_contract import atomic_json
from components.shared import disk_space

ROOT = Path(__file__).resolve().parents[2]
FOLDER = Path("09_SOFTWARE_DIAGNOSTICS") / "Run_All_Checks"
STATUS, STOP, SITE = "Status.json", "STOP", "Site_Values.json"
STATES = ("ULS", "SLS")
STAGES = dict(
    GRAVITY="Gravity 1.0D + 1.0L", RAYLEIGH="Rayleigh period, floor by floor (NBC 105 §5.1.1)",
    COMBINATIONS="NBC load combinations (ESM and MRSM)",
    DESIGN="Reinforcement design (NBC 105 Annex A)",
    DRIFT="ESM drift and P-Delta", MODAL="Modal", MRSM="Response spectrum", LTHA="Linear time history",
    LTHA_MEMBERS="Every member under the linked records, elastic (NBC 105 §8)",
    NLTHA_TOWER="NLTHA, elastic tower + dampers", NLTHA_RC="NLTHA, nonlinear RC + dampers",
    IS_INITIAL="IS 16700 §7.2(d) initial P-Delta · 1.2D + 0.5L ± 1.5E (NBC ULS)", CHECK="NBC 105 result check")
LINEAR_STAGES = ("GRAVITY", "RAYLEIGH", "COMBINATIONS", "DRIFT", "MODAL", "MRSM", "IS_INITIAL", "DESIGN", "CHECK")
DEFAULT_STAGES = ("GRAVITY", "COMBINATIONS", "DESIGN", "DRIFT", "MODAL", "MRSM", "LTHA", "LTHA_MEMBERS", "NLTHA_TOWER", "CHECK")
# These build inside the export folder and write its gravity files, so only one may run at a time.
EXCLUSIVE = ("GRAVITY", "MODAL", "MRSM", "LTHA")
GIB = 2**30
MEMORY = dict(RAYLEIGH=GIB, IS_INITIAL=2 * GIB, GRAVITY=2 * GIB, COMBINATIONS=3 * GIB, DESIGN=GIB, CHECK=GIB, DRIFT=2 * GIB, MODAL=2 * GIB, MRSM=3 * GIB, LTHA=2 * GIB,
              LTHA_MEMBERS=2 * GIB, NLTHA_TOWER=int(1.5 * GIB), NLTHA_RC=int(2.5 * GIB))
FINISHED = ("DONE", "FAILED", "BLOCKED", "STOPPED")
HEADLINES = ("[RESULT]", "[DRIFT]", "[ESM]", "[DONE]", "[DAMPER HOSTS] WARNING")


def study_wall_areas(config, entered=None):
    """Use both axes from the same core trial. Never merge a different geometry.
    [REF NBC105-2025 §5.1.2, printed pp. 28–30; docs/validation/R90_FIXED_SECTIONS.md]
    """
    check_wall_basis(config, entered)
    trial = config.get("core_trial") or {}
    if not trial or "aw_m2" not in trial:
        return None
    result = {}
    for axis in "XY":
        value = float(trial["aw_m2"].get(axis) or 0)
        supplied = (entered or {}).get(f"aw_{axis.lower()}_m2")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid core trial Aw {axis}")
        if supplied not in (None, "") and not math.isclose(float(supplied), value, rel_tol=1e-8):
            raise ValueError(f"Aw {axis} differs from this model ({value:.12g} m²). Reload the layout or rebuild the study.")
        result[axis] = value
    return result


def check_wall_basis(config, site):
    """Keep historical 6 m X runs readable but exclude them from new study launches.

    [REF NBC 105:2025 §5.1.2, pp. 29–30. See docs/source/components/model/run_all_checks.py.md]
    """
    if not config.get("outrigger_layout"):
        return
    trial = config.get("core_trial", {})
    widths = trial.get("widths_m", [.6] * 4)
    legacy_x = 8 * (widths[0] + widths[1]) * (.2 + (6 / 95)**2)
    for value in (trial.get("aw_m2", {}).get("X"), (site or {}).get("aw_x_m2")):
        if value is not None and math.isclose(float(value), legacy_x, rel_tol=1e-6):
            raise ValueError("Archived 6 m X wall basis. Rebuild from two 12 m X lines before rerunning.")


def study_site_values(folder):
    """Site values to show first: the last ones entered here, else those of the storey study for M0 to M6.

    Exports without either return an empty dictionary, so nothing is assumed for another building.
    [REF docs/source/components/model/run_all_checks.py.md]
    """
    from components.model.outrigger_storey_sweep import EARLIER_AW_X_M2, SYSTEM, WALL_AREA_M2

    saved = Path(folder) / FOLDER / SITE
    config = json.loads((Path(folder) / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))
    entered = json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else None
    if (entered and config.get("outrigger_layout") and not config.get("core_trial")
            and entered.get("aw_x_m2") == EARLIER_AW_X_M2):
        # Migrate only the original unmodified reference default in memory.
        entered["aw_x_m2"] = WALL_AREA_M2["X"]
    areas = study_wall_areas(config, entered)
    if entered is not None:
        return entered if not areas else dict(entered, aw_x_m2=areas["X"], aw_y_m2=areas["Y"])
    if not config.get("outrigger_layout"):
        return {}
    areas = areas or WALL_AREA_M2
    return {**{key: SYSTEM[key] for key in ("soil", "Z", "I", "rmu", "omegau", "omegas")},
            "aw_x_m2": areas["X"], "aw_y_m2": areas["Y"]}


def trial_wall_areas(trial, layout, thickness, height_m):
    """Measure the wall areas of a section trial and refuse saved values that differ.

    [REF docs/source/components/model/run_all_checks.py.md]
    """
    if "centre_y_m" in trial:
        from components.model.core_trial import centre_y_sections
        if not trial.get("inverted_v_steel") or trial.get("v_steel"):
            raise ValueError("Centre Y trial requires inverted V steel braces.")
        expected = centre_y_sections(layout, trial["widths_m"], trial["centre_y_m"], trial["transfer_y_m"])
        if (not set(expected).issubset(thickness)
                or any(value != expected.get(obj, trial["widths_m"][0]) for obj, value in thickness.items())):
            raise ValueError("Check the Y wall positions and uniform X wall and coupling thickness on every floor.")
    measured = pier_wall_areas(layout, thickness, height_m)
    if any(not math.isclose(measured[k], v, rel_tol=1e-6) for k, v in trial["aw_m2"].items()):
        raise ValueError("The saved wall areas do not match the walls and doors in this model "
                         f"(X {trial['aw_m2']['X']:.3f}, measured {measured['X']:.3f} m2). Rebuild this section trial.")
    return trial["aw_m2"]


def make_jobs(folder, run, *, stages=DEFAULT_STAGES, states=STATES, site=None, history_state="ULS",
              events=("Kobe",), orientations=("XY", "YX"), duration=0.0, independent_axes=False, peak_window=False, linked_history=False):
    """List the jobs in run order, each with its command and the jobs it must wait for.

    ``peak_window`` runs the nonlinear building only over the seconds with the largest member demands, as sizing trials.

    The design uses the ULS combinations of this run, or the newest saved ones when that stage is not chosen. The
    check waits for every other stage and also runs when one of them failed.

    [REF docs/source/components/model/run_all_checks.py.md]
    """
    folder, run = Path(folder).resolve(), Path(run)
    unknown = (set(stages) - set(STAGES)) | (set(states) - set(STATES)) | (set(orientations) - {"XY", "YX"})
    if unknown or not stages or not states or history_state not in STATES:
        raise ValueError(f"Choose known stages, limit states and directions. Unknown: {sorted(unknown)}")
    stages, states = set(stages), [s for s in STATES if s in states]
    if {"LTHA", "NLTHA_TOWER", "NLTHA_RC"} & stages and (not events or not orientations):
        raise ValueError("Choose at least one earthquake pair and one direction.")
    py, jobs = [sys.executable, "-u", "-m"], {}
    site_args = ["--site", str(run / SITE)] if site else []

    def add(key, stage, state, command, needs=(), after=()):
        # Project sequencing, not a transfer of the factored IS state into NBC mass or stiffness.
        # MRSM depends transitively on DRIFT. A failed prerequisite blocks its dependants.
        if "IS_INITIAL" in stages:
            if stage == "IS_INITIAL" and "GRAVITY" in stages:
                needs = (*needs, "GRAVITY")
            elif stage in {"COMBINATIONS", "RAYLEIGH", "DRIFT", "MODAL"}:
                needs = (*needs, "IS_INITIAL")
        jobs[key] = dict(key=key, stage=stage, title=STAGES[stage], state=state, command=[*py, *map(str, command)],
                         needs=list(needs), after=list(after), status="WAITING", results=[], log=str(run / f"{key}.log"))

    def drift(state):
        key = f"DRIFT_{state}"
        if key not in jobs:
            add(key, "DRIFT", state, ["components.nbc105.esm_drift_pdelta", folder, run / key, "--state", state, *site_args])
        return key, run / key / "ESM_Drift_and_PDelta.json"

    def modal(state):
        key = f"MODAL_{state}"
        if key not in jobs:
            add(key, "MODAL", state, ["components.model.headless_stage_runs", "MODAL", folder, "--state", state])
        return key

    if "GRAVITY" in stages:
        add("GRAVITY", "GRAVITY", "", ["components.gravity.direct_opensees", "--model-script",
                                       folder / "OpenSees_Complete_Gravity_Model.py", "--profile", "GRAVITY_1.0D_1.0L"])
        add("LOAD_PATH", "GRAVITY", "", ["components.gravity.load_path", folder], after=["GRAVITY"])
    if "IS_INITIAL" in stages:
        if "ULS" not in states:
            raise ValueError("Include ULS to request the initial IS 16700 sensitivity.")
        add("IS_INITIAL", "IS_INITIAL", "ULS", ["components.nbc105.esm_drift_pdelta", folder, run / "IS_INITIAL",
                                                "--state", "ULS", "--is-initial", *site_args])
    for state in states:
        if "COMBINATIONS" in stages:
            # The solver needs an output outside the export, then publishes the checked files into it.
            add(f"COMBINATIONS_{state}", "COMBINATIONS", state,
                ["components.nbc105.linear_foundation_combinations", folder, "{scratch}", "--publish", "--state", state, *site_args])
        if "RAYLEIGH" in stages:
            # It waits for the combinations, so it compares with the period of this run.
            add(f"RAYLEIGH_{state}", "RAYLEIGH", state,
                ["components.nbc105.rayleigh_check", folder, "--output", run / f"RAYLEIGH_{state}", "--state", state, *site_args],
                after=[f"COMBINATIONS_{state}"] if "COMBINATIONS" in stages else ())
        if "DRIFT" in stages:
            drift(state)
        if "MODAL" in stages:
            modal(state)
        if "MRSM" in stages:
            key, static = drift(state)
            add(f"MRSM_{state}", "MRSM", state, ["components.model.headless_stage_runs", "MRSM", folder, "--state", state,
                                                 "--static", static, *(["--independent-axes"] if independent_axes else [])], [key])
    if "DESIGN" in stages:
        add("DESIGN", "DESIGN", "ULS", ["components.nbc105.reinforcement_design", folder],
            [key for key in ("COMBINATIONS_ULS", "COMBINATIONS_SLS") if key in jobs])
    if "LTHA_MEMBERS" in stages:
        # It checks the saved bars, so it follows the design. A design made after it also carries these records in the wall piers.
        add("LTHA_MEMBERS", "LTHA_MEMBERS", "ULS", ["components.linear_time_history.member_check", folder], ["DESIGN"] if "DESIGN" in jobs else ())
    links, history_needs = [], []
    if linked_history and stages.intersection({"LTHA", "NLTHA_RC", "NLTHA_TOWER"}):
        # A history needs its own state. Force scaling never multiplies an accelerogram.
        key, reference = drift(history_state)
        spectrum = f"MRSM_{history_state}"
        if spectrum not in jobs:
            add(spectrum, "MRSM", history_state,
                ["components.model.headless_stage_runs", "MRSM", folder, "--state", history_state,
                 "--static", reference, *(["--independent-axes"] if independent_axes else [])], [key])
        links = ["--linear-mrsm", "{mrsm}"]
        history_needs = [spectrum]
    for event in events:
        for direction in orientations:
            name = f"{event.replace(' ', '_')}_{direction}_{history_state}"
            if "LTHA" in stages:
                key, static = drift(history_state)
                add(f"LTHA_{name}", "LTHA", history_state,
                    ["components.model.headless_stage_runs", "LTHA", folder, "--state", history_state, "--static", static,
                     "--modal", "{modal}", *links, "--event", event, "--orientation", direction, "--duration", duration],
                    [key, modal(history_state), *history_needs])
            for stage, level in (("NLTHA_TOWER", "ELASTIC_TOWER"), ("NLTHA_RC", "NONLINEAR_RC")):
                if stage in stages:
                    add(f"{stage}_{name}", stage, history_state,
                        ["components.nonlinear_time_history.damped_outrigger", folder, "--event", event, "--orientation",
                         direction, "--limit-state", history_state, "--level", level,
                         *(["--linear-static", reference, *links] if links else []),
                         *(["--peak-window"] if peak_window and level == "NONLINEAR_RC" else ["--duration", duration])],
                        history_needs + (["DESIGN"] if stage == "NLTHA_RC" and "DESIGN" in jobs else []))
    if "CHECK" in stages:
        add("CHECK", "CHECK", "", ["components.nbc105.case_check", folder], after=list(jobs))
    return list(jobs.values())


def _output(log, marker="[OUTPUT]"):
    lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines() if Path(log).is_file() else []
    found = [line[len(marker):].strip() for line in lines if line.startswith(marker)]
    return found[-1] if found else None


def headlines(job):
    """Short result lines of one finished stage. [REF docs/source/components/model/run_all_checks.py.md]"""
    text = Path(job["log"]).read_text(encoding="utf-8", errors="replace") if Path(job["log"]).is_file() else ""
    lines = [line.strip() for line in text.splitlines()]
    if job["stage"] == "GRAVITY" and "{" in text:
        try:
            row = json.loads(text[text.index("{"):text.rindex("}") + 1])
            return [f"Load {row['applied_downward_load_kN']:,.0f} kN · residual {row['global_vertical_residual_kN']:.3f} kN"]
        except (ValueError, KeyError, TypeError):
            pass
    kept = sorted((line for line in lines if line.startswith((*HEADLINES, "[MRSM] saved "))),
                  key=lambda line: line.startswith("[ESM]"))
    if job["stage"] == "COMBINATIONS":
        kept.sort(key=lambda line: "saved " not in line)
    if job["status"] == "FAILED":
        kept += [line for line in lines if line][-1:]
    return list(dict.fromkeys(kept))[-6:]


class Runner:
    """Start jobs when their inputs and enough memory are ready. It stops only the processes it started.

    [REF docs/source/components/model/run_all_checks.py.md]
    """

    def __init__(self, run, jobs, *, workers=2, popen=subprocess.Popen, info=None):
        if workers < 1:
            raise ValueError("Use at least one worker.")
        self.run, self.jobs, self.workers, self.popen = Path(run), jobs, workers, popen
        self.info, self.active = dict(info or {}), {}
        self.by_key = {job["key"]: job for job in jobs}

    def save(self, state="RUNNING"):
        """Write the table that the window and the summary read. [REF docs/source/components/model/run_all_checks.py.md]"""
        atomic_json(self.run / STATUS, dict(self.info, status=state, updated=time.time(), jobs=self.jobs,
                                            design_acceptance="NOT_VERIFIED"))

    def _room(self, job):
        from components.nonlinear_time_history.batch_execution import _can_start_parallel_worker, _memory_sample

        if not self.active:
            return True
        if len(self.active) >= self.workers:
            return False
        same = [self.by_key[key] for key in self.active]
        if job["stage"] in EXCLUSIVE and any(other["stage"] in EXCLUSIVE for other in same):
            return False
        # The first writer creates the element map that the other stages copy and hash, so it runs alone.
        written = any(other["stage"] in EXCLUSIVE and other["status"] in FINISHED
                      for other in self.jobs)
        if same and not written and any(other["stage"] in EXCLUSIVE for other in (job, *same)):
            return False
        budget = max(MEMORY[self.by_key[key]["stage"]] for key in (job["key"], *self.active))
        return _can_start_parallel_worker(*_memory_sample([p.pid for p in self.active.values()]), budget)

    def _start(self, job):
        from components.nonlinear_time_history.batch_execution import _native_worker_environment, use_fast_cores

        command = list(job["command"])
        if "{mrsm}" in command:
            source = _output(self.by_key[f"MRSM_{job['state']}"]["log"])
            command[command.index("{mrsm}")] = str(Path(source) / "02_RESULTS" / "MRSM_Results_V132.json")
        if "{modal}" in command:
            source = _output(self.by_key[f"MODAL_{job['state']}"]["log"])
            command[command.index("{modal}")] = str(Path(source) / "02_RESULTS" / "NBC105_Modal_V111.json")
        if "{scratch}" in command:
            job["scratch"] = tempfile.mkdtemp(prefix="nbc-run-all-")
            command[command.index("{scratch}")] = str(Path(job["scratch"]) / "result")
        with Path(job["log"]).open("xb") as stream:
            self.active[job["key"]] = self.popen(
                command, cwd=ROOT, env={**_native_worker_environment(), "PYTHONUTF8": "1"}, stdout=stream,
                stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if job["stage"].startswith("NLTHA"):
            use_fast_cores(self.active[job["key"]].pid)
        job.update(status="RUNNING", started=time.time(), pid=self.active[job["key"]].pid)

    def _close(self, job, status):
        job.update(status=status, seconds=round(time.time() - job["started"], 1), output=_output(job["log"]))
        job["results"] = headlines(job)
        if job.get("scratch"):
            shutil.rmtree(job.pop("scratch"), ignore_errors=True)
        print(f"[{status}] {job['key']} {job['seconds']:.0f} s", *job["results"], sep="\n   ", flush=True)

    def pump(self):
        """Collect finished jobs and start what is ready. Return True while work remains.

        [REF docs/source/components/model/run_all_checks.py.md]
        """
        for key, process in list(self.active.items()):
            if process.poll() is not None:
                del self.active[key]
                self._close(self.by_key[key], "FAILED" if process.returncode else "DONE")
        for job in self.jobs:
            if job["status"] != "WAITING":
                continue
            before = [self.by_key[key]["status"] for key in job["needs"]]
            if any(status in ("FAILED", "BLOCKED", "STOPPED") for status in before):
                job.update(status="BLOCKED", results=["An earlier stage that this one needs did not finish."])
            elif (all(status == "DONE" for status in before) and self._room(job)
                  and all(self.by_key[key]["status"] in FINISHED for key in job.get("after", ()))):
                self._start(job)
        self.save()
        return bool(self.active) or any(job["status"] == "WAITING" for job in self.jobs)

    def stop(self):
        """End the started processes and their solver children. [REF docs/source/components/model/run_all_checks.py.md]"""
        import psutil

        for key, process in self.active.items():
            try:
                parent = psutil.Process(process.pid)
                family = [*parent.children(recursive=True), parent]
            except psutil.NoSuchProcess:
                family = []
            for member in family:
                try:
                    member.terminate()
                except psutil.NoSuchProcess:
                    pass
            process.wait(timeout=30)
            self._close(self.by_key[key], "STOPPED")
        self.active.clear()
        for job in self.jobs:
            if job["status"] == "WAITING":
                job["status"] = "STOPPED"

    def work(self, pause=1.0):
        """Run to the end, or until a STOP file appears. [REF docs/source/components/model/run_all_checks.py.md]"""
        try:
            while self.pump():
                if (self.run / STOP).is_file():
                    self.stop()
                    break
                time.sleep(pause)
        except BaseException:
            self.stop()
            self.save("FAILED")
            raise
        statuses = {job["status"] for job in self.jobs}
        final = "STOPPED" if "STOPPED" in statuses else "FINISHED WITH ERRORS" if statuses - {"DONE"} else "FINISHED"
        self.save(final)
        with (self.run / "Summary.csv").open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(("Stage", "Limit state", "Status", "Seconds", "Results", "Output", "Log"))
            writer.writerows((job["title"], job["state"], job["status"], job.get("seconds", ""),
                              " | ".join(job["results"]), job.get("output") or "", job["log"]) for job in self.jobs)
        return final


def prepare(folder, *, site=None, update_code=False, preview=False, expected=None, **choices):
    """Check the choices, create the run folder and return it with its jobs.

    [REF docs/source/components/model/run_all_checks.py.md]
    """
    from components.inputs.project_workbooks import source_limit_state
    from components.model.case_runtime import outdated_files, update_case_runtime
    from components.nbc105.linear_foundation_combinations import entered_site
    from components.ui.opensees_studio_case import load_case

    case = load_case(folder)
    # Saved results remain readable. Never refresh a held export from a different
    # runtime, or launch histories with force evidence under review.
    from components.nbc105.slab550_setup import review_note
    if update_code or {"LTHA", "NLTHA_TOWER", "NLTHA_RC"}.intersection(choices.get("stages", DEFAULT_STAGES)):
        note = review_note(case.root, case.model_sha256)
        if note:
            raise ValueError(f"{note} Use a separate corrected export. This study is retained for comparison.")
    info = dict(export=str(case.root), model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                site_basis="ENTERED" if site else "MATCHED_WORKBOOK")
    if preview and not case.can_launch_analyses:
        raise ValueError(f"No runnable assembly for {folder}.")
    if expected is not None and info != expected:
        raise ValueError(f"Assembly changed after planning: {folder}")
    settings = json.loads(case.config_path.read_bytes())
    areas = study_wall_areas(settings, site)
    trial = settings.get("core_trial")
    if trial:
        from components.model.damper_hosts import trial_hosts
        trial_hosts(case.root, case.model_sha256, case.config_sha256, settings)
        if {"LTHA", "NLTHA_TOWER", "NLTHA_RC"}.intersection(choices.get("stages", DEFAULT_STAGES)):
            from components.model.r90_workflow import SITE as fields, retained_history
            basis = retained_history(case, choices.get("history_state", "ULS"))
            if not site or any(site.get(k) != basis["site"][k] for k in fields):
                raise ValueError("Use the reviewed R90 site for linked records.")
            if not set(choices.get("events", ("Kobe",))).issubset(basis["assignments"]["events"]):
                raise ValueError("Choose an event from this layout's linked pairs.")
            choices["linked_history"] = True
        if not site or not areas:
            raise ValueError("Use the trial's recalculated grouped wall areas.")
        site = dict(site, aw_x_m2=areas["X"], aw_y_m2=areas["Y"])
        from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
        model = json.loads(case.model_path.read_bytes())
        trial_wall_areas(trial, node_derived_pier_layout(model, case.model_sha256),
                         {str(s["object"]): s["properties"]["thickness"] for s in model["shells"]
                          if s["category"] == "SHEAR WALL"}, max(p[2] for p in model["nodes"].values()))
    if site:
        entered_site(site)
    label = source_limit_state(case.root)[0]
    wanted = set(choices.get("states", STATES))
    if {"LTHA", "NLTHA_TOWER", "NLTHA_RC"}.intersection(choices.get("stages", DEFAULT_STAGES)):
        wanted.add(choices.get("history_state", "ULS"))
    if label in STATES and wanted != {label}:
        raise ValueError(f"This export was built for {label}. Choose only {label} for the stages and histories.")
    old = outdated_files(case.root, ROOT)
    if old and not update_code:
        raise ValueError(f"This export holds older analysis code ({len(old)} files). Update its code first, so every "
                         "stage uses the same program.")
    parent = require_unlinked_export_path(case.root / FOLDER)
    run = parent / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    jobs = make_jobs(case.root, run, site=site, **choices)
    if preview:
        return run, jobs, info
    if old:
        print("[CODE] Previous case code kept in", update_case_runtime(case.root, ROOT), flush=True)
    run.mkdir(parents=True)
    if site:
        atomic_json(run / SITE, site)
        atomic_json(parent / SITE, site)
    return run, jobs, info


def layout_folders(folder):
    """The exports M0 to M6 that lie next to ``folder``, with ``folder`` first.

    [REF docs/source/components/model/run_all_checks.py.md]
    """
    folder = Path(folder).resolve()
    others = [folder.parent / f"M{k}" for k in range(7)]
    return [folder, *(p for p in others if p != folder and (p / "OpenSees_Complete_Model_Data_V118.json").is_file())]


def write_layout_summary(target, runs):
    """One table with the results of every stage of every layout. ``runs`` maps a layout to its run folder.

    [REF docs/source/components/model/run_all_checks.py.md]
    """
    with Path(target).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("Layout", "Stage", "Limit state", "Status", "Seconds", "Results", "Output"))
        for name, run in runs.items():
            for job in json.loads((Path(run) / STATUS).read_text(encoding="utf-8"))["jobs"]:
                writer.writerow((name, job["title"], job["state"], job["status"], job.get("seconds", ""),
                                 " | ".join(job["results"]), job.get("output") or ""))
    return target


def latest_run(folder):
    """Newest run folder of an export, or None. [REF docs/source/components/model/run_all_checks.py.md]"""
    runs = sorted((Path(folder) / FOLDER).glob("*/" + STATUS))
    return runs[-1].parent if runs else None


def compress_finished_linear(folder, run):
    """Compress new linear result text only after all writers have finished.

    [REF docs/source/components/model/run_all_checks.py.md]
    [REF https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_set_compression]
    """
    import hashlib
    import os
    import stat
    if os.name != "nt":
        return

    folder = require_unlinked_export_path(Path(folder).absolute()).resolve()
    run = require_unlinked_export_path(Path(run).absolute()).resolve()
    if run.parent != folder / FOLDER:
        raise ValueError("Unexpected run folder")
    status = json.loads((run / STATUS).read_bytes())
    if status["status"] != "FINISHED" or not status["jobs"] or any(
            j["status"] != "DONE" or j["stage"] not in LINEAR_STAGES for j in status["jobs"]):
        return
    def created(info):
        return getattr(info, "st_birthtime_ns", info.st_ctime_ns)

    started = min(created((run / (j["key"] + ".log")).stat()) for j in status["jobs"])
    count = 0
    audit = run / "Compression.csv"
    with audit.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["relative_path", "logical_bytes", "sha256_before", "sha256_after"])
        for sub in ("02_GRAVITY", "03_ESM", "04_MODAL", "05_MRSM", "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN",
                    "09_SOFTWARE_DIAGNOSTICS/COMBINATION_CHECK", run.relative_to(folder)):
            root = require_unlinked_export_path(folder / sub)
            if not root.is_dir():
                continue
            for parent, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if not os.lstat(Path(parent) / d).st_file_attributes &
                           stat.FILE_ATTRIBUTE_REPARSE_POINT]
                for name in files:
                    path = Path(parent) / name
                    if path.suffix.lower() not in {".csv", ".txt", ".json", ".tsv", ".out", ".dat"} or path == audit:
                        continue
                    info = path.lstat()
                    if (info.st_size < 65536 or created(info) < started or info.st_nlink != 1 or
                            info.st_file_attributes & (stat.FILE_ATTRIBUTE_COMPRESSED | stat.FILE_ATTRIBUTE_REPARSE_POINT)):
                        continue
                    require_unlinked_export_path(path)
                    with path.open("r+b") as target:
                        before = hashlib.file_digest(target, "sha256").hexdigest()
                        disk_space.compress_ntfs(target)
                    with path.open("rb") as target:
                        after = hashlib.file_digest(target, "sha256").hexdigest()
                    writer.writerow([str(path.relative_to(folder)), info.st_size, before, after])
                    if before != after or path.stat().st_size != info.st_size:
                        raise RuntimeError(f"Hash or size changed during compression of {path}")
                    count += 1
    print(f"[STORAGE] Verified {count} compressed text files. {audit}", flush=True)


def _linear_plan(args, entered, choices):
    """Validate the complete selection before creating any job folder."""
    from components.model.outrigger_layout import PRESETS
    from components.ui import opensees_studio_run_all as shared

    if len(args.export) > 1 or not set(args.stages) <= set(LINEAR_STAGES):
        raise ValueError("Use one study parent and linear stages only.")
    if "DESIGN" in args.stages and ("ULS" not in args.states or "COMBINATIONS" not in args.stages):
        raise ValueError("Linear design requires ULS combinations in this run.")
    names = args.only or list(PRESETS)
    if len(set(names)) != len(names) or set(names) - PRESETS.keys():
        raise ValueError("Select each layout M0 through M6 at most once.")
    root, source = shared.linear_study(args.export[0] if args.export else None)
    args.export = [root / name for name in names]
    sites = [entered if entered is not None else study_site_values(p) for p in args.export]
    if not sites[0] or any(site != sites[0] for site in sites):
        raise ValueError("Linear layouts need one common set of site and wall values. Review --site.")
    print("[DIRECT]", root, " / ".join(names), flush=True)
    print("[SITE]", json.dumps(sites[0]), flush=True)
    identities = {}
    for p in args.export:
        _idle(p)
        _, jobs, info = prepare(p, preview=True, site=sites[0], update_code=args.update_case_code, **choices)
        identities[p] = info
        print("[PLAN]", p.name, info["model_sha256"][:12], *(j["key"] for j in jobs), flush=True)
    return sites[0], source, identities


def _idle(folder):
    latest = latest_run(folder)
    if latest and json.loads((latest / STATUS).read_bytes())["status"] == "RUNNING":
        raise ValueError(f"Check the running batch in {latest} before starting again.")


def main(argv=None):
    """Command line entry. [REF docs/source/components/model/run_all_checks.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--linear-layouts", action="store_true", help="Direct linear study from one parent or the saved GUI selection")
    parser.add_argument("--only", nargs="+", help="Restrict --linear-layouts to named cases, e.g. M3 M5")
    parser.add_argument("export", type=Path, nargs="*", help="One or more exports; they run one after another")
    parser.add_argument("--stages", nargs="+", choices=tuple(STAGES))
    parser.add_argument("--states", nargs="+", choices=STATES, default=list(STATES))
    parser.add_argument("--site", type=Path, help="JSON with soil, Z, I, rmu, omegau, omegas and optional wall areas")
    parser.add_argument("--history-state", choices=STATES, default="ULS")
    parser.add_argument("--event", action="append", help="Linked earthquake pair; repeat for several (default Kobe)")
    parser.add_argument("--orientation", choices=("XY", "YX", "BOTH"), default="BOTH")
    parser.add_argument("--duration", type=float, default=0.0, help="History seconds; 0 runs the full record")
    parser.add_argument("--peak-window", action="store_true", help="Nonlinear building only over the seconds with the largest member demands (sizing trials)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--independent-axes", action="store_true", help="Rebuild the modal basis for each MRSM direction")
    parser.add_argument("--update-case-code", action="store_true", help="Replace older code saved inside the export")
    parser.add_argument("--dry-run", action="store_true", help="List the jobs and stop")
    parser.add_argument("--no-compression", action="store_true", help="Leave new Windows linear result text uncompressed")
    args = parser.parse_args(argv)
    if not args.linear_layouts and (not args.export or args.only):
        parser.error("Supply exports or use --linear-layouts with an optional --only selection.")
    if args.workers < 1:
        parser.error("Use at least one worker.")
    args.stages = args.stages or list(LINEAR_STAGES if args.linear_layouts else DEFAULT_STAGES)
    entered = json.loads(args.site.read_text(encoding="utf-8")) if args.site else None
    choices = dict(stages=args.stages, states=args.states, history_state=args.history_state,
                   events=args.event or ["Kobe"], duration=args.duration, independent_axes=args.independent_axes, peak_window=args.peak_window,
                   orientations=("XY", "YX") if args.orientation == "BOTH" else (args.orientation,))
    if args.linear_layouts:
        try:
            entered, source, identities = _linear_plan(args, entered, choices)
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            parser.error(str(exc))
        if args.dry_run:
            return 0
    runs, good = {}, True
    for export in args.export:
        site = entered or study_site_values(export) or None
        print("[SITE]", export.name, json.dumps(site) if site else "from the matched workbook", flush=True)
        if args.dry_run:
            if set(choices["stages"]).intersection({"LTHA", "NLTHA_RC", "NLTHA_TOWER"}):
                planned = prepare(export, site=site, update_code=True, preview=True, **choices)[1]
            else:
                planned = make_jobs(export, Path("RUN"), site=site, **choices)
            for job in planned:
                print(job["key"], "requires", ", ".join(job["needs"]) or "no prerequisites",
                      "waits for completion of " + ", ".join(job["after"]) if job["after"] else "")
            continue
        started = time.time()
        try:
            if args.linear_layouts:
                from components.ui.opensees_studio_run_all import study_source
                _idle(export)
                if study_source(export.parent) != source:
                    raise ValueError("The study or load audits changed after planning.")
                choices["expected"] = identities[export]
            run, jobs, info = prepare(export, site=site, update_code=args.update_case_code, **choices)
        except (OSError, ValueError, RuntimeError) as error:
            if len(args.export) == 1 or args.linear_layouts:
                raise
            print(f"[NOT STARTED] {export.name}: {error}", flush=True)
            good = False
            continue
        print("[RUN]", run, flush=True)
        final = Runner(run, jobs, workers=args.workers, info=info).work()
        print(f"[{final}]", run / "Summary.csv", flush=True)
        if final == "FINISHED" and not args.no_compression and set(args.stages) <= set(LINEAR_STAGES):
            try:
                compress_finished_linear(export, run)
            except OSError as error:
                print(f"[STORAGE] Compression unavailable or incomplete. {error}", flush=True)
        elif final == "FINISHED" and not args.no_compression:
            # Time histories have separate writers and compression hooks.
            disk_space.after_run(export, since=started, skip=("06_LINEAR_TIME_HISTORY", "07_NONLINEAR_TIME_HISTORY"))
        runs[export.name], good = run, good and final == "FINISHED"
        if final == "STOPPED":
            break
    if len(runs) > 1:
        print("[ALL LAYOUTS]", write_layout_summary(next(iter(runs.values())) / "All_Layouts_Summary.csv", runs), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
