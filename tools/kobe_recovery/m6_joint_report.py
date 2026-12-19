"""Create a private joint study linked to its own, explicitly dated attempt snapshot."""

import csv
from html import escape
import json
import math
from pathlib import Path

if __package__:
    from .m6_locations import run as locate, read
    from .m6_joint_checks import digest
else:
    from m6_locations import run as locate, read
    from m6_joint_checks import digest


def collect(root):
    d = root / "Load_Path"
    files = [
        "Connectivity.json",
        "Opening_474.json",
        "Offset.json",
        "Diagonal.json",
        "SharedGravity/M6/Verified.json",
    ]
    connect, opening, offset, diagonal, g = (read(d / f) for f in files)
    model = connect["model_sha256"]
    if (
        not model
        == offset["model_sha256"]
        == opening["source_sha256"]["model/OpenSees_Complete_Model_Data_V118.json"]
        == g["model_sha256"]
    ):
        raise ValueError("Models differ")
    if (
        g["header_attachment"] != "SHARED_NODES"
        or g["supports"] != 32
        or g["devices"] != 40
    ):
        raise ValueError("Unverified gravity variant")
    if any(
        digest(d / "SharedGravity/M6" / f) != expected
        for f, expected in g["artifacts"].items()
    ):
        raise ValueError("Altered shared gravity study")
    traces = locate(root)
    if any(r["model"] != model for r in traces):
        raise ValueError("Different rejection geometry")
    with (d / "Rejections.csv").open(encoding="utf-8-sig") as f:
        leads = list(csv.DictReader(f))
    piers = []
    for p in sorted(d.glob("Pier_*.json")):
        r = read(p)
        if r["model"] != model:
            raise ValueError("Unmatched wall proxy")
        files.extend([p.name, p.stem + ".csv"])
        piers.append(
            [
                r["case"],
                r["storey"],
                "E" if r["east"] else "W",
                r["method"],
                r["target_s"],
                r["accepted_s"],
                len(r["rejected"]),
                r["peaks"][3],
                r["peak_free_residual"][2],
            ]
        )
    openings = [
        [
            r["variant"],
            r["imposed_right_mm"],
            r["right_Fz_kN"],
            r["hinge_kN"],
            r["right_minus_hinge_kN"],
        ]
        for r in opening["cases"]
        if r["imposed_right_mm"] > 0
    ]
    if {r[0] for r in openings if r[1] == 5} != {
        "bare",
        "shared",
        "distributed",
        "flexible",
        "links_only",
    }:
        raise ValueError("Missing opening control")
    static = [
        [
            k,
            r["applied_kN"],
            r["reaction_kN"],
            r["max_storey_kN"],
            r["max_edge_joint_kN"],
        ]
        for k, r in g["states"].items()
    ]
    results = dict(
        model=model,
        counts=connect["counts"],
        traces=traces,
        leads=leads,
        openings=openings,
        static=static,
        piers=piers,
        offsets=[
            [k, v["displacements"]["10730"][2] * 1000, v["change_10730_pct"]]
            for k, v in offset["runs"].items()
        ],
        devices=diagonal["runs"],
        fingerprints={f: digest(d / f) for f in files},
    )
    for key, file in [
        ("modal", "SharedModal/Shared_Review.json"),
        ("screen", "SharedSizing/Comparison.json"),
    ]:
        if (d / file).is_file():
            results[key] = read(d / file)
            results["fingerprints"][file] = digest(d / file)
    if "modal" in results:
        demand = read(d / "SharedModal/Demand.json")
        original = read(root / "Modal_96/Demand.json")
        if not (
            digest(d / "SharedModal/Demand.json") == results["modal"]["demand_sha256"]
            and demand["shared_gravity_sha256"]
            == digest(d / "SharedGravity/M6/Verified.json")
            and original["model_data_sha256"] == demand["model_data_sha256"] == model
            and "top_edge_transfer" not in demand
        ):
            raise ValueError("Modal comparison identity mismatch")
        originals = {r["object"]: r["vu_kN"] for r in original["lintels"]}
        results["demands"] = [
            [r["story"], r["bay"], r["object"], originals[r["object"]], r["vu_kN"]]
            for r in demand["lintels"]
        ]
        checks = d / "SharedModal/All_Cyclic_Checks.json"
        if checks.is_file():
            cyclic = read(checks)
            if not (
                cyclic["demand_sha256"] == results["modal"]["demand_sha256"]
                and cyclic["hinges"] == 100
                and cyclic["samples"] == 25000
                and cyclic["history_sha256"]
                == digest(checks.with_name("All_Cyclic_History.csv"))
            ):
                raise ValueError("Cyclic history mismatch")
            results["cyclic"] = cyclic
            results["fingerprints"]["SharedModal/All_Cyclic_Checks.json"] = digest(
                checks
            )
    results["dynamic"] = []
    for f in sorted(d.glob("Dynamic_*ms.json")):
        r = read(f)
        if r["model_sha256"] != model:
            raise ValueError("Incorrect transient control")
        flag = r.get("watched") == 4372 and r["dt"] == 0.01
        results["dynamic"].append(
            [
                r["case"] + " EXCL" if flag else r["case"],
                r["level"],
                "E" if r["east"] else "W",
                "Rayleigh" if r["alpha_M"] else "None",
                r["dt"] * 1000,
                r["accepted_s"],
                len(r["rejected"]),
                None if flag else r["peak_abs"]["free_force_kN"],
                r["target_s"],
            ]
        )
        results["fingerprints"][f.name] = digest(f)
    results["corner"] = []
    results["projections"] = []
    for path in sorted((d / "Corner").glob("*_[12]_[0-9].json")):
        q = read(path)
        if q["model"] != model or q["test"] not in {"force", "tight", "reference"}:
            raise ValueError("Unmatched corner test")
        step = q.get("at_259") or {}
        if step and abs(step["time_s"] - 2.59) > 1.0e-8:
            raise ValueError("Incorrect sample clock")
        control = q.get("control", "native")
        if control not in ("native", "singleElastic", "singleDamage", "allDamage"):
            raise ValueError("Unknown wall control")
        results["corner"].append(
            [
                q["test"] if control == "native" else control,
                q["split"],
                q["reached"],
                q["rejections"],
                step.get("test"),
                step.get("r4080_y_kN"),
                q["peak"]["max_free_kN"],
            ]
        )
        for f in (path, path.with_suffix(".csv")):
            results["fingerprints"][f.relative_to(d).as_posix()] = digest(f)
    for path in sorted((d / "End_Transfer").glob("*/Summary.json")):
        q = read(path)
        if (
            q["inputs"]["model/OpenSees_Complete_Model_Data_V118.json"] != model
            or q["watched"] != 16
            or q["ends_per_step"] * q["committed_steps"] != q["checked_end_actions"]
        ):
            raise ValueError("Unmatched end records")
        for file, checksum in q["output_sha256"].items():
            if digest(path.parent / file) != checksum:
                raise ValueError("Changed end force evidence")
            results["fingerprints"][(path.parent / file).relative_to(d).as_posix()] = (
                checksum
            )
        results["fingerprints"][path.relative_to(d).as_posix()] = digest(path)
        errors = q["max_abs_errors"]
        results["projections"].append(
            [
                q["orientation"],
                q["through_s"],
                q["checked_end_actions"],
                q["projected_actions"],
                errors["projection_kN"],
                errors["hinge_474_sign_kN"],
                errors["all_links_work_kJ"],
            ]
        )
    if (d / "ConcreteCM.json").exists():
        c = read(d / "ConcreteCM.json")
        if (
            c["assignments_sha256"] != digest(root / "XY_02/Confined_Wall_Panels.json")
            or c["identical_prefix_steps"] != 9
        ):
            raise ValueError("Unmatched material trial")
        results["cm"] = c
        results["fingerprints"]["ConcreteCM.json"] = digest(d / "ConcreteCM.json")
    for path in sorted((d / "EastControls").glob("E*ms.json")):
        q = read(path)
        if (
            q["model_sha256"] != model
            or digest(d / (q["base_receipt"] + ".csv")) != q["base_csv_sha256"]
        ):
            raise ValueError("Different east cut")
        results["dynamic"].append(
            [
                q["case"],
                q["level"],
                "E",
                "Alt. core",
                q["dt"] * 1000,
                q["accepted_s"],
                len(q["rejected"]),
                q["peak_abs"]["free_force_kN"],
                q["target_s"],
            ]
        )
        for f in (path, path.with_suffix(".csv")):
            results["fingerprints"][f.relative_to(d).as_posix()] = digest(f)
    if (d / "Law/Cyclic/Replay.json").is_file() and (
        d / "PeakPair/Wall_Fit.json"
    ).is_file():
        wall_review(root, results)
    report = "Law/Wall405_revised_24000000.json"
    if (d / report).is_file():
        r = read(d / report)
        if (
            r["case"] != "revised"
            or r["files"]["model/OpenSees_Complete_Model_Data_V118.json"] != model
            or r["steps"] != 241
        ):
            raise ValueError("Wrong wall 405 model or clock")
        if [c["ramp"] for c in r["controls"]] != [0, 5, 10]:
            raise ValueError("Incomplete wall 405 controls")
        rows = r["controls"][0]["comparisons"]
        if [(q["time"], q["node"]) for q in rows] != [
            (2.13, 18663),
            (2.28, 18660),
            (2.32, 18663),
        ] or any(c["comparisons"] != rows for c in r["controls"]):
            raise ValueError("Changed 405 comparison or initialization sensitivity")
        for q in rows:
            if (
                q["panels"] != [118473]
                or abs(q["resisting_Z_kN"] + q["RHS_Z_kN"]) > 1e-6
            ):
                raise ValueError("Unmatched signed vertical action")
        results["wall405"] = [
            [
                q[k]
                for k in ("time", "node", "resisting_Z_kN", "RHS_Z_kN", "difference_kN")
            ]
            for q in rows
        ]
        results["fingerprints"][report] = digest(d / report)
    if all(
        (d / p).exists()
        for p in (
            "Slab/Checks.json",
            "Law/Jump/compare_1.json",
            "TRBDF2/19352_original_2_29000000.json",
        )
    ):
        if __package__:
            from .m6_recovery_report import experiments
        else:
            from m6_recovery_report import experiments
        results["controls"] = experiments(d, model, results["fingerprints"])
    results["jambs"] = jamb_rows(d, model, results["fingerprints"])
    return results


