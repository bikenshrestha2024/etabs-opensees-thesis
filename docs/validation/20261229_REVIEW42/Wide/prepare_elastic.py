"""Stage immutable solver and CQC code for the isolated M5 width trial. No solve."""
from pathlib import Path
import os
import sys
import shutil
import hashlib
import json

if not __debug__:
    raise RuntimeError("Assertions required")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
L5 = OUT / "Study40/Lower5"
ROOT = HERE / "Trial/M5"
CASE = ROOT / "Cases/M5"
RT = CASE / "OpenSees_Runtime_V118"
ENGINE = ROOT / "Engine"
HDR = ROOT / "Header"
MODEL = "92d1007ef6eb28d4f60d1a4239b31f03864ebe7ddb3b01a0ab028ecc295eca1e"
CONFIG = "42dc64d27213515a583e6de2ab64db6dabe0b2bc18e6b290f47ff1fca6991471"
L5MODEL = "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
L5CONFIG = "9de742a2fb7829ad202bb0c993e1bf42951acfaa6a879f449c3992a6eb673497"
CS = "components/model/common_sections.py"
CS_SHA = "3dff13c1eec1cbe0ca08addbdd57e3600a217f6a6e737f97900d6f75c10c6bda"
DATA = "OpenSees_Complete_Model_Data_V118.json"
CFG = DATA.replace("Data","Config")
PIN = {
    L5/"Cases/M5"/DATA:L5MODEL, L5/"Cases/M5"/CFG:L5CONFIG,
    L5/"Engine"/CS:CS_SHA,
    L5/"Header/header.py":"f8e62ca038165b0b392b01f111d480f79fc2b2bed016b2a74c1682c4b233c9b9",
    L5/"Header/proxy96.py":"223b4dc3e1a147a5b8c64bdbc7f8caaa767cef83b5a469c55ff4e6bdc0b41c4e",
    L5/"Header/TBI_ULS.json":"d1db112b54d16c567f10f9f87b9b8225266998e561156ccfb53294f4ff7b9126",
    HERE/"wide42.py":"c90cb97a3eb3c64f194fb0fa5ffcb8cd07c52350f655930d8696f9aa47f9fc50",
    ROOT/"Build/BuiltM5.json":"d611772ee902241fcd76959635d1a21f76a92476624070c1b8d8201a70703d08",
    CASE/DATA:MODEL, CASE/CFG:CONFIG,
    CASE/"OpenSees_Complete_Gravity_Model.py":"d420fe8ef263443394acf30321b00158a46915acd184eef26c0f1f1f064018d0",
    CASE/"OpenSees_Complete_Linear_Model.py":"1eebc861885219e93ed5350751d3f3a16a65f170f36b66ee43d270541407c474",
    CASE/"09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/Site_Values.json":"5c4b0ee4a91a2e8fe4269d19f9efcfd38c82e3862bb85a5783c0bbbe033170d4",
    CASE/"Outrigger_Layout.json":"21be75472a2d3817ba3eb0e347dcf30424dae793e5c5503ea4390c4674648c39",
    ROOT/"ReceiverSections.csv":"f34c7ccf6c3e86540381d5a6dba27846cbfbb9552a53f06d1a1ace0fecbf0298",
    ROOT/"ReceiverSegments.csv":"5b1621bdad66ca40f193dace2c3bfcdc6cb60f12d141b85604a95f09ba9c286e",
    ROOT/"ReceiverWeights.csv":"186db824902471b7062c3c83f40114209bde4936def5d53aff7bbbc3f02f3f6e",
}
def sha(f):
    with f.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()

def read(f):
    return json.loads(f.read_bytes())

