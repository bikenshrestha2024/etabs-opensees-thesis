from pathlib import Path
import json,math
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH,WD_TAB_ALIGNMENT
doc=Document(); sec=doc.sections[0];sec.page_height=Inches(11);sec.page_width=Inches(8.5)
sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Inches(1)
sec.header_distance=sec.footer_distance=Inches(.48)
doc.core_properties.title='Depth650 • Axial restraint, damper work and member checks'
doc.core_properties.author='Depth650 study'
for key,sz in [('Normal',12),('Heading 1',18),('Heading 2',14),('Heading 3',12)]:
 st=doc.styles[key];st.font.name='Times New Roman';st.font.size=Pt(sz);st.font.color.rgb=RGBColor.from_string('161C21')
 st.font.bold=key!='Normal'
 fmt=st.paragraph_format;fmt.space_after=Pt(6);fmt.space_before=Pt(0 if key in ('Normal','Heading 1') else 5);fmt.line_spacing=1.05
 if key!='Normal':fmt.keep_with_next=True
def el(t,**attrs):
 x=OxmlElement('w:'+t)
 for k,v in attrs.items():x.set(qn('w:'+k),str(v))
 return x
def txt(p,s,sz=12,b=False,c='161C21'):
 r=p.add_run(str(s));r.font.name='Times New Roman';r.font.size=Pt(sz);r.bold=b;r.font.color.rgb=RGBColor.from_string(c);return r
def link(p,s,url):
 h=el('hyperlink');h.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True));r=el('r');fmt=el('rPr')
 for i in (el('rFonts',ascii='Times New Roman',hAnsi='Times New Roman'),el('color',val='1A5467'),el('u',val='single'),el('sz',val=21)):fmt.append(i)
 t=el('t');t.text=s;r.append(fmt);r.append(t);h.append(r);p._p.append(h)
def pg(s):
 p=doc.add_heading(s,1)
 if s!='Member checks and sizing decision':p.paragraph_format.page_break_before=True
def sub(s):doc.add_heading(s,2)
def para(s,lead='',small=False):
 p=doc.add_paragraph();sz=10.5 if small else 12
 if lead:txt(p,lead+' ',sz,True)
 txt(p,s,sz,False,'344959' if small else '161C21')
 return p
def table(h,rows,width,align=(),sz=10.5,pad=45):
 h=h.split('|');assert len(width)==len(h) and abs(sum(width)-6.5)<.00001,(width,sum(width))
 tb=doc.add_table(rows=0,cols=len(h));tb.autofit=False;tb.alignment=WD_TABLE_ALIGNMENT.CENTER
 pr=tb._tbl.tblPr; bd=el('tblBorders')
 for side in ['top','bottom','insideH']:
  bd.append(el(side,val='single',sz='5' if side!='insideH' else '3',color='9CAAB0' if side!='insideH' else 'DDE2E5'))
 pr.append(bd);mar=el('tblCellMar')
 for side in ['top','bottom','left','right']:mar.append(el(side,w=pad if side in ('top','bottom') else 62,type='dxa'))
 pr.append(mar)
 for col,w in zip(tb.columns,width):col.width=Inches(w)
 for i,row in enumerate([h]+rows):
  a=tb.add_row();pr=a._tr.get_or_add_trPr();pr.append(el('cantSplit'))
  if not i:pr.append(el('tblHeader'))
  assert len(row)==len(h)
  for j,(cell,s) in enumerate(zip(a.cells,row)):
   cell.width=Inches(width[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   if not i:cell._tc.get_or_add_tcPr().append(el('shd',fill='EAEFF1'))
   p=cell.paragraphs[0];p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.01
   if j in align:p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
   txt(p,s,sz,not i or j==0,'1A4150' if not i else '161C21')
 p=doc.add_paragraph();p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=Pt(4)
for loc,left,right in [(sec.header,'DAMPED OUTRIGGER STUDY     /     DEPTH650','RESEARCH REVIEW     •     28 DEC 2026'),(sec.footer,'OpenSees   /   ULS quick checks     •     16 of 133 intervals','M0–M6     /     ')]:
 p=loc.paragraphs[0];p.style="Normal";p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5),WD_TAB_ALIGNMENT.RIGHT);txt(p,left+'\t'+right,9,False,'425865')
 if loc._element.tag.endswith('ftr'):p._p.append(el('fldSimple',instr='PAGE'))


def cite(links):
 p=doc.add_paragraph()
 for j,(s,href) in enumerate(links):
  if j:txt(p,'    •    ',10)
  link(p,s,href)
