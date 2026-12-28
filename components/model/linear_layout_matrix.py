"""Reconcile saved solver cases and independent placement screens without editing runs.

[REF docs/source/components/model/linear_layout_matrix.py.md]
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
from html import escape
import json
import math
from pathlib import Path

from components.model import outrigger_storey_sweep as sweep
from components.model.damper_hosts import trial_hosts
from components.model.outrigger_layout import CONFIG, MODEL, PRESETS, STOREYS
from components.model.run_all_checks import FOLDER, STATES
from components.nbc105.linear_combination_schedule import build_schedule
from components.shared.file_hashing import sha256_file


def check(condition, message):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    if not condition:
        raise ValueError(message)


def read(path):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    return json.loads(path.read_text(encoding="utf-8-sig"))


def latest(folder, pattern):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    paths = list(folder.glob(pattern))
    check(paths, f"Missing {folder} / {pattern}")
    return max(paths, key=lambda p: (p.stat().st_mtime_ns, p.name))


def bound(row, model, config):
    """Reject stale outputs, including changes limited to analysis settings.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    check(row["model_sha256"] == model and row.get("config_sha256", row.get("model_config_sha256")) == config,
          "Model or configuration differs. Re-run this stage for the selected export.")


def required():
    """The control has no outrigger. Each moved configuration has eleven placements.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    return {(name, k, state, method, axis) for name in PRESETS for k in ((0,) if name == "M0" else STOREYS)
            for state in STATES for method in ("ESM", "MRSM") for axis in "XY"}


def rankings(rows):
    """Minimise the larger edge drift across axes. Report 1% neighbours and the optional FVD screen.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    keys = {(r["layout"], r["storey"], r["limit_state"], r["method"], r["axis"]) for r in rows}
    check(len(keys) == len(rows) and keys == required(), "Missing or repeated placement, state, method or direction")
    for r in rows:
        fields = ["drift", "roof_mm", "base_shear_kN"]
        if r["method"] == "MRSM":
            check(90 <= r["mass_percent"] <= 100.001, "Review directional mass")
            if PRESETS[r["layout"]][2]:
                fields.extend(("damped_drift", "reduction"))
        check(all(math.isfinite(r[k]) and r[k] > 0 for k in fields), "Invalid placement result")
    raw = [{k: v for k, v in r.items() if k not in ("damped_drift", "reduction")} for r in rows]
    estimates = {(r["layout"], r["limit_state"], r["method"]): r for r in sweep.optimum(rows)
                 if r["axis"] == "GOVERNING"}
    output = []
    for r in sweep.optimum(raw):
        if r["axis"] != "GOVERNING":
            continue
        name, state, method = r["layout"], r["limit_state"], r["method"]
        extra = estimates[name, state, method] if PRESETS[name][2] and method == "MRSM" else {}
        output.append(dict(layout=name, state=state, method=method, best=r["storey"],
                           drift_pct=100*r["drift"], gain_vs_M0_pct=r["reduction_from_M0_percent"],
                           near=" ".join(map(str, r["within_one_percent"])), roof_best=r["roof_storey"],
                           fvd_estimate=extra.get("storey", ""), fvd_drift_pct=100*extra["drift"] if extra else ""))
    return output


def site_ok(site):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    return all(site.get(k) == v for k, v in sweep.SYSTEM.items() if k != "damping")


