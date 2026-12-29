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
doc.core_properties.title='Preview50 M0 spectrum recovery and M5 Gorkha XY wall review'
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
 if s!='M0 spectrum recovery and M5 wall review':p.paragraph_format.page_break_before=True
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
for loc,left,right in [(sec.header,'DAMPED OUTRIGGER STUDY     /     DEPTH650','RESEARCH REVIEW     •     29 DEC 2026'),(sec.footer,'OpenSees   /   Preview50 and P36     •     Research review','M0–M6     /     ')]:
 p=loc.paragraphs[0];p.style="Normal";p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5),WD_TAB_ALIGNMENT.RIGHT);txt(p,left+'\t'+right,9,False,'425865')
 if loc._element.tag.endswith('ftr'):p._p.append(el('fldSimple',instr='PAGE'))


def cite(links):
 p=doc.add_paragraph()
 for j,(s,href) in enumerate(links):
  if j:txt(p,'    •    ',10)
  link(p,s,href)
from tables import tbl,read
nbc='https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'
repo='https://github.com/bikenshrestha2024/etabs-opensees-thesis/'
report=repo+'tree/main/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/PREVIEW50_REVIEW_29/'
evidence=repo+'tree/main/docs/validation/20261229_PREVIEW29/'
p=read('M5Peak')
data=tbl('M0Spectra')
pg('M0 spectrum recovery and M5 wall review')
para('The 96-mode retry completes the M0 elastic analysis sequence. The M5 Gorkha XY wall exceeded two project screening limits under the original P36 model. Keep 55 mm at storey 2 in the independent Preview50 trial. Final sizing remains open.')
sub('What changed in M0')
table('Calculation|Modes|X mass|Y mass|Finding',[
 ['ULS combinations, first run','48','93.898%','89.993%','Y below 90%'],
 ['ULS combinations, retry','96','95.291%','93.130%','16 verified'],
 ['SLS combinations','48','94.120%','93.147%','8 verified'],
 ['ULS building response','96','95.294%','93.129%','6 cases'],
 ['SLS building response','96','95.412%','93.383%','6 cases']
],[2.3,.65,1,1,1.55],(1,2,3),10.5,45)
para('The first ULS attempt missed the Y threshold by 0.007319 percentage points. The retry retained the static cases. Each successful combination contains 32 support rows and a separate global resultant. The recovery preserves the original failed attempt.',small=True)
sub('Building response by direction')
arr=[]
for state in ('ULS','SLS'):
 for a in 'XY':
  r=max([r for r in data if r['state']==state and r['case'][0]==a],key=lambda r:float(r['max_drift']))
  arr.append([state+' '+a,r['case'],f"{float(r['scaled_kN']):,.0f}",f"{float(r['max_drift']):.4%}",r['storey'],f"{float(r['limit']):.2%}",f"{float(r['roof_design_mm']):.1f}"])
