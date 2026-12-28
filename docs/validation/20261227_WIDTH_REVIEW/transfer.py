"""Unchanged Standard M0 reinforcement applied to the other brace-only layouts.

Read-only replay of the corrected Level750/800 actions, 41 grouped combinations
per layout. No global solve. Keep all actual M0 segment boundaries. A brace
node often falls between different M0 bar sets. Use the lesser adjacent
sagging resistance for the mechanism, conditional on full development there.
The mechanism is a span check independent of the 1,750 zone assessments.
Development, receivers, joints, column links and wall checks are not rated.
"""
import argparse
import csv
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from directions import (HERE, actions, close, family, inputs, need,
                        np, rc, rd, table)

def columns(frame, saved):
    cols = table(frame / 'Columns.csv')
    register = {r['column']:r for r in saved}
    coords = defaultdict(list)
    for r in table(frame/'ColumnCoordinates.csv'):
        coords[r['cage']].append(tuple(float(r[k]) for k in ('x_mm','y_mm','diameter_mm')))
    curves = {}
    for name, points in coords.items():
        need(len(set(points)) == len(points) and set(points) == {(y,x,d) for x,y,d in points}
             == {(-x,y,d) for x,y,d in points}, 'Cage symmetry')
        layers = defaultdict(float)
        for x,y,d in sorted(points):
            layers[650+y] += rc.bar_area(d)
        curves[name] = (SimpleNamespace(area=sum(layers.values())),
                        rc.interaction(1300,1300,list(layers.items()),45,550))
    need(len(cols) == len({r['column']for r in cols}) == len(register) == 450, 'Column coverage')
    for r in cols:
        k = r['cage']
        q = register[r['column']]
        need(k == q['cage'] and int(r['segment']) == q['segment'] and len(coords[k]) == int(r['bars'])
             and float(r['size_mm']) == 1300 and float(r['fck_MPa']) == 45
             and float(r['longitudinal_fy_MPa']) == 550, 'Column identity')
        close(curves[k][0].area,r['steel_mm2'],'Actual cage steel area')
    return cols,curves

@lru_cache(None)
def strength(width,top,bottom,edge):
    return float(rc.moment_capacity(rc.beam_curve(width,1000,top,bottom,edge,45,550),0.))

def beam_bars(frame,width,saved):
    register = {(r['beam'],r['zone']):r for r in saved}
    out = {}
    for r in table(frame/'Beams.csv'):
        key = r['beam'],r['zone']
        b = register[key]
        need(key not in out and float(r['width_mm']) == width and float(r['depth_mm']) == 1000
             and float(r['grade_MPa']) == 550 and float(r['pull_kN']) == 0., 'Standard M0 beam')
        edge = 41. + float(r['inward_mm'])
        faces = []
        for side in ['top','bottom']:
            f = rc.Face(int(r[side+'_outer']),float(r[side+'_diameter_mm']),1)
            need(int(r[side+'_inner'])==0 and [f.count,f.diameter,1] == b[side], 'Single layer M0')
            close(f.area, r[side+'_area_mm2'], 'Beam area')
            close(rc.effective_depth(1000,f,edge),r[side+'_d_mm'],'Bar centroid')
            faces.append(f)
        top,bottom = faces
        h,s = strength(width,top,bottom,edge), strength(width,bottom,top,edge)
        close(h,r['hog_resistance_kNm'],'Hog resistance')
        close(s,r['sag_resistance_kNm'],'Sag resistance')
        for k,v in [('tie_mm','hoop_mm'),('pitch_mm','spacing_mm'),('links','legs')]:
            close(r[k],b['hoops'][v],k)
        out[key] = dict(r=r,edge=edge,faces=faces,h=h,s=s,segments=b['segments'])
    need(len(out) == len(register) == 1750 and len({i for v in out.values() for i in v['segments']}) == 3300,
         'M0 zone coverage')
    return out