asce='https://doi.org/10.1061/9780784415788'
aisc='https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf'
src='https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/1519907f/'
nl=src+'components/nonlinear_time_history/'


import csv
def read(name):return list(csv.DictReader(Path('v18/'+name+'.csv').open(encoding='utf-8-sig')))
checks=read('MemberChecks')
def best(k):return max([r for r in checks if r['key']==k],key=lambda r:float(r['ratio']or 0))
base='https://github.com/bikenshrestha2024/etabs-opensees-thesis/'
study=base+'tree/1f5822dc/docs/validation/20261227_DEPTH650_4000/QuickResults/Runs'
nbc='https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'
pg('Member checks and sizing decision')
para('Keep the current inputs for the seven workers. A change to axial restraint materially changes the local beam forces. A building replay must establish how much of this effect survives redistribution. Taper17 remains a separate candidate.','Decision.')
para('The evidence covers 14 Loma Prieta intervals in M0–M6 and both Gorkha orientations in M0. Of 542 rows, 304 are project screens. All 304 are within their stated limits. Of 216 comparisons, 132 exceed a reference. Six plate interactions have insufficient data. Sixteen rows identify absent components.','Scope.')
sub('Closest project screen in each family')
top=[]
for m in ['Shear wall','Beam','Column','Steel plate','Coupling beam','Brace','FVD']:
 q=max([r for r in checks if r['member']==m and r['role']=='Screen'],key=lambda r:float(r['ratio']))
 top.append([m,q['layout']+' '+('LP' if q['earthquake']=='Loma Prieta' else 'GK')+' '+q['direction'],q['storey'],q['object'].split(',')[0].split(' · ')[0],q['check'],f"{float(q['ratio']):.3f}"])
table('Family|Case|Floor|Object or pier|Check|D/C',top,[1.1,.92,.51,1.57,1.86,.54],(2,5),9.7,53)
para('LP denotes Loma Prieta and GK denotes Gorkha. D/C is the demand divided by the stated limit. The reported maximum of 0.91613 occurred at 7.6625 s in the original record. A result below one applies only to the listed check.',small=True)
sub('Find a location in Studio')
para('In Progress and peaks, choose a completed run and select Check selected run. Tab 12 lists the member, storey, object or pier, demand, reference, ratio and original record time when available. Choose All windows to compare layouts.')
para('Use Basis to separate screens from comparisons. An amber row needs interpretation of the stated reference. A purple row lacks data. A red row exceeds a project limit. A dash indicates no verified value. The workbook’s Checks sheet contains the same locations.')
cite([('Completed window evidence',study),('Taper17 inputs',base+'tree/760d4761/docs/validation/20261228_TAPER17')])

pg('Beam axial restraint at damper connections')
para('With 1.0 restraint, the median peak shear rose by 85.5% in XY and 92.5% in YX under prescribed rotations. Peak moment roughly doubled. Changing every beam in the running model on that evidence would confound the comparison.','Finding.')
para('The M6 Loma Prieta trial uses 40 receiving-beam segments at 20 inverted-V apexes in each direction. The 80 replays use the same section, steel, concrete, orientation and sampled joint rotations. The diaphragm endpoints have zero net axial translation. The model’s release permits beam elongation at 0.00001. A value of 1.0 suppresses that release.')
def val(r,k):return float(r[k])
a=[r for r in read('M6_Loma_Prieta_Axial_summary')if r['storey']=='Both']
table('Quantity|XY|YX',[[label,*[fmt.format(val(r,key)) for r in a]]for label,key,fmt in [
 ('Median segment shear factor','median_held_over_soft_Vz_kN','{:.3f}'),
 ('Median end moment factor','median_held_over_soft_My_kNm','{:.3f}'),
 ('Peak compression at 0.00001, kN','soft_Ncomp_kN','{:.3f}'),
 ('Peak compression at 1.0, kN','held_Ncomp_kN','{:,.0f}'),
 ('Peak shear at 0.00001, kN','soft_Vz_kN','{:,.0f}'),
 ('Peak shear at 1.0, kN','held_Vz_kN','{:,.0f}'),
 ('Peak end moment at 0.00001, kN·m','soft_My_kNm','{:,.0f}'),
 ('Peak end moment at 1.0, kN·m','held_My_kNm','{:,.0f}')]], [3.98,1.26,1.26],(1,2))
