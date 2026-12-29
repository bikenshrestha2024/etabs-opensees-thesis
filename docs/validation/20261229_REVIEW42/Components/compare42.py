"""Compare completed M5 ULS cases. First key is the matched reference.
Run from the solver repository, using the same Python and input folders as check42.py.
"""
from check42 import Path, np, guard, batch, csv, gzip, math, collections, sys, read, rows, save, sha, ck

BASE=Path(__file__).resolve().parent
METHODS=('Gravity','ESM','MRSM')
SCOPE={'Gravity':'ULS gravity combination','ESM':'Static comparison only, ESM ineligible',
       'MRSM':'Nonconcurrent component bounds with residual inertia'}
def close(a,b,rtol=1e-8,atol=1e-6):
    assert math.isclose(float(a),float(b),rel_tol=rtol,abs_tol=atol),(a,b)
def compressed(folder,name):
    with gzip.open(folder/(name+'.csv.gz'),'rt',encoding='utf-8-sig') as fp:
        return list(csv.DictReader(fp))

def cut_layers(k,m,g,wall):
    """D+L signed cut forces of side-by-side shells. Do not apply these shares to seismic cases."""
    state,=g.parent.glob('*Response_State.npz')
    reported,=g.parent.glob('*Wall_Pier_Actions.csv')
    native={(r['set'],r['storey'],r['cut']):r for r in rows(reported) if r['kind']=='PIER_WALL_LINE'}
    runtime=m/'OpenSees_Runtime_V118/components'
    assembly=runtime/'model/assembly.py'
    recorder=runtime/'nbc105/wall_section_actions.py'
    mapping=m/'OpenSees_Complete_Element_Map_V118.json'
    area={i for name,v in read(mapping).items() if name.startswith('AREA:') for i in v}
    assert 'tags = element_map.get("AREA:" + name, [])' in recorder.read_text(encoding='utf8')
    assert 'wall_steel_plates.place_elastic' in assembly.read_text(encoding='utf8')
    with np.load(state,allow_pickle=False) as z:
        xyz=dict(zip(z['node_tags'],z['node_xyz']))
        nodes,p=z['element_nodes'],z['element_pointer']
        force=z['element_force'].reshape(-1,6)
        assert len(nodes)==len(force)==p[-1] and np.isfinite(force).all()
        cells={}
        for i,(tag,t) in enumerate(zip(z['element_tags'],z['element_types'])):
            if t!='ShellMITC4':continue
            ids=tuple(nodes[p[i]:p[i+1]])
            d=cells.setdefault(ids,{})
            layer='plate' if 8000000<=tag<8900000 else 'RC'
            assert (tag in area)==(layer=='RC')
            assert layer not in d and len(ids)==4
            d[layer]=force[p[i]:p[i+1]]
    assert len(cells)==3400
    edges=collections.defaultdict(list)
    for ids,d in cells.items():
        assert set(d)=={'RC','plate'}
        xyz4=np.array([xyz[t]for t in ids]).round(7)
        lo,hi=xyz4.min(axis=0),xyz4.max(axis=0)
        a=0 if lo[1]==hi[1] else 1
        assert lo[1-a]==hi[1-a] and lo[a]<hi[a] and lo[2]<hi[2]
        for cut,h,sgn in [('BOTTOM',lo[2],-1),('TOP',hi[2],1)]:
            mask=xyz4[:,2]==h
            assert mask.sum()==2
            q=np.array([sgn*d[t][mask,:3].sum(axis=0) for t in ('RC','plate')])
            edges['XY'[a],lo[1-a],cut,h].append((lo[a],hi[a],q))
    out=[]
    for r in wall:
        name,s,c=r['line'],r['storey'],r['cut']
        a='XY'.index(r['axis'])
        start,end=map(float,(r['start_m'],r['end_m']))
        bands=edges[r['axis'],float(r['plane_m']),c,round(float(r['z_m']),7)]
        strip=sorted((l,h,v) for l,h,v in bands if start<=l and h<=end)
        assert len(strip)==int(r['cells']) and strip[0][0]==start and strip[-1][1]==end
        assert all(i[1]==j[0] for i,j in zip(strip,strip[1:]))
        q=sum(v for l,h,v in strip)
        pair=q.sum(axis=0)
        ref=native.get((name,s,c))
        if ref:
            for col,v in zip(('V_X_kN','V_Y_kN','N_kN'),pair):
                close(v,ref[col],6e-7,2e-5)
        out.append(dict(model=k,case='1D+1L service',line=name,storey=s,cut=c,z_m=r['z_m'],axis=r['axis'],
            paired_cells=len(strip),plate_mm=r['plate_mm'],net_RC_m2=r['net_RC_m2'],steel_m2=r['steel_m2'],
            V_RC_kN=q[0,a],V_plate_kN=q[1,a],V_total_kN=pair[a],N_RC_kN=q[0,2],N_plate_kN=q[1,2],
            N_total_kN=pair[2],check='Matched signed native cut' if ref else 'Geometry only, native line absent'))
    assert len(native)==sum(r['check'].startswith('Matched') for r in out)==400
    return out,[state,reported,mapping,assembly,recorder]

