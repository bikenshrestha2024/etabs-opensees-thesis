"""Read the original Trial 3 identities, completed reports and geometry. No solver.
[REF docs/source/docs/validation/20261231_REVIEW61/audit61.py.md]
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from components.ui import trial_t3_reports as native

REPORTS = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
CURRENT = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables"
CLOSED = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _json(path):
    return json.loads(path.read_bytes())


def _mapped(base, pin):
    digest = base / "Digest.json"
    assert _sha(digest) == pin
    manifest = _json(digest)
    assert set(manifest) == {"Map.csv", "Sections.csv", "WallAndHeader.json"}
    assert all(_sha(base / k) == v for k, v in manifest.items())
    sections = _rows(base / "Sections.csv")
    lookup = {r["id"]: r for r in sections}
    assert len(lookup) == len(sections)
    mappings = _rows(base / "Map.csv")
    keyed = {
        (m["kind"], m["member"], m["zone"]): lookup[m["matched_id"]] for m in mappings
    }
    assert len(keyed) == len(mappings) == 2228
    return keyed


def _changes(folder):
    old = _mapped(
        folder / "Tables",
        "d1522343e09922212f6d796d1f1cbfd41fdd849ced89964a391953a766b41d19",
    )
    now = _mapped(
        CURRENT, "5d11e4034907ce958f88a1aa2eae3d28a175e529beef769d9ec9e09a008262a0"
    )
    assert old.keys() == now.keys()
    wide = {i["beam"]: i for i in _rows(REPORTS / "FINAL_SIZES/Wide_Beams.csv")}
    out = []
    for key, before in old.items():
        after = now[key]
        if before == after:
            continue
        kind, member, zone = key
        assert kind == "BEAM" and wide[member]["storey"] == "13"
        assert wide[member][zone.lower() + "_hoops"] == "Ø16 at 100, 6 legs"
        assert {k for k in before if before[k] != after[k]} == {"id", "legs_y"}
        assert (before["legs_y"], after["legs_y"]) == ("4", "6")
        assert [
            float(after[k])
            for k in ("width_mm", "depth_mm", "link_mm", "pitch_mm", "fy_MPa")
        ] == [950, 1150, 16, 100, 550]
        out.append(
            dict(
                beam=member,
                storey=13,
                zone=zone,
                T3_section=before["id"],
                schedule_section=after["id"],
                T3_legs=4,
                schedule_legs=6,
                link_mm=16,
                pitch_mm=100,
                changed_history="No",
            )
        )
    assert len(out) == 84 and len({x["beam"] for x in out}) == 28
    return out


def _snapshot(folder):
    source = REPORTS / "REVIEW_57"
    setup = folder / "Critical/Setup.json"
    assert _json(setup)["table_sha256"] == _sha(folder / "Tables/Digest.json")
    exchanges = _rows(source / "Exchange57.csv")
    cases = sorted(_rows(source / "T3_Inputs57.csv"), key=lambda r: r["layout"])
    assert [r["layout"] for r in cases] == [f"M{i}" for i in range(7)] and len(
        exchanges
    ) == 21
    for r in cases:
        layout, job = r["layout"], r["job"]
        home = folder / "Critical/Runs" / job
        case = home / job.removeprefix("OutriggerBeamsT3_")
        identity = _json(home / "Identity.json")
        assert r["identity_sha256"] == _sha(home / "Identity.json")
        assert r["setup_sha256"] == _sha(setup)
        assert all(
            identity[k] == r[k]
            for k in ("solver_sha256", "recorder_sha256", "bars_sha256", "setup_sha256")
        )
        assert _sha(case / "Inputs.json") == identity["inputs_sha256"]
        card = _json(case / "Inputs.json")
        assert all(card[k] == r[k] for k in ("model_sha256", "config_sha256", "layout"))
        ports = [i for i in exchanges if i["layout"] == layout]
        assert sorted(p["destination"] for p in ports) == ["OpenSeesPy", "Revit", "Tcl"]
        for p in ports:
            file = folder / p["file"]
            receipt = (
                file.with_suffix(".materials.json")
                if p["destination"] != "Revit"
                else file.with_name(layout + ".json")
            )
            assert (p["sha256"], p["receipt_sha256"]) == (_sha(file), _sha(receipt))
            assert (p["model_sha256"], p["config_sha256"]) == (
                card["model_sha256"],
                card["config_sha256"],
            )
        line = dict(
            layout=layout,
            event=r["event"],
            axis=r["axis"],
            duration_s=r["duration_s"],
            state="Input only at review",
            states="",
            relaxed_steps="",
            plate_basis="",
            over="",
            references_over="",
            rounded_one="",
            gaps="",
            report_pairs="",
            verified_exchanges=len(ports),
            S13_T3_legs=4,
            S13_schedule_legs=6,
            model_sha256=r["model_sha256"],
            bars_sha256=r["bars_sha256"],
            finished_sha256="",
        )
        if layout in CLOSED:
            n = CLOSED[layout]
            (window,) = _rows(REPORTS / f"REVIEW_{n}" / f"{layout}Window{n}.csv")
            assert window["job"] == job and window["model"] == card["model_sha256"]
            assert _sha(home / "Finished.json") == window["finished_sha256"]
            assert _sha(native.report_files(case)[1]) == window["automatic_checks"]
            for suffix in ("xlsx", "docx"):
                assert _sha(native.office(case, suffix)) == window["original_" + suffix]
            data = native.read(case)
            assert data["plate_basis"] == "0.9 Fy" and data["layout"] == layout
            line.update(
                state="Short window only",
                states=window["states"],
                relaxed_steps=window["relaxed"],
                plate_basis=data["plate_basis"],
                over=data["over"],
                references_over=data["refs"],
                rounded_one=data["near"],
                gaps=data["gaps"],
                report_pairs=1,
                finished_sha256=window["finished_sha256"],
            )
        yield line


def _installed(case_dir, bars, seals, ledger):
    """Check the actual XY material assignments independently of solver completion."""
    from collections import Counter

    name = "Designed_Reinforcement_In_Model.json"
    directory = case_dir / "NONLINEAR_RC"
    live = directory / "XY" / name
    digest = _sha(live)
    installed = _json(live)
    assert digest == _sha(directory / "isolated_model" / name) == _sha(live)
    edges = installed.pop("wall_edge_panels_by_shell")
    assert installed == ledger
    frames = {v["section_tag"]: v for v in ledger["layouts"] if "section_tag" in v}
    laws = [frames[t] for t in ledger["frame_section"].values()]
    count = Counter(v["kind"] for v in laws)
    assert count == {"BEAM": 3300, "COLUMN": 450}
    for v in laws:
        assert v["core_confined"] and v["core_law"] == [
            "Concrete04",
            -1000 * v["fcc_MPa"],
            -v["eps_cc"],
            -v["eps_cu"],
            36000000.0,
        ]
    key = "Wall_Boundary_Zones.json"
    assert _sha(bars / key) == seals[key]
    zone = _json(bars / key)
    ends = {str(p["shell_index"]) for p in zone["panels"]}
    assert len(ends) == len(zone["panels"]) == 1150
    assert (
        len(zone["pier_coverage"]) == 225
        and zone["unlisted_policy"] == "UNCONFINED_WEB"
    )
    panels = ledger["wall_panels_by_shell"]
    assert set(edges) == set(panels) and len(edges) == 3200 and ends <= set(edges)
    materials = {v["panel_tag"]: v for v in ledger["layouts"] if "panel_tag" in v}
    for shell, (web, end) in panels.items():
        assert edges[shell] == [end if shell in ends else web] * 2
        assert materials[web]["kind"] == "WALL_WEB" and "fcc_MPa" not in materials[web]
        v = materials[end]
        assert (
            v["kind"] == "WALL_END_ZONE"
            and v["fcc_MPa"] > 36
            and 0 < v["eps_cc"] < v["eps_cu"]
        )
    proof = dict(
        confined_beam_segments=count["BEAM"],
        confined_columns=count["COLUMN"],
        restrained_boundary_shells=len(ends),
        unconfined_web_shells=len(edges) - len(ends),
        installed_XY_sha256=digest,
    )
    for label, kind in (
        ("beam", "BEAM"),
        ("column", "COLUMN"),
        ("wall_end", "WALL_END_ZONE"),
    ):
        values = [v["fcc_MPa"] for v in ledger["layouts"] if v["kind"] == kind]
        proof[label + "_fcc_min_MPa"] = min(values)
        proof[label + "_fcc_max_MPa"] = max(values)
    return proof


def _grades(folder):
    from collections import Counter
    import math

    cards = _json(CURRENT / "WallAndHeader.json")
    assert all(
        float(i["fck_MPa"]) == 45
        for i in _rows(CURRENT / "Sections.csv")
        + cards["walls"]
        + cards["coupling_beams"]
    )
    for case in _rows(REPORTS / "REVIEW_57/T3_Inputs57.csv"):
        m = case["layout"]
        bars = folder / "Critical/Bars" / m
        assert _sha(bars / "Verified.json") == case["bars_sha256"]
        seals = _json(bars / "Verified.json")["sha256"]
        for key in (
            "Reinforcement_Design.json",
            "Designed_Reinforcement_In_Model.json",
            "Coupling_Beam_Strength.json",
        ):
            assert _sha(bars / key) == seals[key]
        pack = _json(bars / "Reinforcement_Design.json")
        job = case["job"]
        assert (
            _sha(
                folder
                / "Critical/Runs"
                / job
                / job.removeprefix("OutriggerBeamsT3_")
                / "Reinforcement_Design.json"
            )
            == seals["Reinforcement_Design.json"]
        )
        ledger = _json(bars / "Designed_Reinforcement_In_Model.json")
        directory = (
            folder / "Critical/Runs" / job / job.removeprefix("OutriggerBeamsT3_")
        )
        proof = _installed(directory, bars, seals, ledger)
        assert ledger["design_sha256"] == seals["Reinforcement_Design.json"]
        assert ledger["frame_cores_confined"] == {"BEAM": True, "COLUMN": True}
        assert pack["confine_all_ends"] and pack["steel_fy_MPa"] == 550
        assert len(pack["walls"]) == 225 and len(pack["coupling_beams"]) == 100
        assert {
            float(i["fck_MPa"])
            for i in [
                *pack["sections"].values(),
                *pack["walls"],
                *pack["coupling_beams"],
            ]
        } == {45}
        assert _json(bars / "Coupling_Beam_Strength.json")["geometry"]["fck_mpa"] == 45
        laws = [i for i in ledger["layouts"] if i["kind"] in ("BEAM", "COLUMN")]
        assert laws and all(
            i["core_confined"]
            and i["fco_MPa"] == 36
            and i["cover_law"][:2] == ["Concrete01", -36000]
            and i["fcc_MPa"] > 36
            and 0 < i["eps_cc"] < i["eps_cu"]
            for i in laws
        )
        raw = folder / "Cases" / m / "OpenSees_Complete_Model_Data_V118.json"
        assert _sha(raw) == case["model_sha256"]
        model = _json(raw)
        used = set()
        for part in pack["frame_map"]:
            for j in part["indices"]:
                assert (
                    j not in used
                    and model["frames"][j]["category"]
                    == part["kind"]
                    == pack["sections"][part["matched_id"]]["kind"]
                )
                used.add(j)
        assert Counter(model["frames"][j]["category"] for j in used) == {
            "BEAM": 3300,
            "COLUMN": 450,
        }
        assert used == {
            j
            for j, f in enumerate(model["frames"])
            if f["category"] in ("BEAM", "COLUMN")
        }
        shells = model["shells"]
        assert Counter(s["category"] for s in shells) == {
            "FLOOR": 7000,
            "SHEAR WALL": 3400,
        }
        assert {s["properties"]["material"] for s in shells} == {"M45"}
        ec = 5000 * math.sqrt(45)
        assert all(
            math.isclose(e["properties"]["E"] / 1000, ec, rel_tol=1e-6)
            for e in [*shells, *(model["frames"][j] for j in used)]
        )
        yield dict(
            layout=m,
            cube_grade="M45",
            cube_MPa=45,
            limit_cube_MPa=50,
            uniform_all_storeys="Yes",
            beam_segments=3300,
            columns=450,
            wall_piers=225,
            wall_shells=3400,
            coupling_beams=100,
            slab_shells=7000,
            unconfined_frame_and_wall_MPa=36,
            assumed_factor=0.8,
            coupling_geometry_fck_MPa=45,
            concrete_E_MPa=round(ec, 3),
            grade_exceptions=0,
            basis="Verified installed XY laws. Response completion is separate.",
            design_sha256=ledger["design_sha256"],
            **proof,
        )
        del model, shells


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("trial3", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    inventory = list(_snapshot(args.trial3.resolve()))
    changes = _changes(args.trial3)
    args.destination.mkdir(exist_ok=True, parents=True)
    for name, items in [
        ("Snapshot61.csv", inventory),
        ("BeamChanges61.csv", changes),
        ("UniformGrade61.csv", list(_grades(args.trial3.resolve()))),
    ]:
        with (args.destination / name).open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=items[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(items)
        print(name, len(items))
