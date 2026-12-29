"""Uniform 55 mm sensitivity on the completed, hash-pinned P36 actions. No solver."""

from pathlib import Path
import csv, sys, json, gzip, collections, os, math, struct, hashlib

if not __debug__:
    raise RuntimeError("Assertions required")
for name in (
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
):
    os.environ[name] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
if os.name == "nt":
    import psutil

    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

root, dest = map(Path, sys.argv[1:3])
frozen = root / "Study36/REVIEW_36"
bounds = root / "Study36/WallStudy/AllStepBounds.json.gz"
expected = {
    "Windows.csv": "db57d83f8a8fc12a2b84927a57a98984cfce0051ec3251393b5fcde1e829fc70",
    "WallTrial.csv": "38fddf14dccba85d8c17676a33688bbe7e3e03fb7da6fc798b100b3539c5030b",
    "WallSources.csv": "2be1e317f746d0bba1bf9cb427b66cd73784e099fc6bc3699cb442544feaa7cb",
    "CompositeCuts.csv": "4cea682c99ac1034024a84271c11706e32860f0ca381b017c782060e8186b345",
    "CutSources.csv": "daa47b9c5d33dbad6c6d6d11a7e5e4bc95b1b81672f1025539917450639fdcfc",
}


def sha(f):
    with f.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as s:
        yield from csv.DictReader(s)


