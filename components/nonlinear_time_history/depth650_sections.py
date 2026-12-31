"""Bind the released Depth650_4000 nominal schedule to confined RC fibres and headers.

Call in an isolated solver process. No analysis or file writes occur here.
[REF docs/source/components/nonlinear_time_history/depth650_sections.py.md]
"""

from __future__ import annotations

import csv
import json
import math
import os
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from components.model import common_sections
from components.model import lintel_beam_hinge as lintel
from components.model.damper_hosts import trial_hosts
from components.nbc105 import reinforcement_design as design
from components.nbc105.slab550_setup import check_schedule
from components.nonlinear_time_history import designed_reinforcement as dr
from components.nonlinear_time_history.wall_boundary_mapping import (
    node_derived_pier_layout,
)
from components.shared.file_hashing import sha256_file

_STUDY = "Depth650_4000"
_SELECTION = "Nominal/DirectPull"
_LAYOUTS = tuple(f"M{i}" for i in range(7))
_LOCK = Lock()


def _require(condition, message):
    if not condition:
        raise ValueError(f"{_STUDY}: {message}")


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _json(path):
    return json.loads(path.read_bytes())


def _area(d):
    return math.pi * d * d / 4


def _beam(r, cover):
    """Preserve each face's effective depth even when inner and outer layers differ."""
    width, depth, h = r["width_mm"], r["depth_mm"], r["hoops"]
    _require(width <= depth and (cover, r["fck_MPa"], r["longitudinal_fy_MPa"]) == (25, 45, 550), "Beam identity")
    edge = cover + design.HOOP_ALLOWANCE
    _require(edge + min(0, r["inward_mm"]) - h["hoop_mm"] >= cover, "Beam hoop cover")
    bars = []
    for face, sign in (("top", 1), ("bottom", -1)):
        count, d, layers = r[face]
        n = r[face + "_outer"]
        _require(layers == 1 + int(n < count) and count >= n > 0 and d > 0, "Beam layer count")
        first = edge + r["inward_mm"] + d / 2
        second = first + d + max(25, d) + r[face + "_extra_mm"]
        _require(
            math.isclose(
                depth - (n * first + (count - n) * second) / count, r[face + "_effective_mm"], abs_tol=1.0e-7
            ),
            "Beam centroid",
        )
        half = width / 2 - edge - d / 2
        # Preserve the study's symmetric positions within a layer. These are
        # mechanical fibres, not as-built anchorage coordinates.
        for m, offset in [(n, first), (count - n, second)]:
            for i in range(m):
                y = -half + 2 * half * i / (m - 1) if m > 1 else 0.0
                bars.append((y, sign * (depth / 2 - offset), _area(d)))
    n, d = r["side"]
    for i in range(1, n + 1):
        bars.extend((side * (width / 2 - edge - d / 2), depth * (i / (n + 1) - 0.5), _area(d)) for side in [-1, 1])
    total = sum(r[x][0] * _area(r[x][1]) for x in ("top", "bottom")) + 2 * n * _area(d)
    _require(
        math.isclose(sum(a for _, _, a in bars), total) and len(bars) == len({(x, y) for x, y, a in bars}),
        "Beam steel or repeated fibre",
    )
    _require(abs(sum(y * a for y, z, a in bars)) < 1.0e-6, "Beam lateral centroid")
    return (
        "BEAM",
        width,
        depth,
        r["fck_MPa"],
        bars,
        cover,
        h["hoop_mm"],
        h["spacing_mm"],
        min(r["top"][1], r["bottom"][1]),
        h["legs"],
        2 + n,
    )


