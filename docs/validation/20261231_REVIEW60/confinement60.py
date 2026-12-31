"""Read-only T3 confinement reconciliation for Review 60. Execute from the repository root.

No OpenSees imports or model construction. The finished-job allowlist is fixed.
[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md]
"""

import argparse
import csv
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

import psutil

for key in (
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
if not __debug__:
    raise RuntimeError("Assertions required")

ROOT = Path.cwd().parent / "outputs/OutriggerBeams/T3/Critical"
REGISTER = Path(
    "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv"
)
COMPLETED = {"M0", "M2", "M4", "M5", "M6"}
LEDGER = "Designed_Reinforcement_In_Model.json"
PACK = "Reinforcement_Design.json"
ZONES = "Wall_Boundary_Zones.json"
HEADER = "Coupling_Beam_Strength.json"
KEYS = {
    PACK: "expected_reinforcement_sha256",
    ZONES: "expected_boundary_sha256",
    HEADER: "coupling_beam_demand_sha256",
}


def read(p):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Decode an existing material record."""
    return json.loads(p.read_bytes())


def contents(p):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Return a SHA-256 digest without exporting any source paths."""
    with p.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def rows(p):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Read one CSV table."""
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def equal(a, b):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Allow only rounding noise in the reconstructed parameters."""
    assert math.isclose(float(a), float(b), rel_tol=2e-10, abs_tol=1e-12), (a, b)


def predicted(w, d, c, h, s, db, nw, nd):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Independent reproduction of the pinned rectangular restraint approximation.

    [REF L031 Mander et al. (1988), Eqs. 5, 22-24, 29, DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804)]
    The ultimate strain uses the project's separate closed-form assumption.
    """
    b0, d0 = w - 2 * c - h, d - 2 * c - h
    assert min(nw, nd) >= 2 and min(b0, d0) > 0 and s > h
    x = (w - 2 * (c + h) - db) / (nw - 1) - db
    y = (d - 2 * (c + h) - db) / (nd - 1) - db
    assert min(x, y) >= 0
    longitudinal = (2 * (nw + nd) - 4) * math.pi * db**2 / 4 / (b0 * d0)
    arch = 1 - ((nw - 1) * x * x + (nd - 1) * y * y) / (3 * b0 * d0)
    ke = arch * (1 - (s - h) / (2 * b0)) * (1 - (s - h) / (2 * d0)) / (1 - longitudinal)
    tie = math.pi * h * h / 4
    rx, ry = nd * tie / (s * d0), nw * tie / (s * b0)
    pressure = ke * min(rx, ry) * 550
    ratio = pressure / 36
    fcc = 36 * (-1.254 + 2.254 * math.sqrt(1 + 7.94 * ratio) - 2 * ratio)
    peak = 0.002 * (1 + 5 * (fcc / 36 - 1))
    limit = 0.004 + 0.6 * (rx + ry) * 550 * 0.06 / fcc
    assert fcc > 36 and 0 < peak < limit
    return dict(
        ke=ke,
        pressure_MPa=pressure,
        fcc_MPa=fcc,
        eps_cc=peak,
        eps_cu=limit,
        margin=limit - peak,
    )


def check_config(folder, ident):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Compare all numerical settings. The staging and execution path fields vary."""
    cfg = read(folder / "Nonlinear_RC_Config.json")
    for name in (
        "x_path",
        "y_path",
        "model_folder",
        "output_dir",
        "reinforcement_design",
        "wall_boundary_manifest",
        "live_control_folder",
    ):
        cfg.pop(name)
    assert cfg == ident["config"]
    assert cfg["requested_frame_cores"] == {"BEAM": True, "COLUMN": True}
    assert cfg["column_core_model"] == "Concrete04"
    assert (
        cfg["column_core_confinement"]
        == cfg["beam_core_confinement"]
        == "LITERATURE_CONSISTENT"
    )
    assert cfg["nonlinear_walls"] and cfg["all_members_nonlinear"]
    assert cfg["coupling_beam_hinge_pinching"] == "TESTED"
    assert cfg["coupling_beam_hinge_stiffness_factor"] == 20
    for file, key in KEYS.items():
        assert contents(folder / file) == cfg[key]
    assert contents(folder / "Inputs.json") == ident["inputs_sha256"]


