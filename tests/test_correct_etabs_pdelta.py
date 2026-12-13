"""ETABS COM-shaped fixtures. No native results or design factors are supplied here."""
from types import SimpleNamespace as NS
from pathlib import Path

import pytest

from tools import correct_etabs_pdelta as tool

NAMES = {
    5: "DL + 0.3 LL + EQX", 6: "DL + 0.3 LL - EQX", 7: "DL + 0.3 LL + EQY", 8: "DL + 0.3 LL - EQY",
    9: "DL + 0.3 LL + EQX+ P Delta", 10: "DL + 0.3 LL + EQX- P Delta",
    11: "DL + 0.3 LL + EQY+ P Delta", 12: "DL + 0.3 LL + EQY- P Delta",
    13: "0.9 DL + EQX", 14: "0.9 DL - EQX", 15: "0.9 DL + EQY", 16: "0.9 DL - EQY",
    17: "0.9 DL + EQX P Delta", 18: "0.9 DL - EQX P Delta",
    19: "0.9 DL + EQY P Delta", 20: "0.9 DL - EQY P Delta",
    21: "DL + 0.3 LL + RSX P Delta", 22: "DL + 0.3 LL + RSY P Delta",
    23: "0.9 DL + RSX P Delta", 24: "0.9 DL + RSY P Delta",
}
RS = {"X": ("test-function", 2.0), "Y": ("test-function", 3.0)}


class Model:
    def __init__(self):
        self.calls = []
        self.loads = {"Dead": dict.fromkeys(["Self Weight", "Floor Finish", "Partition", "Wall"], 1.),
                      "Live": {"Live": 1.}}
        self.initial = {}
        self.spectra = {}
        for axis in "XY":
            pattern = "EQ" + axis
            self.loads[pattern] = {pattern: 1.}
            for sign, suffix in [(1, "+ P-Delta"), (-1, "- P Delta")]:
                start = pattern + suffix.replace("P-Delta", "P Delta") + " Initial"
                self.loads[start] = dict.fromkeys(self.loads["Dead"], 1.2) | {"Live": .5, pattern: sign*1.5}
                self.loads[pattern + suffix] = {pattern: sign}
                self.initial[pattern + suffix] = start
            self.spectra["RS"+axis+" P Delta"] = (1, ["U1" if axis == "X" else "U2"],
                                                   [RS[axis][0]], [RS[axis][1]], ["Global"], [0.], 0)
        self.flags = dict.fromkeys([*self.loads, *self.spectra, "Modal Ritz", "Unrelated TH"], True)
        self.combos = {}
        for i, label in NAMES.items():
            g = {"Dead": .9} if 13 <= i <= 20 or i >= 23 else {"Dead": 1., "Live": .3}
            case = ["EQX","EQX","EQY","EQY","EQX+ P-Delta","EQX- P Delta",
                    "EQY+ P-Delta","EQY- P Delta"][(i-5)%8]
            if i >= 21:
                case = "RSX P Delta" if i%2 else "RSY P Delta"
            g["EQY" if i == 6 else case] = 1 if i%2 or i>=21 else -1
            self.combos[f"{i}. {label}"] = g
        def get_loads(name):
            d = self.loads[name]
            return len(d), ["Load"]*len(d), list(d), list(d.values()), 0
        static = NS(GetLoads=get_loads, GetInitialCase=lambda n: (self.initial.get(n, ""), 0),
                    GetGeometricNonlinearity=lambda n: (1, 0), GetLoadApplication=lambda n: (1,0,0,0,0,"","",0))
        def kind(n):
            return (4 if n in self.spectra else 3 if n=="Modal Ritz" else
                    2 if n.endswith(" Initial") else 1, 2 if n=="Modal Ritz" else 1, 0)
        self.LoadCases = NS(GetNameList=lambda: (len(self.flags), list(self.flags), 0),
                            StaticLinear=static, StaticNonlinear=static, GetTypeOAPI=kind,
                            ModalRitz=NS(GetInitialCase=lambda n: ("EQX+ P Delta Initial", 0)),
                            ResponseSpectrum=NS(GetLoads=lambda n: self.spectra[n],
                                                GetModalCase=lambda n: ("Modal Ritz", 0)))
        self.RespCombo = NS(GetNameList=lambda: (len(self.combos), list(self.combos), 0),
                            GetTypeCombo=lambda n: (0,0), GetCaseList=self.combo,
                            DeleteCase=self.delete, SetCaseList=self.set_case)
        self.Analyze = NS(SetRunCaseFlag=self.flag, RunAnalysis=lambda: self.calls.append("run") or 0,
                          GetRunCaseFlag=lambda: (len(self.flags), list(self.flags), list(self.flags.values()), 0),
                          GetCaseStatus=lambda: (len(self.flags), list(self.flags), [4]*len(self.flags), 0))
        self.File = NS(Save=lambda p: self.calls.append("save") or 0,
                       OpenFile=lambda p: self.calls.append("open") or 0)
        self.GetModelFilename = lambda: str(self.path)
        self.GetModelIsLocked = lambda: True
        self.SetModelIsLocked = lambda lock: self.calls.append("unlock") or 0
        self.SetPresentUnits = lambda u: 0
        self.GetPresentUnits = lambda: 6

    def flag(self, name, value, all_cases):
        for n in self.flags if all_cases else [name]:
            self.flags[n] = value
        return 0

    def combo(self, name):
        d = self.combos[name]
        return len(d), [0]*len(d), list(d), list(d.values()), 0

    def delete(self, name, kind, case):
        self.calls.append(("delete", name, case))
        del self.combos[name][case]
        return 0

    def set_case(self, name, kind, case, factor):
        self.calls.append(("set", name, case))
        self.combos[name][case] = factor
        return kind, 0


