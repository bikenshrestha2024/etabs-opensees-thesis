"""Offline evidence. Never import an exported model or start OpenSees.
[REF docs/source/docs/validation/20261230_REVIEW54/curves54.py.md]
"""
from pathlib import Path
from collections import Counter
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import math
import sys
import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / '20261230_REVIEW53'))
from coupling53 import root, read, rows, rev, out, check

dest = out / 'Study54/Review'
E, nu, fy = 200000., .3, 345.
eps0 = fy / E * math.sqrt(4/3 * (1 - nu + nu**2))
gam0 = fy / (math.sqrt(3) * (E / (2*(1+nu))))
frames, flags, cases, balance, files = [], [], [], [], []
base_pier = 'X6_Z0-2.5_X6-8'


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def record(h, p, job):
    path = h / p
    s = digest(path)
    files.append(dict(job=job, relative=p, sha256=s, bytes=path.stat().st_size))
    return s


def model(h, job):
    src = 'Direct_OpenSeesPy_Model.py'
    record(h, src, job)
    nodes, walls, plates, sections = {}, {}, {}, {}
    kinds = Counter()
    with (h/src).open(encoding='utf-8-sig') as fp:
        for line in fp:
            if line.startswith('ops.node('):
                v = line[9:].split(')')[0].split(', ')
                nodes[int(v[0])] = np.array(v[1:4], float)
            elif line.startswith("ops.nDMaterial('J2Plasticity', 8000001,"):
                k, g, y, yi, delta, hard = map(float, line.strip()[:-1].split(', ')[2:])
                check(np.allclose([k,g,y,yi,delta,hard],
                                  [E*1000/1.2,E*1000/2.6,345000,345000,0,0]), job)
                kinds['j2'] += 1
            elif line.startswith("ops.nDMaterial('PlateFiber', 8000002, 8000001)"):
                kinds['wrap'] += 1
            elif line.startswith("ops.section('LayeredShell', 8001"):
                v = line.strip()[:-1].split(', ')
                check(v[2:4] == ['3','8000002'], v)
                sections[int(v[1])] = float(v[4])
            elif line.startswith("ops.uniaxialMaterial('Pinching4',"):
                kinds['pinch'] += 1
            elif line.startswith("ops.element("):
                v = line.strip()[:-1].split(', ')
                kind = v[0].split("'")[1]
                kinds[kind] += 1
                if kind == 'ASDShellQ4' and int(v[1]) >= 8000000 and int(v[6]) in sections:
                    plates[int(v[1])] = (tuple(map(int,v[2:6])), sections[int(v[6])])
                if kind == 'E_SFI_MVLEM_3D':
                    check(v[6:8] == ['5', "'-thick'"], job)
                    walls[int(v[1])] = (tuple(map(int,v[2:6])), np.array(v[8:13],float))
    check(kinds['wrap'] == kinds['j2'] == 1 and len(plates) == len(walls) == 3200, (job,kinds))
    return nodes,walls,plates,kinds


