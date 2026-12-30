"""One Kocaeli M5 XY L5R40 trial. Hold signed constituent forces fixed for all alternatives.

Run from the application root using a single-threaded Python -B. Reads only
completed, digest-bound sources. No solver, dispatcher or publisher calls.
"""
from pathlib import Path
import csv
import hashlib
import io
import json
import math
import os
import sys

if not __debug__:
    raise ValueError("Verification requires enabled assertions")
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
import numpy as np

JOB = "L5R40_M5_Kocaeli_XY_ULS_1"
OPTIONS = ("L5R40", "Uniform55", "PlateOnly", "Uniform80", "M55Check", "Grade600", "Wall46")
FY, FYV = 345., 550.
BASE = Path.cwd().parent / "outputs"
DEST = BASE / "Study46" / "Wall"
SOURCES = []


def verified(path, expected):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    assert digest == expected, path.name
    SOURCES.append(dict(path=path.relative_to(BASE).as_posix(), bytes=path.stat().st_size, sha256=digest))
    return path


def doc(path, expected):
    return json.loads(verified(path, expected).read_bytes())


def rows(path, expected):
    with verified(path, expected).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sources():
    SOURCES.clear()
    root = BASE / "Study42" / "Trials" / "Runs" / JOB
    finish = doc(root / "Finished.json", "e5cf8774453a0694463fea004cf540ece2c5ea280afe955ba42c98a1d7b1b37f")
    run = root / finish["run"]
    assert run.resolve() == root / JOB.removeprefix("L5R40_")
    gate = finish["gate"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["accepted_states"] == 3161 and gate["accepted_channels_finite"] and gate["time_monotonic"]
    ident = doc(root / "Identity.json", finish["identity_sha256"])
    assert ident["job"]["id"] == JOB and ident["job"]["plate_schedule_mm"] == [55]*5 + [36]*20
    result = doc(run / "Completed.json", finish["completed_sha256"])
    assert gate == result["summary"]["cases"][0]["completion_gate"]
    design = doc(run / "Reinforcement_Design.json", "6f4a9027f7b765b29d490d68a865c7227b8d378247956d145cabceaf487bc6af")
    assert design["model_sha256"] == ident["job"]["model_sha256"] and design["steel_fy_MPa"] == FYV
    assert design["mechanical_frame_sha256"] == ident["job"]["frame_sha256"]
    signed = run / "SignedCuts"
    receipt = doc(signed / "Receipt.json", "b75084740a6d7021204aa6ff7f4a6e52906cfd4048dae4f2c9f8f8c2c68de82b")
    assert receipt["identity"] == ident["binding"] and receipt["identity"]["start_s"] == 2.125
    assert receipt["channels"][6:9] == ["V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm"]
    assert receipt["channels"][::6] == ["V_kN", "V_PLATE_kN", "RC_V_kN", "LINK_V_kN"]
    assert receipt["data_sha256"] == finish["signed"]["data_sha256"]
    f = verified(signed / "Actions.f64", receipt["data_sha256"])
    assert f.stat().st_size == 3161*72008
    x = np.memmap(f, mode="r", dtype="<f8").reshape(3161, 9001)
    clock_file = run / "NONLINEAR_RC" / "XY" / "BaseShear_RoofDisplacement_XY.csv"
    c = rows(clock_file, "995327337f19ccb3d742a96247cd7c84b35e7bff9d7416b1479b986ad0ea72e1")
    t = np.array([float(r["time_s"]) for r in c])
    assert np.array_equal(t, x[:, 0]) and np.all(np.diff(t) > 0.) and abs(t[-1]-7.5) < 1e-8
    audit = BASE / "Study45" / "CutCheck" / JOB
    cuts = rows(audit / "Cuts.csv", "54ab9b6393e068e80716bb247bd0777d768b3fb04c1a855e30385bb1861fef91")
    floors = rows(audit / "Floors.csv", "9caa63b73f3d31c17d0964c433939ad8f73af2f54342b33102d06dbf51c63266")
    assert len(cuts) == 375 and [[r["pier"], float(r["z_m"])] for r in cuts] == receipt["cuts"]
    walls = {w["pier"]: w for w in design["walls"]}
    assert len(walls) == 225 and set(walls) == {r["pier"] for r in cuts}
    assert len(floors) == len({(r["storey"], r["axis"]) for r in floors}) == 50
    return t + 2.125, x[:, 1:].reshape(-1, 375, 24), cuts, floors, walls


def section(wall, s, name):
    """Conserve gross thickness. Both mesh areas are per unit web length, two faces."""
    assert name in OPTIONS and 1 <= s <= 25
    old = 55 if s <= 5 else 36
    assert wall["plate_mm"] == old and wall["net_mm"] == 600-old and wall["fck_MPa"] == 45
    gross, grade, steel = 600, 45, old
    web, hor = wall["web_bars"], wall["horizontal_bars"]
    if name == "Uniform55":
        steel = 55
    if name == "Uniform80":
        steel = 80
    if name in ("PlateOnly", "M55Check", "Grade600", "Wall46") and s <= 3:
        steel = 80
    if name in ("Wall46", "M55Check", "Grade600") and s <= 13:
        hor = [20., 100.]
    if name == "Grade600":
        grade = 80 if s <= 13 else 50
    if name == "M55Check":
        gross, grade = (700, 55) if s <= 13 else (650, 45)
    if name == "Wall46":
        gross = 700 if s <= 13 else 650
        if s <= 13 and wall["pier"].startswith("Y12_"):
            gross, web = 800, [12., 100.]
    length = wall["length_mm"]
    density = lambda pair: math.pi * pair[0]**2 / (2 * pair[1])
    before = density(wall["web_bars"])
    web_length = length - (2 * wall["end_zone_mm"] if wall["end_bars"] else 0)
    assert web_length > 0 and density(web) >= before and density(hor) >= density(wall["horizontal_bars"])
    vertical = wall["vertical_steel_mm2"] + web_length * (density(web) - before)
    assert min(density(web), density(hor), vertical / length) >= .0025 * gross
    assert gross > steel and gross * length == steel * length + (gross-steel)*length
    return dict(gross_mm=gross, net_mm=gross-steel, plate_mm=steel, fck_MPa=grade,
                vertical_mm2=vertical, web_dia_mm=web[0], web_spacing_mm=web[1],
                horizontal_dia_mm=hor[0], horizontal_spacing_mm=hor[1], length_mm=length)


def interaction(x, T, L):
    """Project elastic_use convention with absolute shear and a same-state rectangular section."""
    v, n, m = x[:, 6:9].T
    capacity = .9 * .6 * FY * T * L / 1000
    remaining = 1 - 3 * (1000 * v / (.9 * FY * T * L))**2
    assert np.all(remaining > 0), "Shear exhausted the in-plane reference surface"
    stress = .9 * FY * np.sqrt(remaining)
    score = np.maximum(abs(v) / capacity, (1000*n / (stress*T*L))**2 + abs(m)*4e6 / (stress*T*L**2))
    i = int(np.argmax(score))
    return dict(NMV=float(score[i]), NMV_step=i, plate_V_ratio=np.max(abs(v))/capacity,
                pier_ratio=1.3*np.max(abs(x[:, 0]))/capacity, capacity_kN=capacity)


def net_rc(sec, force):
    """Unamplified net-shell stress and horizontal mesh reference. Gross mesh minimum retained."""
    t, L, grade = sec["net_mm"], sec["length_mm"], sec["fck_MPa"]
    spacing, diameter = sec["horizontal_spacing_mm"], sec["horizontal_dia_mm"]
    stress = force*1000 / (.8 * L * t)
    limit = .62 * math.sqrt(grade)
    minimum_net = force * 1000 / (.8 * L * limit)
    supplied = math.pi * diameter**2 / 2
    need = None
    if stress < limit:
        pt = 100 * sec["vertical_mm2"] / (L * t)
        beta = max(.8 * grade / (6.89 * pt), 1.)
        tc = .85 * math.sqrt(.8 * grade) * (math.sqrt(1 + 5 * beta)-1) / (6 * beta)
        need = max(.0025 * sec["gross_mm"] * spacing,
                   (stress - tc) * t * spacing / (.87 * FYV))
    return dict(RC=stress/limit, stress_MPa=stress, limit_MPa=limit, net_must_exceed_mm=minimum_net,
                RC_flag=stress >= limit, mesh_needed_mm2=need, mesh_provided_mm2=supplied,
                mesh_ratio=need/supplied if need is not None else None)


def evaluate():
    t, data, cuts, floors, walls = sources()
    results = {opt: [] for opt in OPTIONS}
    flags = []
    for j, cut in enumerate(cuts):
        x = data[:, j].copy()
        assert np.isfinite(x).all()
        np.testing.assert_allclose(x[:, :6], x[:, 6:12]+x[:, 12:18]+x[:, 18:24], rtol=1e-10, atol=1e-6)
        name, level = cut["pier"], int(cut["storey"])
        ir = int(np.argmax(abs(x[:, 12])))
        force = abs(x[ir, 12])
        assert force == float(cut["rc_peak_abs_kN"])
        steel = {}
        for opt in OPTIONS:
            sec = section(walls[name], level, opt)
            T = sec["plate_mm"]
            if T not in steel:
                steel[T] = interaction(x, T, sec["length_mm"])
            r = dict(option=opt, cut=cut["cut"], pier=name, storey=level, **sec, **steel[T],
                     **net_rc(sec, force), RC_step=ir)
            results[opt].append(r)
        b = results["L5R40"][-1]
        a = results["Wall46"][-1]
        for k, key in (("RC","RC_stress_reference"), ("NMV","NMV_reference"),
                       ("pier_ratio","pier_screen"), ("plate_V_ratio","plate_screen")):
            assert math.isclose(float(cut[key]), b[k], rel_tol=1e-11)
        assert b["RC_flag"] == (cut["rc_reference_status"] == "AT_OR_ABOVE_STRESS_REFERENCE")
        for key, over in (("RC", b["RC_flag"]), ("NMV", b["NMV"]>1)):
            if not over:
                continue
            step = b[key + "_step"]
            v = x[step]
            flags.append(dict(storey=level, cut=cut["cut"], criterion=key,
                baseline=b[key], baseline_step=step, record_s=t[step],
                total_V_kN=v[0], RC_V_kN=v[12], link_V_kN=v[18], plate_V_kN=v[6],
                plate_N_kN=v[7], plate_M_kNm=v[8],
                plate_only=results["PlateOnly"][-1][key], candidate=a[key],
                candidate_peak_record_s=t[a[key+"_step"]], candidate_gross_mm=a["gross_mm"],
                candidate_plate_mm=a["plate_mm"], candidate_net_mm=a["net_mm"],
                candidate_RC_mesh=a["mesh_ratio"]))
    return results, floors, flags, t, data


def summary(group, floors):
    names = {r["pier"]:r for r in group}
    assert len(names) == 225
    score = []
    for f in floors:
        cap = sum(r["capacity_kN"] for r in names.values()
                  if r["storey"] == int(f["storey"]) and r["pier"].startswith(f["axis"]))
        assert cap > 0
        use = 1.3 * abs(float(f["V_kN"])) / cap
        if group[0]["option"] == "L5R40":
            assert math.isclose(use, float(f["storey_screen"]), rel_tol=1e-12)
        score.append(use)
    def volume(field):
        return math.fsum(r[field]*r["length_mm"]*(3.8 if r["storey"] in (13,25) else 4)/1e6
                         for r in names.values())
    assert math.isclose(volume("net_mm")+volume("plate_mm"), volume("gross_mm"))
    out = dict(option=group[0]["option"], plate_m3=volume("plate_mm"), RC_m3=volume("net_mm"),
               RC_flags=sum(r["RC_flag"] for r in group), NMV_flags=sum(r["NMV"]>1 for r in group),
               mesh_open=sum(r["mesh_ratio"] is None for r in group),
               mesh_above=sum((r["mesh_ratio"] or 0)>1 for r in group), storey_max=max(score))
    for key in ("RC", "NMV", "mesh_ratio", "pier_ratio", "plate_V_ratio"):
        worst = max(group, key=lambda r: r[key] or 0.)
        out[key+"_max"] = worst[key]
        out[key+"_cut"] = worst["cut"]
    return out


def by_storey(base, candidate, data):
    report = []
    for level in range(1, 26):
        ids = [j for j, r in enumerate(base) if r["storey"] == level]
        assert len(ids) == 15
        b = [base[j] for j in ids]
        a = [candidate[j] for j in ids]
        key = lambda rows, k: max(rows, key=lambda r:r[k])
        rb, mb = key(b, "RC"), key(b, "NMV")
        ra, ma = key(a, "RC"), key(a, "NMV")
        lower, upper = b[0]["plate_mm"], a[0]["plate_mm"]
        def exceeds(T):
            return any(interaction(data[:, j], T, base[j]["length_mm"])["NMV"] > 1 for j in ids)
        assert not exceeds(upper)
        while lower < upper:
            mid = (lower + upper) // 2
            if exceeds(mid):
                lower = mid + 1
            else:
                upper = mid
        assert not exceeds(lower)
        if lower > b[0]["plate_mm"]:
            assert exceeds(lower-1)
        report.append(dict(storey=level, RC_flags=sum(r["RC_flag"] for r in b), NMV_flags=sum(r["NMV"]>1 for r in b),
            baseline_RC=rb["RC"], baseline_RC_cut=rb["cut"], baseline_NMV=mb["NMV"], baseline_NMV_cut=mb["cut"],
            net_M45_must_exceed_mm=rb["net_must_exceed_mm"], plate_min_nonreducing_mm=lower,
            candidate_Y12_gross_mm=next(r["gross_mm"] for r in a if r["pier"].startswith("Y12_")),
            candidate_other_gross_mm=min(r["gross_mm"] for r in a), candidate_plate_mm=a[0]["plate_mm"],
            candidate_RC=ra["RC"], candidate_RC_cut=ra["cut"], candidate_NMV=ma["NMV"], candidate_NMV_cut=ma["cut"],
            candidate_mesh=max(r["mesh_ratio"] for r in a)))
    return report


def output(name, table, verify):
    f = DEST / name
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    payload = stream.getvalue().encode("utf8")
    if verify or f.exists():
        assert payload == f.read_bytes(), name
    else:
        with f.open("xb") as fp:
            fp.write(payload)


def governing(results, t, data):
    """Signed L5 forces at each option's own governing comparison instant."""
    table = []
    for opt, group in results.items():
        criteria = [(key, max(range(len(group)), key=lambda j:group[j][key]))
                    for key in ("RC", "NMV", "mesh_ratio") if all(r[key] is not None for r in group)]
        if opt == "PlateOnly":
            criteria.extend(("new_RC", j) for j, r in enumerate(group)
                            if r["RC_flag"] and not results["L5R40"][j]["RC_flag"])
        for key, j in criteria:
            r = group[j]
            ix = r["NMV_step" if key == "NMV" else "RC_step"]
            v = data[ix, j]
            table.append(dict(option=opt, criterion=key, ratio=r["RC" if key == "new_RC" else key],
                cut=r["cut"], storey=r["storey"], step=ix, record_s=t[ix], gross_mm=r["gross_mm"],
                plate_mm=r["plate_mm"], net_mm=r["net_mm"], fck_MPa=r["fck_MPa"],
                total_V_kN=v[0], RC_V_kN=v[12], link_V_kN=v[18], plate_V_kN=v[6],
                plate_N_kN=v[7], plate_M_kNm=v[8]))
    return table


def main(verify=False):
    results, floors, flags, t, data = evaluate()
    totals = [summary(results[opt], floors) for opt in OPTIONS]
    assert len(flags) == 45 and totals[0]["RC_flags"] == 34 and totals[0]["NMV_flags"] == 11
    assert len({f["cut"] for f in flags}) == 45
    assert math.isclose(totals[0]["plate_m3"],134.8304)
    base, candidate = results["L5R40"], results["Wall46"]
    storeys = by_storey(base, candidate, data)
    assert [r["plate_min_nonreducing_mm"] for r in storeys[:3]] == [74, 65, 58]
    trial = totals[-1]
    assert trial["RC_flags"] == trial["NMV_flags"] == trial["mesh_open"] == trial["mesh_above"] == 0
    assert max(trial[k+"_max"] for k in ("plate_V_ratio","pier_ratio","mesh_ratio","RC","NMV"))<1
    assert trial["storey_max"] < 1
    rounding = max(results["M55Check"],key=lambda r:r["RC"])
    assert rounding["RC_flag"] and 1 < rounding["RC"] < 1.0005
    assert rounding["cut"] == "Y12_Z48-51.8_X6-12@48"
    assert DEST.resolve() == DEST
    if not verify:
        DEST.mkdir(parents=True, exist_ok=True)
    for name, table in (("Alternatives.csv",totals),("Storeys.csv",storeys),("Critical.csv",flags),
                        ("Governing.csv",governing(results,t,data)),("Sources.csv",SOURCES)):
        output(name, table, verify)
    print("One completed M5 Kocaeli XY window. 3161 states, 375 cuts, 225 piers and 50 storey directions.")
    for item in totals:
        print(item["option"], "RC flags", item["RC_flags"], "NMV flags", item["NMV_flags"],
              "RC", item["RC_max"], "NMV", item["NMV_max"], "mesh", item["mesh_ratio_max"])


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("wall46.py [--check]")
    main(bool(sys.argv[1:]))
