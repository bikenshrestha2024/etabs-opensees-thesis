"""CHS457 connection screening only. [REF docs/validation/CHS457_CONNECTIONS.md]"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from collections import Counter
from math import hypot, isclose, isfinite, pi, sqrt
from pathlib import Path

from components.nbc105.p28_interaction import rib_section
from components.nbc105.p28_leg import buckling
from components.nbc105.p28_linear import require, rows, save
from components.shared.file_hashing import sha256_file

FY, FU, E = 345.0, 450.0, 200000.0
RUN, RISE = 3.0, 3.8
L = hypot(RUN, RISE)
FVD_K = 362478.46104403114
COUNTS = {"M1": 20, "M3": 56, "M4": 36, "M5": 112, "M6": 72}
CHS_METHODS = ("ESM_ULS", "MRSM_ULS", "IS_INITIAL")
BASE = "20261226_131729_614288"
HASH = {
    "M0_Walls": "1875444721cacbb72712d3413a6c71bb98e7f1a4006358a1476b87aa28f5ea14",
    "M1_Walls": "80c2b54da13d37e0af1fdbea6f49a4a7db6737bc43fd295aaee6da42f74e1036",
    "M2_Walls": "7075fa088e644945d66c88947f586e37e5c154553f9bda2f587b7c7938d20b5c",
    "M3_Walls": "c501ec206e2f93e4f70e81ee1b4e0a1d9113593c82b6c0da03447eef424a106e",
    "M4_Walls": "8c8bc43765e5a07145bbc19cf46a7a5b02aff92d808f60d2128aeb6050e442df",
    "M5_Walls": "4156b2556f4ea328b0d2bcc91ee1cf585a7a138515729ca6422abdcc830f8c5b",
    "M6_Walls": "f21510ca5d9c9f8c2825e3327dabac51b5efda263fa07785cbb02576f852f0d2",
    "Braces": "e40f0ceb2297cba233248898283c01017eb6e65cb993c77bfb377f94f3e0b61f",
    "Devices": "984415a37fdd7c0b430f0773d9c8a625d63550ded6edc0cd514d17735f3ecb5b",
    "MemberSizes": "a4db2af4f49898e68efe4d527ebdbed7c8e7dab68852c6724dd23d47ab41cf4b",
    "M1_Frames": "b4f6a8e15a31e463420f5051ef3bc50fee4299f2976f2d0eeb952265a40d73d7",
    "M3_Frames": "daae35d1429a316dbb5d915b1812ddf65272267fcce1107b79b5ee0e55cc9a20",
    "M4_Frames": "56fe9ea7eca7549f7e14a57d4491d7facd5250303541022063e02758fc4b0d3f",
    "M5_Frames": "2f7976de787f451e9efa358f5a09b381a4a63418c987c89890efbae813c67ed4",
    "M6_Frames": "7d7f0e90f8c59af39b0b992e89fd53298eb3117d9393d673573dc8d2a5384d7a",
}
DESIGNS = {
    "M2": "ec8c5baeac8082dc407372c166c029af277f93e60fa48c448c08ad3c74c02cbe",
    "M4": "ffe6173c4c6b00a8617c0d1660b651e4a7916fb9b5f74f32cb7259e372b75205",
    "M6": "37b4459b2e39d6a0294f30e8673fecbb50d1702e15070610bff7814df970ae51",
}


def brace(detail):
    """NBC Annex B screening convention and separate AISC expected-strength comparison. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    require(detail in ("CHS457", "R84"), "brace identity")
    if detail == "CHS457":
        d, t = 457.2, 19.05
        area = pi * t * (d - t)
        inertia = pi * (d**4 - (d - 2 * t) ** 4) / 64
        width, perimeter, n = d, pi * d, 0
    else:
        area, inertia = rib_section(84, 15)
        width, perimeter, n = 518.0, 4 * 350.0, 4
    slender = L * 1000 / sqrt(inertia / area)
    # Keep the archived gross strength convention for both shapes (NBC §3.1).
    capacity = 1.1 * 1.25 * FY * area / 1000
    # AISC 341-22 F2.3, F2.6c, trial expected yield 1.25 Fy as a sensitivity.
    expected = 1.25 * FY
    tension = expected * area / 1000
    compression = min(tension, buckling(expected, slender) * area / 877)
    # AISC 360 J2.5, constant shear along the effective throat only.
    unit = 0.75 * 0.60 * 490 / 1000 / sqrt(2)
    rib_force = 1.375 * FY * 84 * 15 / 1000 if n else 0
    return {
        "detail": detail,
        "Ag_mm2": area,
        "I_mm4": inertia,
        "rib_count": n,
        "width_mm": width,
        "gross_beam_margin_mm": 480 - width,
        "klr_full": slender,
        "nbc_inverted_v_limit": 6 * sqrt(E / FY),
        "yield_design_kN": FY * area / 1100,
        "connection_kN": capacity,
        "expected_T_kN": tension,
        "expected_C_kN": compression,
        "post_C_kN": 0.3 * compression,
        "one_12mm_fillet_kN": perimeter * 12 * unit,
        "one_fillet_required_leg_mm": capacity / (unit * perimeter),
        "rib_share_kN": rib_force,
        "rib_pair_10mm_length_mm": rib_force / (2 * 10 * unit),
        "rib_pair_10mm_220mm_use": rib_force / (2 * 10 * 220 * unit),
        "release": "OPEN",
    }


