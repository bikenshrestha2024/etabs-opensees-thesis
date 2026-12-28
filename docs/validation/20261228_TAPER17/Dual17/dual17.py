"""Read-only audit of current ESM, MRSM, P-delta, period and dual frame evidence.
Run with Python 3.12 from anywhere, giving a study directory and optional output folder.
"""
import argparse, csv, hashlib, json, math, os, sys
from pathlib import Path
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def load(path):
    return json.loads(path.read_bytes())

def read_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def export(path,rows):
    if not rows:
        rows=[dict(status='No completed matching stage')]
    tmp=path.with_suffix('.tmp.csv')
    with tmp.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f, list(dict.fromkeys(key for r in rows for key in r)),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp,path)

def single(dir,filename):
    path,=dir.rglob(filename)
    return path

def close(a,b,abs_tol=1e-6,rel_tol=1e-8):
    assert math.isclose(a,b,abs_tol=abs_tol,rel_tol=rel_tol),(a,b)

def geometry(p,ids,tables):
    # Extract the effective wall areas from actual shells at the base. Group piers
    # along each wall line and preserve net area at openings.
    z=sorted(v['master_xyz'][2] for v in p['diaphragms'])
    np.testing.assert_allclose(np.diff([0]+z),[3.8 if i in (13,25) else 4 for i in range(1,26)])
    H=z[-1]
    groups={}
    for panel in p['shells']:
        prop=panel['properties']
        if panel['category']!='SHEAR WALL':
            continue
        pts=[p['nodes'][str(n)] for n in panel['nodes']]
        line=[xyz for xyz in pts if abs(xyz[2])<1e-6]
        if not line:
            continue
        a,b=line
        i=int(abs(a[0]-b[0])<1e-6)
        close(a[1-i],b[1-i])
        x,y=sorted((a[i],b[i]))
        assert y>x
        close(prop['thickness'],.6)
        groups.setdefault(('XY'[i],round(a[1-i],6)),[]).append((x,y,prop['thickness']))
    aw={}
    for axis in 'XY':
        lines=[sorted(v)for (a,t),v in groups.items() if a==axis]
        assert len(lines)==(2 if axis=='X' else 3)
        gross=individual=0.
        for spans in lines:
            wall_length=spans[-1][1]-spans[0][0]
            assert wall_length/H<=.9
            gross+=sum(t*(y-x)for x,y,t in spans)*(.2+(wall_length/H)**2)
            piers=[]
            for x,y,t in spans:
                if not piers or x-piers[-1][1]>1.e-6:
                    piers.append([x,y,t])
                else:
                    close(piers[-1][1],x)
                    piers[-1][1]=y
            individual+=sum(t*(y-x)*(.2+((y-x)/H)**2) for x,y,t in piers)
        aw[axis]=gross
        t=.075*H**.75/math.sqrt(gross)
        tables['Geometry'].append(dict(**ids,axis=axis,H_m=H,wall_lines=len(lines),grouped_Aw_m2=gross,
            empirical_s=t,cap_s=1.25*t,individual_piers_Aw_m2=individual,
            individual_piers_cap_s=1.25*.075*H**.75/math.sqrt(individual),
            other_system_cap_s=1.25*.05*H**.75))
    return aw

def cuts(root,ids,p,state,axis,sign):
    names=[f'ESM_{state}_E_{axis}_{s}_PARALLEL_{axis}E{sign}' for s in ('POS','NEG')]
    base=root/'03_ESM/RUNS'/('LINEAR_FOUNDATION_'+state)
    column={f['nodes'][0] for f in p['frames'] if f['category']=='COLUMN' and p['nodes'][str(f['nodes'][0])][2]==0}
    assert len(column)==18
    measures=[]
    for i,name in enumerate(names):
        file=single(base/name,name+'.csv')
        source=load(file.parent/'Linear_Combination_Source.json')
        factors=load(file.with_suffix('.json'))
        assert source['model_sha256']==factors['model_sha256']==ids['model_sha256']
        assert source['config_sha256']==factors['model_config_sha256']==ids['config_sha256']
        assert factors['E'+axis.lower()+'_factor']==[1,-1][i]
        if i==0:
            gravity=factors['load_pattern_factors']
        assert factors['load_pattern_factors']==gravity
        rows=read_rows(file)
        values={int(a['support_tag']):float(a['F'+axis.lower()+'_kN']) for a in rows if a['support_tag'].isdigit()}
        assert len(values)==32 and set(values)==set(source['physical_supports']) and column<values.keys()
        close(sum(values.values()),float(next(a for a in rows if a['support_tag']=='GLOBAL_RESULTANT')['F'+axis.lower()+'_kN']))
        measures.append(np.array([sum(val for tag,val in values.items()if (tag in column)==iscol) for iscol in (True,False)]))
    frame,wall=(measures[1]-measures[0])/2
    total=frame+wall
    close(total,source['esm_axes'][axis]['base_shear_kN'],abs_tol=.0001)
    return dict(**ids,state=state,axis=axis,eccentricity=sign,base_kN=total,frame_kN=frame,
                wall_kN=wall,frame_pct=100*frame/total,wall_pct=100*wall/total,
                scope='Signed ESM at supports, gravity cancelled',ESM_eligible=state=='SLS')

