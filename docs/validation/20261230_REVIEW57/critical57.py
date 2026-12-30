"""Select one previously observed short building window per layout for T3 validation.
[REF docs/source/docs/validation/20261230_REVIEW57/critical57.py.md]
[REF ../20261230_REVIEW52/README.md, ../20261230_REVIEW51/README.md]

Rank the 48 P36 jobs by highest reported numerical member screen within each
layout. Independent checks retain the other nine closed windows on separate
assemblies. Each layout's first choice must remain first when these are added
as a sensitivity. Use the largest mean peak across all seven layouts for a
common motion. Blank rank means no comparable P36 building interval. Keep
gaps, above-unity comparisons, interrupted and axial sensitivity identities.
Full-duration reduced-frame FVD values are independent context per event and
axis across all three factors at Cd 5200. They cannot rank a short window,
locate a peak within either part or establish the T3 response.

Run from the repository root with the destination directory, or add --verify
to compare an existing Critical57.csv. No model setup, analysis or dispatch.
"""

import argparse
import csv
import hashlib
import io
import math
import os
from collections import defaultdict
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[3]
REV = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
HASHES = {
    "REVIEW_46/ComparisonPlan": "12a27be9bd632ed5dc197ea3bb35c4438f1ebb1170586e2f732a950bee380514",
    "REVIEW_45/ReviewChecks": "90f331ee4a6b27f56274602c66885431970f6a8675525ad9cbdc57a1f457fa0d",
    "REVIEW_52/Windows": "7f9c61b8a787fd41cebd6baa023a5bce9167d96e36c6d88cf51d1094ed0da74b",
    "T1_INTERACTION/ClosedChecks": "4708864b0211bb273d4587296e6c14d780b96876456bfc1d9f048189d4484bfa",
    "REVIEW_52/ClosedChecks": "7747930a84c52e81d7b69a2014b37815eaec44752f5c18823646de551d2b69a7",
    "REVIEW_45/L5Checks": "3a90caf77c82ebeff99f16c95c47db710eab4d5c10dccbef89fa92a5c51cb21e",
    "REVIEW_48/L5Checks": "d18e7c8949ae606d6af799ed12d6d6d0447cdf429376bab0b7b5632a3c4bf272",
    "REVIEW_45/L5CutSummary": "960d108d9bdbebcf869218d7dcdcc49d2ea40aff29df7b3f227e82864ed5d145",
    "REVIEW_48/L5CutSummary": "e32b2374d1af3d5f4343367a72d5125a5493c7ced4cec7352cc9cfbde68549ff",
    "FVD_T1/Motions": "4cb787822ecc5948ed9000eb6023c7b11ac6d56495551f81e0ab5742b99d81e1",
    "FVD_M246/Selected": "eca1ab279b616f1295ee34fc7bd2b6ad4e3fee9553ea180d806302b331ce782f",
}


def require(test, what):
    if not test:
        raise ValueError(what)


def rows(name):
    raw = (REV / (name + ".csv")).read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == HASHES[name], name)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def motion(r):
    return r["event"], r["axis"], int(r["part"])


def screens():
    jobs = rows("REVIEW_52/Windows")
    require(len(jobs) == len({w["job"] for w in jobs}) == 62, "identity")
    legacy = {w["run"]: w for w in jobs if w["variant"] == "P36"}
    checks = defaultdict(list)
    for r in rows("REVIEW_45/ReviewChecks"):
        if r["method"] == "NLTHA":
            w = legacy[r["run"]]
            require(
                r["layout"] == w["layout"]
                and r["model_sha256"] == w["model_sha256"]
                and (r["earthquake"], r["direction"], int(r["part"])) == motion(w),
                w["run"],
            )
            checks[w["job"]].append(r)
    for n in ("T1_INTERACTION", "REVIEW_52"):
        for r in rows(n + "/ClosedChecks"):
            checks[r["job"]].append(r)
    for n in ("REVIEW_45", "REVIEW_48"):
        (summary,) = rows(n + "/L5CutSummary")
        for r in rows(n + "/L5Checks"):
            require(
                r["model_sha256"] == summary["model_sha256"]
                and r["source"] == summary["job"],
                n,
            )
            checks[r["source"]].append(r)
        for field in ("pier", "plate", "storey"):
            checks[summary["job"]].append(
                {
                    "role": "Screen",
                    "ratio": summary[field + "_screen"],
                    "key": "signed_" + field,
                }
            )
    require(
        len(legacy) == 48
        and set(checks) == {w["job"] for w in jobs if w["status"] == "Closed interval"}
        and len(checks) == 57,
        "building coverage",
    )
    for w in jobs:
        if w["job"] in checks:
            rr = checks[w["job"]]
            sc = [r for r in rr if r["role"] == "Screen"]
            require(
                len(rr) == int(w["checks"])
                and len(sc) == int(w["screens"])
                and all(math.isfinite(float(r["ratio"])) for r in sc),
                w["job"],
            )
            peak = max(sc, key=lambda r: float(r["ratio"]))
            w.update(
                peak=float(peak["ratio"]),
                kind=peak["key"],
                storey=peak.get("storey", ""),
                member=peak.get("object", ""),
            )
    return jobs