def _layouts(path):
    layouts = defaultdict(list)
    for row in _rows(path):
        coords = layouts[row["cage"]]
        _require(int(row["number"]) == len(coords) + 1, "Column slot")
        coords.append([float(row[k]) for k in ("x_mm", "y_mm", "diameter_mm")])
    # The nominal schedule uses only the A and B 36 mm perimeter cages.
    # Other cages in the design catalogue belong to separate sensitivity work.
    for cage, tracks in [("A", (108, 396, 576)), ("B", (108, 396, 486, 576))]:
        full = {sign * t for t in tracks for sign in (-1, 1)}
        expected = {(x, y, 36) for x in full for y in full if max(abs(x), abs(y)) == 576}
        points = layouts[cage]
        _require(len(points) == len(expected) and set(map(tuple, points)) == expected, "Column coordinates")
    return {k: layouts[k] for k in ("A", "B")}


def _column(r, cover):
    size, h = r["size_mm"], r["hoops"]
    _require((size, cover, r["fck_MPa"], r["longitudinal_fy_MPa"]) == (1300, 40, 45, 550), "Column identity")
    coords = r["section_bar_centres_mm"]
    bars = [(x, y, _area(d)) for x, y, d in coords]
    sizes = Counter(d for x, y, d in coords)
    _require(
        (len(bars), sizes[36], sizes[40], max(sizes)) == (r["bars"], r["n36"], r["n40"], r["largest_bar_mm"]),
        "Column bar count",
    )
    steel = sum(a for _, _, a in bars)
    _require(math.isclose(steel, r["steel_mm2"]) and math.isclose(steel / size**2, r["steel_ratio"]), "Column area")
    _require(h["legs"] == r["bars_per_side"], "Column restraint count")
    return (
        "COLUMN",
        size,
        size,
        r["fck_MPa"],
        bars,
        cover,
        h["hoop_mm"],
        h["spacing_mm"],
        min(sizes),
        h["legs"],
        h["legs"],
    )


def _assign_links(beams, envelope):
    links = {(x["beam"], x["zone"]): x for x in envelope}
    _require(
        len(links) == len(envelope) == len(beams) == 1778 and sum(x["upgrade"] == "True" for x in envelope) == 16,
        "Link schedule",
    )
    for r in beams:
        x = links.pop((str(r["beam"]), r["zone"]), None)
        h = r["hoops"]
        _require(
            x
            and x["envelope_ok"] == "True"
            and all(
                math.isclose(float(x[ref]), h[key])
                for ref, key in [
                    ("support_tie_mm", "hoop_mm"),
                    ("support_legs", "legs"),
                    ("support_pitch_mm", "spacing_mm"),
                ]
            ),
            "Original hoops",
        )
        dia, legs, pitch = float(x["tie_mm"]), int(x["legs"]), float(x["pitch_mm"])
        _require(
            (x["upgrade"] == "True") == ((dia, legs, pitch) != (h["hoop_mm"], h["legs"], h["spacing_mm"])),
            "Hoop upgrade mismatch",
        )
        provided = 1000 * legs * _area(dia) / pitch
        _require(
            math.isclose(provided, float(x["provided_mm2_per_m"]))
            and pitch <= float(x["spacing_limit_mm"])
            and provided >= float(x["required_mm2_per_m"])
            and 2 * provided / legs >= float(x["required_outer_mm2_per_m"]),
            "Link steel",
        )
        h.update(
            hoop_mm=dia,
            legs=legs,
            spacing_mm=pitch,
            needed_mm2_per_m=float(x["required_mm2_per_m"]),
            provided_mm2_per_m=provided,
            use=max(float(x[k]) for k in ("total_steel_use", "outer_steel_use")),
            stress_MPa=float(x["max_MPa"]),
        )
        _require(h["use"] <= 1 and h["stress_MPa"] <= h["stress_limit_MPa"], "Link envelope")


