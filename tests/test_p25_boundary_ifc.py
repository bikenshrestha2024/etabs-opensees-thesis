"""Regressions for the isolated P25 boundary coordination layer."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from components.ui import p25_boundary_ifc as b
from components.ui import r90_revit as rev


def test_r90_uses_four_external_midface_ribs_once_per_leg():
    a, end_pt = np.array([3.0, 0.0, 45.6]), np.array([6.0, 0.0, 49.4])
    axis = (end_pt - a) / np.linalg.norm(end_pt - a)
    u = np.array([0.0, 1.0, 0.0])
    frame = {
        "brace_layout": "Inverted V",
        "basis": [axis, u, np.cross(axis, u)],
        "properties": {
            "A": 0.026416,
            "Iy": 0.0005220590453333335,
            "Iz": 0.0005220590453333335,
            "J": 0.000596155264,
            "ribs_m": [0.09, 0.014],
        },
    }
    brace = rev.Part("BRACE", "F1", 13, "R90", rev.brace_bodies(a, end_pt, u, False))
    start, end, labels, props = b.diagonal_geometry(brace, frame)
    assert start == pytest.approx(a * 1000)
    assert end == pytest.approx(end_pt * 1000)
    assert len(set(labels)) == 8
    assert {tag for tag in labels if tag.startswith("Rib")} == {
        "Rib +V",
        "Rib -V",
        "Rib +U",
        "Rib -U",
    }
    assert props == pytest.approx((26416, 522059045.3333, 522059045.3333, 596155264))
    duplicate = replace(brace, bodies=brace.bodies[:-1] + (brace.bodies[2],))
    with pytest.raises(ValueError, match="position"):
        b.diagonal_geometry(duplicate, frame)
    device = rev.Part("FVD", "F2", 13, "AXIS", rev.brace_bodies(a, end_pt, u, True))
    with pytest.raises(ValueError, match="Damper"):
        b.diagonal_geometry(device, frame)
    assert b.diagonal_geometry(device, {"properties": {}})[2] == ["AXIS"]
    with pytest.raises(ValueError, match="properties"):
        b.diagonal_geometry(
            brace, dict(frame, properties=dict(frame["properties"], A=0.021376))
        )


def test_angled_bar_uses_finite_segment_not_just_bounds():
    bars = [
        {"a": (0, 0, 0), "b": (100, 0, 100), "diameter": 10},
        {"a": (0, 0, 100), "b": (100, 0, 0), "diameter": 10},
        {"a": (0, 0, 100), "b": (20, 0, 80), "diameter": 10},
    ]
    gaps = b.bar_gaps([40, -5, 54, 46, 5, 65], bars)
    assert gaps[0] == pytest.approx(8 / np.sqrt(2) - 5)
    assert gaps[1] == pytest.approx(-5)
    assert gaps[2] == pytest.approx(20)
    with pytest.raises(ValueError):
        b.bar_gaps(
            [0, 0, 0, 1, 1, 1], [{"a": (1, 0, 0), "b": (1, 0, 0), "diameter": 20}]
        )


def test_conditional_cuts_only_change_affected_steel_end(tmp_path):
    start, end = np.array([6.0, 6.0, 45.6]), np.array([3.0, 6.0, 49.4])
    part = rev.Part(
        "BRACE",
        "F1",
        13,
        "R90",
        rev.brace_bodies(start, end, np.array([0.0, -1.0, 0.0]), False),
    )
    clipped = b.cut_leg(part, 850, 0)
    for original, changed in zip(part.bodies, clipped.bodies, strict=True):
        assert changed.size[-1] == pytest.approx(original.size[-1] - 0.85)
        assert np.array(changed.centre) + np.array(changed.along) * changed.size[
            -1
        ] / 2 == pytest.approx(
            np.array(original.centre) + np.array(original.along) * original.size[-1] / 2
        )
    with pytest.raises(ValueError):
        b.cut_leg(replace(part, kind="FVD"), 850, 0)
    with pytest.raises(ValueError):
        b.cut_leg(part, 5000, 0)
    steel = b.steel_parts(
        [
            {
                "kind": "VBE",
                "tag": "Box",
                "level": 13,
                "boxes": [(5775, 5775, 45600, 5815, 6225, 49400)],
            }
        ]
    )
    assert len(list(b.contacts(steel, [part]))) == 1
    assert not list(b.contacts(steel, [clipped]))
    legs = [
        {
            "tag": "F1",
            "kind": "BRACE",
            "xi_mm": 6000,
            "yi_mm": 6000,
            "zi_mm": 45600,
            "xj_mm": 3000,
            "yj_mm": 6000,
            "zj_mm": 49400,
        }
    ]
    pieces = [
        {
            "tag": "F1",
            "component": "Rib +V",
            "first_mm": 0,
            "last_mm": 698.778,
            "web_first_mm": "",
            "web_last_mm": "",
        }
    ]
    result = b.end_trial(tmp_path, "M1", [part], steel, legs, pieces)
    assert result["trial_cuts"] == 1
    assert legs[0]["rib_i_mm"] == 698.778
    assert legs[0]["trial_i_mm"] == 850
    assert legs[0]["trial_j_mm"] == 0
    assert (tmp_path / "R90_EndTrial_M1_P25.ifc").exists()


def test_box_extent_and_oriented_brace():
    assert b.overlaps((0, 0, 0, 10, 10, 10), (0, 0, 10, 10, 10, 20)) is False
    assert b.overlaps((0, 0, 0, 10, 10, 10), (0, 0, 9.9, 10, 10, 20)) is True
    diagonal = rev.Solid(
        (0.5, 0.5, 0.5), (0.05, 0.05, 1.4), (0.6, 0, 0.8), (0.8, 0, -0.6)
    )
    assert b.hit_solid([490, 490, 490, 510, 510, 510], diagonal)
    assert not b.hit_solid([90, 490, 990, 110, 510, 1010], diagonal)
    # Along-axis projection of the inner 20 mm cube is ±(0.6+0.8) × 10 mm.
    assert b.contact_range(diagonal, [[490, 490, 490, 510, 510, 510]]) == (686, 714)
    assert b.contact_range(diagonal, [[90, 490, 990, 110, 510, 1010]]) == ("", "")
    # A long horizontal slab cuts a 50 mm wide leg inclined at 0.8 rise.
    assert b.contact_range(diagonal, [[0, 0, 490, 1000, 1000, 510]]) == (668.75, 731.25)


def test_boundary_ifc_tag_level_and_clear_opening():
    steel = [
        {"tag": "V1", "kind": "VBE", "level": 1, "boxes": [(0, 0, 0, 300, 300, 3800)]},
        {"tag": "W1", "kind": "WEB", "level": 1, "boxes": [(300, 0, 0, 400, 25, 3800)]},
    ]
    parts = b.steel_parts(steel)
    assert len(parts) == 2
    assert not b.overlaps(steel[0]["boxes"][0], steel[1]["boxes"][0])
    assert b.bounds_mm(parts[0].bodies[0]) == pytest.approx([0, 0, 0, 300, 300, 3800])
    with pytest.raises(ValueError):
        b.steel_parts([steel[0], steel[0]])
    with pytest.raises(ValueError):
        b.steel_parts([dict(steel[0], boxes=[(0, 0, 0, 300, 300, 0)])])
    opening = rev.Part(
        "COUPLING", "CB", 1, "header", (rev.box((1.0, 0.15, 3.05), (2, 0.6, 1.5)),)
    )
    assert b.overlaps(b.opening_box(opening), steel[0]["boxes"][0])
    assert not b.overlaps(b.opening_box(opening), b.bounds_mm(opening.bodies[0]))


def test_steel_strips_and_conditional_closure_do_not_overlap(tmp_path):
    from components.model import p25_boundary as model

    steel = b.steel_parts(model.members())
    assert len(steel) == 2217
    assert len(list(b.contacts(steel, steel, self_check=True))) == 0
    hosts = []
    for level in range(1, 26):
        z = 3.8 * (level - 0.5)
        for y in (6, 12):
            for x, width in ((7, 2), (12, 4), (17, 2)):
                wall = rev.box((x, y, z), (width, 0.6, 3.8))
                hosts.append(
                    rev.Part("WALL", f"W{level}-{x}-{y}", level, "600", (wall,))
                )
            for x in (9, 15):
                beam = rev.box((x, y, z + 1.15), (2, 0.6, 1.5))
                hosts.append(
                    rev.Part(
                        "COUPLING", f"C{level}-{x}-{y}", level, "600x1500", (beam,)
                    )
                )
        for x in (6, 12, 18):
            wall = rev.box((x, 9, z), (0.6, 6, 3.8))
            hosts.append(rev.Part("WALL", f"W{level}-{x}-9", level, "600", (wall,)))
    summary = b.closure_review(tmp_path, hosts, steel)
    assert summary["wall_union_m3"] == pytest.approx(1869.6)
    assert summary["closure_gross_m3"] == pytest.approx(34.2)
    assert summary["closure_net_m3"] == pytest.approx(27.973904)
    assert len(list(b.outside_host(steel, hosts))) == 100
    assert not list(b.opening_hits(steel, [p for p in hosts if p.kind == "COUPLING"]))
    prior = rev.roof_paths(hosts, bridge=True)
    clashes = b.bar_contacts(steel, prior)
    assert sum(row["status"] == "CONTACT" for row in clashes) == 192