def jamb_rows(d, model, fingerprints):
    cases = {}
    motions = {}
    for path in sorted((d / "Jambs").glob("*.json")):
        q = read(path)
        sample = path.with_suffix(".csv")
        if q["model"] != model or digest(sample) != q["csv_sha256"]:
            raise ValueError("Opening cut model or data differs")
        node = q["node"]
        key = node, q["fit"], q["split"]
        case = q.get("case", "YX")
        watch = q.get("watch", "watch_X_kN")
        motion = case, q["level"], q["motion"], q["end"], watch
        if key in cases or motions.setdefault(node, motion) != motion:
            raise ValueError("Duplicate or unmatched opening cut")
        for f in (path, sample):
            fingerprints[f.relative_to(d).as_posix()] = digest(f)
        cases[key] = [
            case.split("/")[-1],
            q["level"],
            node,
            watch.split("_")[1],
            q["fit"],
            q["split"],
            q["end"],
            q["accepted"],
            q["retries"],
            q["peak"]["free_kN"],
            "Excluded" if q["unreliable"] else "Recorded",
        ]
    if set(cases) != {
        (n, f, s) for n in motions for f in ("both", "original") for s in (1, 2)
    }:
        raise ValueError("Missing wall law or split control")
    return [cases[k] for k in sorted(cases, key=lambda k: (k[0], k[1] == "both", k[2]))]


