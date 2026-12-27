"""Independent connection tests. Use kN, mm and radians. No production model changes."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import openseespy.opensees as ops

HERE = Path(__file__).resolve().parent
STUDY = "Common550_CHS406x20_P36"
ES, EC = 200., 33.54102
H = 3800
FSTUD = .75 * .65 * .45 * math.pi * 19**2 / 4
EXPECTED = .6 * 1.1 * .345 * 36
POINTS = (25, 100, 400)  # trial kN/mm per connector, deliberately uncalibrated


def check(ok, why):
    if not ok:
        raise ValueError(why)


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Pair:
    """Replay the same command list in the Python and native Tcl engines."""

    def __init__(self, exe, work):
        self.exe, self.work = exe, work
        self.actions = []
        self.queries = []
        self.results = []
        self.errors = []

    def add(self, name, *args):
        self.actions.append((name, args))

    def ask(self, name, *args):
        self.queries.append((name, args))

    def evaluate(self, label, steps=(1.,)):
        self.actions.extend([
            ("constraints", ("Transformation",)), ("numberer", ("RCM",)),
            ("system", ("BandGeneral",)), ("test", ("NormDispIncr", 1.e-10, 50, 0)),
            ("algorithm", ("Newton",)), ("integrator", ("LoadControl", 1.)),
            ("analysis", ("Static",))])
        def command(name, args):
            return " ".join(map(str, [name, *args]))
        lines = ['wipe', 'set out [open response.txt w]']
        pattern = False
        for name, args in self.actions:
            if pattern and name not in ("load", "eleLoad"):
                lines.append("}")
                pattern = False
            lines.append(command(name, args) + (" {" if name == "pattern" else ""))
            if name == "pattern":
                pattern = True
        queries = " ".join("[" + command(n, a) + "]" for n, a in self.queries)
        try:
            ops.wipe()
            for name, args in self.actions:
                getattr(ops, name)(*args)
            for inc in steps:
                lines.extend([f"integrator LoadControl {inc}", 'if {[analyze 1] != 0} {exit 3}',
                              "reactions", "puts $out [list " + queries + "]"])
                ops.integrator("LoadControl", inc)
                check(ops.analyze(1) == 0, label + " failed in Python")
                ops.reactions()
                self.results.append([getattr(ops, n)(*a) for n, a in self.queries])
        finally:
            ops.wipe()
        lines.extend(["close $out", "wipe"])
        path = self.work / (label + ".tcl")
        path.write_text("\n".join(lines)+"\n", encoding="ascii")
        proc = subprocess.run([str(self.exe), path.name], cwd=self.work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=60)
        check(proc.returncode == 0, str((proc.returncode,proc.stdout[-700:])))
        native = np.loadtxt((self.work / "response.txt").read_text().replace("{","").replace("}","").splitlines(), ndmin=2)
        py = np.array(self.results)
        check(py.shape == native.shape and np.isfinite(py).all() and
              np.allclose(native, py, rtol=1e-7, atol=2e-7), f"{label} engine mismatch")
        return py, np.max(abs(native - py))


def strip(w, grid, k, factor, pair, refine=1):
    """Pure shear panel. Top force into P36, both leaves restrained below, steel free below."""
    heights = [0, *sorted(grid), H]
    check(0 < heights[1] and heights[-2] < H, "connector outside panel")
    heights = [a+(b-a)*i/refine for a,b in zip(heights,heights[1:]) for i in range(refine)] + [H]
    n = len(heights)
    matrix = np.zeros((3*n, 3*n))
    def spring(i, j, rate):
        matrix[i, i] += rate
        matrix[j, j] += rate
        matrix[i, j] -= rate
        matrix[j, i] -= rate
    def node(layer, station):
        return 1 + 2*(layer*n+station)
    cmd = pair.add
    cmd("model", "basic", "-ndm", 3, "-ndf", 6)
    for layer, (e, nu, t) in enumerate([(ES, .3, 36), (factor*EC, .2, 282), (factor*EC, .2, 282)]):
        cmd("section", "ElasticMembranePlateSection", layer+1, e, nu, t, 0.)
        for i, z in enumerate(heights):
            a = node(layer, i)
            base = layer > 0 and i == 0
            for j in (0, 1):
                cmd("node", a+j, j*w, z, 0.)
                cmd("fix", a+j, int(base), 1, 1, 1, 1, 0)
            if not base:
                cmd("equalDOF", a, a+1, 1)
            if i:
                cmd("element", "ShellMITC4", 1+layer*n+i, a-2, a-1, a+1, a, layer+1)
                spring(layer*n+i-1, layer*n+i, e*t*w/(2*(1+nu)*(z-heights[i-1])))
    for i, z in enumerate(heights[1:-1], 1):
        if not grid[z]:
            continue
        cmd("uniaxialMaterial", "Elastic", i, grid[z]*k)
        for layer in (1, 2):
            cmd("element", "zeroLength", 10000+layer*n+i, node(0,i), node(layer,i),
                "-mat", i, "-dir", 1)
            spring(i, layer*n+i, grid[z]*k)
    cmd("timeSeries", "Linear", 1)
    cmd("pattern", "Plain", 1, 1)
    cmd("load", node(0,n-1), 1., 0., 0., 0., 0., 0.)
    for L in range(3):
        for i in range(n):
            pair.ask("nodeDisp", node(L,i), 1)
    for L in (1, 2):
        for j in (0,1):
            pair.ask("nodeReaction", node(L,0)+j, 1)
    sol, delta = pair.evaluate(f"wall_{w}_{k}_{factor}_{refine}")
    active = np.delete(np.arange(3*n), [n, 2*n])
    rhs = np.zeros(3*n)
    rhs[n-1] = 1.
    ref = np.linalg.solve(matrix[np.ix_(active,active)], rhs[active])
    err = max(abs(sol[0,active]-ref))/max(abs(ref))
    check(err < .005 and abs(sum(sol[0,-4:])+1.) < 1.e-7, ("wall equilibrium", err))
    u = sol[0,:3*n].reshape(3,n)
    slip = u[0,1:-1]-u[1,1:-1]
    peak = max((i for i,z in enumerate(heights[1:-1]) if grid[z]), key=lambda i:abs(slip[i]))
    per_unit = float(abs(slip[peak])*k)
    stations = sum(grid.values())
    check(abs(2*sum(k*v*grid[z] for z,v in zip(heights[1:-1],slip))-1) < 1.e-7, "transfer lost")
    return dict(width_mm=w, refine=refine, modifier=factor, k_kN_mm=k, studs_both=2*stations,
                peak_row_mm=heights[1+peak], kN_per_kN=per_unit,
                peak_over_mean=2*stations*per_unit, uniform_use=w*EXPECTED/(2*stations*FSTUD),
                peak_use_upper=w*EXPECTED*per_unit/FSTUD, first_shank_limit_kN=FSTUD/per_unit,
                slip_per_1000kN_mm=1000*per_unit/k,
                rel_error_strip=err, engine_max_diff=delta)

def grids(file):
    union = {}
    by_width = {}
    data = load(file)
    check(len(data) == len(set(r["pier"] for r in data)) == 225, "missing or duplicate piers")
    for r in data:
        width = int(r["zone"])*5
        cols = list(map(int, r["grid_x"].split()))
        zs = list(map(int, r["grid_z"].split()))
        omit = {tuple(map(int, v.split("/"))) for v in r["omit_each_face"].split()}
        pts = {(i,j) for i in cols for j in zs} - omit
        check(len(pts)*2 == int(r["studs_retained"]), "grid count")
        union[width] = pts & union.get(width, pts)
        by_width.setdefault(width, []).append((r, pts))
    return union, by_width


def run_wall(exe, folder, masks, plate):
    u, all_piers = grids(masks)
    print("Common reversible locations", {w:len(v) for w,v in u.items()})
    rows = []
    envelopes = load(plate/"SectionEnvelopes.csv")
    for w, locs in u.items():
        # Use the actual least populated field for a reproducible trial.
        row, pts = min(all_piers[w], key=lambda x: (len(x[1]), x[0]["pier"]))
        for factor in (.5,.7):
            for k in POINTS:
                for refine in (1,2):
                    line = strip(w, Counter(j for i,j in pts), k, factor, Pair(exe,folder), refine)
                    line["pier"] = row["pier"]
                    rows.append(line)
    table(folder.parent/"WallCases.csv", rows)
    print("Max relative deviation",max(a["rel_error_strip"] for a in rows))
    comparison = []
    for r in envelopes:
        if r["component"] != "V_in_kN" or r["state"] not in ("ULS","SLS"):
            continue
        w = int(r["L_mm"])
        for row in rows:
            if (row["width_mm"] != w or row["refine"] != 2
                or row["modifier"] != (.5 if r["state"]=="ULS" else .7)):
                continue
            V = abs(float(r["signed_value"]))
            comparison.append(dict(layout=r["layout"], method=r["method"], state=r["state"],
                                   member=r["member"], width_mm=w, cut_band_mm=r["cut_band_mm"],
                                   applied_total_kN=V, k_kN_mm=row["k_kN_mm"],
                                   slip_mm=row["slip_per_1000kN_mm"]*V/1000,
                                   shank_probe=V/row["first_shank_limit_kN"], trial_pier=row["pier"]))
    check(len(comparison)==525, "incomplete cut envelopes")
    table(folder.parent/"WallEnvelope.csv",comparison)

def brace(pair, L, K, label):
    """Shortened elastic tube and two reversible pin-seat springs in the local axial direction."""
    # Pin-to-shoulder compliance, bearing and fit flexibility are lumped in K per end.
    A = math.pi*386.4*20
    cmd = pair.add
    cmd("model","basic","-ndm",2,"-ndf",2)
    for i, s in enumerate([0.,0.,L,L],1):
        cmd("node",i,s,0.)
        cmd("fix",i,int(i==1),1)
    cmd("uniaxialMaterial","Elastic",1,ES)
    cmd("element","truss",1,2,3,A,1)
    cmd("uniaxialMaterial","ElasticMultiLinear",2,"-strain",-50.,-.5,0.,.5,50.,
        "-stress",-49.505*K,-.005*K,0.,.005*K,49.505*K)
    for i,a,b in [(2,1,2),(3,3,4)]:
        cmd("element","zeroLength",i,a,b,"-mat",2,"-dir",1)
    cmd("timeSeries","Linear",1)
    cmd("pattern","Plain",1,1)
    cmd("load",4,1000.,0.)
    for i in (2,3,4):
        pair.ask("nodeDisp",i,1)
    pair.ask("nodeReaction",1,1)
    states = np.array([0., .001, .02,.2,1.,3.,6.,1.,.002,0.,-.002,-1.,-3.,-6.,-.02,0.])
    result, delta = pair.evaluate(label, np.diff(states))
    records = []
    for i,(F,(a,b,c,R)) in enumerate(zip(states[1:]*1000,result),1):
        seat = F/(.01*K) if abs(F)<=.005*K else math.copysign(.5+(abs(F)-.005*K)/K,F)
        chk = max(abs(a-seat),abs(c-b-seat),abs(b-a-F*L/(ES*A)))
        check(chk < 1.e-6 and abs(R+F)<1.e-6, "pin displacement or reaction")
        records.append(dict(case=label,free_CHS_mm=L, K_end_kN_mm=K,step=i,F_kN=F,
                            seat_mm=a,CHS_mm=b-a,total_mm=c,R_kN=R,engine_max_diff=delta))
    return records


def girder(pair,H,V,share,label):
    """One steel receiver beam carrying a fraction of a pair of brace reactions."""
    # Local x to right and z up. No RC parallel load path or steel self-weight here.
    d,b,f,t,L = 1500.,250.,95.,70.,6000.
    A = b*d-(b-2*t)*(d-2*f)
    I = (b*d**3-(b-2*t)*(d-2*f)**3)/12
    Av = 2*t*(d-2*f)
    G = ES/(2*1.3)
    cmd = pair.add
    cmd("model","basic","-ndm",2,"-ndf",3)
    for i in (1,2,3):
        cmd("node",i,(i-1)*L/2,0.)
    cmd("fix",1,1,1,0)
    cmd("fix",3,0,1,0)
    cmd("geomTransf","Linear",1)
    for i in [1,2]:
        cmd("element","ElasticTimoshenkoBeam",i,i,i+1,ES,G,A,I,Av,1)
    cmd("timeSeries","Linear",1)
    cmd("pattern","Plain",1,1)
    h,v = H*share,V*share
    cmd("load",2,h,v,-890*h)
    for i in (1,3):
        pair.ask("nodeReaction",i,1)
        pair.ask("nodeReaction",i,2)
    for i in (1,2,3):
        pair.ask("nodeDisp",2,i)
    sol,delta = pair.evaluate(label,[1.,-2.,1.])
    r,s,u,w,dx,dz,rot=sol[0]
    e=max(abs(s+v/2+890*h/L),abs(w+v/2-890*h/L),abs(r+h),abs(u))
    ref=v*(L**3/(48*ES*I)+L/(4*G*Av))
    check(e<1e-6 and abs(ref-dz)<1e-6 and np.max(abs(sol[0]+sol[1]))<1.e-6
          and max(abs(sol[2]))<1.e-6, "receiver equilibrium")
    return dict(case=label,H_kN=H,V_kN=V,share=share,left_x=r,left_z=s,right_z=w,
                dx_mm=dx,dz_mm=dz,theta_rad=rot,balance_error_kN=e,engine_max_diff=delta)


def run_ends(exe, work, receiver):
    legs = load(receiver/"Legs.csv")
    check(len({(r["layout"],r["brace"]) for r in legs})==len(legs)==296,"leg IDs")
    lengths = sorted({float(r["multi_free_mm"]) for r in legs})
    pins = [r for i,l in enumerate(lengths) for k in [1000,5000,20000]
            for r in brace(Pair(exe,work),l,k,f"pin_{i}_{k}")]
    table(work.parent/"PinCycles.csv", pins)
    sets = load(receiver/"Girders.csv")
    beams = []
    for i,r in enumerate(sets):
        if float(r["q"]) != .7 or float(r["left"])<=0:
            continue
        beams.append(girder(Pair(exe,work),float(r["H"]),float(r["V"]),.70,"box_"+str(i)))
    check(len(beams)==5,"signed pairs")
    table(work.parent/"Receiver.csv",beams)
    print("Cyclic pin histories",len(pins)//15,"Receivers",len(beams))

if __name__=="__main__":
    if len(sys.argv)!=5:
        raise SystemExit("Usage: components_test.py OpenSees.exe TransferReview Plate fresh-output-directory")
    exe,review,plates,out=map(lambda a:Path(a).resolve(),sys.argv[1:])
    check(not out.exists(),"Use an unused output folder.")
    work=out/"Tcl"
    work.mkdir(parents=True)
    run_ends(exe,work,review/"Receiver")
    run_wall(exe,work,review/"Rebar/Pier_masks.csv",plates)
    (out/"Engines.json").write_text(json.dumps(dict(
        openseespy=ops.version(),native_sha256=digest(exe),
        masks=digest(review/"Rebar/Pier_masks.csv"),
        legs=digest(review/"Receiver/Legs.csv"),girders=digest(review/"Receiver/Girders.csv"),
        envelopes=digest(plates/"SectionEnvelopes.csv"),
        generated_tcl=len(list(work.glob("*.tcl"))),scope="Isolated component tests only"),indent=2)+"\n")
