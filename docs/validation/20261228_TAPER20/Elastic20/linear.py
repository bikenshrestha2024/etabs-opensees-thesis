"""Read and independently match offline Depth650_4000 member actions to P36 cages.

From the solver repository use python -B ../outputs/Elastic20/linear.py.
No global analysis, no queue edits and no use of NLTHA peaks. Linear envelopes
are project screens only. No design acceptance or nonlinear release.
"""
import os,sys,math,csv,json,hashlib,gc,ctypes
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
if not __debug__: raise RuntimeError('Assertions are required')
if os.name=='nt':
    if not ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40):
        raise OSError('Cannot set this process to Idle priority')
else:
    os.nice(15)
out=Path(__file__).resolve().parent
root=out.parent/'Depth650_4000'
mc=root/'MemberChecks'
frame=root/'Frame/Nominal/DirectPull'
inp=root/'Frame/Common/Inputs'
sys.path[:0]=[str(Path.cwd()),str(root/'Frame'),str(mc)]
import numpy as np
import families,run
import check as calc
from methods import groups
from components.nbc105 import reinforcement_design as rd, linear_foundation_combinations as lf
from components.model.support_case_contract import PROJECT_PRIMARY_32
run.configure()
assert Path(calc.__file__).resolve()==mc/'check.py'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def read(p):
    return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def write(name,values):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]))
        w.writeheader()
        w.writerows(values)

basis=read(root/'ResearchBasis.json')
assert basis['selection']=='Nominal/DirectPull' and basis['adjacent_RC_factor']==1.
assert sha(frame/'Recheck.json')==basis['section_schedule_sha256']
assert sha(frame/'EnvelopeLinks.csv')==basis['links_sha256']
assert sha(mc/'Common.json')==basis['member_schedule_sha256']
common=read(mc/'Common.json')
assert common['model_hashes']==basis['model_hashes'] and common['steel_fy_MPa']==550.
idx={r['path']:r['sha256']for r in rows(mc/'SHA256.csv')}
for name in ('methods.py','check.py','Common.json','ByMethod.csv'):
    assert sha(mc/name)==idx[name],name
