"""Source-bound wall macro-fiber mapping for exploratory E-SFI-MVLEM-3D.

[REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
No inferred design acceptance or change to shell mesh or load/mass topology.
The boundary card represents the entire designated macro-fiber (PEER
specimen idealization), not a separate through-thickness cover/core model.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from components.nbc105 import annex_a_rc_detailing as rc
from components.sections.verified_source_values import peer_b3_wall_cards

PROFILE = "PEER_B3_BOUNDARY_RESEARCH"
TOL = 1e-7
BOUNDARY_TAG = 963000


def wall_panel_geometry(data, index):
    """Return the actual ordered i-j-l panel geometry; reject unsupported quads.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    e = data["shells"][index]
    if e["category"] != "SHEAR WALL":
        raise ValueError("Boundary map references a non-wall shell")
    nodes = e["nodes"]
    if len(nodes) != 4 or len(set(nodes)) != 4:
        raise ValueError("Boundary mapping requires four distinct corners")
    p = [tuple(float(x) for x in data["nodes"][str(n)]) for n in nodes]
    if any(len(v) != 3 or not all(math.isfinite(x) for x in v) for v in p):
        raise ValueError("Invalid wall coordinates")
    width = math.dist(p[0], p[1])
    height = p[3][2] - p[0][2]
    if (width <= TOL or height <= TOL or abs(p[1][2]-p[0][2]) > TOL
            or math.dist(p[3][:2], p[0][:2]) > TOL
            or math.dist(p[2][:2], p[1][:2]) > TOL
            or abs(p[2][2]-p[3][2]) > TOL):
        raise ValueError("Boundary mapping requires ordered rectangular vertical panel")
    thickness = float(e["properties"]["thickness"])
    if not math.isfinite(thickness) or thickness <= 0:
        raise ValueError("Invalid wall thickness")
    return dict(shell_index=index, source_object=str(e["object"]), property=e["properties"]["property"],
                nodes=list(nodes), coordinates_m=p, width_m=width, height_m=height,
                thickness_m=thickness)


def partition_panel(width, fibers, intervals):
    """Preserve original cuts; add declared boundaries without straddling them.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    Intervals are local metres from i toward j. No snapping of an entered
    boundary to an approximate macro-fiber centre is permitted.
    """
    if type(fibers) is not int or fibers < 2 or fibers > 10000:
        raise ValueError("Wall macro-fiber count must be between 2 and 10000")
    if not math.isfinite(width) or width <= TOL or not isinstance(intervals, list):
        raise ValueError("Invalid wall width or interval list")
    spans = []
    for pair in intervals:
        if not isinstance(pair, list) or len(pair) != 2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in pair):
            raise ValueError("Boundary interval requires two finite metre coordinates")
        a,b = pair
        if a < 0 or b > width or b-a <= TOL:
            raise ValueError("Boundary interval is outside panel or too narrow")
        spans.append((a,b))
    spans.sort()
    if any(b > c for (_,b),(c,_) in zip(spans,spans[1:])):
        raise ValueError("Overlapping boundary intervals")
    boundaries=[x for pair in spans for x in pair]
    # Drop only an original subdivision coincident within the geometric
    # tolerance with an exact declared edge; never move the declared edge.
    base=[width*i/fibers for i in range(1,fibers)]
    # Both lists are ordered by the validated non-overlapping geometry.
    # The nearest edge on each side suffices; use the original absolute
    # distance comparison, not an expanded tolerance interval.
    kept=[]
    edge=0
    for x in base:
        while edge < len(boundaries) and boundaries[edge] < x:
            edge+=1
        if (edge and abs(x-boundaries[edge-1])<=TOL) or (edge<len(boundaries) and abs(x-boundaries[edge])<=TOL):
            continue
        kept.append(x)
    cuts=sorted(set([0.,width]+kept+boundaries))
    widths=[]; regions=[]
    region=0
    for a,b in zip(cuts,cuts[1:]):
        if b-a <= TOL:
            raise ValueError("Boundary creates a near-zero macro-fiber; review exact coordinates or discretization")
        widths.append(b-a)
        mid=(a+b)/2
        # Midpoints increase with the sorted cuts. Retain the half-open
        # interval rule, including touching adjacent confined intervals.
        while region<len(spans) and spans[region][1]<=mid:
            region+=1
        regions.append("BOUNDARY" if region<len(spans) and spans[region][0]<=mid<spans[region][1] else "WEB")
    if not math.isclose(math.fsum(widths),width,rel_tol=1e-12,abs_tol=1e-12):
        raise ValueError("Macro-fiber width conservation failed")
    return dict(widths_m=widths,regions=regions,
                boundary_width_m=math.fsum(w for w,r in zip(widths,regions) if r=="BOUNDARY"))