def save(name, data):
    with (dest / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def eq(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-7, abs_tol=1e-6), (a, b)


def score(v, n, m, L, t, fy):
    strength = 0.9 * fy * L * t / 1000.0
    r = 1.0 - 3.0 * (v / strength) ** 2
    assert np.all(r > 0)
    left = strength * np.sqrt(r)
    return np.maximum(
        abs(v) / (0.6 * strength), (n / left) ** 2 + 4000.0 * abs(m) / (L * left)
    )


for f, digest in expected.items():
    assert sha(frozen / f) == digest
assert sha(bounds) == "e5a5c554e1a21455025f33de1f7c3c62e928d212241aadcd89c3a9d038667c32"


def key(r):
    return r["run"], r["pier"], float(r["z_m"])


bound = {key(r): r for r in json.loads(gzip.decompress(bounds.read_bytes()))}
prior = {key(r): r for r in rows(frozen / "CompositeCuts.csv")}
assert len(bound) == len(prior) == 14625 and bound.keys() == prior.keys()
registry = list(rows(frozen / "Windows.csv"))
orig = {
    (r["run"], r["file"].split("/")[-1]): r for r in rows(frozen / "WallSources.csv")
}
trial = {r["run"]: r for r in rows(frozen / "WallTrial.csv")}
pins = {r["run"]: r for r in rows(frozen / "CutSources.csv")}
assert len(registry) == len({r["run"] for r in registry}) == 39
channels = "V_kN N_kN M_kNm V_OUT_kN M_OUT_kNm T_kNm V_PLATE_kN N_PLATE_kN M_PLATE_kNm V_OUT_PLATE_kN M_OUT_PLATE_kNm T_PLATE_kNm".split()
rc_limit = 0.62 * math.sqrt(45)
sources = []


def calc(run):
    name = run["run"]
    ident = {k: run[k] for k in ("layout", "earthquake", "direction", "part", "run")}
    folder = (
        root
        / "Depth650_4000/Cases"
        / run["layout"]
        / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
        / name
    )
    d = folder / "NONLINEAR_RC" / run["direction"]
    ix = d / "Member_History_Index.json"
    history = d / "Member_History.f32"
    wall = d / "Wall_Pier_Section_Forces.json"
    clock = d / ("BaseShear_RoofDisplacement_" + run["direction"] + ".csv")
    assert pins[name]["model_sha256"] == run["model_sha256"]
    assert (
        sha(wall) == pins[name]["sha256"] and sha(ix) == orig[name, ix.name]["sha256"]
    )
    assert sha(folder / "Inputs.json") == run["inputs_sha256"]
    x = json.loads((folder / "Inputs.json").read_bytes())
    assert (
        x["model_sha256"] == run["model_sha256"] and x["plan"]["limit_state"] == "ULS"
    )
    start = x["plan"]["start_s"]
    index = json.loads(ix.read_bytes())
    env = json.loads(wall.read_bytes())
    elapsed = [float(r["time_s"]) for r in rows(clock)]
    assert elapsed[0] == 0 and all(a < b for a, b in zip(elapsed, elapsed[1:]))
    eq(elapsed[-1], env["through_s"])
    assert len(elapsed) == env["samples"] == int(pins[name]["samples"])
    stamps = {struct.pack("<f", t): i for i, t in enumerate(elapsed)}
    assert len(stamps) == len(elapsed)
    (group,) = [a for a in index["groups"] if a["category"] == "PIER"]
    width = len(group["channels"])
    assert width in (7, 9, 12) and group["channels"] == channels[:width]
    assert width - 6 == int(trial[name]["channels"])
    step = index["columns"] * 4
    count, rem = divmod(history.stat().st_size, step)
    assert not rem and count > 1
    a = np.empty((count, 375, width), dtype="<f4")
    ids = []
    digest = hashlib.sha256()
    with history.open("rb") as f:
        for k in range(count):
            row = f.read(step)
            digest.update(row)
            ids.append(stamps[row[:4]])
            a[k] = np.frombuffer(
                row, dtype="<f4", count=width * 375, offset=4 * (group["first"] + 1)
            ).reshape(375, width)
    assert digest.hexdigest() == orig[name, history.name]["sha256"]
    assert (
        ids[0] == 0
        and np.isfinite(a).all()
        and all(i < j for i, j in zip(ids, ids[1:]))
    )
    times = [start + elapsed[k] for k in ids]
    cuts = {f"{c['pier']}@{c['z_m']:g}": c for c in env["cuts"]}
    assert (
        len(cuts) == len(set(group["members"])) == len(group["members"]) == 375
        and set(group["members"]) == cuts.keys()
    )
    sources.append(
        dict(
            **ident,
            model_sha256=run["model_sha256"],
            inputs_sha256=run["inputs_sha256"],
            archive_sha256=run["archive_sha256"],
            member_sha256=digest.hexdigest(),
            index_sha256=sha(ix),
            clock_sha256=sha(clock),
            envelope_sha256=sha(wall),
            start_s=start,
            end_s=start + elapsed[-1],
            signed_states=count,
            accepted_states=len(elapsed),
            plate_channels=width - 6,
        )
    )
    results = []
    for j, tag in enumerate(group["members"]):
        c = cuts[tag]
        k = (name, c["pier"], c["z_m"])
        b = bound.pop(k)
        o = prior.pop(k)
        L = b["L_mm"]
        assert int(o["samples"]) == count and int(o["states"]) == len(elapsed)
        total = a[:, j, 0].astype(float)
        v = a[:, j, 6].astype(float)
        tt = b["total_abs_kN"]
        vm = b["V_abs_kN"]
        eq(tt, max(map(abs, c["shear_kN"])))
        eq(vm, max(map(abs, c["plate_shear_kN"])))
        eq(1.3 * tt / (0.9 * 0.6 * 345 * 36 * L / 1000), o["screen_ratio"])
        eq(float(o["all_step_record_s"]), start + c["peak_shear_time_s"])
        out = dict(
            **ident,
            storey=b["storey"],
            cut=tag,
            width_mm=L,
            channels=width - 6,
            total_abs_kN=tt,
            total_peak_record_s=round(start + c["peak_shear_time_s"], 9),
            exact_signed_row=elapsed.index(c["peak_shear_time_s"]) in ids,
            plate_abs_kN=vm,
            P36_screen=float(o["screen_ratio"]),
        )
        for fy in (345, 335):
            cap = 0.9 * 0.6 * fy * 55 * L / 1000
            out[f"whole_{fy}"] = 1.3 * tt / cap
            out[f"plate_shear_{fy}"] = vm / cap
            sample = upper = when = nv = mv = vv = old = None
            if width >= 9:
                n = a[:, j, 7].astype(float)
                m = a[:, j, 8].astype(float)
                eq(b["N_abs_kN"], max(map(abs, c["plate_vertical_kN"])))
                eq(b["M_abs_kNm"], max(map(abs, c["plate_moment_kNm"])))
                values = score(v, n, m, L, 55, fy)
                idx = int(np.argmax(values))
                sample = float(values[idx])
                when = round(times[idx], 9)
                upper = float(score(vm, b["N_abs_kN"], b["M_abs_kNm"], L, 55, fy))
                assert sample <= upper + 1e-6
                nv, mv, vv = n[idx], m[idx], v[idx]
                if fy == 345:
                    old = float(np.max(score(v, n, m, L, 36, 345)))
            if fy == 345:
                out["P36_sample"] = old
            out.update(
                {
                    f"{x}_{fy}": y
                    for x, y in zip(
                        ("sample", "upper", "record_s", "N_kN", "M_kNm", "V_kN"),
                        (sample, upper, when, nv, mv, vv),
                    )
                }
            )
        rc = rc_floor = rc_time = stress = rc_kN = None
        if o["status"] == "RC_RESOLVED":
            assert c["link_shear_kN"] == [0.0, 0.0]
            delta = total - v
            i = int(np.argmax(abs(delta)))
            rc_time = round(times[i], 9)
            rc_kN = delta[i]
            if "sampled_max_abs_rc_kN" in o:
                eq(abs(rc_kN), o["sampled_max_abs_rc_kN"])
            stress = abs(rc_kN) * 1000 / (0.8 * L * 545)
            if "rc_peak_stress_MPa" in o:
                eq(stress, float(o["rc_peak_stress_MPa"]) * 564 / 545)
            rc = stress / rc_limit
            rc_floor = max(tt - vm, 0) * 1000 / (0.8 * L * 545 * rc_limit)
        else:
            assert o["status"] == "RC_PLUS_LINK"
        out.update(
            rc_status=o["status"],
            rc_sample=rc,
            rc_kN=rc_kN,
            rc_record_s=rc_time,
            rc_MPa=stress,
            rc_peak_lower=rc_floor,
        )
        results.append(out)
    if "p36" in trial[name] and width >= 9:
        eq(max(r["P36_sample"] for r in results), trial[name]["p36"])
    return results


def summarize(data, ident):
    res = dict(
        **ident,
        cuts=len(data),
        missing_NMV=sum(r["sample_345"] is None for r in data),
        unresolved_RC=sum(r["rc_sample"] is None for r in data),
        signed_peak_count=sum(r["exact_signed_row"] for r in data),
    )
    for k in (
        "P36_screen",
        "whole_345",
        "whole_335",
        "plate_shear_345",
        "plate_shear_335",
        "P36_sample",
        "sample_345",
        "sample_335",
        "upper_345",
        "upper_335",
        "rc_sample",
        "rc_peak_lower",
    ):
        valid = [r for r in data if r[k] is not None]
        worst = max(valid, key=lambda r: r[k]) if valid else {}
        res[k] = worst.get(k)
        res[k + "_over"] = sum(r[k] > 1 for r in valid) if valid else None
        res[k + "_cut"] = worst.get("cut")
        res[k + "_run"] = worst.get("run")
    return res


def supplement():
    chi = root / "Study36/ChiChi"
    assert (
        sha(chi / "Latest.csv")
        == "353abba0158a84be43f079ddd62cd5d40b15ab7426c077fc51e4f37dc744246e"
    )
    assert (
        sha(chi / "LatestSources.csv")
        == "0abea1198b2e0eb315180041c5429e9f7cb26567726a1dbf599bf886a99f1231"
    )
    p36 = root / "Depth650_4000"
    recorded = json.loads((p36 / "Build/Verified/window_04_M4.json").read_bytes())
    assert (
        recorded["sha256"]
        == "d31e091fca03a07a7ea4a4bccbe800b3569148f32d54ad2f79d1fc13abc74edd"
    )
    assert (
        recorded["member_sha256"]
        == "0d144d06ca8f2574ca44c99bcca2c76416766fa656f0a8bbfe49578d2073bf5a"
    )
    direct = []
    for r in rows(chi / "Latest.csv"):
        name = r["run"]
        ident = dict(
            layout=r["layout"],
            earthquake=r["motion"],
            direction=r["direction"],
            part="1",
            run=name,
        )
        path = (
            p36
            / "Cases"
            / r["layout"]
            / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
            / name
            / "NONLINEAR_RC/YX"
        )
        hashed = {
            q["file"]: q["sha256"]
            for q in rows(chi / "LatestSources.csv")
            if q["run"] == name
        }
        for f in ("Wall_Pier_Section_Forces.json", "Wall_Coupling_Checks.json"):
            assert sha(path / f) == hashed[f]
        piers = {
            k["pier"]: k
            for k in json.loads((path / "Wall_Coupling_Checks.json").read_bytes())[
                "piers"
            ]
        }
        env = json.loads((path / "Wall_Pier_Section_Forces.json").read_bytes())
        assert len(piers) == 225 and len(env["cuts"]) == 375
        for z in env["cuts"]:
            pier = z["pier"]
            L = piers[pier]["length_mm"]
            split = z["at_peak_shear_kN"]
            eq(split["total"], split["plate"] + split["rc"] + split["link"])
            tt = max(map(abs, z["shear_kN"]))
            eq(tt, abs(split["total"]))
            cap = 0.8 * L * 545 * rc_limit / 1000
            rc = max(map(abs, z["rc_shear_kN"]))
            direct.append(
                dict(
                    **ident,
                    cut=f"{pier}@{z['z_m']:g}",
                    width_mm=L,
                    record_s=round(float(r["start_s"]) + z["peak_shear_time_s"], 9),
                    total_kN=split["total"],
                    plate_kN=split["plate"],
                    rc_kN=split["rc"],
                    link_kN=split["link"],
                    rc_at_total_peak=abs(split["rc"]) / cap,
                    rc_abs_envelope_kN=rc,
                    rc_envelope_ratio=rc / cap,
                )
            )
            if r["layout"] != "M4":
                continue
            k = name, pier, z["z_m"]
            assert k not in prior
            storey = int(
                sum(
                    float(piers[pier]["z_min_m"]) >= i * 4 - 0.2 * (i >= 13) - 1.0e-4
                    for i in range(25)
                )
            )
            bound[k] = dict(
                storey=storey,
                L_mm=L,
                total_abs_kN=tt,
                V_abs_kN=max(map(abs, z["plate_shear_kN"])),
                N_abs_kN=max(map(abs, z["plate_vertical_kN"])),
                M_abs_kNm=max(map(abs, z["plate_moment_kNm"])),
            )
            prior[k] = dict(
                samples=201,
                states=recorded["states"],
                screen_ratio=1.3 * tt / (0.9 * 0.6 * 345 * 36 * L / 1000),
                all_step_record_s=direct[-1]["record_s"],
                status=(
                    "RC_RESOLVED"
                    if z["link_shear_kN"] == [0.0, 0.0]
                    else "RC_PLUS_LINK"
                ),
            )
        if r["layout"] == "M4":
            assert (
                recorded["model"] == r["model_sha256"]
                and recorded["states"] == env["samples"]
            )
            trial[name] = dict(channels=6)
            pins[name] = dict(
                model_sha256=r["model_sha256"],
                sha256=hashed["Wall_Pier_Section_Forces.json"],
                samples=env["samples"],
            )
            orig[name, "Member_History.f32"] = dict(sha256=recorded["member_sha256"])
            orig[name, "Member_History_Index.json"] = dict(
                sha256="54770c4fc53641004ae8bd365bcfca1d205dd2257fb9a049517c27324affc9be"
            )
            extra = calc(
                dict(
                    **ident,
                    model_sha256=r["model_sha256"],
                    inputs_sha256="ef16599afc9abc71ddc815c6233561356d9d42798b504ca162bc94d46715edfc",
                    archive_sha256=recorded["sha256"],
                )
            )
            eq(max(z["P36_screen"] for z in extra), r["screen"])
    assert len(direct) == 750 and len(extra) == 375
    data = list(rows(dest / "Cuts.csv"))
    for z in data:
        for k in (
            "P36_screen",
            "whole_345",
            "whole_335",
            "plate_shear_345",
            "plate_shear_335",
            "P36_sample",
            "sample_345",
            "sample_335",
            "upper_345",
            "upper_335",
            "rc_sample",
            "rc_peak_lower",
        ):
            z[k] = float(z[k]) if z[k] else None
        z["exact_signed_row"] = z["exact_signed_row"] == "True"
    assert len(data) == 14625 and len({(r["run"], r["cut"]) for r in data}) == 14625
    data.extend(extra)
    totals = [
        summarize([r for r in data if r["layout"] == m], {"layout": m})
        for m in sorted({r["layout"] for r in data})
    ]
    totals.append(summarize(data, {"layout": "ALL"}))
    windows = list(rows(dest / "Windows.csv")) + [
        summarize(
            extra,
            {
                k: extra[0][k]
                for k in ("layout", "earthquake", "direction", "part", "run")
            },
        )
    ]
    assert len({r["run"] for r in windows}) == 40
    save("M4_YX", extra)
    save("Direct", direct)
    save("Sources40", list(rows(dest / "Sources.csv")) + sources)
    save("Windows40", windows)
    save("Layouts40", totals)
    print({k: v for k, v in totals[-1].items() if not k.endswith(("_run", "_cut"))})
    print(max(direct, key=lambda z: z["rc_envelope_ratio"]))


if len(sys.argv) == 4:
    assert sys.argv[3] == "supplement"
    supplement()
    sys.exit()

allcuts = []
windows = []
for run in registry:
    sub = calc(run)
    allcuts.extend(sub)
    windows.append(
        summarize(
            sub,
            {k: run[k] for k in ("layout", "earthquake", "direction", "part", "run")},
        )
    )
    print("Checked", run["run"], flush=True)
assert not bound and not prior
layouts = [
    summarize([r for r in allcuts if r["layout"] == m], {"layout": m})
    for m in sorted({r["layout"] for r in allcuts})
]
layouts.append(summarize(allcuts, {"layout": "ALL"}))
assert (
    len(layouts) == 8
    and layouts[-1]["missing_NMV"] == 2250
    and layouts[-1]["unresolved_RC"] == 5850
)
dest.mkdir(parents=True, exist_ok=True)
for name, data in [
    ("Cuts", allcuts),
    ("Windows", windows),
    ("Layouts", layouts),
    ("Sources", sources),
]:
    save(name, data)
print(layouts[-1])