def _headers(payload, detail):
    geometry = node_derived_pier_layout(payload, detail["model_sha256"])
    plated = {i for p in geometry["piers"] for i in p["source_shell_indices"]}
    _require(
        len(plated) == 3200
        and plated == {i for i, s in enumerate(payload["shells"]) if s["properties"].get("steel_plate_m") == 0.036},
        "Plate assignment",
    )
    _require({p["id"] for p in geometry["piers"]} == {r["pier"] for r in detail["walls"]}, "Pier coverage")
    by_name = {r["beam"]: r for r in detail["coupling_beams"]}
    _require(
        len(by_name) == len(detail["coupling_beams"]) == 100
        and set(by_name) == {o["id"] for o in geometry["openings"]},
        "Header coverage",
    )
    out = {}
    for o in geometry["openings"]:
        ids = {str(payload["shells"][i]["object"]) for i in o["header_shell_indices"]}
        _require(len(ids) == 1, "Ambiguous header")
        key = ids.pop()
        r = by_name[o["id"]]
        n, d = r["diagonal_bars"]
        alpha = r["diagonal_angle_deg"]
        # [REF NBC105-2025 Annex A Eq. 5.5.2(b), printed p. 79]
        _require(
            key not in out
            and r["fck_MPa"] == 45
            and 0 < alpha < 90
            and n > 0
            and d > 0
            and math.isclose(n * _area(d), r["diagonal_provided_mm2"])
            and math.isclose(1.74 * n * _area(d) * 0.550 * math.sin(math.radians(alpha)), r["design_strength_kN"]),
            "Header identity or strength",
        )
        out[key] = r
    return out


def _validate_frames(payload, beams, columns):
    hits = []
    for kind, rows in [("BEAM", beams), ("COLUMN", columns)]:
        for r in rows:
            if kind == "COLUMN":
                _column(r, 40.0)
                ids = [r["segment"]]
            else:
                _beam(r, 25.0)
                ids = r["segments"]
            for i in ids:
                hits.append(i)
                f = payload["frames"][i]
                xyz = payload["nodes"][str(f["nodes"][0])]
                _require(
                    f["category"] == kind
                    and str(f["object"]) == str(r[kind.lower()])
                    and math.isclose(xyz[2], r["z_m"], abs_tol=1.0e-7),
                    "Frame mismatch",
                )
                if kind == "BEAM":
                    _require(
                        (round(f["physical_width_m"] * 1000), round(f["physical_depth_m"] * 1000))
                        == (r["width_mm"], r["depth_mm"]),
                        "Assigned section",
                    )
                else:
                    _require(math.dist(xyz[:2], [r["x_m"], r["y_m"]]) < 1.0e-7, "Column position")
    _require(
        len(set(hits)) == len(hits) == 3750
        and set(hits) == {i for i, r in enumerate(payload["frames"]) if r["category"] in ("BEAM", "COLUMN")},
        "Frame coverage",
    )


def _braces(case, hosts, rows):
    frames = case.payload["frames"]
    live = {i for i, f in enumerate(frames) if f["category"] == "BRACE" and str(f["object"]) not in hosts}
    _require(len(live) == len(rows) and live == {int(r["segment"]) for r in rows}, "CHS inventory")
    result = []
    for r in rows:
        i = int(r["segment"])
        f = frames[i]
        _require(
            r["model_sha256"] == case.model_sha256
            and r["layout"] == case.root.name
            and str(f["object"]) == r["brace"]
            and f["properties"]["section"] == r["section"] == "406.4*20 CHS"
            and math.isclose(f["length"], float(r["length_m"]))
            and math.isclose(1e6 * f["properties"]["A"], float(r["gross_area_mm2"])),
            "CHS map",
        )
        fields = {
            "layout",
            "model_sha256",
            "brace",
            "section",
            "brace_layout",
            "reason",
            "tension_case",
            "compression_case",
            "tension_cut",
            "compression_cut",
        }
        parsed = {k: v if k in fields else int(v) if k in ("segment", "floor") else float(v) for k, v in r.items()}
        _require(
            math.isclose(
                max(
                    parsed["compression_kN"] / parsed["workpoint_buckling_kN"],
                    parsed["tension_kN"] / parsed["yield_kN"],
                ),
                parsed["use"],
            ),
            "CHS resistance",
        )
        result.append(parsed)
    return result


