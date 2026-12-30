"""Create the Review 45 document and workbook data from verified paired comparison files."""
import csv,sys,json
from pathlib import Path
from word_base import *
root=Path(sys.argv[1])
def rows(n):
    with (root/(n+'.csv')).open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp,strict=True))
tabs={}
def tab(n,title,note,headers,widths,values,fmt='',ht=26):
    heads=headers.split('|')
    assert len(heads)==len(widths) and values and all(len(v)==len(heads)for v in values),n
    tabs[n]=dict(title=title,note=note,heads=heads,width=widths,rows=values,formats=fmt,ht=ht)
def f(x):return float(x) if x else None
def vals(r,keys):return [f(r[k]) for k in keys.split()]
p,l=rows('Response45')
s,=rows('L5CutSummary')
pub,=rows('L5Published')
cuts=rows('L5Cuts')
assert len(cuts)==375 and s['states']==l['states']==pub['states']
w,=[r for r in cuts if r['cut']==s['pier_cut']]
impact=[r for r in rows('Impact')if r['method']=='NLTHA' and r['axis']=='XY' and r['layout']=='M5' and r['study'] in ('P36','L5R40')]
checks=[r for r in impact if r['study']=='L5R40']
def counts(v):
    return '  ·  '.join(str(sum(x['status']==t for x in v))+' '+n for t,n in [
        ('WITHIN','within'),('OVER','over'),('REVIEW','above ref.'),('MISSING','missing')])
def worst(records,types):
    return max((r for r in records if r['status'] in types),key=lambda r:f(r['ratio']),default={})
def fmt(r):
    return r['check']+'   %.4f'%f(r['ratio']) if r else '—'
def loc(r):
    return r.get('location','')
def rv(r,k):return float(r[k])
families=['Beam','Column','Shear wall','Steel plate','Coupling beam','Brace','FVD','Storey']
assert {r['member']for r in checks}<=set(families)
m=[]
for family in families:
    a=[r for r in checks if r['member']==family]
    if not a:continue
    g=worst(a,{'WITHIN','OVER'})
    h=worst(a,{'REFERENCE','REVIEW'})
    m.append([family,fmt(g),loc(g),fmt(h),counts(a) if family!='FVD' else 'No devices in M5'])
tab('Findings','M5 Kocaeli XY   /   What changed with the revised frame and wall?',
    'Review 45   ·   2.125–9.625 s   ·   L5 uses 55 mm on floors 1–5 and 36 mm above in a 600 mm wall. The four storey 13 elastic flags stay open. The comparisons use the same ground motion and different frames.',
    'L5 member|Largest screen|Location of screen|Largest reference|Check counts',[21,36,35,36,38],m,ht=52)
metrics=[('X edge drift','fraction','max_floor_edge_drift_X'),('Y edge drift','fraction','max_floor_edge_drift_Y'),
 ('X centre drift','fraction','max_story_drift_X'),('Y centre drift','fraction','max_story_drift_Y'),
 ('X base shear','kN','peak_base_shear_X_kN'),('Y base shear','kN','peak_base_shear_Y_kN'),
 ('X roof translation','m','peak_roof_UX_m'),('Y roof translation','m','peak_roof_UY_m'),
 ('Initial period','s','T1_s'),('Accepted states','count','states'),('Bisections','count','bisections')]
tab('Response','Kocaeli XY   /   Same excitation, separate model results',
    'Positive change means a larger L5 peak. Multiply drift fractions by 100 to obtain percent. The first state is at zero. Both solves used 0.0025 s nominal steps and a 0.0000001 convergence tolerance with no relaxation.',
    'Response|Unit|P36|L5|Relative change',[30,18,24,24,21],[[a,b,rv(p,k),rv(l,k),None]for a,b,k in metrics],
    'D:u E:u F:r',29)
