"""Condense each complete design into cover-independent checks and native concentrations."""
from pathlib import Path
import csv, json, sys, math
def write(dest,name,rows):
    if not rows:return
    with (dest/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def high(x):return float("inf") if x is None else x
def flag(r):return bool(r["reason"]) or high(r["use"])>1
def bars(x):return f'{x[0]}T{x[1]:g}/{x[2]}L'
def area(x):return x[0]*x[1]**2*math.pi/4
def rho(r):return 100*(area(r['top'])+area(r['bottom'])+2*area(r['side']))/(r['width_mm']*r['depth_mm'])
def report(dest,folder=None):
    folder=folder or dest
    trials=[];cb=[];bb=[]
    for f in sorted((dest/'Raw').glob('*.json')):
        name=f.stem
        if not name.startswith(('Full','Cap','Fe','Rings','Bars','Shift','Priority')):continue
        b,c,j=json.loads(f.read_bytes())
        bcrit=max(b,key=lambda r: r['hoops']['stress_MPa'])
        ccrit=max(c,key=lambda r: high(r['use']))
        jun=sum(r['strong_column']=='FAIL' or r['joint_shear']=='FAIL' for r in j)
        full=lambda rows:sum((r['full_rule_use'] or 0)>1 for r in rows)
        trials.append(dict(trial=name,share=.517 if name.endswith('517') or name=='Fe550' else .30,
            beam_zones=len(b),failed_B=sum(map(flag,b)),failed_C=sum(map(flag,c)),failed_J=jun,uncapped_B=full(b),uncapped_C=full(c),
            peak_MPa=bcrit['hoops']['stress_MPa'],beam=bcrit['beam'],zone=bcrit['zone'],max_B_bending=max(high(r['bending_use']) for r in b),
            max_B_pull=max(r.get('brace_pull_use',0) for r in b),max_B_gross_pct=max(map(rho,b)),max_C_use=high(ccrit['use']),
            column=ccrit['column'],level=ccrit['storey'],C_case=ccrit['case'],max_C_gross_pct=100*max(r['steel_ratio']for r in c),
            min_nonroof_SCWB=min(r['ratio'] for r in j if not r['roof']),max_joint_steel=max(r['joint_steel_needed_mm2']/r['joint_steel_provided_mm2'] for r in j)))
        if name not in ['Full517','Full300','Fe550','Bars300','Rings300','ShiftX','ShiftY','Priority300']:continue
        for r in c:
            if not flag(r):continue
            D=r['size_mm'];fy=r['longitudinal_fy_MPa']
            tension=max(-r['N_kN'],0)
            needed=tension+2000*max(abs(r['My_kNm']),abs(r['Mz_kNm']))/D if tension else None
            available=.04*D*D*.87*fy/1000
            cb.append(dict(trial=name,column=r['column'],level=r['storey'],x_m=r['x_m'],y_m=r['y_m'],case=r['case'],N_comp_kN=r['N_kN'],
                My_kNm=r['My_kNm'],Mz_kNm=r['Mz_kNm'],steel_fy_MPa=fy,bars=r['bars'],dia_mm=r['bar_mm'],bundle=r['bundle'],
                extra_per_corner=r['corner_bars'],steel_pct=r['steel_ratio']*100,use=high(r['use']),reason=r['reason'],
                symmetric_lower_kN=needed,ideal_4pct_kN=available,min_pct=4*needed/available if needed else None))
        for r in b:
            if not flag(r):continue
            V=max(r['V_analysis_kN'],r.get('V_brace_pull_kN',0))
            eq=1.05*V+1.6*r['T_kNm']/(r['width_mm']/1000)
            d=eq*1000/(4*r['width_mm'])
            bb.append(dict(trial=name,beam=r['beam'],level=round(r['z_m']/3.8),zone=r['zone'],top=bars(r['top']),bottom=bars(r['bottom']),reason=r['reason'],
                 V_analysis_kN=r['V_analysis_kN'],V_capacity_kN=r['V_capacity_kN'],V_pull_gravity_kN=r.get('V_brace_pull_kN',0),T_kNm=r['T_kNm'],
                 stress_MPa=r['hoops']['stress_MPa'],d_min_mm=d,exceeds_gross=d>r['depth_mm']))
    if (dest/'Raw/Bars300.json').is_file():
        def load(name):return json.loads((dest/'Raw'/(name+'.json')).read_bytes())[0]
        changed=[]
        for r,z in zip(load('Full300'),load('Bars300'),strict=True):
            assert (r['beam'],r['zone'],r['segments'])==(z['beam'],z['zone'],z['segments'])
            if r==z:continue
            assert all(r[k]==z[k] for k in ('V_analysis_kN','T_kNm','V_brace_pull_kN'))
            h=z['hoops']
            changed.append(dict(beam=r['beam'],level=round(r['z_m']/3.8),zone=r['zone'],was_flagged=flag(r),old_top=bars(r['top']),
                old_bottom=bars(r['bottom']),new_top=bars(z['top']),new_bottom=bars(z['bottom']),side_each=bars([*z['side'],1]),
                links_mm=f"{h['legs']} legs T{h['hoop_mm']:g} at {h['spacing_mm']:g}",before_MPa=r['hoops']['stress_MPa'],after_MPa=h['stress_MPa'],
                before_capacity_shear_kN=r['V_capacity_kN'],after_capacity_shear_kN=z['V_capacity_kN'],max_use=z['use']))
        write(folder,'BarChanges.csv',changed)
    write(folder,'Trials.csv',trials);write(folder,'ColumnFlags.csv',cb);write(folder,'BeamFlags.csv',bb)
if __name__=='__main__':report(*map(Path,sys.argv[1:]))
