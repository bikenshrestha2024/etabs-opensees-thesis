"""Closed common M2 Loma Prieta XY interval. Read only. No solver or queue imports.

[REF docs/source/docs/validation/20261230_FVD_T1/members.py.md]
"""
from collections import Counter, defaultdict
import csv
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261230_REVIEW49/Compare"),
                str(HERE.parent / "20261230_REVIEW49/Columns"),
                str(HERE.parent / "20261230_FVD_M246")]
import compare49 as r
import trial_devices

NAME = "M2_Loma-Prieta_XY_ULS_1"
END = "2ffb5ab7aa95c56c79e3650a0efa0acb9c7b49819f08c7876a180951bcc0821a"
LINEAR = "84f3dd36b6225a3386d0be80b39a1209fbf46b686a07a95ace10a6ddf445a94f"
ANCESTOR = "dade6163929b8af1a03690c83a8c62815f11b0ccf43ffe788ed31a724dbb4409"
SIGNED = {"pier": "Whole pier shear", "plate_shear": "In-plane shear",
          "plate_NMV": "Concurrent N, M and V", "net_RC_stress": "Net concrete stress",
          "wall_storey": "Storey shear"}


def _bind(root, target, folder, data):
    end = r.read(target / "Finished.json", END)
    identity = r.read(target / "Identity.json", end["identity_sha256"])
    job = identity["job"]
    assert job["layout"] == "M2" and end["run"] == NAME
    assert not any((p / flag).exists() for p in [folder, target] for flag in ["Failed.json", "Error.json"])
    plan = job["plan"]
    assert (plan["start_s"], plan["duration_s"], plan["modes"], plan["scale"]) == (4.355, 5.5, 96, 1)
    legs = trial_devices._sample_run(root, target, None)
    assert len(legs) == 20 and all(x["stage"] == "INTERVAL DONE" and x["level"] == 13 for x in legs)
    card = r.read(folder / "Inputs.json")
    config = r.read(folder / "Nonlinear_RC_Config.json")
    assert config.keys() - identity["config"].keys() == r.PATHS
    assert all(config[k] == value for k, value in identity["config"].items())
    for key, record, direction in zip("xy", card["records"], "AB", strict=True):
        assert record["event"] == "Loma Prieta" and record["component"] == direction
        assert record["source_sha256"] == job["source_" + key + "_sha256"]
        r.sha(Path(config[key + "_path"]), record["source_sha256"])
    for kind, key in (("Data", "model_sha256"), ("Config", "config_sha256")):
        assert job[key] == card[key] == identity["binding"][key]
        r.sha(data.parent / "isolated_model" / f"OpenSees_Complete_Model_{kind}_V118.json", job[key])
    bars = root / "Bars/M2"
    v = r.read(bars / "Verified.json", identity["bars_sha256"])
    header = bars / "HeaderMap.csv"
    r.sha(header, v["sha256"][header.name])
    for name, key in [("Reinforcement_Design.json", "expected_reinforcement_sha256"),
                      ("Wall_Boundary_Zones.json", "expected_boundary_sha256"),
                      ("Coupling_Beam_Strength.json", "coupling_beam_demand_sha256")]:
        # Two secondary cards are re-serialized at runtime. Verify both byte
        # digests against their own receipts, then compare every parsed value.
        assert r.read(folder / name, config[key]) == r.read(bars / name, v["sha256"][name])
    design = r.read(folder / "Reinforcement_Design.json")
    for k in ("model_sha256", "config_sha256", "layout"):
        assert job[k] == v[k] == design[k]
    assert design["steel_fy_MPa"] == 550 and design["mechanical_frame_sha256"] == job["frame_sha256"]
    assert len(design["walls"]) == 225 and design["plate_schedule_mm"] == job["plate_schedule_mm"]
    assert all(w["thickness_mm"] == w["net_mm"] + w["plate_mm"] == 600 and
               w["plate_mm"] == (55 if w["z_m"] < 20 else 36) for w in design["walls"])
    name = "Designed_Reinforcement_In_Model.json"
    expected = r.read(bars / name, v["sha256"][name])
    actual = r.read(data / name)
    assert all(actual[k] == value for k, value in expected.items())
    assert actual["frame_elements"] == 3750 and actual["wall_shells_with_steel_plate"] == 3200
    assert actual["design_sha256"] == config["expected_reinforcement_sha256"]
    assert not r.read(data / "Nonlinear_Member_Inventory.json")["problems"]
    h = r.read(folder / "Coupling_Beam_Strength.json")
    assert h["support_case"] == "PHYSICAL_32" and h["nmodes"] == 96
    assert h["geometry"] == dict(depth_m=1.5, fck_mpa=45., ln_m=2., tw_m=.6)
    done = r.read(folder / "Completed.json", end["completed_sha256"])
    summary = r.read(data / "Case_Summary.json")
    assert summary in done["summary"]["cases"] and done["devices"] == 20
    assert done["status"] == "NONLINEAR_RC_PROCESS_FINISHED" and summary["model_sha256"] == job["model_sha256"]
    assert summary["completion_gate"] == end["gate"] == r.read(data / "Accepted_History_Completion_Gate.json")
    diag = summary["diagnostics"]
    assert diag["accepted_test_tolerance"] == 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None and r.read(data / "Energy_Balance.json")["status"] == "PASS"
    r.sha(data / "Member_History.f32", end["member_sha256"])
    audit = r.audit.Audit(data)
    for name in ("gate", "catalog", "members", "native", "piers", "history", "devices"):
        getattr(audit, name)()
    gaps = [x for x in audit.cover if x["status"] in ("UNAVAILABLE", "PARTIAL", "SIGN OPEN", "ERROR")]
    assert len(gaps) == 1 and gaps[0]["status"] == "SIGN OPEN" and gaps[0]["rows"] == 44980
    assert len(audit.time) == 2249 and len(audit.sel) == 276 and audit.nb == 0 and audit.nf == 20
    return end, identity, design, actual, audit.time, header