def combinations(folder, cfg, model, config, supports, *, allow_missing=False):
    """Check the signed pattern factors, receipt and support rows for each applicable combination.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    hosts = trial_hosts(folder, model, config, cfg)
    schedule = build_schedule(read(folder / MODEL), cfg, zoning=sweep.SYSTEM["Z"], review_root=folder,
                              model_sha256=model, model_config_sha256=config)
    for row in schedule:
        method = "MRSM" if row["method"] == "MRSM" else "ESM"
        state, case = row["state"], row["case"]
        entry = dict(layout=folder.name, state=state, case=case, clause=row["clause"], status=row["status"],
                     patterns=json.dumps(row["load_pattern_factors"], sort_keys=True), Ex=row["Ex_factor"],
                     Ey=row["Ey_factor"], X_ecc=row["X_eccentricity"], Y_ecc=row["Y_eccentricity"],
                     E=row["E_factor"], additional=row["additional_action"],
                     additional_factor=row["additional_factor"], note=row["note"], file="")
        if row["status"] in ("REQUIRES_RESPONSE_BASIS", "STATIC_LOADS_BOUND"):
            parent = folder / ("05_MRSM" if method == "MRSM" else "03_ESM") / "RUNS" / ("LINEAR_FOUNDATION_" + state)
            if allow_missing and not any((parent / case).glob("*/02_RESULTS/Linear_Combination_Source.json")):
                entry.update(status="AWAITING_SOLVER")
                yield entry
                continue
            src = latest(parent / case, "*/02_RESULTS/Linear_Combination_Source.json")
            card, terms = read(src), read(src.with_name(case + ".json"))
            if "core_trial" in cfg:
                check(card.get("damper_hosts_left_out") == hosts, f"Damper host mismatch in {src}")
                check(card["wall"]["aw_candidate_m2"] == cfg["core_trial"]["aw_m2"], f"Stale Aw in {src}")
            for item in (card, terms):
                bound(item, model, config)
            check(site_ok(card["site"]) and set(card["physical_supports"]) == supports and
                  card["method"] == method and card["limit_state"] == state, f"Combination basis differs in {src}")
            check(all(terms[key] == row[key] for key in ("case", "load_pattern_factors", "Ex_factor", "Ey_factor",
                                                          "X_eccentricity", "Y_eccentricity")), f"Factors differ in {src}")
            table = src.with_name(case + ".csv")
            with table.open(encoding="utf-8-sig") as stream:
                data = [v for v in csv.DictReader(stream) if v["support_tag"] != "GLOBAL_RESULTANT"]
            check({int(v["support_tag"]) for v in data} == supports and len(data) == 32 and
                  all(v["combination"] == case and all(math.isfinite(float(v[k])) for k in
                      ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")) for v in data),
                  f"Invalid reactions in {table}")
            entry.update(status="SOLVER_OUTPUT", file=str(table))
        yield entry


def _host_log(hosts, path, output=None):
    if hosts:
        text = path.read_text(encoding="utf-8", errors="replace")
        messages = [line for line in text.splitlines() if "[DAMPER HOSTS]" in line]
        check(messages and all(f"[DAMPER HOSTS] {len(hosts)} steel braces left out." in line for line in messages)
              and (output is None or str(output) in text), f"Verify damper host removal in {path}")


def direct(folder, state, model, config, tags):
    """Use the modal reference actually used in each spectrum run, including stand-alone retries.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    static_path = latest(folder / FOLDER, f"*/DRIFT_{state}/ESM_Drift_and_PDelta.json")
    path = latest(folder / "05_MRSM" / "RUNS" / state, "*/02_RESULTS/MRSM_Results_V132.json")
    modal_path = path.parent / "Modal_Reference" / state / "SEISMIC_SOURCE" / "NBC105_Modal_V111.json"
    modal, static, spectrum = read(modal_path), read(static_path), read(path)
    hosts = trial_hosts(folder, model, config, read(folder / CONFIG))
    if hosts:
        check(static.get("damper_hosts_left_out") == hosts, f"Check ESM damper hosts in {static_path}")
        _host_log(hosts, static_path.parent.parent / f"MRSM_{state}.log", path.parents[1])
    for item in (modal, static):
        bound(item, model, config)
    check(static["limit_state"] == state and site_ok(static["site"]), f"Wrong ESM site or state in {static_path}")
    check(set(spectrum) == {a+"_"+e for a in "XY" for e in ("E0", "Eplus", "Eminus")}, f"Incomplete MRSM in {path}")
    inputs = read(path.parents[1] / "00_INPUT_SOURCE/MRSM_Config_V132.json")
    check(site_ok(inputs) and inputs["damping"] == sweep.SYSTEM["damping"], f"Wrong MRSM site in {path}")
    for axis in "XY":
        cases = {k: v for k, v in spectrum.items() if k.startswith(axis)}
        esm = static["esm_axes"][axis]
        es = static["summary"][axis]
        # NBC 105:2025 §§5.5.1, 5.5.3, pp. 36–37. Compare ratios before displaying percent.
        limit = sweep.DRIFT_LIMITS[state]
        # Table 3-1, p. 19 and §§7.3–7.5, pp. 40–41. Scale force, preserve drift.
        # CQC background L206, Wilson, Der Kiureghian and Bayo (1981), doi:10.1002/eqe.4290090207.
        for k, value in cases.items():
            check(value["axis"] == axis and value["model_sha256"] == model and value["limit_state"] == state
                  and value["modal_numeric_sha256"] == modal["modal_numeric_sha256"]
                  and value["support_case"] == "PHYSICAL_32" and value["gravity_profile"] == "SEISMIC_SOURCE"
                  and value["mass_participation_percent"] >= 90 and value["displacement_scale_from_7_5"] == 1
                  and math.isclose(value["reference_ESM_base_shear_kN"], esm["base_shear_kN"], rel_tol=1e-6)
                  and value["scaled_modal_base_shear_kN"] >= .999999 * esm["base_shear_kN"]
                  and value["wall_stiffness_factor"] == (.5 if state == 'ULS' else .7)
                  and len(value["stories"]) == 25 and {v["story_number"] for v in value["stories"]} == set(range(1,26))
                  and all(math.isfinite(v["design_drift_ratio"]) and v["design_drift_ratio"] >= 0 for v in value["stories"]),
                  f"Review {k} mass, scaling, model, stiffness or storey coverage in {path}")
        peak, level, case = max((v["design_drift_ratio"], v["story_number"], k)
                                for k, c in cases.items() for v in c["stories"])
        centre = cases[axis + "_E0"]
        check(es["limit"] == limit and math.isfinite(es["design_drift"]) and es["design_drift"] > 0,
              f"Invalid ESM drift in {static_path}")
        tags.append(dict(layout=folder.name, state=state, axis=axis, model=model, config=config,
                         ESM=str(static_path), MRSM=str(path), modal=str(modal_path)))
        yield dict(layout=folder.name, state=state, axis=axis, T1_s=modal["rows"][0]["period_s"],
                   mass_pct=centre["mass_participation_percent"], W_kN=esm["seismic_weight_kN"],
                   T_ESM_s=esm["adopted_s"], Cd=esm["base_shear_kN"]/esm["seismic_weight_kN"],
                   ESM_kN=esm["base_shear_kN"], ESM_pct=100*es["design_drift"], ESM_level=es["storey"],
                   PDelta=es["pdelta_ratio_at_worst_storey"], theta_elastic=es["theta_max"],
                   MRSM_raw_kN=centre["unscaled_modal_base_shear_kN"], scale=centre["force_scale"],
                   MRSM_kN=centre["scaled_modal_base_shear_kN"], MRSM_pct=100*peak, MRSM_level=level,
                   governing=case, limit_pct=100*limit, ESM_eligible=esm["eligible"],
                   drift_screen="ABOVE" if max(peak, es["design_drift"]) > limit else "WITHIN")



def _static_records(tag):
    path = Path(tag["ESM"])
    def load_rows(source):
        with source.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        check(bool(rows), f"No drift rows in {source}")
        return rows

    rows = load_rows(path)
    replay = path.parent / "MasterReplay" / path.name
    if "master_pdelta_mm" not in rows[0] and replay.is_file():
        saved = read(replay)
        bound(saved, tag["model"], tag["config"])
        old = read(path)
        check(all(saved[k] == old[k] for k in ("limit_state", "site", "factors", "damper_hosts_left_out")),
              "Recorder replay changed the analysis basis")
        new = load_rows(replay)
        for a, b in zip(rows, new, strict=True):
            check(all(a[k] == b[k] for k in ("case", "axis", "storey")) and
                  all(math.isclose(float(a[k]), float(b[k]), rel_tol=1e-6, abs_tol=1e-10)
                      for k in ("height_m", "design_drift", "elastic_drift_first_order",
                                "elastic_drift_pdelta", "storey_gravity_kN", "storey_shear_kN")),
                  "Recorder replay differs from saved ESM")
        rows, path = new, replay
    return path.with_suffix(".csv"), rows


