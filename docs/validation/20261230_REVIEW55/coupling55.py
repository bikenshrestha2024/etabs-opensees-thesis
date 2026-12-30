"""Read-only checks of coupling cages and plate transfer.
[REF docs/source/docs/validation/20261230_REVIEW55/coupling55.py.md]
"""

import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "20261230_REVIEW53"))
from coupling53 import (
    base,
    check,
    common,
    out,
    read,
    rev,
    root,
    rows,
    sha,
)

q = out / "Study55/Review"
plates = [145, 110, 75, 55, 55] + [45] * 9 + [36] * 11
L = 1920.0
fy = 550.0
cap = 0.9 * 335.0 / 1.05
regions = [(1, 5), (6, 10), (11, 12), (13, 13), (14, 17), (18, 24), (25, 25)]
depths = (1500, 1600, 1700, 1800, 1900, 2000)
source = rev / "REVIEW_53"
schedule = {
    x["object"]: int(x["story"][5:]) for x in rows(common / "Bars/M2/HeaderMap.csv")
}


def write(label, values):
    frame = pd.DataFrame(values)
    check(not frame.empty, label)
    dst = q / (label + "55.csv")
    body = frame.to_csv(index=False, lineterminator="\n", float_format="%.11g").encode()
    if dst.exists():
        check(dst.read_bytes() == body, dst)
    else:
        with dst.open("xb") as f:
            f.write(body)


def archive():
    verified = {x["job"]: x for x in rows(source / "CouplingWindows.csv")}
    completed = [
        x for x in rows(rev / "REVIEW_52/Windows.csv") if x["variant"] != "Critical"
    ]
    check(
        len(completed)
        == len(verified)
        == len({w["inputs_sha256"] for w in completed})
        == 59,
        "history count",
    )
    targets = {
        (r["job"], r["envelope_sha256"])
        for r in rows(rev / "REVIEW_54/SteelWindows.csv")
    }
    check(len(targets) == 59, "envelopes")
    data, samples = [], []
    for w in completed:
        job = w["job"]
        h = root(w) / "NONLINEAR_RC" / w["axis"]
        ix = read(h / "Member_History_Index.json")
        (g,) = [x for x in ix["groups"] if x["category"] == "COUPLING BEAM"]
        file = h / "Member_History.f32"
        check(
            sha(file) == verified[job]["member_sha256"]
            and set(g["members"]) == set(schedule)
            and len(g["members"]) == 100
            and g["channels"]
            == ["V_kN", "N_kN", "V_OUT_kN", "T_kNm", "M_kNm", "M_OUT_kNm", "slip_m"]
            and g["length_m"] == [2.0] * 100,
            job,
        )
        mat = np.memmap(file, mode="r", dtype="<f4").reshape(-1, ix["columns"])
        at = 1 + g["first"]
        f = mat[:, at : at + 700].reshape(-1, 100, 7)
        check(
            read(h / "Wall_Coupling_Targets.json")["hinges"] == g["members"]
            and (job, sha(h / "Coupling_Beam_Peak_Force.out")) in targets,
            job,
        )
        env = np.loadtxt(h / "Coupling_Beam_Peak_Force.out").reshape(3, 100, 12)
        m = env[2][:, [2, 0, 1, 3, 4, 5]]
        check(
            np.all(abs(f[:, :, :6]).max(axis=0) <= m * 1.00002 + 0.00002)
            and np.allclose(env[2], np.maximum(-env[0], env[1]), rtol=1e-5)
            and len(mat) == int(verified[job]["sampled"]),
            job,
        )
        samples.append(
            (
                job,
                g["members"],
                mat[:, 0].astype(float) + float(w["start_s"]),
                abs(f[:, :, [0, 1, 4]]).astype(float),
            )
        )
        for j, obj in enumerate(g["members"]):
            v, n, vo, t, b, bo = m[j]
            data.append(
                {
                    "job": job,
                    "series": w["variant"],
                    "motion": w["event"] + " " + w["axis"],
                    "layout": w["layout"],
                    "storey": schedule[obj],
                    "member": obj,
                    "V_kN": v,
                    "N_kN": n,
                    "M_face_kNm": b + v,
                    "Vo_kN": vo,
                    "T_kNm": t,
                    "Mo_face_kNm": bo + vo,
                }
            )
    el = []
    for layout in ["M" + str(i) for i in range(7)]:
        hdr = common / "Bars" / layout
        ver = read(hdr / "Verified.json")
        check(sha(hdr / "HeaderMap.csv") == ver["sha256"]["HeaderMap.csv"], layout)
        mapping = {x["opening"]: x["object"] for x in rows(hdr / "HeaderMap.csv")}
        chunk = sorted(
            (base / "T1/Cases" / layout).glob(
                "0*/RUNS/LINEAR_FOUNDATION_ULS/*/*/02_RESULTS/Native_Wall_Section_Actions.csv"
            )
        )
        check(len(chunk) == len({f.parents[2].name for f in chunk}) == 33, layout)
        for path in chunk:
            src = read(path.with_name("Linear_Combination_Source.json"))
            check(
                src["model_sha256"] == ver["model_sha256"]
                and src["coupling_beam_basis"] == "TBI",
                path,
            )
            ends = [x for x in rows(path) if x["kind"] == "COUPLING_BEAM"]
            check(
                len(ends) == len({(x["member"], x["cut"]) for x in ends}) == 200, path
            )
            for x in ends:
                obj = mapping[x["member"]]
                check(float(x["length_m"]) == 2 and float(x["thickness_m"]) == 0.6, obj)
                el.append(
                    {
                        "storey": schedule[obj],
                        "member": obj,
                        "layout": layout,
                        "case": x["combination"],
                        "face": x["cut"],
                        "V_kN": abs(float(x["V_in_kN"])),
                        "N_kN": abs(float(x["P_kN"])),
                        "M_face_kNm": abs(float(x["M_in_kNm"])),
                    }
                )
    return pd.DataFrame(data), pd.DataFrame(el), samples