def audit(h, w):
    job = w['job']
    nodes,walls,plates,kinds = model(h, job)
    for name in ['Full_Recorder_Index.json','Wall_Coupling_Targets.json',
                 'Wall_Plate_Peak_Strain.out','Wall_Plate_Peak_Force_Per_Metre.out']:
        record(h, name, job)
    ix = read(h/'Full_Recorder_Index.json')
    tags = ix['shell_elements']['steel_plate']
    rec = {r['file']:r for r in ix['native']}
    check(set(tags)==set(plates) and len(tags)==3200,job)
    pair = {8000000+i:tag for i,tag,_ in read(h/'Wall_Coupling_Targets.json')['walls']}
    row, levels, thick = {}, [], []
    for tag in tags:
        ns,t = plates[tag]
        rc,net = walls[pair[tag]]
        check(ns==rc and np.allclose(t+net,.6,atol=1e-9,rtol=0), (tag,ns,rc))
        levels.append(int(ix['storey_of'][str(pair[tag])])+1)
        thick.append(t)
        xyz = np.array([nodes[a] for a in ns])
        if (np.allclose(xyz[:,1],6) and np.allclose(xyz[:,2],[0,0,2.5,2.5])
                and xyz[:,0].min()>=5.999999 and xyz[:,0].max()<=8.000001):
            row[pair[tag]] = abs(xyz[1,0]-xyz[0,0])
    check(abs(sum(row.values())-2)<1e-6 and len(row)==6,(job,row))
    t = np.array(thick)
    check(all(tt == (.055 if max(t)>.04 and s<=5 else .036)
              for tt,s in zip(thick,levels)), job)
    def env(stem):
        filename = 'Wall_Plate_Peak_'+stem+'.out'
        check(rec[filename]['tags']==tags,filename)
        z = np.loadtxt(h/filename).reshape(3,3200,4,8)
        check(np.all(np.isfinite(z)) and np.allclose(np.max(abs(z[:2]),axis=0),z[2]),filename)
        return z[2,:,:,:3]
    strain = env('Strain')
    stress = env('Force_Per_Metre') / (t[:,None,None]*1000.)
    limits = [eps0,eps0,gam0]
    score = strain / limits
    peak = score.max(axis=(1,2))
    for i in np.flatnonzero(peak>1.0001):
        gp,comp = np.unravel_index(np.argmax(score[i]),(4,3))
        flags.append(dict(job=job,plate=tags[i],rc=pair[tags[i]],storey=levels[i],
                          t_mm=t[i]*1000,point=gp+1,channel=['eps11','eps22','gamma12'][comp],
                          absolute=strain[i,gp,comp],limit=limits[comp],ratio=peak[i]))
    cases.append(dict(job=job,variant=w['variant'],layout=w['layout'],event=w['event'],axis=w['axis'],
                      pairs=len(tags),low55=sum(t>.04),rc_arms=kinds['ElasticTimoshenkoBeam'],
                      pinching=kinds['pinch'],embedded=kinds['ASDEmbeddedNodeElement'],
                      eps11=strain[:,:,0].max(),eps22=strain[:,:,1].max(),gamma=strain[:,:,2].max(),
                      normal_limit=eps0,shear_limit=gam0,peak_ratio=peak.max(),outside=sum(peak>1.0001),
                      peak_tag=tags[peak.argmax()],storey=levels[peak.argmax()],
                      separate_abs11_MPa=stress[:,:,0].max(),separate_abs22_MPa=stress[:,:,1].max(),
                      separate_tau_MPa=stress[:,:,2].max(),shear_ratio=strain[:,:,2].max()/gam0))
    return row,max(t)


def cuts(h,w,put):
    d = h.parent.parent/'SignedCuts'
    job = w['job']
    if not w['finished_sha256']:
        return
    check(d.is_dir() and digest(h.parent.parent.parent/'Finished.json')==w['finished_sha256'],job)
    rec = read(d/'Receipt.json')
    check(record(h,'../../SignedCuts/Actions.f64',job)==rec['data_sha256'],job)
    raw = np.memmap(d/'Actions.f64',mode='r',dtype='<f8').reshape(-1,9001)
    time = raw[:,0]
    a = raw[:,1:].reshape(-1,375,24)
    check(len(time)==rec['states'] and len(rec['cuts'])==375 and np.all(np.diff(time)>0),job)
    err = np.zeros((375,6))
    for first in range(0,len(a),128):
        block = a[first:first+128]
        e = abs(block[:,:,:6]-block[:,:,6:12]-block[:,:,12:18]-block[:,:,18:])
        err = np.maximum(err,e.max(axis=0))
    check(np.max(err)<1e-6,(job,err.max()))
    for j,(pier,z) in enumerate(rec['cuts']):
        k = abs(a[:,j,0]).argmax()
        v,p,rc,link = a[k,j,::6]
        balance.append(dict(job=job,cut=j,pier=pier,z_m=z,t_s=time[k]+float(w['start_s']),
                            V_kN=v,plate_kN=p,rc_kN=rc,link_kN=link,plate_signed=p/v if v else None,
                            rc_signed=rc/v if v else None,link_signed=link/v if v else None,
                            err_kN=err[j,[0,1,3]].max(),err_kNm=err[j,[2,4,5]].max()))
    check(rec['cuts'][0]==[base_pier,0.0],job)
    put('transfer',base_pier+'@0',time,total_kN=a[:,0,0],plate_kN=a[:,0,6],
        rc_kN=a[:,0,12],link_kN=a[:,0,18],N_plate_kN=a[:,0,7],M_plate_kNm=a[:,0,8])