def wall_review(root, results):
    """Bind each local comparison to a measured curve, stress trace and cut."""
    if __package__:
        from .m6_peak_basis import basis
    else:
        from m6_peak_basis import basis
    d = root / "Load_Path"
    path = d / "Law"
    study = basis(root)
    if study["model"] != results["model"]:
        raise ValueError("Wall control belongs to another study")
    files = results["fingerprints"]
    for f, v in study["inputs"].items():
        files["Law/" + f] = v
    cy = read(path / "Cyclic/Replay.json")
    files["Law/Cyclic/Replay.json"] = digest(path / "Cyclic/Replay.json")
    files["Law/Cyclic/Stress.csv"] = digest(path / "Cyclic/Stress.csv")
    if (
        files["Law/Cyclic/Stress.csv"] != cy["stress_sha256"]
        or not cy["two_processes_equal"]
        or cy["max_recorded_stress_error_kPa"] > 1e-6
    ):
        raise ValueError("Invalid same-strain replay")
    for name, value in cy["inputs_sha256"].items():
        candidates = [
            path / "Cuts" / name,
            path / name,
            d / "Corner" / name,
            root / "XY_02" / name,
            root / "XY_02/model" / name,
        ]
        if not any(q.is_file() and digest(q) == value for q in candidates):
            raise ValueError("Unmatched stress path " + name)
    jump = cy["at_259"]
    if (
        abs(jump["predicted_4080_y_kN"] - jump["observed_4080_y_kN"]) > 1e-6
        or abs(abs(jump["predicted_4074_z_kN"]) - jump["observed_max_abs_kN"]) > 1e-6
    ):
        raise ValueError("Integrated nodal increment mismatch")
    curves = []
    for label, source, fit in (
        ("Web / cover", "Web", "WebFit"),
        ("Boundary", "Trial", "Calibrated"),
    ):

        def fine(name):
            rows = read(path / (name + ".json"))["runs"]
            rows = [
                r
                for r in rows
                if r["axis"] == "X" and r.get("mode", "compression") == "compression"
            ]
            n = max(r["steps_to_target"] for r in rows)
            return {
                (r["target_mpa"], r["target_strain"]): r
                for r in rows
                if r["steps_to_target"] == n
            }

        raw, adjusted = fine(source), fine(fit)
        if raw.keys() != adjusted.keys():
            raise ValueError("Peak comparison grid")
        for k, r in sorted(raw.items()):
            a = adjusted[k]
            curves.append(
                [
                    label,
                    *k,
                    r["peak_mpa"],
                    r["peak_strain"],
                    a["peak_mpa"],
                    a["peak_strain"],
                ]
            )
    cuts = []
    for f in sorted((path / "Cuts").glob("*.json")):
        q = read(f)
        if "peak" not in q:
            continue
        if q["model"] != results["model"] or any(
            digest(f.parent / name) != v for name, v in q["files"].items()
        ):
            raise ValueError("Changed roof cut")
        files[f.relative_to(d).as_posix()] = digest(f)
        cuts.append(
            [
                q["variant"],
                q["split"],
                q["attempt"],
                q["accepted"],
                len(q["rejected"]),
                q["peak"]["max_free_kN"],
                q["peak"]["wall16_y_kN"],
                q["peak"]["wall557_y_kN"],
            ]
        )
    loop = [cy["summary"][k]["mean_shear_loop_kJ_m3"] for k in ("original", "fitted")]
    results["law"] = dict(
        curves=curves,
        jump=jump,
        cuts=cuts,
        loop=loop,
        change=loop[1] / loop[0] - 1,
        target_xy=2.8015625,
        target_yx=2.74,
        step_change=study["max_cut_step_change"],
    )