def pressure(V, N, M, h, u, r, split=False):
    # Units N, mm, N mm. Stresses multiplied by plate thickness. r=0 at bottom.
    a = 1 - 3 * u**2 + 2 * u**3
    b = u * (1 - u) ** 2
    da, db = 6 * u * (u - 1), 1 - 4 * u + 3 * u**2
    dda, ddb = 12 * u - 6, 6 * u - 4
    sx = N * a / h + 12 * (r - 0.5) * (M * a + V * L * b) / h**2
    tau = (1 - r) * N * da / L + 6 * r * (1 - r) * (M * da / L + V * db) / h
    sy = 0.5 * h * (1 - r) ** 2 * N * dda / L**2 + (1 - 3 * r * r + 2 * r**3) * (
        M * dda / L**2 + V * ddb / L
    )
    if split:
        tau = (0.5 - r) * N * da / L + 6 * r * (1 - r) * (M * da / L + V * db) / h
        sy = 0.5 * h * (r**2 - r) * N * dda / L**2 + (0.5 - 3 * r * r + 2 * r**3) * (
            M * dda / L**2 + V * ddb / L
        )
    return np.stack(np.broadcast_arrays(sx, sy, tau), axis=-1)


def equilibrium(split=False):
    u, w = np.polynomial.legendre.leggauss(5)
    u, w = (u + 1) / 2, w / 2
    V, N, M, h = 5100e3, -3177e3, 5310e6, 1300.0
    f = pressure(V, N, M, h, 0, u, split)
    s = pressure(V, N, M, h, u, 0, split)
    top = pressure(V, N, M, h, u, 1, split)
    # Integrated bottom less top tractions before the outward normal reversal.
    a = [
        w @ f[:, 0] * h,
        w @ f[:, 2] * h,
        w @ ((u - 0.5) * f[:, 0]) * h * h,
        w @ (s[:, 2] - top[:, 2]) * L,
        w @ (s[:, 1] - top[:, 1]) * L,
        w @ (u * L * (s[:, 1] - top[:, 1]) + 0.5 * h * (s[:, 2] + top[:, 2])) * L,
    ]
    check(np.allclose(a, [N, V, M, -N, -V, M], rtol=1.0e-11), a)
    check(
        np.max(abs(pressure(V, N, M, h, 1, u, split)[:, [0, 2]])) < 1.0e-8, "free back"
    )
    if not split:
        check(np.max(abs(top[:, 1:])) < 1.0e-8, "free top")


