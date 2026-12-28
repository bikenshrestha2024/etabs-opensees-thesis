"""Independent geometry checks on P28 coordination details."""

import numpy as np
import pytest

from components.ui import p28_joint_ifc as j
from components.ui import r90_revit as rev


def sample():
    a, b = np.array([0.0, 0.0, 0.0]), np.array([3.0, 0.0, 3.8])
    return rev.Part(
        "BRACE",
        "F1",
        1,
        "sample",
        rev.brace_bodies(a, b, np.array([0.0, 1.0, 0.0]), False),
    )


def test_equal_area_plates_and_face_locations():
    leg = sample()
    for variant, count in (("R90", 4), ("R84", 4), ("Twin45", 8)):
        member = j.profile(leg, variant)
        assert len(member.bodies) == count + 4
        assert sum(
            w * h * 1e6 for w, h, _ in (s.size for s in member.bodies)
        ) == pytest.approx(26416)
        assert np.mean([b.centre for b in member.bodies], axis=0) == pytest.approx(
            [1.5, 0.0, 1.9]
        )
    positions = [s.centre[1] * 1000 for s in member.bodies[4:]]
    assert sorted(positions) == pytest.approx(
        [-197.5, -197.5, -80, -80, 80, 80, 197.5, 197.5]
    )
    with pytest.raises(ValueError):
        j.profile(rev.Part("FVD", "F2", 1, "axis", ()), "R84")


def test_envelope_trims_include_width_and_return_end_zone():
    support = rev.box([0, 0, 1.9], [1.1, 1.1, 3.8])
    beam = rev.box([1.5, 0, 3.3], [3.0, 0.48, 1.0])
    assembly = j.profile(sample(), "R90")
    boxes = np.array([j.old.bounds_mm(s) for s in (support, beam)])
    pair = j.cuts(assembly, boxes)
    assert pair[0] > (550 + 25) * 4.84148 / 3
    assert pair[1] > (1000 + 25) * 4.84148 / 3.8
    pieces = j.split(assembly, pair)
    assert sum(x.bodies[0].size[-1] for x in pieces[:3]) == pytest.approx(
        np.sqrt(3**2 + 3.8**2) - sum(pair) / 1000
    )
    assert pieces[-1].bodies[0].size[-1] == pytest.approx(pieces[1].bodies[0].size[-1])
    assert all(
        not j.old.hit_solid(box, s)
        for box in boxes
        for part in pieces
        for s in part.bodies
    )


def test_reject_midspan_obstruction_and_overlapping_zones():
    leg = j.profile(sample(), "Twin45")
    box = rev.box([1.5, 0, 1.9], [1.0, 1.0, 1.0])
    with pytest.raises(ValueError):
        j.cuts(leg, np.array([j.old.bounds_mm(box)]))
    with pytest.raises(ValueError):
        j.split(leg, [2400, 2400])


def test_cheeks_are_distinct_from_tube_and_ribs():
    for key in j.DETAILS:
        leg = j.profile(sample(), key)
        cuts = (1300, 1550)
        parts = j.split(leg, cuts)
        pair = j.cheeks(leg, cuts, 600)
        assert not list(j.pairs(parts + pair))
        assert len(pair) == 2 and all(len(p.bodies) == 2 for p in pair)
        assert np.array(pair[0].bodies[0].size) == pytest.approx([0.045, 0.4, 0.75])
        assert j.contact(pair[0].bodies[0], pair[0].bodies[0])
        with pytest.raises(ValueError):
            j.cheeks(leg, cuts, 650)


def test_swept_interval_agrees_with_single_box_check():
    leg = j.profile(sample(), "Twin45")
    box = j.old.bounds_mm(rev.box([1.0, 0.0, 1.45], [0.45, 0.52, 0.45]))
    _, lo, hi = j.intervals(leg, np.array([box]))
    ranges = [j.old.contact_range(s, [box]) for s in leg.bodies]
    assert np.array([lo, hi]).T == pytest.approx(
        np.array([r for r in ranges if r[0] != ""]), abs=0.001
    )


def test_ifc_ids_and_counts(tmp_path):
    from types import SimpleNamespace

    leg = j.profile(sample(), "R84")
    parts = j.split(leg, (1000, 1000))
    records = []
    c = SimpleNamespace(
        root=tmp_path / "M1", model_sha256="model", config_sha256="config"
    )
    j.write(tmp_path, "M1_R84", parts, records, c, "R84", "Brace")
    assert records[0]["solids"] == 16 and records[0]["products"] == 4
    assert (tmp_path / "M1_R84.ifc").read_text().count("=IFCPLATE(") == 1


def test_adjusted_lap_removes_intrusion_without_rewriting_axis():
    column = rev.box([0, 0, 1.9], [1.1, 1.1, 3.8])
    beam = rev.box([1.5, 0, 3.3], [3.0, 0.48, 1.0])
    fixtures = np.array([j.old.bounds_mm(s) for s in (column, beam)])
    for variant in j.DETAILS:
        _, _, row, face = j.inspect(
            sample(), variant, fixtures, [("COLUMN", "C1"), ("BEAM", "B1")], "M1"
        )
        assert row["face_contacts"] == 0
        assert 0 < row["face_shs_mm"] < row["shs_mm"] < row["original_length_mm"]
        assert row["J_150_max_overlap_mm"] > 0
        assert not list(j.pairs(face))
        assert all(
            not j.old.hit_solid(box, s)
            for box in fixtures
            for p in face
            for s in p.bodies
        )
