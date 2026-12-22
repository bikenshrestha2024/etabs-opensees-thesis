"""Read-only M6 Direct wall, coupling and slab register. No solver or GUI.

[REF m6_wall_audit.py.md]
[REF m6_wall_trial.py.md]
[REF components/sections/verified_source_values.py peer_b3_wall_cards]
"""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from components.model import lintel_beam_hinge as beam
from components.sections import coupling_beam_hinge as hinge
from components.sections import lintel_diagonal_design as design

from . import m6_wall_audit as wa
from .m6_wall_audit import close, require

CONFIG = "model/OpenSees_Complete_Model_Config_V118.json"
SLAB = "Thin_Floor_Trial.json"
TRIAL = "Window_245_345/WallTrial/Native/Report.json"
CYCLES = "SharedModal/All_Cyclic_Checks"
WEB = "core_wall_history.py:132–152"
BOUND = "Run_Export5_Confined_Layered_Wall.py:37–72"
STEEL = "verified_source_values.py:6548–6559"
HEADER = "lintel_beam_hinge.py:374–396,501–557"
LAW = "PlasticDamageConcretePlaneStress"
ACTIVE = "Active · derived"
OBS = "Active · archive"
TEST = "Test only"
TARGET = "V161 target"
GAP = "Missing"
ASSIGN = "Assignment spread only"
PRE = "Untested"
PAIRED = "Tested as a set · local cuts"
MISSING = "No qualifying test"
UN = "—"


def bibliography():
    """[REF docs/00_RESEARCH_REFERENCES.md] References distinguish empirical values and syntax."""
    py = "https://openseespydoc.readthedocs.io/en/latest/src/"
    docs = "OpenSeesPy contributors"
    book = "OpenSeesPy command reference"

    def command(title, page, loc, use):
        return (docs, "n.d.", title, book, UN, py + page + ".html", loc, use)

    entries = [
        (
            "K. Kolozvari, K. Orakcal and J. Wallace",
            "2015",
            "Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading",
            "PEER Report 2015/12",
            UN,
            "https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf",
            "Appendix B.3, printed pp. 89–91, steel X and web, unconfined concrete and FSAM blocks",
            "Specimen inputs, originally ksi. M6 uses a different section and confinement scheme.",
        ),
        (
            "OpenSees developers",
            "n.d.",
            LAW,
            "OpenSees command manual",
            UN,
            "https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html",
            "Command and optional argument table",
            "Plasticity and damage defaults only. Native coupon establishes the observed peak.",
        ),
        command(
            "SteelMPF",
            "SteelMPF",
            "Command, params and a1–a4",
            "Transition parameters and isotropic hardening defaults. PEER A1 is normalized by R0 in this project.",
        ),
        command(
            "ConcreteCM",
            "ConcreteCM",
            "Argument list, xcrn, xcrp and GapClose",
            "Sign and envelope conventions. Does not supply project ultimate strain.",
        ),
        command(
            "FSAM",
            "FSAM",
            "Command, reinforcement ratios, nu and alpha",
            "Shear friction and dowel parameters. External reinforcement is a project choice.",
        ),
        command(
            "LayeredShell",
            "LayeredShell",
            "Section syntax and material–thickness pairs",
            "Through-thickness construction. Seven layers are a builder choice.",
        ),
        (
            "J. B. Mander, M. J. N. Priestley and R. Park",
            "1988",
            "Theoretical Stress-Strain Model for Confined Concrete",
            "Journal of Structural Engineering 114(8), 1804–1826",
            "10.1061/(ASCE)0733-9445(1988)114:8(1804)",
            "https://ascelibrary.com/doi/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29",
            "Eqs. 3–5, 22–29, rectangular confinement",
            "Supports the calculation method. The trial adopts the lower directional pressure, candidate cages and nominal cylinder strength.",
        ),
        (
            "Department of Urban Development and Building Construction, Nepal",
            "2025",
            "Seismic Design of Buildings in Nepal",
            "NBC 105:2025",
            UN,
            "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf",
            "Annex A §§5.3, 5.5–5.6, pp. 78–80, Eqs. 5.5.2(a,b) and Fig. 5-1",
            "Conditional boundary extent, diagonal sizing and opening reinforcement. The sizing proxy lacks verified factored demand.",
        ),
        (
            "R. Hamburger, J. Moehle and TBI Working Group",
            "2017",
            "Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03",
            "PEER Report 2017/06",
            UN,
            "https://peer.berkeley.edu/sites/default/files/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf",
            "Table 4-3, p. 4-24, reinforced concrete coupling beams",
            "Transferred effective flexural and shear stiffness. No hinge calibration.",
        ),
        (
            "D. Naish, A. Fry, R. Klemencic and J. Wallace",
            "2013",
            "Reinforced Concrete Coupling Beams—Part II: Modeling",
            "ACI Structural Journal 110(6), 1067–1076",
            "10.14359/51686161",
            "https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51686161&m=details",
            "Table 5 p. 1074 and Fig. 5(b) per repository transcription, publisher metadata checked",
            "Low-aspect diagonal hinge parameters. Original table was not independently re-read. Tested span ratios differ from M6.",
        ),
        command(
            "Hysteretic",
            "Hysteretic",
            "Positive and negative points, pinchX/Y, damage1/2, beta",
            "OpenSees input semantics. Numerical choices come from the builder.",
        ),
        (
            "Bureau of Indian Standards",
            "2023",
            "Criteria for Structural Safety of Tall Concrete Buildings",
            "IS 16700:2023",
            UN,
            "https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=9",
            "Table 5, row i, slab serviceability and strength",
            "Project exception for conventional slab bending only. Amendment reconciliation pending.",
        ),
        command(
            "Elastic Membrane Plate Section",
            "elasticMembranePlateSection",
            "E_mod, h, rho and Ep_modifier",
            "The physical depth is retained and the modifier changes plate bending.",
        ),
        command(
            "ShellDKGQ",
            "ShellDKGQ",
            "Element command, four corner nodes",
            "Thin floor discretization. No validation of the building connections.",
        ),
        (
            "J. Stokley and L. Lowes",
            "2024",
            "Evaluation and Calibration of an OpenSees Layered Shell Element Model for Simulating the Earthquake Response of Flexure-Controlled Reinforced Concrete Walls",
            "PEER Report 2024/11",
            "10.55461/AMQF4907",
            "https://peer.berkeley.edu/publications/2024-11",
            "Publisher abstract, planar wall calibration",
            "Validation comparator only. No parameters borrowed.",
        ),
        (
            "M. Rezapour, M. Ghassemieh and M. Hajian",
            "2026",
            "Macro-modelling approach for nonlinear analysis of coupled concrete shear walls with symmetrical and asymmetrical openings",
            "Bulletin of Earthquake Engineering 24, 1819–1852",
            "10.1007/s10518-025-02353-0",
            "https://link.springer.com/article/10.1007/s10518-025-02353-0",
            "Publisher abstract, opening configurations",
            "Context for coupled-wall validation. No numeric inputs transferred.",
        ),
        (
            "M6 research project",
            "2026",
            "M6 Direct coupling-beam section and connection builder",
            "Project source · internally reviewed implementation",
            UN,
            "",
            "components/model/lintel_beam_hinge.py lines 35–39 and 501–557, Direct V118 wall properties",
            "Beam inertias, shear areas, torsion, stiff arms and hinge restraint are implementation choices. No experimental stiffness verification.",
        ),
    ]
    keys = ["authors", "year", "title", "venue", "doi", "url", "locator", "use"]
    return [
        {"id": f"W{i:02}", **dict(zip(keys, entry, strict=True))}
        for i, entry in enumerate(entries, 1)
    ]


