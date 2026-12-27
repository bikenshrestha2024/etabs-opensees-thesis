"""U700 coupling-beam angle sensitivity. Run from repository root with U700 folder as argument."""
import math
import sys
from collections import Counter
from pathlib import Path
from replay import rd, register, np, read, save, here, d, need
from transfer import bypass


def geometry(header, deg):
    k, h = int(header['floor']), float(header['outer_height'])
    z = math.radians(deg)
    cover = d.cover(deg, h, 1728 if k == 25 else 0)
    reach = 1728*math.cos(z) + h*math.sin(z)
    return cover, reach


def action_rows(folder, sha, headers):
    model = folder/'OpenSees_Complete_Model_Data_V118.json'
    need(d.sha(model) == sha, 'stale model')
    combo = rd.combination_folders(folder,sha,state='ULS') | rd.combination_folders(folder,sha,state='SLS')
    need(len(combo) == 49, 'incomplete actions')
    a = rd.Actions(combo)
    need(len(set(a.names)) == 25 and a.wall_g.shape == (25,475,2,6), 'missing pairs')
    base = {r['beam']:r for r in read(here/f'U700_{folder.name}_Headers.csv')}
    need(set(base) == set(headers), 'header identities')
    force = np.abs(a.wall_g) + np.abs(a.wall_e)
    rows = []
    for j, wall in enumerate(a.walls):
        if wall['kind'] != 'COUPLING_BEAM':
            continue
        key = wall['member']
        b = headers[key]
        saved = base[key]
        k, n = int(b['floor']), int(b['cells'])
        old = float(b['alpha_deg'])
        new = 16.70 if k <= 9 else old
        need(float(wall['length_m']) == 2 and wall['material'] == 'M45', key)
        need(saved['sha'] == sha and float(saved['deg']) == old, 'saved identity')
        need(k > 9 or (n == 5 and int(b['side']) == 137 and old == 16.6), 'cage')
        area = 4*n*d.area(32)
        v, p = rd.diagonal_forces(force[:,j], 2.)
        need(v.shape == p.shape == (25,2) and np.isfinite(v+p).all(), 'pair axes')
        def index(deg):
            return rd.rc.diagonal_steel_mm2(v,p,fy=500,angle_deg=deg)/area
        before, after = index(old), index(new)
        orig = np.unravel_index(np.argmax(before),before.shape)
        ix = np.unravel_index(np.argmax(after),after.shape)
        need(math.isclose(float(saved['use']),before[orig],abs_tol=1e-10)
             and saved['case'] == a.names[orig[0]] and int(saved['face']) == orig[1], 'prior replay')
        cover, reach = geometry(b,new)
        min_deg=max_deg=None
        if k <= 9:
            # Each paired demand is convex on this interval and below one at 16.70.
            need(after.max()<=1 and cover>=40,'nominal angle failed')
            lo,hi=old,new
            if before.max()<=1:
                min_deg=old
            else:
                for _ in range(40):
                    mid=(lo+hi)/2
                    if index(mid).max()>1:lo=mid
                    else:hi=mid
                min_deg=hi
            lo,hi=new,new+.01
            need(geometry(b,hi)[0]<40,'cover upper bracket')
            for _ in range(40):
                mid=(lo+hi)/2
                if geometry(b,mid)[0]>=40:lo=mid
                else:hi=mid
            max_deg=lo
            need(index(max_deg).max()<=1,'upper endpoint demand')
        rows.append(dict(layout=folder.name,sha=sha,header=key,floor=k,groups=25,faces=2,
            steel_mm2=area,initial_deg=old,initial_use=before[orig],trial_deg=new,trial_use=after[ix],
            case=a.names[ix[0]],face=int(ix[1]),V_or_2M_kN=v[ix],N_kN=p[ix],
            changed_control=bool(orig!=ix),cover_mm=cover,reach_mm=reach,
            min_deg_in_bracket=min_deg,max_cover_deg=max_deg,
            use_minus_001deg=index(new-.01).max() if k<=9 else None,
            cover_plus_001deg_mm=geometry(b,new+.01)[0] if k<=9 else None,
            release='REJECT' if k<=9 else 'UNCHANGED_HOLD'))
    need(len(rows)==len({r['header'] for r in rows})==100 and d.sha(model)==sha, 'coverage')
    return rows


def jambs(headers, register):
    bounds = {r['pier']:r for r in read(here/'U700_CommonBoundaries.csv')}
    need(len(bounds)==225 and all(register[r['layout']]==r['sha'] for r in bounds.values()),'boundaries')
    records = []
    for j in read(here/'Jambs.csv'):
        pier, beam = j['pier'], j['header']
        z = bounds[pier]
        x0,x1 = map(float,pier.split('_')[-1][1:].split('-'))
        zone = (x1-x0)*1000/5
        cage = {k:int(headers[beam][k]) for k in ('floor','cells','side','bar_centre')}
        def band(deg):
            return min(bypass._barrier(dict(cage,alpha_deg=deg),zone,u,25,dt=8) for u in (-1,1))
        old = float(headers[beam]['alpha_deg'])
        new = 16.70 if cage['floor']<=9 else old
        before, after = band(old), band(new)
        need(math.isclose(before,float(j['tie_band_mm']),abs_tol=1e-6),'old obstruction')
        gross, net = (z[k+'_trigger']=='True' for k in ('gross','net'))
        records.append(dict(pier=pier,header=beam,floor=cage['floor'],jamb_m=j['jamb_m'],zone_mm=zone,
            trial_deg=new,prior_band_mm=before,trial_band_mm=after,blocked=after>100,
            gross_trigger=gross,net_trigger=net,gross_blocked=gross and after>100,
            net_blocked=net and after>100,source_layout=z['layout'],source_case=z['case'],release='HOLD'))
    need(len(records)==len({(r['header'],r['jamb_m']) for r in records})==200,'jamb identities')
    need(Counter(r['pier'] for r in records)==Counter({p:int(r['seats']) for p,r in bounds.items()}),'seat counts')
    need([sum(r[k+'_trigger'] for r in records) for k in ('gross','net')]==[76,80],'trigger check')
    return records


def main(root):
    reg = register(root)
    headers = {r['beam']:r for r in read(here/'Headers.csv')}
    ends = jambs(headers,reg)
    rows=[]
    for m, sha in sorted(reg.items()):
        group = action_rows(root/m,sha,headers)
        print(m,max(t['initial_use'] for t in group),max(t['trial_use'] for t in group),flush=True)
        rows.extend(group)
    need(len(rows)==700 and sum(r['initial_use']>1 for r in rows)==4,'baseline control')
    save('AngleHeaders',rows)
    save('AngleJambs',ends)
    print('Jambs',*[sum(r[k] for r in ends) for k in ['blocked','gross_blocked','net_blocked']])
    print('Peak',max(rows,key=lambda r:r['trial_use']))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
