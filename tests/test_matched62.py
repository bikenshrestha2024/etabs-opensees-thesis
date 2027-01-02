"""Read-only checks on the publication tables. [REF docs/source/tests/test_matched62.py.md]"""
import math
import pytest

from components.nonlinear_time_history import layout_effects as effects
from components.ui import matched62 as audit


@pytest.fixture(scope="module")
def report():
    return audit.compare()


def test_change_and_coverage():
    assert audit.change(0, 1) is None
    assert audit.change(10, 8) == pytest.approx(-20)
    for value in (float("nan"), float("inf"), -2):
        with pytest.raises(ValueError):
            audit.change(0, value)
    with pytest.raises(ValueError):
        audit._unique([dict(id=1)]*2, ("id",))


def test_scope_checks_part_clock_axes_and_reinforcement():
    row = dict(run="a", layout="M0", direction="YX", part="1", event="H", start_s="1", length_s="2", bars="new")
    plan = dict(row, bars="latest", record_X="B", record_Y="A", scale="1.33", order="7", setup_sha256="1"*64)
    key = audit.match_key(row,plan)
    for k,v in dict(scale="1.3", record_X="C", setup_sha256="2"*64).items():
        assert key != audit.match_key(row,dict(plan,**{k:v}))
    for k,v in dict(direction="XY", part="2", start_s="3", length_s="0", bars="paired", setup_sha256="").items():
        with pytest.raises(ValueError):
            audit.match_key(row,dict(plan,**{k:v}))
    assert audit.match_key(row,dict(plan,order="",setup_sha256="")) is None


def test_incomplete_and_duplicate_cohorts():
    rows = [dict(layout=m, event="H", direction="XY", part=1, start_s=0, length_s=1, bars="new") for m in audit.MODELS]
    assert effects._full(rows+[dict(rows[0],bars="paired")])==rows
    assert not effects.complete(rows[:-1]+[dict(rows[-1],length_s=2)])
    with pytest.raises(ValueError):
        effects.pairs(rows+[rows[0]],"M1","M0")


def test_weight_events_once():
    row = {"Base":"M0","Target":"M1","Measure":audit.METRICS[0],"Scope":"Common"}
    values = [dict(row,Event=e,**{"Change %":v}) for e,v in (("A",10),("A",20),("B",-15))]
    results, = audit.summarize(values+[dict(values[-1],Scope="Pair only")])
    assert (results["Windows"],results["Events"],results["Lower"])==(3,2,1)
    assert results["Mean %"]==5 and results["Event mean %"]==0


def test_envelopes_and_reconciliation(report):
    assert [(x["Braces"],x["FVDs"]) for x in report["Layouts"]]==[(0,0),(20,0),(0,20),(56,0),(36,20),(112,0),(72,40)]
    assert len(report["Common changes"])==45
    cases = sum(r["Scope"]=="Common" for r in report["Eligibility"])
    assert cases%7==0 and cases>=42
    assert all(r["Windows"]*7==cases for r in report["Common changes"])
    totals = report["Evidence"]
    assert sum(r["Ranked"]-r["Later"] for r in totals)==1334
    assert all(r["Ranked"]==r["Match"]+r["Rounding"]+r["Surface missing"]+r["Later"] for r in totals)
    assert all(r["Ranked"]==r["On page"]+r["Separate"] for r in totals)
    for r in report["Responses"]:
        for key in audit.METRICS[:4]:
            assert r[key]==max(r[key+" X"],r[key+" Y"])
    for r in report["Weight sensitivity"]:
        scores=sorted(r[k] for k in audit.MODELS)
        assert math.isclose(r["Gap (pp)"], scores[1]-scores[0], abs_tol=1e-10)
    assert all(r["Bars"]!="Original" for r in report["Paired changes"])
    assert all(r["Dampers"] is None for r in report["Member screens"] if r["Layout"] in ("M0","M1","M3","M5"))


