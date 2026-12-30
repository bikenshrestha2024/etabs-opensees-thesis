"""S1 column comparison on fixed actions. No changes to a model, worker or site.

[REF docs/source/docs/validation/20261230_REVIEW52/base52.py.md]
"""
import argparse
import csv
import math
from pathlib import Path
import shutil
import columns52 as previous
from columns52 import audit, np, psutil, rc, PUBLIC
from components.nbc105 import reinforcement_design as rd

SIZES = (1300, 1400, 1500, 1600, 1650, 1700)


def ring(size):
    """Move the 1,700 mm reference perimeter to the same edge distance at each side length."""
    pts = rc.ring(56)
    if size != 1700:
        factor = (size/2 - 76) / (850 - 76)
        pts = [(round(x*factor, 7), round(y*factor, 7), area) for x, y, area in pts]
    assert len(pts) == 56 and sum(math.isclose(a, math.pi*20**2) for _,_,a in pts) == 44
    assert all(math.isclose(max(abs(y),abs(z)), size/2-76) for y,z,_ in pts)
    return rc.section(size, pts)


def spans(outputs, axial=False):
    """One common T1 M5 model, 30 S1 beams, 30 S12 beams and 56 receivers."""
    geometry = audit.read(outputs / "OutriggerBeams/T1/Cases/M5/OpenSees_Complete_Model_Data_V118.json",
                          "d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d")
    path = PUBLIC / "T1_NBC/Receivers.csv"
    audit.sha(path, "0f4d7255912f61b190a788f05f7c9e253add6098a7c7ae03e02cdae17b7a4ded")
    receivers = {r["beam"]:r for r in audit.rows(path)}
    sets = {"s1": [], "s12": [], "receiver": []}
    beam_limits = {s:[] for s in range(1,26)}
    for span in rd.beam_zones(geometry):
        beam = span["beam"]
        first = geometry["frames"][span["segments"][0]]
        z = geometry["nodes"][str(first["nodes"][0])][2]
        storey = round(z/4)
        assert math.isclose(z, 4*storey-.2*(storey>=13)-.2*(storey==25))
        width = span["half_width_m"]
        assert set(width) <= {0.,.65} and .65 in width
        length = round(1000*(span["end_m"]-span["start_m"]))
        depth = round(first["physical_depth_m"]*1000)
        cap = 2*(length-4*depth)/width.count(.65)
        beam_limits[storey].append((cap,beam,depth))
        if beam in receivers:
            key = "receiver"
            assert z == {13:51.8,25:99.6}[int(receivers[beam]["storey"])]
        elif z in (4.,48.):
            key = "s1" if z == 4 else "s12"
        else:
            continue
        clear = length-650*width.count(.65)
        if key == "receiver":
            assert math.isclose(clear/1000, float(receivers[beam]["clear_m"])) and depth == 1150
        sets[key].append((length, width.count(.65), depth))
    assert [len(v) for v in sets.values()] == [30,30,56]
    assert all(len(v)==30 for v in beam_limits.values())
    if axial:
        return beam_limits
    result = {}
    for size in SIZES:
        row = {}
        for label, beams in sets.items():
            clear = [length - ends*size/2 for length,ends,_ in beams]
            margin = [v/4 - beam[2] for v,beam in zip(clear,beams,strict=True)]
            row[label+"_clear_mm"] = min(clear)
            row[label+"_depth_margin_mm"] = min(margin)
            row[label+"_depth_over"] = sum(v < 0 for v in margin)
        result[size] = row
    return result


def forces(outputs, case, sizes):
    tags, group, cages, full, peaks, fields, matrix, sel, data, start, _ = previous.load(outputs, case)
    assert all(np.isfinite(matrix).ravel())
    ident = {k: case[k] for k in ("job","variant","layout","event","axis")}
    items = {size:[] for size in sizes}
    other = []
    for j,(tag,name) in enumerate(zip(group["tags"],group["members"],strict=True)):
        floor = 1+full["storey_of"][str(tag)]
        assert tags[tag]["member"] == name and fields[1+j] == f"C{name}_S{floor}_N_kN"
        n = matrix[:,j+1]
        if floor != 1:
            other.append((max(n)/(.4*45*1300**2/1000),floor,name))
            continue
        source = tags[tag]["matched_id"]
        registered = cages[source]
        assert registered.bars in (48,56)
        ns = -data[:,j,group["channels"].index("N")].astype(float)
        np.testing.assert_allclose(n[sel],ns,rtol=1.e-6,atol=1.e-4)
        for k,end in enumerate("IJ"):
            my,mz = [data[:,j,group["channels"].index(f"M{d}_{end}")].astype(float) for d in "YZ"]
            y,z = peaks[2,j,k,4:6]*1.00001+.0001
            assert max(abs(my)) <= y and max(abs(mz)) <= z
            for size,candidate in sizes.items():
                # The baseline keeps the actual 14 mixed cages and four 48-bar cages.
                cage = candidate if size > 1300 else registered
                u, off = rc.evaluate(cage,ns,my,mz,4000)
                assert not off.any() and np.isfinite(u).all()
                upper = np.maximum(rc.evaluate(cage,n,y,z,4000)[0], rc.evaluate(cage,n,0.,0.,4000)[0])
                assert np.isfinite(upper).all() and np.all(u <= upper[sel]+1.e-5)
                upper[sel] = np.maximum(upper[sel], u)
                items[size].append(dict(column=name,end=end,bars=cage.bars,pct=100*cage.area/size**2,
                                        sample_max=max(u),sample_s=start+matrix[sel[u.argmax()],0],above=int((u>1).sum()),
                                        bound=max(upper),compression=max(n),compression_s=start+matrix[n.argmax(),0]))
    assert len(other) == 432
    for size,rows in items.items():
        assert len(rows) == 36 and len({q["column"] for q in rows}) == 18
        assert sum(q["bars"]==56 for q in rows) == (28 if size==1300 else 36)
        s,b,n = [max(rows,key=lambda q:q[key]) for key in ("sample_max","bound","compression")]
        limit = .4*45*size**2/1000
        yield dict(ident,size_mm=size, cage="Installed" if size==1300 else "12Ø36 + 44Ø40 ring",
                   min_pct=min(q["pct"] for q in rows),max_pct=max(q["pct"] for q in rows),
                   samples=len(sel),states=len(matrix),sample_max=s["sample_max"],column=s["column"],end=s["end"],
                   sample_s=s["sample_s"],samples_over=sum(q["above"] for q in rows),
                   upper_bound=b["bound"],bound_column=b["column"],bound_end=b["end"],
                   ends_over_bound=sum(q["bound"]>1 for q in rows),
                   axial_ref=n["compression"]/limit,axial_column=n["column"],compression_kN=n["compression"],
                   compression_s=n["compression_s"],axial_limit_kN=limit,
                   columns_over_axial=sum(q["compression"]>limit for q in rows if q["end"]=="I"),
                   other_axial_ref=max(other)[0],other_storey=max(other)[1],other_column=max(other)[2],
                   other_over_axial=sum(x[0]>1 for x in other))


