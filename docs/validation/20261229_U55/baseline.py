"""Extract frozen Preview50 elastic results. No model mutation or solver import.

Usage: python -B baseline.py <Preview50 directory> <new output directory>
Filenames in the Case receipt are relocated to that exact study by layout.
[REF tools/preview50_sizing/README.md]
"""

import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath

T = defaultdict(list)
SHA = lambda data: hashlib.sha256(data).hexdigest()
PLATES = [55, 55, 50, 45, 40] + [36] * 20


def need(ok, msg):
    """Reject incomplete or inconsistent evidence. [REF tools/preview50_sizing/README.md]"""
    if not ok:
        raise ValueError(msg)


def same(x, y):
    """Compare frozen numeric fields. [REF tools/preview50_sizing/README.md]"""
    need(math.isclose(float(x), float(y), rel_tol=1e-7, abs_tol=1e-6), (x, y))


def extract(base, name):
    """Read one model and its receipts. [REF tools/preview50_sizing/README.md]"""
    case = base / "Cases" / name
    study = "Preview50"
    intro = dict(profile=study, layout=name)

    def load(path):
        raw = path.read_bytes()
        T["Receipts"].append(
            dict(
                **intro,
                file=path.relative_to(base).as_posix(),
                bytes=len(raw),
                sha256=SHA(raw),
            )
        )
        if path.suffix == ".csv":
            return list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        return json.loads(raw)

    def local(path):
        parts = PureWindowsPath(path).parts
        pos = parts.index("Cases")
        need(parts[pos + 1] == name and ".." not in parts, "case")
        return base.joinpath(*parts[pos:])

    b = load(base / "Build" / f"Built{name}.json")
    solved = load(base / "Build" / f"Solved{name}.json")
    cfg = load(case / "OpenSees_Complete_Model_Config_V118.json")
    need(
        T["Receipts"][-1]["sha256"] == b["config"] == solved["config_sha256"], "config"
    )
    model = case / "OpenSees_Complete_Model_Data_V118.json"
    with model.open("rb") as f:
        need(
            hashlib.file_digest(f, "sha256").hexdigest()
            == b["model_sha256"]
            == solved["model_sha256"],
            "identity",
        )
    T["Receipts"].append(
        dict(
            **intro,
            file=model.relative_to(base).as_posix(),
            bytes=model.stat().st_size,
            sha256=b["model_sha256"],
        )
    )
    core = cfg["core_trial"]
    need(
        core["plate_schedule_mm"] == PLATES
        and Counter(core["plate_by_object_mm"].values())
        == {55: 22, 50: 11, 45: 11, 40: 11, 36: 220},
        "plate map",
    )
    need(
        b["layout"] == name
        and solved["status"] == "FINISHED"
        and len(solved["jobs"]) == 13,
        "stages",
    )
    J = {j["key"]: j for j in solved["jobs"] if j["status"] == "DONE"}
    need(len(J) == 13, "completion")
    same(b["dead_kN"] + b["live_kN"], b["full_D_L_kN"])
    same(b["model_D_03L_kN"] - b["removed_at_base_kN"], b["active_Table5_kN"])
    same(
        b["dead_kN"] + 0.3 * (b["live_kN"] - b["level25_roof_kN"]), b["model_D_03L_kN"]
    )
    T["Weights"].append(
        dict(
            **intro,
            **{
                k: b[k]
                for k in (
                    "model_sha256",
                    "config",
                    "CHS",
                    "FVD",
                    "pairs",
                    "dead_kN",
                    "live_kN",
                    "level25_roof_kN",
                    "full_D_L_kN",
                    "capacity_D_halfL_kN",
                    "model_D_03L_kN",
                    "removed_at_base_kN",
                    "active_Table5_kN",
                    "plated_piers",
                )
            },
            levels_1_5_mm="55/55/50/45/40",
            levels_6_25_mm=36,
            plate_objects=275,
            objects_55mm=22,
            uniform55=False,
            stages=len(J),
            design_acceptance=solved["design_acceptance"],
        )
    )

    def identity(data):
        need(data["model_sha256"] == b["model_sha256"], "model mismatch")
        if "config_sha256" in data or "model_config_sha256" in data:
            need(
                data.get("config_sha256", data.get("model_config_sha256"))
                == b["config"],
                "config mismatch",
            )

    initial = load(local(J["IS_INITIAL"]["log"]).parent / "IS_INITIAL/Initial.json")
    identity(initial)
    for state in ("ULS", "SLS"):
        fields = dict(**intro, state=state)

        def job(kind, field="output"):
            return local(J[f"{kind}_{state}"][field])

        drift = job("DRIFT", "log").parent / ("DRIFT_" + state)
        esm = load(drift / "ESM_Drift_and_PDelta.json")
        ef = load(drift / "ESM_Drift_and_PDelta.csv")
        ray = load(job("RAYLEIGH") / "Rayleigh_Check.json")
        mo = load(job("MODAL") / "02_RESULTS/NBC105_Modal_V111.json")
        mr = load(job("MRSM") / "02_RESULTS/MRSM_Results_V132.json")
        for source in (ray, mo, esm):
            identity(source)
            need(source.get("state", source.get("limit_state")) == state, "state")
        need(
            ray["agrees"] and mo["returned_modes"] == len(mo["rows"]) == 96,
            "modal or Rayleigh",
        )
        need(len(esm["damper_hosts_left_out"]) == b["FVD"], "hosts")
        combinations = {}
        for folder, method, count in [("03_ESM", "ESM", 17), ("05_MRSM", "MRSM", 16)]:
            d = case / folder / "RUNS" / ("LINEAR_FOUNDATION_" + state)
            files = sorted(d.glob("*/*/02_RESULTS/Linear_Combination_Source.json"))
            need(len(files) == (count if state == "ULS" else 8), "combination count")
            keys = set()
            for f in files:
                link = load(f)
                identity(link)
                need(
                    link["method"] == method
                    and link["limit_state"] == state
                    and link["wall_concrete"] == "BESIDE_PLATE"
                    and len(link["physical_supports"]) == 32,
                    "method",
                )
                need(
                    combinations.setdefault(method, link) == link,
                    "inconsistent combination sources",
                )
                key = f.parents[2].name
                item = load(f.with_name(key + ".json"))
                identity(item)
                expected = (
                    "Static" if key == "ULS_GRAVITY" and method == "ESM" else method
                )
                need(
                    key not in keys
                    and item["case"] == key
                    and item["method"] == expected
                    and item["state"] == state,
                    "case",
                )
                keys.add(key)
                T["LoadCases"].append(
                    dict(
                        **fields,
                        **{
                            k: item.get(k)
                            for k in (
                                "method",
                                "case",
                                "clause",
                                "system",
                                "status",
                                "response_basis",
                                "E_factor",
                                "Ex_factor",
                                "Ey_factor",
                                "X_eccentricity",
                                "X_response_case",
                                "Y_eccentricity",
                                "Y_response_case",
                                "additional_action",
                                "additional_factor",
                            )
                        },
                        factors=json.dumps(
                            item["load_pattern_factors"],
                            sort_keys=True,
                            separators=(",", ":"),
                        ),
                    )
                )
        comb = combinations["MRSM"]
        cm = comb["modal"]
        need(
            cm["modes_recovered"]
            == cm["modes"]
            == (48 if name == "M0" and state == "SLS" else 96),
            "recovered modes",
        )
        if name == "M0" and state == "ULS":
            retry = load(base / "Recovery96/ULS/MRSM/Linear_Combination_Source.json")
            need(retry["modal"] == cm, "retry")
        for key, q in sorted(cm["cases"].items()):
            ref = comb["esm_axes"][key[0]]["base_shear_kN"]
            same(
                math.hypot(q["cqc_base_shear_kN"], q["residual_base_reaction_kN"]),
                q["unscaled_base_shear_kN"],
            )
            same(q["force_scale"], max(1, ref / q["unscaled_base_shear_kN"]))
            same(
                q["scaled_base_shear_kN"],
                q["force_scale"] * q["unscaled_base_shear_kN"],
            )
            T["CombinationSpectra"].append(
                dict(
                    **fields,
                    case=key,
                    reference_ESM_kN=ref,
                    **q,
                    mass_pct=cm["mass_percent"][key[0]],
                    modes=cm["modes"],
                    damping=cm["damping"],
                    omitted_force=cm["omitted_force_treatment"],
                    residual_zpa_m_s2=cm["residual_zpa_m_s2"],
                    geometry=comb["geometry"],
                    stiffness_basis=comb["stiffness_basis"],
                    wall_concrete=comb["wall_concrete"],
                    coupling_basis=comb["coupling_beam_basis"],
                    support_count=len(comb["physical_supports"]),
                    acceptance=comb["design_acceptance"],
                )
            )
        cases = defaultdict(list)
        for r in ef:
            cases[r["case"]].append(r)
        need(len(cases) == esm["combinations"], "ESM cases")
        for key, group in sorted(cases.items()):
            need(
                sorted(int(r["storey"]) for r in group) == list(range(1, 26)),
                "ESM floors",
            )
            r = max(group, key=lambda t: float(t["design_drift"]))
            roof = max(group, key=lambda t: int(t["storey"]))
            same(r["use"], float(r["design_drift"]) / float(r["limit"]))
            T["ESMCases"].append(
                dict(
                    **fields,
                    case=key,
                    axis=r["axis"],
                    storey=r["storey"],
                    elastic_first=r["elastic_drift_first_order"],
                    elastic_pdelta=r["elastic_drift_pdelta"],
                    design_drift=r["design_drift"],
                    limit=r["limit"],
                    use=r["use"],
                    pdelta_ratio=r["pdelta_ratio"],
                    roof_master_first_mm=roof["master_first_mm"],
                    roof_master_pdelta_mm=roof["master_pdelta_mm"],
                    theta_max=max(float(t["theta"]) for t in group),
                )
            )
        for axis in "XY":
            z = dict(**fields, axis=axis)
            cases = {k: v for k, v in mr.items() if k.startswith(axis + "_")}
            need(
                set(cases) == {axis + "_" + k for k in ("E0", "Eplus", "Eminus")},
                "eccentric cases",
            )
            e = esm["esm_axes"][axis]
            a = ray["axes"][axis]
            ss = esm["summary"][axis]
            for k in ("rayleigh_s", "empirical_s", "adopted_s"):
                same(a[k], e[k])
            same(a["limit_s"], 1.25 * a["empirical_s"])
            same(a["adopted_s"], min(a["limit_s"], a["rayleigh_s"]))
            same(e["seismic_weight_kN"], b["active_Table5_kN"])
            same(
                ss["design_drift"],
                max(float(r["design_drift"]) for r in ef if r["axis"] == axis),
            )
            for key, q in sorted(cases.items()):
                identity(q)
                sp = q["spectrum_basis"]
                need(
                    q["limit_state"] == state
                    and q["axis"] == axis
                    and len(q["modal_rows"]) == 96
                    and q["support_case"] == "PHYSICAL_32",
                    "spectrum",
                )
                same(sp["esm_reference_period_s"], e["adopted_s"])
                same(sp["esm_reference_weight_kN"], e["seismic_weight_kN"])
                same(q["reference_ESM_base_shear_kN"], e["base_shear_kN"])
                same(
                    q["mass_participation_percent"],
                    mo["cumulative_U" + axis + "_percent"],
                )
                raw = q["unscaled_modal_base_shear_kN"]
                same(q["force_scale"], max(1, e["base_shear_kN"] / raw))
                same(q["scaled_modal_base_shear_kN"], q["force_scale"] * raw)
                same(q["displacement_scale_from_7_5"], 1)
                hist = sorted(q["stories"], key=lambda r: r["story_number"])
                need(
                    [t["story_number"] for t in hist] == list(range(1, 26)),
                    "MRSM floors",
                )
                same(hist[-1]["height_m"], 99.6)
                for r in hist:
                    T["Profiles"].append(dict(**z, case=key, **r))
                peak = max(hist, key=lambda r: r["design_drift_ratio"])
                T["Spectra"].append(
                    dict(
                        **z,
                        case=key,
                        ecc_sign=q["accidental_eccentricity_sign"],
                        raw_kN=raw,
                        reference_ESM_kN=e["base_shear_kN"],
                        force_scale=q["force_scale"],
                        scaled_kN=q["scaled_modal_base_shear_kN"],
                        support_base_kN=q["scaled_support_base_shear_kN"],
                        support_error_pct=q["support_cqc_error_percent"],
                        displacement_scale=q["displacement_scale_from_7_5"],
                        drift_amp=q["drift_amplification"],
                        peak_floor=peak["story_number"],
                        drift=peak["design_drift_ratio"],
                        limit=ss["limit"],
                        use=peak["design_drift_ratio"] / ss["limit"],
                        roof_design_mm=1000 * hist[-1]["design_displacement_m"],
                        mass_pct=q["mass_participation_percent"],
                    )
                )
            gov = max(T["Spectra"][-3:], key=lambda r: r["drift"])
            ma = mo["cumulative_U" + axis + "_percent"]
            need(min(ma, cm["mass_percent"][axis]) >= 90, "low mass")
            modes = mo["rows"]
            m90 = mo["first_mode_reaching_target"][axis]
            ip = initial["summary"][axis]
            T["Settings"].append(
                dict(
                    **z,
                    **esm["site"],
                    height_m=a["height_m"],
                    Aw_candidate_m2=a["aw_m2"],
                    empirical_s=a["empirical_s"],
                    cap_s=a["limit_s"],
                    rayleigh_s=a["rayleigh_s"],
                    adopted_s=a["adopted_s"],
                    governs=a["governs"],
                    eligible_ESM=e["eligible"],
                    seismic_kN=e["seismic_weight_kN"],
                    cd=sp["esm_reference_design_cd"],
                    ESM_kN=e["base_shear_kN"],
                    ESM_case=ss["case"],
                    ESM_floor=ss["storey"],
                    ESM_drift=ss["design_drift"],
                    ESM_kd=esm["factors"]["kd"],
                    ESM_amp=esm["factors"]["amplifier"],
                    drift_limit=ss["limit"],
                    ESM_pdelta_ratio=ss["pdelta_ratio_at_worst_storey"],
                    theta_max=ss["theta_max"],
                    initial_ULS_case=ip["case"] if state == "ULS" else "",
                    initial_ULS_pdelta=ip["pdelta_ratio"] if state == "ULS" else "",
                    initial_ULS_storey=ip["storey"] if state == "ULS" else "",
                    eigen_T1_s=modes[0]["period_s"],
                    modes=mo["returned_modes"],
                    mass_pct=ma,
                    mode90=m90,
                    T90_s=modes[m90 - 1]["period_s"],
                    damping=sp["modal_damping_ratio"],
                    combination=q["combination"],
                    MRSM_case=gov["case"],
                    MRSM_floor=gov["peak_floor"],
                    MRSM_drift=gov["drift"],
                    MRSM_roof_same_case_mm=gov["roof_design_mm"],
                    MRSM_raw_kN=gov["raw_kN"],
                    MRSM_scaled_kN=gov["scaled_kN"],
                    MRSM_scale=gov["force_scale"],
                    MRSM_disp_scale=gov["displacement_scale"],
                    MRSM_amp=gov["drift_amp"],
                    MRSM_drift_basis=q["drift_basis"],
                    tangent=q["modal_support_recovery"],
                    wall_basis=q["wall_flexural_stiffness_basis"],
                    wall_factor=q["wall_stiffness_factor"],
                    slab_factor=cfg[
                        "slab_bending_factor" + ("_sls" if state == "SLS" else "")
                    ],
                    mass_policy=q["seismic_mass_policy"],
                    support_case=q["support_case"],
                    combo_modes=cm["modes"],
                    combo_mass_pct=cm["mass_percent"][axis],
                    combo_geometry=comb["geometry"],
                    combo_stiffness=comb["stiffness_basis"],
                    combo_RC=comb["wall_concrete"],
                    hosts_removed=len(esm["damper_hosts_left_out"]),
                    acceptance=solved["design_acceptance"],
                )
            )


if __name__ == "__main__":
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    base, dest = map(Path, sys.argv[1:])
    need(not dest.exists(), "fresh destination required")
    for n in range(7):
        extract(base, f"M{n}")
    counts = dict(
        Settings=28,
        Spectra=84,
        CombinationSpectra=56,
        Profiles=2100,
        LoadCases=343,
        Weights=7,
        ESMCases=168,
    )
    for key, count in counts.items():
        need(len(T[key]) == count, (key, len(T[key])))
    dest.mkdir(parents=True)
    for key, records in T.items():
        with (dest / (key + ".csv")).open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
            w.writeheader()
            w.writerows(records)
        print(key, len(records))
