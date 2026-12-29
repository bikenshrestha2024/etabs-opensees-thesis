"""Replay the private Study34C channel audit from the repository root into an isolated study folder."""

from pathlib import Path
import sys, os, hashlib, json, csv, collections
import psutil, re

psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in [
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
]:
    os.environ[key] = "1"
import shutil, subprocess, gzip, io, math

out = Path("../outputs")
p = out / "Depth650_4000"
if not __debug__:
    raise RuntimeError("Enable assertions")
x = out / "Study34"
parent = out / "Study22/P36"
rev = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
rep = rev / "REVIEW_34"
dest = Path("docs/validation/20261229_REVIEW34")


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as z:
        return list(csv.DictReader(z))


def sha(f):
    with f.open("rb") as z:
        return hashlib.file_digest(z, "sha256").hexdigest()


def put(f, s):
    f.parent.mkdir(exist_ok=True, parents=True)
    b = s.encode("utf8") if isinstance(s, str) else s
    if not f.exists():
        with f.open("xb") as z:
            z.write(b)
    assert f.read_bytes() == b, f


def edit(f, a, b):
    t = f.read_text("utf8")
    assert a in t, a
    f.write_text(t.replace(a, b), encoding="utf8", newline="\n")


def save(f, a):
    g = io.StringIO()
    w = csv.DictWriter(g, fieldnames=list(a[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(a)
    put(f, g.getvalue())


x = out / "Study34C"
import sys

sys.path.insert(0, str(Path.cwd()))
from components.ui.member_checks import _wall_display, _cut_note
from collections import Counter
import numpy as np

old = rows(rev / "REVIEW_30/MethodChecks.csv")
names = {r["run"] for r in old}
cur = rows(x / "P36/MethodChecks.csv")
prev = [r for r in cur if r["run"] in names]
assert len(prev) == len(old) == 1609
for a, b in zip(old, prev, strict=True):
    diff = {k for k, v in a.items() if v != b[k]}
    if diff == {"source"}:
        assert (
            a["source"] == b["run"]
            and b["source"].endswith("/Checks.csv")
            and Path(b["source"]).is_file()
        )
    elif "check" in diff:
        assert (
            b["run"].startswith("M5_Gorkha_XY")
            and a["check"] in ["Bar fallback", "RC bar fallback"]
            and diff == {"check", "remark"}
        )
    else:
        assert diff <= {"remark"}
    b.update(a)
cs = rows(x / "Composite/Windows.csv")
cut = {r["run"]: r for r in cs}
new = {r["run"] for r in cs if r["run"] not in names}
assert len(new) == 4 and len(cs) == len(cut) == 37
for r in cur:
    if r["run"] in new and r["key"] == "wall_shear_pier":
        note = _cut_note(r, cut[r["run"]])
        assert note and "does not match" not in note
        r["remark"] = note + " " + r["remark"]
shown = [_wall_display(r, cut.get(r["run"])) for r in cur]
assert [r for r in shown if r["run"] in names] == rows(
    rev / "REVIEW_30/ReviewChecks.csv"
)
assert all("2.69147" not in r["ratio"] for r in shown)
assert len(
    {
        tuple(q[k] for k in "layout method member check run key object storey".split())
        for q in shown
    }
) == len(shown)
print(
    "Over",
    [
        (r["layout"], r["earthquake"], r["check"], r["ratio"])
        for r in shown
        if r["status"] == "OVER"
    ],
)
print(
    "Review", Counter((r["role"], r["status"]) for r in shown if r["method"] == "NLTHA")
)
resp = rows(x / "Progress/Response.csv")
inventory = []
devices = []
audit = []
for w in resp:
    name = w["run"]
    sub = [r for r in shown if r["run"] == name]
    c = cut[name]
    assert len(set(r["member"] for r in sub)) == 7
    w["above_ref"] = sum(r["status"] == "REVIEW" for r in sub)
    w["missing"] = sum(r["status"] == "NO DATA" for r in sub)
    w["screen"] = max(float(r["ratio"]) for r in sub if r["role"] == "Screen")
    assert bool(w["note"]) == (int(c["plate_channels"]) < 6)
    h = (
        p
        / "Cases"
        / w["layout"]
        / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
        / name
        / "NONLINEAR_RC"
        / w["direction"]
    )
    if name in new:
        idx = read(h / "Member_History_Index.json")
        (g,) = [a for a in idx["groups"] if a["category"] == "PIER"]
        labels = "V_kN N_kN M_kNm V_OUT_kN M_OUT_kNm T_kNm V_PLATE_kN N_PLATE_kN M_PLATE_kNm V_OUT_PLATE_kN M_OUT_PLATE_kNm T_PLATE_kNm".split()
        assert labels == g["channels"] and len(g["members"]) == 375
        raw = read(h / "Wall_Pier_Section_Forces.json")
        sections = {(j["pier"], j["z_m"]): j for j in raw["cuts"]}
        m = np.memmap(h / idx["data"], mode="r", dtype="<f4").reshape(
            -1, idx["columns"]
        )
        times = m[:, 0].astype("d")
        assert (
            times[0] == 0
            and np.all(np.diff(times) > 0)
            and abs(times[-1] - float(w["length_s"])) < 1e-6
            and len(times) == int(c["samples"])
        )
        assert int(w["steps"]) + 1 == int(c["states"]) == raw["samples"]
        z = 1 + g["first"]
        vec = m[:, z : z + 12 * 375].reshape(len(m), 375, 12)
        assert (
            np.isfinite(vec).all()
            and np.max(np.diff(times)) <= idx["step_s"] + 0.002501
        )
        for k, member in enumerate(g["members"]):
            tag, lev = member.rsplit("@", 1)
            e = sections.pop((tag, float(lev)))
            for col, attr in zip(
                (0, 1, 6, 7, 8, 9, 10, 11),
                "shear_kN vertical_kN plate_shear_kN plate_vertical_kN plate_moment_kNm plate_shear_out_kN plate_moment_out_kNm plate_torsion_kNm".split(),
                strict=True,
            ):
                lo, hi = map(np.float32, e[attr])
                assert lo <= vec[:, k, col].min() <= vec[:, k, col].max() <= hi, (
                    member,
                    attr,
                    lo,
                    hi,
                )
        assert not sections
        audit.append(
            dict(
                run=name,
                cuts=375,
                samples=len(times),
                states=raw["samples"],
                sample_channels=12,
                checked_envelopes=8,
                missing_total="M, V out, M out, T",
                max_dt_s=np.max(np.diff(times)),
                sample_sha256=hashlib.sha256(
                    np.asarray(vec, dtype="<f4").tobytes()
                ).hexdigest(),
                time_sha256=hashlib.sha256(times.astype("<f4").tobytes()).hexdigest(),
                index_sha256=c["index_sha256"],
                section_sha256=c["section_sha256"],
            )
        )
        del vec, m
    if w["motion"] != "Chi-Chi":
        continue
    s = read(h / "Case_Summary.json")
    assert s["orientation"] == w["direction"] and s["model_sha256"] == c["model_sha256"]
    nd = {"M2": 20, "M4": 20, "M6": 40}.get(w["layout"], 0)
    assert nd == int(w["devices"])
    work = dash = ""
    if nd:
        dd = rows(h / "Device_Demand_Summary.csv")
        assert len(dd) == len(set(r["element_tag"] for r in dd)) == nd and all(
            int(q["samples"]) == int(c["states"]) for q in dd
        )
        for r in dd:
            devices.append(
                dict(layout=w["layout"], direction=w["direction"], **r, run=name)
            )
        work = sum(float(q["signed_force_displacement_work_kNm"]) for q in dd)
        dash = sum(float(q["maxwell_dashpot_energy_estimate_kNm"]) for q in dd)
        for k, v in [
            ("damper_force", max(float(q["peak_force_kN"]) for q in dd)),
            ("damper_stroke", max(float(q["peak_displacement_m"]) for q in dd) * 1000),
        ]:
            (a,) = [i for i in sub if i["key"] == k]
            assert math.isclose(
                float(a["demand"]),
                v * 1.15 * 1.3**0.4 if k == "damper_force" else v * 1.3 + 10,
                rel_tol=1e-6,
            )
    inventory.append(dict(**w, pier=c["screen_ratio"], work_kJ=work, dashpot_kJ=dash))
assert sum(bool(r["note"]) for r in resp) == 8
release = out / "Study34Replayed/REVIEW_34"
for nm, tab in [
    ("MethodChecks", cur),
    ("ReviewChecks", shown),
    ("Response", resp),
    ("ChannelAudit", audit),
    ("ChiChi", inventory),
    ("DeviceWork", devices),
]:
    save(release / (nm + ".csv"), tab)
for nm in ["Methods", "IFC"]:
    put(release / (nm + ".csv"), (rev / "REVIEW_30" / (nm + ".csv")).read_bytes())
for nm in ["Windows", "BeamWindows"]:
    put(release / (nm + ".csv"), (x / "P36" / (nm + ".csv")).read_bytes())
for nm in ["Windows", "Cuts"]:
    put(
        release / ("Composite" + nm + ".csv"),
        (x / "Composite" / (nm + ".csv")).read_bytes(),
    )
for nm in [
    "WindowBounds",
    "WallTrial",
    "WallSensitivity",
    "PlateCoincidence",
    "FloorBounds",
    "CutSources",
    "WallSources",
]:
    put(release / (nm + ".csv"), (x / "WallStudy" / (nm + ".csv")).read_bytes())
print(audit)
for r in inventory:
    print(
        *(
            r[k]
            for k in [
                "layout",
                "direction",
                "edge_X",
                "edge_Y",
                "screen",
                "pier",
                "devices",
                "force",
                "stroke",
                "work_kJ",
            ]
        )
    )
