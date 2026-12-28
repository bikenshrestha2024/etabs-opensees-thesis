"""Loma Prieta P36. Compare device work under prescribed motion, without a structural solve.
See README.md. Method extends tools/kobe_recovery/suite_devices.py to nonuniform steps.
"""
import csv
import hashlib
import json
import os
import sys
from itertools import product
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
if os.name == "nt":
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if not kernel.SetPriorityClass(ctypes.c_void_p(-1), 0x4000):  # Below normal, current process only
        raise ctypes.WinError(ctypes.get_last_error())
import numpy as np

NOMINAL, A = 5200, 0.4
# Research assumptions. [REF components/sections/damper_sizing.py]
FORCE_MULT, TRAVEL_MULT, RESERVE = 1.15 * 1.3**A, 1.3, 10
FORCE_LIMIT, TRAVEL_LIMIT = 3000, 125
DIRECTIONS = ("XY", "YX")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    index = {(r["layout"], r["direction"]): r for r in rows}
    assert len(index) == len(rows) == 14
    return index


def windows(cases, lp):
    manifest = read(lp / "Loma_manifest.csv")
    energy = read(lp / "Loma_energy.csv")
    for layout, direction in product(("M2", "M4", "M6"), DIRECTIONS):
        key = (layout, direction)
        m, e = manifest[key], energy[key]
        assert all(m[k] == e[k] for k in ("earthquake", "start_s", "end_s", "states"))
        assert m["earthquake"] == "Loma Prieta" and float(m["start_s"]) == 4.355
        assert float(m["end_s"]) == {"XY": 9.855, "YX": 11.855}[direction]
        folder = cases / layout
        model = folder / "OpenSees_Complete_Model_Data_V118.json"
        assert digest(model) == m["model_sha256"]
        nodes = json.loads(model.read_bytes())["nodes"]
        runs = folder / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER"
        path, = (p for p in runs.glob(f"{layout}_Loma-Prieta_{direction}_ULS_*/NONLINEAR_RC/{direction}")
                 if (p.parent.parent / "Completed.json").is_file()
                 and digest(p / "Device_Accepted_Step_History.csv") == m["device_sha256"]
                 and digest(p / "Building_Nonlinear_history.csv") == m["history_sha256"])
        done = json.loads((path.parent.parent / "Completed.json").read_bytes())["summary"]["cases"][0]
        assert all(m[k] == done[k] for k in ("model_sha256", "record_sha256"))
        install = path / "Supplemental_FVD_Installation.json"
        legs = json.loads(install.read_bytes())["devices"]
        assert len(legs) == int(e["FVD_count"]) == (40 if layout == "M6" else 20)
        k = legs[0]["parameters"]["K"]
        assert abs(k - 362478.461044) < 1e-5
        for d in legs:
            assert d["kind"] == "FVD" and d["parameters"] == dict(Cd=NOMINAL, K=k, alpha=A)
            a, b = (np.asarray(nodes[str(d[n])]) for n in ("node_i", "node_j"))
            i = "XY".index(d["axis"])
            assert np.allclose(abs(b-a)[[i, 1-i, 2]], [3., 0., 3.8])
            d["cos"] = (b-a)[i] / np.linalg.norm(b-a)
        with (path / "Device_Accepted_Step_History.csv").open(encoding="utf-8-sig") as f:
            cols = next(f).strip().split(",")
            names = ("time_s", "element_tag", "relative_displacement_m",
                     "relative_velocity_m_s", "signed_force_kN")
            raw = np.loadtxt(f, delimiter=",", usecols=[cols.index(n) for n in names])
        assert np.isfinite(raw).all()
        times, tags, u, v, force = raw.reshape(int(m["states"]), len(legs), -1).transpose(2, 0, 1)
        t = times[:, 0]
        assert np.all(times == t[:, None]) and np.all(tags == [d["tag"] for d in legs])
        assert len(set(tags[0])) == len(legs)
        assert t[0] == 0 and np.all(np.diff(t) > 0) and np.all(np.diff(t) <= 0.00250001)
        assert abs(t[-1] + float(m["start_s"]) - float(m["end_s"])) < 1e-7
        assert np.all(u[0] == 0) and np.all(v[0] == 0) and np.all(force[0] == 0)
        yield m | dict(installation_sha256=digest(install)), e, k, legs, t, u, v, force


def speed(f, cd):
    # [REF OpenSees ViscousDamper.cpp] sign(F) * (abs(F) / Cd)**(1/0.4)
    r = f / cd
    return r * abs(r) * np.sqrt(abs(r))


def replay(t, v, cd, k, n):
    """RK4 on each ramp in recorded terminal velocity. Each leg starts with zero force."""
    out = np.zeros((len(t), len(cd), v.shape[1]))
    cd = cd[:, None]
    for i, dt in enumerate(np.diff(t)):
        hk = k * dt / n
        f = out[i]
        dv = (v[i+1] - v[i]) / n
        for j in range(n):
            start = v[i] + j * dv
            mid = start + dv / 2
            a = hk * (start - speed(f, cd))
            b = hk * (mid - speed(f + a / 2, cd))
            c = hk * (mid - speed(f + b / 2, cd))
            d = hk * (start + dv - speed(f + c, cd))
            f = f + (a + 2*b + 2*c + d) / 6
        out[i+1] = f
    assert np.isfinite(out).all()
    return out