para('Maxima can occur on different segments. Factors are medians of individual segment ratios. A peak compression of 16,398 kN in the fully restrained XY replay is a sensitivity result. It is unsuitable as a replacement design force.',small=True)
sub('What the actual nonlinear histories show')
para('All nine receiving segments reaching first bar yield were at floor 13. In XY, beams 287, 295, 303, 321 and 331 reached yield. In YX, beams 287, 295, 321 and 331 did so. No floor 25 receiving segment reached yield in these windows. The highest native strain-to-yield ratio was 6.993 at beam 287, segment 100397. Check deformation capacity and anchorage separately.')
para('With 0.02 s samples, soft replay peak shear and moment differed from native peaks by at most 0.45% and 0.24%. A signed channel differed locally by up to 18.64% of peak. The full-building XY and YX input checks matched the original M6 settings except for the ratio. They do not supply response results.',small=True)
cite([('OpenSees diaphragm constraints','https://opensees.berkeley.edu/wiki/index.php/Rigid_Diaphragm_Consequences'),('Axial restraint research','https://www.iris.unict.it/handle/20.500.11769/374176')])

pg('Damper work and building response')
para('All 160 device histories show positive net terminal work. M6 dissipated the largest estimated fraction of input energy in both orientations. The CHS braces displaced by the devices also alter the load path and stiffness. The differences below combine those effects.','Finding.')
work=[r for r in read('FVD_windows') if int(r['devices'])]
table('Case|Dir|Legs|Input kJ|Terminal kJ|Viscous kJ|Viscous %|Floor 25 %',[[r['layout'],r['direction'],r['devices'],*[f"{val(r,k):,.0f}" for k in ('signed_input_kJ','terminal_kJ','dashpot_implied_kJ')],f"{val(r,'dashpot_pct_input'):.2f}", f"{val(r,'level25_pct'):.2f}"] for r in work],[.52,.45,.45,1.03,1.12,1.02,.95,.96],tuple(range(2,8)),10)
para('Viscous % uses signed input energy for that analysis. Floor 25 % uses total terminal work. The Maxwell damper has a series spring. Work at the terminals includes the change in elastic energy. Peak terminal movement is not a measured piston stroke.',small=True)
sub('M6 compared with braced M5')
ch=[r for r in read('Loma_FVD_changes')if r['reference']=='M5']
table('Direction|Axis|Edge drift|Roof displacement|Base shear',[[r['direction'],r['axis'],*[f"{val(r,k):+.2f}%"for k in ('edge_drift_pct_change_pct','top_mm_change_pct','base_kN_change_pct')]]for r in ch],[1,.65,1.42,1.95,1.48],(2,3,4))
para('The X roof peak rose in both orientations while the Y roof peak and Y edge drift fell. Each row compares like intervals. A roof peak and a drift peak need not occur on the same storey or at the same time. The replacement lowers the M6 first-mode squared frequency by 11.22% relative to M5. This index alone cannot separate stiffness from modal mass changes.')
sub('Peak force and peak travel occur on different storeys')
para('In M6 XY the peak force was 1,897 kN at device 710030 on storey 25. The 24.04 mm peak travel occurred at device 710013 on storey 13. In YX the corresponding values were 1,741 kN at 710039 and 18.30 mm at 710020. The individual-device histories correct the grouped floor label.')
para('Opposing pair motion supplied over 99% of M6 terminal work. Vertical contributions were inferred from recorded axial movement and horizontal projection. Individual inferred contributions can act against horizontal motion. Retain Cd 5,200 kN/(m/s)^0.4 as a trial pending device qualification and matched global replays.',small=True)
cite([('OpenSees Maxwell damper','https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html'),('M6 XY archive',base+'releases/download/depth650-records-20261227/window_01_M6.zip'),('M6 YX archive',base+'releases/download/depth650-records-20261227/window_06_M6.zip')])