def stress_bounds(h, split=False, subdivisions=4):
    # Bernstein convex hull over every cell. Unit actions kN, kN, kN m.
    r = np.linspace(0, 1, 4)
    B = np.array([math.comb(3, k) * r**k * (1 - r) ** (3 - k) for k in range(4)]).T
    inv = np.linalg.inv(B)
    nodes = (np.arange(subdivisions)[:, None] + r) / subdivisions
    p = []
    for v, n, m in np.diag([1000.0, 1000.0, 1.0e6]):
        val = pressure(
            v, n, m, h, nodes[:, :, None, None], nodes[None, None, :, :], split
        )
        control = np.einsum("ij,ajbkd,lk->aibld", inv, val, inv)
        p.append(control.reshape(-1, 3))
    # Evaluate the 4 relative sign patterns (simultaneous reversal gives same VM).
    co = np.stack(p, axis=-1)
    co = (
        co[:, None]
        * np.array([[1, n, m] for n, m in itertools.product([1, -1], repeat=2)])[
            :, None, :
        ]
    )
    sx, sy, tau = co.reshape(-1, 3, 3).transpose(1, 0, 2)
    quadratic = np.einsum("ki,kj->kij", sx, sx) + np.einsum("ki,kj->kij", sy, sy)
    quadratic -= 0.5 * (
        np.einsum("ki,kj->kij", sx, sy) + np.einsum("ki,kj->kij", sy, sx)
    )
    quadratic += 3 * np.einsum("ki,kj->kij", tau, tau)
    return quadratic.reshape(-1, 9)


def width_need(model, actions):
    # Each group is a component box, not a paired demand.
    sq = np.einsum("ki,kj->kij", actions, actions).reshape(-1, 9)
    return np.sqrt(np.max(sq @ model.T, axis=1)) / cap


def group_actions(df):
    return df.groupby("storey")[["V_kN", "N_kN", "M_face_kNm"]].max().to_numpy()


def receiver(action, h, split):
    V, N, M = action * np.array([1000.0, 1000.0, 1.0e6])
    if split:
        normal = 3 * M / L**2 + 2 * V / L
        shear = 0.75 * N / L
    else:
        normal = 3 * h * N / L**2 + 6 * M / L**2 + 4 * V / L
        shear = 1.5 * N / L
    return math.hypot(normal, math.sqrt(3) * shear) / cap


def face_need(action, h):
    V, N, M = action * np.array([1000.0, 1000.0, 1.0e6])
    return math.hypot(N / h + 6 * M / h**2, math.sqrt(3) * 1.5 * V / h) / cap