def work(t, u, f, cd, k):
    power = f * speed(f, cd)
    dash = ((power[1:] + power[:-1]) * np.diff(t)[:, None] / 2).sum(axis=0)
    terminal = ((f[1:] + f[:-1]) * np.diff(u, axis=0) / 2).sum(axis=0)
    spring = (f[-1]**2 - f[0]**2) / (2*k)
    assert np.all(dash > 0)
    return dash, terminal, spring


def screen(m, e, k, legs, t, u, v, force, groups):
    # A 100-unit grid for both levels and both axes. The unperturbed card is always included.
    cds = np.arange(NOMINAL - 1200, NOMINAL + 1201, 100)
    i0 = int(np.where(cds == NOMINAL)[0][0])
    sim = replay(t, v, cds, k, 2)
    coarse = replay(t, v, cds, k, 1)
    refinement = np.max(abs(sim - coarse))
    assert refinement < .001, "Force changed by at least 1 N on halving the integration step"
    del coarse
    ref = work(t, u, force, NOMINAL, k)
    base = work(t, u, sim[:, i0], NOMINAL, k)
    assert np.allclose([z.sum() for z in ref],
                       [float(e[n]) for n in ("dashpot_kJ", "force_stroke_work_kJ", "spring_kJ")],
                       rtol=1e-9, atol=1e-9)
    err = abs(force - sim[:, i0])
    assert err.max() < .0001 and abs(base[0]/ref[0]-1).max() < 1e-6
    a, b = np.unravel_index(err.argmax(), err.shape)
    travel_gap = np.cumsum((v[1:] + v[:-1]) * np.diff(t)[:, None] / 2, axis=0) - u[1:]
    assert abs(travel_gap).max() < 1e-9
    assert np.allclose([abs(force).max(), 1000*abs(u).max()],
                       [float(e["force_kN"]), float(e["terminal_mm"])], rtol=1e-9, atol=1e-9)
    meta = {n: m[n] for n in ("earthquake", "layout", "direction", "start_s", "end_s")}
    audit = m | dict(devices=len(legs), K_kN_m=k, alpha=A, Cd=NOMINAL,
                     recorded_peak_kN=abs(force).max(), recorded_travel_mm=1000*abs(u).max(),
                     signed_input_kJ=e["input_kJ"], recorded_dashpot_kJ=ref[0].sum(),
                     recorded_dashpot_pct=e["dashpot_pct_input"], replay_dashpot_kJ=base[0].sum(),
                     dashpot_error_pct=100*(base[0].sum()/ref[0].sum()-1),
                     max_leg_work_error_pct=100*abs(base[0]/ref[0]-1).max(),
                     max_force_error_kN=err[a, b], error_leg=legs[b]["tag"],
                     error_record_s=t[a]+float(m["start_s"]), fixed_motion_refinement_max_kN=refinement,
                     max_integrated_velocity_gap_mm=1000*abs(travel_gap).max())
    for level, axis in sorted({(d["storey"], d["axis"]) for d in legs}):
        js = [j for j, d in enumerate(legs) if d["storey"] == level and d["axis"] == axis]
        assert len(js) == (8 if axis == "X" else 12)
        group = [legs[j] for j in js]
        pairs = [[j for j, d in enumerate(group) if d["node_j"] == apex]
                 for apex in sorted({d["node_j"] for d in group})]
        assert all(len(p) == 2 and abs(sum(group[j]["cos"] for j in p)) < 1e-8 for p in pairs)
        left, right = np.array(pairs).T
        ux = u[:, js]
        for index, cd in enumerate(cds):
            f = sim[:, index, :][:, js]
            dash, term, spring = work(t, ux, f, cd, k)
            assert abs(term-dash-spring).max() < .01
            hz = (f[:, left] - f[:, right]) * 3/np.hypot(3, 3.8)
            vert = (f[:, left] + f[:, right]) * 3.8/np.hypot(3, 3.8)
            def peak(y, tags, key):
                row, col = np.unravel_index(abs(y).argmax(), y.shape)
                return {key: abs(y[row, col]), key+"_id": tags[col],
                        key+"_record_s": t[row]+float(m["start_s"])}
            tags = [d["tag"] for d in group]
            nodes = [group[i]["node_j"] for i in left]
            row = meta | dict(level=level, axis=axis, devices=len(js), Cd=int(cd),
                              dashpot_kJ=dash.sum(), terminal_kJ=term.sum(), spring_change_kJ=spring.sum(),
                              max_leg_gap_kJ=abs(term-dash-spring).max())
            row.update(peak(f, tags, "force_kN"))
            row.update(peak(1000*ux, tags, "travel_mm"))
            row.update(peak(1000*(ux-f/k), tags, "implied_dashpot_mm"))
            row.update(peak(hz, nodes, "apex_H_kN"))
            row.update(peak(vert, nodes, "apex_V_kN"))
            row["design_force_kN"] = FORCE_MULT * row["force_kN"]
            row["design_travel_mm"] = TRAVEL_MULT * row["travel_mm"] + RESERVE
            groups[m["layout"], m["direction"], level, axis, int(cd)] = row
    return audit