def links(width,b,V,T,hinge):
    r = b['r']
    limits = [rc._beam_hoop_limits(V,T,width=width,depth=1000,edge=b['edge'],tension=f,
              fck=45,fy=550,hinge=hinge,smallest_bar=min(x.diameter for x in b['faces']),
              tie_centre=31+max(0,float(r['inward_mm']))) for f in b['faces']]
    pitch = float(r['pitch_mm'])
    rate = rc.bar_area(float(r['tie_mm']))/pitch
    # Separate areas, outer-leg torsion and pitch from the 4 MPa ceiling.
    return max(x[0] for x in limits), max(max(x[2]/(rate*int(r['links'])),x[3]/(rate*2.),
                    pitch/x[4]) for x in limits), max(x[2]/(rate*int(r['links'])) for x in limits)

def beams(width,name,p,a,place,bars,clear):
    pulls = rd.brace_pulls(p,place)
    need(bool(pulls)==(name!='M0'), 'No M0 pull, active pairs in braced layouts')
    used = set()
    spans = rd.beam_zones(p)
    families = np.array([family(n)[0] for n in a.names])
    V,T = [(np.abs(a.frame_g[...,i])+np.abs(a.frame_e[...,i])).max(axis=2) for i in [2,3]]
    rows,apexes = [],[]
    for sp in spans:
        beam = sp['beam']
        ix = sp['segments']
        idx = [place[i] for i in ix]
        r0,r1 = bars[beam,'START'],bars[beam,'END']
        q = clear[beam]
        close(sp['end_m']-sp['start_m'],6.,'Beam span')
        close(6.-sum(sp['half_width_m']),q['clear'],'Clear length')
        need(len({i in a.adjacent for i in idx})==1,'Beam amplification mapping')
        g = a.shear_gravity[idx]
        simple = np.abs(g[:,:,2]-(g[-1,1,4]-g[0,0,4])/6.)
        sway = 1.4*max(r0['h']+r1['s'],r0['s']+r1['h'])/q['L']
        hit = [(k,p['frames'][i]['nodes'][1]) for k,i in enumerate(ix[:-1])
               if p['frames'][i]['nodes'][1] in pulls]
        # Require exactly one physical host span for each active apex.
        if hit:
            need(len(hit)==1,'Multiple active apices')
            k,node = hit[0]
            need(node not in used and p['frames'][ix[k+1]]['nodes'][0]==node,'Apex continuity')
            used.add(node)
            force = pulls[node]
            ll = p['frames'][ix[k]]['end'] - sp['start_m'] - sp['half_width_m'][0]
            rr = q['clear'] - ll
            need(min(ll,rr)>0,'Apex outside clear span')
            left,right = sp['zones'][k:k+2]
            sag = min(bars[beam,z]['s'] for z in [left,right])
            carried = (r0['h']*rr + r1['h']*ll)/q['clear'] + sag
            required = force*ll*rr/q['clear'] + simple.max()*q['clear']**2/24.
            apexes.append(dict(width_mm=width,layout=name,storey=int(r0['r']['storey']),beam=beam,
                               node=node,force_kN=force,left_m=ll,right_m=rr,left_zone=left,right_zone=right,
                               min_sag_kNm=sag,required_kNm=required,carried_kNm=carried,
                               apex_use=required/carried,development='UNVERIFIED'))
        for z in dict.fromkeys(sp['zones']):
            b = bars[beam,z]
            r = b['r']
            close(sway,r['sway_kN'],'Fixed strength capacity')
            choose = [j for j,d in enumerate(sp['zones']) if d==z]
            need([ix[j]for j in choose]==b['segments'],'Segment identity')
            loc = [idx[j] for j in choose]
            v,t = V[:,loc].max(),T[:,loc].max()
            capacity = sway + simple[choose].max()
            pull=upper=0.
            if hit:
                arm = max(rr if j<=k else ll for j in choose)
                pull = force*arm/q['clear']+simple.max()
                upper = force*max(ll,rr)/q['clear']+simple.max()
            hinge = z!='MIDDLE' or bool(hit)
            tau,use,area = links(width,b,1.05*max(v,capacity,pull),t,hinge)
            max_tau,max_use,_ = links(width,b,1.05*max(v,capacity,upper),t,hinge)
            vals,cases = rd.zone_actions(p,a,place,sp,z)
            need(abs(vals[:,0]).max()<1.e-9,'Axial demand')
            m = 1.05*vals[:,1]
            tw = rc.torsion_moment(vals[:,2],width,1000)
            flex = np.maximum((m+tw)/b['h'],(tw-m)/b['s'])
            if name=='M0':
                for x,key in [(v,'analysis_kN'),(t,'T_kNm'),(capacity,'capacity_kN'),
                              (tau,'tau_MPa'),(flex.max(),'flexure'),(max(area,tau/4.),'links_use')]:
                    close(x,r[key],f'M0 {key}')
            row = dict(width_mm=width,layout=name,storey=int(r['storey']),beam=beam,zone=z,
                       adjacent=int(idx[0] in a.adjacent),V_kN=v,T_kNm=t,capacity_kN=capacity,
                       pull_kN=pull,max_pull_kN=upper,tau_MPa=tau,max_pull_tau_MPa=max_tau,
                       links=use,max_links=max_use,flexure=flex.max(),case=a.names[cases[flex.argmax()]],
                       esm=flex[families[cases]=='ESM'].max(),mrsm=flex[families[cases]=='MRSM'].max())
            rows.append(row)
    need(used==set(pulls) and len(rows)==1750 and len(spans)==750, 'Missing apices or zones')
    return rows,apexes

