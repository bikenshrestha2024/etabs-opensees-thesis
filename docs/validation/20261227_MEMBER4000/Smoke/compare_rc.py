"""Signed pointwise comparisons. Reads only verified local startup histories."""
import csv,math,sys
from pathlib import Path
from signed import D,load,records,digest,check,save
from read_rc import verify

def as_rows(d,rc):
    data={}
    def add(t,field,value):
        i=round(float(t)*400)
        check(abs(i*.0025-float(t))<1.e-10 and math.isfinite(float(value)),'Unmatched clock or invalid value')
        row=data.setdefault(i,{})
        check(field not in row,'Overlapping channels')
        row[field]=float(value)
    if rc:
        p=d/'NONLINEAR_RC'/'XY'
        for r in records(p/'BaseShear_RoofDisplacement_XY.csv'):
            for x in 'XY':
                add(r['time_s'],'V'+x+'_kN',r['base_shear_'+x+'_kN'])
                add(r['time_s'],'roof_U'+x+'_m',r['roof_U'+x+'_m'])
        for r in records(p/'Building_Nonlinear_history.csv'):
            for x in 'XY':
                for level in range(1,26):
                    add(r['time_s'],f'S{level}_U{x}_m',r[f'Storey_{level}_U{x}_m'])
        for r in records(d/'FVD.csv'):
            add(r['time_s'],'F'+r['tag']+'_kN',r['force_kN'])
    else:
        verified=load(d/'Signed.json')
        for f in ['Story_and_Base_History.csv','Device_History.csv']:
            check(digest(d/f)==verified['digests'][f],'Changed reference history')
        for r in records(d/'Story_and_Base_History.csv'):
            for x in 'XY':
                add(r['time_s'],'V'+x+'_kN',r['base_shear_'+x+'_kN'])
                add(r['time_s'],'roof_U'+x+'_m',r['S25_'+x+'_disp_m'])
                for level in range(1,26):
                    add(r['time_s'],f'S{level}_U{x}_m',r[f'S{level}_{x}_disp_m'])
        for r in records(d/'Device_History.csv'):
            for col in r:
                if col.endswith('_force_kN'):add(r['time_s'],'F'+col.split('_')[0]+'_kN',r[col])
    check(all(len(r)==74 for r in data.values()),'Missing channels')
    return data

def compare(first,strict,n,kind):
    check(set(first)==set(range(0 if n==8 else 1,n+1)) and set(strict)==set(range(49)),'Increment count')
    fields=sorted(first[1])
    check(fields==sorted(strict[1]),'Unmatched channel')
    rows=[]
    for group,cols in [('VX_kN',['VX_kN']),('VY_kN',['VY_kN']),('roof_UX_m',['roof_UX_m']),('roof_UY_m',['roof_UY_m']),
        ('storey_U_m',[f for f in fields if f.startswith('S')]),('FVD_kN',[f for f in fields if f.startswith('F')])]:
        points=[(i,k,first[i][k],strict[i][k])for k in cols for i in range(1,n+1)]
        a=max(points,key=lambda r:abs(r[2]))
        b=max(points,key=lambda r:abs(r[3]))
        i,k,old,new=max(points,key=lambda r:abs(r[3]-r[2]))
        rows.append(dict(comparison=kind,through_s=n*.0025,group=group,samples=len(points),
              comparison_signed_peak=a[2],strict_signed_peak=b[3],channel_at_max_difference=k,
              time_at_max_difference_s=i*.0025,
              other_value=old,strict_value=new,strict_minus_other=new-old,absolute_difference=abs(new-old),
              percent_of_strict_peak=None if not b[3] else 100*abs((new-old)/b[3])))
    return rows

def compare_runs(elastic,loose,strict):
    anchors=[elastic,loose,strict]
    check(all(d.parent==D and d.is_dir() for d in anchors),'Unexpected run path')
    ev,lv,sv=[load(d/'Evidence.json')for d in anchors]
    for key in ('layout','model_sha256','config_sha256','devices','pair','orientation','solver','preload_kN','dt_s','PDelta','physical_supports','source_version'):
        check(ev[key]==lv[key]==sv[key],key+' changed')
    for key in ('bar_sha256','source_demand_sha256','section_adapter_sha256','solver_source_sha256'):
        check(lv[key]==sv[key],key+' changed')
    check(ev['layout']=='M2' and ev['orientation']=='XY' and dict(lv['plan'],duration_s=.12,tolerance=1.e-7)==sv['plan'],'RC test definitions')
    check(all(sv['plan'][k]==v for k,v in ev['plan'].items()),'Reference run definition')
    loose_summary,strict_summary=verify(loose),verify(strict)
    check((loose_summary['increments'],strict_summary['increments'])==(8,48),'Unexpected step sequence')
    a,b,c=[as_rows(d,d!=elastic) for d in anchors]
    rows=compare(b,c,8,'RC strict vs RC relaxed')+compare(a,c,48,'RC strict vs elastic tower')
    with (D/'M2_Comparison.csv').open('w',newline='',encoding='utf8')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    save(D/'M2_Comparison.json',dict(approval=False,scope='Numerical startup only. Differences between elastic and RC runs combine constitutive, discretization and damping effects.',
          model_sha256=ev['model_sha256'],cage_sha256=sv['bar_sha256'],source_folders=[d.name for d in anchors],
          elapsed_s=[load(d/'Signed.json').get('total_wall_s')for d in anchors],results=rows))
    for row in rows:
        print(row['comparison'],row['group'],row['absolute_difference'],row['percent_of_strict_peak'])

if __name__=='__main__':compare_runs(*(Path(q).resolve()for q in sys.argv[1:]))