def _storey_records(tag, static, spectra):
    axis = tag["axis"]
    own = [r for r in static if r["axis"] == axis]
    cases = {k: v["stories"] for k, v in spectra.items() if k.startswith(axis + "_")}
    for level in range(1, 26):
        rows = [r for r in own if int(r["storey"]) == level]
        peaks = [(k, r) for k, group in cases.items() for r in group if int(r["story_number"]) == level]
        check(len(rows) == len({r["case"] for r in own}) == len({r["case"] for r in rows}) > 0
              and len(peaks) == len({k for k, r in peaks}) == 3, f"Missing or repeated floor {level}")
        worst = max(rows, key=lambda r: float(r["design_drift"]))
        peak, drift = max(peaks, key=lambda item: item[1]["design_drift_ratio"])
        heading, disp = max(peaks, key=lambda item: abs(item[1]["design_displacement_m"]))
        row = dict(layout=tag["layout"], state=tag["state"], axis=axis, storey=level,
                   height_m=float(worst["height_m"]), ESM_edge_pct=100 * float(worst["design_drift"]),
                   ESM_drift_case=worst["case"], ESM_shear_abs_kN=max(abs(float(r["storey_shear_kN"])) for r in rows),
                   MRSM_edge_pct=100 * drift["design_drift_ratio"], MRSM_drift_case=peak,
                   MRSM_design_mm=1000 * disp["design_displacement_m"], MRSM_disp_case=heading,
                   MRSM_shear_kN=max(abs(r["scaled_story_shear_kN"]) for _, r in peaks),
                   MRSM_Rz_rad=max(abs(r["diaphragm_Rz_envelope_rad"]) for _, r in peaks))
        if "master_pdelta_mm" in worst:
            master = max(rows, key=lambda r: abs(float(r["master_pdelta_mm"])))
            row.update(ESM_elastic_signed_mm=float(master["master_pdelta_mm"]), ESM_disp_case=master["case"],
                       ESM_Rz_abs_rad=max(abs(float(r["master_rz_rad"])) for r in rows))
        check(all(math.isfinite(v) for v in row.values() if isinstance(v, float)), "Nonfinite storey response")
        yield row


def recorder_tables(tables):
    """Index original recorder files without duplicating them. [REF docs/source/components/model/linear_layout_matrix.py.md]"""
    links, floors = [], []

    def link(layout, state, case, kind, path):
        ok = path.is_file() and path.stat().st_size > 0
        links.append(dict(layout=layout, state=state, case=case, channel=kind, status="Saved" if ok else "Missing",
                          file=str(path) if ok else ""))

    for r in tables["Gravity"]:
        root = Path(r["file"]).parent
        expected = {root / "Gravity_Response" / f"Gravity_{k}.csv" for k in
                    ("Load_Settlement", "Node_Displacements", "Support_Reactions")}
        expected.update(root / f"Gravity_GRAVITY_1.0D_1.0L_{k}.csv" for k in
                        ("Member_Actions", "Member_Action_Peaks", "Shell_Actions", "Wall_Pier_Actions",
                         "Coupling_Beam_Actions", "Joint_Transfer", "Diaphragm_Transfer", "Brace_Damper_Demand"))
        for path in sorted(expected.union(root.rglob("Gravity_*.csv"))):
            link(r["layout"], "Gravity", "1D + 1L", path.stem.removeprefix("Gravity_GRAVITY_1.0D_1.0L_"), path)
    for r in tables["Initial"]:
        if r["axis"] == "X":
            link(r["layout"], "Initial", "IS 7.2(d)", "Signed P-Delta", Path(r["file"]).with_suffix(".csv"))
    for r in tables["Combinations"]:
        if r["file"]:
            path = Path(r["file"])
            for kind, source in (("Reactions", path), ("Piers and coupling beams", path.with_name("Native_Wall_Section_Actions.csv")),
                                 ("N, Vy, Vz, T, My, Mz", path.with_name("Native_Member_Component_Envelopes.csv"
                                    if r["case"].startswith("MRSM_") else "Native_Member_Actions.csv"))):
                link(r["layout"], r["state"], r["case"], kind, source)
    seen = set()
    for tag in tables["Sources"]:
        layout, state = tag["layout"], tag["state"]
        path = Path(tag["MRSM"])
        first = (layout, state) not in seen
        try:
            source, rows = _static_records(tag)
            floors.extend(list(_storey_records(tag, rows, read(path))))
            if first:
                link(layout, state, "ESM", "Drift, P-Delta and storey shear", source)
        except (OSError, ValueError, KeyError) as exc:
            links.append(dict(layout=layout, state=state, case=tag["axis"], channel="Storeys", status=str(exc), file=""))
        if first:
            expected = {path.parent / f"{state}_{axis}_{ecc}_{channel}.csv" for axis in "XY"
                        for ecc in ("E0", "Eplus", "Eminus") for channel in
                        ("CQC_Story_Response_Profile", "Support_Reactions_V132", "Member_Actions", "Shell_Actions",
                         "Wall_Pier_Actions", "Coupling_Beam_Actions", "Joint_Transfer", "Diaphragm_Transfer",
                         "Brace_Damper_Demand", "Modal_Force_Equilibrium_V132")}
            for item in sorted(expected.union(path.parent.glob(f"{state}_*.csv"))):
                if len(item.stem.split("_", 3)) < 4:
                    continue
                _, axis, ecc, channel = item.stem.split("_", 3)
                link(layout, state, f"MRSM {axis} {ecc}", channel, item)
            seen.add((layout, state))
    tables.update(Storeys=floors, Recorders=links)


