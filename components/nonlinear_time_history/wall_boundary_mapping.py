"""Source-bound wall macro-fiber mapping for exploratory E-SFI-MVLEM-3D.

[REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
No inferred boundary lengths, no change to shell mesh or load/mass topology.
The boundary card represents the entire designated macro-fiber (PEER
specimen idealization), not a separate through-thickness cover/core model.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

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
                    intervals.append([max(0.,s),min(g["width_m"],t)])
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
    A run that bridges a gap in the band directly below (a lintel or header) stays web-only.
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
        if abs(p[0][axis]-p[1][axis]) <= TOL:
            raise ValueError("Wall panel is not axis-aligned in plan")
        coord = p[0][1-axis]
        a, b = sorted((p[0][axis], p[1][axis]))
        key = (axis, round(coord, 6))
        cells.setdefault(key, []).append((a, b, round(p[0][2], 6), round(p[3][2], 6), g["source_object"]))
    runs = {}
    for key, items in cells.items():
        bands = {}
        for a, b, z0, z1, obj in items:
            bands.setdefault((z0, z1), []).append((a, b, obj))
        for band, row in bands.items():
            row.sort()
            cur = [row[0]]
            for it in row[1:]:
                if it[0]-cur[-1][1] > TOL:
                    runs.setdefault((key, band), []).append(cur); cur = []
                cur.append(it)
            runs.setdefault((key, band), []).append(cur)
    piers = []; headers = 0
    for (key, band), lst in sorted(runs.items()):
        axis, coord = key
        below = [(r[0][0], r[-1][1]) for (k2, b2), l2 in runs.items() if k2 == key and abs(b2[1]-band[0]) <= TOL for r in l2]
        for run in lst:
            lo, hi = run[0][0], run[-1][1]
            inside = sorted(v for v in below if v[1] > lo+TOL and v[0] < hi-TOL)
            if len(inside) >= 2 and any(inside[i+1][0]-inside[i][1] > TOL for i in range(len(inside)-1)):
                headers += 1
                continue
            k = min(end_panels, len(run))
            left = sum(b-a for a, b, _ in run[:k]); right = sum(b-a for a, b, _ in run[-k:])
            if left+right > hi-lo+TOL:
                left = right = (hi-lo)/2.
            elif left+right > hi-lo:
                right = hi-lo-left
            objects = sorted({o for _, _, o in run})
            xy = (lambda v: [v, coord] if axis == 0 else [coord, v])
            piers.append(dict(id=f"{'XY'[axis]}{coord:g}_Z{band[0]:g}-{band[1]:g}_X{lo:g}-{hi:g}",
                source=f"Mesh node positions: outermost {end_panels} panel(s) at each pier end; geometry idealization, NOT design detailing",
                source_objects=objects, start_xy_m=xy(lo), end_xy_m=xy(hi),
                z_min_m=band[0], z_max_m=band[1], start_boundary_m=left, end_boundary_m=right))
    return dict(profile=PROFILE, model_sha256=model_sha256, unlisted_policy="UNCONFINED_WEB",
                piers=piers, header_runs_web_only=headers, end_panels=end_panels)


def node_derived_manifest(data, model_sha256, *, end_panels=1, fibers=5):
    """Build a research-only boundary manifest from wall mesh coordinates.

    [REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]
    """
    layout = node_derived_pier_layout(data, model_sha256, end_panels=end_panels)
    result = derive_pier_manifest(data, model_sha256, {k: v for k, v in layout.items() if k in ("profile", "model_sha256", "unlisted_policy", "piers")}, fibers=fibers)
    result.update(status="NODE_POSITION_GEOMETRY_PEER_FSAM_RESEARCH_ONLY", boundary_length_rule="OUTERMOST_%d_MESH_PANELS_FROM_NODE_COORDINATES" % end_panels,
                  header_runs_web_only=layout["header_runs_web_only"], pier_count=len(layout["piers"]), project_verified=False)
    return result


def _main():
    import argparse
    p=argparse.ArgumentParser(description="Generate local wall panel inventory without assigning confinement")
    p.add_argument("--model-data",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--pier-layout",type=Path,help="Reviewed solid pier layout JSON; omit for unassigned inventory")
    mode.add_argument("--from-node-positions",action="store_true",
                      help="Boundary lengths read from wall mesh node coordinates (outermost --end-panels per pier end); research only")
    mode.add_argument("--archived-v156-research",action="store_true",
                      help="Exact historical V156 900 mm research-only boundary sensitivity")
    p.add_argument("--macro-fibers",type=int,default=5)
    p.add_argument("--end-panels",type=int,default=1)
    args=p.parse_args()
    if args.from_node_positions:
        raw=args.model_data.read_bytes()
        result=node_derived_manifest(json.loads(raw.decode('utf-8-sig')),hashlib.sha256(raw).hexdigest(),
            end_panels=args.end_panels,fibers=args.macro_fibers)
        with args.output.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2,allow_nan=False)
        print(result["status"],len(result["panels"]),"panels",result["pier_count"],"piers")
        return
    if args.archived_v156_research:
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