def mrsm(root,ids,state,output):
    path=single(root/'05_MRSM/RUNS'/state,'MRSM_Results_V132.json')
    results=load(path)
    assert set(results)=={a+'_E'+e for a in 'XY'for e in ('0','minus','plus')}
    for key,r in sorted(results.items()):
        assert r['model_sha256']==ids['model_sha256'] and r['modal_support_recovery']=='GRAVITY_TANGENT'
        axis=key[0]
        prefix=f'{state}_{key}_'
        info=read_rows(path.parent/(prefix+'Modal_Force_Equilibrium_V132.csv'))
        omega=np.array([m['omega_rad_s']for m in r['modal_rows']])
        assert len(omega)==len(info)==40
        beta=omega[None,:]/omega[:,None]
        rho=.02*(1+beta)*beta**1.5/((1-beta**2)**2+.01*beta*(1+beta)**2)
        def cqc(v):
            return float(np.sqrt(v@rho@v))
        def x(name):
            return np.array([float(a[name])for a in info])
        V=x('modal_inertia_base_shear_kN')
        R=x('modal_support_reaction_kN')
        np.testing.assert_allclose(V,r['modal_base_shears_kN'])
        np.testing.assert_allclose(R,x('native_support_kN')+x('tangent_increment_kN'),atol=1e-8)
        close(cqc(V),r['unscaled_modal_base_shear_kN'])
        scale=max(1,r['reference_ESM_base_shear_kN']/cqc(V))
        close(scale,r['force_scale'])
        close(scale*cqc(V),r['scaled_modal_base_shear_kN'])
        close(scale*cqc(R),r['scaled_support_base_shear_kN'])
        error=100*abs(cqc(V)-cqc(R))/cqc(V)
        close(error,r['support_cqc_error_percent'])
        assert error<.001 and r['modal_force_equilibrium_max_relevant_percent']<.001
        peak=max(r['stories'],key=lambda a:a['design_drift_ratio'])
        record=dict(**ids,state=state,axis=axis,case=key,reference_ESM_kN=r['reference_ESM_base_shear_kN'],
                    raw_kN=cqc(V),scale=scale,scaled_kN=scale*cqc(V),support_kN=scale*cqc(R),residual_pct=error,
                    drift_pct=100*peak['design_drift_ratio'],storey=peak['story_number'])
        archive=path.parent/(prefix+'Modal_Component_Values.npz')
        if archive.is_file():
            rows=read_rows(path.parent/(prefix+'Storey_Family_Actions.csv'))
            with np.load(archive,allow_pickle=False) as data:
                a=data['storey_family'][:,:,int(axis=='Y')]
                assert a.shape==(len(V),len(rows))
                np.testing.assert_allclose(rho,data['cqc_correlation'],atol=1e-10)
            vals={r['family']:a[:,i]for i,r in enumerate(rows)if r['storey']=='1' and r['cut']=='BOTTOM'}
            total=vals.pop('TOTAL')
            vals.pop('APPLIED_ABOVE')
            np.testing.assert_allclose(total,sum(vals.values()),atol=1e-6)
            # Signed covariance contribution to total CQC base shear, not an envelope sum.
            contribution={k:100*(v@rho@total)/(total@rho@total) for k,v in vals.items()}
            close(sum(contribution.values()),100)
            col=contribution['COLUMN']
            residual=100*abs(cqc(total)/cqc(V)-1)
            record.update(column_CQC_contribution_pct=col,noncolumn_CQC_contribution_pct=100-col,
                          wall_family_pct=contribution['SHEAR WALL'],other_shell_pct=contribution.get('SHELLMITC4',0),
                          embedded_constraint_pct=contribution.get('ASDEMBEDDEDNODEELEMENT',0),
                          family_vs_inertia_error_pct=residual)
        output.append(record)
    return results

