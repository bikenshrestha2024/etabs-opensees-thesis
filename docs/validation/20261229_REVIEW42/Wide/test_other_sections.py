"""Read-only cross-check on the actual M5 L5 witness and six additional export profiles."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import argparse
import os
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Assertions required")
sys.dont_write_bytecode=True
for k in ("MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
import psutil
import other_sections as m


def reject(call):
    try:
        call()
    except (AssertionError,ValueError,RuntimeError,KeyError):
        return
    raise AssertionError("Invalid evidence was accepted")


def probe(p):
    from components.model import damper_hosts
    actual=damper_hosts.review_path(p.arm.case,p.arm.pin["model"])
    wrong=dict(status="OMITTED",frames=["foreign"])
    reject(lambda: m.placements(p.arm,wrong))
    if p.arm.devices:
        origin=p.gate.read(actual)
        bad=origin["proposed"][0]
        bad.update(parameters=dict(bad["parameters"],Cd=5030))
        with patch.object(m.json,"loads",return_value=origin):
            reject(lambda: m.placements(p.arm,p.arm.hosts))
    reject(lambda: m.pack_path("M5"))
    reject(lambda: m.pack_path("M8"))
    if not (p.arm.root/"Elastic/headerReceipt.json").is_file():
        try:
            m.demand(p)
        except m.Pending:
            print("Expected hold for missing own header",p.arm.case.name)
        else:
            raise AssertionError("Missing receipt accepted")
    else:
        print("Verified fresh header",m.demand(p)["header_sha256"])
    print(p.arm.case.name,len(p.arm.devices),"device assignments checked")


def reference():
    # Use only the unaltered M5 files to test the lower-level command checker.
    # M5 remains inaccessible via the production non-M5 pack path.
    gate=m.load("gate_witness",m.HERE/"l5_gate.py",m.GATE)
    arm,hosts,ctx=gate.model("M5")
    proof=gate.verify_tbi(ctx,hosts,arm.header)
    reject(lambda:gate.verify_tbi(ctx,dict(status="OMITTED",frames=["1"]),arm.header))
    assert proof["count"]==100 and proof["modes"]==96
    ref=gate.read(arm.root/"Elastic/baselineReceipt.json")
    run=gate.modal(ref,arm.case,gate.read(arm.root/"Build/BuiltM5.json"))
    assert len(run)==64
    p=SimpleNamespace(arm=arm)
    assert proof["sha256"]==arm.pin["header"]
    private=m.attach(p,dict(header_sha256=proof["sha256"]))
    reject(lambda:private._arm(m.OUT,"L5R40","M6"))
    witness=m.AD/"L5R40"
    tester=m.load("profile_checker",m.AD/"check_adapter.py",m.TRACE)
    tester.a=private
    with tempfile.TemporaryDirectory(dir=m.HERE)as scratch, patch.dict(os.environ):
        draft=Path(scratch)/"reference"
        tester.run(m.OUT,"L5R40","M5",draft)
        assert gate.read(draft/"Verified.json")==gate.read(witness/"Verified.json")
        with private.runtime("L5R40","M5",draft,outputs=m.OUT) as result:
            assert result.arm is arm and result.source==draft/"Reinforcement_Design.json"
    print("M5 declaration receipts identical. No M5 material or demand was transferred.")


if __name__=="__main__":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    if psutil.virtual_memory().available<4.25*2**30:
        raise SystemExit("Insufficient headroom")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout",choices=(*m.LAYOUTS,"witness"))
    k=parser.parse_args().layout
    if k=="witness":
        reference()
    else:
        probe(m.profile(k))
    assert not any(k.startswith("openseespy")for k in sys.modules)