tab('Wall balance','Shear contributions at the peak absolute total shear of each L5 cut',
    'Each row uses one time and one cut. Positive shear follows the local in-plane axis. A negative fraction indicates counteraction. The link term represents the jamb. Residual equals total minus all three signed contributions.',
    'S|Cut|Plate mm|Net RC mm|Record s|Total kN|Plate kN|RC kN|Link kN|Residual kN|Plate share|RC share|Link share',
    [7,33,10,10,14,15,15,15,14,14,14,14,14],[[int(r['storey']),r['cut'],*vals(r,'plate_mm net_mm total_record_s total_V_kN plate_V_kN rc_V_kN link_V_kN'),None,None,None,None]for r in cuts],
    'F:u G:d H:d I:d J:d K:u L:p M:p N:p',20)
tab('Wall limits','Wall and web plate   /   Independent peak criteria on all 375 cuts',
    'Limits in each row may govern at different times. The pier screen compares 1.3 times total shear with plate resistance. The plate screen uses plate shear alone. Interaction and net concrete stress are references.',
    'S|Cut|Length mm|Pier D/C|Plate shear D/C|Plate N–M–V ref.|Net RC stress ref.|RC reference category',
    [8,36,14,16,16,16,16,41],[[int(r['storey']),r['cut'],*vals(r,'length_mm pier_screen plate_screen NMV_reference RC_stress_reference'),r['rc_reference_status']]for r in cuts],
    'E:u F:u G:u H:u',22)
tab('Member checks','L5 and P36   /   Governing checks by model',
    'Review marks a reference exceedance. Over identifies a numerical screen above one. NA indicates no installation. Missing means the available output cannot verify that check.',
    'Model|Member|Check|Result|Ratio|Location|Basis',[13,22,33,15,14,35,67],
    [[r['study'],r['member'],r['check'],r['status'],f(r['ratio']),r['location'],r['basis']] for r in sorted(impact,key=lambda r:(r['study'],r['member'],r['check']))],
    'F:u',53)
inv=rows('L5Inventory')
tab('Inventory','L5   /   Coverage by quantity',
    'Entries count values inspected. Multiple checks can cover the same element. A blank expected count indicates that the script has no independent target for that criterion. Signed wall cuts are tabulated separately.',
    'Member|Criterion|Role|Entries|Expected|Above 1|Peak|Peak location',[22,35,20,14,14,14,15,44],
    [[r['member'],r['key'],r['role'],*vals(r,'entries expected above_one peak'),r['storey']+'  '+r['object']] for r in inv],
    'E:i F:i G:i H:u',34)
sens=rows('Sensitivity45')
tab('Fixed forces','What if the demands stayed fixed?',
    'These calculations change only the listed denominator or section geometry. Changing the actual building also changes stiffness, mass, yield sequence and demand. No alternative in this table has been solved as a building.',
    'Family|Assumption|Peak ratio|Above one|Checked|Governing ID|What remains fixed',[25,31,14,15,14,29,51],
    [[r['family'],r['alternative'],*vals(r,'peak_ratio above_count quantity'),r['location'],r['basis']]for r in sens],
    'D:u E:i F:i',40)
tab('Trace','Reproduction   /   L5 and baseline evidence',
    'The workbook uses short diagnostics. Refer to the named SHA-256 records and the verified archives before reproducing the numeric checks. Revit coordination geometry is unchanged.',
    'Model|Evidence|Value or path|Source table',[18,28,72,38],
    [[r['study'],k,r[k],'Response45.csv']for r in [p,l]for k in ('run','model_sha256','inputs_sha256','completed_sha256','summary_sha256','source_x','source_y')]+
    [['L5R40',k,pub[k],'L5Published.csv']for k in ('signed_sha256','archive_sha256','archive_url')]+
    [['P36','Archive',next(r['archive_url']for r in rows('Windows')if r['run']==p['run']),'Windows.csv']]+
    [[r['study'],'IFC',r['file'],'Coordination45.csv'] for r in rows('Coordination45')],ht=48)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')