def load_boundary_plan(data, model_sha256, manifest_path, fibers, *, expected_sha256=None):
    """Validate a local manifest and return a source-bound map, not design acceptance.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    if not manifest_path:
        return None
    raw=Path(manifest_path).read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("Boundary manifest changed after preflight")
    m=json.loads(raw.decode("utf-8-sig"))
    if (not isinstance(m,dict) or m.get("profile")!=PROFILE
            or m.get("model_sha256")!=model_sha256
            or m.get("unlisted_policy")!="UNCONFINED_WEB"
            or not isinstance(m.get("panels"),list) or not m["panels"]):
        raise ValueError("Boundary manifest requires exact model SHA, profile, explicit unlisted web policy and nonempty panels")
    mapped={}
    for row in m["panels"]:
        if not isinstance(row,dict) or type(row.get("shell_index")) is not int:
            raise ValueError("Boundary map requires zero-based shell_index")
        index=row["shell_index"]
        if index in mapped or not 0<=index<len(data["shells"]):
            raise ValueError("Duplicate or unknown boundary shell index")
        g=wall_panel_geometry(data,index)
        if any(row.get(k)!=g[k] for k in ("source_object","property","nodes")):
            raise ValueError("Boundary panel identity or local i-j orientation mismatch")
        if not isinstance(row.get("source"),str) or not row["source"].strip():
            raise ValueError("Boundary panel needs drawing/schedule or explicit research geometry source")
        plan=partition_panel(g["width_m"],fibers,row.get("boundary_intervals_m"))
        if plan["boundary_width_m"]<=0:
            raise ValueError("Mapped panel must contain a boundary interval")
        mapped[index]={**g,**plan,"source":row["source"],
                       "boundary_intervals_m":row["boundary_intervals_m"]}
    count=sum(e["category"]=="SHEAR WALL" for e in data["shells"])
    return dict(profile=PROFILE,manifest_sha256=digest,model_sha256=model_sha256,
                unlisted_policy="UNCONFINED_WEB",mapped_panels=mapped,
                mapped_count=len(mapped),unlisted_wall_count=count-len(mapped),
                project_verified=False,code_acceptance=False,
                status="EXPLICIT_RESEARCH_BOUNDARY_MAP_NOT_PROJECT_CALIBRATION")


def peer_boundary_materials():
    """PEER B.3 printed pp. 90-91 specimen card, ksi converted to MPa.

    [REF R01 PEER 2015/12 Appendix B.3; docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    SteelMPF cR1 uses 18.5/20, not the printed absolute curvature coefficient.
    """
    cards = peer_b3_wall_cards()
    rho = cards['rho']
    return dict(concrete=cards['confined_concrete'],steel_vertical=cards['steel_boundary'],
                rho_x=rho['rouXb'],rho_y=rho['rouYb'],**cards['fsam'],
                source="PEER 2015/12 Appendix B.3 pp. 90-91, RW-A15-P10-S78",
                scope="SPECIMEN_TRANSFER_ENTIRE_BOUNDARY_PANEL_NOT_PROJECT_REBAR")


def define_peer_boundary(ops, web_steel_tag):
    """Create separate native confined panel and vertical reinforcement materials.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    from components.validation.parameter_studies import CM, MPF
    card=peer_boundary_materials()
    c,s=card["concrete"],card["steel_vertical"]
    ops.uniaxialMaterial("ConcreteCM",961003,*[c[k]*(1000. if k in ("fpcc","Ec","ft") else 1.) for k in CM],"-GapClose",0)
    ops.uniaxialMaterial("SteelMPF",961004,*[s[k]*(1000. if k in ("fyp","fyn","E0") else 1.) for k in MPF])
    ops.nDMaterial("FSAM",BOUNDARY_TAG,0.,web_steel_tag,961004,961003,
                   card["rho_x"],card["rho_y"],card["nu"],card["alpha"])
    return card


def inventory(source_path):
    """Return an unassigned wall inventory for local drawing review only.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    raw=Path(source_path).read_bytes()
    data=json.loads(raw.decode("utf-8-sig"))
    rows=[]; rejected=[]
    for i,e in enumerate(data["shells"]):
        if e["category"]!="SHEAR WALL":
            continue
        try:
            g=wall_panel_geometry(data,i)
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            rejected.append(dict(shell_index=i,source_object=str(e.get("object")),reason=str(exc)))
            continue
        rows.append({**g,"source":"","boundary_intervals_m":[]})
    return dict(profile=PROFILE,model_sha256=hashlib.sha256(raw).hexdigest(),
                unlisted_policy="UNCONFINED_WEB",panels=rows,rejected_panels=rejected,
                status="UNASSIGNED_INVENTORY_NOT_RUNNABLE_MANIFEST",project_verified=False)



def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Pier coordinates and lengths require finite numbers in metres")
    return float(value)


def _check_pier_coverage(rects, length, bottom, top):
    # Check each vertical strip of the declared solid pier. Area alone
    # cannot distinguish a gap from an overlapping duplicate panel.
    cuts = sorted({bottom, top, *(v for r in rects for v in r[2:4])})
    for lo, hi in zip(cuts, cuts[1:]):
        if hi-lo <= TOL:
            continue
        mid = (lo+hi)/2
        intervals = sorted((a,b) for a,b,z0,z1 in rects if z0 <= mid < z1)
        cursor = 0.
        for a,b in intervals:
            if abs(a-cursor)>TOL:
                raise ValueError("Pier mesh gap or overlap; review openings, duplicate panels and source edges")
            cursor = b
        if abs(cursor-length)>TOL:
            raise ValueError("Pier mesh does not cover the declared solid rectangle")


def derive_pier_manifest(data, model_sha256, layout, *, fibers=5):
    """Map reviewed solid pier rectangles to actual panel-local intervals.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    Geometry only: never infer boundary lengths or design reinforcement.
    A pier rectangle must tile exactly with source panels, including its
    elevations. Declare separate solid rectangles around openings and at
    detailing transitions. Source objects are mandatory for traceability.
    """
    if (not isinstance(layout,dict) or layout.get("model_sha256")!=model_sha256
            or layout.get("profile")!=PROFILE
            or layout.get("unlisted_policy")!="UNCONFINED_WEB"
            or not isinstance(layout.get("piers"),list) or not layout["piers"]):
        raise ValueError("Pier layout requires exact model SHA, profile, web-only unlisted policy and nonempty piers")
    by_object={}
    for index,e in enumerate(data["shells"]):
        if e["category"]=="SHEAR WALL":
            by_object.setdefault(str(e["object"]),[]).append(index)
    geometry={}
    used=set(); ids=set(); mapped=[]; audit=[]
    for row in layout["piers"]:
        if not isinstance(row,dict):
            raise ValueError("Invalid pier declaration")
        ident=row.get("id"); src=row.get("source"); objects=row.get("source_objects")
        if (not isinstance(ident,str) or not ident.strip() or ident in ids
                or not isinstance(src,str) or not src.strip()
                or not isinstance(objects,list) or not objects
                or any(not isinstance(v,str) or v not in by_object for v in objects)
                or len(set(objects))!=len(objects)):
            raise ValueError("Pier requires unique ID, source and distinct existing wall objects")
        ids.add(ident)
        start,end=row.get("start_xy_m"),row.get("end_xy_m")
        if not all(isinstance(p,list) and len(p)==2 for p in (start,end)):
            raise ValueError("Pier requires start and end XY coordinates")
        x,y=map(_number,start); ex,ey=map(_number,end)
        length=math.hypot(ex-x,ey-y)
        z0,z1=(_number(row.get(k)) for k in ("z_min_m","z_max_m"))
        left,right=(_number(row.get(k)) for k in ("start_boundary_m","end_boundary_m"))
        if (length<=TOL or z1-z0<=TOL or min(left,right)<0
                or left+right>length or max(left,right)<=TOL
                or any(0<v<=TOL for v in (left,right))):
            raise ValueError("Invalid solid pier or boundary dimensions")
        ux,uy=(ex-x)/length,(ey-y)/length
        rects=[]; count=0; region_area=0.; indices=[]
        for obj in objects:
            for index in by_object[obj]:
                if index not in geometry:
                    geometry[index]=wall_panel_geometry(data,index)
                g=geometry[index]
                p=g["coordinates_m"]
                if any(abs(-uy*(v[0]-x)+ux*(v[1]-y))>TOL for v in p):
                    continue
                a,b=[ux*(v[0]-x)+uy*(v[1]-y) for v in p[:2]]
                lo,hi=sorted((a,b)); low,high=p[0][2],p[3][2]
                if min(hi,length)-max(lo,0.)<=TOL or min(high,z1)-max(low,z0)<=TOL:
                    continue
                if lo<-TOL or hi>length+TOL or low<z0-TOL or high>z1+TOL:
                    raise ValueError("Pier declaration cuts a source panel; align physical pier and elevation limits with source mesh")
                if index in used:
                    raise ValueError("Source panel is assigned to multiple pier declarations")
                used.add(index);indices.append(index)
                # Coverage uses physical pier coordinates. Mapping uses the
                # actual ordered i-j axis, including a reversed node order.
                rects.append((max(0.,lo),min(length,hi),max(z0,low),min(z1,high)))
                intervals=[]
                for l,r in ((0.,left),(length-right,length)):
                    il,ir=max(l,lo),min(r,hi)
                    if ir-il<=TOL:
                        continue
                    s,t=(il-a,ir-a) if b>a else (a-ir,a-il)
                    # Numeric projections of coincident edges can differ by a few ulps.
                    # Use the actual local endpoint within the geometry tolerance.
                    intervals.append([0. if s <= TOL else s,
                                      g["width_m"] if g["width_m"]-t <= TOL else t])
                if not intervals:
                    continue
                intervals.sort()
                if len(intervals)==2 and intervals[1][0]-intervals[0][1]<=TOL:
                    intervals=[[intervals[0][0],intervals[1][1]]]
                plan=partition_panel(g["width_m"],fibers,intervals)
                region_area+=plan["boundary_width_m"]*g["height_m"]
                count+=1
                mapped.append({**g,"pier_id":ident,"source":src,"boundary_intervals_m":intervals})
        _check_pier_coverage(rects,length,z0,z1)
        expected=(left+right)*(z1-z0)
        if not math.isclose(region_area,expected,rel_tol=1e-10,abs_tol=TOL*(length+z1-z0)):
            raise ValueError("Mapped boundary area differs from declaration")
        audit.append(dict(id=ident,source=src,source_shell_indices=sorted(indices),
                          source_panel_count=len(rects),boundary_panel_count=count,
                          declared_boundary_area_m2=expected,mapped_boundary_area_m2=region_area))
    return dict(profile=PROFILE,model_sha256=model_sha256,unlisted_policy="UNCONFINED_WEB",
                panels=sorted(mapped,key=lambda g:g["shell_index"]),pier_coverage=audit,
                project_verified=False,status="PIER_GEOMETRY_MAPPED_RESEARCH_ONLY")



ARCHIVE_V156_SHA256 = "e2afded883d157f522520990cfd9530660b886bac86a84c54ddb93f68d08aebb"


def archived_v156_research_manifest(data, model_sha256, *, fibers=5):
    """Generate the documented C12 900 mm geometry sensitivity for V156 only.

    References:
        [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]

    Limitations:
        This archived 600 mm M45 geometry is not the current verified model.
    Use 900 mm at both ends of each full-height solid pier (including
    junction ends as an explicit research idealization); leave the strips
    above the two door openings per X wall web-only. No reinforcement
    detailing is inferred. The PEER boundary FSAM is a specimen transfer,
    not the C12 Mander material estimate. The archive is never modified.
    """
    if model_sha256 != ARCHIVE_V156_SHA256:
        raise ValueError("V156 preset requires the exact historical model SHA-256; use a reviewed pier layout for other exports")
    planes={(0,6.):((6.,8.),(10.,14.),(16.,18.)),
            (0,12.):((6.,8.),(10.,14.),(16.,18.)),
            (1,6.):((6.,12.),), (1,12.):((6.,12.),), (1,18.):((6.,12.),)}
    groups={key:[] for key in planes}
    geometry_by_index={}
    count=0; total_area=0.
    for index,e in enumerate(data["shells"]):
        if e["category"]!="SHEAR WALL":
            continue
        g=wall_panel_geometry(data,index)
        p=g["coordinates_m"]
        keys=[(axis,coord) for axis,coord in planes
              if all(abs(v[1-axis]-coord)<=TOL for v in p)]
        if len(keys)!=1 or abs(g["thickness_m"]-.6)>TOL or e["properties"].get("material")!="M45":
            raise ValueError("Archived wall geometry or material differs from reviewed V156 preset")
        # Project each validated panel once; keep the original exact bounds.
        axis, coord = keys[0]
        a, b = sorted((p[0][axis], p[1][axis]))
        groups[(axis, coord)].append((a, b, p[0][2], p[3][2], g["source_object"]))
        geometry_by_index[index]=g
        count+=1; total_area+=g["width_m"]*g["height_m"]
    if count!=3400:
        raise ValueError("Archived wall inventory count differs from 3400")
    source="V156 archived geometry; C12 assumed 900 mm at both pier ends, including junctions; PEER specimen transfer, NOT project detailing"
    piers=[]
    for (axis,coord),spans in planes.items():
        for story in range(25):
            z0,z1=3.8*story,3.8*(story+1)
            for j,(lo,hi) in enumerate(spans,1):
                objects=set()
                for a, b, bottom, top, obj in groups[(axis,coord)]:
                    if min(hi,b)-max(lo,a)>TOL and min(z1,top)-max(z0,bottom)>TOL:
                        objects.add(obj)
                piers.append(dict(id=f"{'XY'[axis]}{coord:g}_S{story+1:02d}_P{j}",
                    source=source,source_objects=sorted(objects),
                    start_xy_m=[lo,coord] if axis==0 else [coord,lo],
                    end_xy_m=[hi,coord] if axis==0 else [coord,hi],
                    z_min_m=z0,z_max_m=z1,start_boundary_m=.9,end_boundary_m=.9))
    layout=dict(profile=PROFILE,model_sha256=model_sha256,unlisted_policy="UNCONFINED_WEB",piers=piers)
    result=derive_pier_manifest(data,model_sha256,layout,fibers=fibers)
    covered={i for p in result["pier_coverage"] for i in p["source_shell_indices"]}
    omitted=[i for i,e in enumerate(data["shells"]) if e["category"]=="SHEAR WALL" and i not in covered]
    # Prove each omitted panel is in the header above a real X-wall opening.
    for index in omitted:
        # Reuse the validated geometry from this invocation, never another model.
        g=geometry_by_index[index];p=g["coordinates_m"]
        story=math.floor((p[0][2]+TOL)/3.8)
        a,b=sorted((p[0][0],p[1][0]))
        if (not 0<=story<25 or not any(all(abs(v[1]-y)<=TOL for v in p) for y in (6.,12.))
                or not any(a>=lo-TOL and b<=hi+TOL for lo,hi in ((8.,10.),(14.,16.)))
                or abs(p[0][2]-(3.8*story+2.3))>TOL
                or abs(p[3][2]-3.8*(story+1))>TOL):
            raise ValueError("Unexpected unmapped source panel outside the opening headers")
    full=0; boundary_area=0.; added=0
    for g in result["panels"]:
        p=partition_panel(g["width_m"],fibers,g["boundary_intervals_m"])
        boundary_area+=p["boundary_width_m"]*g["height_m"]
        full+=math.isclose(p["boundary_width_m"],g["width_m"],rel_tol=0.,abs_tol=TOL)
        added+=len(p["widths_m"])-fibers
    if (len(piers)!=225 or len(covered)!=3200 or len(omitted)!=200
            or len(result["panels"])!=2150 or full!=1600
            or not math.isclose(boundary_area,1539.,abs_tol=1e-5,rel_tol=0.)
            or not math.isclose(total_area,3530.,abs_tol=1e-5,rel_tol=0.)):
        raise ValueError("V156 research mapping differs from independently reviewed inventory")
    result.update(archive_geometry_scope="V156_HISTORICAL_ONLY",
                  status="V156_C12_GEOMETRY_PEER_FSAM_RESEARCH_ONLY",
                  assumed_boundary_length_m=.9,
                  summary=dict(source_wall_panels=count,pier_regions=len(piers),
                    pier_covered_panels=len(covered),opening_header_web_panels=len(omitted),
                    mapped_panels=len(result["panels"]),fully_boundary_panels=full,
                    mixed_panels=len(result["panels"])-full,unmapped_web_panels=count-len(result["panels"]),
                    boundary_elevation_area_m2=boundary_area,total_wall_elevation_area_m2=total_area,
                    added_macro_fibers=added))
    return result


def node_derived_pier_layout(data, model_sha256, *, end_panels=1):
    """Build a pier layout whose boundary lengths are read from the wall mesh node positions.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    Boundary length at each end of a solid pier = the summed widths of the outermost ``end_panels``
    mesh panels, i.e. the distance between actual node coordinates. No length is typed in or taken from a
    code rule. A pier is a contiguous run of panels in one vertical wall plane and one elevation band.
    Only the part bridging a gap below stays web-only. Aligned pier tops retain the end strips.
    This is a geometry idealization of the mesh, NOT reinforcement detailing or a design boundary zone.
    """
    if type(end_panels) is not int or end_panels < 1:
        raise ValueError("end_panels must be a positive integer")
    cells = {}
    for index, e in enumerate(data["shells"]):
        if e["category"] != "SHEAR WALL":
            continue
        g = wall_panel_geometry(data, index)
        p = g["coordinates_m"]
        axis = 0 if abs(p[0][1]-p[1][1]) <= TOL else 1
        if abs(p[0][axis]-p[1][axis]) <= TOL or abs(p[0][1-axis]-p[1][1-axis]) > TOL:
            raise ValueError("Wall panel is not axis-aligned in plan")
        coord = p[0][1-axis]
        a, b = sorted((p[0][axis], p[1][axis]))
        key = (axis, round(coord, 6))
        cells.setdefault(key, []).append((a, b, round(p[0][2], 6), round(p[3][2], 6), g["source_object"], index))
    runs = {}
    for key, items in cells.items():
        bands = {}
        for a, b, z0, z1, obj, index in items:
            bands.setdefault((z0, z1), []).append((a, b, obj, index))
        for band, row in bands.items():
            row.sort()
            cur = [row[0]]
            for it in row[1:]:
                if it[0] < cur[-1][1]-TOL:
                    raise ValueError("Overlapping wall mesh in the same plane and elevation band")
                if it[0]-cur[-1][1] > TOL:
                    runs.setdefault((key, band), []).append(cur); cur = []
                cur.append(it)
            runs.setdefault((key, band), []).append(cur)
    piers = []
    openings = []
    headers = 0
    by_extent = {}
    for (key, band), lst in sorted(runs.items()):
        axis, coord = key
        below = [(r[0][0], r[-1][1]) for (k2, b2), l2 in runs.items() if k2 == key and abs(b2[1]-band[0]) <= TOL for r in l2]
        for run in lst:
            lo, hi = run[0][0], run[-1][1]
            inside = sorted(v for v in below if v[1] > lo+TOL and v[0] < hi-TOL)
            if len(inside) >= 2:
                # Carry aligned pier strips up through the lintel elevation.
                # Only panels spanning the void itself are headers.
                if abs(inside[0][0]-lo) > TOL or abs(inside[-1][1]-hi) > TOL:
                    raise ValueError("Unsupported partial overlap at lintel elevation")
                headers += 1
                for a, b in inside:
                    pier = by_extent[key, band[0], a, b]
                    top = [(x, y, obj, i) for x, y, obj, i in run if y > a+TOL and x < b-TOL]
                    if not top or abs(top[0][0]-a) > TOL or abs(top[-1][1]-b) > TOL:
                        raise ValueError("Lintel mesh crosses pier edge. Review source panel layout")
                    pier["source_objects"] = sorted(set(pier["source_objects"]) | {e[2] for e in top})
                    pier["source_shell_indices"].extend(e[3] for e in top)
                    pier["z_max_m"] = band[1]
                for (_, start), (end, _) in zip(inside, inside[1:]):
                    header = [i for x, y, _, i in run if x >= start-TOL and y <= end+TOL]
                    if not header:
                        raise ValueError("Missing header over inferred opening")
                    openings.append(dict(id=f"{'XY'[axis]}{coord:g}_Z{band[0]:g}_gap{start:g}-{end:g}",
                                         width_m=end-start, header_shell_indices=header))
                continue
            k = min(end_panels, len(run))
            left = sum(e[1]-e[0] for e in run[:k])
            right = sum(e[1]-e[0] for e in run[-k:])
            if left+right > hi-lo+TOL:
                left = right = (hi-lo)/2.
            elif left+right > hi-lo:
                right = hi-lo-left
            objects = sorted({e[2] for e in run})
            xy = (lambda v: [v, coord] if axis == 0 else [coord, v])
            pier = dict(id=f"{'XY'[axis]}{coord:g}_Z{band[0]:g}-{band[1]:g}_X{lo:g}-{hi:g}",
                source=f"Mesh node positions: outermost {end_panels} panel(s) at each pier end; geometry idealization, NOT design detailing",
                source_objects=objects, source_shell_indices=[e[3] for e in run],
                start_xy_m=xy(lo), end_xy_m=xy(hi),
                z_min_m=band[0], z_max_m=band[1], start_boundary_m=left, end_boundary_m=right)
            by_extent[key, band[1], lo, hi] = pier
            piers.append(pier)
    return dict(profile=PROFILE, model_sha256=model_sha256, unlisted_policy="UNCONFINED_WEB",
                piers=piers, openings=openings, header_runs_web_only=headers, end_panels=end_panels)


def _nbc_layout(data, model_sha256):
    layout = node_derived_pier_layout(data, model_sha256)
    for pier in layout["piers"]:
        length = math.dist(pier["start_xy_m"], pier["end_xy_m"])
        width = rc.rc_wall_boundary_length_mm(length * 1000)/1000
        pier.update(start_boundary_m=width, end_boundary_m=width,
                    source="NBC 105:2025 Annex A §5.3(2), 0.2 lw at each solid pier end; "
                           "conditional geometry only, gross-section stress and detailing unverified")
    return layout


def nbc_boundary_manifest(data, model_sha256, *, fibers=5):
    """Opt-in all-pier research scenario, never inferred construction detailing.

    [REF NBC105-2025 Annex A §5.3(2) printed p.78]
    """
    layout = _nbc_layout(data, model_sha256)
    result = derive_pier_manifest(data, model_sha256, layout, fibers=fibers)
    result.update(status="NBC_CONDITIONAL_GEOMETRY_PEER_FSAM_RESEARCH_ONLY",
                  boundary_length_rule="0.2_lw_EACH_SOLID_PIER_END",
                  header_runs_web_only=layout["header_runs_web_only"],
                  pier_count=len(layout["piers"]), code_acceptance=False)
    return result


def designed_boundary_manifest(data, model_sha256, walls, *, fibers=5):
    """Bind the calculated end lengths to the exact solid piers of this mesh.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    layout = _nbc_layout(data, model_sha256)
    rows = {row["pier"]: row for row in walls}
    if len(rows) != len(walls) or set(rows) != {p["id"] for p in layout["piers"]}:
        raise ValueError("The designed wall IDs must match every solid pier exactly once.")
    for pier in layout["piers"]:
        row = rows[pier["id"]]
        length = math.dist(pier["start_xy_m"], pier["end_xy_m"])
        end = float(row.get("end_zone_mm") or 0) / 1000
        if (not math.isclose(length * 1000, float(row.get("length_mm") or 0), abs_tol=1e-6)
                or not math.isclose(end, pier["start_boundary_m"], abs_tol=1e-9)):
            raise ValueError(f"Pier length or end zone differs from the design rule for {pier['id']}.")
        pier.update(start_boundary_m=end, end_boundary_m=end,
                    source="Calculated reinforcement end_zone_mm at both ends of " + pier["id"])
    result = derive_pier_manifest(data, model_sha256, layout, fibers=fibers)
    for item in result["pier_coverage"]:
        item["each_end_mm"] = rows[item["id"]]["end_zone_mm"]
    result.update(status="DESIGNED_PIER_GEOMETRY_RESEARCH_ONLY",
                  boundary_length_rule="DESIGNED_END_ZONE_MM_EACH_SOLID_PIER_END",
                  header_runs_web_only=layout["header_runs_web_only"],
                  pier_count=len(rows), code_acceptance=False)
    return result


def node_derived_manifest(data, model_sha256, *, end_panels=1, fibers=5):
    """Build a research-only boundary manifest from wall mesh coordinates.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    layout = node_derived_pier_layout(data, model_sha256, end_panels=end_panels)
    result = derive_pier_manifest(data, model_sha256, {k: v for k, v in layout.items() if k in ("profile", "model_sha256", "unlisted_policy", "piers")}, fibers=fibers)
    result.update(status="NODE_POSITION_GEOMETRY_PEER_FSAM_RESEARCH_ONLY", boundary_length_rule="OUTERMOST_%d_MESH_PANELS_FROM_NODE_COORDINATES" % end_panels,
                  header_runs_web_only=layout["header_runs_web_only"], pier_count=len(layout["piers"]), project_verified=False)
    return result


def _mapped_as_required(pier, expected, actual):
    """Compare both end strips on all rows, including reversed local axes."""
    for i in pier["source_shell_indices"]:
        target = expected.get(i, [])
        current = sorted(actual[i]["boundary_intervals_m"]) if i in actual else []
        if len(target) != len(current) or any(
                abs(x-y) > TOL for a, b in zip(target, current) for x, y in zip(a, b)):
            return False
    return True


def _pier_screen(pier, thickness, matched, evidence, coupled):
    length = 1000*math.dist(pier["start_xy_m"], pier["end_xy_m"])
    geometry = dict(thickness_mm=thickness, wall_length_mm=length)
    shear = None
    inputs = ("factored_shear_kn", "vertical_ratio", "fck_mpa", "fy_mpa", "horizontal_spacing_mm")
    if (all(evidence.get(k) is not None for k in inputs) and evidence["vertical_ratio"] != 0
            and (evidence.get("rectangular") or evidence.get("effective_depth_mm") is not None)):
        shear = rc.rc_wall_shear_design(**geometry, **{k:evidence[k] for k in inputs},
                                       rectangular=evidence.get("rectangular", False),
                                       effective_depth_mm=evidence.get("effective_depth_mm"))
    fields = ("horizontal_ratio", "vertical_ratio", "bar_diameter_mm", "bar_spacing_mm",
              "reinforcement_curtains", "fck_mpa")
    minima = rc.rc_wall_detailing_screen(**geometry, coupled=coupled,
        shear_stress_mpa=shear and shear["shear_stress_mpa"], **{k:evidence.get(k) for k in fields})
    violations = list(minima["violations"])
    missing = list(minima["missing_evidence"])
    if shear is None:
        missing.append("Annex A 5.2 factored wall shear, effective depth, vertical steel, strengths and spacing")
    elif shear["redesign_required"]:
        violations.append("WALL_SHEAR_REDESIGN_REQUIRED")
    elif shear["at_maximum_review"]:
        missing.append("Annex A 5.2(4) equality at maximum shear stress")
    elif evidence.get("horizontal_ratio") is not None:
        provided = float(evidence["horizontal_ratio"])*thickness*float(evidence["horizontal_spacing_mm"])
        if provided < shear["required_horizontal_mm2"]:
            violations.append("INSUFFICIENT_HORIZONTAL_SHEAR_STEEL")
    boundary = None
    required = None
    if evidence.get("fck_mpa") is not None and evidence.get("extreme_compression_mpa") is not None:
        boundary = rc.rc_wall_boundary_element_requirement(
            wall_length_mm=length, fck_mpa=evidence["fck_mpa"],
            extreme_compression_mpa=evidence["extreme_compression_mpa"],
            longitudinal_ratio=evidence.get("boundary_vertical_ratio"),
            boundary_below=evidence.get("boundary_below", False))
        required = boundary["boundary_required"]
        if not required and not boundary["may_discontinue"] and "boundary_below" not in evidence:
            required = None
            missing.append("5.3 existing boundary continuation from below")
        if required:
            if not matched:
                violations.append("BOUNDARY_MAP_MISMATCH")
            if boundary["ratio_pass"] is None:
                missing.append("5.3 boundary steel")
            elif not boundary["ratio_pass"]:
                violations.append("BOUNDARY_STEEL_OUT_OF_RANGE")

    else:
        missing.append("5.3 gross linear-elastic gravity + earthquake extreme compression and fck")
    joint = None
    if evidence.get("joint") is not None:
        joint_data = dict(evidence["joint"])
        provided = joint_data.pop("provided_vertical_mm2", None)
        joint = rc.rc_wall_construction_joint(**joint_data)
        if provided is None:
            missing.append("5.7 vertical crossing bars")
        elif _number(provided) <= 0 or provided < joint["minimum_vertical_mm2"]:
            violations.append("INSUFFICIENT_JOINT_CROSSING_STEEL")
    else:
        missing.append("5.7 construction joint applicability, demands and crossing steel")
    declarations = {
        "uniform_rebar": "5.1 uniform reinforcement in both directions in each curtain",
        "foundation": "5.1 foundation and vertical continuity",
        "axial_flexure": "5.4 combined axial-flexural resistance by equilibrium, compatibility and constitutive laws",
        "horizontal_anchorage": "5.8 horizontal bar anchorage at wall edges or confined core",
        "splicing": "5.9 splice locations and details per 4.5",
    }
    if required or matched:
        declarations.update(boundary_capacity="5.3 short-column capacity under combined actions",
                            boundary_confinement="5.3 special confinement per 4.3")
    for field, description in declarations.items():
        value = evidence.get(field+"_verified")
        if value is None:
            missing.append(description)
        elif type(value) is not bool:
            raise ValueError(f"{field}_verified must be a boolean")
        elif not value:
            violations.append(field.upper()+"_UNVERIFIED")
    return dict(id=pier["id"], source_objects=pier["source_objects"], **geometry,
                z_min_m=pier["z_min_m"], z_max_m=pier["z_max_m"],
                length_thickness_ratio=length/thickness, minima=minima, shear=shear,
                boundary_required=required, boundary=boundary, construction_joint=joint,
                conditional_boundary_each_end_mm=rc.rc_wall_boundary_length_mm(length),
                matches_conditional_map=matched, violations=violations, missing_evidence=missing)


def _directional_projections(data, strips):
    """Report geometric spans and conditional NBC boundary lengths by direction.

    [REF NBC105-2025 Annex A §§1.2, 5.1(3), 5.3(2), printed pp. 54–57, 76, 78; wall_boundary_mapping.py.md]
    Nominal faces are shell centrelines offset by half thickness perpendicular
    to each strip. They describe the footprint, with no inferred flange
    participation, corner reinforcement, or gross-section stress demand.
    """
    limits = [([], []) for _ in range(2)]
    supported_axes, thicknesses = set(), set()
    for strip in strips:
        a, b = strip["start_xy_m"], strip["end_xy_m"]
        direction = 0 if abs(b[0]-a[0]) > TOL else 1
        supported_axes.add(direction)
        for index in strip["source_shell_indices"]:
            shell = data["shells"][index]
            thickness = float(shell["properties"]["thickness"])
            thicknesses.add(thickness)
            points = [data["nodes"][str(tag)] for tag in shell["nodes"]]
            for axis, (center, face) in enumerate(limits):
                lo = min(point[axis] for point in points)
                hi = max(point[axis] for point in points)
                offset = 0. if axis == direction else thickness/2.
                center.extend((lo, hi))
                face.extend((lo-offset, hi+offset))
    result = {}
    thickness_mm = 1000*next(iter(thicknesses)) if len(thicknesses) == 1 else None
    for axis in sorted(supported_axes):
        center, face = limits[axis]
        center_length, face_length = (1000*(max(bounds)-min(bounds)) for bounds in (center, face))
        result["XY"[axis]] = dict(
            centerline_length_mm=center_length, nominal_face_length_mm=face_length,
            uniform_thickness_mm=thickness_mm,
            centerline_length_over_thickness=center_length/thickness_mm if thickness_mm else None,
            nominal_face_length_over_thickness=face_length/thickness_mm if thickness_mm else None,
            conditional_centerline_boundary_length_mm=rc.rc_wall_boundary_length_mm(center_length),
            conditional_nominal_face_boundary_length_mm=rc.rc_wall_boundary_length_mm(face_length),
            verified_effective_length_mm=None,
        )
    return result


def _connected_sections(data, strips):
    """Group orthogonal strips sharing both end elevations at a common node line.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    Exclude headers. Topology does not establish effective flange width or
    force transfer along intermediate mesh nodes.
    """
    from collections import defaultdict

    lines = defaultdict(list)
    strip_nodes = {}
    by_id = {strip["id"]: strip for strip in strips}
    for strip in strips:
        z0, z1 = strip["z_min_m"], strip["z_max_m"]
        tags = {n for i in strip["source_shell_indices"] for n in data["shells"][i]["nodes"]}
        low, high = {}, {}
        for n in tags:
            x, y, z = data["nodes"][str(n)]
            if abs(z-z0) < TOL:
                low[n] = (x, y)
            if abs(z-z1) < TOL:
                high.setdefault((x, y), []).append(n)
        strip_nodes[strip["id"]] = tags
        for n, xy in low.items():
            for m in high.get(xy, []):
                lines[n, m].append(strip["id"])
    adjacent = {s["id"]: set() for s in strips}
    corner_lines = defaultdict(list)
    for line, group in lines.items():
        for key in group:
            adjacent[key].update(group)
            if len(group) > 1:
                corner_lines[key].append(line)
    sections = []
    membership = {}
    for key in adjacent:
        if key in membership:
            continue
        keys, todo = set(), {key}
        while todo:
            current = todo.pop()
            keys.add(current)
            todo.update(adjacent[current] - keys)
        corners = []
        for lower, upper in sorted({line for member in keys for line in corner_lines[member]}):
            ids = sorted(lines[lower, upper])
            xy = data["nodes"][str(lower)][:2]
            edge_nodes = [{tag for tag in strip_nodes[member]
                           if math.dist(data["nodes"][str(tag)][:2], xy) <= TOL} for member in ids]
            shared = set.intersection(*edge_nodes)
            unmatched = set.union(*edge_nodes) - shared
            corners.append(dict(plan_xy_m=list(xy), strip_ids=ids, shared_node_tags=sorted(shared),
                                unmatched_node_tags=sorted(unmatched),
                                intermediate_edge_transfer=("REVIEW_NATIVE_CONSTRAINTS" if unmatched
                                                            else "SHARED_MESH_NODES")))
        section = dict(id=f"section_{len(sections)+1}", strip_ids=sorted(keys), corner_lines=corners,
                       directional_projections=_directional_projections(
                           data, [by_id[member] for member in sorted(keys)]))
        sections.append(section)
        for member in keys:
            membership[member] = section
    return sections, membership


def attach_native_corner_evidence(ops, report, element_labels):
    """Record actual intermediate-node restraints and attachments after assembly.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    A multipoint constraint or an extra element calls for endpoint and
    transfer review. Its presence alone does not prove continuity.
    """
    corners = [corner for section in report["connected_sections"] for corner in section["corner_lines"]
               if corner["unmatched_node_tags"]]
    if not corners:
        return
    constrained = set(ops.getConstrainedNodes())
    retained = set(ops.getRetainedNodes())
    watched = {tag for corner in corners for tag in corner["unmatched_node_tags"]}
    elements = {tag: [] for tag in watched}
    for tag in ops.getEleTags():
        nodes = ops.eleNodes(tag)
        label = element_labels.get(tag, {})
        for node in watched.intersection(nodes):
            elements[node].append(dict(tag=tag, category=label.get("category"),
                                       source_object=label.get("source_object")))
    unattached_nodes = set()
    for corner in corners:
        rows = []
        for node in corner["unmatched_node_tags"]:
            no_extra_attachment = (node not in constrained and node not in retained and
                                   bool(elements[node]) and
                                   all(row["category"] == "SHEAR WALL" and row["source_object"]
                                       for row in elements[node]) and
                                   len({row["source_object"] for row in elements[node]}) == 1)
            if no_extra_attachment:
                unattached_nodes.add(node)
            rows.append(dict(node_tag=node, mpc_constrained=node in constrained,
                             mpc_retained=node in retained, attached_elements=elements[node],
                             status=("NO_ADDITIONAL_NATIVE_ATTACHMENT_OBSERVED" if no_extra_attachment
                                     else "REVIEW_NATIVE_TRANSFER_PATH")))
        corner["native_intermediate_node_evidence"] = rows
    report["summary"]["corner_nodes_without_additional_native_attachment"] = len(unattached_nodes)


def _corner_transfer_geometry(data, strips, corner, slave, source_object):
    """Return an unambiguous bracketing edge and a positively oriented native tetrahedron."""
    if len(corner["strip_ids"]) != 2:
        return None
    point = data["nodes"][str(slave)]
    shells = data["shells"]
    panels = [[shells[i] for i in strips[key]["source_shell_indices"]] for key in corner["strip_ids"]]
    source_panels = [[panel for panel in group if slave in panel["nodes"]] for group in panels]
    if sum(bool(group) for group in source_panels) != 1:
        return None
    source_side = 0 if source_panels[0] else 1
    arm_panels = source_panels[source_side]
    if {str(panel["object"]) for panel in arm_panels} != {source_object}:
        return None
    host_edges = {}
    for panel in panels[1-source_side]:
        if str(panel["object"]) == source_object:
            continue
        tags = panel["nodes"]
        for a, b in zip(tags, tags[1:]+tags[:1]):
            low, high = sorted((a, b), key=lambda tag: data["nodes"][str(tag)][2])
            xa, ya, za = data["nodes"][str(low)]
            xb, yb, zb = data["nodes"][str(high)]
            if (za+TOL < point[2] < zb-TOL and math.dist((xa, ya), point[:2]) <= TOL
                    and math.dist((xb, yb), point[:2]) <= TOL):
                host_edges.setdefault((low, high), []).append(panel)
    if len(host_edges) != 1:
        return None
    (low, high), hosts = next(iter(host_edges.items()))
    if len(hosts) != 1:
        return None
    host = hosts[0]
    x, y, z = data["nodes"][str(low)]
    height = data["nodes"][str(high)][2] - z
    candidates = []
    for c in sorted(set(host["nodes"]) - {low, high}):
        cx, cy, _ = data["nodes"][str(c)]
        for d in sorted({n for panel in arm_panels for n in panel["nodes"]} - {low, high, slave}):
            dx, dy, _ = data["nodes"][str(d)]
            volume = height*((cx-x)*(dy-y)-(cy-y)*(dx-x))/6.
            if abs(volume) > TOL:
                off_edge = (c, d) if volume > 0 else (d, c)
                candidates.append((abs(volume), off_edge))
    if not candidates:
        return None
    volume, off_edge = min(candidates, key=lambda choice: (-choice[0], choice[1]))
    modulus = float(host["properties"]["E"])
    if not math.isfinite(modulus) or modulus <= 0:
        raise ValueError("Wall corner transfer requires positive source host Young's modulus")
    fraction = (point[2]-z)/height
    return dict(retained_nodes=(low, high, *off_edge), weights=(1.-fraction, fraction, 0., 0.),
                reference_volume_m3=volume, host_e_kPa=modulus, host_object=str(host["object"]),
                source_object=source_object, node_tag=slave)


def build_native_corner_transfer(ops, data, model_sha256, element_labels, trial):
    """Add only source-matched, otherwise untied research corner translations before gravity.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    layout = _nbc_layout(data, model_sha256)
    strips = {strip["id"]: strip for strip in layout["piers"]}
    sections, _ = _connected_sections(data, layout["piers"])
    evidence = dict(connected_sections=sections, summary={})
    attach_native_corner_evidence(ops, evidence, element_labels)
    proposals, skipped = {}, {}
    fixed = set(ops.getFixedNodes())
    for section in sections:
        for corner in section["corner_lines"]:
            for row in corner.get("native_intermediate_node_evidence", ()):
                node = row["node_tag"]
                if node in fixed or row["status"] != "NO_ADDITIONAL_NATIVE_ATTACHMENT_OBSERVED":
                    continue
                geometry = _corner_transfer_geometry(
                    data, strips, corner, node, row["attached_elements"][0]["source_object"])
                if geometry is None or (node in proposals and proposals[node] != geometry):
                    skipped[node] = "AMBIGUOUS_OR_UNBRACKETED_NATIVE_EDGE"
                else:
                    proposals[node] = geometry
    elements = {}
    tag = max(ops.getEleTags())
    for node, geometry in sorted(proposals.items()):
        if node in skipped:
            continue
        tag += 1
        low, high, off_a, off_b = geometry["retained_nodes"]
        penalty = trial["stiffness_factor"]*geometry["host_e_kPa"]
        # The 3.8 Windows Python parser reads the optional fourth tag as a string.
        # The three-retained-node translation routine drops global Z in its interpolation.
        ops.element("ASDEmbeddedNodeElement", tag, node, low, high, off_a, str(off_b), "-K", penalty)
        if tuple(ops.eleNodes(tag)) != (node, low, high, off_a, off_b):
            raise RuntimeError("OpenSees did not build the verified four-retained-node edge transfer")
        elements[tag] = dict(geometry, category="WALL_CORNER_EDGE_TRANSFER",
                             property="ASDEmbeddedNodeElement", nodes=(node, low, high, off_a, off_b),
                             penalty_input_kPa=penalty, active_dofs=(1, 2, 3))
    if not elements:
        raise ValueError("No unambiguous unrestrained wall-corner edge matches the selected trial")
    return dict(elements=elements, skipped=skipped, trial=trial)


def _model_steel(thicknesses, basis, overrides, mapped):
    """Report model card ratios separately from drawing evidence. [REF R01 Appendix B.3]"""
    from components.sections.definitions import wall_reinforcement_ratios, WALL_REINFORCEMENT_LAYOUT
    from components.nonlinear_time_history.material_source_sets import BASES, SINGLE_SOURCE_BASIS

    if basis not in BASES:
        return []
    rows = []
    for t in sorted(thicknesses):
        layout = wall_reinforcement_ratios(t)
        if basis == SINGLE_SOURCE_BASIS:
            ratios = peer_b3_wall_cards()["rho"]
            x, y = ratios["rouXw"], ratios["rouYw"]
        else:
            x, y = layout["fsam_rouX_horizontal"], layout["fsam_rouY_vertical"]
        x, y = overrides.get("wall.rho_x", x), overrides.get("wall.rho_y", y)
        rows.append(dict(region="WEB", thickness_mm=t, material_basis=basis,
                         horizontal_ratio=x, vertical_ratio=y,
                         layout_horizontal_ratio=layout["rho_horizontal"],
                         layout_vertical_ratio=layout["rho_vertical"],
                         reference_layout=dict(WALL_REINFORCEMENT_LAYOUT),
                         matches_layout_ratios=math.isclose(x, layout["rho_horizontal"]) and
                                               math.isclose(y, layout["rho_vertical"]),
                         installed_detail_verified=False))
    if mapped and basis == SINGLE_SOURCE_BASIS:
        card = peer_boundary_materials()
        rows.append(dict(region="BOUNDARY", material_basis=basis,
                         horizontal_ratio=card["rho_x"], vertical_ratio=card["rho_y"]))
    return rows


def _header_review(data, openings, evidence, missing, issues):
    """Review the source shell headers even when beam-hinge conversion is off.

    [REF NBC105-2025 Annex A §5.5, printed pp.78–80]
    """
    from components.model.lintel_beam_hinge import nbc_lintel_review
    from components.sections.lintel_diagonal_design import trigger_shear_kN
    rows = evidence.get("coupling_beams", {})
    result = {}
    for opening in openings:
        ids = opening["header_shell_indices"]
        panels = [wall_panel_geometry(data, i) for i in ids]
        props = data["shells"][ids[0]]["properties"]
        oid = panels[0]["source_object"]
        depth = panels[0]["height_m"]
        span = opening["width_m"]
        if (oid in result or not math.isclose(sum(p["width_m"] for p in panels), span, abs_tol=TOL)
                or any(p["source_object"] != oid or not math.isclose(p["height_m"], depth, abs_tol=TOL)
                       or p["thickness_m"] != props["thickness"]
                       or data["shells"][p["shell_index"]]["properties"].get("material") != props.get("material")
                       for p in panels)):
            missing.add("5.5 check discontinuous, multi-object or nonuniform headers manually")
            continue
        row = rows.get(oid, {})
        if set(row) - {"fck_mpa", "fy_mpa", "alpha_deg", "tau_ve_mpa", "earthquake_shear_kN", "factored_vu_kN", "diagonals"}:
            raise ValueError("Unexpected coupling beam evidence field")
        fck, fy, alpha = (row.get(k) for k in ("fck_mpa", "fy_mpa", "alpha_deg"))
        tau = row.get("tau_ve_mpa")
        shear = row.get("earthquake_shear_kN")
        if shear is not None:
            if tau is not None:
                raise ValueError("Supply either earthquake shear or stress for a header")
            if type(shear) not in (int, float) or not math.isfinite(shear) or shear < 0:
                raise ValueError("Expected a finite nonnegative earthquake shear magnitude in kN")
            tau = shear / (1000. * props["thickness"] * depth)
            row = dict(row, tau_ve_mpa=tau)
        trigger = required = None
        if fck is not None:
            _, trigger = trigger_shear_kN(fck_mpa=fck, ln_m=span, depth_m=depth, tw_m=props["thickness"])
        if tau is not None:
            required = rc.coupling_beam_diagonal_required(shear_stress_mpa=tau, fck_mpa=fck,
                                                        clear_span_mm=1000*span, depth_mm=1000*depth)
        design = dict(tau_ve_mpa=tau, trigger_tau_mpa=trigger, diagonals_required=required)
        check = nbc_lintel_review(design, modal=False, evidence=dict(row, source=evidence.get("source")),
                                  prop=props, fck=fck, fy=fy, alpha=alpha, span=span, depth=depth)
        check.update(opening=opening["id"], shell_indices=ids)
        if shear is not None:
            check.update(earthquake_shear_kN=shear, stress_basis="EARTHQUAKE_SHEAR_GROSS_HEADER_AREA")
        if tau is None:
            check["stress_basis"] = "UNKNOWN"
        if required is not False:
            missing.update("5.5 " + v for v in check["missing_evidence"])
            issues.update(check["violations"])
        elif check["violations"]:
            missing.add("5.5 review proposed diagonal layout and alternate reinforcement design")
        result[oid] = check
    if set(rows) - result.keys():
        raise ValueError("Unknown coupling beam source object")
    return result


def review_nbc_wall_model(data, model_sha256, *, boundary_plan=None, wall_evidence=None,
                          material_basis=None, material_overrides=None):
    """Review assembled wall geometry and optional model-bound detailing evidence.

    [REF NBC105-2025 Annex A §§5.1–5.4, 5.6–5.9 printed pp.76–80]
    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    Shell coordinates are metres. The review assumes each solid strip is a
    pier for screening, never certifies coupling, and never changes the model.
    """
    evidence = {} if wall_evidence is None else wall_evidence
    if wall_evidence is not None and (evidence.get("model_sha256") != model_sha256
            or not isinstance(evidence.get("source"), str) or not evidence["source"].strip()):
        raise ValueError("Wall evidence requires a source and the exact model SHA")
    if boundary_plan is not None and boundary_plan.get("model_sha256") != model_sha256:
        raise ValueError("Wrong wall boundary plan model SHA")
    actual = (boundary_plan or {}).get("mapped_panels", {})
    issues = set()
    missing = set()
    piers, openings, thicknesses = [], [], set()
    try:
        layout = _nbc_layout(data, model_sha256)
        manifest = derive_pier_manifest(data, model_sha256, layout) if layout["piers"] else None
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        if wall_evidence is not None:
            raise ValueError("Wall geometry cannot be matched to supplied evidence") from exc
        missing.add(f"Unsupported wall geometry. Manual review required ({exc})")
        layout, manifest = dict(piers=[], openings=[]), None
    if not manifest:
        missing.add("No reviewable solid wall pier geometry")
    for key in ("piers", "openings"):
        if set(evidence.get(key, {})) - {p["id"] for p in layout[key]}:
            raise ValueError(f"Unknown wall evidence ID in {key}")
    expected = {p["shell_index"]:p["boundary_intervals_m"] for p in (manifest or {}).get("panels", [])}
    sections, membership = _connected_sections(data, layout["piers"])
    from components.nbc105.reinforcement_design import connected_lengths
    # Piers joined above the doors are one wall with openings, Annex A §§5.1(3), 5.6(1), printed pp. 76, 79.
    whole = connected_lengths([dict(kind=kind, member=row["id"]) for kind, key in (("PIER", "piers"), ("COUPLING_BEAM", "openings"))
                               for row in layout[key]])
    advisories = set()
    if any(corner["unmatched_node_tags"] for section in sections for corner in section["corner_lines"]):
        missing.add("5.1 verify native edge transfer at nonmatching wall-corner mesh nodes")
        advisories.add("CONNECTED_WALL_CORNER_EDGE_TRANSFER_UNVERIFIED")
    for pier in layout["piers"]:
        values = {1000*float(data["shells"][i]["properties"]["thickness"])
                  for i in pier["source_shell_indices"]}
        thicknesses.update(values)
        if len(values) != 1:
            missing.add("Variable pier thickness requires individual section review")
            continue
        p = _pier_screen(pier, values.pop(), _mapped_as_required(pier, expected, actual),
                         evidence.get("piers", {}).get(pier["id"], {}), evidence.get("coupled"))
        section = membership[pier["id"]]
        p["isolated_strip_min_length_mm"] = p["minima"]["min_wall_length_over_thickness"] * p["thickness_mm"]
        p["connected_section"] = section["id"]
        p["short_connected_return"] = (len(section["strip_ids"]) > 1 and p["length_thickness_ratio"] < 4)
        p["whole_wall_length_mm"] = whole[pier["id"]]
        joined = p["length_thickness_ratio"] < 4 <= p["whole_wall_length_mm"] / p["thickness_mm"]
        if p["short_connected_return"]:
            # Preserve the isolated-strip result in minima. A flange return is
            # not automatically a standalone wall or a verified composite section.
            p["missing_evidence"].append("5.1 confirm effective wall length of connected returns")
            advisories.add("SHORT_CONNECTED_RETURN_REVIEW_EFFECTIVE_LENGTH")
        if joined:
            advisories.add("SHORT_PIER_OF_WALL_WITH_OPENINGS")
        if joined or p["short_connected_return"]:
            p["violations"].remove("WALL_LENGTH_TO_THICKNESS_LT_4")
        if p["boundary"] and p["boundary"]["practical_ratio_exceeded"]:
            advisories.add("BOUNDARY_CONGESTION_ABOVE_4_PERCENT")
        piers.append(p)
        issues.update(p["violations"])
        missing.update(p["missing_evidence"])
    for opening in layout["openings"]:
        info = evidence.get("openings", {}).get(opening["id"])
        detail = rc.rc_wall_opening_rebar_review(**info) if info is not None else None
        if detail is None:
            missing.add("5.6 opening critical planes, four-edge steel, storey extension and development")
        else:
            issues.update(detail["missing"])
        if any(i in actual for i in opening["header_shell_indices"]):
            issues.add("BOUNDARY_MAP_OVER_OPENING")
        openings.append(dict(**opening, detailing=detail))
    if not openings:
        missing.add("Confirm opening inventory independently against source drawings")
    headers = _header_review(data, openings, evidence, missing, issues)
    model_steel = _model_steel(thicknesses, material_basis, material_overrides or {}, actual)
    for card in model_steel:
        for direction in ("horizontal", "vertical"):
            ratio = _number(card[direction+"_ratio"])
            if ratio < rc.WALL_WEB_MIN_RATIO:
                issues.add("MODEL_"+direction.upper()+"_REBAR_RATIO_LT_0_0025")
        if card["region"] == "WEB":
            layout_card = card["reference_layout"]
            strips = [row for row in piers if row["thickness_mm"] == card["thickness_mm"]]
            if strips:
                card["reference_layout_screen"] = rc.rc_wall_detailing_screen(
                    thickness_mm=card["thickness_mm"], wall_length_mm=min(v["wall_length_mm"] for v in strips),
                    coupled=evidence.get("coupled"), horizontal_ratio=card["layout_horizontal_ratio"],
                    vertical_ratio=card["layout_vertical_ratio"], bar_diameter_mm=layout_card["vertical_bar_diameter_mm"],
                    bar_spacing_mm=max(layout_card["horizontal_spacing_mm"], layout_card["vertical_spacing_mm"]),
                    reinforcement_curtains=layout_card["curtains"])
                card["screen_basis"] = "Reference web layout on shortest isolated strip. Active FSAM ratios are separate."
        if card["region"] == "WEB" and not card["matches_layout_ratios"]:
            advisories.add("MODEL_FSAM_RATIOS_DIFFER_FROM_REFERENCE_LAYOUT")
        if card["region"] == "BOUNDARY":
            ratio = card["vertical_ratio"]
            card.update(rc.boundary_steel_screen(ratio))
            if card["practical_ratio_exceeded"]:
                advisories.add("MODEL_BOUNDARY_CONGESTION_ABOVE_4_PERCENT")
            if not card["ratio_pass"]:
                issues.add("MODEL_BOUNDARY_STEEL_OUT_OF_RANGE")
    return dict(model_sha256=model_sha256, source=evidence.get("source"),
                status="DISCREPANCIES" if issues else "REVIEW_REQUIRED",
                scope="Conditional solid-pier screen. Verify wall grouping and openings. "
                      "Model FSAM ratios are research assumptions, not drawing evidence.",
                code_acceptance=False, issues=sorted(issues), missing_evidence=sorted(missing),
                connected_sections=sections, advisories=sorted(advisories),
                piers=piers, openings=openings, coupling_beams=headers, model_steel=model_steel,
                summary=dict(pier_count=len(piers), opening_count=len(openings),
                             connected_section_count=len(sections),
                             short_connected_returns=sum(p["short_connected_return"] for p in piers),
                             short_pier_count=sum(p["length_thickness_ratio"] < 4 for p in piers),
                             boundary_match_count=sum(p["matches_conditional_map"] for p in piers),
                             boundary_required_count=sum(p["boundary_required"] is True for p in piers),
                             boundary_unknown_count=sum(p["boundary_required"] is None for p in piers)))


def _main():
    import argparse
    p=argparse.ArgumentParser(description="Generate local wall panel inventory without assigning confinement")
    p.add_argument("--model-data",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--pier-layout",type=Path,help="Reviewed solid pier layout JSON; omit for unassigned inventory")
    mode.add_argument("--from-node-positions",action="store_true",
                      help="Boundary lengths read from wall mesh node coordinates (outermost --end-panels per pier end); research only")
    mode.add_argument("--nbc-review", action="store_true", help="Review source wall piers and coupling beams")
    p.add_argument("--evidence", type=Path, help="Optional model-bound NBC wall and header evidence JSON")
    mode.add_argument("--nbc-boundaries", action="store_true",
                      help="Research scenario: 0.2 lw per solid pier end, stress trigger unverified")
    mode.add_argument("--archived-v156-research",action="store_true",
                      help="Exact historical V156 900 mm research-only boundary sensitivity")
    p.add_argument("--macro-fibers",type=int,default=5)
    p.add_argument("--end-panels",type=int,default=1)
    args=p.parse_args()
    if args.evidence and not args.nbc_review:
        p.error("--evidence requires --nbc-review")
    if args.nbc_review:
        raw = args.model_data.read_bytes()
        evidence = json.loads(args.evidence.read_text(encoding="utf-8-sig")) if args.evidence else None
        result = review_nbc_wall_model(json.loads(raw.decode("utf-8-sig")),
                                       hashlib.sha256(raw).hexdigest(), wall_evidence=evidence)
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(result, f, indent=2, allow_nan=False)
        print(result["status"], result["summary"], len(result["coupling_beams"]), "headers")
        return
    if args.from_node_positions:
        raw=args.model_data.read_bytes()
        result=node_derived_manifest(json.loads(raw.decode('utf-8-sig')),hashlib.sha256(raw).hexdigest(),
            end_panels=args.end_panels,fibers=args.macro_fibers)
        with args.output.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2,allow_nan=False)
        print(result["status"],len(result["panels"]),"panels",result["pier_count"],"piers")
        return
    if args.nbc_boundaries:
        raw = args.model_data.read_bytes()
        result = nbc_boundary_manifest(json.loads(raw.decode("utf-8-sig")),
                                       hashlib.sha256(raw).hexdigest(), fibers=args.macro_fibers)
    elif args.archived_v156_research:
        raw=args.model_data.read_bytes()
        result=archived_v156_research_manifest(json.loads(raw.decode('utf-8-sig')),
            hashlib.sha256(raw).hexdigest(),fibers=args.macro_fibers)
    elif args.pier_layout is None:
        result=inventory(args.model_data)
    else:
        raw=args.model_data.read_bytes()
        layout=json.loads(args.pier_layout.read_text(encoding="utf-8-sig"))
        result=derive_pier_manifest(json.loads(raw.decode("utf-8-sig")),
            hashlib.sha256(raw).hexdigest(),layout,fibers=args.macro_fibers)
    # Exclusive output: never overwrite original model or earlier reviewed map.
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(result["status"],len(result["panels"]),"panels")


if __name__=="__main__":
    _main()