def verify_frames(pack, ledger, cores):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Check every element's section assignment against its actual hoop schedule."""
    sections = pack["sections"]
    laws = {r["section_tag"]: r for r in ledger["layouts"] if "section_tag" in r}
    assert set(cores) == set(sections) and len(cores) == 172 and len(laws) == 181
    assert set(laws) == set(ledger["frame_section"].values())
    index = {}
    assignments = defaultdict(list)
    for part in pack["frame_map"]:
        key = part["matched_id"]
        assert sections[key]["kind"] == part["kind"]
        for i in part["indices"]:
            assert str(i) not in index
            index[str(i)] = key
            assignments[key].append(ledger["frame_section"][str(i)])
    assert set(index) == set(ledger["frame_section"]) and len(index) == 3750
    assert {
        k: len({x["member"] for x in pack["frame_map"] if x["kind"] == k})
        for k in ("BEAM", "COLUMN")
    } == {"BEAM": 750, "COLUMN": 450}
    result = []
    for key, r in sorted(sections.items()):
        family = r["kind"]
        w, d, c, h, s, db = [
            float(r[k])
            for k in (
                "width_mm",
                "depth_mm",
                "cover_mm",
                "link_mm",
                "pitch_mm",
                "tie_bar_mm",
            )
        ]
        nw, nd = int(r["legs_y"]), int(r["legs_z"])
        assert float(r["fck_MPa"]) == 45 and float(r["fy_MPa"]) == 550
        assert c == (25 if family == "BEAM" else 40)
        bars = json.loads(r["fibres_y_z_mm_area_mm2"])
        max_bar = max(math.sqrt(4 * bar[2] / math.pi) for bar in bars)
        assert max_bar <= 40.000001
        props = predicted(w, d, c, h, s, db, nw, nd)
        base = cores[key]
        assert (base["kind"], base["grade"], base["fco_MPa"]) == (family, 45, 36)
        for a, b in [("fcc", "fcc_MPa"), ("ecc", "eps_cc"), ("ecu", "eps_cu")]:
            equal(base[a], props[b])
        assert assignments[key]
        for tag in set(assignments[key]):
            card = laws[tag]
            assert (
                card["core_confined"]
                and card["kind"] == family
                and card["core_fibres"] > 0
            )
            assert (
                card["fck_MPa"] == 45
                and card["fco_MPa"] == 36
                and card["eps_c0"] == 0.002
            )
            assert (w, d, h, s) == tuple(
                card[k] for k in ("width_mm", "depth_mm", "hoop_mm", "spacing_mm")
            )
            assert card["cover_law"] == ["Concrete01", -36000, -0.002, 0, -0.006]
            assert card["core_law"][0] == "Concrete04"
            for k in ("fcc_MPa", "eps_cc", "eps_cu"):
                equal(card[k], props[k])
            for a, b in zip(
                card["core_law"][1:],
                (-1000 * props["fcc_MPa"], -props["eps_cc"], -props["eps_cu"], 36e6),
                strict=True,
            ):
                equal(a, b)
        result.append(
            dict(
                family=family,
                width_mm=w,
                depth_mm=d,
                cover_mm=c,
                hoop_mm=h,
                pitch_mm=s,
                restrained_bar_mm=db,
                legs_y=nw,
                legs_z=nd,
                bar_count=len(bars),
                max_bar_mm=round(max_bar, 4),
                elements=len(assignments[key]),
                declarations=len(set(assignments[key])),
                grade_MPa=45,
                plain_MPa=36,
                **props,
            )
        )
    assert sum(x["declarations"] for x in result) == 181
    return dict(zip(sorted(sections), result, strict=True))