def gravity_check(folder, model, config, tables):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    # Project 1D + 1L benchmark. NBC 105:2025 §5.2, Table 5-1, p. 30 governs seismic mass separately.
    name = folder.name
    grav = latest(folder / "02_GRAVITY/RUNS", "**/GRAVITY_1.0D_1.0L/*/Direct_OpenSees_Gravity_Summary.json")
    g, result = read(grav), read(grav.with_name("Gravity_Result_V110.json"))
    _host_log(trial_hosts(folder, model, config, read(folder / CONFIG)), grav.with_name("Gravity_Run_V110.log"))
    ids = result["model_input_sha256"]
    supports = set(result["support_node_tags"])
    load = g["applied_downward_load_kN"]
    reaction = g["total_vertical_reaction_kN"]
    check(ids[MODEL] == model and ids[CONFIG] == config and g["ok"] and result["ok"] and
          g["profile"] == "GRAVITY_1.0D_1.0L" and g["support_case"] == "PHYSICAL_32" and
          len(supports) == g["support_count"] == 32 and load > 0 and abs(reaction-load) < .05,
          f"Check gravity for {name}")
    tables["Gravity"].append(dict(layout=name, load_kN=load, reaction_kN=reaction,
                                  residual_kN=reaction-load, supports=32, file=str(grav)))
    return supports


def initial_check(folder, model, config, tables):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    # IS 16700:2023 §7.2(d), p. 7. The initial P–Δ combination has a separate purpose from NBC §3.6.
    name = folder.name
    candidates = list((folder / FOLDER).glob("*/IS_INITIAL/Initial.json"))
    if candidates:
        path = max(candidates, key=lambda f: f.stat().st_mtime_ns)
        item = read(path)
        _host_log(trial_hosts(folder, model, config, read(folder / CONFIG)), path.parent.parent / "IS_INITIAL.log")
        bound(item, model, config)
        from components.nbc105.esm_drift_pdelta import checked_initial_rows
        check(site_ok(item["site"]), f"Check {path}")
        basis = path.parent.parent / "DRIFT_ULS" / "ESM_Drift_and_PDelta.json"
        static = read(basis) if basis.is_file() else None
        if static:
            bound(static, model, config)
        checked_initial_rows(item, read(folder / MODEL), read(folder / CONFIG), static=static)
        for axis in "XY":
            row = item["summary"][axis]
            tables["Initial"].append(dict(layout=name, axis=axis, storey=row["storey"], case=row["case"],
                signed_cases=4, ULS_basis_checked=static is not None,
                elastic_pct=100*row["elastic_drift_pdelta"], ratio=row["pdelta_ratio"], file=str(path)))


