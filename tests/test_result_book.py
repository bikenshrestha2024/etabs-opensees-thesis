"""Result book and layout comparison from small saved runs. No solver is started."""
import csv
import json

import numpy as np
import pytest

from components.nonlinear_time_history import full_recorders, result_book as book


def _run(folder, scale=1.0, **plan):
    folder.mkdir(parents=True)
    plan = {**dict(event="Kobe", orientation="XY", limit_state="ULS", level="ELASTIC_TOWER", damping_percent=2.5), **plan}
    time = np.arange(5) * 0.01
    wave = scale * np.sin(100 * time)
    data = dict(time_s=time, base_shear_X_kN=100 * wave, base_shear_Y_kN=50 * wave)
    for k in (1, 2):
        for a in "XY":
            data.update({f"S{k}_{a}_disp_m": 0.01 * k * wave, f"S{k}_{a}_absolute_accel_m_s2": wave,
                         f"S{k}_{a}_edge1_drift": 0.001 * k * wave, f"S{k}_{a}_edge2_drift": -0.002 * k * wave})
    devices = {"time_s": time, "710001_force_kN": 10 * wave, "710001_piston_stroke_m": 0.001 * wave}
    for name, columns in (("Story_and_Base_History.csv", data), ("Device_History.csv", devices)):
        with (folder / name).open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(zip(*columns.values()))
    (folder / "Inputs.json").write_text(json.dumps(dict(plan=plan)))
    (folder / "Completed.json").write_text(json.dumps(dict(status="COMPLETED_TRUNCATED_TRIAL", drift_limit=0.025)))
    return folder


def test_book_states_what_was_drawn_and_what_is_missing(tmp_path):
    run = _run(tmp_path / "run")
    out = book.build(run)
    card = json.loads((out / "Result_Book.json").read_text(encoding="utf-8"))
    assert "trial, first 0.04 s only" in card["run"] and card["design_acceptance"] == "NOT_VERIFIED"
    assert "01_Storey_Drift" in card["figures"] and "Energy balance" in card["missing_data_for"]
    assert {p.stem for p in out.glob("*.png")} == set(card["figures"]) and (out / "Result_Book.pdf").stat().st_size
    rows = list(csv.DictReader((out / "Storey_Results.csv").open(encoding="utf-8-sig")))
    peak = np.abs(np.sin(100 * np.arange(5) * 0.01)).max()
    assert float(rows[1]["drift_X"]) == pytest.approx(0.004 * peak)
    assert book.latest_book(run) == out
    assert book.build(run) != out, "an earlier book is never overwritten"


def test_storey_shear_is_drawn_from_the_recorder(tmp_path):
    run = _run(tmp_path / "run")
    names = [f"S{k}_{g}_{a}" for k in (1, 2) for g in ("total", *full_recorders.GROUPS) for a in full_recorders.ACTIONS]
    with (run / full_recorders.STOREY).open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", *names))
        writer.writerows([(0, *[0] * len(names)), (0.01, *[-7 if n == "S1_total_VX_kN" else 0 for n in names])])
    out = book.build(run)
    rows = list(csv.DictReader((out / "Storey_Results.csv").open(encoding="utf-8-sig")))
    assert float(rows[0]["shear_total_X_kN"]) == 7 and (out / "04_Storey_Shear.png").is_file()


def test_damper_energy_leaves_out_coupling_beams_and_braces(tmp_path):
    run = _run(tmp_path / "run")
    time = np.arange(5) * 0.01
    moved = np.array([0, 1, 2, 3, 4]) * 0.001

    def save(name, columns):
        with (run / name).open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(zip(*columns.values()))

    stroke, force = 0.001 * np.sin(100 * time), 10 * np.sin(100 * time)
    damper = np.concatenate(([0], np.cumsum(0.5 * (force[1:] + force[:-1]) * np.diff(stroke))))
    zero = np.zeros(5)
    save(full_recorders.BEAMS, {"time_s": time, "L1_V_kN": zero + 100, "L1_slip_m": moved})
    save(full_recorders.BRACES, {"time_s": time, "B1_N_kN": zero + 500, "B1_extension_m": moved,
                                "B2_N_kN": zero + 500, "B2_extension_m": zero + np.nan})
    save("Energy_Balance.csv", dict(
        time_s=time, input_kJ=zero + 9, gravity_work_kJ=zero, kinetic_kJ=zero, rayleigh_kJ=zero, strain_hysteretic_kJ=zero,
        device_kJ=damper + 600 * moved + 0.25, sum_kJ=zero, error_kJ=zero, relative_error=zero))
    parts = book.load_run(run)["energy"]
    assert "device_kJ" not in parts
    assert parts["dampers_kJ"] == pytest.approx(damper)
    assert parts["coupling_beam_slip_kJ"] == pytest.approx(100 * moved) and parts["braces_kJ"] == pytest.approx(500 * moved)
    assert parts["links_kJ"] == pytest.approx(zero + 0.25)
    out = book.build(run)
    rows = list(csv.DictReader((out / "Energy_By_Part.csv").open(encoding="utf-8-sig")))
    assert float(rows[-1]["braces_kJ"]) == pytest.approx(2.0) and (out / "10_Energy.png").is_file()
    other = book.compare(dict(M0=run, M2=run), tmp_path / "comparison")
    row = next(csv.DictReader((other / "Layout_Comparison.csv").open(encoding="utf-8-sig")))
    assert float(row["input_energy_kJ"]) == 9 and float(row["damper_energy_kJ"]) == pytest.approx(damper[-1])