def eye(d, hole, t, w, a):
    """One rectangular lug with centered hole. AISC 360-22 D2(a), D5 and J7. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    require(
        all(isfinite(q) and q > 0 for q in (d, hole, t, w, a))
        and 0 <= hole - d <= (1 if d < 75 else 2)
        and w > hole,
        "pin clearance",
    )
    be = min(2 * t + 16, (w - hole) / 2)
    require(w >= 2 * be + d and a >= 1.33 * be, "end distance")
    cr = 1.0 if hole - d <= 1 else 0.95
    return {
        "yield_kN": 0.90 * FY * w * t / 1000,
        "tensile_rupture_kN": 0.75 * FU * 2 * t * be / 1000,
        "shear_rupture_kN": 0.75 * 0.6 * cr * FU * 2 * t * (a + d / 2) / 1000,
        "bearing_kN": 0.75 * 1.8 * FY * t * d / 1000,
    }


def fork(detail, action, share):
    """Standalone double-shear clevis. The two brace forks are independent. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    require(
        detail in ("CHS457", "R84", "FVD") and isfinite(action) and action > 0,
        "force or identity",
    )
    if detail == "FVD":
        require(share == 1, "one device fork")
        d, t, b, w, a, gap, n = 180, 80, 40, 350, 125, 5, 1
    else:
        require(0.5 <= share <= 1, "critical fork share")
        d, t, b, w, a, gap, n = 250, 90, 50, 520, 180, 6, 2
    force = action * share
    middle = eye(d, d + 1, t, w, a)
    sides = eye(d, d + 1, b, w, a)
    limit = min(min(middle.values()), 2 * min(sides.values()))
    # Point load at centre, two supports at cheek mid-thickness. Elastic diagnostic.
    span = t + b + 2 * gap
    moment = force * span / 4000
    sigma = moment * 1.0e6 / (pi * d**3 / 32)
    tau = 4 / 3 * force * 1000 / (2 * pi * d**2 / 4)
    pin = hypot(sigma, sqrt(3) * tau) / (0.9 * FY)
    return dict(
        detail=detail,
        action_kN=action,
        forks=n,
        share=share,
        per_fork_kN=force,
        pin_mm=d,
        hole_mm=d + 1,
        eye_mm=t,
        cheek_mm=b,
        lug_width_mm=w,
        end_mm=a,
        side_gap_mm=gap,
        stack_mm=n * (t + 2 * b + 2 * gap) + (n - 1) * 20,
        **{"eye_" + k: v for k, v in middle.items()},
        **{"two_cheeks_" + k: 2 * v for k, v in sides.items()},
        lug_limit_kN=limit,
        lug_use=force / limit,
        pin_M_kNm=moment,
        pin_bending_MPa=sigma,
        pin_shear_MPa=tau,
        pin_index=pin,
        governing_use=max(pin, force / limit),
        release="OPEN",
    )


