import json, gzip
from sections import dest, rp, rc, target, math, sys
from tools.preview50_queue import stage


def frames(p):
    ans = {}
    with p.open("rb") as fp:
        for l in fp:
            if l.startswith(b'  "frames": ['):
                break
        for l in fp:
            if l.startswith(b"  ]"):
                break
            if l.startswith(b"    {"):
                v = [l]
                continue
            if l.startswith(b"    }"):
                a = b"".join(v) + b"}"
                b = json.loads(a)
                ans[len(ans)] = b
            else:
                v.append(l)
    return ans


s = dest.parents[1] / "Study33"

# [REF docs/validation/20261228_TAPER17/Cage17/check.py]
# Reuse only the column resistance on the X row. The frozen column axial actions
# and 1300-square cages did not change in Span. Do not copy the X beam strength.
src = {r["layout"]: r for r in rp.read(dest.parent / "Span/Sources.csv")}
ref = rp.read(dest.parent / "Span/Joints.csv")
robust = "--robust" in sys.argv
prefix = "Robust" if robust else "Short"
short = [r for r in rp.read(dest / (prefix + "Checks.csv")) if r["role"] == "Opposite"]
rows = []
for layout in sorted(src):
    p = s / "Cages" / layout / "FrameSections.json.gz"
    assert rp.sha(p) == src[layout]["frame"]
    d = json.loads(gzip.decompress(p.read_bytes()))
    assert d["trial"] == "F" and d["preview50_model_sha256"] == src[layout]["model"]
    f = frames(s / "TrialF/Cases" / layout / stage.MODEL)
    for beam in target:
        (r,) = [
            r
            for r in d["beams"]
            if r["beam"] == beam and r["zone"] not in ("MIDDLE", target[beam])
        ]
        ie = 0 if r["zone"] == "START" else -1
        b = f[r["segments"][ie]]
        n = b["nodes"][ie]
        assert b["object"] == beam and b["basis"][0] == [0.0, 1.0, 0.0]
        incoming = [
            a for a in f.values() if n in a["nodes"] and a["category"] == "BEAM"
        ]
        assert len(incoming) == 3 and [
            a["object"] for a in incoming if abs(a["basis"][0][1]) == 1
        ] == [beam]
        xrows = [
            a
            for a in ref
            if a["layout"] == layout and a["axis"] == "X" and a["node"] == str(n)
        ]
        assert len(xrows) == 2 and len(set(a["column_Mr"] for a in xrows)) == 1
        col = xrows[0]["column"]
        (rec,) = [c for c in d["columns"] if c["column"] == col]
        st = f[rec["segment"]]
        assert (
            n == st["nodes"][-1]
            and st["object"] == col
            and abs(st["length"] - 3.8) < 1e-8
        )
        assert rec["size_mm"] == 1300 and rec["hoops"]["spacing_mm"] == 75
        C = float(xrows[0]["column_Mr"])
        for sr in short:
            if sr["layout"] != layout or sr["beam"] != beam:
                continue
            B = float(sr["hog_R_kNm"])
            assert B == float(sr["sag_R_kNm"]) and int(sr["top"]) == int(
                sr["bottom"]
            ) == (7 if robust else 5)
            w = int(sr["square_mm"])
            Aj = w * 1300
            concrete = Aj * math.sqrt(45.0) / 1e3
            bare = 1.25 * 0.55 * int(sr["top"]) * rc.bar_area(40)
            Vc = 1.4 * B / 3.8
            Vjh = bare - Vc
            rows.append(
                dict(
                    trial=sr["trial"],
                    layout=layout,
                    beam=beam,
                    zone=sr["zone"],
                    node=n,
                    axis="Y",
                    column=col,
                    storey=13,
                    sum_Mc_kNm=C,
                    original_Mb_kNm=r["Mr_hogging_kNm"],
                    Mb_kNm=B,
                    SCWB=C / B,
                    required=1.2,
                    Vcol_proxy_kN=Vc,
                    Vjh_kN=Vjh,
                    bj_mm=w,
                    Vjc_3_faces_kN=1.2 * concrete,
                    nominal_shear_ratio=Vjh / (1.2 * concrete),
                    V_no_column_credit_kN=bare,
                    Vjc_other_kN=concrete,
                    shear_no_column_or_confinement_credit=bare / concrete,
                    release="HELD",
                )
            )
            assert min(float(a["beam_Mr"]) for a in xrows) > B
assert len(rows) == (28 if robust else 84)
for t in sorted({r["trial"] for r in rows}):
    g = [r for r in rows if r["trial"] == t]
    print(
        t,
        min(r["SCWB"] for r in g),
        max(r["nominal_shear_ratio"] for r in g),
        max(r["shear_no_column_or_confinement_credit"] for r in g),
    )
if "--joint-write" in sys.argv:
    rp.save(dest / (prefix + "Joints.csv"), rows)