def _linear(root, run, design):
    from components.nonlinear_time_history import bar_pack

    chosen = r.read(root / "Linear/T1_M2_AISC.json", LINEAR)
    assert chosen["model_sha256"] == design["model_sha256"]
    legacy = r.read(root.parent / "Linear_Results.json", ANCESTOR)
    aligned = bar_pack.design_rows(design, chosen)
    wrong = bar_pack.design_rows(design, legacy)
    groups = defaultdict(list)
    actual = r.rd.member_rows(run, aligned)
    assert len(actual) == 29340 and actual == r.rd.member_rows(run, wrong)
    for item in actual:
        groups[item["check"]].append(item)
    differences = []
    for family, field in (("beams", "use"), ("columns", "use"), ("columns", "N_kN"), ("columns", "Mr_kNm")):
        prev = [x[field] for x in wrong[family]]
        new = [x[field] for x in aligned[family]]
        differences.append(dict(family=family, field=field, total=len(prev),
                                changed=sum(x != y for x, y in zip(prev, new, strict=True)),
                                ancestor_max=max(prev), matched_max=max(new),
                                ancestor_sha256=ANCESTOR, matched_sha256=LINEAR))
    return groups, differences


def _extra(groups, run, data, design, actual, header):
    import numpy as np

    def add(key, level, member, demand, limit, record=""):
        groups[key].append(dict(storey=level, member=member, demand=demand, limit=limit,
                                use=demand / limit, record=record))
    dims, limits = r.sections(design)
    mapped = {int(x["element"]): x for x in run["states"] if x["category"] in ("BEAM", "COLUMN")}
    assert mapped.keys() == dims.keys()
    receivers = {uid for kind, uid, b, h, *_ in dims.values() if (b, h) == (950, 1150)}
    assert len(receivers) == 56
    assert all(int(row["storey"]) in (13, 25) for row in mapped.values() if row["member"] in receivers)
    cores = {}
    for group in run["index"]["native"]:
        name = group["file"]
        if name.startswith(("Beam_Peak_Core_", "Column_Peak_Core_")):
            record, values = r.read_peaks(data, name)
            assert record["channels"][1] == "core_strain"
            for tag, v in zip(record["tags"], values[0, :, 1], strict=True):
                assert math.isfinite(v)
                cores[tag] = max(cores.get(tag, 0.), -float(v))
    assert cores.keys() == dims.keys()
    material = {int(x["element"]): x for x in r.rows(data / "Material_States.csv")}
    layouts = {s["section_tag"]: s for s in actual["layouts"] if "section_tag" in s}
    for tag, state in mapped.items():
        kind, uid = dims[tag][:2]
        assert kind == state["category"] and uid == state["member"]
        sec = layouts[actual["frame_section"][str(tag - run["index"]["frame_tag_base"])]]
        s, member, k = state["storey"], f"{uid} / {tag}", kind.lower()
        assert math.isclose(float(state["core_strain_limit"]), sec["eps_cu"], rel_tol=1e-5)
        assert (cores[tag] >= sec["eps_cu"]) == (material[tag]["state"] == "CORE_CRUSHED")
        add(k + "_core_native", s, member, cores[tag], sec["eps_cu"])
        add(k + "_cover", s, member, abs(float(material[tag]["cover_compression_strain"])), abs(sec["eps_cover_lost"]))
        add(k + "_yield", s, member, float(state["yield_ratio"]), 1.)
    headers = {x["object"]: x for x in r.rows(header)}
    coupling = r.rt._coupling(run).rows
    assert len(headers) == len(coupling) == 100
    for item in coupling:
        match = headers[item["beam"]]
        assert math.isclose(float(match["hinge_nominal_kN"]), item["capacity_kN"], rel_tol=2e-5)
        add("coupling_design_ref", item["storey"], item["beam"], item["shear_kN"],
            float(match["design_strength_kN"]))
    names, channels, series = run["members"].group("BEAM")
    tags, = [g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM"]
    assert len(set(tags)) == 3300 and len(set(names)) == 750
    for i, (tag, uid) in enumerate(zip(tags, names, strict=True)):
        kind, member, b, *_ = dims[tag]
        assert kind == "BEAM" and str(uid) == member
        vy, vz, torque = (np.asarray(series[:, i, channels.index(k)], float) for k in ("VY", "VZ", "T"))
        shear = np.hypot(vy, vz) + 1600 * abs(torque) / b
        peak = int(np.argmax(shear))
        add("beam_uncapped", mapped[tag]["storey"], f"{member} / {tag}", shear[peak],
            limits[tag], 4.355 + float(run["members"].time[peak]))

def _pmm(run, data, design, clock, *, start=4.355, samples=276, alternatives=True):
    import json
    import numpy as np
    from pmm49 import section, evaluate

    info = {idx + run["index"]["frame_tag_base"]: obj for obj in design["frame_map"]
            if obj["kind"] == "COLUMN" for idx in obj["indices"]}
    names, labels, history = run["members"].group("COLUMN")
    tags, = [g["tags"] for g in run["members"].index["groups"] if g["category"] == "COLUMN"]
    assert len(set(tags)) == len(info) == 450 and info.keys() == set(tags)
    assert "Frame N is positive in tension" in run["members"].index["sign"]
    fields, forces = r.audit.matrix(data / "Column_Axial_History.csv")
    t = run["members"].time.astype(float)
    sel = np.searchsorted(clock, t - 1.e-6)
    np.testing.assert_allclose(clock[sel], t, rtol=0, atol=1.e-6)
    np.testing.assert_allclose(forces[:, 0], clock, rtol=0, atol=1.e-6)
    assert len(sel) == samples and sel[-1] == len(clock) - 1 and np.all(np.diff(sel) > 0)
    cages = {}
    ends = {(int(v["element_tag"]), v["end"]): v for v in r.rows(data / "Concurrent_Final_Frame_Actions.csv")}
    checks, flags, sensitivities = [], [], []
    for j, (tag, name) in enumerate(zip(tags, names, strict=True)):
        floor = run["index"]["storey_of"][str(tag)] + 1
        assert name == info[tag]["member"] and fields[1+j] == f"C{name}_S{floor}_N_kN"
        sec = info[tag]["matched_id"]
        if sec not in cages:
            obj = design["sections"][sec]
            assert [float(obj[k]) for k in ("width_mm","depth_mm","fck_MPa","fy_MPa")] == [1300,1300,45,550]
            cages[sec] = section(1300, [tuple(pt) for pt in json.loads(obj["fibres_y_z_mm_area_mm2"])])
        axial = -history[:, j, labels.index("N")].astype(float)
        np.testing.assert_allclose(forces[sel, 1+j], axial, rtol=1e-6, atol=1e-4)
        for end, sign in [("I", 1), ("J", -1)]:
            my, mz = (history[:, j, labels.index(c + end)].astype(float) for c in ("MY_", "MZ_"))
            np.testing.assert_allclose([axial[-1]*sign, my[-1], mz[-1]],
                                       [float(ends[tag,end][c]) for c in ("N_kN", "My_kNm", "Mz_kNm")],
                                       rtol=2e-6, atol=5e-5)
            ratios, outside = evaluate(cages[sec], axial, my, mz, 3800 if floor in (13,25) else 4000)
            assert not np.any(outside) and np.isfinite(ratios).all()
            def point(idx):
                return dict(column=name, end=end, storey=floor, record_s=start + float(clock[sel[idx]]),
                            compression_kN=axial[idx], My_kNm=my[idx], Mz_kNm=mz[idx],
                            ratio=ratios[idx], samples=len(sel), above=int((ratios > 1).sum()))

            checks.append(point(int(np.argmax(ratios))))
            flags.extend(point(idx) for idx in np.flatnonzero(ratios > 1))
            if alternatives and name in ("193", "199"):
                assert floor == 25 and sec == "87100a76a6198922"
                base = [tuple(p) for p in json.loads(design["sections"][sec]["fibres_y_z_mm_area_mm2"])]
                larger = [tuple(p) for p in json.loads(
                    design["sections"]["091c9effa2b58d55"]["fibres_y_z_mm_area_mm2"])]
                assert len(base) == 20 and len(larger) == 28 and set(base) < set(larger)
                assert all(math.isclose(area, math.pi * 36 ** 2 / 4) for _, _, area in larger)
                mid = base + [(x, z, base[0][2]) for x, z in [(0, 576), (0, -576), (576, 0), (-576, 0)]]
                for variant, pts in [("Installed", base), ("Mid-face sensitivity", mid),
                                     ("Existing 28-bar cage", larger)]:
                    alt = section(1300, pts)
                    u, off = evaluate(alt, axial, my, mz, 3800)
                    assert np.isfinite(u).all() and not off.any()
                    k = int(np.argmax(u))
                    sensitivities.append(dict(column=name, end=end, storey=floor, variant=variant,
                        bars=alt.bars, diameter_mm=36, area_mm2=alt.area, added_mm2=alt.area-cages[sec].area,
                        ratio=u[k], record_s=4.355 + float(clock[sel[k]]), samples=len(sel),
                        above=int((u > 1).sum()), basis="M2 sampled forces held fixed"))
    assert len(checks) == 900 and len(flags) == sum(x["above"] for x in checks)
    assert len(sensitivities) == (12 if alternatives else 0)
    return sorted(checks, key=lambda x: -x["ratio"]), flags, sensitivities


def _summary(groups, signed, *, states=2249, samples=276, m2_coverage=True):
    specs = dict(r.rd.CHECKS)
    for k in ("beam", "column"):
        family = k.capitalize() + "s"
        specs[k + "_yield"] = r.rd.Check(family, "Bar yield reference", "ratio", "", True)
        specs[k + "_cover"] = r.rd.Check(family, "Cover loss reference", "strain", "", True)
        specs[k + "_core_native"] = r.rd.Check(family, "Native confined core strain", "strain", "")
    specs["beam_uncapped"] = r.rd.Check("Beams", "Uncapped torque sensitivity", "kN", "", True)
    specs["coupling_design_ref"] = r.rd.Check("Coupling beams", "Diagonal shear reference", "kN", "", True)
    for key, rows in groups.items():
        spec = specs[key]
        note = "Member envelope or project comparison"
        if key in {"beam_core", "column_core"}:
            # Keep the proxy as a diagnostic, per the native section check in Review 49.
            note = "Publisher compression proxy. Native concrete governs."
            spec = spec._replace(title="Compression proxy", side=True)
        elif key in {"plate_use", "beam_shear_torsion", "beam_uncapped"}:
            note = f"{samples} saved samples"
        elif key in {"damper_force", "damper_stroke"}:
            note = "20 legs. Margins applied once. Two axis envelopes."
        elif key in {"beam_core_native", "column_core_native"}:
            note = "All-step concrete envelopes"
        elif key == "plate_shear":
            note = "225 pier envelopes"
        yield _peak(key, r.NAMES[spec.member], spec.title, spec.unit, spec.side, rows, note)
    for key, rows in signed.items():
        items = [dict(storey=z["storey"], member=z["object"], record=z["time_s"],
                      use=z["ratio"], demand=z["ratio"], limit=1.) for z in rows]
        row = rows[0]
        assert len(rows) == (50 if key == "wall_storey" else 375)
        yield _peak("signed_" + key, row["member"], SIGNED[key], "ratio", row["role"] == "Comparison",
                    items, f"{states:,} accepted states")
    if not m2_coverage:
        return
    for family, key, title, status, note in [
        ("Brace", "brace", "Steel braces", "ABSENT", "20 hosts replaced. No retained brace in M2."),
        ("FVD", "device_sign", "Work sign", "GAP", "Ledger reconciled. Sign unverified."),
        ("Column", "column_pmm", "Axial and biaxial bending", "GAP", "1,973 states lack simultaneous end moments."),
        ("Joint", "joint", "Joint response", "GAP", "Elastic checks only."),
        ("Beam", "beam_history", "Simultaneous shear and torsion", "GAP",
         "276 sampled states. 1,973 states lack these paired member channels."),
    ]:
        yield dict(family=family, key=key, check=title, role="Coverage", status=status,
                   ratio="", demand="", capacity="", unit="", storey="", object="", record_s="",
                   rows=0, above="", coverage=note)


def _peak(key, family, title, unit, side, rows, note):
    assert all(math.isfinite(x["use"]) and x["use"] >= 0 and x["limit"] > 0 for x in rows)
    peak = max(rows, key=lambda x: x["use"])
    n = sum(x["use"] > 1 for x in rows)
    return dict(family=family, key=key, check=title, role="Comparison" if side else "Screen",
                status=("REVIEW" if side else "OVER") if n else "WITHIN", ratio=peak["use"],
                demand=peak["demand"], capacity=peak["limit"], unit=unit, storey=peak["storey"],
                object=peak["member"], record_s=peak.get("record", ""), rows=len(rows), above=n, coverage=note)


def _write(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _main(output, destination):
    root = output / "OutriggerBeams/T1/Nonlinear_M0_M6"
    if destination.exists() or destination.is_relative_to(root):
        raise ValueError("Use a fresh directory outside the queue.")
    r.prepare(output)
    target = root / "Runs" / ("OutriggerBeamsT1_" + NAME)
    folder = target / NAME
    data = folder / "NONLINEAR_RC/XY"
    end, identity, design, actual, clock, header = _bind(root, target, folder, data)
    run = r.result_book.load_run(folder)
    groups, differences = _linear(root, run, design)
    column_summary, flags, sensitivities = _pmm(run, data, design, clock)
    _extra(groups, run, data, design, actual, header)
    signed = {}
    r.signed_check(target, folder, data, identity, end, clock, run["members"], design, signed)
    peak = column_summary[0]
    summary = list(_summary(groups, signed))
    summary.append(dict(family="Column", key="column_pmm_sample", check="Axial and biaxial bending",
                        role="Comparison", status="REVIEW" if flags else "WITHIN", ratio=peak["ratio"],
                        demand=peak["ratio"], capacity=1., unit="ratio", storey=peak["storey"],
                        object=peak["column"] + " / " + peak["end"], record_s=peak["record_s"],
                        rows=sum(x["samples"] for x in column_summary), above=len(flags),
                        coverage="900 ends at 276 matched samples. Installed Fe550."))
    summary.sort(key=lambda row: (row["family"], row["role"], row["key"]))
    assert len({row["key"] for row in summary}) == len(summary)
    destination.mkdir(parents=True)
    _write(destination / "MemberChecks.csv", summary)
    _write(destination / "LinearAudit.csv", differences)
    _write(destination / "ColumnPMM.csv", column_summary)
    _write(destination / "ColumnFlags.csv", flags)
    _write(destination / "ColumnSensitivity.csv", sensitivities)
    print(Counter((row["role"], row["status"]) for row in summary))


if __name__ == "__main__":
    _main(*(Path(name).resolve() for name in sys.argv[1:]))