def _opensees():
    """Child process only. Verify axial force transfer in two independent leg directions."""
    import openseespy.opensees as ops

    checks = []
    for name in ("CHS457", "R84", "FVD"):
        if name == "FVD":
            ea = FVD_K * L
            pairs = [("opposed", 3000.0, -3000.0), ("same_sign", 3000.0, 3000.0)]
        else:
            sec = brace(name)
            ea = E * sec["Ag_mm2"] / 1000
            pairs = [
                ("expected", sec["expected_T_kN"], -sec["expected_C_kN"]),
                ("post_30", sec["expected_T_kN"], -sec["post_C_kN"]),
                ("post_zero", sec["expected_T_kN"], 0.0),
            ]
        for stage, left, right in pairs:
            for ni, nj in (
                ((left, right), (right, left))
                if left != right
                else ((left, right), (-left, -right))
            ):
                x, z = (ni - nj) * RUN / L, (ni + nj) * RISE / L
                ops.wipe()
                ops.model("basic", "-ndm", 2, "-ndf", 2)
                ops.node(3, 0.0, RISE)
                ops.uniaxialMaterial("Elastic", 1, ea)
                for i, coord in ((1, -RUN), (2, RUN)):
                    ops.node(i, coord, 0.0)
                    ops.fix(i, 1, 1)
                    ops.element("truss", i, i, 3, 1.0, 1)
                ops.timeSeries("Linear", 1)
                ops.pattern("Plain", 1, 1)
                ops.load(3, x, z)
                ops.constraints("Plain")
                ops.numberer("Plain")
                ops.system("BandGeneral")
                ops.integrator("LoadControl", 1.0)
                ops.algorithm("Linear")
                ops.analysis("Static")
                require(ops.analyze(1) == 0, "fixture solver")
                ops.reactions()
                ri, rj = ops.nodeReaction(1), ops.nodeReaction(2)
                fi, fj = (ops.eleResponse(i, "axialForce")[0] for i in (1, 2))
                err = max(
                    abs(fi - ni),
                    abs(fj - nj),
                    abs(ri[0] + rj[0] + x),
                    abs(ri[1] + rj[1] + z),
                    abs(ri[0] + ni * RUN / L),
                    abs(ri[1] + ni * RISE / L),
                    abs(rj[0] - nj * RUN / L),
                    abs(rj[1] + nj * RISE / L),
                )
                require(isfinite(err) and err < 1.0e-6, "fixture imbalance")
                checks.append(
                    {
                        "detail": name,
                        "load": stage,
                        "left_kN": ni,
                        "right_kN": nj,
                        "apex_X_kN": x,
                        "apex_Z_kN": z,
                        "recovered_left_kN": fi,
                        "recovered_right_kN": fj,
                        "i_X_kN": ri[0],
                        "i_Z_kN": ri[1],
                        "j_X_kN": rj[0],
                        "j_Z_kN": rj[1],
                        "error_kN": err,
                        "solver": ops.version(),
                        "release": "OPEN",
                    }
                )
    ops.wipe()
    return checks