def column_directions(w,name,cols,curves,p,a,place,near):
    # Explicitly retain axial demands outside the curve as failures, with
    # infinite utilization, rather than extrapolating resistance.
    fam = np.array([family(n)[0] for n in a.names])
    for c in cols:
        i = int(c['segment'])
        f = p['frames'][i]
        need(f['category']=='COLUMN' and str(f['object'])==c['column'] and
             f['physical_width_m']==f['physical_depth_m']==1.3,'Column identity')
        close(f['length'],3.8,'Column height')
        j = place[i]
        cage, curve = curves[c['cage']]
        values, cases = a.bending_sets(j,[0,4,5])
        need(np.isfinite(values).all(),'Nonfinite signed forces')
        n,my,mz = np.moveaxis(values,-1,0)
        n = -n
        use = rc.column_use(cage,n,my,mz,size=1300,edge=56,fck=45,fy=550,height_mm=3800,curve=curve)
        capacity = rc.moment_capacity(curve,n)
        outside = (~np.isfinite(capacity)) | (capacity<=0.)
        need(np.array_equal(np.isposinf(use),outside) and not np.isnan(use).any(),'Interaction result')
        original = len(a.sets('frame',j,[0,4,5])[0]) if j in near else len(use)
        for kind in ['GRAVITY','ESM','MRSM','FRAME25']:
            ix = np.flatnonzero(fam[cases]==kind)
            k = ix[use[ix].argmax()]
            yield dict(width_mm=w,layout=name,column=c['column'],storey=c['storey'],cage=c['cage'],
                       family=kind,case=a.names[cases[k]],adjacent=int(j in near),
                       earthquake_factor=2.75 if k>=original else 1.,N_kN=n[k],My_kNm=my[k],Mz_kNm=mz[k],
                       curve_min_kN=min(curve[0]),curve_max_kN=max(curve[0]),
                       axial_outside=int(outside[k]),bending_use=use[k])