def histories(w,zf,sha):
    h = root(w)/'NONLINEAR_RC'/w['axis']
    job = w['job']
    check(record(h,'Member_History.f32',job)==sha,job)
    record(h,'Member_History_Index.json',job)
    width,t = audit(h,w)
    def put(kind,location,time,**series):
        x = np.asarray(time,float)
        df = pd.DataFrame({'elapsed_s':x,'record_s':x+float(w['start_s']),**series})
        check(np.all(np.diff(x)>0) and np.isfinite(df.values).all(), (job,kind))
        path = job+'/'+kind+'.csv'
        zf.writestr(path,df.to_csv(index=False,float_format='%.10g',lineterminator='\n'))
        for col in series:
            v = df[col].to_numpy()
            p = abs(v).argmax()
            frames.append(dict(job=job,kind=kind,location=location,channel=col,points=len(x),
                               max_gap_s=np.diff(x).max(),min=v.min(),max=v.max(),signed_peak=v[p],
                               record_s=df.record_s.iloc[p],path=path))
    def csv(name,**kw):
        record(h,name,job)
        return pd.read_csv(h/name,**kw)
    ix = read(h/'Member_History_Index.json')
    mat = np.memmap(h/'Member_History.f32',mode='r',dtype='<f4').reshape(-1,ix['columns'])
    clock = mat[:,0].astype(float)
    def group(name):
        g = next(a for a in ix['groups'] if a['category']==name)
        off = 1+g['first']
        m,n = len(g['members']),len(g['channels'])
        return g,mat[:,off:off+m*n].reshape(len(clock),m,n)
    for fam in ('BEAM','COLUMN'):
        g,arr = group(fam)
        ch = g['channels'].index
        _,end,ax,i = max((abs(col).max(),end,ax,int(abs(col).max(axis=0).argmax()))
                         for end in 'IJ' for ax in 'zy'
                         for col in [arr[:,:,ch('M'+ax.upper()+'_'+end)]])
        def vals(k):
            return arr[:,i,ch(k)].astype(float)
        put(fam.lower(),f"{g['members'][i]} / {g['tags'][i]} / {end} / {ax}",clock,
            M_kNm=vals('M'+ax.upper()+'_'+end),rotation_mrad=vals('theta_'+ax+'_'+end)*1000,
            curvature_km=vals('K'+ax.upper()+'_'+end)*1000,N_kN=vals('N'),
            axial_milli=vals('EPS_'+end)*1000)
    g,arr = group('WALL')
    v = arr[:,:,:2]
    i,j = np.unravel_index(abs(v).max(axis=0).argmax(),v.shape[1:])
    check(g['channels'][4+j].endswith('_vertical_stress'),job)
    put('panel',f"{g['tags'][i]} / panel {1+4*j}",clock,
        strain_milli=v[:,i,j]*1000,stress_MPa=arr[:,i,4+j]/1000)
    wt = np.array([width.get(tag,0.) for tag in g['tags']])
    check(np.isclose(wt.sum(),2.),job)
    ep = v[:,wt>0].mean(axis=2) @ wt[wt>0] / 2.
    pg,p = group('PIER')
    j = pg['members'].index(base_pier+'@0')
    if 'N_PLATE_kN' in pg['channels']:
        put('plate_average',base_pier+'@0',clock,wall_axial_milli=ep*1000,
            plate_mean_MPa=-p[:,j,7]/(2*t*1000),pier_mean_MPa=-p[:,j,1]/1200)
    tr = csv('Tracked_Wall_Stress_Strain.csv')
    for comp in (1,2,3):
        s = tr[tr.panel_component==comp]
        put('tracked'+str(comp),'Tracked RC panel / component '+str(comp),s.time_s,
            strain_milli=s.strain*1000,stress_MPa=s.stress_kN_m2/1000)
    roof = csv(f"BaseShear_RoofDisplacement_{w['axis']}.csv")
    put('roof','Global',roof.time_s,X_mm=1000*roof.roof_UX_m,Y_mm=1000*roof.roof_UY_m,
        Vx_MN=roof.base_shear_X_kN/1000,Vy_MN=roof.base_shear_Y_kN/1000)
    cb = csv('Coupling_Beam_History.csv')
    k = cb.filter(regex='_slip_m$').abs().max().idxmax().split('_')[0]
    put('coupling',k,cb.time_s,slip_mm=1000*cb[k+'_slip_m'],V_kN=cb[k+'_V_kN'],
        slip_span_milli=500*cb[k+'_slip_m'],gross_tau_MPa=cb[k+'_V_kN']/900.)
    record(h,'Buckling_Braces.json',job)
    braces = {str(b['source']):b for b in read(h/'Buckling_Braces.json')['braces']}
    if braces:
        bc = csv('Brace_History.csv')
        k = bc.filter(regex='_N_kN$').min().idxmin().split('_')[0]
        info = braces[k[1:]]
        area = math.pi*info['wall_m']*(info['width_m']-info['wall_m'])
        force,dl = bc[k+'_N_kN'],bc[k+'_extension_m']
        put('brace',k,bc.time_s,N_kN=force,extension_mm=dl*1000,
            chord_milli=dl/info['length_m']*1000,gross_MPa=force/area/1000)
    if w['layout'] in ['M2','M4','M6']:
        dev = csv('Device_Accepted_Step_History.csv',usecols=['time_s','element_tag','source_frame',
                  'relative_displacement_m','relative_velocity_m_s','signed_force_kN','sign_convention'])
        peak = dev.loc[dev.signed_force_kN.abs().idxmax()]
        d = dev[dev.element_tag==peak.element_tag]
        put('damper',str(peak.element_tag)+' / '+str(peak.source_frame)+' / '+str(peak.sign_convention),
            d.time_s,F_kN=d.signed_force_kN,stroke_mm=d.relative_displacement_m*1000,
            v_mm_s=d.relative_velocity_m_s*1000)
    cuts(h,w,put)


def main():
    dest.mkdir(parents=True, exist_ok=True)
    jobs = [w for w in rows(rev/'REVIEW_52/Windows.csv') if w['variant']!='Critical']
    members = {x['job']:x['member_sha256'] for x in rows(rev/'REVIEW_53/CouplingWindows.csv')}
    check(len(jobs)==len(members)==59 and len(set(w['job'] for w in jobs))==59,'duplicate or missing')
    with ZipFile(dest/'Curves54.zip','w',ZIP_DEFLATED,compresslevel=4) as zf:
        for i,w in enumerate(jobs):
            print(i,w['job'],flush=True)
            histories(w,zf,members[w['job']])
    check(len(balance)==3375,len(balance))
    for name,items in [('Balance',balance),('Trace',frames),('Plate',cases),('BeyondElastic',flags),
                       ('HistoryInputs',files)]:
        pd.DataFrame(items).to_csv(dest/(name+'54.csv'),index=False,lineterminator='\n')


if __name__ == '__main__':
    main()