def fixtures():
    """Protect the calling Studio process and any existing OpenSees domain. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    env = dict(
        os.environ,
        MKL_THREADING_LAYER="SEQUENTIAL",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    child = subprocess.run(
        [sys.executable, "-m", "components.nbc105.chs457_connections", "--fixture"],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=75,
    )
    data = json.loads(child.stdout.strip().splitlines()[-1])
    require(len(data) == 16, "fixture count")
    return data


def _action(name, n, tag, detail, method, c, t):
    require(all(isfinite(x) and x >= 0 for x in (c, t)), "invalid action magnitude")
    force = max(t, c)
    return {
        "layout": name,
        "brace": n,
        "tag": tag,
        "detail": detail,
        "method": method,
        "compression_kN": c,
        "tension_kN": t,
        "leg_peak_kN": force,
        "abs_horizontal_kN": force * RUN / L,
        "abs_vertical_kN": force * RISE / L,
        "release": "OPEN",
    }


def chs_demands(data, keys):
    """Caller supplies a CHS457 envelope at matching frame tags, T,C positive. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    seen = set()
    result = []
    for r in data:
        k = r["layout"], r["brace"]
        require(
            k in keys and keys[k] == r["tag"] and k not in seen,
            "missing or duplicate CHS identification",
        )
        seen.add(k)
        for method in CHS_METHODS:
            result.append(
                _action(
                    *k,
                    r["tag"],
                    "CHS457",
                    method,
                    float(r[method + "_C_kN"]),
                    float(r[method + "_T_kN"]),
                )
            )
    require(seen == keys.keys(), "incomplete CHS457 cuts")
    return result


def _r84(folder):
    """Use matching keys and both brace ends, never merged extrema as a signed pair."""
    ref = {
        (r["layout"], r["source_object"]): r["frame_tags"]
        for r in rows(folder / "MemberSizes.csv")
        if r["family"] == "BRACE"
    }
    require(Counter(k[0] for k in ref) == COUNTS, "R84 key count")
    expected = brace("R84")["connection_kN"]
    design = {(r["layout"], r["brace"]): r for r in rows(folder / "Braces.csv")}
    require(
        design.keys() == ref.keys()
        and all(
            isclose(float(r["connection_kN"]), expected)
            and isclose(float(r["length_m"]), L)
            for r in design.values()
        ),
        "R84 design",
    )
    actions = []
    for name, count in COUNTS.items():
        table = {}
        with (folder / (name + "_Frames.csv")).open(
            encoding="utf-8-sig", newline=""
        ) as f:
            for row in csv.DictReader(f):
                if row["kind"] != "BRACE":
                    continue
                k = name, row["member"]
                require(
                    ref.get(k) == row["tag"]
                    and row["section"] == "350*350*16 SHS ribs 84*15",
                    "R84 identity",
                )
                pair = table.setdefault((k, row["method"] + "_" + row["state"]), {})
                require(row["cut"] not in pair, "repeated cut")
                pair[row["cut"]] = (float(row["P_kN_min"]), float(row["P_kN_max"]))
        require(len(table) == count * 5, "R84 coverage")
        for (k, method), pair in table.items():
            require(
                method in ("Gravity_ULS", "ESM_ULS", "ESM_SLS", "MRSM_ULS", "MRSM_SLS")
                and pair.keys() == {"I+", "J-"}
                and all(
                    isclose(a, b, abs_tol=1.0e-6)
                    for a, b in zip(pair["I+"], pair["J-"], strict=True)
                ),
                "brace end equilibrium",
            )
            lo, hi = pair["I+"]
            require(isfinite(lo) and isfinite(hi) and lo <= hi, "ordered bounds")
            actions.append(
                _action(*k, ref[k], "R84", method, max(-lo, 0.0), max(hi, 0.0))
            )
    return ref, actions