def transfer(env, el):
    equilibrium()
    equilibrium(True)
    force = group_actions(env)
    elastic = group_actions(el)
    check(force.shape == elastic.shape == (25, 3), "levels")
    model = []
    zoning = [90] * 10 + [75] * 7 + [60] * 5 + [40] * 3
    for D in depths:
        h = D - 200
        adjust = np.eye(3)
        adjust[0, 2] = 0.04
        adjust[1, 2] = (D - 1500) / 2000
        sets = (force @ adjust, elastic @ adjust)
        both = [width_need(stress_bounds(h, True), a) for a in sets]
        bottom = [width_need(stress_bounds(h), a) for a in sets]
        # Indicative expected plastic double-curvature action. No concrete or RC credit.
        RyFy = 1.1 * 355.0
        Vp = (
            np.minimum(0.6 * RyFy * h, 2 * RyFy * h**2 / (4 * 2000))
            * np.array(zoning)
            / 1e3
        )
        mech = np.stack([Vp, np.zeros(25), Vp * 1.04], axis=1)
        tk = np.r_[
            width_need(stress_bounds(h, True), mech[:24]),
            width_need(stress_bounds(h), mech[24:]),
        ]
        for i, (V, N, M) in enumerate(sets[0]):
            span_ratio = 2000 / D
            la = 2000 * (0.03 * span_ratio**2 - 0.27 * span_ratio + 1.0)
            split = i != 24
            widths, static = both if split else bottom
            face = max(face_need(a[i], h) for a in sets)
            need = max(widths[i], static[i], face)
            t = zoning[i]
            band = max(t, plates[i])
            at_edge = min(plates[i], plates[i + 1]) if split else plates[i]
            edge = max(receiver(a[i], h, split) for a in sets)
            te = receiver(mech[i], h, split)
            # If stresses spread over a larger steel strip, sizes below are sufficient
            # for this chosen field only. A thickened face does not yield at the same load.
            mech_t = max(tk[i], face_need(mech[i], h))
            weight = 4 * h * (2000 * t + 3920 * (band - plates[i])) * 52.0e-9
            model.append(
                {
                    "storey": i + 1,
                    "depth_mm": D,
                    "clear_mm": (3800 if i + 1 in (13, 25) else 4000) - D,
                    "La_research_mm": la,
                    "seat_left_mm": L - la,
                    "band_mm": h,
                    "V_kN": V,
                    "N_kN": N,
                    "M_kNm": M,
                    "face_screen_mm": face,
                    "symmetric_mm": max(x[i] for x in both),
                    "bottom_mm": max(x[i] for x in bottom),
                    "path": "two edges" if split else "bottom only",
                    "transfer_mm": widths[i],
                    "elastic_transfer_mm": static[i],
                    "wall_mm": plates[i],
                    "required_mm": need,
                    "header_mm": t,
                    "jamb_mm": band,
                    "leaf_mm": (600 - band) / 2,
                    "use": need / t,
                    "edge_required_mm": edge,
                    "edge_mm": at_edge,
                    "edge_use": edge / at_edge,
                    "full_bottom_use": max(x[i] for x in bottom) / band,
                    "added_kN": weight,
                    "mechanism_kN": Vp[i],
                    "mech_jamb_mm": mech_t,
                    "mech_edge_mm": te,
                    "mech_jamb_use": mech_t / band,
                    "mech_edge_use": te / at_edge,
                    "nominal_tau_MPa": V * 1000 / (600 * D),
                    "scope": "Steel alone. Receiving wall actions and out-of-plane demand excluded",
                }
            )
    return pd.DataFrame(model)


def headers(summary):
    # Separate closed stirrup in each RC leaf. All steel-path forces on the embedded plate.
    cage = []
    for row in summary.itertuples():
        cover, st, db, ds, ns = 40, 16, 25, 16, 9
        net = row.leaf_mm - 2 * (cover + st)
        gap = net - 2 * db
        y = cover + st + db / 2 + db + 25
        pitch = (row.depth_mm - 2 * y) / (ns + 1)
        outer_mm = (600 - row.header_mm) / 2
        check(gap >= 25 and pitch <= 150, "header fit")
        # Area of web based on gross width. Calculations count only the outside faces.
        ratio = 0.001 * 600 * row.depth_mm / (2 * ns * math.pi * ds**2 / 4)
        fc = 70 if row.storey <= 5 else 65 if row.storey <= 12 else 45
        amin = 0.24 * math.sqrt(fc) / 550 * 600 * row.depth_mm
        cage.append(
            {
                "storey": row.storey,
                "gross_width": 600,
                "gross_depth": row.depth_mm,
                "clear_span": 2000,
                "leaf_span_mm": outer_mm,
                "leaf_jamb_mm": row.leaf_mm,
                "grade": "Fe550",
                "cover_mm": cover,
                "link_mm": st,
                "pitch_mm": 75,
                "first_mm": 50,
                "total_legs": 4,
                "chord_each_leaf": "2 layers of 2Ø25 each, top and bottom",
                "chord_gap_mm": gap,
                "chord_steel_per_face_mm2": 8 * math.pi * db**2 / 4,
                "minimum_mm2": amin,
                "side_each_face": "9Ø16 on each long side of both leaves",
                "side_pitch_mm": pitch,
                "outer_side_use": ratio,
                "main_bar_max_mm": db,
                "status": "Clear span only. Wall entry, end anchorage and bends unresolved",
            }
        )
    return cage