def wall_html(j):
    if "law" not in j:
        return ""
    s = j["law"]
    v = s["jump"]
    forces = table(
        [
            "Joint",
            "Direction",
            "Integrated jump (kN)",
            "Recorded (kN)",
            "Fitted jump (kN)",
        ],
        [
            [
                4080,
                "Y",
                v["predicted_4080_y_kN"],
                v["observed_4080_y_kN"],
                v["fitted_4080_y_kN"],
            ],
            [
                4074,
                "Z",
                v["predicted_4074_z_kN"],
                v["previous_slab_4074_z_kN"],
                v["fitted_4074_z_kN"],
            ],
        ],
    )
    peaks = table(
        [
            "Concrete",
            "Target MPa",
            "Target strain",
            "Default MPa",
            "Default strain",
            "Fit MPa",
            "Fit strain",
        ],
        s["curves"],
    )
    cuts = table(
        [
            "Fit",
            "Split",
            "Repeat",
            "Through (s)",
            "Retries",
            "Peak imbalance (kN)",
            "Wall 16 Y (kN)",
            "Wall 557 Y (kN)",
        ],
        s["cuts"],
    )
    return f"""<section><h2>Why the local force changed at 2.59 s</h2>
    <p>At integration point 4 in the confined middle layer of panel 106138 the second crack direction activated. At unchanged strain the shear stress changed by {v["gp4_delta_tau_kPa"]:,.3f} kPa. Integration over the panel recovers the measured force change at the corner.</p>
    {forces}<p>4080 uses the same replay. The signed value for 4074 comes from the earlier slab trace. The new trace records a maximum absolute imbalance of {v["observed_max_abs_kN"]:.6f} kN. These are local roof tests. The original building did not record this layer at the failed step.</p>
    <h2>Compression and cyclic checks</h2>{peaks}
    <p>The web and cover use the default damage parameters in the current model. The default boundary test is a separate sensitivity case. The original boundary uses FSAM. The fit matches monotonic compression only. On the recorded path the mean shear loop work changed from {s["loop"][0]:.5f} to {s["loop"][1]:.5f} kJ/m³ ({s["change"]:+.1%}).</p>
    {cuts}<p>Core changes only the confined matrix. Web changes web and covers. Both changes all concrete matrices and leaves the steel in place. Halving the step changed the checked peak responses by up to {s["step_change"]:.3%} for the combined fit. Tests used the XY roof cut to 2.8015625 s and YX storeys 16 and 18 to 2.74 s.</p>
    <a href="Law/Cyclic/Stress.csv">Four integration points</a><a href="Law/Cyclic/Replay.json">Crack and force check</a><a href="Law/Calibrated_Curves.csv">Compression curves</a></section>"""


