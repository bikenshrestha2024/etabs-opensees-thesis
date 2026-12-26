"""Regression checks for the R84 to CHS comparison. [REF docs/validation/CHS457.md]"""

import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import chs457 as trial
from components.nbc105 import chs457_forces as ff
from components.nbc105 import chs457_modes as modes
from components.nbc105 import chs457_report as report
from components.nbc105 import chs457_walls as walls
from components.nbc105.p28_linear import save, sha256_file


def test_two_controls_have_no_steel():
    assert [k for k, v in trial.LEGS.items() if not v] == ["M0", "M2"]
    assert list(ff.DEVICES.values()) == [0, 0, 20, 0, 20, 0, 40]
    area, i = trial.round_section(*trial.SIZE)
    assert math.isclose(area, 26222.1120433e-6)
    assert math.isclose(i, 0.000630439638546)
    assert area < 0.026416


def test_extrema():
    assert ff.extrema(np.array([-4.0, 6.0]), np.array([3.0, 2.0])) == (7, 8)
    assert ff.extrema(np.array([-2.0, -1.0]), np.zeros(2)) == (2, 0)
    with pytest.raises(ValueError):
        ff.extrema(np.zeros(1), np.array([-1.0]))


def test_both_coupling_faces():
    sections = SimpleNamespace(
        cuts=[{"member": n} for n in range(100)],
        line_faces=[(n, 0, [(2 * n, 0), (2 * n + 1, 1)]) for n in range(100)],
    )
    _, ids, s = ff._faces(sections, {k: k * 12 for k in range(200)})
    assert ids[0].tolist() == [[0, 2, 1, 3, 4, 5], [18, 20, 19, 21, 22, 23]]
    assert s[0].tolist() == [[-1, 1, 1, 1, 1, 1], [1, -1, -1, -1, -1, -1]]
    sections.line_faces.pop()
    with pytest.raises(ValueError):
        ff._faces(sections, {k: k * 12 for k in range(200)})


def test_signed_cuts_before_cqc(monkeypatch):
    from scipy.sparse import csr_matrix

    mesh = SimpleNamespace(plates={1: 2}, elements={})
    obj = SimpleNamespace(
        native_mesh=mesh,
        tags=[1],
        links=[3],
        map=csr_matrix(([1.0, 1.0], ([0, 0], [0, 24])), shape=(1, 54)),
    )
    monkeypatch.setattr(walls, "_offsets", lambda *args: {1: 0, 2: 24, 3: 48})
    raw = np.zeros((2, 78))
    raw[:, [0, 24, 48]] = [[12, -10, -2], [3, 3, -1]]
    assert modes.project(obj, [], [], raw).tolist() == [[12, -10, -2, 0], [3, 3, -1, 5]]


def test_trial_view_rejects_cross_layout_or_modified_data(tmp_path):
    base = tmp_path / "CHS457"
    out = base / "REPORTS/ALL_LAYOUTS/CHS457"
    rev = out.parent / "Revit"
    rev.mkdir(parents=True)
    r = {
        "layout": "M6",
        "model": "trial",
        "config": "D",
        "reference": "ref",
        "source_config": "A",
    }
    save(out / "Forces/Layouts.csv", [r])
    for p in [rev, out]:
        (p / "index.html").write_text("page")
    (rev / "Revit.json").write_text(
        json.dumps({"files": {"index.html": sha256_file(rev / "index.html")}})
    )
    lock = {
        "files": {
            k: sha256_file(out / k) for k in ["index.html", "Forces/Layouts.csv"]
        },
        "revit": sha256_file(rev / "Revit.json"),
    }
    (out / "Receipt.json").write_text(json.dumps(lock))
    case = SimpleNamespace(root=base / "M6", model_sha256="trial", config_sha256="D")
    assert report.page(case) == out / "index.html"
    case.root = tmp_path / "Common480_SHS350x16_R84x15_P28" / "M6"
    with pytest.raises(ValueError):
        report.page(case)
    case.model_sha256 = "ref"
    case.config_sha256 = "A"
    assert report.page(case) == out / "index.html"
    (out / "index.html").write_text("altered")
    with pytest.raises(ValueError):
        report.page(case)


def test_web_comparison_does_not_relax_the_published_design_check():
    # [REF VIVA/14D_SYSTEM_EVIDENCE.md] L175 Fig. 12 is a full web comparison.
    folder = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Modes"
    keys = set()
    with (folder / "WallChecks.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["layout"], row["pier"], row["action"]
            assert key not in keys
            keys.add(key)
            gross = float(row["gross_MPa"])
            assert math.isclose(float(row["web_average_MPa"]), 0.8 * gross)
            assert math.isclose(
                float(row["gross_index"]), gross / float(row["saved_limit_MPa"])
            )
            assert math.isclose(
                float(row["IS_fixed_reference"]),
                gross / float(row["IS_saved_limit_MPa"]),
            )
    assert {k[0] for k in keys} == set(trial.LEGS)
    assert len(keys) == 7 * 225 * 7


def test_paper_ledger_and_report_citations_agree():
    # [REF LITERATURE/CHS457_EVIDENCE.csv] No local PDF dependency.
    from components.validation import report_sources as refs

    repo = Path(__file__).resolve().parents[1]
    with (repo / "LITERATURE/CHS457_EVIDENCE.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        papers = list(csv.DictReader(stream))
    assert (
        len(papers)
        == len({p["ID"] for p in papers})
        == len({p["SHA256"] for p in papers})
        == 26
    )
    assert sum(int(p["Pages"]) for p in papers) == 511
    dois = [p["DOI"] for p in papers if p["DOI"]]
    assert len(set(dois)) == 24
    assert (repo / "VIVA/14_DOIs.txt").read_text(encoding="utf-8").splitlines() == dois
    for p in papers:
        citation = refs.paper(p["ID"])
        assert (citation.title, citation.link, citation.where) == (
            p["Title"],
            p["URL"],
            p["Locator"],
        )
        assert p["Limit"] and (repo / p["Chapter"]).is_file()
        assert p["DOI"] or "wcee/article/" in p["URL"]