method_rows=rows(mc/'ByMethod.csv')
book=families.schedule(frame)
stored={(r['layout'],r['family']):r for r in rows(frame/'LoadFamilies.csv')}
assert rows(frame/'Sources.csv')==rows(inp/'Sources.csv')
installed={r['layout']:r for r in rows(root/'Build/InstalledDesigns.csv')}
rules={
 'RC wall axial and in-plane moment':('Shear wall','Axial and in-plane bending','M/Mr(N) on net RC.'),
 'RC wall transverse moment':('Shear wall','Transverse bending','Transverse moment over weak-axis resistance at bounded axial force.'),
 'RC boundary compression':('Shear wall','Boundary compression','End-zone thrust over strength where confinement is required.'),
 'RC wall shear':('Shear wall','Shear stress','Net RC shear stress over the project stress limit.'),
 'P36 combined screen':('Steel plate','In-plane interaction','Elastic strain compatibility and reduced plastic resistance. Composite transfer unverified.'),
 'P36 shear':('Steel plate','Shear','Elastic strain compatibility. Estimated steel shear over plate resistance.'),
 'Coupling diagonal groups':('Coupling beam','Diagonal steel','Required over provided Fe550 diagonal steel area.'),
}
def audit(m):
    print(m,'verifying matching archived actions and installed cages',flush=True)
    folder=root/'Cases'/m
    ref=book['refs'][m]
    H=ref['model_sha256']
    assert H==basis['model_hashes'][m]==installed[m]['model_sha256']
    assert ref['config_sha256']==installed[m]['config_sha256']
    des,=(folder/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN').glob('*/Reinforcement_Design.json')
    assert sha(des)==installed[m]['design_sha256']
    design=read(des)
    assert design['model_sha256']==H and design['config_sha256']==ref['config_sha256']
    for key,digest in design['mapped_from'].items():
        assert sha(root/key)==digest,(key,digest)
    assert design['steel_fy_MPa']==550 and design['model_hashes']==basis['model_hashes']
    assert design['walls']==common['walls'] and design['coupling_beams']==common['coupling_beams']
    assert len(design['walls'])==225 and all(w['plate_mm']==36 for w in design['walls'])
    assert len(design['coupling_beams'])==100 and not design['approved']
    for r,q in zip(book['beam'],design['beams'],strict=True):
        assert str(q['beam'])==r['beam'] and q['zone']==r['zone']
        assert math.isclose(float(r['hog_resistance_kNm']),q['Mr_hogging_kNm'])
        assert math.isclose(float(r['sag_resistance_kNm']),q['Mr_sagging_kNm'])
        assert float(r['width_mm'])==q['width_mm']<=q['depth_mm']==float(r['depth_mm'])
        assert min(float(r['top_d_mm']),float(r['bottom_d_mm']))==min(q['top_effective_mm'],q['bottom_effective_mm'])
    for r,q in zip(book['column'],design['columns'],strict=True):
        assert (r['column'],r['cage'],int(r['storey']))==(str(q['column']),q['cage'],q['storey'])
    for key in ('Sources.csv','CalculationSources.csv'):
        assert sha(mc/m/key)==idx[m+'/'+key]
    for r in rows(mc/m/'CalculationSources.csv'):
        # The new Annex A horizontal bar reporting routine is outside these historic checks.
        if not r['module'].endswith('annex_a_rc_detailing'):
            assert sha(Path(r['module'].replace('.','/')+'.py'))==r['sha256'],r['module']
    case,a,evidence=calc.check_case(m)
    p=case.payload
    assert case.model_sha256==H and case.config_sha256==ref['config_sha256']
    assert evidence==rows(mc/m/'Sources.csv'),m
    folders=rd.design_folders(folder,H)
    digest=hashlib.sha256()
    for k,path in sorted(folders.items()):
        files=[path/(lf.MEMBER_ENVELOPES if k.startswith('MRSM') else lf.MEMBER_ACTIONS),path/lf.WALL_ACTIONS]
        if k=='ULS_GRAVITY':
            files.append(path/lf.CAPACITY_GRAVITY)
        files.append(path/lf.FOUNDATION_RECEIPT)
        receipt=read(files[-1])
        assert set(receipt['physical_supports'])==set(PROJECT_PRIMARY_32)
        assert set(receipt['wall_mesh_points'])==set(map(int,p['supports']))-set(PROJECT_PRIMARY_32)
        for f in files:
            digest.update(f'{k} {f.name} {sha(f)}\n'.encode())
    assert digest.hexdigest()==ref['files_sha256'] and len(folders)==49
    place=rd.member_places(p,a)
    assert len(p['frames'])-len(place)==int(ref['omitted_damper_hosts'])
    outrows=[]
    def push(method,member,check,ratio,storey,obj,case,n_members,over,remark,source,comparison=False):
        assert math.isfinite(ratio) and ratio>=0 and int(storey)in range(1,26)
        assert int(n_members)>0 and (ratio>1)==(int(over)>0)
        if method=='ESM_ULS':
            comparison=True
            remark+=' ULS ESM is a comparison for this tower.'
        if method.startswith('FRAME25'):
            remark+=' Isolated frame at 25% lateral force and full-building gravity components.'
        if method.endswith('_SLS'):
            remark+=' SLS force sensitivity.'
        status=('REVIEW' if ratio>1 else 'COMPARISON') if comparison else ('OVER' if ratio>1 else 'PASS')
        outrows.append(dict(layout=m,method=method,member=member,check=check,status=status,ratio=float(ratio),
            storey=int(storey),object=obj,case=case,n_members=int(n_members),above_one=int(over),
            remark=remark+' Limit 1.0.',source=source,model_sha256=H))
    original={ (r['group'],r['method']):r for r in method_rows if r['layout']==m }
    def reproduce(r):
        t=original[(r['group'],r['method'])]
        assert math.isclose(float(t['peak_use']),float(r['peak_use']),abs_tol=1.e-9)
        assert int(t['above_one'])==int(r['above_one']) and int(t['n_members'])==int(r['n_members'])
        assert t['model_sha256']==H
    cases=calc.wall_cases(m,H,a,design['walls'],design['coupling_beams'],p['wall_flexural_stiffness_basis'])
    floors={w['pier']:calc.level(w['z_m'])+1 for w in design['walls']}
    floors.update({c['beam']:c['floor'] for c in design['coupling_beams']})
    for r in cases:
        reproduce(r)
        if r['group'] not in rules:continue
        member,label,remark=rules[r['group']]
        push(r['method'],member,label,r['peak_use'],floors[r['critical']],r['critical'],r['case'],r['n_members'],r['above_one'],
             remark,'MemberChecks/ByMethod.csv',member=='Steel plate')
    braces=calc.braces(case,a) if int(ref['chs_count']) else []
    assert len(braces)==int(ref['chs_count'])
    if braces:
        for r in calc.brace_cases(m,H,a,braces):reproduce(r)
        for label,sign,key in [('Tension',1,'yield_kN'),('Compression',-1,'workpoint_buckling_kN')]:
            u=[]
            for b in braces:
                i=place[b['segment']]
                R=(sign*a.frame_g[:,i,:,0]+abs(a.frame_e[:,i,:,0])).max(axis=1)
                u.append(np.maximum(R,0.)/b[key])
            u=np.array(u)
            for method,indices in groups(a.names).items():
                values=u[:,indices];i,j=np.unravel_index(values.argmax(),values.shape)
                b=braces[i]
                push(method,'Brace',label,values[i,j],b['floor'],b['brace'],a.names[indices[j]],len(braces),
                     np.count_nonzero(values.max(axis=1)>1.),f"CHS 406.4 x 20. {key} = {b[key]:.2f} kN. K=1 full workpoint, E=200 GPa for buckling.",
                     f'MemberChecks/{m}/Braces.csv + signed member actions')
    q=inp/(m+'_quarter.npz')
    assert sha(q)==ref['quarter_sha256']
    with np.load(q,allow_pickle=False) as ar:
        assert ar['model_sha256'].item()==H and len(ar['case_names'])==16
        a.frame_g=np.concatenate((a.frame_g,ar['frame_g']))
        a.frame_e=np.concatenate((a.frame_e,ar['frame_e']))
        a.names+=ar['case_names'].tolist()
        a.signed+=[True]*16
    assert len(a.names)==41 and np.isfinite(a.frame_g).all() and np.isfinite(a.frame_e).all()
    assert [v for v in book['names'] if v.startswith(m+' ')]==[m+' '+v for v in a.names]
    a.adjacent={}
    beams=book['beam'];cols=book['column']
    data=families.audit_beams(p,a,place,beams)|families.audit_columns(p,a,place,cols)
    area=np.array([1300*(1300-56-float(r['largest_bar_mm'])/2.) for r in cols])
    data['column_direct_MPa']=1000*data['column_V_kN']/area
    labels={
        'beam_flexure':('Beam','Flexure and torsion',1.,'Face moment with 1.05 allowance and torsional equivalent over resistance.'),
        'beam_direct_MPa':('Beam','Direct shear and torsion',4.,'Equivalent shear stress over 4 MPa. Capacity shear and apex imbalance are separate.'),
        'column_PM':('Column','P-M-M',1.,'Biaxial demand at concurrent axial load or bounded spectrum signs.'),
        'column_direct_MPa':('Column','Direct shear stress',4.,'Maximum direct shear stress over 4 MPa. Excludes capacity shear and torsion.'),
    }
    for fam in families.FAMILIES:
        indices=[k for k,v in enumerate(a.names) if v.startswith(fam)]
        prior=stored[(m,fam)]
        assert int(prior['action_sets'])==len(indices)
        for name,arr in data.items():
            values=arr[indices]
            assert np.isfinite(values).all()
            if name in prior:assert math.isclose(float(prior[name]),values.max(),abs_tol=1.e-8),(m,fam,name)
            if name not in labels:continue
            member,label,limit,remark=labels[name]
            i,j=np.unravel_index(values.argmax(),values.shape)
            x=(cols if member=='Column' else beams)[j]
            obj=x['column'] if member=='Column' else x['beam']+' '+x['zone']
            push('Gravity' if fam=='ULS_GRAVITY' else fam,member,label,values[i,j]/limit,x['storey'],obj,a.names[indices[i]],
                len(values[0]),np.count_nonzero(values.max(axis=0)>limit),remark,
                'Frame/Nominal/DirectPull/LoadFamilies.csv + direct actions')
    assert len(outrows)==(73 if braces else 63)
    receipt=dict(layout=m,model_sha256=H,config_sha256=case.config_sha256,design_sha256=sha(des),
        signed_folders=len(folders),grouped_cases=len(a.names),frame_quarter_groups=16,force_hash=ref['files_sha256'],
        quarter_sha256=ref['quarter_sha256'],chs=len(braces),omitted_damper_hosts=ref['omitted_damper_hosts'],
        by_method_rows=len(outrows),review_over=sum(r['ratio']>1 for r in outrows),approval=False)
    print(m,len(outrows),'rows',receipt['review_over'],'over',flush=True)
    return outrows,receipt

if __name__=='__main__':
    allrows=[];files=[]
    for m in [f'M{i}'for i in range(7)]:
        v,receipt=audit(m)
        allrows.extend(v);files.append(receipt)
        gc.collect()
    write('LinearChecks.csv',allrows)
    write('LinearSources.csv',files)
    print('Verified',len(allrows),'rows',flush=True)
