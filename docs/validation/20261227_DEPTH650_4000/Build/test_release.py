"""Check the end-of-batch decision in isolation. No solver or real queue is started."""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parent))
import after_windows as gate


def screen_fixture():
    expected = gate.audit.rows("QuickChecks.csv")
    state = dict(status="FINISHED",jobs=[dict(status="DONE") for _ in expected])
    rows = [dict(r,job="DONE",screen="MEMBER_SCREEN_ONLY",flags=0,peak_use=.6,governing="beam_shear",
                 reached_s=r["duration_s"]) for r in expected]
    assert gate.screen(state,rows,expected) == ""
    assert gate.screen(state,rows[:-1],expected)
    assert gate.screen(dict(state,status="STOPPED"),rows,expected)
    for field, value in (("layout","M4"),("screen","PENDING"),("flags",1),("peak_use",1.001),
                         ("peak_use",float("nan")),("reached_s",.02),("part","2"),("model_sha256","wrong")):
        assert gate.screen(state,[dict(rows[0],**{field:value})]+rows[1:],expected)
    state["jobs"][0]["status"]="FAILED"
    assert gate.screen(state,rows,expected)
    state["jobs"][0]["status"]="DONE"
    return state, rows


def test_release():
    state, rows = screen_fixture()
    for scenario in ("hold","device","stop","release"):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ), \
                patch.object(gate.audit,"QUEUE",Path(tmp)), \
                patch.object(gate.audit,"reconcile",return_value=(state,rows)), \
                patch.object(gate,"numerical_sizing",return_value="digest") as sizing, \
                patch.object(gate,"full_jobs",return_value=list(range(7))) as jobs, \
                patch.object(gate.gui,"start_queue",return_value=SimpleNamespace(pid=777)) as dispatch:
            folder=Path(tmp)/"example"
            folder.mkdir()
            if scenario=="hold":
                rows[-1]["flags"]=1
            elif scenario=="device":
                sizing.side_effect=ValueError("exceeded")
            elif scenario=="stop":
                (folder/"STOP").touch()
            gate._evaluate("example")
            gate._evaluate("example")
            rows[-1]["flags"]=0
            saved=gate.study.read(folder/"NorthridgeGate.json")
            assert saved["approval"] is False
            if scenario=="release":
                dispatch.assert_called_once_with(list(range(7)),3)
                jobs.assert_called_once_with("digest")
                assert saved["status"]=="DISPATCHED"
            else:
                dispatch.assert_not_called()
                if scenario!="device":
                    sizing.assert_not_called()
                assert saved["status"]=="HELD"


def test_both_directions():
    """The user asked for the full Northridge pair as XY and as YX in every layout."""
    options = dict(peak_window=False, level="NONLINEAR_RC", duration_s=0., start_s=0., reinforcement="DESIGNED", limit_state="ULS",
                   tolerance=1.e-7, dt_s=.0025, damping_percent=2.5, hinge_pinching="TESTED", beam_axial=1.e-5, braces="BUCKLING")
    designs = [dict(layout=f"M{i}", model_sha256=f"m{i}", config_sha256="c", design_sha256="d", devices="20" if i in (2,4,6) else "0") for i in range(7)]
    case = lambda path: SimpleNamespace(root=Path(path), can_launch_analyses=True, model_sha256="m"+Path(path).name[1], config_sha256="c")
    leg = dict(parameters=dict(Cd=5200, alpha=.4, K=362478.46104403114))
    reviewed = []
    with patch.object(gate.audit,"rows",side_effect=lambda name: designs if name=="InstalledDesigns.csv" else []), \
            patch.object(gate.study,"load_case",side_effect=case), patch.object(gate.study.common_sections,"require_current"), \
            patch.object(gate.study.bars,"latest_design",return_value=SimpleNamespace(read_bytes=lambda:b"")), \
            patch.object(gate.hashlib,"sha256",return_value=SimpleNamespace(hexdigest=lambda:"d")), patch.object(gate,"verify_pair"), \
            patch.object(gate.study,"_receipt"), patch.object(gate.study,"read",return_value={}), \
            patch.object(gate.study.runner,"_depth650_full_review",side_effect=lambda c,r,p,d: reviewed.append((c.model_sha256,p["orientation"])) or {}), \
            patch.object(gate.study.runner,"select_devices",return_value=[leg]*20), patch.object(gate.study.runner,"_verify_nominated_locations"), \
            patch.object(gate.gui,"still_needed",side_effect=lambda jobs: jobs), patch.object(gate.gui,"live_queues",return_value=[]):
        jobs = gate.full_jobs("digest")
    assert [(j["name"],j["plan"]["orientation"]) for j in jobs] == [(f"M{i}",axis) for axis in ("XY","YX") for i in range(7)]
    assert all(j["plan"]==gate.study.runner.make_plan(event="Northridge",orientation=j["plan"]["orientation"],**options) for j in jobs)
    assert reviewed == [(f"m{i}",axis) for i in (2,4,6) for axis in ("XY","YX")]


def test_intervals_of_two_queues():
    """A stopped queue finished two intervals. The newest queue finished the others. Both count, each with its own plan."""
    manifest = gate.audit.rows("QuickChecks.csv")
    plans = [dict(event=r["event"],orientation=r["orientation"],peak_part=int(r["part"])) for r in manifest]
    job = lambda k, root: dict(name=manifest[k]["layout"],model_sha256=manifest[k]["model_sha256"],plan=plans[k],root=root)
    line = lambda k, status: dict(layout=manifest[k]["layout"],pair=manifest[k]["event"],direction=manifest[k]["orientation"],part=int(manifest[k]["part"]),
                                  model_sha256=manifest[k]["model_sha256"],status=status,log="")
    with tempfile.TemporaryDirectory() as tmp, patch.object(gate.audit,"QUEUE",Path(tmp)):
        for name, status, picked, state in (("20261227_100000","STOPPED",range(133),lambda k:"DONE" if k<2 else "FAILED"),
                                            ("20261227_110000","FINISHED",range(2,133),lambda k:"DONE")):
            (Path(tmp)/name).mkdir()
            (Path(tmp)/name/"Status.json").write_text(gate.audit.json.dumps(dict(status=status,updated=1.,workers=4,jobs=[line(k,state(k)) for k in picked])))
            (Path(tmp)/f"Jobs_{name}_1.json").write_text(gate.audit.json.dumps([job(k,name) for k in picked]))
        state, jobs = gate.audit.intervals("20261227_110000",manifest)
        assert state["status"]=="FINISHED" and [x["status"] for x in state["jobs"]]==["DONE"]*133
        assert [j["root"] for j in jobs]==["20261227_100000"]*2+["20261227_110000"]*131
        for wrong in ("20261227_100000","20261227_120000"):
            try:
                gate.audit.intervals(wrong,manifest)
            except ValueError:
                continue
            raise AssertionError("only the newest quick check queue may be judged")


if __name__=="__main__":
    test_release()
    test_both_directions()
    test_intervals_of_two_queues()
    print("Simulated release, hold, failed damper check and stop verified. No actual dispatch.")