def scales(k,m,b,modal,esm):
    mr,=(m/'05_MRSM').rglob('MRSM_Results_V132.json')
    assert modal['modes']==modal['modes_recovered']==96 and min(modal['mass_percent'].values())>=90
    assert modal['damping']==.05 and set(modal['cases'])=={a+'_E'+e for a in 'XY' for e in ('minus','plus')}
    out=[]
    for case,r in sorted(read(mr).items()):
        a=case[0]
        assert r['model_sha256']==b['model_sha256'] and r['axis']==a and r['limit_state']=='ULS'
        assert r['mass_participation_percent']>=90 and not esm[a]['eligible']
        close(esm[a]['seismic_weight_kN'],b['active_Table5_kN'])
        floor=r['reference_ESM_base_shear_kN']
        close(floor,esm[a]['base_shear_kN'])
        u=r['unscaled_modal_base_shear_kN']
        y=r['scaled_modal_base_shear_kN']
        close(max(u,floor),y)
        close(u*r['force_scale'],y)
        close(y,r['scaled_support_base_shear_kN'],1e-5)
        close(r['displacement_scale_from_7_5'],1)
        close(r['drift_amplification'],3.5)
        assert len(r['stories'])==25
        peak=max(r['stories'],key=lambda j:j['design_drift_ratio'])
        data=modal['cases'].get(case,{})
        if data:
            z=math.hypot(data['cqc_base_shear_kN'],data['residual_base_reaction_kN'])
            close(z,data['unscaled_base_shear_kN'])
            close(max(z,floor),data['scaled_base_shear_kN'])
            close(data['force_scale']*z,data['scaled_base_shear_kN'])
        out.append(dict(model=k,case=case,ESM_eligible=False,ESM_weight_kN=b['active_Table5_kN'],
            ESM_adopted_s=esm[a]['adopted_s'],ESM_reference_kN=floor,independent_unscaled_kN=u,
            independent_scale=r['force_scale'],independent_scaled_kN=y,support_kN=r['scaled_support_base_shear_kN'],
            independent_mass_pct=r['mass_participation_percent'],displacement_scale=r['displacement_scale_from_7_5'],
            drift_factor=r['drift_amplification'],drift_peak_pct=100*peak['design_drift_ratio'],drift_storey=peak['story_number'],
            combination_mass_pct=modal['mass_percent'][a],**{'combination_'+x:data.get(x,'') for x in next(iter(modal['cases'].values()))}))
    assert len(out)==6
    return out,mr

