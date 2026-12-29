"""Build thesis tables from the verified evidence release. Run in the Office directory."""
import csv, json, sys
from pathlib import Path
from word_base import *
root=Path(sys.argv[1])
def rows(name):
    with (root/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def f(s):return None if s=='' else float(s)
def st(s):return str(s).replace('_',' ')
peaks=rows('Impact')
width=rows('ReceiverWidths')
register=rows('TrialWindows')
models=rows('MatchedModels')
changes=rows('Impacts')
audit=rows('RecorderCoverage')
audit=[x for x in audit if x['event']=='Kocaeli']
cuts=rows('Governing')
tags=['C36R40','L5R40','U55R39']
def ratio(k,check,m='MRSM'):
    r,=[r for r in peaks if r['study']==k and r['check']==check and r['method']==m]
    return f(r['ratio'])
def wide(k,m):
    r,=[r for r in width if r['model']==k and r['method']==m and r['width_mm']=='1225']
    return f(r['peak'])
def get(k):
    return [ratio(k,c) for c in ('Equivalent shear and torsion','Confinement','Compression','Diagonal group','Whole-pier reference')]+[wide(k,'MRSM')]
def result(layout,check):
    r,=[r for r in peaks if r['study']=='P36' and r['layout']==layout and r['axis']=='XY' and r['check']==check and (check!='Shear' or r['member']=='Column')]
    return f(r['ratio'])
def s(x):return f"{float(x):.4f}"
tabs={}
def tab(n,title,note,headers,widths,values,fmt='',ht=26):
    heads=headers.split('|')
    assert len(heads)==len(widths) and values and all(len(v)==len(heads)for v in values)
    tabs[n]=dict(title=title,note=note,heads=heads,width=widths,rows=values,formats=fmt,ht=ht)
tab('Findings','Kocaeli and the lower-five plate trial  /  Review 42',
    'OpenSeesPy diagnostic results. The selected M5 model has braces. The M6 layout adds 20 dampers at each of storeys 13 and 25.',
    'Question|Finding|Evidence|Interpretation',[23,24,36,63],[
    ['All members pass?','No','M5 MRSM, L5R40','Four storey 13 receiver beams exceed the capacity envelope.'],
    ['Plate schedule','55 mm, then 36 mm','600 mm gross wall','Use 55 mm on storeys 1–5. Concrete skins are 272.5 mm each below the change and 282 mm above.'],
    ['Receiver trial','1,225 × 1,168 mm','Same bar positions and hoop core','The width change clears the fixed-force comparison. Its changed mass and stiffness need a new solution.'],
    ['Trial scope','19 per layout','8 records, XY and YX','133 planned short intervals. See the live L5 trials view for progress.'],
    ['Kocaeli baseline','3 XY completed','P36 M0, M1 and M2','Each has a separate plate interaction reference above 1 and a missing RC area check.'],
    ['Gorkha baseline','1.051821','P36 M5 XY, storey 2','The exact steel share at the governing instant remains unknown.'],
    ['What changes?','Redistribution','See Matched forces','Compare the same M5 frame and the same method. Independent peak forces may occur at different locations.'],
    ['Next decision','Await matched NLTHA','375 signed wall cuts','Check every applicable response. A completed interval alone gives no section approval.']],ht=36)
tab('M5 comparison','Matched M5  /  Ultimate limit state response spectrum',
    'Receiver ratio covers capacity shear and torsion. The whole-pier number compares independent spectra, without gravity. The trial column uses fixed forces.',
    'Model|Beam D/C|Column D/C|Brace D/C|Coupling D/C|Pier ref.|Wider trial|Plate position',[17,14,15,14,15,14,14,30],
    [[k,*get(k),v]for k,v in zip(tags,['36 mm throughout','55 mm on 1–5','55 mm throughout'])],
    'C:u D:u E:u F:u G:u H:u')
tab('Kocaeli','Recorded P36 baselines  /  XY',
    'These are separate peak ratios. Column and wall entries are shear screens. Brace and coupling entries use deformation. Blank cells indicate an absent device or brace.',
    'Layout|Beam V + T|Column|Wall pier|Plate shear|Plate interaction ref.|Hinge|Brace shortening|FVD force|Travel',[14,14,14,14,14,17,14,15,14,14],
    [[m,*[result(m,c) for c in ['Shear with torsion','Shear','Whole pier shear','In-plane shear','Concurrent N, M and V','Post-yield hinge rotation']],
      result(m,'Post-buckling shortening')if m=='M1'else None,result(m,'Force with margins')if m=='M2'else None,
      result(m,'Terminal travel with margins')if m=='M2'else None]for m in ['M0','M1','M2']],'C:u D:u E:u F:u G:u H:u I:u J:u K:u')
tab('Receivers','Storey 13  /  Receiver width sensitivity',
    'The 1,168 mm square row is assigned. The remaining rows keep its actions fixed. A depth-use ratio above 1 also rules out that geometry.',
    'Model|Method|Width mm|Depth mm|Beam|Zone|Direct|Envelope|Depth use|Zones over 1|Basis',[14,11,12,12,10,12,13,14,14,12,22],
    [[r['model'],r['method'],int(r['width_mm']),int(r['depth_mm']),r['beam'],r['zone'],f(r['peak_direct']),f(r['peak']),f(r['depth_use']),int(r['above']),r['basis']] for r in width],
    'D:i E:i H:u I:u J:u K:i')
tab('Matched forces','What changes with the plate schedule?',
    'Change = (new peak − matched 36 mm peak) / matched peak. Native RC-map forces exclude plate actions. Member locations can switch. See Impacts.csv for both locations.',
    'Model|Method|Member|Quantity|Unit|C36 peak|New peak|Change|New location',[13,13,21,26,12,16,16,13,31],
    [[r['model'],r['method'],r['member'],st(r['metric']),r['unit'],f(r['ref_peak']),f(r['new_peak']),None,r['new_location']] for r in changes if f(r['ref_peak'])],
    'G:d H:d I:r',32)
tab('Signed shear','Peak total shear  /  Same instant, section and local axis',
    'Original P36 XY windows. All four actions are signed. Plate share describes only this time. Residual = total − plate − RC − link, in kN.',
    'Case|Cut|Record s|Total kN|Plate kN|RC kN|Link kN|Steel share|Residual kN',[13,32,15,16,16,16,14,15,16],
    [[r['layout'],r['cut'],*[f(r[c])for c in ('peak_record_s','total_kN','plate_kN','rc_kN','link_kN')],None,None]for r in cuts],
    'D:d E:d F:d G:d H:d I:p J:u')
tab('Member checks','Numerical checks and comparisons  /  Kocaeli and M5 elastic cases',
    'OVER indicates a screen above 1. REVIEW flags a comparison above its reference. NA means the component is absent. Missing and pending items remain open.',
    'Study|Case|Method|Axis|Member|Check|Ratio|Result|Location|Basis',[14,8,12,8,18,27,14,16,24,45],
    [[r['study'],r['layout'],r['method'],r['axis'],r['member'],r['check'],f(r['ratio']),r['status'],r['location'],r['basis']]for r in peaks if r['status']!='PENDING'],
    'H:u',43)
tab('Recorder audit','Recorded states and wall coverage',
    'Energy, finite values, recorder coverage and design limits answer different questions. The member file is sampled. The new L5 cut stream uses every accepted step.',
    'Case|Motion|Axis|Frames|FVD|Braces|Snapshots|Aligned cuts|FVD sign|Audit',[13,21,10,12,11,12,15,16,20,24],
    [[r['layout'],r['event'],r['orientation'],int(r['beam'])+int(r['column']),int(r['fvd']),int(r['brace']),int(r['member_snapshots']),int(r['simultaneous_shear']),r['fvd_sign'],r['status']]for r in rows('RecorderCoverage')],'E:i F:i G:i H:i I:i')
tab('Trial register','Selected L5R40 trials  /  55 mm on levels 1–5, 36 above',
    'Each model has 19 windows. The register is the input schedule. Elapsed seconds start at zero. The last column adds the window start and duration for an independent check.',
    'Layout|Motion|Axis|Part|Start s|Length s|End s|End check s|Model hash prefix',[15,21,13,13,14,14,14,16,26],
    [[r['layout'],r['event'],r['axis'],int(r['part']),f(r['start_s']),f(r['duration_s']),f(r['end_s']),None,r['model_sha256'][:16]]for r in register],
    'F:d G:d H:d I:d')
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False,allow_nan=False),encoding='utf8')

