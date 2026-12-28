"""Bounded trial only. Run from the project root with the current study as argument."""
from pathlib import Path
from math import ceil, cos, sin, tan, pi, sqrt, radians, hypot
from collections import defaultdict
import csv
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Rebar'))
import cells
from cells import d


def _hook(w,h,inside,edge):
    # Ø32 bar, centred with matching offsets relative to both outer faces.
    centre = inside+h
    radius = inside+h/2
    bend = inside-16-sqrt(2)*abs(centre-edge)
    x,y = centre-radius/sqrt(2),centre+radius/sqrt(2)
    a = max(65,6*h)/sqrt(2)
    tail = []
    for j in (edge,w-edge):
        for k in (edge,w-edge):
            u = min(a,max(0,(j-x+k-y)/2))
            tail.append(hypot(j-x-u,k-y-u)-16-h/2)
    return min(tail),bend,w-h*1.5-y-a


def _trial(b):
    k = round((b['z_m']+1.5)/3.8)
    n,w,h,p,inside,edge,slope = (5,124,12,49,18,29,18.25) if k<=9 else (4,138,12,49,24,31,7.75 if k==25 else 19.5)
    a = radians(slope)
    H = n*w+25*(n-1)
    use = b['diagonal_needed_mm2']*d.bound(b['diagonal_angle_deg'],slope)/(n*4*d.area(32))
    clear = d.cover(slope,H,1728 if k==25 else 0)
    horizontal = 1728*cos(a)+H*sin(a)
    layer = (282+b['wall_bar_face_mm']+5-w)/2
    tail,bend,far = _hook(w,h,inside,edge)
    spaces = min(w-2*edge,2*edge+25)-32
    core = n*w*w
    gross = (w+80)*(H+80)
    ash = max(.18*(gross/core-1),.05)*p*w*45/500
    separate = max(.18*((w+80)**2/(w*w)-1),.05)*p*w*45/500
    ratio = ash/d.area(h)
    pitch_limit = min((w+80)/4,100)
    d.need(min(tail,bend,far)>=0 and p<=pitch_limit and p-2*h>=25 and spaces>=32 and ratio<=1,'hoop')
    d.need(use<=.95 and clear>=40 and horizontal<=1942 and layer-(101 if k<=5 else 85)>=25,'placement or force')
    # Original two-diameter bend mandrel, same cell footprint. For comparison only.
    prior_tail,prior_bend,_ = _hook(w,h,2*h,edge)
    return dict(beam=b['beam'],floor=k,cells=n,side=w,outer_height=H,link=h,pitch=p,
        inside_radius=inside,bar_centre=edge,alpha_deg=slope,axis_extension=1728+H/2*tan(a),
        layer_face_mm=layer,minimum_cover=clear,furthest_into_seat=horizontal,straight_clear=spaces,
        longitudinal_ratio=use,hoop_use_net=ratio,hoop_use_isolated=separate/d.area(h),
        hook_tail_clear=tail,corner_clear=bend,tail_opposite_clear=far,
        reference_radius24_bend_margin=prior_bend,reference_radius24_tail_clear=prior_tail,release='HOLD')


def _barrier(r,zone,direction,workgap,dt=8,begin=0):
    # Horizontal through-leaf link, using only the same-side Ø32 longitudinal column.
    # Quantify the intersection of z exclusion intervals over all x in the boundary.
    a = radians(r['alpha_deg'])
    edge,w,n = r['bar_centre'],r['side'],r['cells']
    radius = 16+dt/2+workgap
    # At any given x, intervals in local v overlap to form groups.
    v = sorted((j-(n-1)*.5)*(w+25)+side*(w/2-edge) for j in range(n) for side in (-1,1))
    intervals = []
    for row in v:
        if intervals and intervals[-1][1]>=row-radius:
            intervals[-1][1] = row+radius
        else:
            intervals.append([row-radius,row+radius])
    # For a fixed direction either left or right seat starts at the same elevation.
    z0 = 3800*r['floor']-750+direction*1000*tan(a)
    z1 = z0+direction*zone*tan(a)
    z0 += direction*begin*tan(a)
    d.need(zone+radius/cos(a)<1728*cos(a),'crossing outside anchorage')
    bands = [(max(z0,z1)+u/cos(a),min(z0,z1)+v/cos(a)) for u,v in intervals]
    return max((max(0,min(95000,hi)-max(0,lo)) for lo,hi in bands),default=0)


