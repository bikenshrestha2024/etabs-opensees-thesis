"""Compare repository operations on stable, synthetic fixtures.

[REF docs/source/tools/benchmark_exact_data_paths.py.md]
"""
import argparse
import ast
import cProfile
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import pstats
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc
from types import SimpleNamespace

import numpy as np

from components.shared.file_hashing import sha256_file
from components.ui import history_inspection
from components.ui.history_inspection import floor_snapshot
from components.validation.etabs_beam_force_shards import audit_beam_force_shards
from tools.audit_soil_c_case_completion import inspect_case

ROOT = Path(__file__).resolve().parents[1]


def original(base, path, name):
    """Load the named implementation from a trusted baseline commit."""
    source = subprocess.check_output(["git", "show", f"{base}:{path}"], cwd=ROOT)
    scope = {
        "__file__": str(ROOT / path),
        "__package__": path.rpartition("/")[0].replace("/", "."),
    }
    exec(compile(source, path, "exec"), scope)
    return scope[name]


def serialized(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def benchmark(functions, args):
    expected = serialized(functions[0](*args))
    timings = [[] for _ in functions]
    for fn in functions:
        if serialized(fn(*args)) != expected:
            raise ValueError("Benchmark outputs differ before timing")
    for turn in range(7):
        indices = range(len(functions))
        for index in (indices if turn % 2 == 0 else reversed(indices)):
            start = perf_counter()
            value = functions[index](*args)
            elapsed = perf_counter() - start
            if serialized(value) != expected:
                raise ValueError("Benchmark outputs differ during timing")
            del value
            timings[index].append(elapsed)
    peaks = []
    for fn in functions:
        tracemalloc.start()
        value = fn(*args)
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
        if serialized(value) != expected:
            raise ValueError("Benchmark outputs differ during allocation measurement")
        del value
    return {
        "samples_s": timings,
        "median_s": [median(values) for values in timings],
        "python_peak_bytes": peaks,
        "output_sha256": hashlib.sha256(expected).hexdigest(),
    }


def playback_fixture():
    diaphragm = [{"master_tag": i, "master_xyz": [i / 4., -i / 16., i * 3.8]}
                 for i in range(1, 26)]
    nodes = {str(i): [i % 237 / 7., i % 403 / 11., ((i * 29) % 2069) / 22.]
             for i in range(11097)}
    stories = [{"node": i, "story_name": f"S{i}"} for i in range(1, 26)]
    row = {f"S{i}_{channel}": str(i / denominator)
           for i in range(1, 26)
           for channel, denominator in (("UX_m", 177), ("UY_m", -339), ("RZ_rad", 3193))
           if channel != "RZ_rad" or i % 6 != 0}
    return {"nodes": nodes, "base_z_m": 0., "diaphragms": diaphragm}, stories, row


def beam_fixture():
    rows = [{"Story": f"Story{1 + beam % 25}", "Unique Name": str(beam),
             "Output Case": f"CASE_{step % 2}", "Step Type": "Step",
             "Step Number": step, "Station": station / 3., "P": step / 13.,
             "V2": beam / 89., "V3": -0.0, "T": .1, "M2": None if beam == 21 else 2.,
             "M3": station / -19.}
            for beam in range(300) for step in range(25) for station in range(6)]
    return rows


def profile(fn, args):
    profiler = cProfile.Profile()
    profiler.runcall(fn, *args)
    stats = pstats.Stats(profiler, stream=sys.stderr)
    stats.strip_dirs().sort_stats("tottime").print_stats(10)


def whole_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def history_case(directory, sample_count=12000, channels=72):
    """Build a deterministic Soil C audit input in a temporary directory."""
    case = directory / "XY"
    case.mkdir()
    duration = (sample_count - 1) / 8
    summary = {
        "variant_id": "M0", "limit_state": "ULS", "pair_id": "Kobe",
        "orientation": "XY", "diagnostic_excitation": "XY",
        "record_sha256": "a" * 64, "model_sha256": "b" * 64,
        "peak_roof_UX_m": 1, "peak_roof_UY_m": 1, "max_story_drift_X": .01,
        "max_story_drift_Y": .01, "peak_base_shear_X_kN": 1,
        "peak_base_shear_Y_kN": 1, "peak_roof_torsion_rad": .01,
    }
    gate = {
        "status": "FULL_DURATION_NUMERIC_SCREEN", "full_record_completed": True,
        "accepted_channels_finite": True, "accepted_states": sample_count,
        "full_record_duration_s": duration, "requested_duration_s": duration,
        "achieved_time_s": duration,
    }
    (case / "Case_Summary.json").write_bytes(serialized(summary))
    (case / "Accepted_History_Completion_Gate.json").write_bytes(serialized(gate))
    path = case / "Building_Nonlinear_history.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["time_s", *(f"channel_{j}" for j in range(channels))])
        for i in range(sample_count):
            writer.writerow([i / 8, *((i - j) / 4096 for j in range(channels))])
    return path


def viewer_fixture():
    return [
        {"story": f"Storey_{i % 25}", "ux": str(i / 1024) if i % 137 else "",
         "notes": "exclude" if i % 17 == 0 else "include"}
        for i in range(30000)
    ]


def viewer_callbacks(source, implementation, rows, interpreter, tk):
    """Run the checked-in draw, table and selection callbacks without rendering."""
    launch = next(node for node in ast.parse(source).body
                  if isinstance(node, ast.FunctionDef) and node.name == "launch")
    selected = {"selected_rows", "table", "draw"}
    callbacks = ast.Module(
        body=[node for node in launch.body
              if isinstance(node, ast.FunctionDef) and node.name in selected],
        type_ignores=[],
    )
    plotted, table_values, legend = [], [], []

    def plot(xs, ys, *, label, **kwargs):
        plotted.append((label, xs.tolist(), ys.tolist()))

    info = tk.StringVar(master=interpreter)
    scope = {
        **implementation,
        "state": {"rows": rows, "group": "story", "keys": list(rows[0])},
        "series": tk.StringVar(master=interpreter, value="ux"),
        "groupvar": tk.StringVar(master=interpreter, value="All"),
        "search": tk.StringVar(master=interpreter, value=" include "),
        "choice": tk.StringVar(master=interpreter, value="synthetic.csv"),
        "page": tk.IntVar(master=interpreter, value=1),
        "info": info, "math": math, "tk": tk,
        "ax": SimpleNamespace(clear=plotted.clear, plot=plot, set=dict,
                              grid=dict, legend=lambda: legend.append(True)),
        "chart": SimpleNamespace(draw_idle=lambda: None),
        "tree": SimpleNamespace(get_children=tuple,
                                delete=lambda *items: table_values.clear(),
                                insert=lambda *args, values: table_values.append(values)),
    }
    exec(compile(callbacks, "history_viewer_callbacks", "exec"), scope)

    def draw():
        legend.clear()
        scope["draw"]()
        return {"series": plotted, "table": table_values,
                "caption": info.get(), "legend": legend}

    return draw


def benchmark_histories(base):
    """Compare audited history CSV and GUI preparation against the selected base."""
    import tkinter as tk

    viewer_path = "components/ui/history_inspection.py"
    source = subprocess.check_output(["git", "show", f"{base}:{viewer_path}"], cwd=ROOT)
    legacy_viewer = {"__file__": str(ROOT / viewer_path), "__package__": "components.ui"}
    exec(compile(source, viewer_path, "exec"), legacy_viewer)
    rows = viewer_fixture()
    interpreter = tk.Tcl()
    before = viewer_callbacks(source, legacy_viewer, rows, interpreter, tk)
    after = viewer_callbacks((ROOT / viewer_path).read_bytes(), vars(history_inspection),
                             rows, interpreter, tk)
    audit_path = "tools/audit_soil_c_case_completion.py"
    gate_path = "components/nonlinear_time_history/full_record_gate.py"
    legacy_audit = original(base, audit_path, "inspect_case")
    legacy_audit.__globals__["verify_accepted_history"] = original(
        base, gate_path, "verify_accepted_history")

    def inspect(auditor, folder):
        result = auditor(folder, "M0", "ULS", "Kobe", "XY")
        if result["status"] != "RESEARCH_ONLY_FULL_RECORD":
            raise ValueError(result)
        for key in ("evidence", "history"):
            result[key] = Path(result[key]).relative_to(folder).as_posix()
        return result

    with TemporaryDirectory() as directory:
        folder = Path(directory)
        csv_file = history_case(folder)
        csv_result = benchmark((lambda: inspect(legacy_audit, folder),
                                lambda: inspect(inspect_case, folder)), ())
        audit_fixture = {file.name: whole_file(file) for file in sorted(csv_file.parent.iterdir())}
    return {
        "base": base, "python": platform.python_version(), "platform": platform.system(),
        "processor": os.environ.get("PROCESSOR_IDENTIFIER", platform.machine()),
        "numpy": np.__version__, "tcl": interpreter.call("info", "patchlevel"),
        "order": ["base", "working_tree"],
        "viewer_fixture_sha256": hashlib.sha256(serialized(rows)).hexdigest(),
        "audit_fixture_sha256": audit_fixture,
        "candidate_source_sha256": {path: whole_file(ROOT / path) for path in (
            viewer_path, audit_path, gate_path, "tools/benchmark_exact_data_paths.py")},
        "streamed_audit": csv_result,
        "grouped_viewer": benchmark((before, after), ()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="Trusted Git revision for comparison")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--profile", action="store_true", help="Profile the baseline operations")
    modes.add_argument("--histories", action="store_true",
                       help="Compare saved-history audit and viewer preparation")
    args = parser.parse_args()
    base = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"],
        text=True, cwd=ROOT).strip()
    if args.histories:
        print(json.dumps(benchmark_histories(base), indent=2))
        return
    before_playback = original(base, "components/ui/history_inspection.py", "floor_snapshot")
    before_beam = original(
        base, "components/validation/etabs_beam_force_shards.py", "audit_beam_force_shards")
    before_hash = original(base, "components/shared/file_hashing.py", "sha256_file")
    geometry = playback_fixture()
    rows = beam_fixture()
    shards = [("a", rows[:25000] + rows[500:2500]),
              ("b", rows[22000:] + [{**rows[23000], "V2": "-inf"}])]
    if args.profile:
        profile(before_playback, geometry)
        profile(before_beam, (shards,))
        return

    result = {
        "base": base,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.system(),
        "processor": os.environ.get("PROCESSOR_IDENTIFIER", platform.machine()),
        "candidate_source_sha256": {
            path: whole_file(ROOT / path)
            for path in (
                "components/shared/file_hashing.py",
                "components/ui/history_inspection.py",
                "components/validation/etabs_beam_force_shards.py",
                "tools/benchmark_exact_data_paths.py",
            )
        },
        "order": {
            "floor_snapshot": ["base", "working_tree"],
            "beam_unique": ["base", "working_tree"],
            "beam_overlap": ["base", "working_tree"],
            "hash": ["whole_file", "base_stream", "working_tree_stream"],
        },
        "fixture_sha256": {
            name: hashlib.sha256(serialized(fixture)).hexdigest()
            for name, fixture in (("floor_snapshot", geometry), ("beam_unique", rows),
                                  ("beam_overlap", shards))
        },
        "floor_snapshot": benchmark((before_playback, floor_snapshot), geometry),
        "beam_unique": benchmark((before_beam, audit_beam_force_shards), ([("all", rows)],)),
        "beam_overlap": benchmark((before_beam, audit_beam_force_shards), (shards,)),
    }
    with TemporaryDirectory() as folder:
        path = Path(folder) / "seed.bin"
        block = bytes(range(256)) * 4096
        for size in (4096, 32 * 1024 * 1024):
            with path.open("wb") as stream:
                for offset in range(0, size, len(block)):
                    stream.write(block[:min(len(block), size - offset)])
            result[f"hash_{size}"] = benchmark((whole_file, before_hash, sha256_file), (path,))
            result["fixture_sha256"][f"hash_{size}"] = whole_file(path)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