def designs(layout):
    # Per level 8 X devices and 12 Y devices. Eliminate one Y variable by budget.
    levels = (13, 25) if layout == "M6" else (13,)
    groups = list(product(levels, "XY"))
    values = range(NOMINAL - 1200, NOMINAL + 1201, 100)
    for prefix in product(values, repeat=len(groups)-1):
        split = dict(zip(groups, prefix))
        used = sum((8 if a == "X" else 12)*v for (_, a), v in split.items())
        last, remainder = divmod(20*NOMINAL*len(levels) - used, 12)
        if remainder == 0 and last in values:
            split[groups[-1]] = last
            yield split, max(abs(x-NOMINAL) for x in split.values())


def options(groups, layout):
    out = []
    for split, change in designs(layout):
        row = dict(layout=layout, peak_Cd_change_pct=100*change/NOMINAL,
                   **{f"Cd_{l}{a}": split.get((l, a), "") for l in (13, 25) for a in "XY"})
        for d in DIRECTIONS:
            chosen = [groups[layout, d, l, axis, cd] for (l, axis), cd in split.items()]
            nominal = [groups[layout, d, l, axis, NOMINAL] for l, axis in split]
            budget = sum(r["devices"]*r["Cd"] for r in chosen)
            assert budget == NOMINAL * (40 if layout=="M6" else 20)
            row["sum_Cd"] = budget
            for metric in ("dashpot_kJ", "terminal_kJ", "force_kN", "travel_mm", "implied_dashpot_mm",
                           "design_force_kN", "design_travel_mm", "apex_H_kN", "apex_V_kN"):
                fn = sum if metric.endswith("kJ") else max
                row[d+"_"+metric] = fn(r[metric] for r in chosen)
            row[d+"_gain_pct"] = 100*(row[d+"_dashpot_kJ"]/sum(r["dashpot_kJ"] for r in nominal)-1)
            row[d+"_force_use"] = row[d+"_design_force_kN"]/FORCE_LIMIT
            row[d+"_travel_use"] = row[d+"_design_travel_mm"]/TRAVEL_LIMIT
        row["min_gain_pct"] = min(row[d+"_gain_pct"] for d in DIRECTIONS)
        row["max_use"] = max(row[d+"_"+m+"_use"] for d in DIRECTIONS for m in ("force", "travel"))
        out.append(row)
    return sorted(out, key=lambda r:(-r["min_gain_pct"], r["peak_Cd_change_pct"]))


def shortlist(rows):
    def best(label, predicate):
        pick = next(r for r in rows if r["max_use"] <= .9 and predicate(r))
        return {"option":label} | pick

    def same_axis(r):
        return all(r["Cd_"+i+"X"] == r["Cd_"+i+"Y"] for i in ("13", "25"))

    result = [best("Unchanged", lambda r:r["peak_Cd_change_pct"] == 0),
              best("Within 10 percent", lambda r:r["peak_Cd_change_pct"] <= 10),
              best("Full grid", lambda r:True)]
    if rows[0]["layout"] == "M6":
        base = result[0]
        def unchanged_peaks(r):
            return all(r[d+"_"+m] <= base[d+"_"+m] for d in DIRECTIONS
                       for m in ("force_kN", "apex_H_kN", "apex_V_kN"))
        result += [best("Level only within 10 percent", lambda r:same_axis(r) and r["peak_Cd_change_pct"] <= 10),
                   best("Level only full grid", same_axis),
                   best("No increase in overall peaks", unchanged_peaks)]
    return result


def main(cases, lp, out):
    if not __debug__ or out.is_relative_to(cases) or out.is_relative_to(lp):
        raise ValueError("Use a separate analysis directory and enable Python assertions")
    groups, checks, selected, grid = {}, [], [], []
    for window in windows(cases, lp):
        r = screen(*window, groups)
        print(r["layout"], r["direction"], *(r[n] for n in ("max_force_error_kN", "max_leg_work_error_pct",
              "fixed_motion_refinement_max_kN", "max_integrated_velocity_gap_mm")), flush=True)
        checks.append(r)
    assert len(groups) == 400 and sum(x["devices"] for x in checks) == 160
    for layout in ("M2", "M4", "M6"):
        rows = options(groups, layout)
        assert len(rows) == (4073 if layout == "M6" else 9)
        grid.extend(rows)
        selected.extend(shortlist(rows))
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in (("baseline", checks), ("by_group", list(groups.values())),
                       ("splits", grid), ("shortlist", selected)):
        with (out / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            if name == "splits":
                # Only round the large comparison export, after ranking at full precision.
                writer.writerows({k:format(v, ".9g") if isinstance(v, float) else v for k,v in r.items()}
                                 for r in rows)
            else:
                writer.writerows(rows)
    print(len(grid), "splits compared")


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
