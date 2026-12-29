"""Bind a verified L5 M0–M4 or M6 export to its own CQC and reinforcement.

Run in a fresh worker. No structural solve, scheduler, or access to an M5 pack.
The default command inspects readiness. --prepare creates one new verified pack.
"""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import hashlib
import importlib.util
import json
import math
import os
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Adapter checks require assertions")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
AD = HERE.parent / "Adapter"
LAYOUTS = ("M0","M1","M2","M3","M4","M6")
SOURCE = "39646047272ba87ab0710a12fada008d3013a07be1bce63241e268260d2cb875"
TRACE = "c4d8f516922c67becf9ddbfd551efb89bc7472325e2958ce627fcce3deab4d83"
GATE = "4ffc3bfafb713880f429bc54bc1bafbcef6c9e610264e1845137e7e6ac630bef"
PARAMETERS = dict(Cd=5200, K=362478.46104403114, alpha=.4)


class Pending(RuntimeError):
    """A solve or its validated receipt is missing."""


def digest(path):
    assert path.resolve()==path, path
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(name, path, expected):
    assert digest(path)==expected, path
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    with patch.dict(os.environ):
        spec.loader.exec_module(mod)
    return mod


def placements(arm, hosts):
    """Check each omission against the parent SHS and the actual damper apex."""
    from components.model import damper_hosts as dh
    layout=arm.case.name
    assert layout in LAYOUTS
    frames={f["object"]:f for f in arm.payload["frames"] if f["category"]=="BRACE"}
    originals={k for k,v in frames.items() if v["properties"].get("round_m")!=[.4064,.02]}
    assert sorted(originals)==hosts["frames"]
    levels={"M2":[13],"M4":[13],"M6":[13,25]}.get(layout,[])
    if not levels:
        assert not originals and hosts=={"status":"NOT_A_DAMPED_LAYOUT","frames":[]}
        return [],None
    assert hosts["status"]=="OMITTED"
    path=dh.review_path(arm.case,arm.pin["model"])
    review=json.loads(path.read_bytes())
    assert review["layout"]==layout and review["selected"]==PARAMETERS
    legs=review["proposed"]
    assert sorted(v["source_frame"] for v in legs)==hosts["frames"]
    assert Counter(v["storey"] for v in legs)=={k:20 for k in levels}
    assert set(Counter(v["node_j"] for v in legs).values())=={2}
    axes=Counter()
    for leg in legs:
        k=leg["source_frame"]
        assert leg["node_i"] in frames[k]["nodes"] and leg["parameters"]==PARAMETERS
        x,y=[arm.payload["nodes"][str(leg[t])]for t in ("node_i","node_j")]
        delta=[round(abs(a-b),7)for a,b in zip(x,y,strict=True)]
        assert delta=={"X":[3.,0.,3.8],"Y":[0.,3.,3.8]}[leg["axis"]]
        assert y[2]>x[2] and math.isclose(y[2],{13:51.8,25:99.6}[leg["storey"]])
        axes[leg["storey"],leg["axis"]]+=1
    assert axes=={(k,a):n for k in levels for a,n in (("X",8),("Y",12))}
    return legs,digest(path)


def profile(layout):
    assert layout in LAYOUTS
    gate=load("wide_l5_gate",HERE/"l5_gate.py",GATE)
    case=gate.source(layout)
    # Consume the same verified geometry and native TBI case definitions as the gate.
    arm,hosts,ctx=gate.model(layout)
    assert case==arm.case and arm.schedule["study"]=="L5R40"
    assert arm.pin["header"] is None or arm.pin["header"]==""
    devices,review=placements(arm,hosts)
    arm.hosts,arm.devices=hosts,devices
    return SimpleNamespace(arm=arm,gate=gate,ctx=ctx,review=review)


def demand(p):
    gate,arm=p.gate,p.arm
    folder=arm.root/"Elastic"
    files=[folder/"baselineReceipt.json",folder/"headerReceipt.json",arm.header]
    missing=[f.name for f in files if not f.is_file()]
    if missing:
        raise Pending("Pending "+arm.case.name+": "+", ".join(missing))
    baseline,summary,raw=files
    hashes=[digest(v) for v in files]
    originals=[v for v in gate.status(arm.case) if digest(v)==hashes[0]]
    assert len(originals)==1,"No unique baseline source receipt"
    build=gate.read(arm.root/"Build"/f"Built{arm.case.name}.json")
    modal=gate.modal(gate.read(baseline),arm.case,build)
    verify=gate.verify_tbi(p.ctx,arm.hosts,raw)
    assert gate.read(summary)==dict(verify,model_sha256=arm.pin["model"],config_sha256=arm.pin["config"],
                                    modal_sha256=modal), "TBI receipt and source differ"
    assert [digest(v) for v in files]==hashes and verify["sha256"]==hashes[2]
    return dict(layout=arm.case.name,study="L5R40",model_sha256=arm.pin["model"],
                config_sha256=arm.pin["config"],baseline_sha256=hashes[0],modal_sha256=modal,
                header_receipt_sha256=hashes[1],header_sha256=hashes[2],
                review_sha256=p.review,damper_hosts=arm.hosts,gate_sha256=GATE,
                inputs_sha256=gate.PINS,trace_sha256=TRACE,adapter_sha256=SOURCE,
                binding_sha256=digest(Path(__file__).resolve()))


