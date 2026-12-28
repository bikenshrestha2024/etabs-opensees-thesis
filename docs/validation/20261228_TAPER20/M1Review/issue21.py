"""Extend the 17-window P36 report with Taper17 M0/M1 frame, gravity and wall evidence."""
from pathlib import Path
import csv, json, os, shutil, math
from collections import Counter
home=Path(__file__).resolve().parent
src=home.parent/'LP12_work'
os.chdir(home)
dest=home/'v20'
dest.mkdir(exist_ok=True)
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def take(p,keys):
    return [[x[k] if k in ('layout','case','trial','axis','state','beam','zone','installed') else float(x[k]) for k in keys.split()] for x in p]
def add(name,title,note,fields,width,values,fmt='',height=26):
    heads=fields.split('|')
    sizes=list(map(int,width.split()))
    assert len(heads)==len(sizes) and all(len(x)==len(heads) for x in values)
    tabs[name]=dict(title=title,note=note,heads=heads,width=sizes,rows=values,formats=fmt,ht=height)
tabs=json.loads((src/'v20tabs.json').read_bytes())
assert len(tabs)==18
t=tabs['Decision']
t['note']='The first five rows use P36. The last two describe Taper17. Separate screen D/C from reference ratios. Check the method, member and location on the supporting sheets.'
t['rows'].append(['Taper17 M1','0.999750 links','Review reserve','Beam 402 at floor 14 governs links. Check the M1 sheet and Taper methods. No Taper17 nonlinear result is available.'])
data=rows(home/'FrameMethods.csv')+rows(home/'Elastic/ByMethod.csv')
assert len(data)==113
assert [(x['layout'],x['method'],x['critical'],x['above_one']) for x in data if float(x['peak_use'])>1]==[('M0','ESM_ULS','306 START','2')]
order=['Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS','Frame25','Frame25_PD']
data.sort(key=lambda r:(r['layout'],order.index(r['method']),r['group']))
with (dest/'Taper17_Methods.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
print(Counter(x['status'] for x in data))
d=home.parent/'Dual17/Taper17'
periods=rows(d/'Periods.csv')
assert len(periods)==8 and min(float(r['mass_pct']) for r in periods)>=90.
assert all(float(r['peak_MRSM_drift_pct'])<=float(r['limit_pct']) for r in periods)
trials=rows(home.parent/'Study20/M1/Trial.csv')
assert len(trials)==7 and [int(r['beam_over']) for r in trials]==[0,0,0,2,0,0,0]
links=rows(home/'LinkSensitivity.csv')
add('M1','Taper17 M1  |  What controls the trial','The trial uses inverted V braces and no dampers. These checks combine several action sets. See Taper methods for individual cases and Taper drift for serviceability. No NLTHA result is available for this trial.',
'Check|Location|Demand or ratio|Limit or target|Assessment|Interpretation','26 26 18 18 18 56',[
['Gravity balance','32 physical supports',354096.821070,354096.821070,'Balanced','Demand and reaction in kN. The absolute difference is below 0.000001 kN.'],
['Beam links','402 middle, floor 14',.9997497662,1,'Within screen','Four-leg Ø16 links at 250 mm. Reducing the spacing to 200 mm gives 0.799800 at fixed forces.'],
['Brace unbalance','303 middle, floor 13',.98974631,1,'Within screen','The 4,602 kN unbalanced vertical load sets the mechanism demand. Check beam and gusset transfer.'],
['Frame 25% with P–Δ','623 start, floor 8',.990184496,1,'Within screen','Beam flexure and torsion under an independent frame action.'],
['Strong column','Node 622 X, floor 6',1.358826709,1.2,'Above minimum','Column to beam strength has a minimum requirement. Higher values are preferable. Wall anchorage remains open.'],
['Coupling steel','X12, floor 4',.9551520485,1,'Within screen','MRSM ULS diagonal reinforcement. Verify anchorage and cage congestion.'],
['Tapered plate','X6, floor 1',.4035834635,1,'Within reference','MRSM ULS compatibility estimate. Plate buckling and connection forces remain open.'],
['Wall geometry','100 short pier levels',3.333333333,4,'Review','Check the local length to thickness ratio in the context of the coupled wall line.'],
['Transfer','Wall and plate',None,None,'Open','Connectors, confinement, cyclic shear sharing and anchorage still require verification.']
], 'D:u E:u',44)
add('Taper methods','Taper17  |  Member checks by analysis','ULS ESM and SLS force ratios are comparisons. MRSM plate interaction uses elastic compatibility. The wall envelope repeats individual checks. Beam counts refer to zones. Links and joint checks are separate.',
'Layout|Method|Member check|Screen D/C|Ref. ratio|Assessment|Floor|Location|Above 1|Checked|Plate mm|Basis|Action',
'12 17 30 15 15 21 9 26 11 11 12 25 47',
[[r['layout'],r['method'],r['group'],float(r['peak_use']) if r['basis']=='Strength screen' else None,None if r['basis']=='Strength screen' else float(r['peak_use']),r['status'],int(r['storey']),r['critical'],int(r['above_one']),int(r['n_members']),float(r['plate_mm']) if r['plate_mm'] else None,r['basis'],r['case']] for r in data],'E:u F:u',32)
add('Taper drift','Taper17  |  Gravity-loaded spectra and static response','Drift and mass columns use percent units. The ULS static method is a comparison. Read each spectrum response against its own limit state. Rayleigh periods vary with layout.',
'Layout|State|Axis|Mass %|MRSM drift %|Limit %|MRSM kN|ESM drift %|ESM floor|ESM P–Δ|Peak θ|Rayleigh s|Empirical s|Used s',
'12 12 10 13 15 11 16 15 12 13 12 14 14 14',take(periods,'layout state axis mass_pct peak_MRSM_drift_pct limit_pct max_MRSM_kN drift_pct storey PDelta_at_drift peak_theta rayleigh_s empirical_s used_s'),'E:z F:u G:z H:m I:u K:u L:u M:u N:u O:u',28)
add('M1 bars','Taper17 M1  |  Floor 20 alternatives','Same two ends as the M0 study. The initial arrangement clears the M1 checks. The four Ø40 option with middle links at 300 mm exceeds the link screen. Each alternative uses fixed forces.',
'Bars and pitch|mm² / face|Clear mm|End flexure|Local links|Peak beam|Flags|Min SCWB|Column P–M–M|Mechanism','20 16 14 15 15 15 10 15 17 15',
take(trials,'trial area_mm2 clear_mm local_flex local_links beam_peak beam_over min_SCWB column_PM mechanism'),'C:m D:m E:u F:u G:u I:u J:u K:u',23)
add('Taper links','Taper17  |  Sensitivity to middle link spacing','Includes middle zones with at least 0.99 link use. Each pair compares the existing spacing with a 20% reduction under the same shear and torsion. End detailing and anchorage are outside this comparison.',
'Layout|Beam|Existing|Height m|Legs|Dia. mm|Pitch mm|Shear kN|Torsion kNm|Links D/C|Outer D/C|Flexure|Mechanism',
'11 11 13 12 10 12 13 16 16 14 14 14 16',take(links,'layout beam installed z_m legs diameter_mm pitch_mm V_kN T_kNm links outer flexure mechanism'),'E:m I:m J:m K:u L:u M:u N:u',22)
for a,b in [(d/'Periods.csv','Taper17_Periods'),(home/'LinkSensitivity.csv','Taper17_Links'),(home.parent/'Study20/M1/Trial.csv','Taper17_M1_Trial')]:
    shutil.copyfile(a,dest/(b+'.csv'))
Path('v20tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf-8')
js=(src/'ver20.mjs').read_text(encoding='utf-8').replace("if(n==='Ratios')","if(n==='Taper methods')tint('E6:F'+end);if(n==='M1 bars')tint('E6:G'+end);if(n==='Ratios')").replace('D6:D11','D6:D12').replace("['Decision','A1:E11']","['Decision','A1:E12'],['M1','A1:G14'],['Taper methods','A1:J12']")
Path('ver21.mjs').write_text(js,encoding='utf-8')
shutil.copyfile(src/'pkg20.py','pkg21.py')