pg('Does the lower-five plate clear every check?')
para('No. The four storey 13 receiver beams exceed the shear and torsion limit for all three M5 plate schedules. The lower-five schedule is in diagnostic testing. Its dynamic performance is still open.','Decision.')
para('The matched models keep the same frame and 600 mm gross wall. The selected model embeds a centred 55 mm plate on storeys 1–5 and a 36 mm plate above. Each concrete face is 272.5 mm or 282 mm thick, respectively. The model assumes full bond and shared in-plane motion.')
sub('What changed in M5')
table('Plate schedule|Beam|Column|Brace|Coupling|Pier ref.',
      [[n,*[s(a) for a in get(k)[:5]]]for k,n in zip(tags,['36 mm throughout','55 mm on 1–5','55 mm throughout'])],
      [1.65,.91,.92,.85,1.05,1.12],(1,2,3,4,5))
para('Ultimate limit state MRSM. The columns show the receiver capacity envelope, column confinement, brace compression, coupling diagonal group and independent whole-pier shear reference. The pier reference excludes gravity. Each value is a separate maximum.',small=True)
para('The selected plate adds 672 kN of dead load relative to the matched 36 mm control. The first period falls from 2.2734 s to 2.2258 s. The pier ratio falls while brace and coupling demand increase. The uniform 55 mm model adds 3,346.8 kN and brings the coupling ratio close to 1.')
sub('Why the beam flag remains')
para('Objects 287, 295, 321 and 331 each have three flagged zones. The capacity check combines gravity, brace imbalance and torsion. The direct response bound is smaller. The two checks answer different questions.')
para(f'Keeping bar positions and the 1,072 mm hoop core fixed, widening those beams from 1,168 to 1,225 mm at 1,168 mm depth gives {s(wide("L5R40","MRSM"))} for MRSM and {s(wide("L5R40","ESM"))} for the ESM comparison at the old actions. The extra concrete adds 35.61 kN. Recalculate the response before adopting this change.')
pg('What the Kocaeli histories show')
para('The three P36 baselines below cover 2.125–9.625 seconds of Kocaeli XY. Their frame and plate assignments differ from the selected L5 model. The files contain 375 simultaneous peak-shear records each. The plate interaction histories use a coarser time grid.')
table('Case|States|Pier shear|Plate shear|Plate N–M–V|Hinge rotation',
      [[r['layout'],f"{int(r['accepted_states']):,}",*[s(result(r['layout'],k))for k in ('Whole pier shear','In-plane shear','Concurrent N, M and V','Post-yield hinge rotation')]]for r in audit],
      [.62,.8,1,1.18,1.48,1.42],(1,2,3,4,5))