def _devices(root, folder):
    hosts = rows(folder / "Devices.csv")
    require(
        Counter((r["layout"], r["storey"]) for r in hosts)
        == {("M2", "13"): 20, ("M4", "13"): 20, ("M6", "13"): 20, ("M6", "25"): 20}
        and all(
            float(r["K_kN_m"]) == FVD_K
            and float(r["alpha"]) == 0.4
            and float(r["Cd_kN_per_m_s_alpha"]) == 5200
            for r in hosts
        ),
        "FVD hosts",
    )
    result = []
    for name, digest in DESIGNS.items():
        path = (
            root
            / name
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
        )
        require(sha256_file(path) == digest, "changed R84 FVD evidence")
        (r,) = json.loads(path.read_bytes())["dampers"]
        f = r["design_force_kN"]
        require(
            r["layout"] == name
            and r["Cd"] == 5200
            and r["alpha"] == 0.4
            and r["K_kN_m"] == FVD_K
            and r["legs"] == sum(v["layout"] == name for v in hosts),
            "FVD assignment",
        )
        result.append(
            dict(
                **r,
                horizontal_kN=f * RUN / L,
                vertical_kN=f * RISE / L,
                force_margin_kN=r["rated_force_kN"] - f,
                stroke_margin_mm=r["rated_stroke_mm"] - r["design_stroke_mm"],
                release="OPEN",
            )
        )
    return result


def _walls():
    """H6 nominal resistance is conditional. Corner angles receive no web credit."""
    for w in (2000, 4000, 6000):
        web = w * 28
        # Four hypothetical L150 x 150 x 15. Gross envelope only, ignoring fillets.
        angles = 4 * 15 * (300 - 15)
        yield {
            "pier_mm": w,
            "wall_mm": 600,
            "web_mm2": web,
            "angle_mm2": angles,
            "gross_area_fraction": angles / web,
            "expected_web_kN": 0.6 * 1.1 * FY * web / 1000,
            "nominal_web_kN": 0.6 * FY * web / 1000,
            "corner_web_credit_kN": 0,
            "effective_RC_only_mm2": 0.8 * w * 600,
            "net_RC_beside_web_mm2": 0.8 * w * (600 - 28),
            "nbc_M45_screen_MPa": 0.62 * sqrt(45),
            "release": "OPEN",
        }


def _wall_actions(folder):
    """R84 pier-cut demand only. No inferred decomposition or angle credit."""
    for i in range(7):
        groups = {}
        for row in rows(folder / f"M{i}_Walls.csv"):
            if row["kind"] != "PIER":
                continue
            w = 1000 * float(row["length_m"])
            require(
                w in (2000, 4000, 6000) and float(row["thickness_m"]) == 0.6,
                "pier size",
            )
            pack = groups.setdefault((row["method"], row["state"], w), {})
            for end in ("min", "max"):
                key = (row["member"], row["cut"], end, row["z_low_m"], row["z_high_m"])
                value = float(row[f"V_in_kN_{end}"])
                require(key not in pack and isfinite(value), "pier action")
                pack[key] = (value, row[f"V_in_kN_{end}_case"])
        require(len(groups) == 15, "pier coverage")
        for (method, state, w), pack in sorted(groups.items()):
            require(
                len(pack) == 4 * {2000: 200, 4000: 100, 6000: 75}[w],
                "missing pier cuts",
            )
            k = max(pack, key=lambda key: abs(pack[key][0]))
            v, case = pack[k]
            gross = 1000 * abs(v) / (0.8 * w * 600)
            yield {
                "layout": f"M{i}",
                "method": method,
                "state": state,
                "width_mm": w,
                "pier": k[0],
                "end": k[1],
                "low_m": k[3],
                "high_m": k[4],
                "case": case,
                "signed_in_plane_kN": v,
                "gross_proxy_MPa": gross,
                "net_proxy_MPa": gross * 600 / 572,
                "nbc_reference_MPa": 0.62 * sqrt(45),
                "release": "OPEN",
            }


