"""Cross-check recorded P36 quantities and case coverage without a solver.

Run with --actions after generation of all member and pier design tables.
Support geometry, material testing and independent design approval stay open.
"""
from math import pi,isclose,isfinite
from pathlib import Path
from collections import Counter,defaultdict
import csv,sys

root=Path(__file__).resolve().parent

def read(name):
    with (root/(name+".csv")).open(encoding="utf-8-sig",newline="")as f:
        return list(csv.DictReader(f))

def inventory():
    m=read("Mass")
    expected={r["pier"]:r for r in m}
    assert len(m)==len(expected)==225 and sum(int(r["shanks"])for r in m)==239320
    assert Counter(int(r["height_mm"])for r in m)=={2500:150,4000:75}
    force=lambda r:float(r["net_kN"])
    tot=sum(map(force,m))
    assert isclose(tot,629.5399099038973,rel_tol=1e-9)
    for name,size in (("NodeMass",2550),("ShellMass",1100)):
        table=read(name)
        assert len(table)==size and len({(r["pier"],r.get("nodes",r.get("node")))for r in table})==size
        sums=defaultdict(float)
        for r in table:
            assert force(r)>0
            sums[r["pier"]]+=force(r)
        assert set(sums)==set(expected)
        assert all(isclose(f,force(expected[k]),abs_tol=1e-9)for k,f in sums.items())
    for r in read("Grid"):
        n=sum(r[k].count("1")for k in ("minus","plus"))
        assert n==int(expected[r["pier"]]["shanks"])
        volume=n*pi/4*(19**2*150+32**2*10)*1e-9
        assert isclose(volume*(7.85*9.81-24.992618),force(expected[r["pier"]]))
    for name,size in (("Seats",400),("Grid",225),("GridAudit",225),("Panel",1800),
                      ("Transfer",900),("Slip",1350),("UpperBand",150),("Edges",18),("Buckling",225)):
        assert len(read(name))==size,name
    assert all(float(r["min_box_gap_mm"])>25 for r in read("Seats"))
    assert all(float(r["residual_kN"])<1.e-6 for r in read("Transfer"))
    assert all((r["status"]=="NO_COLLECTIVE_EQUILIBRIUM")== (float(r["group_index"])>=1)for r in read("Slip"))
    print("225 panels, 239320 studs, 400 seat projections checked")

def actions():
    digests={}
    for name,n in (("Headers",200),("Piers",225),("Contact",225),("Sources",49)):
        rows=read(name)
        assert Counter(r["layout"] for r in rows)=={"M0":n,"M1":n,"M3":n,"M5":n}
        for r in rows:
            digest=r["model_sha256"]
            assert len(digest)==64 and int(digest,16)>0
            assert digests.setdefault(r["layout"],digest)==digest
            if name=="Headers":
                assert isclose(float(r["use"]),float(r["required_mm2"])/float(r["provided_mm2"]))
                assert isclose(float(r["V_or_2M_over_L_kN"]),max(float(r["V_kN"]),float(r["M_kNm"])))
            if name=="Contact":
                assert isclose(float(r["effective_50pct_use"])*75,float(r["required_contact_mm"]))
                assert not r["residual_kN"] or float(r["residual_kN"])<1e-6
    assert len(set(digests.values()))==4
    anch=read("Anchorage")
    assert len(anch)==400 and all(int(r["height_open_mm"])==2500 for r in anch)
    assert {(r["beam"],r["station_mm"],r["variant"])for r in anch}=={
        (r["beam"],r["station_mm"],r["variant"])for r in read("Seats")}
    print("Four layouts, 196 cases, 900 pier instances and 400 coupling beams per schedule checked")

if __name__=="__main__":
    if not __debug__:raise ValueError("Assertions required")
    inventory()
    if "--actions" in sys.argv:actions()