para('Values after the state count are dimensionless. Plate N–M–V is a sampled interaction reference. First yield and nominal strength exceedances prompt review. Each case also lacks a usable RC area calculation.',small=True)
sub('What shares the shear')
para('At the M2 peak on the four-metre pier X12_Z4-6.5_X10-14 at elevation 4 m, the signed total was −14,351.12 kN at record time 4.535 s. Steel took −4,995.08 kN and RC took −9,356.05 kN. The link contribution was zero. The 34.81% steel share belongs to that instant alone.')
para('M5 Gorkha XY still has a P36 whole-pier ratio of 1.051821. The archive does not establish the exact split at 47.4575 seconds. Substituting 55 mm at constant demand gives a sensitivity only. Neither separate modal peaks nor the Kocaeli share can recover that missing tuple.')
sub('Braces and dampers')
para('M1 shortening reached 0.5135 of its screen. Tension and compression exceeded their nominal references at ratios 1.0228 and 1.0672. The older M5 Gorkha XY record also had two tension and ten compression flags. Retain cyclic demand checks alongside these comparisons.')
para('M2 peak device force was 2,101.7 kN with 23.425 mm terminal travel. The force and travel screens including margins are 0.8948 and 0.3236. The force sign is unverified, so signed work needs independent corroboration.')
pg('How to read the trial results')
para('This review captures the start of the L5R40 campaign. M5 Kocaeli XY entered the transient analysis. No completed L5 record is claimed. The Excel register and Studio view distinguish planned, active and reviewed cases.')
table('Analysis item|Model or verification basis',[
 ['Motion schedule','Gorkha, Landers, Northridge, Kobe, Kocaeli, Chi-Chi, Hector Mine and Loma Prieta. XY and YX, plus a second Kobe XY and both second Hector Mine intervals.'],
 ['Trial count','19 intervals × 7 layouts. Each is an independent short diagnostic. Full-record acceptance remains outside these results.'],
 ['Frame and wall','Designed Fe550 cages. Confined frame cores and all wall ends. The latter extends beyond 132 designed pier ends in M5. The assumed plate yield stress is 345 MPa.'],
 ['Outriggers','CHS 406.4 × 20 mm with buckling, E = 200 GPa. Coupling beams 600 × 1,500 mm, clear span 2,000 mm. Use the matched header analysis for each layout.'],
 ['Dampers','M2 and M4 have 20 devices each. M6 has 20 at each of levels 13 and 25. Use Cd = 5,200 kN/(m/s)^0.4 and α = 0.4 at both levels. M5 has no dampers.'],
 ['Clock','Gravity first. P–Δ active. Scale 1.0, damping 2.5%, initial step 0.0025 s, tolerance 10⁻⁷ m. Preserve accepted subdivisions and exclude failed iterations.'],
 ['Wall recorder','At each accepted state retain six signed actions for each of the total, plate, concrete and link contributions at 375 cuts. Test equilibrium, independent peak times and clock integrity before reporting a split.']],
 [1.38,5.12],sz=10.5,pad=55)
para('The native elastic AREA table omits plates. Its wall values cover mapped RC and applicable links. Use the separate whole-pier calculation for the spectral comparison. Service gravity layer forces cannot resolve earthquake sharing.',small=True)
para('Use the member histories and cut ledgers together. A missing channel, an absent device, an exceeded reference and an exceeded numerical screen carry different meanings. These are thesis calculations with assumed material and device behaviour.',small=True)
cite([('OpenSeesPy element recorder','https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html'),('PEER tall-building guidelines','https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf'),('Project evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261229_REVIEW42')])
doc.save('Release/Depth650_Review_42.docx')