def attach(p,evidence):
    """Bind this arm only, in a private module object. No shared file or hash is changed."""
    arm=p.arm
    arm.pin=dict(arm.pin,header=evidence["header_sha256"])
    private=load("validated_l5_sections",AD/"matched_sections.py",SOURCE)

    def own_case(root,study,layout):
        assert Path(root).resolve()==OUT and study=="L5R40" and layout==arm.case.name
        return arm

    private._arm=own_case
    private.verify_header(arm)
    return private


def verify(p,private,folder,proof):
    rec=private.read(folder/"Verified.json")
    assert private.read(folder/"Evidence.json")==dict(proof,verified_sha256=digest(folder/"Verified.json"))
    for k in ("study","layout","model_sha256","config_sha256","header_sha256"):
        assert rec[k]==proof[k],k
    assert rec["mechanical_frame_sha256"]==private.FRAME_HASH and rec["verified_commands"] is True
    assert rec["solver_run"] is False and rec["beams"]==3300 and rec["columns"]==450
    assert rec["headers"]==100 and rec["piers"]==225 and rec["pier_shells"]==3200
    assert rec["compatibility_torsion_objects"]==42 and rec["boundary_panels"]==1150
    for k,expected in rec["sha256"].items():
        assert Path(k).name==k and digest(folder/k)==expected
    assert demand(p)==proof
    return rec


def pack_path(layout):
    assert layout in LAYOUTS
    folder=HERE/"Packs"/layout
    assert folder.resolve()==folder
    return folder


def prepare(p):
    layout=p.arm.case.name
    target=pack_path(layout)
    proof=demand(p)
    private=attach(p,proof)
    if target.exists():
        return verify(p,private,target,proof)
    tester=load("check_l5_section_commands",AD/"check_adapter.py",TRACE)
    tester.a=private
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp, patch.dict(os.environ):
        draft=Path(tmp)/layout
        tester.run(OUT,"L5R40",layout,draft)
        private.save(draft/"Evidence.json",dict(proof,verified_sha256=digest(draft/"Verified.json")))
        rec=verify(p,private,draft,proof)
        with private.runtime("L5R40",layout,draft,outputs=OUT)as ctx:
            assert ctx.arm.case==p.arm.case and ctx.arm.hosts==proof["damper_hosts"]
        assert not any(k.startswith("openseespy")for k in sys.modules)
        assert not target.exists()
        draft.rename(target)
    return rec


@contextmanager
def runtime(study,layout,prepared_folder,*,outputs=None):
    """Same call contract as the original adapter, restricted to the six additional L5 layouts."""
    assert study=="L5R40" and layout in LAYOUTS
    assert outputs is None or Path(outputs).resolve()==OUT
    folder=pack_path(layout)
    assert Path(prepared_folder).resolve()==folder
    p=profile(layout)
    proof=demand(p)
    private=attach(p,proof)
    if not folder.is_dir():
        raise Pending(f"Prepare the verified {layout} reinforcement first")
    verify(p,private,folder,proof)
    with private.runtime(study,layout,folder,outputs=OUT)as ctx:
        assert ctx.arm is p.arm
        yield ctx


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("layout",choices=LAYOUTS)
    parser.add_argument("--prepare",action="store_true")
    opt=parser.parse_args()
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k]="1"
    os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
    if psutil.virtual_memory().available<4.25*2**30:
        raise SystemExit("Defer offline check until physical headroom is available")
    p=profile(opt.layout)
    print("Geometry",p.arm.case.name,p.arm.pin["model"][:12],"hosts omitted",len(p.arm.devices),
          "coupling beams",len(p.arm.diagonal),flush=True)
    try:
        if opt.prepare:
            result=prepare(p)
            print("Verified",pack_path(opt.layout),result["header_sha256"])
        else:
            print("Verified demand",demand(p)["header_sha256"])
    except Pending as error:
        print(error)
        raise SystemExit(2)


if __name__=="__main__":
    main()