def direct(k,files,trials,headers):
    """Check selected beam companions back to native signed rows, plus all header component peaks."""
    need=collections.defaultdict(dict)
    for t in trials:
        for label in ('direct_','torsion_peak_'):
            for comp in ('V','T'):
                sign=int(t[label+comp+'_sign'])
                assert sign in (-1,1)
                case=t[label+'case'].replace('_PM_',('_POS_' if sign==1 else '_NEG_'))
                tag=str(100001+int(t[label+'segment']))
                cut=t[label+'cut']
                if t['method']=='ESM':
                    assert t[label+'V_sign']==t[label+'T_sign']
                name='Vz_kN' if comp=='V' else 'T_kNm'
                need[case][tag,cut,name]=(t['beam'],t[label+('V_kN' if comp=='V' else 'T_kNm')])
    static='CONCURRENT_SIGNED_STATIC_ACTIONS'
    spectral='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT'
    for name,lookup in need.items():
        path=files[name]['frame']
        with path.open(encoding='utf-8-sig',newline='') as f:
            rd=csv.reader(f)
            ix={n:i for i,n in enumerate(next(rd))}
            it,ic=ix['tag'],ix['cut']
            for q in rd:
                for field in ('Vz_kN','T_kNm'):
                    pair=lookup.pop((q[it],q[ic],field),None)
                    if not pair:continue
                    assert q[ix['combination']]==name and q[ix['object']]==pair[0]
                    assert q[ix['scope']]==(spectral if name.startswith('MRSM') else static)
                    close(q[ix[field]],pair[1])
                if not lookup:break
        assert not lookup
    wall={}
    hdr={(r['method'],r['member'],r['face']):r for r in headers}
    for case,t in files.items():
        mode=case.split('_')[0] if case!='ULS_GRAVITY' else 'Gravity'
        signs=read(t['wall'].with_name(case+'.json'))
        assert signs['case']==case
        factors=signs['load_pattern_factors']
        if mode=='Gravity':
            assert signs['Ex_factor']==signs['Ey_factor']==0
            assert factors['Self Weight']==1.2 and factors['Live']==1.5
        else:
            assert (factors['Self Weight'],factors.get('Live',0))==((.9,0) if '_STABILITY_' in case else (1.,.3))
            for a in 'XY':
                sign=(-1 if '_NEG_' in case else 1) if '_'+a+'_' in case else 0
                assert signs['E'+a.lower()+'_factor']==sign
        seen=set()
        for q in rows(t['wall']):
            name,cut=q['member'],q['cut']
            assert q['combination']==case and q['scope']==(spectral if mode=='MRSM' else static),(case,q['scope'],q['combination'])
            if q['kind']=='PIER':name+='@'+q['z_low_m']+'..'+q['z_high_m']
            key=mode,name,cut
            assert key not in seen,(case,key)
            seen.add(key)
            val=wall.setdefault(key,dict(method=mode,member=name,face=cut,kind=q['kind']))
            for x,y in (('P_kN','axial_kN'),('V_in_kN','shear_kN'),('M_in_kNm','moment_kNm'),('T_kNm','torsion_kNm')):
                raw=float(q[x])
                assert math.isfinite(raw)
                if abs(raw)>val.get(y,-1):
                    val[y]=abs(raw)
                    if x=='V_in_kN':val.update(governing=case,signed_shear_kN=raw)
        assert len(seen)==950
    assert len(wall)==2850
    for key,h in hdr.items():
        for f in ('axial_kN','shear_kN','moment_kNm','torsion_kNm'):close(h[f],wall[key][f])
        close(h['ratio'],h['envelope' if h['method']=='MRSM' else 'signed'])
    return [r for r in wall.values() if r['kind']=='PIER']