def originals():
    assert ROOT.resolve()==ROOT and CASE.resolve()==CASE and RT.resolve()==RT
    for f,digest in PIN.items():
        assert f.resolve()==f and sha(f)==digest, f
    cfg = read(CASE/CFG)
    assert cfg["member_scope"]["study"]=="W1225R42" and cfg["outrigger_layout"]["variant"]=="M5"
    assert cfg["core_trial"]["plate_schedule_mm"] == [55]*5+[36]*20
    assert cfg["core_trial"]["chs_basis"]=="CHS_IS800_PIN_V1"
    assert len(cfg["core_trial"]["beam_shell_objects"])==100 and not cfg["outrigger_layout"]["damped"]

def generated():
    src = (L5/"Engine"/CS).read_text("utf8")
    for old,new in [
        ('CURRENT_STUDY = "L5R40"', 'CURRENT_STUDY = "W1225R42"'),
        ('"Beam 1168*1168": 1.168**2','"Beam 1225*1168": 1.225*1.168'),
        ("if plates != {PLATE,.040,.045,.050,.055}:","if plates != {PLATE,.055}:"),
        ('instead of {1e3 * PLATE:g} mm','instead of 36 and 55 mm'),
        ('or widths[key] > d','or (widths[key] > d and not (key in {"287","295","321","331"} and (widths[key],d)==(1225,1168)))'),
        ('value not in ((REQUIRED[key],) if key in TRIAL_SPANS','value not in ((1225,) if key in {"287","295","321","331"} else (REQUIRED[key],) if key in TRIAL_SPANS'),
        ('56 specific square section beams','52 square and 4 wide receiver beams'),
        ('Every beam needs its actual depth and width <= depth','Check depth and the four allowed width exceptions')]:
        assert src.count(old)==1,old
        src=src.replace(old,new)
    cs=src.encode("utf8")
    h=(L5/"Header/header.py").read_text("utf8").replace("L5R40","W1225R42")
    a=h.index("        for event in ('Gorkha','LomaPrieta'):")
    b=h.index("        manifest=read",a)
    h=h[:a]+"""        check(folder.name=='M5' and config['core_trial']['plate_schedule_mm']==[55]*5+[36]*20,'W1225 plate layout')
        check({k for k,v in config['beam_widths_mm'].items() if v==1225}=={'287','295','321','331'},'Wrong receivers')
"""+h[b:]
    p=(L5/"Header/proxy96.py").read_text("utf8").replace(L5MODEL,MODEL).replace(L5CONFIG,CONFIG)
    p=p.replace("Study40/Lower5","Study42/Wide/Trial/M5").replace("L5R40","W1225R42")
    p=p.replace(CS_SHA,hashlib.sha256(cs).hexdigest())
    # This dedicated driver runs only through the resource-checked single-case guard.
    p=p[:p.index("def main():")]
    return {ENGINE/CS:cs,RT/CS:cs,HDR/"header.py":h.encode("utf8"),HDR/"proxy96.py":p.encode("utf8"),
            HDR/"TBI_ULS.json":(L5/"Header/TBI_ULS.json").read_bytes()}

def fingerprint(folder):
    dig=hashlib.sha256()
    for f in sorted(p for p in folder.rglob("*") if p.suffix in (".py",".json",".pyd",".dll") and p.is_file()):
        assert f.resolve()==f and f.is_relative_to(HERE)
        dig.update(f.relative_to(folder).as_posix().encode("utf8")+b"\0"+sha(f).encode("ascii")+b"\n")
    return dig.hexdigest()

def stage():
    originals()
    if not ENGINE.exists():
        shutil.copytree(L5/"Engine",ENGINE,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for path,raw in generated().items():
        assert path.resolve()==path and path.is_relative_to(ROOT)
        if path.is_file() and path.read_bytes()==raw:
            continue
        if path in (ENGINE/CS,RT/CS):
            assert sha(path)==CS_SHA
            path.write_bytes(raw)
        else:
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
    (ROOT/"Elastic").mkdir(exist_ok=True)
    originals()
    print("Staged local engine and runtime", fingerprint(ENGINE),fingerprint(RT))

if __name__=="__main__":
    stage()