def verify(path, expected):
    require(wa.digest(path) == expected, "Wrong evidence identity for " + path.name)


def limits(values):
    xs = list(values)
    require(
        bool(xs) and all(math.isfinite(x) for x in xs),
        "Missing or invalid distribution",
    )
    lo, hi = min(xs), max(xs)
    return (
        [("", lo)]
        if math.isclose(lo, hi, rel_tol=1e-12)
        else [(" minimum", lo), (" maximum", hi)]
    )


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sources(direct):
    """Verify the frozen archive pair without importing any external scripts."""
    root = Path(direct).resolve()
    folder = root / "XY"
    receipt = root / "Window_245_345/Wall_Audit.json"
    verify(receipt, "9142f111d5c9f4116f9b1daf62498e961afb6c0b081215e7179aaa6bdd339bff")
    audit = wa.read(receipt)
    sha = audit["sha256"]
    require(wa.fingerprint(sha) == wa.LOCK, "Wall audit drift")
    local = Path(__file__).resolve().parents[2]
    for name in wa.SOURCES[:6]:
        raw = (local / name).read_bytes().replace(b"\r\n", b"\n")
        require(
            sha[name]
            in {
                hashlib.sha256(b).hexdigest()
                for b in (raw, raw.replace(b"\n", b"\r\n"))
            },
            "Changed source " + name,
        )
    for name, expected in (
        (
            "model/lintel_beam_hinge.py",
            "5a6708439b4562e1eaf7e37ce7078280bc381895cc302d5be2cf848ed623e53c",
        ),
        (
            "sections/coupling_beam_hinge.py",
            "a5c61d2220255253ee37345ef0e69a4bfc8296eef01afc9e3391064b551f8ce0",
        ),
        (
            "sections/lintel_diagonal_design.py",
            "ad651fb1b95cf2e63392bb71348ed656caa633ff3e61403c20e5d2916f7d85a9",
        ),
        (
            "model/assembly.py",
            "44ae5a9fd922e234861b8e4a19788d83fff77ee85603f8e18e1b2f86d2b7a5ba",
        ),
    ):
        raw = (local / "components" / name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == expected, "Changed builder " + name)
    for orientation in ("XY", "YX"):
        case = root / orientation
        for name in wa.COMMON:
            verify(case / name, sha[name])
        verify(case / wa.ASSEMBLY, sha[orientation + "/" + wa.ASSEMBLY])
        scope = wa.read(case / wa.ASSEMBLY)["scope"]
        verify(case / CONFIG, wa.read(case / wa.DEMAND)["model_config_sha256"])
        require(
            wa.read(case / SLAB) == scope["slab_audit"]
            and scope["orientation"] == orientation,
            "Thin slab mismatch",
        )
    rd = root.parents[3].parents[2] / "Export5_RC_Detailing"
    for name in (wa.CAGES, wa.ZONES):
        verify(rd / name, sha[name])
    path = root / TRIAL
    verify(path, "a358334dab78a572db19e71de9efac30a08070b8746fac4802945112ae39cde9")
    trial = wa.read(path)
    verify(path.with_name("History.csv"), trial["history_sha256"])
    cycle = root.parents[1] / CYCLES
    verify(
        cycle.with_suffix(".json"),
        "ad275907c2b7143be435c7bf9acb5941b5c09307c544a0ef34e14e9baf5e27bc",
    )
    cyclic = wa.read(cycle.with_suffix(".json"))
    require(
        cyclic["demand_sha256"] == sha[wa.DEMAND] and trial["audit_lock"] == wa.LOCK,
        "Mixed trial data",
    )
    verify(cycle.with_suffix(".csv"), cyclic["summary_sha256"])
    with (folder / wa.MODEL).open("rb") as f:
        text = f.read(14 * 1024**2).decode()
    shells, _ = json.JSONDecoder().raw_decode(text, text.index('"shells":') + 9)
    nodes, _ = json.JSONDecoder().raw_decode(text, text.index('"nodes":') + 8)
    (wall,) = {
        json.dumps(e["properties"]) for e in shells if e["category"] == "SHEAR WALL"
    }
    (slab,) = {json.dumps(e["properties"]) for e in shells if e["category"] == "FLOOR"}
    return {
        "audit": audit,
        "wall": json.loads(wall),
        "slab": json.loads(slab),
        "trial": trial,
        "cyclic": cyclic,
        "assembly": wa.read(folder / wa.ASSEMBLY),
        "config": wa.read(folder / CONFIG),
        "peer": wa.cards.peer_single_source(),
        "assigned": wa.read(folder / wa.GENERIC),
        "demand": wa.read(folder / wa.DEMAND),
        "panels": wa.read(folder / wa.PANELS)["panel_assignments"],
        "cages": read_csv(rd / wa.CAGES),
        "zones": wa.read(rd / wa.ZONES),
        "cycles": read_csv(cycle.with_suffix(".csv")),
        "shells": shells,
        "nodes": nodes,
        "mapping": wa.read(folder / wa.MAP),
    }