def fmt(x):
    if x is None:
        return "—"
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError("Nonfinite result")
        return (
            f"{x:.3e}" if 0 < abs(x) < 0.0001 else f"{x:,.7f}".rstrip("0").rstrip(".")
        )
    return escape(str(x))


def table(headers, rows):
    return (
        '<div class="wrap"><table><thead><tr>'
        + "".join("<th>" + escape(k) + "</th>" for k in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + fmt(x) + "</td>" for x in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table></div>"
    )


def render(root, j):
    p = root / "Load_Path"
    extra = "".join(
        f'<a href="{url}">{label}</a>'
        for url, label in [
            ("Corner_2434.html", "Joint 2434 forces"),
            ("Residuals.html", "Accepted residuals"),
            ("PeakPair/Progress.html", "Peak fit diagnostic"),
        ]
        if (p / url).is_file()
    )
    cases = [r for r in j["openings"] if r[1] == 5]
    bars = "".join(
        f'<div class="bar"><span>{escape(name)}</span><div><i style="width:{100 * force / 15000:.3f}%"><b style="width:{100 * v / force:.3f}%"></b></i></div><strong>{force:,.1f}</strong></div>'
        for name, _, force, v, _ in cases
    )
    trace = table(
        [
            "Case",
            "Through (s)",
            "Rejected targets",
            "Later reached",
            "Only device NaNs",
            "Equations",
        ],
        [
            [
                r["axis"],
                r["through_s"],
                r["scans"],
                r["targets_recovered"],
                r["rolled_back_40"],
                r["equations"],
            ]
            for r in j["traces"]
        ],
    )
    leading = table(
        [
            "Case",
            "From (s)",
            "Trial Δt (ms)",
            "Node",
            "DOF",
            "Connected objects",
            "Later reached",
        ],
        [
            [
                r["axis"],
                float(r["start_s"]),
                1000 * float(r["dt_s"]),
                r["node"],
                r["dof"],
                r["attached"],
                r["reached_target"],
            ]
            for r in j["leads"]
        ],
    )
    jambs = (
        table(
            [
                "Motion",
                "Storey",
                "Node",
                "Axis",
                "Law",
                "Split",
                "Target s",
                "Reached s",
                "Retries",
                "Max free kN",
                "Use",
            ],
            j["jambs"],
        )
        if j.get("jambs")
        else ""
    )
    repro = ""
    if "wall405" in j:
        repro = (
            "<section><h2>Wall 405 in the revised building · XY</h2><p>At unchanged strain, the FSAM boundary in panel 118473 changes resisting force as cracks form. The opposite sign appears in the assembled residual. Three starting paths give the same results. The forces below are measured at accepted steps. The cause of the original XY rejection remains open.</p>"
            + table(
                [
                    "Time (s)",
                    "Node",
                    "Resisting ΔZ (kN)",
                    "Residual Z (kN)",
                    "Sum (kN)",
                ],
                j["wall405"],
            )
            + '<a href="Law/Wall405_revised_24000000.json">Crack angles and forces</a></section>'
        )
    if "controls" in j:
        cases = j["controls"]
        repro += (
            "<section><h2>Slab transfer at opening edges</h2><p>For a 1 mm lift at the support, the original three-panel patch at 24706 rotates more than the four regular panels. The trials preserve equilibrium. Both meshes remain compatible with the partial record of the rejected steps.</p>"
            + table(
                [
                    "Patch",
                    "Restraint",
                    "Lift (mm)",
                    "Rotation (mrad)",
                    "Seat (kN)",
                    "Balance error",
                ],
                cases["unit"],
            )
            + '<a href="Slab/Comparisons.csv">Rejected corrections</a> <a href="Slab/Joints.csv">Signed joint actions</a></section>'
        )
        repro += (
            "<section><h2>Recovery tests</h2><p>Direct acceleration adjustment at 2.59 s reduced the six selected residuals but produced oscillations. These two roof tests share 274 samples before the change. The last three columns cover the next seven increments.</p>"
            + table(
                [
                    "Run",
                    "Target (kN)",
                    "All (kN)",
                    "Peak |aY| (m/s²)",
                    "Max residual (kN)",
                    "At (s)",
                ],
                cases["acceleration"],
            )
            + "<p>The original YX wall cuts retained the same material and floor motion. Both time integrators stopped before 2.9 s on the storey 15 cut. A partial peak covers only the reached interval.</p>"
            + table(
                [
                    "Node",
                    "Method",
                    "Split",
                    "Time (s)",
                    "Retries",
                    "Free force (kN)",
                    "2.9 s",
                ],
                cases["scheme"],
            )
            + "</section>"
        )
    detail = table(
        [
            "Model",
            "Level",
            "Side",
            "Trial",
            "Target (s)",
            "Reached (s)",
            "Retries",
            "Peak free force (kN)",
            "Peak DOF node",
        ],
        j["piers"],
    )
    dynamic = table(
        [
            "Case",
            "Level",
            "Side",
            "Damping",
            "Step (ms)",
            "Reached (s)",
            "Retries",
            "Peak free force (kN)",
            "Target (s)",
        ],
        j["dynamic"],
    )
    offsets = table(["Assumption", "UZ at 10730 (mm)", "Change (%)"], j["offsets"])
    static = table(
        [
            "Load",
            "Applied (kN)",
            "Reaction (kN)",
            "Max storey error (kN)",
            "Max joint error (kN)",
        ],
        j["static"],
    )
    links = " ".join(
        f'<a href="{escape(x)}">{escape(x)}</a>'
        for x in j["fingerprints"]
        if x.endswith(".json") and not x.startswith("Pier_")
    )
    modal = ""
    if "demands" in j:
        mass = j["modal"]["modal_mass_ratio"]
        modal = (
            f"<section><h2>Updated steel reference</h2><p>96 modes capture {mass['X']:.3%} in X and {mass['Y']:.3%} in Y. The same load and mass assumptions are used for both references. These are spectral demands in kN.</p>"
            + table(["Level", "Line", "Header", "Interpolated", "Shared"], j["demands"])
            + "</section>"
        )
    corner = (
        table(
            [
                "Test",
                "Split",
                "Reached (s)",
                "Retries",
                "Final norm at 2.59 s",
                "4080 UY residual (kN)",
                "Peak force imbalance (kN)",
            ],
            j["corner"],
        )
        if j["corner"]
        else ""
    )
    end_checks = (
        table(
            [
                "Case",
                "Through (s)",
                "Ends checked",
                "FVD vectors",
                "Force Δ (kN)",
                "Hinge Δ (kN)",
                "Work Δ (kJ)",
            ],
            j["projections"],
        )
        if j["projections"]
        else ""
    )
    cm = ""
    if "cm" in j:
        a = j["cm"]
        cm = (
            "<p>One discarded trial before 300 microstrain, same committed path. Synthetic uniaxial stress at 288 microstrain in kN/m². This identifies sensitivity, without identifying the crack state in the building.</p>"
            + table(
                ["Committed microstrain", "A stress", "B stress"],
                [
                    [strain, u[0], v[0]]
                    for strain, u, v in zip(
                        a["committed_microstrain"],
                        a["A_stress_tangent_kN_m2"],
                        a["B_stress_tangent_kN_m2"],
                        strict=True,
                    )
                ],
            )
        )
    html = f"""<!doctype html><html lang="en"><meta charset="UTF-8"><title>M6 | Joint review</title>
<style>body{{background:#f2f5f7;color:#162f48;font:16px/1.52 "Segoe UI",sans-serif;margin:24px auto;max-width:1100px;padding:0 14px}}h1,h2{{line-height:1.2}}section{{background:white;border:1px solid #dee6ec;border-radius:12px;margin:16px 0;padding:20px}}h2{{font-size:20px;margin:0 0 12px}}a{{color:#12647a;margin-right:16px}}.wrap{{overflow:auto;max-height:460px}}table{{font-size:14px;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}th,td{{padding:7px 10px;text-align:right;vertical-align:top}}td:first-child,th:first-child{{text-align:left}}th{{background:#203c57;color:white;position:sticky;top:0}}tr:nth-child(even){{background:#f0f5f5}}.bar{{display:grid;grid-template-columns:105px 1fr 92px;align-items:center;padding:5px 0}}.bar i,.bar b{{display:block;height:17px;background:#cc8140}}.bar b{{background:#157671}}strong{{text-align:right}}code{{overflow-wrap:anywhere}}</style>
<a href="SharedPair/Progress.html">Revised XY and YX</a><a href="../Progress.html">Original XY and YX</a><a href="Corrections.csv">Latest correction log</a><a href="Rejections.csv">Latest retry log</a>
{extra}<h1>M6 joint and load transfer review</h1>
<p>This snapshot describes the original four interpolated attachments at each opening. The shared-node alternative has separate checks. These are research results.</p>
<section><h2>Revised building at the monitored joints</h2><p>The projection compares the two dampers at joint 2434 with the recorded member end forces. Work covers all 40 links. Snapshots overlap. These checks cover recorded quantities only.</p>{end_checks}</section>
{repro}{wall_html(j)}<section><h2>Where convergence slowed</h2>{trace}
<p>Each row below locates the largest final correction on a rejected attempt. Several attempts can aim for the same time. A later smaller step can recover the interval. A large correction alone does not identify a failed component.</p>{leading}</section>
<section><h2>Opening 474 under a 5 mm guided jamb movement</h2>
<p>Right reaction in kN. Teal shows the spring force. Orange shows the signed remainder.</p>{bars}
<p>All trials impose a relative displacement between clamped jambs. In the links_only trial, removing the eight shell panels leaves the interpolation links and in-plane restraints. Most of the excess force persists. The shared trial retains the shell panels, actual common joints and one shear spring. These are local sensitivity checks.</p><a href="Opening_474.csv">All signed trials</a></section>
<section><h2>Shared joints in the 25-storey gravity model</h2>
<p>32 physical supports, 23 base stations, 40 devices. The checks cover a first-order elastic model. The original nonlinear histories still use four interpolated attachments.</p>{static}</section>{modal}
<section><h2>East corner at the roof</h2><p>These isolated controls follow the recorded XY floor motion through 2.8015625 s with 12 slab panels at floor 24. Force uses a mixed residual test. Tight and reference use displacement increments. Compare the force after commitment independently. A blank sample means the solver stopped earlier.</p>{corner}<p>Single controls change only panel 106138. The allDamage control uses a different nonlinear law in 80 boundary cores and retains all steel. Its lower residual does not establish equivalent cyclic response. Split 2 halves each recorded increment. The original and alternate peak absolute Y actions of wall 16 at node 4080 were 442.36 and 500.68 kN in the tight tests.</p>{cm}</section>
<section><h2>Single-storey U-shaped wall probes</h2>
<p>Recorded relative floor motion drives a fixed-base wall cut under an approximate axial load. The clock labels identify samples, with inertia excluded. Regular and half use the original layered materials. Residual tests use a mixed force and moment norm. Polish repeats equilibrium at held displacement. Elastic and damage substitutions are diagnostic controls only. Compare the reached time and the residual independently.</p>{detail}<h2>Transient controls</h2><p>Same original layered sections. Inertia of the wall and prescribed drift and twist. Ground acceleration is omitted. The storey 16 run at 10 ms produced an extreme, nonrepeatable force and is excluded from interpretation. A completed step can still have substantial residual forces.</p>{dynamic}</section>
<section><h2>Opening edges under recorded floor motion</h2><p>XY uses the shared attachment model. YX uses the original. Each cut follows every accepted floor increment or two equal subdivisions. The node locates the cut. The force column shows the largest free translation imbalance anywhere on it. Both means a compression fit for the boundary and web. Excluded runs reached the retry limit. These tests omit surrounding slab loads and do not establish cyclic equivalence.</p>{jambs}</section>\n<section><h2>Beam 776 and adjoining columns</h2><p>Fixed remote cuts under the same local loads. Rigid end offsets affect displacement without creating a missing joint.</p>{offsets}</section>
<section><h2>Evidence</h2><p>{links}</p><code>{j["model"]}</code></section></html>"""
    (p / "Joint_Review.html").write_text(html, encoding="utf8")
    (p / "Joint_Review.json").write_text(
        json.dumps(j, indent=2, allow_nan=False), encoding="utf8"
    )


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    render(root, collect(root))