def support_demand(detail, force):
    """Leg-level component demands. Local reactions do not cancel across separate pins. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    h, v = force * RUN / L, force * RISE / L
    # A trial 480 x 600 saddle and assumed cylinder concrete. No area enhancement.
    # Gross patch pressure on the beam soffit omits the separate in-plane shear.
    area = 480 * 600
    return {
        "detail": detail,
        "axial_kN": force,
        "horizontal_kN": h,
        "vertical_kN": v,
        "eccentric_100mm_kNm": 0.1 * force,
        "horizontal_transfer_480x600_MPa": 1000 * h / area,
        "vertical_pressure_480x600_MPa": 1000 * v / area,
        "vertical_length_25MPa_mm": 1000 * v / (480 * 0.65 * 0.85 * 0.75 * 25),
        "vertical_length_35MPa_mm": 1000 * v / (480 * 0.65 * 0.85 * 0.75 * 35),
        "tension_tie_proxy_mm2": 1000 * v / (0.87 * 500),
        "release": "OPEN",
    }


def build(root, out, chs=None):
    """Write independent connection evidence. Only a complete optional CHS file is accepted. [REF docs/validation/CHS457_CONNECTIONS.md]"""
    root, out = Path(root).resolve(), Path(out)
    folder = root / "Linear_review" / BASE
    for name, digest in HASH.items():
        require(
            sha256_file(folder / (name + ".csv")) == digest,
            "R84 reference changed: " + name,
        )
    keys, actions = _r84(folder)
    chs_sha = "NO CHS457 BUILDING ACTIONS"
    if chs is not None:
        path = Path(chs)
        chs_sha = sha256_file(path)
        actions.extend(chs_demands(rows(path), keys))
        require(chs_sha == sha256_file(path), "CHS457 input changed during check")
    devices = _devices(root, folder)
    sections = [brace(d) for d in ("CHS457", "R84")]
    pin_cases = [
        fork(r["detail"], r["connection_kN"], s)
        for r in sections
        for s in (0.5, 0.6, 1.0)
    ]
    pin_cases.extend(fork("FVD", f, 1.0) for f in (3000.0, 3600.0))
    checks = fixtures()
    summary = []
    for sec in sections:
        for name, count in COUNTS.items():
            cuts = [
                r
                for r in actions
                if r["layout"] == name and r["detail"] == sec["detail"]
            ]
            for m in sorted({r["method"] for r in cuts} or {"NO BUILDING ACTIONS"}):
                pack = [r for r in cuts if r["method"] == m]
                require(len(pack) == count or not cuts, "missing layout cuts")
                if pack:
                    peak = max(pack, key=lambda r: r["leg_peak_kN"])
                    force = peak["leg_peak_kN"]
                    require(force > 0, "empty load pattern")
                target = sec["connection_kN"]
                guard = max(target, force) if pack else target
                summary.append(
                    {
                        "layout": name,
                        "detail": sec["detail"],
                        "method": m,
                        "count": len(pack),
                        "governing_brace": peak["brace"] if pack else "",
                        "peak_kN": force if pack else "",
                        "connection_target_kN": target,
                        "guard_kN": guard,
                        "fork60_index": fork(sec["detail"], guard, 0.6)[
                            "governing_use"
                        ],
                        "CHS457_sha256": chs_sha,
                        "release": "OPEN",
                    }
                )
    for name, data in (
        ("Sections", sections),
        ("Forks", pin_cases),
        ("Device_ends", devices),
        ("Forces", actions),
        ("Fixture", checks),
        ("Wall_paths", list(_walls())),
        ("Wall_actions", list(_wall_actions(folder))),
        (
            "Supports",
            [support_demand(r["detail"], r["connection_kN"]) for r in sections]
            + [support_demand("FVD", 3000.0), support_demand("FVD_120pct", 3600.0)],
        ),
        ("Summary", summary),
    ):
        save(out / (name + ".csv"), data)
    return summary


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        print(json.dumps(_opensees(), allow_nan=False))
    else:
        import argparse

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("root", type=Path)
        parser.add_argument("out", type=Path)
        parser.add_argument("--chs", type=Path)
        opt = parser.parse_args()
        build(opt.root, opt.out, opt.chs)
