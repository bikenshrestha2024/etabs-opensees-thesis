"""Interaction sensitivity for current M0/M1/M3/M5 receiver topology only.
Check the host and estimated receiver resultants separately before conservative
addition. The global model already applies end loads via the brace workpoints.
Added pressure is an upper-bound sensitivity, not a second applied load case.
"""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'
from bearing import *
sys.path.insert(0,str(BASE/'Frame'))
import forces as source
rd=source.rd
study=BASE/'Cases'
def geometry(layout):
    path=study/layout/'OpenSees_Complete_Model_Data_V118.json'
    p=json.loads(path.read_bytes())
    sha256=sha(path)
    config=source.receipt(study,layout,p,sha256)
    rows=[r for r in read(ROOT/'Ports.csv')if r['layout']==layout]
    idx={str(f['object']):i for i,f in enumerate(p['frames'])if f['category'] in ('BRACE','COLUMN')}
    assert len(idx)==450+len(rows)
    assert set(r['brace']for r in rows)=={str(f['object'])for f in p['frames']if f['category']=='BRACE'}
    arms=defaultdict(list)
    groups=defaultdict(list)
    for r in rows:
        xyz=np.array([float(r[x])for x in ('x_m','y_m','z_m')])
        assert np.isclose(xyz[2],int(r['floor'])*H) and np.isclose(float(r['upper_m']),xyz[2]+H)
        vector=np.array([3*float(r['dx']),3*float(r['dy']),H])
        for key,val in [('foot',xyz),('upper',xyz+[0,0,H]),('apex',xyz+vector)]:
            assert np.allclose(p['nodes'][r[key]],val,atol=1e-6,rtol=0)
        assert p['frames'][idx[r['brace']]]['nodes']==list(map(int,[r['foot'],r['apex']]))
        if r['role']=='Column':
            col=p['frames'][idx[r['column']]]
            assert col['category']=='COLUMN' and col['nodes']==list(map(int,[r['foot'],r['upper']]))
            groups[r['foot']].append(r)
        else:
            assert r['role']=='Wall' and r['fixed']=='0'
        arms[r['apex']].append(r)
    peers={}
    for a,b in arms.values():
        assert int(a['fixed'])+int(b['fixed'])==1
        assert np.allclose([float(a['dx']),float(a['dy'])],[-float(b['dx']),-float(b['dy'])])
        peers[a['brace']]=b['brace']
        peers[b['brace']]=a['brace']
    summary=dict(layout=layout,model_sha256=sha256,config_sha256=config,arms=len(rows),pairs=len(arms),receivers=len(groups),wall_legs=sum(r['role']=='Wall'for r in rows),
         receiver_kN=sum(float(r['added_kN'])for r in read(ROOT/'Mass.csv')if r['layout']==layout),status='Mass and port geometry matched')
    return p,idx,groups,peers,rows,summary

@lru_cache(None)
def unit(dx,dy,fixed):
    return np.array([mech.rotate(port(a,b,fixed,0,1,0),(dx,dy))for a,b in [(1,0),(0,1)]])
@lru_cache(None)
def signs(n):
    return np.array(list(product((-1,1),repeat=n)))
def work(group,indices,paired):
    ids=[indices[b]for r in group for b in (r['brace'],paired[r['brace']])]
    assert len(set(ids))==len(ids)
    mat=np.vstack([unit(float(r['dx']),float(r['dy']),int(r['fixed']))for r in group])
    return ids,mat
def series(a,ids,mat):
    gravity=a.frame_g[:,ids,0,0]
    quake=a.frame_e[:,ids,0,0]
    for k,(g,e) in enumerate(zip(gravity,quake)):
        if a.signed[k]:
            for s in ((1,)if not e.any() else (1,-1)):
                yield k,s,(g+s*e)[None,:]@mat
        else:
            yield k,0,(g+signs(len(ids))*abs(e))@mat
def cases(a,k,s):
    key=a.names[k].replace('_PM_','_POS_' if s==1 else '_NEG_' if s==-1 else '_PM_')
    return dict(case=key,family='Gravity'if key=='ULS_GRAVITY'else key.split('_')[0]+'_'+key.split('_')[1],
                sign_basis='signed'if s else 'component envelope')