def test_comparison_needs_the_same_settings(tmp_path):
    same = {n: _run(tmp_path / n, s) for n, s in (("M0", 1.0), ("M2", 0.5))}
    out = book.compare(same, tmp_path / "comparison")
    rows = list(csv.DictReader((out / "Layout_Comparison.csv").open(encoding="utf-8-sig")))
    assert [r["layout"] for r in rows] == ["M0", "M2"]
    assert float(rows[1]["drift_X_percent"]) == pytest.approx(float(rows[0]["drift_X_percent"]) / 2)
    other = _run(tmp_path / "other", limit_state="SLS")
    with pytest.raises(ValueError, match="cannot be compared"):
        book.compare(dict(M0=same["M0"], M1=other), tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
    with pytest.raises(ValueError, match="at least two"):
        book.compare(dict(M0=same["M0"]), tmp_path / "one")


def test_a_stopped_run_is_drawn_and_named_as_not_finished(tmp_path):
    run = _run(tmp_path / "run")
    (run / "Completed.json").unlink()
    with (run / "Story_and_Base_History.csv").open("a", newline="") as stream:
        stream.write("0.05,1.0")        # the line that was being written when the run stopped
    card = json.loads((book.build(run) / "Result_Book.json").read_text(encoding="utf-8"))
    assert card["status"] == "NOT_FINISHED" and "run not finished, first 0.04 s only" in card["run"]
    assert "Residual drift after a full record" in card["missing_data_for"]


def test_residual_drift_leaves_out_the_last_swing(tmp_path):
    time = np.arange(0, 40, 0.01)
    drift = 0.002 + 0.001 * np.sin(2 * np.pi * time / 2.5)      # two full swings in the last 5 s
    assert book._mean_of_end(time, drift[None])[0] == pytest.approx(0.002, rel=0.01)


def test_member_figures_come_from_the_saved_member_tables(tmp_path):
    from components.nonlinear_time_history import member_states as states

    run = _run(tmp_path / "run")
    rows = [dict(category=c, first_yield_before_s=t) for c, t in (("COLUMN", "0.02"), ("COLUMN", ""), ("BEAM", "0.01"))]
    storeys = [dict(storey=1, category=c, members=2, ELASTIC=1, YIELDED=1, CORE_STRAIN_LIMIT=0) for c in ("BEAM", "COLUMN", "WALL")]
    for name, table in ((states.STATES, rows), (states.STOREYS, storeys)):
        with (run / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    out = book.build(run)
    assert {"18_Yielded_Members", "19_Yield_Sequence"} <= {p.stem for p in out.glob("*.png")}
    both = book.compare(dict(M0=run, M1=_run(tmp_path / "other")), tmp_path / "comparison")
    table = list(csv.DictReader((both / "Layout_Comparison.csv").open(encoding="utf-8-sig")))
    assert [r["columns_yielded"] for r in table] == ["1", ""]


def _nonlinear(folder, rows=5):
    """A nonlinear run that was still going when its files were read."""
    data = folder / "NONLINEAR_RC" / "XY"
    data.mkdir(parents=True)
    time = np.arange(rows) * 0.01
    table = dict(time_s=time, base_shear_X_kN=time, base_shear_Y_kN=time)
    for a in "XY":
        table.update({f"Storey_1_U{a}_m": time, f"Storey_1_U{a}_absolute_accel_m_s2": time, f"Storey_1_drift_{a}": time})
    with (data / "Building_Nonlinear_history.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(table)
        writer.writerows(zip(*table.values()))
    plan = dict(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", damping_percent=2.5)
    (folder / "Inputs.json").write_text(json.dumps(dict(plan=plan)))
    return data


def test_an_unfinished_run_gets_its_wall_and_beam_checks_from_the_saved_peaks(tmp_path, monkeypatch):
    from components.nonlinear_time_history import damped_outrigger

    run = tmp_path / "run"
    data = _nonlinear(run)
    (data / "Wall_Pier_Checks.csv").write_text("stress_ratio,z_min_m\n0.9,0\n")     # left by an earlier, shorter draw
    now = dict(piers=[dict(stress_ratio=0.5, z_min_m=0.0)], planes=[dict(stress_ratio=0.4)],
               coupling_beams=[dict(storey="Story1", hinge_rotation_rad=0.01, plateau_rad=0.025)])
    def preview(folder, *, save):
        assert save is False
        return now
    monkeypatch.setattr(damped_outrigger, "partial_checks", preview)
    out = book.build(run)
    assert {"12_Coupling_Beam_Rotation", "14_Pier_Shear"} <= {p.stem for p in out.glob("*.png")}
    assert book.load_run(run)["pier_checks"][0]["stress_ratio"] == 0.5
    assert book.load_run(run)["plane_checks"] == [dict(stress_ratio=0.4)]

    def unreadable(folder, *, save):
        assert save is False
        raise ValueError("The saved peaks are incomplete.")
    monkeypatch.setattr(damped_outrigger, "partial_checks", unreadable)
    assert book.load_run(run)["pier_checks"] == [], "old values must not be shown as the present ones"
    assert "Wall pier shear stress ratio" in json.loads((book.build(run) / "Result_Book.json").read_text())["missing_data_for"]

    (run / "Completed.json").write_text(json.dumps(dict(status="NONLINEAR_RC_PROCESS_FINISHED")))
    assert float(book.load_run(run)["pier_checks"][0]["stress_ratio"]) == 0.9


def test_the_beam_figure_shows_the_lowest_start_of_strength_loss():
    rows = [dict(storey=f"Story{k}", hinge_rotation_rad=".003", plateau_rad=p) for k, p in ((1, ".045"), (2, ".041"))]
    line = next(v for v in book._beam_rotation(dict(beam_checks=rows)).axes[0].lines)
    assert line.get_xdata()[0] == pytest.approx(41) and line.get_label() == "Strength loss starts from 41 mrad"


@pytest.mark.parametrize("status, words", [("FAILED", "run stopped early, first 0.04 s only"),
                                           ("STOPPED BY USER", "run stopped early, first 0.04 s only"),
                                           ("COMPLETED_TRUNCATED_TRIAL", "trial, first 0.04 s only")])
def test_a_failed_run_is_not_called_a_trial(tmp_path, status, words):
    run = _run(tmp_path / "run")
    (run / "Completed.json").unlink()
    (run / ("Completed.json" if "TRIAL" in status else "Failed.json")).write_text(json.dumps(dict(status=status)))
    assert words in book._title(book.load_run(run))


def test_a_loop_without_bending_is_left_out():
    """The rigid floor holds a beam sideways. Its numerical noise is no hysteresis curve."""
    from types import SimpleNamespace

    time = np.linspace(0, 1, 50)
    data = np.zeros((50, 1, 8))
    data[:, 0, 0] = data[:, 0, 1] = .01 * np.sin(6 * time)
    data[:, 0, 2] = data[:, 0, 3] = 1e-14 * np.sin(9 * time)
    data[:, 0, 4:] = 5.
    channels = ["theta_y_I", "theta_y_J", "theta_z_I", "theta_z_J", "MY_I", "MY_J", "MZ_I", "MZ_J"]
    run = dict(members=SimpleNamespace(time=time, group=lambda name: (["b1"], channels, data)))
    figure = book._member_loop(run, "BEAM", "Beam")
    assert [ax.get_ylabel() for ax in figure.axes] == ["Moment My (kN·m)"]
    data[:, 0, 0] = data[:, 0, 1] = 0
    assert book._member_loop(run, "BEAM", "Beam") is None


def test_every_part_of_every_figure_has_a_legend(tmp_path):
    _nonlinear(tmp_path / "rc", rows=40)
    runs = [book.load_run(_run(tmp_path / "tower")), book.load_run(tmp_path / "rc")]
    drawn = [(name, draw(run)) for run in runs for name, _, draw in book.FIGURES]
    drawn = [(name, fig) for name, fig in drawn if fig is not None]
    assert len(drawn) >= 8
    assert [name for name, fig in drawn if any(ax.has_data() and ax.get_legend() is None for ax in fig.axes)] == []
