"""The final sizes in the live form. [REF docs/source/components/ui/damper_review.py.md]"""
import csv
import hashlib
import tkinter as tk
from tkinter import ttk

import pytest

from components.ui import damper_review as review


@pytest.fixture
def folder(tmp_path):
    """A small report folder with its index, written like the real one."""
    target = tmp_path / "REPORTS/STUDY/FINAL_SIZES"
    target.mkdir(parents=True)
    sizes = [dict(member=f"Member {i}", storeys="1 to 25", size_mm="650 × 950", number="330", material="M45", linear="0.9", nonlinear="0.8", state="Checked") for i in range(12)]
    beams = [dict(storey=s, sizes="30 of 650 × 950", largest=.9 + s / 1000, beam="B1", zone="END", governs="Bending", nonlinear=.7, nonlinear_run="M5 Gorkha XY") for s in range(1, 26)]
    beams[-1]["largest"] = 0.99993332715
    beams[-2]["largest"] = 1.000042
    columns = [dict(storey=s, bars="18 with 20 Ø36", largest=.5, joint=.6) for s in range(1, 26)]
    walls = [dict(storey=s, plate_mm=55 if s < 6 else 36, web="Ø20 at 150", horizontal="Ø20 at 125", ends="6 Ø25 per 400 mm", diagonals="10 Ø32", largest=.95, plate_shear=.3, plate_reference=1.4 if s == 1 else .9) for s in range(1, 26)]
    index = [("file", "sha256")]
    for name, rows in (("Final_Sizes", sizes), ("Beams_By_Storey", beams), ("Columns_By_Storey", columns), ("Walls_By_Storey", walls)):
        path = target / f"{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        index.append((path.relative_to(tmp_path / "REPORTS").as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    with (tmp_path / "REPORTS/INDEX.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(index)
    return target


def test_every_member_and_every_storey_is_listed(folder):
    summary, levels = review._final_sizes(folder)
    assert len(summary) == 12 and summary[0] == ("Member 0", "1 to 25", "650 × 950", "330", "M45", "0.9", "0.8", "Checked")
    assert [r[0] for r in levels] == [str(s) for s in range(1, 26)]
    assert levels[13] == ("14", "30 of 650 × 950", "B1 END, Bending", "0.914", "0.700", "M5 Gorkha XY", "18 with 20 Ø36", "0.500", "0.600", "36", "Ø20 at 150 / Ø20 at 125", "6 Ø25 per 400 mm", "10 Ø32", "0.950", "0.300", "0.900")
    assert levels[0][-1] == "1.400"
    assert levels[-1][3] == "0.999933" and levels[-2][3] == "1.000042"


def test_installed_core_peaks_are_bound_to_all_seven_layouts(folder, monkeypatch):
    rows = [dict(layout=f"M{i}", cube_grade="M45", grade_exceptions="0",
                 beam_segments="3300", confined_beam_segments="3300", columns="450", confined_columns="450",
                 restrained_boundary_shells="1150", installed_XY_sha256="a"*64,
                 beam_fcc_min_MPa="38.913", beam_fcc_max_MPa="58.222", column_fcc_min_MPa="56.410",
                 column_fcc_max_MPa="62.638", wall_end_fcc_min_MPa="51.368", wall_end_fcc_max_MPa="62.131")
            for i in range(7)]
    monkeypatch.setattr(review, "_index", lambda path: {"UniformGrade61.csv":"digest"})
    monkeypatch.setattr(review.plate_comparison, "_verified", lambda path, digest: rows)
    assert "Column core 56.41–62.64" in review._installed_peaks(folder)
    rows[1]["confined_columns"] = "449"
    with pytest.raises(ValueError, match="installed"):
        review._installed_peaks(folder)
    rows.pop()
    with pytest.raises(ValueError, match="Incomplete"):
        review._installed_peaks(folder)


def test_a_changed_table_is_refused(folder):
    path = folder / "Beams_By_Storey.csv"
    path.write_text(path.read_text("utf8").replace("650 × 950", "650 × 900"), "utf8")
    with pytest.raises(ValueError, match="differs from its catalogue"):
        review._final_sizes(folder)


def test_a_missing_storey_is_refused(folder):
    path, index = folder / "Walls_By_Storey.csv", folder.parents[1] / "INDEX.csv"
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_bytes(b"\n".join(path.read_bytes().splitlines()[:-1]) + b"\n")
    index.write_text(index.read_text("utf8").replace(before, hashlib.sha256(path.read_bytes()).hexdigest()), "utf8")
    with pytest.raises(ValueError, match="storey"):
        review._final_sizes(folder)


def _model_files(outputs, layout="M5"):
    base = outputs / "OutriggerBeams/T3"
    files = {"OpenSeesPy Studio": base / f"Studios/Beam_{layout}_OpenSeesPy.osmodel",
             "OpenSees Studio": base / f"Studios/Beam_{layout}_Tcl.ospj", "Revit": base / f"Revit/T3_{layout}.ifc"}
    for path in files.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    return files


def test_the_window_finds_the_studio_and_revit_files_of_a_layout(tmp_path):
    files = _model_files(tmp_path)
    assert {name: review._final_model(tmp_path, "M5", name) for name in files} == files


