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
    return results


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
<h1>M6 joint and load transfer review</h1>
<p>This snapshot describes the original four interpolated attachments at each opening. The shared-node alternative has separate checks. These are research results.</p>
<section><h2>Revised building at the monitored joints</h2><p>The projection compares the two dampers at joint 2434 with the recorded member end forces. Work covers all 40 links. Snapshots overlap. These checks cover recorded quantities only.</p>{end_checks}</section>
<section><h2>Where convergence slowed</h2>{trace}
<p>Each row below locates the largest final correction on a rejected attempt. Several attempts can aim for the same time. A later smaller step can recover the interval. A large correction alone does not identify a failed component.</p>{leading}</section>
<section><h2>Opening 474 under a 5 mm guided jamb movement</h2>
<p>Right reaction in kN. Teal shows the spring force. Orange shows the signed remainder.</p>{bars}
<p>All trials impose a relative displacement between clamped jambs. In the links_only trial, removing the eight shell panels leaves the interpolation links and in-plane restraints. Most of the excess force persists. The shared trial retains the shell panels, actual common joints and one shear spring. These are local sensitivity checks.</p><a href="Opening_474.csv">All signed trials</a></section>
<section><h2>Shared joints in the 25-storey gravity model</h2>
<p>32 physical supports, 23 base stations, 40 devices. The checks cover a first-order elastic model. The original nonlinear histories still use four interpolated attachments.</p>{static}</section>{modal}
<section><h2>East corner at the roof</h2><p>These isolated controls follow the recorded XY floor motion through 2.8015625 s with 12 slab panels at floor 24. Force uses a mixed residual test. Tight and reference use displacement increments. Compare the force after commitment independently. A blank sample means the solver stopped earlier.</p>{corner}<p>Single controls change only panel 106138. The allDamage control uses a different nonlinear law in 80 boundary cores and retains all steel. Its lower residual does not establish equivalent cyclic response. Split 2 halves each recorded increment. The original and alternate peak absolute Y actions of wall 16 at node 4080 were 442.36 and 500.68 kN in the tight tests.</p>{cm}</section>
<section><h2>Single-storey U-shaped wall probes</h2>
<p>Recorded relative floor motion drives a fixed-base wall cut under an approximate axial load. The clock labels identify samples, with inertia excluded. Regular and half use the original layered materials. Residual tests use a mixed force and moment norm. Polish repeats equilibrium at held displacement. Elastic and damage substitutions are diagnostic controls only. Compare the reached time and the residual independently.</p>{detail}<h2>Transient controls</h2><p>Same original layered sections. Inertia of the wall and prescribed drift and twist. Ground acceleration is omitted. The storey 16 run at 10 ms produced an extreme, nonrepeatable force and is excluded from interpretation. A completed step can still have substantial residual forces.</p>{dynamic}</section>
<section><h2>Beam 776 and adjoining columns</h2><p>Fixed remote cuts under the same local loads. Rigid end offsets affect displacement without creating a missing joint.</p>{offsets}</section>
<section><h2>Evidence</h2><p>{links}</p><code>{j["model"]}</code></section></html>"""
    (p / "Joint_Review.html").write_text(html, encoding="utf8")
    (p / "Joint_Review.json").write_text(
        json.dumps(j, indent=2, allow_nan=False), encoding="utf8"
    )


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    render(root, collect(root))