pg('M5 response to Kocaeli XY')
para('This 7.5 s interval covers record seconds 2.125–9.625 of 29.99. Both runs use the same horizontal components. The frame and plate change together. These two results cannot isolate the effect of changing plate thickness.')
para('Four storey 13 beams remain above the elastic design envelope. The larger of the ESM and MRSM ratios is 1.02548. The short history cannot close that check.','Decision.')
sub('System response')
def label(k,row):
    v=rv(row,k)
    if k=='T1_s':return f'{v:.5f}'
    if 'drift' in k:return f'{100*v:.4f}%'
    if 'roof' in k:return f'{1000*v:,.1f}'
    return f'{v:,.0f}'
table(['Peak response','P36','L5','Change'],[[name+(' (mm)' if 'roof' in k else ' (kN)' if 'shear' in k else ' (s)' if k=='T1_s' else ''),label(k,p),label(k,l),f'{rv(l,k)/rv(p,k)-1:+.2%}']for name,unit,k in metrics[:2]+metrics[4:9]], [2.69,1.25,1.25,1.31],(1,2,3),11,60)
para(f"P36 has {int(p['states']):,} accepted states and {p['bisections']} bisections. L5 has {int(l['states']):,} states and {l['bisections']} bisections. State counts include the initial condition. Both energy checks passed. Neither run relaxed the 10⁻⁷ convergence tolerance.")
sub('What was tested')
para('P36 uses a 36 mm centre plate throughout. L5 uses 55 mm at storeys 1–5 and 36 mm at 6–25. The 600 mm gross wall contains 545 mm and 564 mm of net concrete respectively. A centred plate gives 272.5 or 282 mm of concrete on each side.')
para('The numerical model assumes full bond and shared in-plane motion. It uses gravity before excitation, P–Δ, 2.5% inherent damping, a nominal 0.0025 s step, confined frame cores, buckling braces and nonlinear coupling hinges. Beam axial stiffness is scaled by 0.00001.')
para('M5 has 112 braces and no fluid viscous dampers. M2, M4 and M6 require their own force, travel and work checks. The M6 parameters are identical at both levels, with Cd 5,200 and α 0.4 per device.',small=True)

pg('How the wall carried shear')
para(f"Every accepted state has 24 signed actions at each of 375 cuts in 225 piers. The check covers {int(l['states'])*375:,} cut states. At each cut, the native total must equal the sum of plate, net concrete and jamb link actions in the same axes.")
sub('L5 at the controlling pier shear ratio')
para(f"{w['cut']} on storey {w['storey']} at {rv(w,'total_record_s'):.6f} s of the input record. All four entries below refer to that instant. A negative share indicates opposition to the total.")
table(['Part','Shear (kN)','Signed share'],[[v,f"{rv(w,k+'_V_kN'):,.2f}",f"{rv(w,k+'_V_kN')/rv(w,'total_V_kN'):.2%}"]for k,v in [('plate','Embedded plate'),('rc','Net concrete'),('link','Jamb link'),('total','Complete cut')]], [3.00,1.80,1.70],(1,2),11,55)
para(f"The largest absolute shear balance error across the entire interval is {rv(s,'max_V_residual_kN'):.3g} kN. Shares change during shaking. The observed fraction applies only at the identified cut and step.",small=True)
sub('Governing values across the interval')
table(['Quantity','Peak ratio','Location'],[[a,f"{rv(s,b):.5f}",s[c]]for a,b,c in [('Whole pier shear','pier_screen','pier_cut'),('Plate shear','plate_screen','plate_cut'),('Plate N–M–V reference','NMV_reference','NMV_cut'),('Net RC stress reference','RC_stress_reference','RC_cut')]], [2.43,1.05,3.02],(1,),10.5,63)
para(f"{s['NMV_above']} cuts exceeded the plate interaction reference. At {s['RC_at_or_above']} cuts, concrete reached or exceeded the stress reference. The bar check added {s['RC_bars_above']} flags. The workbook gives the governing values and full signed balance by cut.")
para('The pier screen places 1.3 times total shear against the plate resistance with no added concrete strength. The embedded web uses 345 MPa yield strength. The separate concrete comparison uses the signed RC component and the net section. Interaction uses concurrent axial force, bending and shear.')
para('No P36 Gorkha XY split is inferred. Its earlier 1.051821 whole-pier result remains open.',small=True)

