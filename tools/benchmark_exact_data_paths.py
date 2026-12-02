"""Compare repository operations on stable, synthetic fixtures.

[REF docs/source/tools/benchmark_exact_data_paths.py.md]
"""
import argparse
import cProfile
import hashlib
import json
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

import numpy as np

from components.shared.file_hashing import sha256_file
from components.ui.history_inspection import floor_snapshot
from components.validation.etabs_beam_force_shards import audit_beam_force_shards

ROOT = Path(__file__).resolve().parents[1]


def original(base, path, name):
    """Load the named implementation from a trusted baseline commit."""
    source = subprocess.check_output(["git", "show", f"{base}:{path}"], cwd=ROOT)
    scope = {}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="Trusted Git revision for comparison")
    parser.add_argument("--profile", action="store_true", help="Profile the baseline operations")
    args = parser.parse_args()
    base = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"],
        text=True, cwd=ROOT).strip()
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