def reduced():
    context = defaultdict(dict)
    for source, field in (("FVD_T1/Motions", "T1"), ("FVD_M246/Selected", "earlier")):
        for row in rows(source):
            if float(row.get("Cd", row.get("cd"))) != 5200:
                continue
            key = row["layout"], row["event"], row.get("axis", row.get("orientation"))
            q = context[key]
            for metric, original in (
                ("force_kN", "force_kN"),
                ("stroke_mm", "piston_mm" if field == "T1" else "stroke_mm"),
            ):
                column = "reduced_" + field + "_full_" + metric
                q[column] = max(q.get(column, 0), float(row[original]))
    require(
        len(context) == 48 and all(len(v) == 4 for v in context.values()),
        "FVD coverage",
    )
    return context


def ranked():
    plan = [r for r in rows("REVIEW_46/ComparisonPlan") if r["trial"] == "A"]
    clocks = {motion(r): r for r in plan}
    require(len(plan) == len(clocks) == 19, "clock set")
    jobs = screens()
    context = reduced()
    groups = defaultdict(list)
    for w in jobs:
        key = motion(w)
        t = clocks[key]
        require(
            all(
                float(w[a]) == float(t[b])
                for a, b in (("start_s", "start_s"), ("length_s", "duration_s"))
            ),
            w["job"],
        )
        groups[w["layout"], key].append(w)
    baseline = {(w["layout"], motion(w)): w for w in jobs if w["variant"] == "P36"}
    require(len(baseline) == 48, "unique P36 jobs")
    means = {}
    for k in clocks:
        vals = [w["peak"] for (_, key), w in baseline.items() if key == k]
        if len(vals) == 7:
            means[k] = sum(vals) / 7
    require(len(means) == 6, "complete matched motion set")
    common = max(means, key=means.get)
    output = []
    for i in range(7):
        layout = f"M{i}"
        order = sorted(
            (k for m, k in baseline if m == layout),
            key=lambda k: -baseline[layout, k]["peak"],
        )
        closed = [w for w in jobs if w["layout"] == layout and "peak" in w]
        require(
            motion(max(closed, key=lambda w: w["peak"])) == order[0],
            "revised checks change selection",
        )
        for k in order + [q for q in clocks if q not in order]:
            b = baseline.get((layout, k), {})
            extra = [
                w for w in groups[layout, k] if w["variant"] != "P36" and "peak" in w
            ]
            excluded = [w for w in groups[layout, k] if "peak" not in w]
            ctx = context.get((layout, k[0], k[1]), {})
            output.append(
                {
                    "layout": layout,
                    "event": k[0],
                    "axis": k[1],
                    "part": k[2],
                    **{c: clocks[k][c] for c in ("start_s", "duration_s", "end_s")},
                    "rank": order.index(k) + 1 if b else "",
                    "selected": int(k == order[0]),
                    "common": int(k == common),
                    "seven_mean_screen": means.get(k, ""),
                    "basis": "P36 building screen"
                    if b
                    else "No comparable P36 building window",
                    **{
                        "P36_" + c: b.get(c, "")
                        for c in (
                            "peak",
                            "kind",
                            "storey",
                            "member",
                            "screens",
                            "over",
                            "references_above",
                            "gaps",
                            "job",
                            "run",
                            "model_sha256",
                        )
                    },
                    "other_closed": len(extra),
                    "other_evidence": " | ".join(
                        f"{w['job']} {w['kind']} {w['peak']:.8f} refs {w['references_above']} gaps {w['gaps']}"
                        for w in extra
                    ),
                    "excluded": " | ".join(
                        w["job"] + " " + w["status"] for w in excluded
                    ),
                    **{
                        "reduced_" + model + "_full_" + measure: ctx.get(
                            "reduced_" + model + "_full_" + measure, ""
                        )
                        for model in ("T1", "earlier")
                        for measure in ("force_kN", "stroke_mm")
                    },
                    "scope": "Prior short windows. Reduced peaks span the entire motion. T3 response unverified.",
                }
            )
    require(
        len(output) == 133
        and sum(r["selected"] for r in output) == sum(r["common"] for r in output) == 7,
        "selection",
    )
    return output


if __name__ == "__main__":
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    else:
        os.nice(15)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    out = ranked()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(out[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
    file = args.directory / "Critical57.csv"
    if args.verify:
        require(file.read_text(encoding="utf-8") == buf.getvalue(), file)
    else:
        with file.open("x", encoding="utf-8", newline="") as f:
            f.write(buf.getvalue())
    for r in out:
        if r["selected"]:
            print(r["layout"], r["event"], r["axis"], r["P36_kind"], r["P36_peak"])
