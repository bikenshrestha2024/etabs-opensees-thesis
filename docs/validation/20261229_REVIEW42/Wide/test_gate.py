"""Local lock, provenance, and resource guard tests. No worker dispatch."""
import tempfile
import time
from pathlib import Path

import l5_gate as gate


def verify():
    with tempfile.TemporaryDirectory(dir=gate.HERE) as temporary:
        folder=Path(temporary)
        with gate.batch_gate(folder,time.monotonic()):
            try:
                with gate.batch_gate(folder,time.monotonic()):
                    raise AssertionError("Conflicting gate passed")
            except SystemExit:
                pass
        with gate.batch_gate(folder,time.monotonic()), gate.batch_gate(folder,time.monotonic(),"Admission.lock"):
            try:
                with gate.batch_gate(folder,time.monotonic(),"Admission.lock"):
                    raise AssertionError("Concurrent admission accepted")
            except SystemExit:
                pass
        p=gate.psutil.Process()
        receipt=folder/"demo_admission_1.json"
        gate.save(receipt,dict(pid=p.pid,created=p.create_time()))
        active={}
        gate.include_admitted(folder,active)
        assert set(active)=={p.pid}
        bad=dict(pid=p.pid,created=0.)
        gate.save(folder/"bad_admission_2.json",bad)
        try:
            gate.include_admitted(folder,active)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Reused PID accepted")
    # A known successful baseline exercises the gate without submitting a job.
    base=gate.CONTROL/"Cases/M5"
    build=gate.read(gate.CONTROL/"Build/BuiltM5.json")
    receipt=gate.read(gate.CONTROL/"Elastic/baselineReceipt.json")
    assert gate.modal(receipt,base,build)
    try:
        gate.modal(dict(receipt,model_sha256="mismatch"),base,build)
    except AssertionError:
        pass
    else:
        raise AssertionError("Wrong case baseline accepted")
    print("Verified exclusive lock, PID timestamps, 96-mode receipt and refusal of another case")


if __name__=="__main__":
    verify()
