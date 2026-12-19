import csv
import gzip
import json
from pathlib import Path
import pytest

from tools.kobe_recovery import m6_wall405_replay as replay
from tools.kobe_recovery.m6_joint_report import jamb_rows
from tools.kobe_recovery.m6_joint_checks import digest


def test_signed_vertical_force_uses_sum_of_all_boundary_panels():
    observed={2.32:dict(force_kN_owner=18663,force_kN_dof=3,force_kN_signed=-9.,max_force_kN=9.)}
    events={p:[dict(time=2.32,force_change_XZ_kN={"18663":[1,v]})] for p,v in ((118473,12),(118474,-3))}
    row,=replay.compare(observed,events)
    assert row["difference_kN"]==0 and len(row["panels"])==2
    observed[2.32]["force_kN_signed"]=9
    assert replay.compare(observed,events)[0]["difference_kN"]==18
    observed[2.32]["force_kN_dof"]=1
    assert not replay.compare(observed,events)


def test_accept_only_time_aligned_exact_channels(tmp_path:Path):
    (tmp_path/"Committed_Iterations.csv").write_text("time_s\n0.01\n0.02\n")
    with gzip.open(tmp_path/"Native_Panel_405.csv.gz","wt",newline="") as f:
        w=csv.writer(f)
        w.writerow(["time_s","group","tag","response","value"])
        for time in [0.01,0.02]:
            for i in range(56):
                n=i-24
                if i==55 and time==0.02:n-=1
                w.writerow([time,"WALL_405_PANEL",1,"native_section_deformation_"+str(n),n])
    times,v,_=replay.read_history(tmp_path,0.01,[1])
    assert times==[0.01] and v[1][0]==list(range(32))
    with pytest.raises(ValueError,match="out of order"):
        replay.read_history(tmp_path,0.02,[1])
    with pytest.raises(ValueError,match="committed"):
        replay.read_history(tmp_path,0.015,[1])


def test_no_partial_or_modified_cut_comparison(tmp_path):
    folder=tmp_path/"Jambs"
    folder.mkdir()
    for name in ["both","original"]:
        for split in [1,2]:
            f=folder/f"{name}_{split}.csv"
            f.write_text(str(split))
            r=dict(model="abc",csv_sha256=digest(f),node=123,fit=name,split=split,level=1,motion="sha",end=2.9,accepted=2.9,retries=0,peak={"free_kN":0.00004},unreliable=False)
            f.with_suffix(".json").write_text(json.dumps(r))
        if name=="both":
            with pytest.raises(ValueError,match="Missing"):jamb_rows(tmp_path,"abc",{})
    assert len(jamb_rows(tmp_path,"abc",{}))==4
    f.write_text("modified")
    with pytest.raises(ValueError,match="differs"):jamb_rows(tmp_path,"abc",{})


def test_reject_changed_recovery_study(tmp_path):
    from tools.kobe_recovery.m6_recovery_report import experiments
    folder=tmp_path/"Slab"
    folder.mkdir()
    r={"inputs":{"model/OpenSees_Complete_Model_Data_V118.json":"expected"},"cases":{"rows":0,"sha256":"bad checksum"}}
    (folder/"Checks.json").write_text(json.dumps(r))
    with pytest.raises(ValueError,match="Mismatched floor"):
        experiments(tmp_path,"other",{})
    (folder/"Cases.csv").write_text("a,b,c\n")
    with pytest.raises(ValueError,match="Changed experiment"):
        experiments(tmp_path,"expected",{})


def test_private_recovery_comparison_if_available():
    import os
    from tools.kobe_recovery.m6_recovery_report import experiments
    if not os.environ.get("M6_OPENING_ROOT"):
        pytest.skip("No private M6 histories")
    d=Path(os.environ["M6_OPENING_ROOT"])/"Load_Path"
    if not (d/"Slab/Checks.json").is_file():
        pytest.skip("Missing private opening data")
    model=digest(d/"SharedPair/XY/model/OpenSees_Complete_Model_Data_V118.json")
    result=experiments(d,model,{})
    regular,=[r for r in result["unit"] if r[:2]==["regular","perimeter"]]
    assert regular[4]==pytest.approx(24.935,abs=.002)
    assert len(result["scheme"])==8
    zero,changed=result["acceleration"]
    assert changed[1]<zero[1] and changed[3]>zero[3]