def audit(study,name,tables):
    root=study/'Cases'/name
    if not (root/'OpenSees_Complete_Model_Config_V118.json').exists():
        tables['Stages'].append(dict(layout=name,status='Awaiting configuration'))
        return
    datafile=root/'OpenSees_Complete_Model_Data_V118.json'
    if not datafile.is_file():
        tables['Stages'].append(dict(layout=name,status='Awaiting data'))
        return
    ids=dict(layout=name,model_sha256=sha(datafile),config_sha256=sha(root/'OpenSees_Complete_Model_Config_V118.json'))
    p=load(datafile)
    areas=geometry(p,ids,tables)
    jobs={}
    for file in sorted(root.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json')):
        status=load(file)
        if any(status[k]!=ids[k]for k in ('model_sha256','config_sha256')):
            continue
        for step in status['jobs']:
            jobs[step['key']]=(step,file.parent)
    if not jobs:
        tables['Stages'].append(dict(**ids,status='Awaiting matched stage'))
        return
    done={k:f for k,(s,f) in jobs.items() if s['status']=='DONE'}
    for k,(s,f) in jobs.items():
        tables['Stages'].append(dict(**ids,stage=k,status=s['status'],attempt=f.name))
    manifest=study/'Build'/('Built'+name+'.json')
    built=load(manifest) if manifest.exists() else None
    if built:
        assert built['model_sha256']==ids['model_sha256'] and built['config']==ids['config_sha256']
    if 'GRAVITY' in done:
        g=load(done['GRAVITY']/'GRAVITY.log')
        assert g['ok'] and abs(g['global_vertical_residual_kN'])<1.e-4
        if built:
            close(g['applied_downward_load_kN'],built['full_D_L_kN'])
        row=dict(**ids,applied_kN=g['applied_downward_load_kN'],reaction_kN=g['total_vertical_reaction_kN'],
                 residual_kN=g['global_vertical_residual_kN'])
        if 'LOAD_PATH' in done:
            row['load_path_support_checks']=sum('PASS' in s and '32 supports' in s for s in jobs['LOAD_PATH'][0]['results'])
            assert row['load_path_support_checks']==6
        if 'IS_INITIAL' in done:
            initial=load(done['IS_INITIAL']/'IS_INITIAL/Initial.json')
            assert initial['model_sha256']==ids['model_sha256']
            for a in 'XY':
                row['initial_PDelta_'+a]=initial['summary'][a]['pdelta_ratio']
        tables['Gravity'].append(row)
    for state in ('ULS','SLS'):
        def stage(key,filename):
            k=key+'_'+state
            if k not in done:
                return None
            data=load(done[k]/k/filename)
            assert data['model_sha256']==ids['model_sha256'] and data['config_sha256']==ids['config_sha256']
            return data
        if 'COMBINATIONS_'+state in done:
            for axis in 'XY':
                for sign in ('plus','minus'):
                    tables['ESM_shares'].append(cuts(root,ids,p,state,axis,sign))
        ray=stage('RAYLEIGH','Rayleigh_Check.json')
        drift=stage('DRIFT','ESM_Drift_and_PDelta.json')
        modal=None
        if 'MODAL_'+state in done:
            modal=load(single(root/'04_MODAL/RUNS'/state,'NBC105_Modal_V111.json'))
            assert modal['model_sha256']==ids['model_sha256'] and modal['returned_modes']==40
        spectrum=None
        if 'MRSM_'+state in done:
            spectrum=mrsm(root,ids,state,tables['MRSM'])
        if not ray:
            continue
        assert ray['agrees']
        for axis in 'XY':
            r=ray['axes'][axis]
            fl=r['floors']
            assert len(fl)==25
            heights=np.diff([0]+[a['Height m'] for a in fl])
            np.testing.assert_allclose(heights,[3.8 if i in (13,25) else 4 for i in range(1,26)])
            H=sum(heights)
            close(H,99.6)
            W=sum(f['Wi kN'] for f in fl)
            if built:
                close(W,built['active_Table5_kN'])
            # Grouped-wall model uses gross 600 mm section, net concrete + plate region,
            # excluding openings from area and including them in the end-to-end length.
            aw=areas[axis]
            close(aw,r['aw_m2'])
            empirical=.075*H**.75/math.sqrt(aw)
            period=2*math.pi*math.sqrt(sum(x['Wi kN']*x['di m']**2 for x in fl)/(9.81*sum(x['Fi kN']*x['di m']for x in fl)))
            adopted=min(period,1.25*empirical)
            close(period,r['rayleigh_s'])
            close(empirical,r['empirical_s'])
            close(1.25*empirical,r['limit_s'])
            close(adopted,r['adopted_s'])
            row=dict(**ids,state=state,axis=axis,H_m=H,Aw_m2=aw,empirical_s=empirical,cap_s=1.25*empirical,
                     rayleigh_s=period,used_s=adopted,governs=r['governs'],W_kN=W)
            if drift:
                d=drift['summary'][axis]
                a=drift['esm_axes'][axis]
                close(adopted,a['adopted_s'])
                close(W,a['seismic_weight_kN'])
                row.update(ESM_kN=a['base_shear_kN'],ESM_eligible=a['eligible'],drift_pct=100*d['design_drift'],
                           limit_pct=100*d['limit'],storey=d['storey'],PDelta_at_drift=d['pdelta_ratio_at_worst_storey'],
                           peak_theta=d['theta_max'],theta_storey=d['theta_storey'])
            if modal:
                mode=max(modal['rows'],key=lambda x:x['U'+axis+'_participation_percent'])
                mass=modal['cumulative_U'+axis+'_percent']
                row.update(dominant_mode=mode['mode'],dominant_period_s=mode['period_s'],mass_pct=mass,
                           mass_90=mass>=90,modes_33Hz_plus=len(modal['modes_at_or_above_33_Hz']))
            if spectrum:
                runs=[v for k,v in spectrum.items() if k.startswith(axis)]
                for v in runs:
                    close(v['reference_ESM_base_shear_kN'],row['ESM_kN'])
                peak=max(v['scaled_modal_base_shear_kN']for v in runs)
                row.update(max_MRSM_kN=peak,peak_MRSM_drift_pct=100*max(a['design_drift_ratio'] for v in runs for a in v['stories']))
                if state=='ULS':
                    row.update(frame_required_kN=.25*max(peak,row['ESM_kN']),frame_status='Awaiting independent analysis')
                    source=study/'Frame/Common/Inputs/Sources.csv'
                    if source.exists():
                        for saved in read_rows(source):
                            if saved['layout']==name and saved['model_sha256']==ids['model_sha256']:
                                archive=source.parent/(name+'_quarter.npz')
                                assert saved['quarter_sha256']==sha(archive) and saved['config_sha256']==ids['config_sha256']
                                target=float(saved['quarter_'+axis.lower()+'_kN'])
                                close(target,row['frame_required_kN'])
                                row.update(frame_applied_kN=target,frame_error_kN=float(saved['error_kN']),
                                           frame_status='Force target verified. Check member strengths separately.')
            tables['Periods'].append(row)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks require Python without -O.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study',type=Path)
    parser.add_argument('destination',type=Path,nargs='?')
    args=parser.parse_args()
    study=args.study.resolve()
    assert (study/'Cases').is_dir()
    dest=args.destination or Path(__file__).resolve().parent/study.name
    tables={key:[] for key in ('Stages','Geometry','Gravity','Periods','ESM_shares','MRSM')}
    for i in range(7):
        audit(study,'M'+str(i),tables)
    for axis in 'XY':
        p=[r['empirical_s']for r in tables['Periods']if r['axis']==axis]
        if p:
            close(max(p),min(p))
    dest.mkdir(exist_ok=True,parents=True)
    for key,rows in tables.items():
        print(key,len(rows),flush=True)
        export(dest/(key+'.csv'),rows)