def test_a_missing_model_file_is_named(tmp_path):
    with pytest.raises(FileNotFoundError, match="Beam_M4_Tcl.ospj"):
        review._final_model(tmp_path, "M4", "OpenSees Studio")
    with pytest.raises(FileNotFoundError, match="outputs"):
        review._final_model(None, "M4", "OpenSees Studio")


def test_a_studio_opens_without_a_command_window(tmp_path, monkeypatch):
    from types import SimpleNamespace

    files, started, opened, said = _model_files(tmp_path), [], [], []
    monkeypatch.setattr(review.subprocess, "Popen", lambda args, **k: started.append((args, k)))
    monkeypatch.setattr(review.os, "startfile", opened.append, raising=False)
    panel = SimpleNamespace(outputs=tmp_path, status=SimpleNamespace(configure=lambda **k: said.append(k["text"])))
    review.ReviewPanel._open_model(panel, "M5", "OpenSeesPy Studio")
    args, options = started[0]
    assert args[1:] == ["-m", "components.ui.opensees_studio", str(files["OpenSeesPy Studio"]), "--detach"]
    assert options["creationflags"] == getattr(review.subprocess, "CREATE_NO_WINDOW", 0) and (options["cwd"] / "components/ui/opensees_studio.py").is_file()
    review.ReviewPanel._open_model(panel, "M5", "Revit")
    assert opened == [str(files["Revit"].parent)] and not said
    review.ReviewPanel._open_model(panel, "M2", "Revit")
    assert "T3_M2.ifc" in said[-1] and len(opened) == 1


def _words(widget):
    found = [str(widget["text"])] if "text" in widget.keys() else []
    if isinstance(widget, ttk.Treeview):
        found += [widget.heading(c, "text") for c in widget["columns"]]
    return found + [t for child in widget.winfo_children() for t in _words(child)]


def test_member_review_shows_only_the_runs_of_today(tmp_path):
    """One line per run with PASS or FAIL, the members of the chosen run beside it, and the earlier trials in a window of their own."""
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    try:
        root.withdraw()
        book = ttk.Notebook(root)
        panel = review.ReviewPanel(book, tmp_path)
        book.add(panel.box, text="Member review")
        panel.follow({tmp_path / "OutriggerBeams/T3/Nonlinear_M0_M6/Runs/new/new": "Interval done"})
        text = " ".join(_words(panel.box))
        assert panel.verdict["text"].startswith("DESIGN OPEN") and "within project D/C limits" in text
        assert "1 additional interval awaiting checks" in text and "NLTHA acceptance" in text
        assert not [w for w in ("Plate comparison", "Comparisons", "PMM", "Loma Prieta M0–M3", "M2 ratio", "Trial 3", "Review 51", "Screens") if w in text]
        rows = [panel.runs.item(k, "values") for k in panel.runs.get_children()]
        assert len(rows) >= 19 and {r[3] for r in rows} == {"PASS"} and {panel.runs.item(k, "tags")[0] for k in panel.runs.get_children()} == {"pass"}
        members = [panel.members.item(k, "values") for k in panel.members.get_children()]
        assert {"Beams", "Columns", "Shear walls", "Storey drift"} <= {m[0] for m in members} and panel.chosen["text"].endswith(" ".join(rows[0][:3]))
        opened = []
        panel.opener = opened.append
        panel.checks()
        assert opened == [panel.runs.get_children()[0]] and panel.run() == opened[0]
        absent = {m[0] for m in members if m[2] == "Absent"}                     # M0 has no steel braces and no dampers, so they have no check
        assert absent <= {"Steel braces", "Dampers"} and all(m[5] for m in members if m[0] not in absent)     # every check names its clause
        panel.filters.choose(Earthquake="Chi-Chi", Direction="YX")
        assert {tuple(panel.runs.item(k, "values")[1:3]) for k in panel.runs.get_children()} == {("Chi-Chi", "YX")}
        panel.show_earthquake("M2", "Chi-Chi", "45°", "is still running.")          # a run that has no checks yet leads to its earthquake. No real run has this direction
        assert {panel.runs.item(k, "values")[1] for k in panel.runs.get_children()} == {"Chi-Chi"} and "M2 Chi-Chi 45° is still running" in panel.note["text"]
        assert panel.runs.item(panel.run(), "values")[0] == "M2"
        panel.follow({}, force=True)                                             # the tab reads its tables again when it comes to the front
        assert "M2 Chi-Chi 45° is still running." in panel.note["text"] and panel.note.winfo_manager()
        panel.found.append(dict(panel.found[0], run="new", layout="M2", event="Chi-Chi", direction="45°"))
        panel.fill(keep=True)                                                    # the run has its result now, so the sentence goes
        assert not panel.note["text"]
        panel.found.pop()
        panel.show_earthquake("M2", "No such place", "XY", "is waiting in the queue.")
        assert len(panel.runs.get_children()) == len(rows) and "No finished No such place run yet" in panel.note["text"]
        panel._earlier()
        window = next(w for w in panel.box.winfo_children() if isinstance(w, tk.Toplevel))
        assert "Not the building of today" in " ".join(_words(window)) and "Review 51 Excel" in _words(window)
    finally:
        root.destroy()
