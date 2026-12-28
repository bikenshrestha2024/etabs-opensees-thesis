"""Compare with corrected 3,800 mm U800 evidence, never using former actions for sizing."""
from pathlib import Path
import csv
import math

here=Path(__file__).resolve().parent
old=here.parents[1]/"Level800"
new=here.parent

def rows(p):
    with p.open(encoding="utf-8-sig")as stream:
        return list(csv.DictReader(stream))

def data(root,path,name):
    return [r for r in rows(root/(path+".csv")) if r["layout"]==name]

def compare(root,name):
    w,=data(root,"Build/Weights",name)
    mass,=data(root,"Build/Components",name)
    h=3800 if root==old else 4000
    headers=data(root,"Plate/Headers",name)
    old_detail=[r for r in headers if r.get("variant","original")=="original"]
    assert len(old_detail)==100
    contact=data(root,"Plate/Contact",name)
    piers=data(root,"Plate/Piers",name)
    assert len(contact)==len(piers)==225
    assert all(r["model_sha256"]==w["model_sha256"]for r in [mass]+headers+piers+contact)
    trigger=max(contact,key=lambda r:float(r["effective_50pct_use"]))
    top=max(old_detail,key=lambda r:float(r["use"]))
    return dict(layout=name,storey_mm=h,beam_width_mm=800,beam_depth_mm=1000 if root==old else 1050,
         active_W_kN=w["active_Table5_kN"],D_plus_L_kN=w["full_D_L_kN"],
         **{k:mass[k]for k in ("Beams_kN","Columns_kN","Wall_concrete_kN","P36_kN","Studs_kN",
                            "CHS_kN","Receiver_kN","total_self_kN","net_plate_increment_kN")},
         header_peak=top["use"],header_peak_id=top["beam"],header_over=sum(float(r["use"])>1 for r in old_detail),
         contact_peak_pier=trigger["pier"],contact_peak_case=trigger["case"],
         contact_peak_V_kN=trigger["V_kN"],contact_50_peak=trigger["effective_50pct_use"],
         contact_50_over=sum(float(r["effective_50pct_use"])>1 for r in contact),
         Vmax_kN=max(float(r["V_kN"]) for r in piers),model_sha256=w["model_sha256"])

def main():
    result=[]
    for name in ("M0","M1","M3","M5"):
        a,b=compare(old,name),compare(new,name)
        assert a["model_sha256"]!=b["model_sha256"]
        result+= [a,b]
    with (here/"HeightComparison.csv").open("w",encoding="utf8",newline="")as stream:
        f=csv.DictWriter(stream,list(result[0]),lineterminator="\n")
        f.writeheader()
        f.writerows(result)

if __name__=="__main__":
    if not __debug__:raise ValueError("Assertions required")
    main()