table('Case|Controls|V, kN|Drift|Level|Limit|Roof, mm',arr,[.85,1,.96,1,.71,.85,1.13],(2,3,4,5,6),10.5,44)
para('All four peak drifts are below the study limits. Force multipliers for the centered ULS cases are 1.2711 in X and 1.4850 in Y. The displacement multiplier remains 1.0 under NBC §7.5. The modal combination calculator includes a residual term and maintains its own force factors.',small=True)
para('The separate study runs M1, M5, M6, M2, M3 and M4 in order. M1 completed gravity and load-path checks. Its initial P–Δ ratios are 1.0114 X and 1.0139 Y. All 16 ULS combinations completed at 96 modes with 95.289% X and 93.200% Y mass. M1 building response remains open. Existing P36 histories remain a separate comparison. Structural acceptance and native model equivalence are open.',small=True)
cite([('NBC 105:2025 §§7.3–7.5',nbc+'#page=63'),('Combination evidence',evidence),('Report tables',report)])
pg('M5 Gorkha XY • why the ratio reached 1.052')
para('The governing P36 cut is at the bottom of storey 2, elevation 4 m, in pier Y12_Z4-8_X6-12. The 6 m pier contains a 36 mm central steel plate and 564 mm of net reinforced concrete.')
sub('Three checks answer different questions')
table('Check|Calculation|Interpretation',[
 ['Whole pier','1.3 × 32,558.54 / 40,240.80 = 1.051821','Above the project screen by 5.18%. The entire shear is compared with the plate reference.'],
 ['Plate shear','16,933.27 / 40,240.80 = 0.420799','Direct maximum shear in steel. Alone it cannot check axial force and bending.'],
 ['Plate interaction','1.129374 at 47.445 s, upper bound 1.132929','Simultaneous axial force, moment and shear exceeded the project interaction reference.']
],[1.3,2.05,3.15],(),10.5,62)
para('The reference is 0.90 × 0.60 × 345 MPa × 36 mm × 6,000 mm. The 1.3 multiplier applies here as a single-window project screen. A suite-level acceptance check requires qualified records and the applicable demand statistic.',small=True)
sub('What was carried at 47.4575 seconds?')
para('The total peak is known across 3,129 recorded states. The 376 synchronized snapshots bracket it at 47.445 and 47.465 s. Neither snapshot is the peak. The signed steel maximum bounds the RC force from below. The 16 lower-node maxima of eight RC elements bound it from above. The link shear is zero at this cut.',small=True)
table('Quantity at the total peak|Lower|Upper',[
 ['Steel shear, kN','15,367.31','16,933.27'],
 ['Steel fraction','47.20%','52.01%'],
 ['RC shear, kN','15,625.27','17,191.23'],
 ['Net RC stress, MPa','5.772','6.350'],
 ['Ratio to RC-only ceiling','1.388','1.527']
],[3.1,1.7,1.7],(1,2),10.5,35)
para('Use opposite ends of the steel and RC ranges for equilibrium. Even the lower RC stress exceeds 0.62√45 = 4.159 MPa on 564 × 4,800 mm². This is an RC reference applied to net forces. It does not establish the resistance of the composite system. The legacy 2.691 bar comparison cannot specify required reinforcement.',small=True)
cite([('NBC Annex A §5.2',nbc+'#page=100'),('Source force bounds',evidence.replace('/tree/','/blob/')+'M5Peak.json'),('Project implementation',repo+'blob/eab722a3/components/nonlinear_time_history/aci_wall_shear.py')])
pg('Which trial should proceed?')
para('Retain the 55 mm trial at storey 2. The table reuses forces from the P36 history, so it measures sensitivity to resistance. A new analysis is required to determine how stiffness and mass change the demand.')
rows1=[]
for r in tbl('M5GaugeChecks'):
 if r['plate_fy_MPa']=='345' or r['t_mm'] in ('40','55'):
  rows1.append([r['t_mm'],r['plate_fy_MPa'],*[format(float(r[k]),'.4f') for k in ('whole','plate_shear','interaction_sample','interaction_upper')]])
table('t, mm|fy, MPa|Whole pier|Steel shear|N–M–V sample|N–M–V upper',rows1,[.68,.8,1.04,1.03,1.48,1.47],(0,1,2,3,4,5),10.5,40)
para('345 MPa is the model input. The 335 MPa comparison tests lower plate yield strength. Obtain the grade and thickness certificate. A 40 mm plate has little margin at 345 MPa and exceeds the interaction reference at 335 MPa under these forces.',small=True)
sub('What the other records show')
para('Among 11,625 cuts across 31 P36 windows, 9,375 in 25 windows retain the three in-plane plate channels. Six Loma Prieta XY windows lack the axial and moment histories. Do not assign zero demand to missing channels.')
para('With Preview50 gauges at 345 MPa, all 375 evaluable second-storey bounds stay at or below 0.9768. At storey 1, 51 bounds exceed unity. The largest is 1.2053 in M0 Gorkha XY at X6_Z0-2.5_X6-8. Absolute maxima can occur at different times. These 51 locations need synchronized forces before changing the base plate.',small=True)
sub('Conditions for changing the queue')
para('Check updated M5 Gorkha XY with matched gravity, damping, geometry and input motions. Recover steel, RC and link forces at the same step, verify interface transfer, local buckling, boundary members and connections, and repeat the interaction check across the other layouts. Keep the live P36 series intact until the comparison is complete.',small=True)
para('For qualifying encased plate systems, use AISC 341 H6 as supplementary guidance. Confirm system applicability with the responsible structural engineer. The shared-node idealization cannot verify anchorage or slip.',small=True)
cite([('AISC 341-22 H6','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179'),('Wang et al. (2024)','https://doi.org/10.3390/buildings14071972'),('Trial tables',report.replace('/tree/','/blob/')+'M5GaugeChecks.csv')])
doc.save('Reports/Preview50_M0_M5_Review_29.docx')
