"""Settings of all 133 short runs in two tables, so that the runs with the new bars and every other program take the same ones.

    python -B docs/validation/20270102_PAIR_BARS/queue_settings.py <outputs folder>

``Tables/Queue.csv`` has one row per run: place in the queue, seconds of the record, record in X and in Y, scale, bars and setup file. ``Tables/Settings.csv`` has the
settings of the analysis for each layout with the latest and with the paired bars. Both come from the files that the run program reads, and no run folder changes.
The runs with the paired bars are prepared just before their start. Until then their settings come from the setup of the queue, which binds model, settings and bars by
SHA-256, and from the run that is solved again in ``Proof``.
[REF docs/validation/20270102_PAIR_BARS/README.md] [REF docs/source/components/ui/run_queue.py.md] [REF NBC105-2025 §9.3, printed pp. 45-48]
"""
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
SAME = "study", "cases"                                                       # model and settings of each layout, by SHA-256


def setups(root):
    """Setup file and its SHA-256 by the word for its bars. Stops when model or settings differ between the sets."""
    from components.nonlinear_time_history import bar_pack

    found = {}
    for name, place in ((bar_pack.NAMES["first"], root), (bar_pack.NAMES["second"], root / bar_pack.SECOND_BARS), (bar_pack.NAMES["third"], root / bar_pack.PAIR_BARS)):
        data = (place / "Setup.json").read_bytes()
        found[name] = json.loads(data), hashlib.sha256(data).hexdigest()
    first = found["latest"][0]
    for name, (setup, _) in found.items():
        if any(setup[k] != first[k] for k in SAME):
            raise SystemExit(f"The {name} bars have another model or other settings.")
    return found


def queue(root, outputs, found):
    """One row per run."""
    from components.nonlinear_time_history import peak_window
    from components.ui import run_order, run_queue

    board, saved = run_queue.board(root), run_order.read(root)
    place = {n: k for k, n in enumerate(run_order.arranged([r["name"] for r in board], saved["order"]), 1)}
    rows = sorted(board, key=lambda r: place[r["name"]]) + run_queue.finished_before(outputs)
    for r in rows:
        x, y = run_queue._pair(r["event"], r["orientation"])
        start, length = peak_window.pieces(r["event"], r["orientation"])[r["part"] - 1]
        if length != r["length_s"]:
            raise SystemExit(f"{r['name']} has {r['length_s']} s and the studied interval has {length} s.")
        bars = run_queue.bars(root, r)
        folder = run_queue.data_folder(root, r)
        scale = json.loads((folder / "Inputs.json").read_bytes())["plan"].get("scale", 1.) if folder else 1.
        yield dict(order=place.get(r["name"], ""), run=r["name"], layout=r["layout"], event=r["event"], direction=r["orientation"], part=r["part"], start_s=f"{start:g}", length_s=f"{length:g}",
                   record_X=Path(x["source_filename"]).stem.removeprefix("Matched_"), record_Y=Path(y["source_filename"]).stem.removeprefix("Matched_"), scale=f"{scale:g}",
                   bars=bars, setup_sha256=found[bars][1] if r["name"] in place else "")


def settings(root):
    """Settings of each layout from a prepared run. The paired column names the files of its own setup."""
    from components.ui import run_queue

    from components.nonlinear_time_history.bar_pack import PAIR_BARS

    for layout in (f"M{k}" for k in range(7)):
        design = hashlib.sha256((root / PAIR_BARS / "Bars" / layout / "Reinforcement_Design.json").read_bytes()).hexdigest()
        ready = next(r for r in run_queue.board(root) if r["layout"] == layout and run_queue.bars(root, r) == "latest" and run_queue.data_folder(root, r))
        for group, item, value in run_queue.model_rows(run_queue.data_folder(root, ready)):
            bars = item == "Bars"
            yield dict(layout=layout, group=group, item=item, latest=value, paired=design[:12] if bars else value)


def proof(root, rows):
    """The prepared run with the paired bars must have exactly the settings that the table names."""
    from components.ui import run_queue

    for r in run_queue.proof_runs(root):
        own = {(g, i): v for g, i, v in run_queue.model_rows(run_queue.data_folder(root, r))}
        told = {(x["group"], x["item"]): x["paired"] for x in rows if x["layout"] == r["layout"]}
        wrong = {k: (own.get(k), told.get(k)) for k in own.keys() | told.keys() if own.get(k) != told.get(k)}
        if wrong:
            raise SystemExit(f"{r['name']} has other settings: {wrong}")
        print(r["name"], "has", len(own), "settings as in the table")


def main(outputs):
    from components.ui.run_queue import QUEUE

    root = Path(outputs) / QUEUE
    found = setups(root)
    runs, rows = list(queue(root, outputs, found)), list(settings(root))
    proof(root, rows)
    for name, table in (("Queue.csv", runs), ("Settings.csv", rows)):
        with (HERE / "Tables" / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        print(name, len(table), "rows")


if __name__ == "__main__":
    main(sys.argv[1])
