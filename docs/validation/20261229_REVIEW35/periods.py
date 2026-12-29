"""Verify the seven sets of 25 floor actions offline, preserving target and parent identity."""

import csv, hashlib, io, json, math, os, sys
from pathlib import Path
from collections import Counter, defaultdict

if not __debug__:
    raise ValueError("Enable assertions")
if os.name == "nt":
    import psutil

    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
top = Path.cwd()
archive = top / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
out = top.parent / "outputs"
run = out / "Study35"
source = out / "Study28/Preview50"


def rows(path):
    return list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8-sig"))))


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def same(x, y):
    assert math.isclose(float(x), float(y), rel_tol=2e-8, abs_tol=1e-8), (x, y)


def save(path, values):
    with path.open("x", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(values[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(values)


def build():
    p = []
    floor = []
    masses = []
    audit = rows(run / "Audit/Preview50.csv")
    assert len(audit) == 7
    for r in audit:
        key = r["layout"]
        case = source / "Cases" / key
        receipt = source / "Build" / ("Solved" + key + ".json")
        assert sha(receipt) == r["progress_sha256"]
        solved = json.loads(receipt.read_bytes())
        assert solved["status"] == "FINISHED" and len(solved["jobs"]) == 13
        export = case / "OpenSees_Complete_Export_Report_V118.json"
        data = json.loads(export.read_bytes())
        w = data["active_horizontal_seismic_weight_kN"]
        same(data["story_ledger_active_weight_kN"], w)
        sw = data["total_seismic_weight_including_fixed_nodes_kN"]
        tw = float(r["gravity_kN"])
        same(tw, r["rz_kN"])
        same(tw - 0.70 * 46080 - 720, sw)
        assert 0 < w < sw < tw
        masses.append(
            dict(
                layout=key,
                DL_LL_kN=tw,
                support_Rz_kN=r["rz_kN"],
                live_general_kN=46080,
                roof_live_kN=720,
                seismic_preload_kN=sw,
                restrained_kN=sw - w,
                active_kN=w,
                export_sha256=sha(export),
                model_sha256=solved["model_sha256"],
            )
        )
        for state in ("ULS", "SLS"):
            (file,) = case.glob(
                "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/RAYLEIGH_"
                + state
                + "/Rayleigh_Check.json"
            )
            obj = json.loads(file.read_bytes())
            assert obj["agrees"] and obj["state"] == state
            assert (
                obj["model_sha256"] == r["model_sha256"] == solved["model_sha256"]
                and obj["config_sha256"] == solved["config_sha256"]
            )
            for axis in "XY":
                c = obj["axes"][axis]
                table = c["floors"]
                assert [i["Storey"] for i in table] == list(range(1, 26))
                meta = dict(layout=key, state=state, axis=axis)
                z = u = v = 0
                for row in table:
                    st = row["Storey"]
                    z += 3.8 if st in (13, 25) else 4.0
                    same(z, row["Height m"])
                    W, F, d = [row[k] for k in ("Wi kN", "Fi kN", "di m")]
                    a = W * d * d
                    b = F * d
                    same(a, row["Wi di² kN m²"])
                    same(b, row["Fi di kN m"])
                    u += a
                    v += b
                    floor.append(dict(**meta, storey=st, z_m=z, W_kN=W, F_kN=F, d_m=d))
                same(sum(i["Wi kN"] for i in table), w)
                t = 2 * math.pi * math.sqrt(u / (9.81 * v))
                e = c["empirical_s"]
                cap = 1.25 * e
                same(t, c["rayleigh_s"])
                same(t, c["saved_esm_rayleigh_s"])
                same(cap, c["limit_s"])
                same(min(t, cap), c["adopted_s"])
                p.append(
                    dict(
                        **meta,
                        empirical_s=e,
                        cap_s=cap,
                        rayleigh_s=t,
                        used_s=min(t, cap),
                        governs="Cap" if t > cap else "Rayleigh",
                        sum_Wd2=u,
                        sum_Fd=v,
                        model_sha256=r["model_sha256"],
                        source_sha256=sha(file)
                    )
                )
    for axis in "XY":
        assert len({r["empirical_s"] for r in p if r["axis"] == axis}) == 1
    joints = rows(archive / "REVIEW_33/JointProjections.csv")
    start = rows(run / "Index/TrialF.csv")
    labels = {(r["beam"], r["zone"]): r for r in start}
    assert len(labels) == 184 and len({r["beam"] for r in start}) == 66
    grouped = defaultdict(list)
    for r in joints:
        grouped[r["node"]].append(r)
    checks = []
    for node, g in sorted(grouped.items(), key=lambda q: int(q[0])):
        pairs = {(t["beam"], t["zone"]) for t in g}
        levels = {labels[k]["level_m"] for k in pairs}
        assert len(levels) == 1
        mins = lambda k: min((float(t[k]) for t in g if t[k]), default="")
        checks.append(
            dict(
                node=node,
                level_m=levels.pop(),
                beams=" / ".join(sorted({b for b, z in pairs}, key=int)),
                column_pairs=sum(t["other"] == "Column below" for t in g),
                beam_pairs=sum(t["other"] == "Crossing beam" for t in g),
                no_column_ends=sum(t["other"] == "No column below" for t in g),
                centre_gap_mm=mins("centre_gap_mm"),
                flush_gap_mm=mins("top_flush_gap_mm"),
                status="HELD",
            )
        )
    assert len(checks) == 54 and sum(r["no_column_ends"] for r in checks) == 26
    assert sum(r["column_pairs"] + r["beam_pairs"] for r in checks) == 176
    return [
        ("Periods", p),
        ("FloorActions", floor),
        ("Weight", masses),
        ("Joints", checks),
    ]


if __name__ == "__main__":
    tables = build()
    dest = Path(sys.argv[1])
    dest.mkdir()
    for k, v in tables:
        save(dest / (k + ".csv"), v)
        print(k, len(v))