def study(k):
    guard()
    folder=BASE/k
    root,logs,_=batch.paths(batch.locate(),k)
    assert batch.snapshot(batch.locate(),k)[1]=='Complete' and not (root/'Build/Elastic.lock').exists()
    m=root/'Cases/M5'
    build=root/'Build/BuiltM5.json'
    b=read(build)
    assert b['model_sha256']==sha(ck.data(m)) and b['config_sha256']==sha(ck.config(m))
    assert b['layout']=='M5' and b['FVD']==0 and b['CHS']==112 and b['plated_piers']==225
    schedule={'C36R40':[36]*25,'L5R40':[55]*5+[36]*20,'U55R39':[55]*25}[k]
    assert read(ck.config(m))['core_trial']['plate_schedule_mm']==schedule
    g,=(m/'02_GRAVITY').rglob('Gravity_Result_V110.json')
    grav=read(g)
    assert grav['ok'] and grav['model_input_sha256']['OpenSees_Complete_Model_Data_V118.json']==b['model_sha256']
    r=grav['report']
    assert r['model_config_sha256']==b['config_sha256']
    close(b['full_D_L_kN'],b['dead_kN']+b['live_kN'])
    close(b['model_D_03L_kN']-b['removed_at_base_kN'],b['active_Table5_kN'])
    close(r['applied_vertical_load_kN'],b['full_D_L_kN'])
    close(r['applied_vertical_load_kN'],r['support_vertical_reaction_kN'])
    for t in rows(folder/'Hashes.csv'):
        assert sha(folder/t['file'])==t['sha256']
    files=collections.defaultdict(dict)
    src=rows(folder/'Sources.csv')
    assert len(set(t['path'] for t in src))==len(src)==100
    metadata={}
    for t in src:
        path=m/t['path']
        case=t['combination']
        assert t['model']==k and t['model_sha256']==b['model_sha256'] and t['config_sha256']==b['config_sha256']
        assert sha(path)==t['sha256'] and path.parents[2].name==case
        if 'Section' in path.name:files[case]['wall']=path
        if path.name in ('Native_Member_Actions.csv','Native_Member_Component_Envelopes.csv'):files[case]['frame']=path
        if path.name=='Linear_Combination_Source.json':
            x=read(path)
            assert x['wall_concrete']=='BESIDE_PLATE' and x['coupling_beam_basis']=='TBI'
            assert x['model_sha256']==b['model_sha256'] and x['config_sha256']==b['config_sha256']
            assert x==metadata.setdefault(x['method'],x)
    assert len(files)==33 and 'ULS_GRAVITY'in files and set(metadata)=={'ESM','MRSM'}
    assert all(c.replace('_NEG_','_POS_') in files and c.replace('_POS_','_NEG_') in files for c in files)
    assert metadata['MRSM']['esm_axes']==metadata['ESM']['esm_axes']
    sc,mr=scales(k,m,b,metadata['MRSM']['modal'],metadata['ESM']['esm_axes'])
    a={name:compressed(folder,name)for name in ('Beams','Columns','Braces','Headers','TrialDetail','WallReference')}
    a['TrialDetail']=[t for t in a['TrialDetail'] if t['width_mm']=='1168']
    assert all(t['nbc_klr_pass']=='True' for t in a['Braces'])
    assert all(t['model']==k for tag,v in a.items() if tag!='WallReference' for t in v)
    for t in a['WallReference']:
        assert t['scope']=='MRSM_INDEPENDENT_NONCONCURRENT' and float(t['plate_mm'])==schedule[int(t['storey'])-1]
        close(float(t['net_RC_m2'])+float(t['steel_m2']),t['gross_m2'])
    a['Pier']=direct(k,files,a['TrialDetail'],a['Headers'])
    layers,paths=cut_layers(k,m,g,a['WallReference'])
    a['Layers']=layers
    summary=dict(model=k,layout='M5',geometry=metadata['MRSM']['geometry'],screen=metadata['MRSM']['design_acceptance'],
        CHS=b['CHS'],FVD=b['FVD'],plated_piers=b['plated_piers'],dead_kN=b['dead_kN'],live_kN=b['live_kN'],
        D_L_kN=b['full_D_L_kN'],D_L_reaction_kN=r['support_vertical_reaction_kN'],
        D_L_down_mm=1000*abs(r['max_downward_vertical_displacement_m']),active_weight_kN=b['active_Table5_kN'],
        ESM_native_recheck=metadata['ESM']['esm_member_direct_recheck_max_residual'],
        MRSM_max_drift_pct=max(t['drift_peak_pct']for t in sc),model_sha256=b['model_sha256'],config_sha256=b['config_sha256'])
    hashes=[dict(model=k,file=p.name,bytes=p.stat().st_size,sha256=sha(p))for p in [build,g,mr,*paths,folder/'Hashes.csv']]
    import hashlib
    signs=[t['wall'].with_name(case+'.json') for case,t in sorted(files.items())]
    hashes.append(dict(model=k,file='33 sorted native combination JSON digests concatenated as ASCII',
        bytes=sum(p.stat().st_size for p in signs),sha256=hashlib.sha256(''.join(sha(p) for p in signs).encode('ascii')).hexdigest()))
    return a,summary,sc,hashes

def metrics(a):
    result={}
    def collect(name,member,keys,fields,count,select=lambda t:True,methods=METHODS):
        for method in methods:
            block=[r for r in a[name] if select(r) and r.get('method',method)==method]
            assert len(block)==count,(name,method,len(block))
            for field in fields.split():
                d={}
                for r in block:
                    loc=' / '.join(r[q] for q in keys.split())
                    v=float(r[field])
                    assert loc not in d and math.isfinite(v)
                    d[loc]=max(v,0) if field in ('compression_kN','tension_kN') else abs(v)
                result[method,member,field]=d
    collect('Beams','Beam','beam zone','V_direct_kN T_kNm moment_use shear_torsion links strength_use',1778)
    collect('Beams','Beam excluding R1168','beam zone','strength_use',1766,lambda t:float(t['width_mm'])!=1168)
    collect('TrialDetail','R1168 receiver','beam zone','direct_ratio torsion_kNm capacity_envelope_kN shear_torsion',12,methods=METHODS[1:])
    collect('Columns','Column','column storey','V_direct_kN T_kNm pmm shear links confinement strength',450)
    collect('Braces','CHS','brace segment','tension_kN compression_kN use',112)
    collect('Headers','Coupling beam','member face','shear_kN moment_kNm axial_kN ratio',200)
    collect('Pier','RC-map pier','member face','shear_kN axial_kN moment_kNm',750)
    collect('Pier','RC-map storey 2 Y12 base','member face','shear_kN axial_kN moment_kNm',1,
            lambda t:t['member'].startswith('Y12_Z4-8_X6-12@') and t['face']=='BOTTOM')
    collect('WallReference','Whole shear vs plate reference','line storey cut','V_in_kN whole_pier_reference',450,
            methods=('MRSM independent',))
    collect('Layers','Signed gravity magnitude','line storey cut','V_RC_kN V_plate_kN V_total_kN N_RC_kN N_plate_kN N_total_kN',450,
            methods=('Service D+L',))
    return result