pg('What still controls section selection')
para('Review the P36 plate recovery, column interaction and brace actions before selecting final sections. Each row below exceeded a reference value. First yield, a simplified axial check and a composite section interaction represent different engineering questions.','Priority.')
table('Comparison|Case|Floor|Object|Ratio|Time s',[[label,z['layout']+' '+z['direction'],z['storey'],z['object'].split('@')[0],f"{val(z,'ratio'):.5f}",z['time_s'] or '—']for k,label in [('plate_use','Plate N–M–V'),('column_axial','Column axial'),('brace_tension','Brace tension'),('brace_compression','Brace compression'),('coupling_shear','Coupling yield shear')]for z in [best(k)]],[1.57,.8,.51,1.94,.9,.78],(2,4,5),10)
para('The coupling yield shear is from Gorkha. The other rows are from Loma Prieta. M6 plate interaction also reached 1.66724 at 9.155 s in YX. Check coincident section forces and the steel–concrete transfer assumption. Column axial demand requires simultaneous biaxial moments and cage-specific resistance. Check brace deformation, connections and the unbalanced beam load. A coupling yield reference near one needs the associated rotation review.',small=True)
para('Repeat M0–M5 Loma Prieta XY at the end for missing plate components. M0 Loma Prieta YX and Gorkha YX have only three components. Retain their repeat remarks. The six shear-only histories cannot establish interaction.','Recorder coverage.')
sub('Taper17 remains a separate 99.6 m model')
para('All seven inputs use 55, 55, 45 and 45 mm plate at levels 1–4 and 36 mm above with revised Fe550 cages and CHS 406.4 × 20. Floors 13 and 25 are 3.8 m and all others 4.0 m. M0 gravity balanced at 353,915.87 kN. The initial P–Δ factors were 1.0117 and 1.0156.')
table('State|Axis|Empirical s|Rayleigh s|Adopted s|ESM drift|P–Δ factor',[[r['state'],r['axis'],*[f"{val(r,k):.4f}"for k in ('empirical_s','rayleigh_s','adopted_s')],f"{val(r,'ESM_drift'):.3%}",f"{val(r,'pdelta_at_drift'):.4f}"]for r in read('Taper17_M0_ESM')],[.7,.55,1.11,1.03,1.00,1.04,1.07],(2,3,4,5,6),10)
para('The adopted period is the smaller of the Rayleigh value and 1.25 times the empirical period. The ULS static case is a comparison for this height. M0’s gravity-loaded ULS Y mass reached only 89.999159% with both 40 and 48 modes. The first-order combinations reached 90.000728% with 48 modes. The 96-mode run cleared the mass check in both directions. Require the spectra, independent frame share, joint ratios and matched nonlinear evidence before promotion.',small=True)
cite([('NBC 105:2025 §§3.2, 5.1 and 7.3',nbc),('Taper17 data and procedures',base+'tree/5323b4d6/docs/validation/20261228_TAPER17')])
pg('Taper17 spectrum verification')
para('These are independent M0 checks for the tapered plate candidate. Each row covers the governing storey in one gravity-loaded case. The sign denotes accidental eccentricity. E0 is the centred case. Check the complete section design before using a drift result for sizing.')
sp=read('Taper17_M0_MRSM')
table('State|Case|Raw kN|Scale|Scaled kN|Floor|Drift|Limit',[[w['state'],w['case'],f"{val(w,'raw_kN'):,.0f}",f"{val(w,'force_factor'):.3f}",f"{val(w,'scaled_kN'):,.0f}",w['floor'],f"{val(w,'peak_drift'):.3%}",f"{val(w,'limit'):.2%}"]for w in sp],[.58,.94,.91,.68,.98,.57,.93,.91],(2,3,4,5,6,7),10)
sub('Effective horizontal mass')
modal=read('Taper17_M0_modal')
by={(w['state'],w['modes'],w['axis']):val(w,'mass_pct') for w in modal}
pairs=sorted({(w['state'],int(w['modes'])) for w in modal})
table('State|Modes|X mass %|Y mass %|Both axes ≥ 90%',[[s,n,f"{by[s,str(n),'X']:.6f}",f"{by[s,str(n),'Y']:.6f}",'Yes' if min(by[s,str(n),u]for u in 'XY')>=90 else 'No']for s,n in pairs],[.95,.8,1.5,1.5,1.75],(1,2,3),10.5)
para('The 48-mode serviceability analysis reproduced the earlier X and Y drift peaks to three decimal places in percent. The largest X result occurs at floor 9. The largest Y result occurs at floor 15. These are below the serviceability drift threshold.','SLS.')
if not any(r['state']=='ULS'for r in sp):para('The 96-mode analysis first reached 90% at mode 8 along X and mode 61 along Y. The gravity-loaded ULS spectrum is still open. Each configuration requires its own modal and spectrum results. No Taper17 case has replaced a queued P36 run.','ULS.')
para('The Spectra and Modal mass worksheets provide the numerical evidence. The Taper17_M0_MRSM.csv file contains the force scales, independent support shear and model digest. The SLS combination archive preserves the separate first-order member and wall records.',small=True)
cite([('NBC 105:2025 §§7.3–7.5',nbc),('Study archive',base+'tree/main/docs/validation/20261228_MEMBER18/Taper17')])
doc.save('v18/Depth650_Member_Checks_Axial_FVD_2026-12-28.docx')