def tables(s):
    d = s["demand"]
    props = s["wall"]
    geometry = d["geometry"]
    ids = {r["object"] for r in d["lintels"]}
    groups = {k: [] for k in ids}
    for e in s["shells"]:
        if e["category"] == "SHEAR WALL" and e["object"] in groups:
            groups[e["object"]].extend(e["nodes"])
    cyclic = {r["object"]: r for r in s["cycles"]}
    require(
        len(ids)
        == len(cyclic)
        == len(s["cycles"])
        == s["assembly"]["scope"]["shear_hinges"]
        and ids == cyclic.keys(),
        "Incomplete hinge map",
    )
    openings = []
    for row in d["lintels"]:
        key = row["object"]
        vu = row["vu_kN"]
        check = cyclic[key]
        xyz = [s["nodes"][str(n)] for n in set(groups[key])]
        xs, ys, zs = zip(*xyz, strict=True)
        tags = s["mapping"]["AREA:" + key]
        require(
            len(tags) == 9 and len(xyz) == 9 and max(ys) == min(ys),
            "Unreviewed opening",
        )
        span, height = max(xs) - min(xs), max(zs) - min(zs)
        close(span, geometry["ln_m"], "opening span")
        close(height, geometry["depth_m"], "header depth")
        t = geometry["tw_m"]
        inputs = design.hinge_for_demand(
            **geometry,
            vu_kN=vu,
            e_kpa=props["E"],
            nu=props["nu"],
            basis=d["basis"],
            tau_ve_mpa=vu / (1000 * t * height),
            fy_mpa=beam.FY_MPA_DEFAULT,
            alpha_deg=beam.ALPHA_DEG_DEFAULT,
        )
        h = inputs["backbone"]
        review = inputs["design"]
        (sy, vn), (sa, fa), (sb, fb) = h["points"]
        for k, v in (
            ("Vu_kN", vu),
            ("Vn_kN", vn),
            ("yield_mm", sy * 1000),
            ("amplitude_mm", sa * 1000),
        ):
            close(float(check[k]), v, k)
        level = int(row["story"].removeprefix("Story"))
        openings.append(
            dict(
                object=key,
                story=level,
                bay=row["bay"],
                hinge=tags[2],
                x_left_m=min(xs),
                y_m=min(ys),
                z_top_m=max(zs),
                span_m=span,
                depth_m=height,
                width_m=t,
                clear_m=min(zs) - max(zs) * (level - 1) / level,
                v_X_kN=row["v_X_kN"],
                v_Y_kN=row["v_Y_kN"],
                governing=row["governing_axis"],
                vu_kN=vu,
                **{
                    k: review[k]
                    for k in (
                        "tau_ve_mpa",
                        "trigger_tau_mpa",
                        "trigger_shear_kN",
                        "asd_mm2",
                        "vn_over_vu",
                    )
                },
                above_proxy_threshold="Yes" if review["diagonals_required"] else "No",
                k_beam_kN_m=inputs["k_beam_kN_per_m"],
                ratio_psi=h["shear_ratio_psi_units"],
                **h["table5"],
                yield_mm=sy * 1000,
                vn_kN=vn,
                plateau_mm=sa * 1000,
                plateau_kN=fa,
                residual_mm=sb * 1000,
                residual_kN=fb,
                isolated_samples=int(check["samples"]),
                isolated_peak_kN=float(check["positive_peak_kN"]),
                isolated_min_kN=float(check["negative_peak_kN"]),
            )
        )
    geometry_by_area = {c["source_wall"]: set() for c in s["cages"]}
    for e in s["shells"]:
        if e["category"] == "SHEAR WALL" and e["object"] in geometry_by_area:
            geometry_by_area[e["object"]].update(e["nodes"])
    cages = []
    index = {}
    for c in s["cages"]:
        k = c["source_wall"]
        stats = s["audit"]["areas"][k]
        row = {
            name: (v if name in ("story", "source_wall", "pier") else float(v))
            for name, v in c.items()
            if name not in ("basis", "ultimate_compression_strain")
        }
        close(row["confined_fcc_mpa"], stats["confined_peak_mpa"], "cage peak")
        xs, ys, zs = zip(
            *(s["nodes"][str(n)] for n in geometry_by_area[k]), strict=True
        )
        width = max(max(xs) - min(xs), max(ys) - min(ys))
        close(width * (max(zs) - min(zs)), stats["wall_area_m2"], "source area")
        row.update(
            axis="X" if max(xs) - min(xs) > max(ys) - min(ys) else "Y",
            x_min_m=min(xs),
            x_max_m=max(xs),
            y_min_m=min(ys),
            y_max_m=max(ys),
            z_min_m=min(zs),
            z_max_m=max(zs),
            wall_area_m2=stats["wall_area_m2"],
            boundary_area_m2=stats["boundary_area_m2"],
            boundary_panels=stats["boundary_panels"],
            ultimate_compression_strain=c["ultimate_compression_strain"]
            or "Unverified",
        )
        cages.append(row)
        index[k] = row
    panels = []
    for tag, p in s["panels"].items():
        cage = index[p["source_wall"]]
        close(p["confined_peak_mpa"], cage["confined_fcc_mpa"], "section strength")
        close(p["confined_peak_strain"], cage["confined_eps_cc"], "section strain")
        panels.append(
            dict(
                element=int(tag),
                story=cage["story"],
                pier=cage["pier"],
                **{
                    k: v
                    for k, v in p.items()
                    if k not in ("post_peak_basis", "ultimate_strain_verified")
                },
                ultimate_strain="Unverified",
            )
        )
    require(
        len(cages) == len(index) == s["audit"]["totals"]["wall_objects"]
        and len(panels) == s["audit"]["totals"]["boundary_panels"],
        "Incomplete walls",
    )
    return {"Openings": openings, "Cages": cages, "Panels": panels}