def change(base,test,original,modified):
    assert original.keys()==modified.keys()
    out=[]
    for key,a in original.items():
        b=modified[key]
        method,member,field=key
        assert a.keys()==b.keys()
        hi=max(a,key=a.get);hj=max(b,key=b.get)
        diff={j:b[j]-a[j] for j in a}
        up=max(diff,key=diff.get);down=min(diff,key=diff.get)
        eps=1e-7*max(1,a[hi],b[hj])
        unit='kNm' if field.endswith('_kNm') else 'kN' if field.endswith('_kN') else 'ratio'
        scope=SCOPE.get(method,'Independent MRSM force envelope, no gravity' if method.startswith('MRSM') else 'Service gravity only')
        if field in ('shear_torsion','strength_use','capacity_envelope_kN','links','strength','shear'):
            scope+=' | includes capacity design bounds'
        if field=='whole_pier_reference':scope+=' | 1.3V / plate shear reference, no layer allocation'
        if member=='RC-map pier' or member=='RC-map storey 2 Y12 base':scope+=' | AREA shells and applicable corner links, excludes plate | @ gives vertical band in metres'
        out.append(dict(reference=base,model=test,method=method,member=member,metric=field,unit=unit,locations=len(a),
            ref_peak=a[hi],ref_location=hi,new_peak=b[hj],new_location=hj,
            peak_delta=b[hj]-a[hi],peak_change_pct=100*(b[hj]/a[hi]-1) if a[hi]>eps else '',
            ref_at_new_location=a[hj],new_at_ref_location=b[hi],max_delta=diff[up],max_delta_at=up,
            max_delta_from=a[up],max_delta_to=b[up],min_delta=diff[down],min_delta_at=down,
            increased=sum(t>eps for t in diff.values()),decreased=sum(t<-eps for t in diff.values()),
            above_ref=sum(v>1 for v in a.values()) if unit=='ratio' else '',
            above_new=sum(v>1 for v in b.values()) if unit=='ratio' else '',basis=scope))
    return out

def main(dest,base,*tests):
    keys=[base,*tests]
    assert tests and len(keys)==len(set(keys)) and not dest.exists()
    report=collections.defaultdict(list)
    layers=[]
    for key in keys:
        data,summary,sc,hashes=study(key)
        report['System'].append(summary)
        report['Scaling'].extend(sc)
        report['Sources'].extend(hashes)
        layers.extend(data['Layers'])
        for mode in METHODS:
            pier=[t for t in data['Pier'] if t['method']==mode]
            y12=next(t for t in pier if t['member'].startswith('Y12_Z4-8_X6-12@') and t['face']=='BOTTOM')
            for title,r in [('Governing RC-map shear',max(pier,key=lambda t:t['shear_kN'])),('RC-map storey 2 Y12',y12)]:
                report['Shear'].append(dict(model=key,method=mode,selection=title,pier=r['member'],face=r['face'],
                     combination=r['governing'],signed_shear_kN=r['signed_shear_kN'],scope=SCOPE[mode]+' | AREA shells and applicable corner links, excludes steel plate'))
        result=metrics(data)
        if key==base:original=result
        else:report['Impacts'].extend(change(base,key,original,result))
    dest.mkdir()
    for name,data in report.items():save(dest,name,data)
    with (dest/'GravityLayers.csv.gz').open('xb')as raw,gzip.GzipFile(fileobj=raw,mode='wb',mtime=0)as gz:
        import io
        with io.TextIOWrapper(gz,encoding='utf8',newline='')as fp:
            w=csv.DictWriter(fp,fieldnames=list(layers[0]),lineterminator='\n')
            w.writeheader();w.writerows(layers)
    save(dest,'Hashes',[dict(file=f.name,bytes=f.stat().st_size,sha256=sha(f))for f in sorted(dest.iterdir())])
    print(dest,len(report['Impacts']),'matched metrics,',len(layers),'signed service layer cuts')
if __name__=='__main__':
    main(Path(sys.argv[1]),*sys.argv[2:])