pg('Member checks and limits of use')
para('A screen above one is a numerical exceedance. A reference above one calls for interpretation of the corresponding material or mechanism. A missing result stays open. The table counts governing criteria in the revised model.')
table(['Family','Peak screen','Over','Ref. above','Missing'],[[name, f"{float(v['ratio']):.5f}" if (v:=worst(a,{'WITHIN','OVER'})) else '—',*[str(sum(r['status']==t for r in a)) for t in ('OVER','REVIEW','MISSING')]]for name in families if (a:=[r for r in checks if r['member']==name]) and name!='FVD'], [1.70,1.31,.73,1.47,1.29],(1,2,3,4),10.5,58)
para('All-element histories cover 3,300 beam segments, 450 columns, 3,200 wall shells, 100 coupling beams and 112 braces. The frame checks combine simultaneous sampled shear and torsion. The workbook also retains the uncapped torque comparison.')
sub('Items that remain open')
para('Storey 13 beams 287, 295, 321 and 331 still require a revised capacity check. L5 reaches 1.01758 by MRSM and 1.02548 by ESM. The wider 1,225 mm option remains a separate study. No member changes were introduced during these comparisons.')
para('The brace force reference and the shortening and extension checks serve different purposes. For the coupling beams, first yield and rotation also require separate interpretation. The tables retain both checks for each family.')
para('The remaining 132 windows need their own checks. This short interval cannot establish full-record performance or approval for construction.')
pg('What warrants another model check?')
para('The following comparisons hold M5 Kocaeli XY demands fixed. A lower ratio here identifies a question for a matched model. Changes in mass, load sharing, post-yield behaviour and redistribution could change the outcome.')
sub('Selected fixed-force alternatives')
alts=[(r['family'],r['alternative'],f"{float(r['peak_ratio']):.4f}",r['above_count'])for r in sens if r['alternative'] in ('CHS 406.4 × 25','+2 bars per group','75 mm at S1–3','1650 × 1650 mm')]
table(['Criterion','Assumption','Peak ratio','Above one'],alts,[2.00,2.35,1.05,1.10],(2,3),10.5,55)
para('At the original plate thickness, 11 interaction flags occurred on storeys 1–3. A 75 mm plate there would bring the peak interaction reference to 0.9661 at fixed forces. The concrete stress ratio still reaches 1.3018 on storey 13. A thicker base plate alone cannot resolve both issues.')
para('The maximum beam strain reached 11.26 times yield strain. At the installed sections, 14 brace legs exceeded the design compression reference, seven exceeded the design tension reference and 81 coupling beams exceeded the diagonal design reference. These force checks differ from deformation screens. Counting them as interchangeable would conceal important demands.')
para('The column axial comparison exceeds one on 78 members. A larger area alone cannot establish biaxial capacity. A revised solution must also assess the storey 13 receivers and the concrete shear demand before any size is accepted.')
para('Both initial nonlinear modal audits used 40 modes. Each model reached 90% participating mass in both axes. The 96-mode elastic header preparation is separate. The L5 wall checks used all accepted states. Frame torque checks used 376 sampled records at 0.02 s intervals.',small=True)
sub('Review records')
cite([('P36 archive',next(r['archive_url']for r in rows('Windows')if r['run']==p['run'])), ('L5 archive',pub['archive_url']),('Verification and input records','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261230_REVIEW45')])
cite([('OpenSeesPy element recorder','https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html'),('Response at one step','https://openseespydoc.readthedocs.io/en/latest/src/eleResponse.html')])
doc.save('Release/Depth650_Review_45.docx')
