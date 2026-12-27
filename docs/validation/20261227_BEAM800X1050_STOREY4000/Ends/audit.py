"""Current-inventory audit. No changes to assembled model masses or loads.
Dimensions here are envelopes. They exclude gussets, welds and shoe precision.
"""
from mass import *
import numpy as np
from itertools import combinations, product

def overlaps(A,B):
    return np.minimum(A[1],B[1])-np.maximum(A[0],B[0])
def box(c,size):
    c=np.array(c);d=np.array(size)/2
    return np.array([c-d,c+d])
def occupied(region,objects):
    selected=[]
    for r in objects:
        if min(overlaps(r,region))>1.e-7:
            selected.append(np.array([np.maximum(region[0],r[0]),np.minimum(region[1],r[1])]))
    area=0.
    for n in range(1,len(selected)+1):
        for combo in combinations(selected,n):
            cut=np.maximum(np.min([v[1]for v in combo],axis=0)-np.max([v[0]for v in combo],axis=0),0.)
            area+=np.prod(cut)*(-1)**(n+1)
    return area

def run():
    results=[];conflicts=[];inventory=[]
    for layout in LAYOUTS:
        case=BASE/'Cases'/layout
        path=case/'OpenSees_Complete_Model_Data_V118.json'
        p=json.loads(path.read_bytes())
        assert any(rec['model_sha256']==sha(path)and rec['layout']==layout for rec in read(ROOT/'Receipts_geometry.csv'))
        def xyz(node):return np.array(p['nodes'][str(node)])
        arms=[r for r in read(ROOT/'Ports.csv')if r['layout']==layout]
        sections=[r for r in read(ROOT/'Mass.csv')if r['layout']==layout]
        receiver_total=sum(float(r['added_kN'])for r in sections)
        w={k:sum(float(r[k])for r in sections)for k in FIELDS}
        steel=[];rc=[];plates=[];returns=[]
        chs=0.;t=0.
        for f in p['frames']:
            a,b=map(xyz,f['nodes'])
            if f['category']=='BRACE':
                q=f['properties']
                t=q['weight']*q['A']
                chs+=f['length']*t
            else:
                delta=np.abs(a-b)
                d=f['physical_depth_m']
                dims=np.where(delta>1.e-6,delta,f['physical_width_m'])
                c=(a+b)/2
                if f['category']=='BEAM':
                    c[2]-=d/2
                    dims[2]=d
                rc.append((f['category']+' '+str(f['object']),box(c,dims)))
        for sh in p['shells']:
            if sh['category']!='SHEAR WALL':continue
            xy=np.array(list(map(xyz,sh['nodes'])))
            delta=xy.max(axis=0)-xy.min(axis=0)
            assert (delta<1.e-6).sum()==1
            centre=(xy.max(axis=0)+xy.min(axis=0))/2
            rc.append(('Wall '+str(sh['object']),box(centre,np.where(delta>1.e-6,delta,sh['properties']['thickness']))))
            if sh['properties'].get('steel_plate_m'):
                plates.append(box(centre,np.where(delta>1.e-6,delta,sh['properties']['steel_plate_m'])))
        slots=set()
        bays=set()
        wall_arms=set()
        for arm in arms:
            foot=xyz(arm['foot'])
            top=xyz(arm['apex'])
            direction=np.array([float(arm['dx']),float(arm['dy']),0])
            u=np.array([direction[1],-direction[0],0])
            if arm['apex']not in bays:
                bays.add(arm['apex'])
                for side in (-1,1):
                    c=top+[0,0,SIDE-H]+u*side*.575
                    steel.append(('box '+arm['apex']+f'/{side}',box(c,abs(direction)*4.4+abs(u)*.3+[0,0,1.5])))
                c=top+[0,0,HEAD-H]
                steel.append(('head '+arm['apex'],box(c,abs(direction)*1.3+abs(u)*.85+[0,0,.59])))
            if arm['role']=='Column':
                if arm['foot']in slots:continue
                slots.add(arm['foot'])
                # Hollow sleeve. Ignore the intentional host column inside it.
                for lo,hi,width in [(BOTTOM,CHANGE,1.44),(CHANGE,TOP,1.60)]:
                    steel.append(('sleeve '+arm['column'],box(foot+[0,0,(lo+hi)/2],(width,width,hi-lo))))
            else:
                key=(arm['foot'],tuple(direction))
                assert key not in wall_arms
                wall_arms.add(key)
                steel.append(('post '+arm['brace'],box(foot+.50*direction+[0,0,MID],abs(direction)*.40+abs(u)*.56+[0,0,LEN])))
                returns.append(box(foot+.15*direction+[0,0,MID],abs(direction)*.30+abs(u)*.060+[0,0,LEN]))
        assert len(bays)*2==len(arms)
        main=np.array([x[1]for x in rc])
        for i,(name,env)in enumerate(steel):
            inventory.append(dict(layout=layout,part=name,**dict(zip(('xmin','ymin','zmin','xmax','ymax','zmax'),env.flatten()))))
            gap=np.minimum(main[:,1,:],env[1])-np.maximum(main[:,0,:],env[0])
            for j in np.where((gap>1.e-6).all(axis=1))[0]:
                if name.startswith('sleeve ')and rc[j][0]=='COLUMN '+name.split()[1]:continue
                conflicts.append(dict(layout=layout,a=name,b=rc[j][0],overlap_m3=np.prod(gap[j])))
            for n2,b in steel[:i]:
                d=overlaps(env,b)
                if min(d)>1.e-6:conflicts.append(dict(layout=layout,a=name,b=n2,overlap_m3=np.prod(d)))
        n=len(arms);b=len(bays);nc=len(slots);nw=len(wall_arms)
        key=(2*.39*.56*.44+4*pi*.18**2/4*.56)*STEEL
        measured=(b*(2*(.3*1.5-.17*1.32)*4.4+(1.3*.59-.39)*.85)*STEEL+
            nc*(((1.44**2-1.3**2)*(CHANGE-BOTTOM)+(1.6**2-1.3**2)*(TOP-CHANGE))*STEEL+1.3**2*.4*(STEEL-RC))+
            nw*(.4*.56*LEN*STEEL+.3*.060*LEN*(STEEL-RC)))
        gross=measured+80*b+45*n
        assert abs(gross-receiver_total)<1.e-6
        assert abs(sum(w.values())-receiver_total)<1.e-6
        existing_overlap=sum(occupied(r,plates+returns[:i])for i,r in enumerate(returns))
        correction=existing_overlap*(STEEL-RC)
        void_min=nc*(.340**2+20*pi*.052**2/4)*.4*(STEEL-RC)
        void_max=nc*(.340**2+56*pi*.052**2/4)*.4*(STEEL-RC)
        free=t*((n-nw)*.445333333333333+nw*.478666666666666)
        results.append(dict(layout=layout,model_sha256=sha(path),CHS_legs=n,apexes=b,box_count=2*b,column_hosts=nc,wall_arms=nw,
            **w,dimensioned_except_fittings_kN=measured,keys_within_heel_allowance_kN=key*n,
            unmeasured_hardware_remaining_kN=80*b+(45-key)*n,gross_receiver_kN=gross,
            global_full_CHS_kN=chs,receiver_over_full_CHS=gross/chs if n else '',
            bound_ignore_unknown_fittings_kN=measured+key*n,
            net_diaphragm_cutouts_min_kN=void_min,net_diaphragm_cutouts_max_kN=void_max,
            return_duplicate_solid_kN=correction,CHS_if_only_free_stub_kN=free,
            allowed_but_unmeasured_CHS_weight_kN=chs-free,
            receiver_solids_tested=len(steel),envelope_intersections=sum(r['layout']==layout for r in conflicts),
            note='Preserve solve weights. Fittings and shortened shafts require fabrication takeoff.'))
        print(layout,b,nc,nw,gross,chs,void_min,void_max,correction,free,len(conflicts))
    save('WeightAudit',results)
    save('Envelopes',inventory)
    if conflicts:save('EnvelopesReview',conflicts)
if __name__=='__main__':run()