def core_fits(direct, data, panels):
    """Read the optional full monotonic fit. Join by section, never by shell ID."""
    law = Path(direct).resolve().parents[1] / "Law"
    path = law / "Calibrated.json"
    if not path.exists():
        return []
    verify(path, "4270a626a5f02edebb2098d9d9736c1a14e9081caedf5c73ddbaee6c8f199f8c")
    result = wa.read(path)
    verify(law / "Trial.json", result["trial_sha256"])
    verify(law / "Calibrated_Curves.csv", result["curves_sha256"])
    args = result["argument_order"]
    by_tag = result["by_section_tag"]
    require(
        result["assignments_sha256"] == data["audit"]["sha256"][wa.PANELS]
        and result["material"] == LAW
        and len(by_tag) == len(panels)
        and {str(p["section_tag"]) for p in panels} == by_tag.keys(),
        "Core fit section map mismatch",
    )
    local = data["trial"]["coupons"]["fitted"][1:]
    require(len(local) == 2, "Unexpected local core inventory")
    links = {
        (row["fc_mpa"], row["strain"]): (row["args"], label)
        for row, label in zip(local, ("W240–W242", "W243–W245"), strict=True)
    }
    grouped = {}
    for p in panels:
        key = (p["confined_peak_mpa"], p["confined_peak_strain"])
        grouped.setdefault(key, []).append(p["section_tag"])
    require(
        len(grouped) == 7 and links.keys() <= grouped.keys(), "Unexpected core families"
    )
    out = []
    for i, (key, tags) in enumerate(sorted(grouped.items()), 1):
        runs = [
            r for r in result["runs"] if (r["target_mpa"], r["target_strain"]) == key
        ]
        require(
            len(runs) == 4
            and {(r["axis"], r["steps_to_target"]) for r in runs}
            == {(ax, n) for ax in "XY" for n in (2000, 4000)},
            "Incomplete monotonic controls",
        )
        values = runs[0]["args"]
        require(
            all(r["args"] == values and r["panels"] == len(tags) for r in runs)
            and all(by_tag[str(t)] == values for t in tags),
            "Conflicting core assignment",
        )
        label = UN
        if key in links:
            local_args, label = links[key]
            for actual, target in zip(local_args, values, strict=True):
                close(actual, target, "local core fit")
        out.append(
            {
                "family": i,
                "status": "Diagnostic only",
                "panels": len(tags),
                "section_tag_min": min(tags),
                "section_tag_max": max(tags),
                "target_mpa": key[0],
                "target_strain": key[1],
                **dict(zip(args, values, strict=True)),
                "runs": len(runs),
                "max_abs_peak_error_pct": max(abs(r["peak_error_pct"]) for r in runs),
                "max_abs_strain_error_pct": max(
                    abs(r["strain_error_pct"]) for r in runs
                ),
                "local_cut_rows": label,
                "scope": result["scope"],
            }
        )
    return out


def assignments(direct: Path) -> dict[str, list[dict]]:
    """Return flat, private-only schedules keyed by source object and element."""
    data = sources(direct)
    result = tables(data)
    fits = core_fits(direct, data, result["Panels"])
    if fits:
        result["Core fits"] = fits
    return result