@pytest.fixture
def model(tmp_path, monkeypatch):
    sap = Model()
    source = tmp_path/"source.edb"
    source.write_bytes(b"synthetic")
    def launch(path, **kwargs):
        sap.path = Path(path)
        assert sap.path != source and sap.path.read_bytes() == source.read_bytes()
        return NS(SapModel=sap, ApplicationExit=lambda save: sap.calls.append("exit") or 0)
    monkeypatch.setattr(tool, "_new_etabs_instance", launch)
    yield sap, source
    assert source.read_bytes() == b"synthetic"
    assert sap.calls[-1] == "exit"


def test_audit_then_apply_and_run(model):
    sap, path = model
    audit = tool.execute(path, spectra=RS)
    assert sap.calls == ["exit"]
    assert set(audit["changes"]) == {6,10,12,18,20}
    result = tool.execute(path, apply=True, run=True, spectra=RS)
    assert result["status"] == "ANALYSIS_FINISHED"
    assert sap.calls.index("save") < sap.calls.index("open") < sap.calls.index("run")
    assert not sap.flags["Unrelated TH"]
    assert sap.combos["6. "+NAMES[6]] == {"Dead":1., "Live":.3, "EQX":-1.}
    for i in (10,12,18,20):
        assert sap.combos[f"{i}. {NAMES[i]}"]["EQX- P Delta" if i in (10,18) else "EQY- P Delta"] == 1
    assert len([c for c in sap.calls if c[0]=="set"]) == 5
    assert not tool.execute(path, apply=True, spectra=RS)["changes"]
    assert len([c for c in sap.calls if c[0]=="set"]) == 5


