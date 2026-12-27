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


if __name__=="__main__":
    test_release()
    print("Simulated release, hold, failed damper check and stop verified. No actual dispatch.")