def build_design(case, study_dir):
    """Return a JSON-safe current design without launching any solver.
    [REF docs/source/components/nonlinear_time_history/depth650_sections.py.md]
    """
    study = Path(study_dir)
    name = case.root.name
    cfg = _json(case.config_path)
    scope = cfg.get("member_scope", {})
    _require(
        name in _LAYOUTS
        and scope.get("study") == _STUDY
        and scope.get("layout") == name
        and scope.get("hardware_mass") is False
        and "connection_weights" not in cfg,
        "Model scope",
    )
    _require(not common_sections.case_differences(case.root), "Saved sections")      # an archive since 31 December 2026, readable but not for new runs
    hosts = set(map(str, trial_hosts(case.root, case.model_sha256, case.config_sha256, cfg)))
    frame = study / "Frame" / _SELECTION
    members = study / "MemberChecks"
    refs = members / name / "Sources.csv"
    files = [study / "ResearchBasis.json", members / "Common.json", members / "Summary.csv", refs]
    files.extend(
        frame / x
        for x in (
            "Recheck.json",
            "Sources.csv",
            "ColumnCoordinates.csv",
            "ColumnConfinement.csv",
            "BeamLinks.csv",
            "EnvelopeLinks.csv",
        )
    )
    br = members / name / "Braces.csv"
    if br.is_file():
        files.append(br)

    def hashes():
        return {p.relative_to(study).as_posix(): sha256_file(p) for p in files}

    before = hashes()
    choice = _json(study / "ResearchBasis.json")
    _require(
        choice["study"] == _STUDY
        and choice["selection"] == _SELECTION
        and choice["adjacent_RC_factor"] == 1.0
        and choice["nominal_inverted_V_imbalance"] is True
        and choice["frame_strength_screen"] == "PASS"
        and choice["design_approved"] is False,
        "Research basis",
    )
    for path, key in [
        (frame / "Recheck.json", "section_schedule_sha256"),
        (frame / "EnvelopeLinks.csv", "links_sha256"),
        (members / "Common.json", "member_schedule_sha256"),
    ]:
        _require(before[path.relative_to(study).as_posix()] == choice[key], f"Stale {path.name}")
    expected = {k: (study / "Done" / k).read_text().strip() for k in _LAYOUTS}
    sources = _rows(frame / "Sources.csv")
    _require(
        len(sources) == 7 and {r["layout"]: r["model_sha256"] for r in sources} == expected == choice["model_hashes"],
        "Frame study identities",
    )
    for s in sources:
        layout = s["layout"]
        _require(
            s["config_sha256"] == sha256_file(study / "Cases" / layout / "OpenSees_Complete_Model_Config_V118.json"),
            "Config hash",
        )
        if layout == name:
            _require(
                s["model_sha256"] == case.model_sha256 == sha256_file(case.model_path)
                and s["config_sha256"] == case.config_sha256 == sha256_file(case.config_path)
                and int(s["omitted_damper_hosts"]) == len(hosts),
                "Active case identity",
            )
    (summary,) = [r for r in _rows(members / "Summary.csv") if r["layout"] == name]
    _require(
        summary["model_sha256"] == case.model_sha256
        and summary["sources_sha256"] == sha256_file(refs)
        and summary["Braces_sha256"] == (sha256_file(br) if br.is_file() else ""),
        "Member source mismatch",
    )
    receipts = _rows(refs)
    combinations = [r["case"] for r in receipts]
    _require(
        len(set(combinations)) == len(receipts) == 49
        and all(r["model_sha256"] == case.model_sha256 and r["config_sha256"] == case.config_sha256 for r in receipts),
        "Combination provenance",
    )
    braces = _braces(case, hosts, _rows(br) if br.is_file() else [])
    beams, columns, joints = _json(frame / "Recheck.json")
    _require(len({r["beam"] for r in beams}) == 750 and len(columns) == 450 and len(joints) == 900, "Frame inventory")
    _assign_links(beams, _rows(frame / "EnvelopeLinks.csv"))
    points = _layouts(frame / "ColumnCoordinates.csv")
    ties = _rows(frame / "ColumnConfinement.csv")
    for r, t in zip(columns, ties, strict=True):
        h = r["hoops"]
        _require(
            (r["column"], r["cage"], h["hoop_mm"], h["legs"], h["spacing_mm"])
            == (t["column"], t["cage"], float(t["hoop_dia_mm"]), int(t["legs"]), float(t["pitch_throughout_mm"]))
            and t["printed_minima"] == "True",
            "Column confinement",
        )
        r["section_bar_centres_mm"] = points[r["cage"]]
    _validate_frames(case.payload, beams, columns)
    wall = _json(members / "Common.json")
    _require(
        wall["model_hashes"] == expected and wall["approved"] is False and wall["steel_fy_MPa"] == 550, "Wall schedule"
    )
    check_schedule(wall["walls"])
    detail = dict(
        wall,
        model_sha256=case.model_sha256,
        config_sha256=case.config_sha256,
        beams=beams,
        columns=columns,
        joints=joints,
        braces=braces,
        cover_mm=dict(design.COVER),
        approved=False,
        combinations=combinations,
        scope=f"{_STUDY} {_SELECTION}. Numerical research only. No connection or physical qualification.",
        mapped_from=before,
        bar_geometry="Symmetric within each beam layer. Actual column coordinates. Anchorage remains open.",
    )
    _headers(case.payload, detail)
    detail["summary"] = design.summarize(detail)
    _require(all(detail["summary"][k] == v for k, v in wall["summary"].items()), "Wall summary changed")
    _require(all(v["not_satisfied"] == 0 for v in detail["summary"].values()), "Unresolved member screen")
    _require(before == hashes(), "Schedule changed during assembly")
    return detail


