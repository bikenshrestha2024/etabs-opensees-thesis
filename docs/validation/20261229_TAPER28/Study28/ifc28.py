"""Reproduce the Desktop coordination exports. Run from the checkout with an empty output folder."""
from collections import Counter
from pathlib import Path
import csv, hashlib, json, math, os, re, sys
import numpy as np
sys.path.insert(0, str(Path.cwd()))
from components.ui import r90_revit as r
from components.ui.assignment_geometry import read_snapshot, LEVELS

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, rows):
    with path.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def parts(data, layout, stack, schedule):
    for frame in data["frames"] + data["panels"]:
        key, kind, level = frame["object_id"], frame["kind"], frame["storey"]
        c = np.array(frame["centre"])
        size = np.array(frame["size"])
        if kind == "WALL":
            normal = int(size[1] < size[0])
            assert math.isclose(size[normal], .6) and math.isclose(size[2], LEVELS[level-1])
            thickness = stack[level-1]
            assert 0 < thickness < 600
            size[normal] = thickness/1000
            yield r.Part("PLATE", "P-"+key, level, f"Steel {thickness} mm", (r.box(c,size),))
            size[normal] = (600-thickness)/2000
            gap = np.eye(3)[normal]*(600+thickness)/4000
            skins = tuple(r.box(c + s*gap,size) for s in (-1,1))
            assert math.isclose(2*size[normal]+thickness/1000,.6)
            yield r.Part(kind,"W-"+key,level,f"RC 2x{(600-thickness)/2:g} mm",skins)
            schedule.append(dict(storey=level,pier=key,width_mm=round(size[1-normal]*1000),
                                 height_mm=round(size[2]*1000),plate_mm=thickness,
                                 net_rc_mm=600-thickness,face_mm=(600-thickness)/2,
                                 source_objects=frame["source"]))
        else:
            name = "x".join(str(round(d*1000)) for d in size) + " mm XYZ"
            yield r.Part(kind, kind+"-"+key, level, name, (r.box(c,size),))
    for leg in data["layouts"][layout]["legs"]:
        a,b = np.array(leg["a"]), np.array(leg["b"])
        length = math.dist(a,b)
        assert math.isclose(length,math.hypot(3,3.8)) and leg["storey"] in (13,25)
        axis = (b-a)/length
        transverse = np.cross(r.Z,axis)
        transverse /= np.linalg.norm(transverse)
        if leg["kind"] == "FVD":
            bodies = r.brace_bodies(a,b,transverse,True,(.09,.014))
            kind = "FVD"
            name = "Cd5200 alpha0.4 AXIS ONLY"
        else:
            assert leg["kind"]=="CHS"
            bodies = (r.Solid(tuple((a+b)/2),(.4064,.4064,length),tuple(axis),tuple(transverse),.020),)
            kind = "BRACE"
            name = "CHS 406.4x20 mm"
        yield r.Part(kind,kind+"-"+leg["object_id"],leg["storey"],name,bodies)

def export(target):
    target.mkdir(exist_ok=False,parents=True)
    data = read_snapshot()
    register = []
    stacks = {"P36": [36]*25,"Taper17":[55,55,45,45]+[36]*21,
              "Preview50":[55,55,50,45,40]+[36]*20}
    for profile, stack in stacks.items():
        for i in range(7):
            layout = f"M{i}"
            tag = profile+"_"+layout
            schedule = []
            model = r.Ifc(tag,storey_height_m=LEVELS)
            counts = Counter()
            ids = set()
            for p in parts(data,layout,stack,schedule):
                guid = model.add(p)
                assert guid not in ids
                ids.add(guid)
                counts[p.kind]+=1
            assert counts == Counter({**r.FIXED_COUNTS,"BRACE":[0,20,0,56,36,112,72][i],"FVD":[0,0,20,0,20,0,40][i]})
            text = model.finish().replace(f"R90_{tag}_P25.ifc",tag+".ifc").replace("OpenSees R90 geometry","OpenSees Depth650 geometry").replace("'R90'","'Depth650'").replace("R90 "+tag,tag)
            assert "P25.ifc" not in text and "R90 " not in text
            entities = re.findall(r"^#(\d+)\s*=",text,re.M)
            assert len(entities)==len(set(entities)) and set(re.findall(r"#(\d+)",text))==set(entities)
            assert text.count("IFCPLATE(")==text.count("IFCWALL(")==225
            assert text.count("IFCBUILDINGSTOREY(")==25
            file = target/(tag+".ifc")
            file.write_bytes(text.encode("ascii"))
            schedule.sort(key=lambda x:(x['storey'],x['pier']))
            if i==0:
                shared=schedule
                write(target/(profile+"_plates.csv"),schedule)
            assert shared==schedule and len(set(x['pier'] for x in schedule))==225
            meta = data["layouts"][layout]
            register.append(dict(profile=profile,layout=layout,file=file.name,objects=len(ids),
                chs=counts["BRACE"],fvd=counts["FVD"],piers=225,steel_m3=round(sum(
                s["width_mm"]*s["height_mm"]*s["plate_mm"] for s in schedule)/1e9,4),
                model_sha256=meta["model_sha256"] if profile=="P36" else meta["trial_model_sha256"] if profile=="Taper17" else "",
                sha256=sha(file),scope="Assignment geometry only" if profile!="Preview50" else "Concept geometry only, no analysis"))
            print(tag,len(ids),len(entities),flush=True)
    write(target/"IFC.csv",register)
    (target/"README.txt").write_text(
        "Revit | Insert > Link IFC. Link only one model at a time using the shared project origin.\n"
        "P36 is the recorded study. Taper17 is an elastic trial. Preview50 is an unanalysed plate proposal.\n"
        "25 levels. Gross wall thickness 600 mm. Each pier has two concrete solids separated by one central plate.\n"
        "Refer to each plate table for dimensions. Steel volume totals follow analysis axes and include junction overlaps.\n"
        "The two studios show the baseline geometry. Use their NLTHA tabs for bar schedules and assignment overlays.\n"
        "FVD axes replace selected members. Use the source host number in the name. No rebar solids, bolts, studs, welds,\n"
        "gussets or connection clearances. No fabrication, quantity takeoff or structural approval.\n",encoding="utf8")
if __name__=="__main__":
    if not __debug__: raise RuntimeError("Enable validation assertions")
    import psutil
    if os.name=="nt": psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    export(Path(sys.argv[1]))
