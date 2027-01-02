"""Form 46 saved window audit. [REF docs/source/tests/test_acceptance46.py.md]"""
from collections import Counter

import pytest

from components.ui import acceptance46 as ac


@pytest.fixture(scope="module")
def tables():
    return ac.tables()


def test_edition_and_missing_gates(tables):
    decision = [x for x in tables["Decision"] if x["Decision"] == "Open"]
    assert Counter(x["Bars"] for x in decision) == {"earlier":19,"latest":22}
    assert Counter(x["Schedule"] for x in decision)=={"Original · four legs":7,"Earlier · six legs":12,"Latest · line bars":22}
    assert len(tables["Original beam zones"])==7*84
    assert all(x["Full records"]=="Open" for x in decision)
    assert max(x["Project D/C"] for x in decision) == pytest.approx(.87665)
    assert sum(x["Cover D/C"]>1 for x in decision)==3
    assert Counter(x["Arithmetic"] for x in tables["Action checks"])=={"Matches":759,"Summary only":231}
    assert sum(x["Steps"]+1 for x in tables["Motion and model"])==103760
    assert all(x["Supports"]==32 and x["Paired commands and hashes"] and x["Confined assignment"]
               and not x["Directional T1 verified"] for x in tables["Motion and model"])
    assert len(tables["Modal and damping"])==82
    assert max(x["Step D/C"] for x in tables["Modal and damping"])==pytest.approx(.5)
    assert Counter(x["Peak before cutoff"] for x in tables["Concrete laws"])=={True:8957,None:82}
    assert all(x["Closure D/C"]<1 for x in tables["Energy"])
    assert max(x["Force D/C"] for x in tables["FVD demands"])==pytest.approx(.876648,abs=1e-6)
    assert max(x["Tension (kN)"] for x in tables["Brace demands"])==pytest.approx(8570.63144)


def test_wall_transfer_is_conditional(tables):
    r = tables["Wall and plate"]
    assert len(r)==9225
    assert sum(x["RC ratio"]>1 for x in r)==1001
    assert sum(x["Plate ratio"]>1 for x in r)==23
    assert {x["Installed (mm)"] for x in r}=={55,36}
    assert max(x["Pier shear D/C"] for x in tables["Decision"])==.85349
    assert max(x["Plate strain D/C"] for x in tables["Decision"])==.40705
    assert sum((x["Ratio"] or 0)>1 for x in tables["References"])==222
    assert all(x["Decided by"] for x in tables["References"] if (x["Ratio"] or 0)>1)


def test_opening_study(tables):
    h=tables["Opening review"]
    assert len(tables["Coupling actions"])==4100
    assert len(h)==100 and all(x["Windows"]==41 and x["Outer reach (mm)"]<=1920 for x in h)
    assert sum(x["Along bar (mm)"]>1920 for x in h)==28
    assert max(x["Hinge rotation D/C"] for x in tables["Decision"])==.40648
    assert max(x["Ratio"] for x in h)==pytest.approx(1.3117765)
    assert all(x["Depth (mm)"]==1500 for x in tables["Coupling detailing"])


def test_refuses_changed_sources_and_ignores_order(tmp_path):
    raw=ac.sizes.read(ac.sizes.FOLDER)
    raw["Checks"].reverse()
    saved,_,_=ac._snapshot(raw)
    next(x for x in raw["Checks"] if x["run"] in saved)["use"]="99"
    with pytest.raises(ValueError,match="Published checks"):
        ac._snapshot(raw)
    (tmp_path/"Manifest.json").write_bytes((ac.STORE/"Manifest.json").read_bytes())
    (tmp_path/"Saved.json.gz").write_bytes(b"changed")
    with pytest.raises(ValueError,match="Changed 46"):
        ac._snapshot(raw,tmp_path)


def test_indexed_reports():
    for ext in ("xlsx","docx"):
        assert ac.report(ext).is_file()
    with pytest.raises(ValueError):
        ac.report("exe")