def test_matrix_and_detailing(report):
    assert len(report["Eight earthquakes"])==8*7
    assert len(report["Schedules"])==133
    for r in report["Layout checks"]:
        assert r["Published"]+r["Pending"]==19
        assert r["Paired plan both"]==4
        assert r["Design"]=="Open"
    short=report["Placement"]
    assert len(short)==58 and len({r["Beam"] for r in short})==28
    trial=[r for r in short if r["Trial gap at 145 mm"] is not None]
    assert len(trial)==8 and max(r["Trial gap at 145 mm"] for r in trial)<5


def test_unit_normalized_dissipation(report):
    record,=report["FVD coverage"]
    assert record["Audited device cases"]==record["Responding"]==660
    assert record["Sign approved"]==0
    for r in report["FVD level pairs"]:
        assert (r["X units"],r["Y units"])==(8,12)
        assert r["Unit work Y/X"]==pytest.approx(r["Group work Y/X"]*8/12)
    roof=next(x for x in report["FVD heat"] if x["Sample"]=="Common" and x["Layout / level"]=="M6 L25")
    assert roof["Pairs"]==6 and roof["Mean change %"]==pytest.approx(27.01569,abs=1e-5)
    assert len(audit.damper_figure(report).axes)==2


def test_paired_proof_is_a_repeat_not_an_extra_motion(report):
    replay=report["Section replay"]
    assert sum(x["Checks"] for x in replay)==len(report["Replay actions"])==118
    proof,=[r for r in replay if r["Bars"]=="Paired proof"]
    assert proof["Layout"]=="M5" and proof["Checks"]==24 and proof["States"]==2482
    assert proof["Peak D/C"]==pytest.approx(.78748476)
    assert proof["Piers over"]==35
    assert proof["Wall 345 D/C"]<1<min(proof[k+" D/C"] for k in ("Net RC","Plate N-M-V","Pull","Both signs"))
    assert sum(r["Checks"] for r in report["Layout checks"])==sum(r["Ranked"] for r in report["Evidence"])
    assert sum(r["Separate replay"] for r in report["Paired gaps"])==1
    assert all(r["D/C"]==pytest.approx(r["Line D/C"],abs=.0000051)
               for r in report["Replay actions"] if r["Evidence"]=="Reconciled")


def test_reject_family_swaps_and_misattribution():
    from components.ui import size_results
    data=size_results.read(size_results.FOLDER)
    r=data["Response"][0]
    batch=[x.copy() for x in data["Checks"] if x["run"]==r["run"]]
    sections=audit._unique(data["Sections"],("run","check"))
    audit._verify_action_set(r,batch,sections)
    with pytest.raises(ValueError,match="label"):
        audit._verify_action_set(dict(r,highest_check="Other"),batch,sections)
    x,y=(next(item for item in batch if item["member"]==kind) for kind in ("Beams","Columns"))
    x["member"],y["member"]=y["member"],x["member"]
    with pytest.raises(ValueError,match="action"):
        audit._verify_action_set(r,batch,sections)
    x["member"],y["member"]=y["member"],x["member"]
    sections[r["run"],"wall_section"]["part"]="wrong"
    with pytest.raises(ValueError,match="identity"):
        audit._verify_action_set(r,batch,sections)


def test_tk_navigation(report):
    import tkinter as tk
    try:
        root=tk.Tk()
    except tk.TclError as exc:
        pytest.skip(str(exc))
    try:
        root.withdraw()
        table,metric,tree=audit._show_table(root,report)
        assert len(tree.get_children())==9
        for name in ("Governing","Weight sensitivity","Eligibility","Paired changes","Common changes",
                     "Eight earthquakes","Placement","FVD axes","FVD heat","Layout checks","Paired proof","Replay actions"):
            table.set(name)
            table.event_generate("<<ComboboxSelected>>")
            root.update_idletasks()
            expected=[r for r in report[name] if r.get("Measure",metric.get())==metric.get()]
            assert len(tree.get_children())==len(expected)
    finally:
        root.destroy()
