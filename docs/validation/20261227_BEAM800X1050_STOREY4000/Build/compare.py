"""Compare the corrected unbraced and conventional layouts only, with matched prior weights."""
from pathlib import Path
import sys,csv,json,math,hashlib,os
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.model import outrigger_layout as L
root=Path(__file__).resolve().parents[1]
h=root/'Build'
def read(file):
    with file.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def save(k,rows):
    with (h/(k+'.csv')).open('w',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def pick(rows,**kw):return [r for r in rows if all(r[k]==v for k,v in kw.items())]
def peak(rows,key='use'):return max((float(r[key])for r in rows),default=None)
def main():
    assert __debug__
    old=root.parent/'Level800/Build'
    g=read(h/'Weights.csv')
    assert [r['layout']for r in g]==['M0','M1','M3','M5']
    summary=[];history=[];grades=[]
    data={k:read(h/(k+'.csv'))for k in ('Braces','PierSizing','Panels','Periods','Spectrum','Jobs','AppliedFactors')}
    data['Headers']=read(root/'Plate/Headers.csv')
    data['Contact']=read(root/'Plate/Contact.csv')
    for r in g:
        m=r['layout'];p=root/'Cases'/m
        original,=pick(read(old/'Weights.csv'),layout=m)
        cfg=json.loads((p/L.CONFIG).read_bytes())
        assert cfg['height_study']['parent']==original['model_sha256'] and cfg['height_study']['storey_height_m']==4.
        assert cfg['roof_trial']['reinforcement_trial_MPa']==550 and not cfg['outrigger_layout']['damped']
        raw=(p/L.MODEL).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==r['model_sha256']
        model=json.loads(raw)
        part={k:pick(v,layout=m) for k,v in data.items()}
        for group in part.values():
            assert all(row['model_sha256']==r['model_sha256']for row in group)
        assert len(part['Jobs'])==13 and {a['status']for a in part['Jobs']}=={'DONE'}
        assert len(part['AppliedFactors'])==49 and len(part['Periods'])==4 and len(part['Spectrum'])==12
        assert len(part['PierSizing'])==225 and len(part['Panels'])==350 and len(part['Contact'])==225
        for state in ['ULS','SLS']:
            plans=[]
            for fy in [500,550]:
                os.environ['OPENSEES_LINTEL_FY_MPA']=str(fy)
                plan=lintel_beam_hinge_plan(model,'TBI',with_demand=False,model_dir=p,limit_state=state,support_case='PHYSICAL_32')
                assert len(plan)==100
                for entry in plan.values():
                    assert entry.pop('fy_mpa')==fy and entry['depth_m']==1.5 and not entry['vu_kN'] and entry['ln_m']==2.
                plans.append(plan)
            assert plans[0]==plans[1]
            grades.append(dict(layout=m,state=state,elastic_beams=100,changed_beyond_fy_label=0,design_MPa=550,nonlinear='HOLD'))
            for ax in 'XY':
                now,=pick(part['Periods'],state=state,axis=ax)
                before,=pick(read(old/'Periods.csv'),layout=m,state=state,axis=ax)
                prior=pick(read(old/'Jobs.csv'),layout=m)
                assert len(prior)==13 and all(i['model_sha256']==original['model_sha256'] and i['status']=='DONE' for i in prior)
                spec=[i for i in part['Spectrum'] if i['state']==state and i['case'].startswith(ax+'_')]
                assert len(spec)==3
                row=dict(layout=m,state=state,axis=ax,storey_mm=4000,clear_mm=2950)
                for k in ['active_Table5_kN','T1_s','used_s','ESM_kN','drift_pct']:
                    x=float((original if k=='active_Table5_kN' else before)[k])
                    y=float((r if k=='active_Table5_kN' else now)[k])
                    row.update({k+'_old':x,k:y,k+'_change_pct':100*(y/x-1)})
                row.update(MRSM_peak_drift_pct=peak(spec,'peak_drift_pct'),MRSM_peak_kN=peak(spec,'inertia_CQC_kN'),
                    limit_pct=now['limit_pct'],mass_pct=now['mass_pct'],theta=now['theta'],Pdelta=now['pdelta'],eligible=now['ESM_eligible'])
                history.append(row)
        cb=pick(part['Headers'],variant='original');alt=pick(part['Headers'],variant='R96')
        assert len(cb)==len(alt)==100
        flags=lambda table,k='use':sum(float(i[k])>1 for i in table)
        summary.append(dict(layout=m,gravity_kN=r['full_D_L_kN'],W_kN=r['active_Table5_kN'],brace_count=len(part['Braces']),
            CHS_face=peak(part['Braces']),CHS_full=peak(part['Braces'],'workpoint_use'),panel=peak(part['Panels']),
            wall=peak(part['PierSizing']),IS_wall=peak(part['PierSizing'],'is_shear_use'),IS_flags=flags(part['PierSizing'],'is_shear_use'),
            CB_original=peak(cb),CB_flags=flags(cb),CB_R96=peak(alt),R96_flags=flags(alt),angle_flags=flags(alt,'use_minus_0p1_deg'),
            bearing75=peak(part['Contact'],'effective_50pct_use'),approved=False))
    save('Comparison',history);save('Members',summary);save('ElasticGrade',grades)
    assert [row['brace_count']for row in summary]==[0,20,56,112]
    print('Checked 4 identities, 52 stages, 196 combinations, 800 grade comparisons')
if __name__=='__main__':main()
