"""Open U800 combination archives only. Refuse partial, stale and mismatched input."""
import sys,json,csv,hashlib
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from transfer import sha as digest,read,need,here,save,np,Counter
from components.nbc105 import reinforcement_design as rd


def triggers(A,piers):
    # Signed gravity + correlated ESM and independent modal envelopes, following rd.Actions.
    from collections import defaultdict
    peak={}
    stacks=defaultdict(list)
    for at,item in enumerate(A.walls):
        if item['kind']!='PIER':continue
        key=item['member']
        L=1000*float(item['length_m'])
        values,where=A.sets('wall',at,[0,4])
        stress_length=-values[:,0]*1e3/L + 6*np.abs(values[:,1])*1e6/(L**2)
        k=np.argmax(stress_length)
        peak[key]=max(peak.get(key,(-np.inf,'','')),(float(stress_length[k]),A.names[where[k]],item['cut']))
    for key,row in piers.items():
        line,band,span=key.split('_')
        low=float(band[1:].split('-')[0])
        stacks[line,span].append((low,key))
        row['stress_case']=peak[key][1]
        row['stress_cut']=peak[key][2]
        row['gross_MPa']=peak[key][0]/600
        row['net_MPa']=peak[key][0]/564
        row['seats']=0 if line.startswith('Y') else (2 if row['width_mm']==4000 else 1)
    for levels in stacks.values():
        need(len(levels)==25,'incomplete stack')
        for which in ('gross','net'):
            started=False
            for _,key in sorted(levels):
                row=piers[key]
                stress=row[which+'_MPa']
                started=stress>9 or (started and stress>=6.75)
                row[which+'_trigger']=started
    need(sum(r['seats'] for r in piers.values())==200,'nominal seats')
    need(all(not r['gross_trigger'] or r['net_trigger'] for r in piers.values()),'boundary logic')

def screen(A,name,sha):
    bar={r['beam']:r for r in read(here/'Headers.csv')}
    port={r['pier']:r for r in read(here/'Transfer.csv') if r['path']=='exchange'}
    heads=[]
    piers={}
    need(len(A.names)==25 and len(set(A.names))==25 and A.wall_g.shape==(25,475,2,6),'combinations')
    force=np.abs(A.wall_g)+np.abs(A.wall_e)
    need(np.isfinite(force).all(),'finite')
    for i,s in enumerate(A.walls):
        key=s['member']
        need(s['material']=='M45' and float(s['thickness_m'])==.6,'design')
        L=float(s['length_m'])
        if s['kind']=='COUPLING_BEAM':
            b=bar[key]
            need(L==2 and abs(float(s['z_high_m'])-float(s['z_low_m'])-1.5)<1e-6,'opening')
            V,N=rd.diagonal_forces(force[:,i],L)
            deg=float(b['angle'])
            demand=rd.rc.diagonal_steel_mm2(V,N,fy=500,angle_deg=deg)
            ix=np.unravel_index(demand.argmax(),demand.shape)
            area=float(b['As'])
            heads.append(dict(layout=name,sha=sha,beam=key,deg=deg,case=A.names[ix[0]],face=ix[1],
                V_or_2M_kN=V[ix],N_kN=N[ix],As_req=demand[ix],As_prov=area,use=demand[ix]/area,release='HOLD'))
        else:
            p=port[key]
            need(s['kind']=='PIER' and float(p['width'])==1000*L,'cut')
            v=force[:,i,:,1]
            ix=np.unravel_index(v.argmax(),v.shape)
            u=v[ix]/float(p['V_kN'])
            if key not in piers or v[ix]>piers[key]['V_kN']:
                piers[key]=dict(layout=name,sha=sha,pier=key,width_mm=round(1000*L),case=A.names[ix[0]],cut=s['cut'],face=ix[1],V_kN=v[ix],
                    full_pier_forced_interface_index=u*float(p['index']),steel_upper_local=p['index'],release='HOLD')
    need(len({r['beam'] for r in heads})==len(heads)==100 and len(piers)==225,'coverage')
    triggers(A,piers)
    return heads,list(piers.values())

def register(root):
    options=(here.parent/'Frame/Public/U800Gravity.csv',here.parent/'Frame/U800Gravity.csv',root.parent/'Frame/Public/U800Gravity.csv')
    g=next((p for p in options if p.is_file()),None)
    need(g is not None,'U800Gravity.csv missing')
    rows=read(g)
    reg={r['layout']:r['model_sha256'] for r in rows}
    need(len(rows)==len(reg)==7 and set(reg)=={f'M{i}' for i in range(7)},'manifest coverage')
    ordered='|'.join(reg[f'M{i}'] for i in range(7))
    need(hashlib.sha256(ordered.encode()).hexdigest()=='d7c45a0468f855b1c0a7f3acf5b6360deab836149ddbb386cce9ade9e1e50571','expected U800 register')
    return reg