def column_checks(layout,a,ids,groups,peers):
    x=np.array([MID-.20,MID+.20])/H
    cut=np.array([1-x,x]).T
    matrix,facets=pads()
    equal=np.linalg.pinv(matrix)
    basis=np.r_[equal,-equal]
    outputs=[]
    ref={r['foot']:r for r in read(ROOT/'Bearing.csv')if r['layout']==layout and r['case']=='guided'}
    for foot,group in groups.items():
        col=group[0]['column']
        assert all(r['column']==col for r in group)
        i=ids[col]
        assert a.frames[i]['category']=='COLUMN'
        hi=a.frame_g[:,i]
        lo=a.frame_e[:,i]
        for k,s,u in series(a,*work(group,ids,peers)):
            g=cut.T@hi[k]
            if s:
                h=g+s*(cut.T@lo[k])
                ax=np.maximum(-h[:,0],0)
                moment=np.abs(h[:,4:6]).sum(axis=-1)
            else:
                e=cut.T@np.abs(lo[k])
                ax=np.maximum(-g[:,0]+e[:,0],0)
                moment=(np.abs(g[:,4:6])+e[:,4:6]).sum(axis=-1)
            pn=ax*1.e3/A
            pb=moment*1.e6/Z
            combined=(pn+pb).max()
            local=(np.max(np.abs(u[:,2]))+1.5*(MASS+EXTRA*len(group)))*1.e3/A
            pressure=np.max(basis@u.T)
            expected=float(ref[foot]['local_MPa'])
            outputs.append(dict(layout=layout,foot=foot,column=col,floor=group[0]['floor'],ports=len(group),**cases(a,k,s),
                axial_kN=ax.max(),combined_moment_kNm=moment.max(),P_host_MPa=pn.max(),PM_host_MPa=combined,
                diaphragm_local_MPa=local,side_equal_MPa=pressure,side_equal30=pressure/REF,
                diaphragm_local30=local/REF,added_axial30=(pn.max()+local)/REF,
                added_PM30=(combined+local)/REF,added_PM35=(combined+local)/(.65*.85*35),
                expected_diaph_MPa=expected,added_PM_expected30=(combined+expected)/REF,
                caution='Addition may double count brace effects. Actual interface requires local model.'))
    return outputs

def piername(r):
    x,y,z,dx=[float(r[i])for i in ('x_m','y_m','z_m','dx')]
    if dx:
        x0=min(x,x-2*dx)
        return f'X{y:g}_Z{z:g}-{z+H-1.5:g}_X{x0:g}-{x0+2:g}'
    return f'Y{x:g}_Z{z:g}-{z+H:g}_X6-12'

def wall_checks(layout,a,ids,rows,peers):
    # In-plane seam strip combines receiver face normal and vertical shear
    # with P-M and in-plane shear in the plate. Worst independent signs.
    share=36*200/(36*200+564*33.54102)
    cuts=defaultdict(list)
    for i,t in enumerate(a.walls):cuts[t['member']].append(i)
    result=[]
    for r in rows:
        if r['role']!='Wall':continue
        arm=r.copy()
        arm.update(dx='1',dy='0')
        name=piername(r)
        ix=cuts[name]
        assert ix,name
        xdir=name.startswith('X')
        b=2. if xdir else 6.
        assert all(abs(float(a.walls[i]['length_m'])-b)<1.e-6 for i in ix)
        length=(H-1.5 if xdir else TOP)-BOTTOM
        zmid=BOTTOM+length/2
        for k,s,u in series(a,*work([arm],ids,peers)):
            g=a.wall_g[k,ix]
            e=a.wall_e[k,ix]
            f=abs(g+s*e)if s else abs(g)+abs(e)
            sz=(f[...,0]/b+6*f[...,4]/b**2)/36
            tau=f[...,1]/b/36
            h,v,m=u[:,0],u[:,2],u[:,4]
            sn=(abs(h)/length+6*np.maximum(abs(m-zmid*h),abs(m+.30*v-zmid*h))/length**2)/36
            tv=abs(v)/length/36
            def peak(factor):
                normal=sn[:,None,None]
                vert=sz*factor
                shear=tv[:,None,None]+tau*factor
                return np.max(np.sqrt(normal**2+vert**2+normal*vert+3*shear**2)/310.5)
            result.append(dict(layout=layout,foot=r['foot'],brace=r['brace'],pier=name,floor=r['floor'],**cases(a,k,s),
                nominal_seam_MPa=sn.max(),nominal_shear_MPa=tv.max(),elastic_share=share,
                host_only=np.max(np.hypot(sz,sqrt(3)*tau)*share/310.5),
                local_vm=peak(0.),combined_vm=peak(share),full_steel_vm=peak(1.),
                caution='Independent in-plane interaction sensitivity. Excludes transverse action and post junction.'))
    return result
def run(names,quick):
    recap=[]
    for layout in names:
        p,idx,groups,peers,rows,summary=geometry(layout)
        print(summary,flush=True)
        recap.append(summary)
        if quick or not rows:continue
        folders=rd.design_folders(study/layout,summary['model_sha256'])
        assert len(folders)==49,len(folders)
        a=rd.Actions(folders)
        assert len(a.names)==25
        place=rd.member_places(p,a)
        ids={k:place[i]for k,i in idx.items()}
        for kind,values,metrics in [('Column',column_checks(layout,a,ids,groups,peers),'side_equal30 diaphragm_local30 added_axial30 added_PM30 added_PM35 added_PM_expected30'),
                                     ('Wall',wall_checks(layout,a,ids,rows,peers),'host_only local_vm combined_vm full_steel_vm')]:
            if not values:continue
            save('Host'+kind+'_'+layout,values)
            for family in sorted({r['family']for r in values}):
                z=[r for r in values if r['family']==family]
                print(kind,layout,family,len(z),[(k,round(max(r[k]for r in z),4),len(set(r['foot']for r in z if r[k]>1)))for k in metrics.split()])
        summary['status']='Geometry and 49 gravity, ESM, MRSM ULS/SLS folders checked'
    save('Receipts'+('_subset' if len(names)<4 else '_geometry' if quick else ''),recap)
if __name__=='__main__':
    args=[x for x in sys.argv[1:]if x in LAYOUTS]
    run(args or LAYOUTS,'--quick'in sys.argv)