def verify_walls(pack, ledger, manifest):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Match both boundaries of every pier to shell coverage and the assigned FSAM laws."""
    geometry = {r["id"]: r for r in manifest["pier_coverage"]}
    assert (
        len(geometry) == len(pack["walls"]) == 225
        and manifest["unlisted_policy"] == "UNCONFINED_WEB"
    )
    panel = {str(r["shell_index"]): r for r in manifest["panels"]}
    assert len(panel) == len(manifest["panels"]) == 1150
    tags = ledger["wall_panels_by_shell"]
    assert len(tags) == 3200 and set(tags) == set(ledger["wall_plate_m_by_shell"])
    laws = {r["panel_tag"]: r for r in ledger["layouts"] if "panel_tag" in r}
    assert Counter(x["kind"] for x in laws.values()) == {
        "WALL_END_ZONE": 6,
        "WALL_WEB": 2,
    }
    groups = {}
    seen = set()
    for wall in pack["walls"]:
        g = geometry[wall["pier"]]
        h = wall["end_hoops"]
        hoop, pitch, link = h["hoop_mm"], h["spacing_mm"], h["link_mm"]
        n, db = wall["end_bars"]
        t, L, width = wall["thickness_mm"], wall["length_mm"], wall["end_zone_mm"]
        plate = wall["plate_mm"]
        assert (
            t == 600
            and wall["net_mm"] == t - plate
            and plate == (55 if wall["z_m"] < 20 else 36)
        )
        assert (
            wall["fck_MPa"] == 45 and db <= 40 and g["each_end_mm"] == width == 0.2 * L
        )
        assert h["ash_provided_mm2"] >= h["ash_needed_mm2"]
        nw, nd = [max(2, math.ceil((side - 80) / link) + 1) for side in (t, width)]
        props = predicted(t, width, 40, hoop, pitch, db, nw, nd)
        group = groups.setdefault(
            (plate, L),
            dict(
                storeys="1-5" if plate == 55 else "6-25",
                length_mm=L,
                plate_mm=plate,
                net_RC_mm=t - plate,
                end_length_mm=width,
                cover_mm=40,
                end_bars=n,
                bar_mm=db,
                hoop_mm=hoop,
                pitch_mm=pitch,
                link_grid_mm=link,
                model_nw=nw,
                model_nd=nd,
                web_vertical_mm=wall["web_bars"][0],
                vertical_pitch_mm=wall["web_bars"][1],
                web_horizontal_mm=wall["horizontal_bars"][0],
                horizontal_pitch_mm=wall["horizontal_bars"][1],
                piers=0,
                boundary_shells=0,
                web_shells=0,
                plain_MPa=36,
                **props,
            ),
        )
        group["piers"] += 1
        boundary = 0
        area = 0
        for i in g["source_shell_indices"]:
            k = str(i)
            assert k not in seen
            seen.add(k)
            web, end = (laws[tag] for tag in tags[k])
            assert (web["kind"], end["kind"]) == ("WALL_WEB", "WALL_END_ZONE")
            assert (
                "fcc_MPa" not in web
                and web["eps_c0"] == 0.002
                and web["eps_cover_lost"] == 0.006
            )
            equal(ledger["wall_plate_m_by_shell"][k], plate / 1000)
            for side, zone in [(web, "web_ratio"), (end, "end_ratio")]:
                equal(side["vertical_ratio"], wall[zone] * t / (t - plate))
                equal(
                    side["horizontal_ratio"], wall["horizontal_ratio"] * t / (t - plate)
                )
            for key in ("fcc_MPa", "eps_cc", "eps_cu"):
                equal(end[key], props[key])
                equal(group[key], props[key])
            if k in panel:
                r = panel[k]
                assert r["pier_id"] == wall["pier"]
                a, b = r["boundary_intervals_m"][0]
                equal(a, 0)
                equal(b, r["width_m"])
                boundary += 1
                area += (b - a) * r["height_m"]
        assert boundary == g["boundary_panel_count"]
        equal(area, g["mapped_boundary_area_m2"])
        equal(area, g["declared_boundary_area_m2"])
        group["boundary_shells"] += boundary
        group["web_shells"] += len(g["source_shell_indices"]) - boundary
    assert seen == set(tags) and set(panel) <= seen
    return sorted(groups.values(), key=lambda x: (-x["plate_mm"], x["length_mm"])), set(
        panel
    )


def actual(m, folder, ledger, boundary, expected):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Check saved constitutive bindings and compressed material-state summaries."""
    data = folder / "NONLINEAR_RC/XY"
    used = read(data / LEDGER)
    edges = used.pop("wall_edge_panels_by_shell")
    assert used == ledger and set(edges) == set(ledger["wall_panels_by_shell"])
    for i, (plain, confined) in ledger["wall_panels_by_shell"].items():
        assert edges[i] == [confined if i in boundary else plain] * 2
    bind = read(data / "Material_Model_Binding.json")
    record = data / "Research_Material_Assignment_V161.json"
    assert bind["assignment_sha256"] == contents(record)
    assert bind["source_model_sha256"] == expected["model_sha256"]
    assert bind["model_config_sha256"] == expected["config_sha256"]
    mapping = read(record)["wall_boundary_mapping"]
    assert mapping["manifest_sha256"] == contents(folder / ZONES)
    assert (
        mapping["unlisted_policy"] == "UNCONFINED_WEB"
        and set(mapping["mapped_panels"]) == boundary
    )
    for r in mapping["mapped_panels"].values():
        assert set(r["regions"]) == {"BOUNDARY"}
        equal(sum(r["widths_m"]), r["width_m"])
    inv = {
        r["category"]: r
        for r in read(data / "Nonlinear_Member_Inventory.json")["members"]
    }
    for kind, n in [
        ("BEAM", 3300),
        ("COLUMN", 450),
        ("WALL", 3200),
        ("COUPLING BEAM", 100),
    ]:
        assert inv[kind]["elements"] == inv[kind]["nonlinear"] == n
        if kind in ("BEAM", "COLUMN"):
            assert inv[kind]["confined"] == n
    assert inv["COUPLING BEAM"]["types"] == {"ZeroLength": 100}
    index = read(data / "Full_Recorder_Index.json")
    assert index["status"] == "COMPLETE"
    table = rows(data / "Material_States.csv")
    assert len(table) == 6950 and len({r["element"] for r in table}) == 6950
    limit = {r.get("section_tag", r.get("panel_tag")): r for r in used["layouts"]}
    groups = defaultdict(list)
    for r in table:
        kind = r["category"]
        if kind == "WALL":
            law = limit[edges[r["member"]][0]]
            kind = law["kind"]
        else:
            key = str(int(r["element"]) - index["frame_tag_base"])
            law = limit[used["frame_section"][key]]
            assert kind == law["kind"]
        for part in ("core", "cover"):
            value = r[part + "_compression_strain"]
            if not value:
                assert (kind, part) in [
                    ("WALL_WEB", "core"),
                    ("WALL_END_ZONE", "cover"),
                ]
                continue
            peak, lim = (
                (law["eps_cc"], law["eps_cu"])
                if part == "core"
                else (law["eps_c0"], law["eps_cover_lost"])
            )
            val = -float(value)
            assert 0 <= val and math.isfinite(val)
            groups[kind, part].append((val, val / peak, val / lim))
    assert len(groups) == 6
    return [
        dict(
            layout=m,
            region=k[0],
            material="confined" if k[1] == "core" else "plain",
            pieces=len(a),
            sampled_max_compression=max(z[0] for z in a),
            max_over_peak_strain=max(z[1] for z in a),
            max_over_limit_strain=max(z[2] for z in a),
            at_peak_or_above=sum(z[1] >= 1 for z in a),
            at_limit_or_above=sum(z[2] >= 1 for z in a),
        )
        for k, a in sorted(groups.items())
    ]


