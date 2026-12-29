"""Offline regression tests for the non-M5 result gate. No solves or data writes.

Run with etabs_env312 Python -B from the Studio root. Use real signed job
identities and synthetic recorder metadata. The binary reader and channel scan
have separate tests and are stubbed here to test the final handoff in memory.
"""
from contextlib import ExitStack
from pathlib import Path
import unittest
from unittest.mock import patch

import other as trial
from audit_channels import Audit
from tools.preview50_wall import step_cuts
from tools.preview50_wall.coverage import CHANNELS


class Window:
    def __init__(self,layout="M6",axis="XY"):
        job,=[j for j in trial.read(trial.MATRIX) if j["id"]==f"L5R40_{layout}_Kocaeli_{axis}_ULS_1"]
        self.job=job
        plan=job["plan"]
        self.target=Path("dummy")
        f=self.folder=self.target/job["id"].removeprefix("L5R40_")
        data=self.data=f/"NONLINEAR_RC"/axis
        self.audit=self.target/"Audit"
        self.inputs="1"*64
        self.receipt="2"*64
        binding=step_cuts._identity(job,self.inputs)
        assignment={k:job[k] for k in ("layout","model_sha256","config_sha256")}
        devices=[dict(tag=710001+i,source_frame=str(2000+i),axis="X",storey=s,parameters=dict(trial.profiles.PARAMETERS),cd_factor=1)
                 for i,s in enumerate(trial.LEVELS.get(layout,[]))]
        hosts=self.hosts=[104000+i for i in range(len(devices))]
        retained=self.retained={103751+i:str(1308+i) for i in range(trial.CHS[layout])}
        braces=[dict(tag=k,source=v,round=True,width_m=.4064,wall_m=.02) for k,v in retained.items()]
        gate=dict(status="TRUNCATED_DIAGNOSTIC",full_record_completed=False,accepted_states=3,
                  time_monotonic=True,accepted_channels_finite=True,achieved_time_s=plan["duration_s"])
        summary=dict(completion_gate=gate,diagnostics=dict(accepted_test_tolerance=1e-7,relaxed_tolerance_steps=0))
        self.result=dict(status="NONLINEAR_RC_PROCESS_FINISHED",summary=dict(cases=[summary]))
        self.files={
            f/"Inputs.json":dict(**assignment,plan=plan,devices=devices),
            data/"Member_History_Index.json":dict(groups=[dict(category="PIER",channels=list(CHANNELS),
                    members=[f"X{i}@0" for i in range(375)])]),
            self.target/"Identity.json":dict(job=job,binding=binding,omitted=hosts.copy(),braces=len(braces)),
            self.target/"Capture.json":dict(binding=binding,states=3,receipt_sha256=self.receipt),
            data/"Case_Summary.json":summary,
            data/"Energy_Balance.json":dict(status="PASS"),
            data/"Buckling_Braces.json":dict(braces=braces),
            data/"Full_Recorder_Index.json":dict(samples=3,status="COMPLETE",unread_elements=[],unavailable_responses=[],
                                                devices=[d["tag"] for d in devices]),
            data/"Wall_Pier_Section_Forces.json":dict(samples=3)}
        if devices:
            self.files[data/"Supplemental_FVD_Installation.json"]=dict(devices=devices,host_policy="REPLACE",
                removed_host_element_tags=hosts.copy(),installed_before_gravity=True)
        stats=self.stats=dict(**assignment,run=f.name,event=plan["event"],orientation=axis,
               status="COVERAGE OPEN" if devices else "INVENTORY CHECKED",errors="",
               plate_mm=" ".join(map(str,job["plate_schedule_mm"])),accepted_states="3",
               beam="3300",column="450",wall="3200",coupling_beam="100",plate="3200",pier_cuts="375",
               fvd=str(len(devices)),brace=str(len(braces)),peak_channels="2",simultaneous_shear="375",sampled_plate_channels="6")
        coverage=[dict(source="PIER",status="CHECKED")]
        self.tables={data/f"BaseShear_RoofDisplacement_{axis}.csv":[dict(time_s=t)for t in (0,.0025,plan["duration_s"])],
                     self.audit/"Summary.csv":[stats],self.audit/"Channels.csv":[{},{}],
                     self.audit/"Coverage.csv":coverage,self.audit/"Pier.csv":[dict(pier=f"X{i}@0")for i in range(375)]}
        if devices:
            self.tables[self.audit/"Devices.csv"]=[dict(tag=str(v["tag"]),member=v["source_frame"],axis=v["axis"],
                 storey=str(v["storey"]),samples="3",sign_status="UNVERIFIED",energy_sign_approved="False")for v in devices]
            coverage.append(dict(source="Device_Accepted_Step_History.csv",status="SIGN OPEN",rows=str(3*len(devices)),columns="13"))
        else:
            coverage.append(dict(source="FVD",status="ABSENT"))
        if braces:
            self.tables[self.audit/"Braces.csv"]=[dict(tag=str(v["tag"]),member=v["source"]) for v in braces]
        else:
            coverage.append(dict(source="Braces",status="ABSENT"))
        self.signed=dict(states=3,peak_matches=375,data_sha256="3"*64)
        self.audit_code=0

    def run(self):
        with ExitStack() as hooks:
            def replace(obj,k,v):
                hooks.enter_context(patch.object(obj,k,v))
            replace(trial,"read",self.files.__getitem__)
            replace(trial,"rows",self.tables.__getitem__)
            replace(trial,"write",self.files.__setitem__)
            replace(trial,"sha",lambda f:"4"*64)
            replace(trial,"check",lambda f,s:self._check(f,s))
            replace(Path,"is_file",lambda f:f in self.files or f in self.tables)
            replace(Path,"glob",lambda f,pattern:[p for p in self.tables if p.parent==f and p.match(pattern)])
            verified=hooks.enter_context(patch.object(step_cuts,"verify",return_value=self.signed))
            checked=hooks.enter_context(patch.object(Audit,"run",autospec=True,return_value=self.audit_code))
            trial.verify_result(self.job,self.target,self.folder,self.result,self.hosts,self.retained,self.receipt,self.inputs)
            assert checked.call_args.args[0].h==self.data and checked.call_args.args[1]==self.audit
            assert verified.call_args.args[0]==self.folder/"SignedCuts"
            assert verified.call_args.args[-1]==self.receipt
            return self.files[self.target/"Finished.json"]

    def _check(self,path,digest):
        assert {self.folder/"Inputs.json":self.inputs,self.folder/"SignedCuts/Receipt.json":self.receipt}[path]==digest