def axial_profile(outputs, dest):
    """Absolute compression reference per storey. No stepwise taper is applied or proposed."""
    path = dest / "BaseAxial52.csv"
    assert not path.exists()
    limits = spans(outputs, axial=True)
    peaks = {s:[] for s in limits}
    for case in previous.sources(outputs):
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        target = outputs / previous.LOCATIONS[case["variant"]] / "Runs" / case["job"]
        receipt = audit.read(target/"Finished.json",case["finished_sha256"])
        identity = audit.read(target/"Identity.json",receipt["identity_sha256"])
        plan = identity["job"]["plan"]
        assert identity["job"]["id"] == case["job"] and plan["orientation"] == case["axis"]
        data = target / receipt["run"] / "NONLINEAR_RC" / case["axis"]
        full = audit.read(data/"Full_Recorder_Index.json")
        group, = [row for row in full["native"] if row["file"]=="Column_Peak_Local_Force.out"]
        forces = np.loadtxt(data/group["file"]).reshape(3,450,2,6)
        with (data/"Column_Axial_History.csv").open(encoding="utf-8-sig") as stream:
            keys = next(csv.reader(stream))
            a = np.loadtxt(stream,delimiter=",")
        assert a.shape == (int(case["states"]),451) and np.isfinite(a).all()
        assert a[0,0]==0 and np.all(np.diff(a[:,0])>0) and math.isclose(a[-1,0],plan["duration_s"])
        assert len(group["tags"])==len(set(group["source"]))==450
        for j,(tag,member) in enumerate(zip(group["tags"],group["source"],strict=True)):
            floor = full["storey_of"][str(tag)]+1
            assert keys[j+1]==f"C{member}_S{floor}_N_kN"
            k = int(a[:,j+1].argmax())
            load = a[k,j+1]
            assert math.isclose(load,forces[1,j,0,0],rel_tol=1.e-6,abs_tol=1.e-4)
            peaks[floor].append((load,member,case["job"],plan["start_s"]+a[k,0]))
    records = []
    for floor, rows in peaks.items():
        assert len(rows)==162 and len({(q[1],q[2]) for q in rows})==162 and len({q[1] for q in rows})==18
        compression, column, job, time = max(rows)
        side = math.sqrt(1000*compression/(.4*45))
        trial = math.ceil(side/50)*50
        cap, beam, depth = min(limits[floor])
        records.append(dict(storey=floor,column=column,job=job,record_s=time,compression_kN=compression,
                            axial_ref=side**2/1300**2,columns_over=len({m for n,m,_,_ in rows if n>.4*45*1300**2/1000}),
                            min_side_mm=side,ceil_50_mm=trial,t1_cap_mm=cap,beam=beam,depth_mm=depth,
                            margin_mm=cap-trial,t1_conflicts=sum(q[0]<trial for q in limits[floor])))
    with path.open("x",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(records[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--axial-only", action="store_true", help="Export all-storey reference, skip the S1 sizing review.")
    args = parser.parse_args()
    outputs, dest = args.outputs.resolve(), args.destination.resolve()
    if args.axial_only:
        assert not dest.is_relative_to(outputs / "OutriggerBeams")
        axial_profile(outputs,dest)
        raise SystemExit(0)
    path = dest / "BaseOptions52.csv"
    assert not dest.is_relative_to(outputs / "OutriggerBeams") and not path.exists()
    prior = audit.rows(dest / "ColumnOptions52.csv")
    assert {r["storey"] for r in prior if r["bars"]=="56" and float(r["upper_bound"])>1} == {"1"}
    geometry = spans(outputs)
    sections = {b: ring(b) if b>1300 else None for b in SIZES}
    rows = []
    for case in previous.sources(outputs):
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        rows.extend(dict(row, **geometry[row["size_mm"]]) for row in forces(outputs,case,sections))
    assert len(rows)==len({(r["job"],r["size_mm"]) for r in rows})==54
    for size in SIZES:
        trials = [r for r in rows if r["size_mm"] == size]
        print(size, *(max(r[k] for r in trials) for k in ("sample_max","upper_bound","axial_ref","other_axial_ref")), geometry[size])
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
