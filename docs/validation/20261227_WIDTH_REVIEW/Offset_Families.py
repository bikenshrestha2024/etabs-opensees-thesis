"""Replay the 65 mm wall-corner offset selection for all seven U800 layouts.
Uses the original RC_Families.replay parser, immutable signed receipts and
alternative actual bar cage, preserving the baseline comparison files.
"""
import csv
from collections import defaultdict
import json
from RC_Families import HERE, close, inputs, need, np, rc, rd, schedules, table, replay

def main(w=800):
    rd.BUCKLED_SHARE=.30
    need(rd.BRACE_FY==345 and rc.OVERSTRENGTH==1.4 and rc.table_20(45)==4,'Material basis')
    root=HERE if (HERE/'Level800').is_dir() else HERE.parent
    study=root/f'Level{w}'
    frame=HERE/f'Offset/U{w}'
    sources=inputs(study,w)
    need(sources==table(frame/'Sources.csv'),'Offset receipt mismatch')
    columns,curves,_=schedules(frame,w)
    register={(x['beam'],x['zone']):x for x in table(frame/'Beams.csv')}
    need(all(float(x['factor'])==1 for x in register.values()) and
         all(float(x['brace_factor'])==1 for x in columns),'Wrong design variant')
    clear={x['beam']:x for x in json.loads((frame/'Demand.json').read_bytes())}
    cuts={(x['beam'],x['zone']):x['segments'] for x in json.loads((frame/'Recheck.json').read_bytes())[0]}
    data=defaultdict(list)
    combined=defaultdict(list)
    col_peak=defaultdict(float)
    for source in sources:
        rows,flags,apices,envelope,cols=replay(w,study,source,columns,curves,register,clear,cuts)
        data[''].extend(x for x in rows if x['state']=='ALL')
        data['States'].extend(x for x in rows if x['state']!='ALL')
        data['Flags'].extend(flags)
        data['Apexes'].extend(apices)
        for key,*v in envelope:combined[key].append(v)
        for row in cols:col_peak[row['column']]=max(col_peak[row['column']],row['bending_use'])
        print(w,source['layout'],[(r['family'],r['direct_flexure_over'],r['pull105_MPa_over'],
              r['max_pull105_MPa_over'],r['direct_column_over'])for r in rows if r['state']=='ALL'],flush=True)
    for row in columns:close(col_peak[row['column']],row['bending_use'],'Column envelope')
    for key,values in combined.items():
        need(len(values)==7,'All layouts')
        v,t,c,flex,g,force=np.max(values,axis=0)
        row=register[key]
        q=clear[key[0]]
        pull=upper=0.
        if force:
            ll,rr=q['left'],q['right']
            arm={'START':rr,'END':ll,'MIDDLE':max(ll,rr)}[key[1]]
            pull=force*arm/q['clear']+g
            upper=force*max(ll,rr)/q['clear']+g
        for k,x in [('analysis_kN',v),('T_kNm',t),('capacity_kN',c),('flexure',flex),
                     ('pull_kN',pull),('max_pull_kN',upper)]:close(row[k],x,k)
    for suffix,rows in data.items():
        if not rows:continue
        stem='Offset_Families'+('' if w==800 else str(w))+suffix+'.csv'
        with (HERE/stem).open('w',encoding='utf8',newline='')as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print('Verified all common envelope components',w)

if __name__=='__main__':main()