class ResultGate(unittest.TestCase):
    def test_all_layouts_and_directions(self):
        for layout in trial.LAYOUTS:
            for axis in ("XY","YX"):
                with self.subTest(layout=layout,axis=axis):
                    f=Window(layout,axis)
                    result=f.run()
                    self.assertEqual(result["braces"],trial.CHS[layout])
                    self.assertEqual(result["FVD"],len(trial.LEVELS.get(layout,[])))
                    self.assertEqual(result["audit_status"],f.stats["status"])
                    self.assertEqual(set(result["channels"]),{p.name for p in f.tables if p.parent==f.audit})

    def test_bad_installations_and_evidence(self):
        def bad_host(f):
            f.files[f.data/"Supplemental_FVD_Installation.json"]["removed_host_element_tags"][0]=0
        def retained_host(f):
            f.files[f.data/"Buckling_Braces.json"]["braces"][0]["tag"]=f.hosts[0]
        def wrong_cd(f):
            f.files[f.folder/"Inputs.json"]["devices"][-1]["parameters"]["Cd"]=5370
        def wrong_plate(f):
            f.stats["plate_mm"]="36 "*25
        def wrong_audit(f):
            f.stats["orientation"]="YX"
        def wrong_receipt(f):
            f.files[f.target/"Capture.json"]["receipt_sha256"]="0"*64
        def missing_device(f):
            f.tables[f.audit/"Devices.csv"]=f.tables[f.audit/"Devices.csv"][:-1]
        def failed_audit(f):
            f.audit_code=2
        def missing_forces(f):
            f.signed["peak_matches"]=374
        def missing_channel(f):
            f.tables[f.audit/"Channels.csv"].pop()
        def wrong_order(f):
            f.files[f.data/"Member_History_Index.json"]["groups"][0]["channels"].reverse()
        def incomplete_plate(f):
            f.stats["sampled_plate_channels"]="3"
        def unexpected_gap(f):
            f.tables[f.audit/"Coverage.csv"].append(dict(source="Wall",status="PARTIAL"))
        def foreign_sign(f):
            f.tables[f.audit/"Coverage.csv"][-1]["source"]="Beam"
        def false_approval(f):
            f.tables[f.audit/"Devices.csv"][0]["energy_sign_approved"]="True"
        def incorrect_brace(f):
            f.tables[f.audit/"Braces.csv"][0]["member"]="foreign"
        def changed_site(f):
            f.tables[f.audit/"Pier.csv"][2]["pier"]="other"
        for change in (bad_host,retained_host,wrong_cd,wrong_plate,wrong_audit,wrong_receipt,
                       missing_device,failed_audit,missing_forces,missing_channel,wrong_order,incomplete_plate,
                       unexpected_gap,foreign_sign,false_approval,incorrect_brace,changed_site):
            with self.subTest(condition=change.__name__):
                f=Window()
                change(f)
                with self.assertRaises(AssertionError):
                    f.run()
                self.assertNotIn(f.target/"Finished.json",f.files)

    def test_real_archived_channel_schemas(self):
        """Read real recorder schemas only. These P36 demands never enter the L5 check."""
        for layout in ("M0","M1","M2"):
            with self.subTest(layout=layout):
                audit=trial.HERE/"Audit"/f"{layout}_Kocaeli_XY"
                stats,=trial.rows(audit/"Summary.csv")
                folder=trial.BASE/"Cases"/layout/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/stats["run"]
                data=folder/"NONLINEAR_RC/XY"
                devices=trial.read(folder/"Inputs.json")["devices"]
                retained={r["tag"]:str(r["source"]) for r in trial.read(data/"Buckling_Braces.json")["braces"]}
                trial.recorder_coverage(data,audit,stats,int(stats["accepted_states"]),devices,retained)


if __name__=="__main__":
    unittest.main(verbosity=2)
