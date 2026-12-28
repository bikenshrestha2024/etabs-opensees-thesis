"""Re-read diagnostic histories and verify clocks, signed reaction sums, and FVD work.
The first-storey member cut and support-only reactions use different free bodies.
No dynamic acceptance, sizing or strength conclusion is drawn from either value.
"""
import csv, math, json, hashlib
from pathlib import Path
from array import array
D=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_bytes())
def records(p):
    with p.open(encoding='utf-8-sig',newline='')as fp:
        return list(csv.DictReader(fp))
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):p.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def extrema(samples):
    pairs=list(samples)
    return {k:dict(value=v,t_s=t,channel=channel) for k,(v,t,channel)in
        [('min',min(pairs)),('max',max(pairs)),('peak',max(pairs,key=lambda x:abs(x[0])))]}
def signed(a,fields):
    return extrema((float(row[key]),float(row['time_s']),key) for row in a for key in fields)
def summary(d):
    info=load(d/'Verified.json')
    run=load(d/'Partial.json')
    g=load(d/'Gravity.json')
    steps=run['accepted_steps']
    dt=run['dt_s']
    read={}
    for s,start in [('Story_and_Base',1),('Support_Reaction',0),('Storey_Forces',0),('Column_Axial',0),('Device',1)]:
        data=read[s]=records(d/(s+'_History.csv'))
        check(len(data)==steps+1-start and all(abs(float(r['time_s'])-n*dt)<1.e-10 for n,r in enumerate(data,start)),s+' clock')
        check(all(math.isfinite(float(v))for r in data for v in r.values()),s+' values')
    replay=load(d/'Member_History_Index.json')
    buf=array('f')
    buf.frombytes((d/replay['data']).read_bytes())
    count=round(steps*dt/replay['step_s'])+1
    check(len(buf)==count*replay['columns'] and all(math.isfinite(v)for v in buf),'Member history')
    check(all(abs(buf[i*replay['columns']]-i*replay['step_s'])<1.e-7 for i in range(count)),'Member clock')
    check(abs(g['applied_vertical_load_kN']-info['preload_kN'])<.00001 and abs(g['support_vertical_reaction_kN']-info['preload_kN'])<.00001,'Preload')
    a,b,c=read['Story_and_Base'],read['Support_Reaction'],read['Storey_Forces']
    result=dict(layout=info['layout'],model_sha256=info['model_sha256'],status=run['status'],event=run['event'],orientation=run['orientation'],
        level=run['level'],scope=info['scope'],device_count=run['devices'],accepted_s=run['accepted_s'],record_s=run['record_s'],
        dt_s=dt,steps=steps,solver=info['solver'],method=run['method'],iterations=run['iterations'],subdivisions=run['subdivisions'],
        solver_s=run['solver_seconds'],elapsed_s=run['elapsed_s'],gravity=g,energy=run['energy_balance'],
        member_samples=count,member_channels=replay['columns']-1,member_interval_s=replay['step_s'],
        convention='Positive base shear equals the negative increment of the 32 physical support reactions. Storey forces use the member cut at the base of the storey. Forces are kN, lengths m, time s.',
        directions={})
    for axis in 'XY':
        base='base_shear_'+axis+'_kN'
        k=[f for f in b[0] if f.endswith('_F'+axis+'_kN')]
        check(len(k)==32,'Physical reactions')
        residual=max(abs(sum(float(reac[key])-float(b[0][key]) for key in k)+float(sample[base])) for sample,reac in zip(a,b[1:]))
        # Support reaction output is rounded to 10 significant figures.
        check(residual<.0002,'Support residual '+str(residual))
        v=signed(a,[base])
        check(abs(v['peak']['value'])==run['base_shear_peak_kN'][axis],'Peak shear')
        drift=signed(a,[f for f in a[0]if '_'+axis+'_'in f and f.endswith('_drift')])
        check(abs(drift['peak']['value'])==run['drift_screen'][axis]['ratio'],'Peak edge drift')
        result['directions'][axis]=dict(base_shear_kN=v,readback_error_kN=residual,drift_ratio=drift,roof_disp_m=signed(a,['S25_'+axis+'_disp_m']),
            storey1_member_cut_kN=signed(c,['S1_total_V'+axis+'_kN']),
            max_abs_support_vs_cut_delta_kN=max(abs(float(t[base])+float(q['S1_total_V'+axis+'_kN']))for t,q in zip(a,c[1:])))
    idx=load(d/'Full_Recorder_Index.json')
    check(not idx['unread_elements'] and idx['samples']==steps+1,'Missing member cuts')
    result['shell_elements']={k:len(v)for k,v in idx['shell_elements'].items()}
    result['unsupported_elastic_requests']=sorted({r.get('file','RCPanel')for r in idx['unavailable_responses']})
    check(result['shell_elements']==dict(slab=7000,wall=3400,steel_plate=3400),'Elastic panels')
    result['screen_note']='Elastic wall edges split 200 return panels. Nonlinear panel or fibre responses are unavailable in the elastic tower.'
    if run['devices']:
        links=read['Device']
        fields=[k for k in links[0]if k.endswith('_force_kN')]
        check(len(fields)==run['devices'],'Device count')
        result['device']=dict(force_kN=signed(links,fields),piston_stroke_m=signed(links,[k for k in links[0]if k.endswith('_piston_stroke_m')]),
            signed_work_kJ=info['work_kJ'])
        stiffness={str(dv['tag']):dv['parameters']['K']for dv in info['devices']}
        stored=sum(float(links[-1][col])**2/(2*stiffness[col.split('_')[0]])for col in fields)
        total=load(d/'Energy_Balance.json')['final']['device_kJ']
        mismatch=total-stored-info['work_kJ']
        check(abs(mismatch)<1.e-10,'FVD spring / piston work balance')
        result['device'].update(stored_spring_work_kJ=stored,link_work_kJ=total,work_difference_kJ=mismatch)
    result['digests']={p.name:digest(p)for p in d.iterdir()if p.name.endswith(('_History.csv','_History.f32','Partial.json','Verified.json'))}
    save(d/'Signed.json',result)
    return result
def main():
    out=[]
    for name in ('M0','M2'):
        done=sorted(D.glob(name+'_XY_*/Verified.json'))
        if not done:continue
        p=done[-1].parent
        result=summary(p)
        row=dict(layout=name,run=p.name,steps=result['steps'],time_s=result['accepted_s'],device_count=result['device_count'],iterations=result['iterations'],subdivisions=result['subdivisions'],elapsed_s=result['elapsed_s'])
        for x,v in result['directions'].items():
            for k in ['base_shear_kN','drift_ratio','roof_disp_m']:
                row[x+'_'+k+'_signed_peak']=v[k]['peak']['value']
            row[x+'_support_readback_error_kN']=v['readback_error_kN']
            row[x+'_support_vs_cut_delta_kN']=v['max_abs_support_vs_cut_delta_kN']
        device=result.get('device')
        row['force_kN_signed_peak']=device['force_kN']['peak']['value'] if device else None
        row['piston_stroke_m_signed_peak']=device['piston_stroke_m']['peak']['value'] if device else None
        row['work_kJ']=device['signed_work_kJ'] if device else None
        row['energy_balance']=result['energy']['status']
        print(row)
        out.append(row)
    if out:
        with (D/'Summary.csv').open('w',encoding='utf-8',newline='')as fp:
            writer=csv.DictWriter(fp,fieldnames=list(out[0]))
            writer.writeheader()
            writer.writerows(out)
if __name__=='__main__':main()