def _sweep(headers,jambs):
    test = []
    for j in jambs:
        line = j['pier'].split('_')[0]
        k,edge,zone = int(j['floor']),int(j['jamb']),int(float(j['zone']))
        # At a change in cage size choose the nearest relevant neighbour for each test.
        b,r = headers[line,k,edge]
        spans = {gap:[_barrier(r,zone,s,gap) for s in (1,-1)] for gap in (10,20,25)}
        # More permissive sensitivity with either existing leg station fixed in x.
        actual_link = int(float(j['link']))
        end_centres = [float(v) for v in j['centre_mm'].split()]
        shift = (float(j['end_db'])+actual_link)/2
        stations = [min(end_centres)-shift,max(end_centres)+shift]
        fixed={g:min(_barrier(r,station,s,g,actual_link,station) for s in (1,-1) for station in stations)
               for g in (10,15,20)}
        # End strip from cover up to the diagonal steel. Use a generous upper bound on Acc.
        depth = r['layer_face_mm']-25-40
        db = float(j['end_db'])
        lower = []
        for tie in (8,10,12,14,16,18,20):
            # Favour the tight r=1.5d inside bend, one-layer axial spacing & zero corner losses.
            req = max(db+2*tie,5*tie)
            if req > depth:
                continue
            # h>=actual depth. Net gross 564 and Acc <= 2*depth per unit length.
            # h*(Ag/Acc-1) >= 282-depth.
            use = .18*(25+tie)*(282-depth)*45/500/d.area(tie)
            lower.append((use,tie))
        trial = min(lower) if lower else (None,None)
        test.append(dict(pier=j['pier'],jamb=edge,floor=k,zone=zone,
            no_through_band_up_mm=spans[25][0],no_through_band_down_mm=spans[25][1],
            shortest_band_at_20=min(spans[20]),shortest_band_at_10=min(spans[10]),
            worst_lower_bound_fixed_x_20=fixed[20],worst_lower_bound_fixed_x_15=fixed[15],worst_lower_bound_fixed_x_10=fixed[10],
            available_shallow_core_mm=depth,bar=db,best_link_mm=trial[1],best_lower_bound=trial[0],
            reason='NO_LINK_FITS' if not lower else 'AREA_SHORT' if trial[0]>1 else 'REVIEW',
            release='HOLD'))
    return test


def _main():
    design = d.gather(Path(sys.argv[1]))
    cells.ROOT = HERE
    headers = {}
    records = []
    grouped = defaultdict(list)
    for b in design['coupling_beams']:
        r = _trial(b)
        grouped[b['wall_line'],r['floor']].append((b,r))
        for end in b['opening_m']:
            headers[b['wall_line'],r['floor'],int(end*1000)] = b,r
        records.append(r)
    sites=[d.mask(w,grouped) for w in design['walls']]
    with (HERE.parent/'Rebar/Jambs.csv').open(encoding='utf-8-sig') as f:
        jambs = list(csv.DictReader(f))
    d.need(len(jambs)==200 and len(headers)==200 and len(records)==100,'counts')
    results = _sweep(headers,jambs)
    for key in ('longitudinal_ratio','hoop_use_net','hoop_use_isolated','minimum_cover','layer_face_mm',
                'corner_clear','hook_tail_clear','reference_radius24_bend_margin','reference_radius24_tail_clear'):
        print(key, min(r[key] for r in records),max(r[key] for r in records))
    for key in ('no_through_band_up_mm','no_through_band_down_mm','worst_lower_bound_fixed_x_20','worst_lower_bound_fixed_x_15','worst_lower_bound_fixed_x_10','best_lower_bound'):
        values=[r[key] for r in results if r[key] is not None]
        print(key,len(values),sum(t>100 for t in values),min(values),max(values))
    d.need(all(min(r['no_through_band_up_mm'],r['no_through_band_down_mm'])>100 and r['reason']!='REVIEW' for r in results),'reassess bypass')
    d.need(sum(r['reference_radius24_tail_clear']<0 for r in records)==36,'bend sensitivity')
    print('studs',sum(t['studs_retained'] for t in sites),max(t['steel_only_use'] for t in sites))
    cells._out('Net',records)
    cells._out('Bypass',results)
    cells._out('Alternate_masks',sites)


if __name__ == '__main__':
    _main()