def collect(root):
    """Rebuild the overview from the solver files. Failed batch logs remain unmodified.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    study = read(root / sweep.STUDY / "Outrigger_Storey_Sweep.json")
    check(study["system"] == sweep.SYSTEM and study["wall_area_m2"] == sweep.WALL_AREA_M2, "Review site or wall areas")
    tables = dict(Gravity=[], Direct=[], Initial=[], Optimum=rankings(study["results"]),
                  Placements=study["results"], Combinations=[], Sources=[])
    for name in PRESETS:
        folder = root / name
        cfg = read(folder / CONFIG)
        model, config = sha256_file(folder / MODEL), sha256_file(folder / CONFIG)
        layout = cfg["outrigger_layout"]
        check(layout["variant"] == name and layout["storeys"] == ([] if name == "M0" else [13]),
              f"Wrong layout or storey in {folder}")
        for st in STATES:
            src = study["sources"][st]
            card = read(root / sweep.STUDY / st / "Unit_Responses.json")
            check(card["limit_state"] == st and card["parent_model_sha256"] == layout["source_sha256"][MODEL]
                  and card["responses_sha256"] == src["responses"], f"Stale unit response for {name} {st}")
            if name == "M0":
                bound(card, model, config)
                check(sha256_file(root / sweep.STUDY / st / "Unit_Responses.npz") == src["responses"],
                      f"Changed {st} unit responses")
            if name == "M0" or PRESETS[name][2]:
                check(src[name] == model, f"Stale {name} in {st} sweep")
            tables["Direct"].extend(direct(folder, st, model, config, tables["Sources"]))
        supports = gravity_check(folder, model, config, tables)
        tables["Combinations"].extend(combinations(folder, cfg, model, config, supports))
        initial_check(folder, model, config, tables)
    return tables


def reference_rows():
    """Map outputs to the clauses or publications used to interpret them.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    Printed pages are stable across the two NBC copies. The supplied PDF has
    one extra page at the front. After the soil maps the printed offset changes.
    """
    nbc = "NBC 105:2025 · Seismic Design of Buildings in Nepal (Second Revision)"
    is_tall = "IS 16700:2023 · Criteria for Structural Safety of Tall Concrete Buildings (First Revision)"
    bis = "Bureau of Indian Standards"
    web = "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf"
    rows = []

    def add(topic, use, title, authors, locator, pages, pdf="", table="", figure="", doi="", url=""):
        rows.append(dict(topic=topic, application=use, title=title, authors=authors, clause_or_method=locator,
                         printed_pages=pages, supplied_PDF=pdf, table=table, figure=figure,
                         DOI=doi, link=url or ("https://doi.org/" + doi if doi else "")))

    def code(topic, use, clause, pages, pdf, table="", figure=""):
        add(topic, use, nbc, "Government of Nepal, Ministry of Urban Development, DUDBC",
            clause, pages, pdf, table, figure, url=f"{web}#page={int(pdf.split('–')[0]) - 1}")

    add("OpenSeesMesh", "Verify solver tags, connectivity, fixities and diaphragm assignments.",
        "OpenSeesPy Documentation", "OpenSeesPy project", "§6 Output Commands", "",
        url="https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html")
    code("SteelBraces", "Conditional slenderness by physical layout. Verify classification, restraint and connections.",
         "Annex B §§6.1–6.2, Eqs. 6.1.1 and 6.1.2", "93–94", "116–117")
    code("BraceNeighbours", "Conditional axial and bending demand for members adjoining steel braces.",
         "Annex B §6.2, Eqs. 6.2.1–6.2.2", "94", "117")
    code("Direct · applicability", "Check ESM eligibility before using the static comparison for design.",
         "§3.2.1–3.2.2", "17", "38")
    code("Sections · stiffness", "Cracked wall and beam flexure. The shell E proxy and selected 10% J assignments are trials.",
         "§3.4", "18–19", "39–40", "3-1")
    code("Combinations", "Check direction, load factors and applicable actions against the project declarations.",
         "§§3.3, 3.6.1–3.6.3", "18–20", "39–41")
    code("Direct · spectrum", "Select the ESM or MRSM shape and site parameters. Confirm the site independently.",
         "§4.1.1–4.1.3", "21–26", "42–47", "4-1 to 4-3", "4-1, 4-2")
    code("Direct · hazard", "Confirm zoning, importance and applicability of vertical acceleration.",
         "§§4.1.4–4.1.5, 4.3", "25–27", "47–50", "4-4", "4-3")
    code("Gravity · seismic weight", "Use category-specific live load participation for mass. Full 1D + 1L is a separate project benchmark.",
         "§5.2", "30", "53", "5-1")
    code("Direct · system", "Verify the structural system before selecting ductility and overstrength factors.",
         "§5.3", "30–32", "53–55", "5-2")
    code("Storeys · drift", "Linear interstorey limits are 2.50% ULS and 0.60% SLS. Check both edges and eccentricities.",
         "§§5.5.1, 5.5.3, 5.6", "36–37", "59–60")
    code("Direct · ESM", "Trace design coefficient, base shear, vertical distribution and deflection scaling.",
         "§§6.1–6.5", "38–39", "61–62")
    code("Direct · MRSM", "Check modal participation, missing mass, CQC and force scaling. Peaks need not occur together.",
         "§§7.1–7.5", "40–41", "63–64")
    code("LTHA", "Elastic histories need separate motion and response evidence. Linear spectra cannot verify them.",
         "§8", "42–43", "65–66")
    code("NLTHA", "Check paired motions, XY and YX and response criteria separately. One orientation is a partial project check.",
         "§§9.3.1–9.3.3, especially §9.3.2.3(c)", "45–48", "68–71")
    code("NBCDesign · wall", "Check length/thickness and pier shear separately. Applying the ratio to an individual pier is a study assumption.",
         "Annex A §§5.1(3), 5.2", "76–77", "99–100")
    code("NBCDesign · openings", "Review boundary elements, diagonal bars, anchorage and opening reinforcement.",
         "Annex A §§5.3–5.6", "78–80", "101–103", figure="Annex A 5-1")
    add("Initial · P–Δ", "Project initial cases use 1.2D + 0.5L ± 1.5E. Keep the NBC combinations separate.",
        is_tall, bis, "§7.2(d)", "7", "9")
    add("Sections · slab", "Project conventional slab flexure uses 0.25 Ig at strength and 0.35 Ig at service.",
        is_tall, bis, "Slab row (i)", "7", "9", "5")
    add("ShearByMethod", "Supplementary comparison only. The tension and coupling reference is half the tabulated ceiling.",
        is_tall, bis, "§8.5.8", "13", "15")
    add("Core · shear reference", "M45 falls in the M40 and above category. The comparison uses 4 MPa before halving.",
        "IS 456:2000 · Plain and Reinforced Concrete — Code of Practice (Fourth Revision)", bis,
        "§40.2.3", "72–73", "73–74", "20")
    add("Opening stiffness trial", "Alternative RC coupling stiffness study only. Wall600 uses NBC beam factors.",
        "Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03 (2017)",
        "PEER Tall Buildings Initiative Working Group, co-chairs R. Hamburger and J. Moehle",
        "PEER Report 2017/06", "4-24", table="4-3",
        url="https://peer.berkeley.edu/sites/default/files/publications/"
            "tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73")
    # [REF L001 Smith and Willford (2007), pp. 501–517, doi:10.1002/tal.413]
    # [REF L233 Zhu, McKenna and Scott (2018), pp. 6–11, doi:10.1016/j.softx.2017.10.009]
    # Use the thesis index for bibliographic data. No publisher link is inferred for a missing record.
    index = Path(__file__).resolve().parents[2] / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv"
    papers = {}
    if index.is_file():
        with index.open(encoding="utf-8-sig", newline="") as stream:
            papers = {r["ID"]: r for r in csv.DictReader(stream) if r["ID"] in {"L206", "L001", "L233"}}
    for tag, topic, scope, pages in (
        ("L206", "Direct · CQC", "Modal correlation method supporting NBC §7.4.", "187–192"),
        ("L001", "FVD context", "Damped outrigger concept only. Device sizing needs the project force and stroke histories.", "501–517"),
        ("L233", "OpenSeesPy", "Software provenance. Project inputs and results require independent checks.", "6–11"),
    ):
        paper = papers.get(tag)
        if paper is None:
            add(topic, scope, "Missing literature record " + tag, "", tag, pages)
            continue
        add(topic, scope, paper["Title"], paper["Authors"].replace("; ", ", "),
            tag + " · " + paper["Publication_date_or_status"][:4], pages, doi=paper["DOI"])
    return rows


def render(out, tables):
    """Write a self-contained local review with relative CSV links and paths back to native results.

    [REF docs/source/components/model/linear_layout_matrix.py.md]
    """
    if "References" not in tables:
        tables = {**tables, "References": reference_rows()}
    pieces = ["""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>M0–M6 · Linear checks</title>
    <style>
    body{font:16px/1.5 system-ui;color:#19354b;background:#f1f6f7;max-width:1300px;margin:2rem auto;padding:0 2%}
    section,header{background:white;border-top:4px solid #137568;border-radius:6px;padding:1rem 1.4rem;margin-bottom:1rem}
    h1,h2{line-height:1.2;margin:.6rem 0}a{color:#076859}nav a{margin-right:1rem}
    div{overflow:auto;max-height:62vh}table{border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;width:100%}
    th,td{text-align:right;padding:.45rem .6rem;white-space:nowrap;border-bottom:1px solid #dae3e7}
    th{position:sticky;top:0;color:white;background:#19354b}tr:nth-child(even){background:#f2f7f7}
    #References td{text-align:left;white-space:normal;min-width:7em;vertical-align:top}
    #References td:nth-child(2),#References td:nth-child(3){min-width:17em}
    #References td:nth-child(4){min-width:12em}
    strong{color:#903514}input{padding:.5rem;margin-bottom:.6rem}small{color:#456}
    </style><header><small>OPENSEESPY &nbsp; / &nbsp; NBC 105:2025 &nbsp; / &nbsp; RESEARCH</small>
    <h1>Gravity, static and spectrum checks</h1>
    <p>Storey 13 layouts with the cap truss at 25 where applicable. M0 has no outrigger. Soil C · Z 0.35 · I 1 ·
    Rμ 3.5 · Ωu 1.4 · Ωs 1.2 · damping 5%. Units are kN, m and s. Each table has a full-precision CSV.</p>
    <p><strong>Design review remains open.</strong> ULS ESM is a comparison and base shear reference under NBC §3.2.1.
    See Combinations for project declarations. Check wind, joint capacities, wall geometry and Indian site criteria separately.
    The signed static checks and CQC envelopes do not establish time-history performance.</p>
    <p>NBC Annex A §5.2 sets the pier shear ceiling. The header wall screen compares coupling demand with
    that same ceiling as a sensitivity. Check diagonal detailing under §5.5, actual depth and anchorage separately.
    IS §8.5.8 ratios are comparisons only and do not decide member acceptance. A flush header only confirms width fit.</p><nav>"""]
    notes = {
        "BraceNeighbours": "Adjoining beams and columns share a joint with an active brace. ULS only. Each independent peak is |G| + 2.75 |E| for the recorded pair. Never apply the three peaks together. Confirm Annex B applicability to the mixed frame and check interaction and connection resistance separately.",
        "R90Columns": "M5 transfer lines through storey 12. Ordinary ratios use unamplified ULS actions. Capped reproduces the original adjacent-brace rule. Envelope adds the separate full Annex B 2.75 sensitivity. Compression is positive. Proposal only.",
        "R90Joints": "M5 joints on the revised lines. Strength compares column and beam moment capacities. Shear takes no extra credit for the proposed links.",
        "MemberChecks": "ULS gravity plus each set of 16 seismic cases. Separate research designs. Open each CSV for member and joint checks. Counts are check rows, including multiple beam stations. No flag is limited to the implemented checks. SLS results cover response only. Slab strength, torsion detailing, manufactured sections and device or brace connections remain unverified.",
        "SteelBraces": "Annex B §6.1.1 uses full leg length at K=1, 200 GPa and 345 MPa. Only X braces have a lower limit. Confirm steel grade, restraint and connections. No FVD legs included.",
        "AdjacentCapacity": "Annex B §6.2 sensitivity on the saved RC bars, G ± 2.75E at column ends and clear beam cuts. The bar design stops the factor where the brace yields and leaves out beams at right angles to a brace, so a flag here is a comparison and no failed design check. Joint ESM signs and independent MRSM signs. Columns use biaxial interaction. Beams use a linear sum of bending ratios at the same axial force. Review torsion, shear, connections and post-buckling imbalance separately.",
        "TrialBars": "Separate reinforcement sensitivity using all 49 files and the same concrete sizes. Only ULS seismic axial and bending forces on adjoining members were amplified. Beam bars show top / bottom at the governing zone. Verify continuity, confinement, joints and anchorage. These trial bars are excluded from the saved design.",
        "StoreySizes": "As modelled in ULS and SLS. Parentheses give source object counts, not mesh panel counts. Dimensions in mm. See MemberSizes for individual assignments and Devices for proposed links.",
        "MemberSizes": "Section name or shell thickness in mm by source object. For shell element tags, use the family and source ID in the OpenSees mesh inventory. Coupling beams are opening shells.",
        "Devices": "Proposed inverted-V legs only. Units are kN, m and s. K in kN/m and Cd in kN/(m/s)^alpha. Replaced braces contribute weight but no stiffness. No linear damper forces.",
        "Transfer": "Storey 13 M3 transfer pier Y12_Z45.6-49.4_X6-12. ULS gravity and MRSM envelope. Compare columns only with the gross-weight column control. IS counts are separate comparisons. No pilot is an approved design.",
        "OpenSeesMesh": "Direct OpenSeesPy readback of three unloaded builds per layout. Open the mesh page for node coordinates, supports and element connectivity. The check does not establish stiffness or capacity.",
        "SectionRanges": "Open the frame or wall CSV for signed minima and maxima at every cut. Each component has its own governing combination. Do not combine extrema into a load vector.",
        "OpeningMembers": "Same 750 beams in each layout. The 1.5 m study has 100 more beam zones. Count one member once across zones. FVD counts are proposed devices only.",
        "OpeningTransfer": "Conditional Annex B §6.2 check. A member is flagged if either method flags it. Cleared and new IDs use the same physical connections.",
        "OpeningDetail": "IS 16700:2023 §8.5.8 comparison, separate from NBC. Coupling stress uses gross depth as a lower bound. NBC Annex A §5.5 requires actual cage geometry and development length checks. Constant angle and trial anchorage are assumptions.",
        "OpeningResponse": "Relative change from 2 m to 1.5 m. Drift values are percentages. ESM serves as a reference.",
        "OpeningGroups": "The denominators are design zones, which can change when jambs move. Compare pass counts by physical object in OpeningMembers.",
        "OpeningPins": "Absolute peaks in the supporting frame at proposed FVD attachment points. Device capacities remain unverified.",
        "OpeningDemands": "Independent absolute peaks from the design envelopes. They can occur on different members and under different cases.",
        "FVDsizing": "R90 reduced-model envelope per leg from eight pairs in XY and YX. K in kN/m and Cd in kN(s/m)^α. "
                     "The linear models omit host stiffness and take no viscous credit. Ratings and connections require confirmation.",
        "PinActions": "Local frame actions at proposed inverted-V connections. Hosts are source brace IDs. Use the parent case files for static equilibrium. Modal bounds are independent. Device force, stroke and capacity require separate evidence.",
        "References": "Use printed pages when editions differ. Supplied PDF numbers refer to the local copies. Links target the publication or the Kathmandu NBC copy. Blank fields mean inapplicable or unverified. Sources contains the actual run hashes.",
        "NBCDesign": "NBC 105 Annex A design screens. Geometry and shear may overlap. Verify diagonal development and actual connection details. Rerun Design for missing or legacy layouts.",
        "Sizing": "M5 only. ULS gravity and MRSM screens, independent of the seven-layout comparison. Wall widths run from end pier to centre pier, transverse wall and coupling beam. Beam dimensions give width and depth in mm.",
        "PeakActions": "Six actions by member family, retained with their saved sign at maximum magnitude. Frame stations use source distance. Wall and opening cuts use lower elevation. Open the linked CSV for all cuts. The extrema are independent.",
        "HistoryScope": "These separate history models have their own assignments. Compare the saved and target times before using peaks. A blank cell denotes missing or inapplicable evidence. See the workbook for material events, hinge checks and axial damper demands.",
        "ShearByMethod": "Same supplementary reference for every row, set by the ULS gravity and 16 ULS MRSM axial envelope. Gravity is factored. ESM and SLS ratios are diagnostics. Counts overlap. No nonlinear actions in this table.",
        "Locations": "One row per physical location. Old and new over count the layouts above the limit, from 0 to 7. M0 to M6 show current demand / limit. Locations common to all layouts come first. Beam screening uses gross depth.",
        "ShearSummary": "Member checks across alternative layouts. New excess and below after count individual changes, even when the net count stays constant. Use above 1 exceeds the IS screen. Check the separate NBC and detailing flags.",
        "Sections": "Cut dimensions and supplementary shear counts with and without tension in the checked combinations. NBC Annex A §5.1(3) is screened per pier. Confirm classification at openings. Geometry and shear flags can overlap.",
        "ShearChanges": "Matched location comparison. Positive delta means more shear in the new run. Check both widths, axial cases and shear limits. The required drop is a lower bound at gross beam depth.",
        "DesignFiles": "Latest matching strength tables by layout. The batch column retains original worker failures even when a separate design rerun has saved all tables. Section checks are for review.",
        "Storeys": "Filter by layout, limit state, axis or storey. Storey 25 is the roof. ESM signed elastic master motion excludes gravity. MRSM design motion is a peak. Shear, rotation, displacement and edge drift are independent envelopes. Never sum peak drifts to obtain roof displacement.",
        "Recorders": "Open the original CSV files. Member actions include axial force, shears, torsion and moments for SFD and BMD. Component-wise CQC envelopes are nonconcurrent. Native combination forces use first-order analysis. P-Delta floor response is separate.",
        "Anchorage": "NBC Annex A §§5.5–5.6. Each diagonal uses a trial 1.5 × 36 bar diameters. Compare horizontal projection with the shortest pier. Centred straight bars give the centroid distance to the edge. Verify development length, confinement, crossing cages, cover, all opening edges and simultaneous axial demand from actual details.",
        "Braces": "Steel braces from the saved design with matching model and ULS case names. Check buckling and yielding separately. In this elastic comparison damper bays omit the replaced steel legs. No supplemental damping is credited.",
        "Progress": "Snapshot of available runs. Widths in metres follow end pier, centre pier, Y pier and header. Projection assumes centred axes. The NBC §4.3 screen counts beam objects ≥20 m, possible unsupported ends on objects >5 m and possible transfer nodes. Check actual spans, cantilevers, prestressing and base isolation separately. Rebuild to refresh.",
        "Core": "Gravity and 16 factored MRSM combinations. NBC 105 Annex A §§5.1–5.2 use rectangular strips. IS 16700 §8.5.8 halves the IS 456 Table 20 limit for tension or coupling. Beam gross depth gives a lower bound only. Verify steel depth, joint bearing, anchorage, opening reinforcement and missing actions. A width conflict means the thickness needed for shear exceeds length/4 at the same force. Reanalyse any change.",
        "Gravity": "Full dead plus live load, 32 physical supports. Global balance does not verify each ETABS joint.",
        "Direct": "ULS and SLS. W is the seismic weight. ESM includes P–Delta. MRSM uses the worst drift over centred and ±5% eccentricity. Shears and scale are for the centred case. The §7.5 force scale is excluded from drift. M2, M4 and M6 omit host braces without added damping.",
        "Initial": f"{len(tables['Initial']) // 2} of 7 layouts. IS 16700:2023 §7.2(d) sensitivity with 1.2D + 0.5L ± 1.5E and NBC ULS static E. Ratio is second to first order at the governing level. These elastic drifts have no NBC design multiplier. IS §§6.3 and 7.3.10 remain separate.",
        "Optimum": "Lowest maximum X/Y drift across eleven placements. Near lists all within 1% of the minimum. M2 is effectively tied when device damping is omitted. FVD estimate uses a separate equivalent damping approximation for MRSM. Validate by history. Roof best minimises displacement.",
        "Placements": "Reduced elastic screening from M0 unit responses. Storey 0 denotes the fixed control. Drift is a ratio. MRSM base shear here is unscaled. Damped drift is an estimate. Use the direct table for storey 13.",
        "Combinations": "First-order reaction files with all 32 supports. Unbound or conditional entries remain open. The modal signs describe component envelopes.",
        "Sources": "Matched model and configuration hashes. The modal reference belongs to the actual MRSM run. Original failed batch logs are retained."
    }
    count = sum(r["status"] == "SOLVER_OUTPUT" for r in tables["Combinations"])
    excluded = sum(r["status"] == "NOT_APPLICABLE" for r in tables["Combinations"])
    pieces.append(f'<p>Saved review {out.name} · {count} signed or gravity cases with reactions · '
                  f'{excluded} excluded by declaration · {len(tables["Combinations"]) - count - excluded} conditional or unresolved entries. '
                  'This review uses separate reruns where available. Earlier failed logs stay in the batch record.</p>')
    if any("guided_E_multiplier" in r for r in tables.get("Progress", [])):
        pieces.append('<p><strong>Research sensitivity.</strong> The 2 × 1 opening mesh matches one fixed-end transverse stiffness from PEER TBI Table 4-3. '
                      'The multiplier affects all shell actions. Axial and rotational stiffness require independent checks. '
                      'The baseline for paired results is the NBC beam-factor trial.</p>')
    if any("section_review" in r for r in tables.get("Progress", [])):
        r = next(r for r in tables["Progress"] if "section_review" in r)
        pieces.append(f'<p><strong>Section study.</strong> {escape(r["section_review"])} '
                      f'Frame beams {escape(r["beam_mm"])} mm. Slab {r["slab_mm"]} mm. '
                      'Both sides of the Fixed G comparison use 10% J on the same 42 candidate beams. '
                      'See Sections for actual pier widths, opening beams and separate geometry flags.</p>')
    elif any("compatibility_beams" in r for r in tables.get("Progress", [])):
        pieces.append('<p>NBC §3.4 trial only. J at 10% for 42 candidate RC beams. Verify equilibrium torsion independently. '
                      'The paired reference retains gross J with the same opening shells.</p>')
    if (out / "Recorders.xlsx").is_file() and (out / "Recorders.docx").is_file():
        pieces.append('<p><a href="Recorders.xlsx">Excel dashboard</a> <a href="Recorders.docx">Word report</a></p>')
    if tables.get("AdjacentCapacity"):
        count = sum(r["result"] == "FLAG" for r in tables["AdjacentCapacity"])
        pieces.append(f'<a href="#AdjacentCapacity"><strong>Annex B §6.2 at the full 2.75 E, comparison only · {count} member and method flags</strong></a>')
    pieces.extend(f'<a href="#{k}">{k}</a>' for k in tables)
    pieces.append("</nav></header>")
    for title, items in tables.items():
        pieces.append(f'<section id="{title}"><h2>{title}</h2><p>{escape(notes[title])}</p>')
        if items:
            keys = list(dict.fromkeys(k for row in items for k in row))
            with (out / (title + ".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=keys)
                writer.writeheader()
                writer.writerows(items)
            pieces.append(f'<input placeholder="Filter, e.g. M5 ULS" aria-label="Filter {title}"> '
                          f'<a href="{title}.csv">Save {len(items)} rows</a><div><table><thead><tr>')
            pieces.extend(f'<th>{escape(k.replace("_", " "))}</th>' for k in keys)
            pieces.append("</tr></thead><tbody>")
            for row in items:
                pieces.append("<tr>")
                for k in keys:
                    val = row.get(k, "")
                    cell = escape(f"{val:.6g}" if isinstance(val, float) else str(val))
                    if val and k in {"file", "modal", "MRSM", "ESM"}:
                        cell = f'<a href="{escape(Path(val).as_uri())}">Open</a>'
                    elif title == "References" and k == "link" and str(val).startswith("https://"):
                        cell = f'<a href="{escape(val)}">Open source</a>'
                    pieces.append(f"<td>{cell}</td>")
                pieces.append("</tr>")
            pieces.append("</tbody></table></div>")
        pieces.append("</section>")
    pieces.append(r"""<script>
    document.querySelectorAll('input').forEach(input=>input.oninput=()=>{
        const words=input.value.trim().toLowerCase().split(/\s+/)
        input.parentNode.querySelectorAll('tbody tr').forEach(row=>{
            const text=Array.from(row.cells,c=>c.textContent).join(' ').toLowerCase()
            row.hidden=!words.every(w=>text.includes(w))
        })
    })
    </script></html>""")
    path = out / "Review.html"
    path.write_text("".join(pieces), encoding="utf-8")
    return path


def mesh_table(root, sources):
    """Only link a complete snapshot for these model hashes. [REF docs/source/components/model/linear_layout_matrix.py.md]"""
    page = max((root / "OpenSees_mesh").glob("*/Mesh.html"), default=None)
    if page is None or not page.with_name("Domains.csv").is_file():
        return []
    with page.with_name("Domains.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    expected = {(s["layout"], s["model"], s["config"]) for s in sources}
    if (len(expected) != len(PRESETS) or sorted(r["layout"] for r in rows) != sorted(PRESETS)
            or {(r["layout"], r["model"], r["config"]) for r in rows} != expected):
        return []
    if not all(page.with_name(f"{name}_{label}.csv").is_file() for name in PRESETS for label in ("Nodes", "Elements")):
        return []
    return [dict(r, file=str(page.resolve())) for r in rows]


def main(argv=None):
    """[REF docs/source/components/model/linear_layout_matrix.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layouts", type=Path)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--reports", action="store_true", help="Audit complete recorder files and write Excel and Word")
    parser.add_argument("--opening-reference", type=Path, help="Compare this 1.5 m study with its 2 m parent study")
    parser.add_argument("--history", type=Path, action="append", help="Separate history folder to audit with --reports")
    parser.add_argument("--core", action="store_true", help="Review partial reruns without placement estimates")
    parser.add_argument("--baseline", type=Path, help="Compare the header sensitivity with the matching wall-shell layouts")
    parser.add_argument("--m5-trial", type=Path, action="append", help="M5 sizing study parent, repeat for each pilot")
    parser.add_argument("--m3-trial", type=Path, action="append", help="M3 transfer pilot parent, repeat for each study")
    args = parser.parse_args(argv)
    if args.opening_reference and not args.reports:
        parser.error("--opening-reference requires --reports")
    if args.history and not args.reports:
        parser.error("--history requires --reports")
    if args.m5_trial and not args.baseline:
        parser.error("--m5-trial requires the Fixed G --baseline")
    root = args.layouts.resolve()
    if args.core or args.baseline or "core_trial" in read(root / "M0" / CONFIG):
        from components.model.core_review import collect as core_tables
        tables = core_tables(root)
        if args.baseline:
            from components.model.core_review import compare_shell_trial
            compare_shell_trial(root, args.baseline, tables, args.m5_trial or ())
    else:
        tables = collect(root)
    recorder_tables(tables)
    if args.reports and tables.get("Core"):
        from components.model.core_review import size_register
        size_register(root, tables)
        from components.sections.retained_fvd import summary_rows
        sizing = summary_rows(root, tables["Sources"])
        if sizing:
            tables["FVDsizing"] = sizing
    if args.m3_trial:
        from components.model.core_review import transfer_study
        transfer_study(root, tables, args.m3_trial)
    mesh = mesh_table(root, tables["Sources"])
    if mesh:
        tables["OpenSeesMesh"] = mesh
    out = root / "Linear_review" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    if args.reports:
        from components.model.recorder_report import publish
        if tables.get("StoreySizes") and len(tables.get("NBCDesign", [])) == len(PRESETS):
            from components.model.core_review import screen_members
            screen_members(root, out, tables)
        tables["References"] = reference_rows()
        if args.opening_reference:
            publish(out, tables, args.history or [], opening=(args.opening_reference.resolve(), root))
        else:
            publish(out, tables, args.history or [])
    path = render(out, tables)
    print(path, flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(path.as_uri())


if __name__ == "__main__":
    main()