def summarize(w,l,f,rows,apexes,cols):
    return dict(width_mm=w,layout=l,storey=f,beam_zones=len(rows),
           beam_flex_over=sum(x['flexure']>1 for x in rows),beam_flex_peak=max(x['flexure'] for x in rows),
           beam_tau_over=sum(x['tau_MPa']>4 for x in rows),beam_peak_MPa=max(x['tau_MPa'] for x in rows),
           links_over=sum(x['links']>1 for x in rows),links_peak=max(x['links'] for x in rows),
           apexes=len(apexes),apex_over=sum(x['apex_use']>1 for x in apexes),
           apex_peak=max((x['apex_use'] for x in apexes),default=''),columns=len(cols),
           column_over=sum(x['bending_use']>1 for x in cols),column_peak=max(x['bending_use'] for x in cols),
           column_esm=max(x['esm'] for x in cols),column_mrsm=max(x['mrsm'] for x in cols),
           beam_over=sum(max(x['flexure'],x['tau_MPa']/4.,x['links'])>1 for x in rows),
           beam_max_over=sum(max(x['flexure'],x['max_pull_tau_MPa']/4.,x['max_links'])>1 for x in rows),
           beam_max_peak_MPa=max(x['max_pull_tau_MPa'] for x in rows),
           column_axial_outside=sum(x['axial_outside'] for x in cols),
           column_finite_peak=max((x['bending_use'] for x in cols if not x['axial_outside']),default=''),
           column_esm_over=sum(x['esm']>1. for x in cols),column_mrsm_over=sum(x['mrsm']>1. for x in cols),
           beam_esm_flex_over=sum(x['esm']>1. for x in rows),beam_mrsm_flex_over=sum(x['mrsm']>1. for x in rows))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=HERE.parent)
    ap.add_argument('--output',type=Path,default=HERE)
    ap.add_argument('--reserve',action='store_true')
    args=ap.parse_args()
    design = 'Reserve95' if args.reserve else 'Standard'
    prefix = 'Reserve95' if args.reserve else ''
    rd.BUCKLED_SHARE=.30
    need(rd.BRACE_FY==345 and rd.BRACE_NEIGHBOUR==2.75 and rc.table_20(45)==4,'Steel / stress basis')
    data=defaultdict(list)
    for w in [750,800]:
        study=args.root / f'Level{w}'
        sources={r['layout']:r for r in inputs(study,w)}
        frame=args.root / f'WidthReview/BaseDesign/{design}/U{w}'
        need(table(frame/'Sources.csv')==[sources['M0']],'Stale Standard schedule')
        sb,sc,_=json.loads((frame/'Recheck.json').read_bytes())
        bars=beam_bars(frame,w,sb)
        cols,curves=columns(frame,sc)
        clear={q['beam']:q for q in json.loads((frame/'Demand.json').read_bytes())}
        for name in ['M0','M1','M3','M5']:
            p,a,place,near=actions(study,w,sources[name])
            a.signed.extend([True]*16)
            a.adjacent={i:2.75 for i in near}
            need(len(a.signed)==len(a.names)==41 and bool(near)==(name!='M0'),'Case coverage')
            rows,apexes=beams(w,name,p,a,place,bars,clear)
            groups=defaultdict(list)
            for row in column_directions(w,name,cols,curves,p,a,place,near):
                groups[row['column']].append(row)
            result=[]
            for c in cols:
                cases=groups[c['column']]
                peak=max(cases,key=lambda x:x['bending_use'])
                if name=='M0':close(c['bending_use'],peak['bending_use'],'M0 column interaction')
                result.append(dict(peak,**{m.lower():max(x['bending_use'] for x in cases if x['family']==m)
                                         for m in ['ESM','MRSM']}))
            summary=summarize(w,name,'ALL',rows,apexes,result)
            print(design,w,name,' | '.join(f'{k}={summary[k]}' for k in ('beam_flex_over','beam_flex_peak',
                    'beam_tau_over','links_over','apexes','apex_over','column_over','column_axial_outside','column_finite_peak')),flush=True)
            data['TransferByLayout'].append(summary)
            for i in range(1,26):
                def level(recs):return [r for r in recs if int(r['storey'])==i]
                data['TransferByFloor'].append(summarize(w,name,i,level(rows),level(apexes),level(result)))
            data['TransferApexes'].extend(apexes)
            data['TransferZones'].extend(rows)
            data['TransferColumns'].extend(result)
            del p,a
    for key,rows in data.items():
        with (args.output/(prefix+key+'.csv')).open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

if __name__=='__main__':main()