def main(dest):
    """[REF docs/source/docs/validation/20261231_REVIEW60/confinement60.py.md] Reconcile the seven registered schedules and five finished assignments."""
    setup = read(ROOT / "Setup.json")
    cores = {c["section"]: c for c in read(ROOT / "FrameCores.json")}
    prepared = sorted(rows(REGISTER), key=lambda x: x["layout"])
    assert [x["layout"] for x in prepared] == [f"M{i}" for i in range(7)]
    summary, sources, strains = [], [], []
    common = None
    for item in prepared:
        m = item["layout"]
        job = item["job"]
        name = job.removeprefix("OutriggerBeamsT3_")
        stage = ROOT / "Prepared" / job
        b = ROOT / "Bars" / m
        ident = read(stage / "Identity.json")
        cert = read(b / "Verified.json")
        assert contents(stage / "Identity.json") == item["identity_sha256"]
        assert (
            contents(ROOT / "Setup.json")
            == item["setup_sha256"]
            == ident["setup_sha256"]
        )
        assert (
            contents(b / "Verified.json") == item["bars_sha256"] == ident["bars_sha256"]
        )
        assert cert["verified_commands"] and cert["study"] == "OutriggerBeamsT3"
        assert cert["layout"] == m == ident["job"]["layout"]
        assert (
            ident["job"]["id"] == job
            and ident["job"]["plan"]["coupling_beams"] == "HINGE"
        )
        for key in ("model_sha256", "config_sha256"):
            assert cert[key] == setup["cases"][m][key] == ident["job"][key] == item[key]
        for file, digest in cert["sha256"].items():
            assert contents(b / file) == digest
        check_config(stage / name, ident)
        for file in KEYS:
            assert read(stage / name / file) == read(b / file)
        pack = read(b / PACK)
        ledger = read(b / LEDGER)
        assert (
            pack["layout"] == m
            and pack["steel_fy_MPa"] == ledger["steel_fy_MPa"] == 550
        )
        assert (
            pack["confine_all_ends"]
            and pack["plate_schedule_mm"] == [55] * 5 + [36] * 20
        )
        assert pack["mechanical_frame_sha256"] == setup["frame_sha256"]
        assert pack["table_digest_sha256"] == setup["table_sha256"]
        assert (
            ledger["frame_cores_confined"] == ident["config"]["requested_frame_cores"]
        )
        assert ledger["design_sha256"] == contents(b / PACK)
        assert ledger["steel_law"][:2] == ["Steel02", 550000]
        assert ledger["pier_ends_confined_beyond_the_design"] == 0
        by_section = verify_frames(pack, ledger, cores)
        frames = sorted(
            by_section.values(),
            key=lambda x: (x["family"], x["width_mm"], x["depth_mm"], x["fcc_MPa"]),
        )
        positions = []
        for part in pack["frame_map"]:
            key = part["matched_id"]
            frame = by_section[key]
            assert frame["family"] == part["kind"]
            grid = 2 * (frame["legs_y"] + frame["legs_z"]) - 4
            if grid > frame["bar_count"]:
                assert part["kind"] == "BEAM"
                positions.append(
                    dict(
                        beam=part["member"],
                        zone=part["zone"],
                        section=key,
                        pieces=len(part["indices"]),
                        model_positions=grid,
                        section_bars=frame["bar_count"],
                        hoop_mm=frame["hoop_mm"],
                        pitch_mm=frame["pitch_mm"],
                        fcc_MPa=frame["fcc_MPa"],
                    )
                )
        positions.sort(key=lambda x: (int(x["beam"]), x["zone"]))
        assert len({x["section"] for x in positions}) == 26
        assert sum(x["pieces"] for x in positions) == 1366
        zones, ends = verify_walls(pack, ledger, read(b / ZONES))
        cages = pack["coupling_beams"]
        assert len(cages) == 100 and all(x["fck_MPa"] == 45 for x in cages)
        groups = Counter((*x["diagonal_bars"], *x["diagonal_hoops_mm"]) for x in cages)
        headers = [
            dict(
                diagonal_count=k[0],
                bar_mm=k[1],
                hoop_mm=k[2],
                pitch_mm=k[3],
                hoop_sets=k[4],
                beams=n,
                law="Shear hinge",
                separate_confined_core="No",
            )
            for k, n in sorted(groups.items())
        ]
        if common is None:
            common = (frames, zones, headers, positions)
        assert common == (frames, zones, headers, positions)
        evidence = "Prepared only"
        refs = {
            "identity": stage / "Identity.json",
            "bar_manifest": b / "Verified.json",
            "design": b / PACK,
            "boundary": stage / name / ZONES,
            "planned_ledger": b / LEDGER,
            "frame_cores": ROOT / "FrameCores.json",
        }
        if m in COMPLETED:
            target = ROOT / "Runs" / job
            finish = read(target / "Finished.json")
            assert (
                finish["identity_sha256"]
                == item["identity_sha256"]
                == contents(target / "Identity.json")
            )
            assert finish["run"] == name
            folder = target / name
            assert contents(folder / "Completed.json") == finish["completed_sha256"]
            assert finish["gate"]["status"] == "TRUNCATED_DIAGNOSTIC"
            check_config(folder, ident)
            data = folder / "NONLINEAR_RC/XY"
            strains.extend(actual(m, folder, ledger, ends, item))
            evidence = "Completed window"
            refs.update(
                finished=target / "Finished.json",
                completed=folder / "Completed.json",
                installed_ledger=data / LEDGER,
                inventory=data / "Nonlinear_Member_Inventory.json",
                binding=data / "Material_Model_Binding.json",
                reference=data / "Research_Material_Assignment_V161.json",
                material_states=data / "Material_States.csv",
                recorder_index=data / "Full_Recorder_Index.json",
            )
        sources.extend(
            dict(layout=m, role=k, bytes=p.stat().st_size, sha256=contents(p))
            for k, p in refs.items()
        )
        row = dict(
            layout=m,
            evidence=evidence,
            grade_MPa=45,
            plain_MPa=36,
            fy_MPa=550,
            beam_pieces=3300,
            columns=450,
            wall_piers=225,
            confined_end_shells=len(ends),
            plain_web_shells=3200 - len(ends),
            shear_hinges=100,
        )
        for kind, subset in [
            ("beam", [x for x in frames if x["family"] == "BEAM"]),
            ("column", [x for x in frames if x["family"] == "COLUMN"]),
            ("wall_end", zones),
        ]:
            row[kind + "_min_MPa"] = min(t["fcc_MPa"] for t in subset)
            row[kind + "_max_MPa"] = max(t["fcc_MPa"] for t in subset)
            row[kind + "_min_margin"] = min(t["margin"] for t in subset)
        summary.append(row)
        print(m, evidence)
    dest = dest.resolve()
    assert ROOT.parent != dest and ROOT.parent not in dest.parents
    dest.mkdir(exist_ok=True, parents=True)
    for stem, table in [
        ("Confinement60", summary),
        ("FrameCores60", common[0]),
        ("BeamRestraint60", common[3]),
        ("WallZones60", common[1]),
        ("HeaderHoops60", common[2]),
        ("Strains60", strains),
        ("SourcesConfinement60", sources),
    ]:
        with (dest / (stem + ".csv")).open("x", encoding="utf8", newline="") as f:
            out = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(table)
        print(stem, len(table))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    main(parser.parse_args().destination)