def run(folder):
    need(folder.name in [f'M{i}' for i in range(7)] and folder.parent.name=='U800','U800 only')
    source=folder/'OpenSees_Complete_Model_Data_V118.json'
    sha=digest(source)
    need(sha==register(folder.parent)[folder.name],'model differs from U800Gravity.csv')
    m=json.loads(source.read_bytes())
    for kind,dimensions in [('BEAM',(.8,1.)),('COLUMN',(1.3,1.3))]:
        dims={(r['physical_width_m'],r['physical_depth_m']) for r in m['frames'] if r['category']==kind}
        need(dims=={dimensions},kind)
    from components.model.damper_hosts import review_path
    file=review_path(folder,sha)
    legs={str(r['source_frame']) for r in json.loads(file.read_bytes()).get('proposed',[])} if file.is_file() else set()
    bars={str(r['object']):r for r in m['frames'] if r['category']=='BRACE'}
    need(legs<=set(bars) and all(r['properties'].get('round_m')==[.4064,.02] for key,r in bars.items() if key not in legs),'CHS or review missing')
    walls=[r for r in m['shells'] if r['category']=='SHEAR WALL']
    openings=[tuple(np.mean([m['nodes'][str(t)][:3] for t in r['nodes']],axis=0).round(5)) for r in walls if r['properties'].get('steel_plate_m') is None]
    ref={(x,y,round(3.8*k-.75,5)) for x in (8.5,9.5,14.5,15.5) for y in (6,12) for k in range(1,26)}
    need(len(openings)==200 and set(openings)==ref and sum(r['properties'].get('steel_plate_m')==.036 for r in walls)==3200 and len(walls)==3400,'plate')
    combos=rd.combination_folders(folder,sha,state='ULS')|rd.combination_folders(folder,sha,state='SLS')
    need(len(combos)==49 and all(any(v.startswith(a+'_'+b+'_') for v in combos) for a in ['ESM','MRSM'] for b in ['ULS','SLS']),'49 folders')
    from components.nbc105.linear_foundation_combinations import WALL_ACTIONS
    need(Counter(k[:8]for k in combos)=={'ESM_ULS_':16,'MRSM_ULS':16,'ESM_SLS_':8,'MRSM_SLS':8,'ULS_GRAV':1},'source coverage')
    sources=[dict(layout=folder.name,model_sha256=sha,case=k,wall_sha256=digest(p/WALL_ACTIONS))for k,p in sorted(combos.items())]
    heads,piers=screen(rd.Actions(combos),folder.name,sha)
    need(sha==digest(source),'model changed during read')
    need(all(digest(combos[r['case']]/WALL_ACTIONS)==r['wall_sha256'] for r in sources),'changed action')
    for label,group in [('Sources',sources),('Headers',heads),('Piers',piers)]:
        save('U800_'+folder.name+'_'+label,group)
    print(folder.name,sha[:10],max(t['use'] for t in heads),max(p['full_pier_forced_interface_index'] for p in piers))

def common():
    # Only after seven successful layout reads. Envelope before the continuity check.
    from collections import defaultdict
    by=defaultdict(list)
    for i in range(7):
        for row in read(here/f'U800_M{i}_Piers.csv'):
            by[row['pier']].append(row)
    need(len(by)==225 and all(len(t)==7 for t in by.values()),'common coverage')
    rows=[]
    stacks=defaultdict(list)
    for name,data in by.items():
        worst=max(data,key=lambda q:float(q['gross_MPa']))
        plane,z,span=name.split('_')
        stacks[plane,span].append((float(z[1:].split('-')[0]),worst))
    for values in stacks.values():
        gross=net=False
        for _,r in sorted(values):
            g,n=float(r['gross_MPa']),float(r['net_MPa'])
            gross=g>9 or (gross and g>=6.75)
            net=n>9 or (net and n>=6.75)
            rows.append(dict(pier=r['pier'],layout=r['layout'],sha=r['sha'],case=r['stress_case'],cut=r['stress_cut'],
                             seats=r['seats'],gross_MPa=g,net_MPa=n,gross_trigger=gross,net_trigger=net,release='HOLD'))
    save('U800_CommonBoundaries',rows)
    print('Common seats, gross and net',*[sum(int(r['seats']) for r in rows if r[s+'_trigger']) for s in ('gross','net')])

if __name__=='__main__':
    need(len(sys.argv)>1,'specify U800 folder or M0 to M6 subdirectories')
    for arg in sys.argv[1:]:
        root=Path(arg).resolve()
        if root.name=='U800':
            for index in range(7):run(root/f'M{index}')
            common()
        else:run(root)