@contextmanager
def exact_sections(case, detail):
    """Install confined section providers only for this solver process and restore on error.

    [REF docs/source/components/nonlinear_time_history/depth650_sections.py.md]
    """
    _require(
        detail.get("model_sha256") == case.model_sha256
        and detail.get("config_sha256") == case.config_sha256
        and detail.get("steel_fy_MPa") == 550
        and detail.get("approved") is False,
        "Wrong detail identity",
    )
    # These hooks and the legacy single-angle environment input are process-global.
    # Use one worker per case, fail closed on accidental nesting.
    if not _LOCK.acquire(blocking=False):
        raise RuntimeError("Depth650_4000 sections already active in this process")
    old = (dr.beam_section, dr.column_section, design.FY, lintel.lintel_beam_hinge_plan)
    env = {k: os.environ.get(k) for k in ("OPENSEES_LINTEL_ALPHA_DEG", "OPENSEES_LINTEL_FY_MPA")}
    try:
        diagonal = _headers(case.payload, detail)

        def by_header(data, basis, with_demand=True, **options):
            if not with_demand:
                return old[3](data, basis, with_demand=False, **options)
            # Select the result by header object, never by the largest strength.
            out = {}
            for angle in sorted({r["diagonal_angle_deg"] for r in diagonal.values()}):
                os.environ["OPENSEES_LINTEL_ALPHA_DEG"] = str(angle)
                group = old[3](data, basis, with_demand=True, **options)
                _require(group.keys() == diagonal.keys(), "Mismatched header set")
                for key, row in group.items():
                    assigned = diagonal[key]
                    if assigned["diagonal_angle_deg"] != angle:
                        continue
                    vn = 2 * assigned["diagonal_provided_mm2"] * 0.550 * math.sin(math.radians(angle))
                    _require(
                        row["fy_mpa"] == 550 and row["alpha_deg"] == angle and math.isclose(row["vn_kN"], vn),
                        "Hinge strength mismatch",
                    )
                    out[key] = row
            _require(set(out) == set(diagonal), "Hinge inventory")
            return {key: out[key] for key in group}

        os.environ["OPENSEES_LINTEL_FY_MPA"] = "550"
        dr.beam_section, dr.column_section, design.FY, lintel.lintel_beam_hinge_plan = _beam, _column, 550.0, by_header
        yield
    finally:
        dr.beam_section, dr.column_section, design.FY, lintel.lintel_beam_hinge_plan = old
        for key, val in env.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val
        _LOCK.release()
