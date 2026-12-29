"""Review 31 Office data and engineering note. Use the saved Preview50 outputs only."""
from word_base import *
import csv
from pathlib import Path
h=Path(__file__).resolve().parent
book=h/'Reports'
old=h.parent/'Study30/Reports'
def rows(name,base=book):
    with (base/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,data):
    with (book/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def numbers(r,s):return [float(r[k])for k in s.split()]
def filt(data,**cond):return [r for r in data if all(r[k]==v for k,v in cond.items())]
def peak(data,k):return max(data,key=lambda r:abs(float(r[k])))
d=rows('PreviewMRSM')
e=rows('PreviewESM')
md=rows('PreviewModal')
a=rows('CentrePier')
b=rows('Membrane')
g=rows('Geometry')
hist=rows('M5Stories')
pr=rows('M5PierActions',old)
p36,=filt(rows('CompositeCuts',old),layout='M5',earthquake='Gorkha',direction='XY',pier='Y12_Z4-8_X6-12',z_m='4.0')
assert len(d)==36 and len(e)==12 and len(md)==12 and len(a)==18 and len(hist)==300
assert float(p36['screen_ratio'])>1 and p36['at_all_step_peak']=='False'
assert all(float(r['use'])<1 for r in d+e)
m6,=rows('M6Gravity')
review=[]
for state in ('ULS','SLS'):
    for axis in 'XY':
        group=[r for r in filt(d,layout='M5',state=state)if r['case'][0]==axis]
        row=peak(group,'drift')
        static,=filt(e,layout='M5',state=state,axis=axis)
        modal,=filt(md,layout='M5',state=state,axis=axis)
        review.append([state,axis,row['case'],row['storey'],float(row['drift']),float(row['limit']),float(row['scaled_kN']),float(row['roof_mm']),float(modal['mass_percent'])/100,float(static['drift'])])
m5=filt(a,layout='M5')
ctrl=peak(filt(m5,state='ULS'),'recovered_Fy_kN')
rc,st=[sum(float(r[k])for r in filt(g,layout='M5')) for k in ('RC_Fz_kN','plate_Fz_kN')]
assert abs(rc+st-20188.839)<.01
v=[abs(float(peak(filt(pr,method=k),'V_in_kN')['V_in_kN'])) for k in ('ESM','MRSM')]
ref={state:float(filt(b,layout='M5',state=state)[0]['membrane_fraction']) for state in ('ULS','SLS')}
assert all(abs(float(r['membrane_fraction'])-ref[r['state']])<1e-9 for r in b)
facts=[
 ['M5 spectra','Preview50','Within drift limits','All 12 MRSM cases meet the saved drift comparisons. Member acceptance remains open.'],
 ['Centre pier','Preview50','Recovered',f"Y12 at +4 m. The {ctrl['case']} shear is {float(ctrl['recovered_Fy_kN']):,.2f} kN across eight concrete and eight plate shells."],
 ['Pier labels','Preview50','Incomplete','The named table omits P2.1. It counts the 3.60 m² cross-section twice at P1.1 and P3.1. Exclude those stress fields.'],
 ['Combination cuts','Preview50','RC channel only',f"Review 30 recorded {v[0]:,.2f} kN ESM and {v[1]:,.2f} kN MRSM at Y12. Neither value includes the paired plate tags."],
 ['Gravity','Preview50','Full D + L',f'M5 bottom cut at +4 m. Concrete contributes {rc:,.1f} kN and steel {st:,.1f} kN of vertical compression.'],
 ['Gorkha XY','P36','Over screen',f"M5 storey 2 reaches {float(p36['screen_ratio']):.6f} at 47.4575 s. The force split at 47.465 s belongs to a different step."],
 ['Plate trial','P36 forces','Sensitivity only','A 55 mm plate gives 0.688464 under fixed forces. Obtain matched nonlinear actions and verify transfer before changing the queue.'],
 ['M6 gravity','Preview50','Balanced',f"All six load paths reconcile at 32 supports. Full D + L is {float(m6['gravity_kN']):,.2f} kN. The seismic weight is {float(m6['table5_kN']):,.2f} kN."],
 ['Member review','All layouts','Pending','Keep gravity, ESM, MRSM, the independent frame and NLTHA separate. Review 30 holds the 33-window member evidence.']]
tabs={}
def add(name,title,note,heads,width,data,fmt='',ht=14):
    heads=heads.split('|')
    assert all(len(t)==len(heads)==len(width) for t in data),name
    tabs[name]=dict(title=title,note=note,heads=heads,width=width,rows=data,formats=fmt,ht=ht)
add('Findings','M5 response spectra and wall force recovery','29 December 2026. Preview50 uses 55 mm at storey 2. The P36 histories use 36 mm at every storey.','Check|Model|Finding|Interpretation',[24,18,25,79],facts,'',43)
add('Spectra','Independent response spectra for M0, M1 and M5','MRSM uses 96 modes. The scale applies to force. The saved displacement scale is 1.00. Drift use is relative to the recorded comparison limit.',
    'Layout|State|Case|Unscaled kN|Force scale|Scaled kN|Storey|Drift|Limit|Drift use|Roof mm',
    [13,11,16,17,15,16,11,13,13,13,14],
    [[r['layout'],r['state'],r['case'],*numbers(r,'raw_kN force_scale scaled_kN storey drift limit'),f'=IFERROR(I{i}/J{i},"n.a.")',float(r['roof_mm'])] for i,r in enumerate(d,6)],'E:m F:z G:m H:i I:p J:p K:p L:m')
add('Static','Equivalent static drift and second-order response','ULS is a comparison only. SLS is eligible in these model records. Use the independent MRSM sheet for building spectra.',
    'Layout|State|Axis|Period s|Base kN|Storey|Drift|Limit|Drift use|Peak theta|P-delta factor',[13,11,10,12,17,11,13,13,14,15,15],
    [[r['layout'],r['state'],r['axis'],*numbers(r,'used_s ESM_kN storey drift limit'),f'=IFERROR(H{i}/I{i},"n.a.")',*numbers(r,'theta_max Pdelta_at_peak')]for i,r in enumerate(e,6)],'E:z F:m G:i H:p I:p J:p K:z L:z')
add('Centre pier','Storey 2 centre wall at elevation 4 m','Y12_Z4-8_X6-12. Each Y case combines the 96 signed modal totals before force scaling. The final column is the exported shell family value.',
    'Layout|State|Case|Modes|Pairs|Raw Fy kN|Force scale|Scaled Fy kN|Saved Fy kN',[14,12,16,12,11,18,17,19,19],
    [[r['layout'],r['state'],r['case'],*numbers(r,'modes paired_cells raw_Fy_kN scale'),f'=G{i}*H{i}',float(r['reported_family_Fy_kN'])]for i,r in enumerate(a,6)],'E:i F:i G:d H:u I:d J:d')
add('Membrane','Paired membrane shear magnitudes at the lower strip','Nxy is force per metre in the local shell axes. The steel fraction describes paired elastic magnitudes at the shell, separate from the cut force split.',
    'Layout|State|Case|RC tag|Plate tag|RC kN/m|Plate kN/m|Steel fraction',[13,13,18,14,16,18,19,21],
    [[r['layout'],r['state'],r['case'],r['rc_tag'],r['plate_tag'],*numbers(r,'rc_kN_m plate_kN_m'),f'=IFERROR(H{i}/(G{i}+H{i}),"n.a.")']for i,r in enumerate(b,6)],'G:d H:d I:p')
add('Storeys','M5 response at each floor','Storey response in the independent spectra. Each column is a separate peak. The 300 records cover 25 storeys and 12 cases.',
    'State|Case|Storey|Height m|Roof or floor m|Drift|Shear kN|Rotation rad',[13,16,12,16,19,16,18,18],
    [[r['state'],r['case'],*numbers(r,'story_number height_m design_displacement_m design_drift_ratio scaled_story_shear_kN diaphragm_Rz_envelope_rad')]for r in hist],'D:i E:m F:z G:p H:m I:u')
(h/'tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')
pg('M5 response spectra and composite wall forces')
para('Preview50 completed all 13 elastic stages for M5. All 12 building spectrum cases stayed within the recorded drift limits. The nonlinear Gorkha XY check still exceeds the P36 wall screen. The proposed sections remain under review.')
sub('M5 building response')
table('State|Axis|Peak case|Storey|Drift|Limit|Base kN|Roof mm',[[s,ax,c,k,f'{dr:.3%}',f'{lim:.2%}',f'{base:,.0f}',f'{roof:.1f}']for s,ax,c,k,dr,lim,base,roof,m,es in review],[.55,.45,1.05,.65,.82,.78,1.1,1.1],(3,4,5,6,7))
para('The roof displacement and scaled base shear come from the case with the largest drift on that axis. The separate response envelopes do not establish simultaneous peaks.',small=True)
para(f'The 96 modes capture {review[0][8]:.3%} in X and {review[1][8]:.3%} in Y at ULS. At SLS they capture {review[2][8]:.3%} and {review[3][8]:.3%}. Force scaling leaves the displacement scale at 1.00. The drift comparison uses the stored amplification for each state.')
para(f'The equivalent static comparison gives ULS drifts of {review[0][9]:.3%} and {review[1][9]:.3%} in X and Y. Its SLS results are {review[2][9]:.3%} and {review[3][9]:.3%}. The ULS static cases provide a reference only.')
sub('What the global results establish')
para('The comparison covers the whole building. The independent frame check, column axial and biaxial bending, beam and coupling reinforcement, anchorage, braces, device capacities and composite wall transfer each need their own evidence. A drift result cannot approve these details.')
para('Full dead and live gravity totals 354,992.87 kN at 32 supports. The separate seismic weight is 319,742.77 kN. M5 has no fluid viscous dampers. The member and device checks for the 33 P36 windows remain in Review 30.')
para(f"M6 has now started. Its 32 vertical reactions balance {float(m6['gravity_kN']):,.2f} kN of full gravity, with all six load paths reconciled. The M6 seismic weight is {float(m6['table5_kN']):,.2f} kN. Its spectrum results are pending.")
base='https://github.com/bikenshrestha2024/etabs-opensees-thesis/'
cite([('Review 30 data and scope',base+'tree/81dcde28/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_30'),('Review 31 evidence',base+'tree/main/docs/validation/20261229_REVIEW31')])
pg('Which forces belong to the centre pier?')
para('The M5 centre wall at x = 12 m spans y = 6 to 12 m. Its lower cut at storey 2 lies 4 m above the base. The named pier table omits P2.1 because its split shell nodes differ from those of the original wall cells.')
para('The saved shell family contains all eight concrete strips and eight steel strips at that cut. Each pair shares four ordered nodes. The adjacent P1.1 and P3.1 rows count the same gross wall thickness twice, giving 7.20 m² instead of 3.60 m² per line. Exclude those stress fields from sizing.')
sub('Independent MRSM shear at the centre cut')
table('Layout|ULS peak kN|SLS peak kN|Concrete mm|Plate mm',[[n,*[f"{float(peak(filt(a,layout=n,state=s),'recovered_Fy_kN')['recovered_Fy_kN']):,.2f}" for s in ('ULS','SLS')],'545','55']for n in ('M0','M1','M5')],[1,1.4,1.4,1.55,1.15],(1,2,3,4))
para('Each value is the maximum of three Y cases. The calculation combines 96 signed modal totals using complete quadratic combination, then applies the case force scale. It preserves the signs before combining modes.',small=True)
para(f'The earlier M5 ULS combination values of {v[0]:,.2f} kN for ESM and {v[1]:,.2f} kN for MRSM cover mapped concrete shells at this cut. The plate tags are outside that map. The independent spectrum uses a separate analysis. Subtracting these results would give an invalid plate force.')
para(f'The plate fraction of paired membrane shear magnitudes is {ref["ULS"]:.2%} for ULS and {ref["SLS"]:.2%} for SLS. The spectra do not retain separate modal end forces for each shell. Neither fraction establishes the time-dependent split in an earthquake.')
sub('M5 Gorkha XY remains open')
para('The 36 mm model reached 32,558.54 kN at 47.4575 s, or 1.051821 against the project screen. The 52.05% plate share belongs to 47.465 s. Plate shear use was 0.420799 and sampled interaction reached 1.129374 at this cut. A 55 mm plate gives 0.688464 only under the old forces. Retain the queue until the revised model has matched nonlinear and transfer checks.')
cite([('Signed P36 force bounds',base+'tree/486a8498/docs/validation/20261229_PREVIEW29'),('Wall cut recovery',base+'blob/81dcde28/components/nbc105/wall_section_actions.py'),('Pier grouping',base+'blob/81dcde28/components/shared/component_transfer.py')])
doc.save(book/'Depth650_Review_31.docx')
print(review,ctrl['case'],rc,st)
