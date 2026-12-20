import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import stress_review as review


def test_missing_evidence_has_no_phantom_links(tmp_path):
    assert review.link(tmp_path, "Report.json", "details") == "details"
    assert "Missing" in review.cell(tmp_path, "Core/06_XY", Mock())[0]


def test_invalid_status_and_html_are_not_displayed_as_success(tmp_path):
    (tmp_path / "Report.json").write_text('{"status":"FAILED","failure":"<script>"}')
    html, done = review.cell(tmp_path, ".", Mock())
    assert not done and "FAILED" in html and "<script>" not in html


def test_missing_or_changed_sample_cannot_pass(tmp_path):
    (tmp_path / "Wall_Scan.csv").write_text(
        "time_s,wall_panels,wall_nodes,vectors,passed,max_strain_change,max_stress_change_kPa,changed_vectors\n"
        "0,100,132,2800,True,0,0,0\n"
    )
    header = "time_s,openings,elements,nodes,balanced,events,changed,max_force_change_kN,max_moment_change_kNm,max_slip_change_m,max_rotation_change_rad,max_displacement_change\n"
    beam = tmp_path / "Coupling_Scan.csv"
    beam.write_text(header + "0,2,18,20,True,[],0,0,0,0,0,0\n")
    assert review.checked_scans(tmp_path, [0], False) == (0, 0, 0)
    with pytest.raises(ValueError):
        review.checked_scans(tmp_path, [0, 0.005], False)
    beam.write_text(header + "0,2,18,20,True,[],0,0.1,0,0,0,0\n")
    with pytest.raises(ValueError, match="0.1 kN"):
        review.checked_scans(tmp_path, [0], False)


@pytest.mark.skipif(not os.getenv("M6_SEQUENCE_RESULTS"), reason="Private evidence")
def test_private_evidence():
    root = Path(os.environ["M6_SEQUENCE_RESULTS"])
    page = review.render(root)
    assert page.count("16/16") == 3 and "Review needed" not in page
    assert "1.7918" in page and "-55.633" in page
    assert "713.52" in page and "-2.29" in page
    assert "Core/06_XY/Scan_Nodes.csv" in page