def catalog(direct: Path) -> tuple[list[dict], list[dict]]:
    """Return machine-readable evidence with numeric scalars and a separate bibliography."""
    s = sources(direct)
    lookups = tables(s)
    rows = []

    def group(
        group_name, model, source, refs, basis, impact, status=ACTIVE, sensitivity=PRE
    ):
        def add(
            parameter,
            value,
            unit=UN,
            *,
            src=source,
            why=basis,
            effect=impact,
            state=status,
            sense=sensitivity,
            links=refs,
        ):
            require(
                not isinstance(value, bool)
                and (isinstance(value, str) or math.isfinite(value)),
                "Invalid wall value",
            )
            rows.append(
                {
                    "id": f"W{len(rows) + 1:03}",
                    "group": group_name,
                    "model": model,
                    "parameter": parameter,
                    "value": value,
                    "unit": unit,
                    "status": state,
                    "sensitivity": sense,
                    "basis": why,
                    "impact": effect,
                    "source": src,
                    "refs": [f"W{n:02}" for n in links],
                }
            )

        return add

    def span(add, records, key, title, unit, source, **kwargs):
        for suffix, v in limits(r[key] for r in records):
            add(title + suffix, v, unit, src=source + " · " + key, **kwargs)

    wall, slab, scope = s["wall"], s["slab"], s["assembly"]["scope"]
    peer = s["peer"]
    g = s["demand"]["geometry"]
    counts = s["audit"]["totals"]
    layer = peer["fsam_panels"]["web"]
    concrete = peer["wall_concrete"]
    t = wall["thickness"]
    steel = t * (layer["rho_x"] + layer["rho_y"])
    add = group(
        "Core geometry",
        "ShellMITC4",
        wa.MODEL + " · shells[].properties",
        [6, 16],
        "Frozen V118 geometry common to XY and YX. Original EDB identity unavailable.",
        "Defines the envelope and force path.",
        OBS,
    )
    for k, name, unit in (
        ("property", "Section", UN),
        ("material", "Grade label", UN),
        ("thickness", "Thickness", "m"),
        ("nu", "Poisson ratio", UN),
        ("weight", "Unit weight", "kN/m³"),
    ):
        add(name, wall[k], unit)
    add(
        "Base modulus",
        wall["E"] / 1000,
        "MPa",
        effect="Used by the confined matrix and header. The web factory overrides this modulus.",
    )
    for k, name, unit in (
        ("wall_objects", "Wall source objects", "count"),
        ("wall_area_m2", "Net wall face area", "m²"),
        ("boundary_area_m2", "Width-weighted strip area", "m²"),
        ("web_panels", "Web-only shells", "count"),
    ):
        add(name, counts[k], unit, src="Wall_Audit.json · totals." + k)
    add(
        "Shell count",
        scope["wall_panels"],
        "count",
        src=wa.ASSEMBLY + " · scope.wall_panels",
    )
    for axis, val in zip("XYZ", scope["grid_m"], strict=True):
        add(
            axis + " target grid",
            val,
            "m",
            src=wa.ASSEMBLY + " · scope.grid_m",
            why="Mesh control. Actual heights adapt to the opening, floor and lintel.",
        )
    for axis, along, across in (("X", "x", "y"), ("Y", "y", "x")):
        first = [
            c for c in lookups["Cages"] if c["axis"] == axis and c["story"] == "Story1"
        ]
        lines = {c[across + "_min_m"] for c in first}
        extents = []
        for v in sorted(lines):
            line = [c for c in first if c[across + "_min_m"] == v]
            lo = along + "_min_m"
            hi = along + "_max_m"
            extents.append(
                {
                    "gross": max(c[hi] for c in line) - min(c[lo] for c in line),
                    "solid": sum(c[hi] - c[lo] for c in line),
                }
            )
        add(
            axis + " lines at first storey",
            len(lines),
            "count",
            src=wa.MODEL + " · SHEAR WALL nodes excluding demand lintels",
        )
        for k in ("gross", "solid"):
            span(
                add,
                extents,
                k,
                axis + " first-storey " + k + " length per line",
                "m",
                wa.MODEL + " · SHEAR WALL extents",
            )
    z = s["zones"]
    add(
        "Solid pier regions",
        z["pier_count"],
        "count",
        src=wa.ZONES + " · pier_count",
        why="Predecessor map. The coverage audit checks integrated area by source wall.",
    )
    add(
        "Boundary extent at each pier end",
        z["boundary_length_rule"],
        UN,
        src=wa.ZONES + " · boundary_length_rule",
        links=[8],
        state="Conditional",
        why="Project applies the NBC length rule to each solid pier. The gross stress trigger remains unverified.",
    )
    add(
        "Opening edge bars",
        "Unverified",
        src="V161 wall_regions[0].reinforcement",
        state=GAP,
        sense=MISSING,
        links=[8, 16],
        why="Distributed layers do not specify replacement bars around each void.",
        effect="Check interrupted steel, edge anchorage and shear planes.",
    )
    add = group(
        "Web and covers",
        LAW,
        WEB,
        [1, 2],
        "Builder transfers the Appendix B.3 specimen web to the plane-stress material. Stresses shown in MPa.",
        "Controls unconfined matrix stress and cracking.",
        ACTIVE,
        PAIRED,
    )
    add(
        "Compression input",
        -concrete["fpcc"],
        "MPa",
        effect="Positive damage input. See the separate free-lateral coupon peak.",
    )
    add("Tension input", concrete["ft"], "MPa")
    add("Modulus", concrete["Ec"], "MPa")
    add("Poisson ratio", wall["nu"])
    add(
        "Plate shear modulus",
        concrete["Ec"] / (2 * (1 + wall["nu"])),
        "MPa",
        effect="PlateFromPlaneStress transverse shear stiffness.",
    )
    for key, value in zip(
        ("beta", "Ap", "An", "Bn"), (0.6, 0.5, 2.0, 0.75), strict=True
    ):
        add(
            key,
            value,
            why="Builder omits optional arguments. OpenSees defaults apply.",
            state="Active · default",
            links=[2],
            sense=PAIRED if key == "Bn" else PRE,
            effect="Changes plastic flow or damage evolution.",
        )
    add = group(
        "Wall steel",
        "SteelMPF / PlateRebar",
        STEEL,
        [1, 3],
        "PEER web steel on both faces, also in boundary panels. Positive stress magnitudes.",
        "Governs cyclic bar response. No separate boundary longitudinal bar layer.",
        ACTIVE,
        PAIRED,
    )
    for k, value in peer["wall_steel"].items():
        why = {
            "cR1": "Project uses A1 divided by R0. PEER prints A1 directly.",
            "cR2": "Specimen A2 maps to cR2.",
        }.get(k, "Web specimen card.")
        if k in ("a1", "a2", "a3", "a4"):
            why = (
                "Explicit isotropic hardening arguments matching the command defaults."
            )
        add(
            k,
            value,
            "MPa" if k in ("fyp", "fyn", "E0") else UN,
            why=why,
            sense=PAIRED if k in ("fyp", "fyn") else PRE,
        )
    for key, angle in (("rho_x", 0), ("rho_y", 90)):
        add(key, layer[key], "fraction", src=WEB + " · " + key)
        add(key + " per face", 500 * t * layer[key], "mm", src=WEB)
        add(key + " orientation", angle, "deg", src=WEB, sense=PRE)
    add(
        "Total equivalent thickness",
        1000 * steel,
        "mm",
        src="Wall_Audit.json · totals.boundary_steel_mm_min_max",
        why="Also recovered from total thickness less the confined core and both covers.",
    )
    add = group(
        "Web layers",
        "LayeredShell",
        WEB,
        [6],
        "Symmetric section from face to face. Outer concrete occupies a quarter of net concrete on each side.",
        "Sets layer position and bending response.",
        ACTIVE,
        PAIRED,
    )
    add("Layers", 7, "count")
    add("Order", "Concrete / X / Y / concrete / Y / X / concrete")
    add("Each outer concrete layer", 250 * (t - steel), "mm")
    add("Middle concrete layer", 500 * (t - steel), "mm")
    add = group(
        "Boundary panels",
        "ConcreteCM / FSAM",
        BOUND,
        [4, 5, 7],
        "Concrete-only FSAM at centre, explicit bars outside it. Peak follows each trial cage.",
        "Introduces a different matrix law and post-peak uncertainty.",
        ACTIVE,
        ASSIGN,
    )
    add(
        "Confined panels",
        counts["boundary_panels"],
        "count",
        src=wa.TRANSFER + " · confined_boundary_panel_count",
        state=OBS,
    )
    for k, unit in (
        ("covered_panel_width_fraction", "fraction"),
        ("effective_core_depth_m", "m"),
        ("outer_concrete_each_m", "m"),
        ("confined_peak_mpa", "MPa"),
        ("confined_peak_strain", "strain"),
        ("confined_initial_modulus_mpa", "MPa"),
        ("compression_shape", UN),
    ):
        span(
            add,
            lookups["Panels"],
            k,
            k.replace("_", " "),
            unit,
            wa.PANELS + " · panel_assignments",
            state=OBS,
        )
    for key in ("xcrn", "ft", "et", "rt", "xcrp"):
        add(
            key,
            concrete[key],
            "MPa" if key == "ft" else UN,
            links=[1, 4],
            why="The confined envelope retains these PEER unconfined terms.",
            sense=PRE,
        )
    add(
        "GapClose",
        0,
        links=[4],
        why="Optional argument omitted, default closure.",
        sense=PRE,
    )
    for key, val in peer["fsam"].items():
        add(
            "FSAM " + key,
            val,
            links=[1, 5],
            why="Shear friction coefficient."
            if key == "nu"
            else "Dowel parameter. Embedded steel ratios are zero.",
            sense=PRE,
        )
    for k, u in (
        ("Embedded X", "fraction"),
        ("Embedded Y", "fraction"),
        ("FSAM density", "t/m³"),
    ):
        add(k, 0, u, sense=PRE)
    add("Plate shear modulus", wall["E"] / 2000 / (1 + wall["nu"]), "MPa", sense=PRE)
    add(
        "Ultimate compression strain",
        "Unverified",
        state=GAP,
        sense=MISSING,
        src=wa.PANELS + " · ultimate_strain_verified",
        why="All entries false. Cage trial ultimate strains blank.",
        effect="No supported crushing or hoop-fracture limit.",
    )
    add = group(
        "Cage trials",
        "Rectangular Mander peak",
        wa.CAGES,
        [7],
        "Candidate geometry and lower directional confining pressure. Used to generate peaks, not a rebar schedule.",
        "Sets the confined peak. Distinguish hoop ratios from explicit PlateRebar layers.",
        "Conditional",
        ASSIGN,
    )
    for k in s["cages"][0]:
        if k in (
            "basis",
            "story",
            "pier",
            "source_wall",
            "ultimate_compression_strain",
            "wall_area_m2",
            "boundary_area_m2",
            "boundary_panels",
        ):
            continue
        unit = "mm" if k.endswith("_mm") else "MPa" if k.endswith("_mpa") else UN
        span(add, lookups["Cages"], k, k.replace("_", " "), unit, wa.CAGES)
    families = Counter(
        (p["confined_peak_mpa"], p["confined_peak_strain"]) for p in lookups["Panels"]
    )
    for i, ((fc, eps), count) in enumerate(sorted(families.items()), 1):
        add(f"Family {i} · {count} panels · peak", fc, "MPa")
        add(f"Family {i} · ConcreteCM epcc", -eps, "strain")
    add = group(
        "Generic wall targets",
        "V161",
        wa.GENERIC,
        [1],
        "The research assignment matches the demand file. The Direct wall factory separately selects the PEER web.",
        "Comparison input. Do not substitute it for the active wall section.",
        TARGET,
        PAIRED,
    )
    for k, v in s["assigned"]["material_overrides"].items():
        add(
            k,
            v,
            "MPa" if k.endswith("_mpa") else UN,
            src=wa.GENERIC + " · material_overrides." + k,
        )
    add(
        "Equivalent steel thickness",
        s["audit"]["comparison"]["steel_equivalent_mm"]["generic"],
        "mm",
    )

    floor = scope["slab_audit"]
    add = group(
        "Slab",
        floor["element"],
        wa.MODEL + " · FLOOR properties",
        [13, 14],
        "Direct thin-floor assembly keeps gross membrane stiffness, physical depth and nodal mass.",
        "Controls elastic floor flexure and slab transfer.",
        OBS,
    )
    for k, name, unit in (
        ("property", "Section", UN),
        ("material", "Grade", UN),
        ("thickness", "Physical thickness", "m"),
        ("nu", "Poisson ratio", UN),
        ("weight", "Unit weight", "kN/m³"),
    ):
        add(name, slab[k], unit)
    for k in ("section", "objects", "panels"):
        add(k, floor[k], "count" if k != "section" else UN, src=SLAB + " · " + k)
    add("Membrane modulus", slab["E"] / 1000, "MPa")
    add(
        "Bending multiplier",
        floor["bending_factor"],
        "Ig",
        src=SLAB + " · bending_factor",
        links=[12, 13],
        why="Conventional slab strength adoption from IS Table 5, separate from NBC seismic rules.",
    )
    add(
        "Plate modulus",
        slab["E"] / 1000 * floor["bending_factor"],
        "MPa",
        src="assembly.py:1615–1630",
        state=ACTIVE,
    )
    add(
        "Section mass density",
        0,
        "t/m³",
        src="assembly.py:1625–1628",
        state=ACTIVE,
        why="Mass remains nodal. The shell adds no new mass.",
    )
    add(
        "Service bending multiplier",
        s["config"]["slab_bending_factor_sls"],
        "Ig",
        src=CONFIG + " · slab_bending_factor_sls",
        links=[12],
        state="Inactive · SLS",
        sense="Configured only",
    )
    for k in ("shared_wall_joints", "edge_penalties"):
        add(
            k.replace("_", " "),
            s["assembly"]["wall_slab"][k],
            "count",
            src=wa.ASSEMBLY + " · wall_slab." + k,
        )
    add("Diaphragm", "Rigid in plane", src=wa.ASSEMBLY + " · scope.formulation")
    add(
        "Modal reference floor",
        scope["hinge_reference"],
        src=wa.ASSEMBLY + " · scope.hinge_reference",
        state="Sizing reference",
        effect="Modal shear used a separate floor formulation.",
    )
    d = s["demand"]
    op = lookups["Openings"]
    add = group(
        "Coupling beam",
        "Timoshenko / zeroLength",
        HEADER,
        [8, 9, 10],
        "Shared-node attachment. No interpolated top-edge stations.",
        "Transfers shear through the vertical spring. The five other DOFs have finite stiffness.",
    )
    add(
        "Replacement objects", len(op), "count", src=wa.DEMAND + " · lintels", state=OBS
    )
    add(
        "Bays",
        ", ".join(sorted({o["bay"] for o in op})),
        src=wa.DEMAND + " · lintels[].bay",
    )
    add("Attachment", d["header_attachment"], src=wa.DEMAND + " · header_attachment")
    add("Per opening", d["connection_basis"], src=wa.DEMAND + " · connection_basis")
    span(
        add,
        op,
        "clear_m",
        "Clear opening height",
        "m",
        wa.MODEL,
        why="Height from model lintel soffit and regular storey levels. Drawing confirmation pending.",
    )
    for k, val in g.items():
        add(
            k,
            val,
            "MPa" if k == "fck_mpa" else "m",
            src=wa.DEMAND + " · geometry." + k,
            state=OBS,
        )
    ratio = g["ln_m"] / g["depth_m"]
    area = g["tw_m"] * g["depth_m"]
    e = wall["E"]
    shear = e / (2 * (1 + wall["nu"]))
    bf, sf = hinge.stiffness_factors(ratio, d["basis"])
    add("Clear span to depth", ratio)
    add("Gross area", area, "m²")
    add("Elastic modulus", e / 1000, "MPa")
    add("Shear modulus", shear / 1000, "MPa")
    for name, v, unit in (
        ("Flexural coefficient", hinge.TBI_FLEX_COEFF, UN),
        ("Flexural cap", hinge.TBI_FLEX_CAP, "EcIg"),
        ("Flexural multiplier", bf, "EcIg"),
        ("Shear multiplier", sf, "EcAg"),
    ):
        add(
            name,
            v,
            unit,
            src="coupling_beam_hinge.py:15–20,42–53",
            links=[9],
            why="TBI Table 4-3 for reinforced concrete coupling beams.",
        )
    arm = beam.rigid_link_section(g["tw_m"], g["depth_m"])
    for name, v, unit in (
        ("Effective Iy", g["tw_m"] * g["depth_m"] ** 3 / 12 * bf, "m⁴"),
        ("Gross Iz", g["depth_m"] * g["tw_m"] ** 3 / 12, "m⁴"),
        ("Torsion J", 1e-3 * area, "m⁴"),
        ("Avy", 5 * area / 6, "m²"),
        ("Avz", sf * e * area / shear, "m²"),
        ("Rigid arm section factor", beam.RIGID_LINK_SECTION_FACTOR, "× gross lintel section"),
        ("Rigid arm area", arm["area"], "m²"),
        ("Rigid arm J", arm["j"], "m⁴"),
        ("Rigid arm Iy (in-plane)", arm["iy"], "m⁴"),
        ("Rigid arm Iz (out-of-plane)", arm["iz"], "m⁴"),
        ("UX and UY stiffness", beam.HINGE_RIGID_STIFFNESS, "kN/m"),
        ("Rotation stiffness", beam.HINGE_RIGID_STIFFNESS, "kN m/rad"),
    ):
        add(
            name,
            v,
            unit,
            links=[9, 17] if name in ("Effective Iy", "Avz") else [17],
            why="Numerical section or link assignment from the builder. The arm and torsion values require sensitivity checks.",
        )
    add(
        "Vertical direction",
        3,
        "global DOF",
        src="lintel_beam_hinge.py:547–551",
        links=[11],
    )
    add(
        "Sizing source",
        d["source"],
        src=wa.DEMAND + " · source",
        state="Sizing reference",
        why=d["limits"],
    )
    add(
        "Modes",
        d["nmodes"],
        "count",
        src=wa.DEMAND + " · nmodes",
        state="Sizing reference",
    )
    for name, v, unit in (
        ("Diagonal fy", beam.FY_MPA_DEFAULT, "MPa"),
        ("Diagonal angle", beam.ALPHA_DEG_DEFAULT, "deg"),
    ):
        add(
            name,
            v,
            unit,
            src="lintel_beam_hinge.py:35–36,331–332",
            state="Sizing assumption",
            why="Source default. No runtime environment receipt. These cancel in Vn but affect candidate steel area.",
            links=[8],
        )
    add(
        "Area coefficient",
        design.ASD_COEFF,
        src="lintel_diagonal_design.py:16–23",
        links=[8],
        why="NBC Annex A Eq. 5.5.2(b) requires factored shear. M6 substitutes elastic modal demand.",
    )
    add(
        "Hinges above modal stress trigger",
        sum(r["above_proxy_threshold"] == "Yes" for r in op),
        "count",
        src=wa.DEMAND + " · lintels[].vu_kN and lintel_diagonal_design.py:111–118",
        links=[8],
        why="Gross-section modal shear stress compared to Eq. 5.5.2(a).",
        effect="Screen only. All research hinges use the trial diagonal formula.",
    )
    add(
        "Verified diagonal layout",
        "Unavailable",
        state=GAP,
        sense=MISSING,
        links=[8],
        why="No discrete group, anchorage and confinement verification in the demand.",
        effect="Installed capacity remains unknown.",
    )
    for name, value, unit in (
        ("Trigger coefficient", design.TRIGGER_COEFF, UN),
        ("Minimum bars per diagonal", design.MIN_BARS_PER_GROUP, "bars"),
        ("Minimum diameter", design.MIN_DIAMETER_MM, "mm"),
        ("Maximum confinement spacing", design.MAX_CONFINEMENT_SPACING_MM, "mm"),
        ("Anchorage multiplier", design.ANCHORAGE_FACTOR, "Ld"),
    ):
        add(
            name,
            value,
            unit,
            state="Reference only",
            sense="Detailing unverified",
            src="lintel_diagonal_design.py:16–22",
            links=[8],
            why="NBC Annex A §5.5. Discrete detailing has no validated source.",
            effect="Check development into piers and confined diagonal bar groups.",
        )
    for x, parameters in hinge.TABLE5_LOW_ASPECT.items():
        for k in ("a", "b", "c"):
            add(
                f"Table 5 {k} at index {x:g}",
                parameters[k],
                "fraction" if k == "c" else "rad",
                src="coupling_beam_hinge.py:13–18",
                links=[10],
                state="Lookup rule",
                sense="Interpolated by demand",
                why="Low-aspect diagonal rows from the project transcription.",
                effect="Linear interpolation between the index limits, clamped outside.",
            )
    for key, label, unit in (
        ("vu_kN", "Elastic shear proxy", "kN"),
        ("tau_ve_mpa", "Proxy shear stress", "MPa"),
        ("trigger_tau_mpa", "Trigger stress", "MPa"),
        ("asd_mm2", "Trial area per diagonal", "mm²"),
        ("vn_over_vu", "Vn / Vu", UN),
        ("k_beam_kN_m", "Guided beam stiffness", "kN/m"),
        ("ratio_psi", "Table 5 stress index", "√psi"),
        ("a", "Plateau plastic rotation", "rad"),
        ("b", "Residual plastic rotation", "rad"),
        ("c", "Residual strength ratio", UN),
        ("interpolation_t", "Table 5 interpolation", UN),
        ("vn_kN", "Nominal hinge strength", "kN"),
        ("yield_mm", "Yield slip", "mm"),
        ("plateau_mm", "Plateau end slip", "mm"),
        ("residual_mm", "Residual slip", "mm"),
        ("residual_kN", "Residual force", "kN"),
    ):
        span(
            add,
            op,
            key,
            label,
            unit,
            "Openings · " + wa.DEMAND + " and lintel_diagonal_design.py:102–132",
            why="Each row follows its own Vu. Sizing forces Vn / Vu = 2 / 1.74. Negative backbone mirrors the three positive points.",
            effect="Spring slip differs from the chord motion. No independent strength check.",
            sense=ASSIGN,
        )
    add(
        "Initial spring stiffness",
        1000 * op[0]["vn_kN"] / op[0]["yield_mm"],
        "kN/m",
        src="coupling_beam_hinge.py · shear_hinge_backbone",
        why="Numerical penalty before yield.",
    )
    add(
        "Spring / guided stiffness",
        1000 * op[0]["vn_kN"] / op[0]["yield_mm"] / op[0]["k_beam_kN_m"],
        src="coupling_beam_hinge.py · shear_hinge_backbone",
    )
    for key, val in zip(
        ("pinchX", "pinchY", "damage1", "damage2", "beta"),
        (1.0, 1.0, 0.0, 0.0, 0.0),
        strict=True,
    ):
        add(
            key,
            val,
            src="lintel_beam_hinge.py:547–551",
            links=[11],
            why="Explicit Hysteretic argument.",
            effect="No calibrated pinching, cycle damage or unloading degradation.",
        )
    add(
        "Isolated spring samples",
        s["cyclic"]["samples"],
        "count",
        src=CYCLES + ".json · samples",
        state=TEST,
        sense="Tested to plateau",
        why=s["cyclic"]["scope"],
        effect="Numerical sign and end-force check only.",
    )
    add(
        "Isolated peak end imbalance",
        s["cyclic"]["max_end_error_kN"],
        "kN",
        src=CYCLES + ".json · max_end_error_kN",
        state=TEST,
        sense="Tested to plateau",
        why=s["cyclic"]["scope"],
        effect="Does not test deterioration or coupling to piers.",
    )
    add(
        "Alternative flexural multiplier",
        hinge.NAISH_FULL_SCALE_FLEX,
        "EcIg",
        src="coupling_beam_hinge.py · stiffness_factors",
        links=[10],
        state="Inactive · option",
        sense="No paired test",
        why="Full-scale alternative for different tested aspect ratios.",
        effect="Would change both guided stiffness and spring yield slip.",
    )
    trial = s["trial"]
    coupon = trial["coupons"]
    add = group(
        "Web coupon",
        LAW,
        TRIAL,
        [2, 15],
        "Native one-element monotonic free-lateral compression. The original threshold and measured peak have different meanings.",
        "Matrix-only control. No bars, biaxial loading, cyclic qualification or tower stress.",
        TEST,
        "Tested · monotonic",
    )
    for label, record, key in (
        ("Direct", coupon["direct_web"], "direct_web"),
        ("Fitted", coupon["fitted"][0], "fitted[0]"),
    ):
        for field, desc, unit in (
            ("peak_mpa", "peak", "MPa"),
            ("peak_strain", "peak strain", "strain"),
        ):
            add(
                label + " " + desc,
                record[field],
                unit,
                src=TRIAL + " · coupons." + key + "." + field,
            )
    for idx, fit in enumerate(coupon["fitted"]):
        label = "Web" if idx == 0 else f"Core {idx}"
        emit = (
            group(
                "Core coupons · local cuts",
                LAW,
                TRIAL,
                [2, 7],
                "Confined matrix target from the three isolated cuts. Only two core families occur there.",
                "Fitted damage is diagnostic. The active core uses ConcreteCM in FSAM.",
                TEST,
                "Tested · local cuts",
            )
            if idx
            else add
        )
        emit(
            label + " target",
            fit["fc_mpa"],
            "MPa",
            src=TRIAL + f" · coupons.fitted[{idx}].fc_mpa",
        )
        emit(
            label + " fitted threshold",
            fit["args"][3] / 1000,
            "MPa",
            src=TRIAL + f" · coupons.fitted[{idx}].args[3]",
        )
        emit(
            label + " fitted Bn",
            fit["args"][7],
            src=TRIAL + f" · coupons.fitted[{idx}].args[7]",
        )
    add(
        "Coarse web prepeak dips",
        len(coupon["web_1000_prepeak_dips"]),
        "count",
        src=TRIAL + " · coupons.web_1000_prepeak_dips",
        why="A local dip in the 1,000 increment check disappeared at 2,000 increments per peak strain.",
    )
    for variant, method in (
        ("direct", "Original hybrid"),
        ("matched", "V161 fitted web, retained FSAM core"),
        ("fitted", "V161 fitted web and peak-fitted core"),
        ("split", "FSAM web centre, fitted covers"),
        ("fsam", "FSAM concrete throughout"),
    ):
        add = group(
            "Wall cuts · " + variant,
            method,
            TRIAL,
            [15],
            "Three isolated ten-shell cuts with axial proxy and imposed XY motion. External bars retained.",
            "Compare at the same endpoint. Timing and equilibrium cannot establish dynamic equivalence.",
            TEST,
            "Tested · isolated",
        )
        pair = [p for p in trial["benchmark"] if p["variant"] == variant]
        if pair:
            span(
                add,
                [p["step_sensitivity"] for p in pair],
                "max_history_difference_pct_of_peak",
                "2.20 s · half-step shear difference",
                "% of coarse peak",
                TRIAL + " · benchmark.step_sensitivity",
            )
            span(
                add,
                [p["vs_matched"] for p in pair],
                "peak_change_pct",
                "2.20 s · peak change vs matched",
                "%",
                TRIAL + " · benchmark.vs_matched",
            )
            for field, title, unit in (
                ("peak_shear_kN", "Peak shear", "kN"),
                ("signed_work_kNm", "Signed lateral work", "kN m"),
                ("gravity_shortening_mm", "Gravity shortening", "mm"),
                ("max_free_force_kN", "Peak free imbalance", "kN"),
            ):
                span(
                    add,
                    [p["coarse"] for p in pair],
                    field,
                    "2.20 s · " + title,
                    unit,
                    TRIAL + " · benchmark.coarse",
                )
            span(
                add,
                pair,
                "solve_speedup_vs_direct",
                "2.20 s · speed ratio to Direct",
                "×",
                TRIAL + " · benchmark",
            )
        for n, label in ((1, "Original"), (2, "Half increments")):
            records = [
                r
                for r in trial["full"]
                if r["variant"] == variant and r["subdivision"] == n
            ]
            add(
                label + " · completed through 3.30 s",
                sum(r["complete"] for r in records),
                "of 3 cuts",
                src=TRIAL + " · full[].complete",
            )
            add(
                label + " · balanced completions",
                sum(r["complete"] and r["residual_screen"] for r in records),
                "of 3 cuts",
                src=TRIAL + " · full[].residual_screen",
            )
            solved = [r for r in records if "max_free_force_kN" in r]
            if solved:
                add(
                    label + " · largest free-force error",
                    max(r["max_free_force_kN"] for r in solved),
                    "kN",
                    src=TRIAL + " · full[].max_free_force_kN",
                    why="Maximum over committed increments including partial runs. Endpoints differ.",
                )
        if not pair:
            add(
                "Gravity failures",
                sum(r["status"] == "gravity_rejected" for r in records),
                "of 3 cuts",
                src=TRIAL + " · full[].status",
                why="Failure on initial axial loading. No shear or runtime ranking.",
            )
    return rows, bibliography()