@pytest.mark.parametrize("fault", ["stiffness","initial","sign","nonlinear","case6","other","extra","gravity","nested"])
def test_static_blockers_prevent_writes(model, fault):
    sap, path = model
    if fault=="stiffness": sap.initial["EQX- P Delta"]="EQX+ P Delta Initial"
    if fault=="initial": sap.loads["EQY- P Delta Initial"]["Live"]=.3
    if fault=="sign": sap.loads["EQX- P Delta"]["EQX"]=1
    if fault=="nonlinear": sap.LoadCases.StaticNonlinear.GetGeometricNonlinearity=lambda n:(0,0)
    if fault=="case6": sap.combos["6. "+NAMES[6]]["Extra"]=1
    if fault=="other": sap.combos["11. "+NAMES[11]]["Live"]=.5
    if fault=="extra": sap.flags["Another P-Delta"]=True
    if fault=="gravity": sap.loads["Dead"]["Wall"]=.8
    if fault=="nested": sap.RespCombo.GetTypeCombo=lambda n:(1,0)
    result = tool.execute(path, apply=True, run=True, spectra=RS)
    assert result["status"] == "BLOCKED" and result["errors"]
    assert sap.calls == ["exit"]


@pytest.mark.parametrize("fault", ["reference","scale","modal","api","readback","reopen","status"])
def test_no_false_run_success(model, fault):
    sap, path = model
    if fault=="scale": sap.spectra["RSX P Delta"][3][0]=4.
    if fault=="modal": sap.LoadCases.ModalRitz.GetInitialCase=lambda n:("Preset",0)
    if fault=="api": sap.RespCombo.SetCaseList=lambda *a:(0,7)
    if fault=="readback": sap.RespCombo.SetCaseList=lambda *a:(0,0)
    if fault=="reopen": sap.File.OpenFile=lambda p:sap.loads["EQX"].update(EQX=2) or 0
    if fault=="status": sap.Analyze.GetCaseStatus=lambda:(1,["Dead"],[4],0)
    result = tool.execute(path, apply=True, run=True, spectra={} if fault=="reference" else RS)
    assert result["status"] == "BLOCKED" and result["errors"]
    assert ("run" in sap.calls) == (fault=="status")


def test_reference_missing_allows_edit_but_holds_analysis(model):
    sap, path = model
    result = tool.execute(path, apply=True)
    assert result["status"] == "COPY_VERIFIED"
    assert len(result["analysis_holds"]) == 2
    assert result["combination_readback_verified"] and "run" not in sap.calls
    assert (Path(result["folder"])/"audit.json").is_file()


@pytest.mark.parametrize("fault", ["write", "flags", "analysis", "case_api", "array", "nan", "added_combo"])
def test_native_failures_are_reported(model, fault):
    sap, path = model
    if fault == "write":
        sap.File.Save = lambda p: 7
    if fault == "flags":
        sap.Analyze.SetRunCaseFlag = lambda *args: 0
    if fault == "analysis":
        sap.Analyze.RunAnalysis = lambda: 9
    if fault == "case_api":
        sap.LoadCases.StaticLinear.GetInitialCase = lambda n: ("", 3)
    if fault == "array":
        sap.RespCombo.GetCaseList = lambda n: (3, [0], ["Dead"], [1.], 0)
    if fault == "nan":
        sap.spectra["RSX P Delta"][3][0] = float("nan")
    if fault == "added_combo":
        sap.combos["25. Extra P-Delta"] = {"EQX+ P-Delta": -1}
    result = tool.execute(path, apply=True, run=True, spectra=RS)
    assert result["status"] == "BLOCKED" and result["errors"]
    assert "run" not in sap.calls
    assert (Path(result["folder"])/"audit.json").is_file()


def test_cannot_analyse_source(model):
    sap, path = model
    with pytest.raises(ValueError, match="requires"):
        tool.execute(path, run=True)
    assert not sap.calls
    tool.execute(path)


def test_static_only_copy_does_not_need_spectrum_inputs(model):
    sap, path = model
    for name in sap.spectra:
        del sap.flags[name]
    for i in range(21,25):
        del sap.combos[f"{i}. {NAMES[i]}"]
    assert tool.execute(path, apply=True, run=True)["status"] == "ANALYSIS_FINISHED"