def reduced(one, env, el):
    # Elastic-plastic section sensitivity of a reduced centre plate.
    # All forces are bounded separately. Entry moments include the 40 mm setback.
    a, b = group_actions(env), group_actions(el)
    zones = [60] * 10 + [50] * 7 + [40] * 5 + [30] * 3
    h = 1300.0
    V, N, M = np.maximum(a, b).T
    M = M + V * 0.04
    root = 2 * M * 1e6 / h
    S = (root + np.hypot(root, N * 1e3)) / h
    need = np.hypot(S, math.sqrt(3) * 1.5 * V * 1e3 / h) / cap
    results = []
    # Peak double-curvature mechanism plus optional allowance for probable RC chord force.
    for factor, chords in ((1.0, False), (1.25, False), (1.25, True)):
        z = np.array(zones)
        mp = 1.10 * 355 * z * h * h / 4.0e6
        rc = 1.25 * 550 * (8 * math.pi * 25**2 / 4) * 1.5 / 1000 if chords else 0.0
        vm = factor * mp + rc
        action = np.stack([vm, N, 1.04 * vm], axis=1)
        dest = np.r_[
            width_need(stress_bounds(h, True), action[:24]),
            width_need(stress_bounds(h), action[24:]),
        ]
        for i, row in enumerate(one.itertuples()):
            j = max(face_need(action[i], h), dest[i])
            k = receiver(action[i], h, i != 24)
            results.append(
                {
                    "storey": i + 1,
                    "yield_plate_mm": z[i],
                    "height_mm": h,
                    "required_mm": need[i],
                    "plastic_use": need[i] / z[i],
                    "elastic_use": face_need((V[i], N[i], M[i]), h) / z[i],
                    "Ry": 1.10,
                    "amplifier": factor,
                    "chord_kNm": rc,
                    "probable_kN": vm[i],
                    "jamb_required_mm": j,
                    "edge_required_mm": k,
                    "base_jamb_mm": row.jamb_mm,
                    "jamb_use": j / row.jamb_mm,
                    "edge_use": k / row.edge_mm,
                    "t145_use": max(j, k) / 145,
                    "fy_at145_MPa": max(j, k) * 335 / 145,
                    "leaf_if_335_mm": (600 - max(j, k)) / 2,
                    "scope": "Mechanism sensitivity. No wall background, local buckling or out-of-plane check",
                }
            )
    return pd.DataFrame(results)


def bearing_grid(one, env, el):
    from composite55 import old

    peak = np.maximum(group_actions(env), group_actions(el))[:, 0]
    out = []
    for i, x in enumerate(one.itertuples()):
        fck = 70 if i < 5 else 65 if i < 12 else 45
        vbe = peak[i] * 1.1**2 / 0.9
        bw = x.leaf_mm
        for label, bf in (("Net leaf", bw), ("T1 clearance", bw - 92 - 12 - 50)):
            beta, le, seat = old["bearing"](bf, bw, 0.8 * fck, vbe / 2)
            out.append(
                {
                    "storey": i + 1,
                    "fck_MPa": fck,
                    "fc_MPa": 0.8 * fck,
                    "plate_mm": x.wall_mm,
                    "scenario": label,
                    "bw_mm": bw,
                    "bf_mm": bf,
                    "beta": beta,
                    "peak_kN": peak[i],
                    "expected_floor_kN": vbe,
                    "available_mm": L,
                    "bearing_kN": seat * 2,
                    "Le_mm": le,
                    "ratio": vbe / (seat * 2),
                    "corridor": False,
                    "restriction": "Ignores boundary hoops. Fixed-force proxy, no diagonal bars or bond credit",
                }
            )
    return out


def main():
    env, el, samples = archive()
    t = transfer(env, el)
    one = t[t.depth_mm == 1500]
    check(
        len(one) == 25 and len(env) == 5900 and len(el) == 46200 and len(samples) == 59,
        "scope",
    )
    print("Histories", sum(len(w[2]) for w in samples), "by", len(samples[0][1]))
    write("ReducedBlade", reduced(one, env, el))
    write("BearingGrid", bearing_grid(one, env, el))
    write("HeaderGrid", t)
    write("HeaderLevels", one)
    write("HeaderCages", headers(one))
    write("HeaderForces", env)
    write(
        "HeaderULS",
        el.loc[
            el.groupby(["storey", "layout", "member"])[["V_kN", "N_kN", "M_face_kNm"]]
            .idxmax()
            .to_numpy()
            .flatten()
        ].drop_duplicates(),
    )


if __name__ == "__main__":
    main()
