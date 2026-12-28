from pathlib import Path
from docx import Document
from docx.shared import Pt,Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
import csv
root=Path(__file__).resolve().parent
d=Document()
sec=d.sections[0]
sec.page_width=Inches(8.5)
sec.page_height=Inches(11)
sec.left_margin=sec.right_margin=sec.bottom_margin=sec.top_margin=Inches(1)
for k,size in [('Normal',12),('Title',18),('Heading 1',15),('Heading 2',13),('Header',10),('Footer',10)]:
 s=d.styles[k]
 s.font.name='Times New Roman'
 s.font.size=Pt(size)
 s.font.color.rgb=RGBColor(0,0,0)
 s.paragraph_format.space_after=Pt(6)
 s.paragraph_format.space_before=Pt(9 if k.startswith('Heading') else 0)
 s.paragraph_format.line_spacing=1.1
 for el in s.element.xpath('./w:rPr/w:rFonts'):
  for a in list(el.attrib):
   if 'theme' in a.lower(): del el.attrib[a]
 for el in s.element.xpath('./w:pPr/w:pBdr/w:bottom'):el.set(qn('w:val'),'nil')
sec.header.paragraphs[0].add_run('DAMPED OUTRIGGERS      M0–M6                                        RESEARCH REVIEW').bold=True
foot=sec.footer.paragraphs[0]
foot.alignment=1
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
def para(t):return d.add_paragraph(t)
def title(t,new=True):
 p=d.add_paragraph(t,style="Title")
 p.paragraph_format.page_break_before=new
 p.paragraph_format.keep_with_next=True
def h(t):d.add_heading(t,level=1)
def link(p,t,url):
 el=OxmlElement('w:hyperlink')
 el.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
 r=p.add_run(t);r.underline=True;r.font.color.rgb=RGBColor.from_string('125479')
 el.append(r._r);p._p.append(el)
def table(rows,widths,nums=()):
 a=d.add_table(rows=len(rows),cols=len(widths))
 a.autofit=False
 for col,W in zip(a.columns,widths):col.width=Inches(W)
 for i,row in enumerate(rows):
  for j,v in enumerate(row):
   cell=a.cell(i,j)
   cell.width=Inches(widths[j])
   fill=OxmlElement("w:shd")
   fill.set(qn('w:fill'),'DBE8F3' if i==0 else ('EFF4F8' if i%2 else 'FFFFFF'))
   cell._tc.get_or_add_tcPr().append(fill)
   p=cell.paragraphs[0];p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3)
   p.paragraph_format.line_spacing=1.02
   if j in nums:p.alignment=2
   r=p.add_run(str(v));r.bold=i==0;r.font.size=Pt(11)
 a.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
nbc='https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page='
def read(f):
 with (root/(f+'.csv')).open(encoding='utf-8-sig') as r:return list(csv.DictReader(r))
w=read('Build/Weights')
assign=read('Build/Assignments')
m=read('Build/Components')
p=read('Build/Periods')
s=read('Build/Spectrum')
frame=read('Frame/Result')[0]
assert len(p)==28 and len(s)==84 and len(assign)==175 and len(w)==len(m)==7
assert all(a['status']=='DONE' for a in read('Build/Jobs'))
def fmt(v):return f'{float(v):,.1f}'
title('Damped outrigger tower    /    U800',False)
para('Adopted research baseline     •     27 December 2026     •     M0–M6')
para('The 95 m tower retains the openings, 800 × 1,000 mm beams and 1,300 mm square columns. The seven layouts share M45 concrete and Fe550 longitudinal design steel. The accessible roof carries 1.5 kN/m². The load checks and frame strength calculations are complete. Receiver anchorage, plate transfer and reinforcement development still prevent a complete design pass.')
h('Decision by component')
table([['Check','Peak use','Interpretation'],
 ['Beams','99.979%','1,786 zones. Beam 1126, start, level 25 controls links.'],
 ['Columns','93.757%','450 column storeys. Maximum steel ratio 3.99447%.'],
 ['Joints','97.140%','900 directions. Roof exemption for hierarchy only.'],
 ['Slab strips','99.914%','2,450 gravity checks. Receiver cutouts excluded.'],
 ['Wall piers','99.989%','1,575 layout-specific sizes assuming composite action.'],
 ['Coupling','98.959%','700 diagonal area checks. Anchorage remains open.'],
 ['CHS braces','85.549%','296 checks at workpoint length. End seats separate.']], [1.26,.93,4.31],(1,))
h('Decision on time histories')
para('Hold all eight bidirectional peak tests and the full Northridge record. The adopted model is a common basis for comparison. Static resistance, modal drift and numerical balance do not demonstrate nonlinear performance or physical damper qualification.')
para('The workbook provides assignments and calculations. The member viewer links the same layout IDs to the exported Studio tags and Revit IFC identifiers. All review files are for thesis use.')
title('01    Gravity and seismic weight')
para('The audit compared 26,451 source object and pattern pairs, then reconciled vertical forces and nodal mass at 11,072 nodes per layout. All 42 unfactored load paths balanced. The maximum absolute support difference was less than 0.000001 kN.')
table([['Load in kN','Each L1–24','Roof','Total','Mass share'],
 ['Wall lines','1,044','1,044','26,100','100%'],['Partition','720','720','18,000','100%'],['Finish','720','720','18,000','100%'],['Occupied live','1,920','0','46,080','30%'],['Roof live','0','720','720','0%']],[1.67,1.28,1,1.25,1.3],(1,2,3,4))
h('Reconstructing the assigned load')
para('Each level has 14 floor objects totalling 480 m². Floor finish and partition each use 1.5 kN/m². The 30 wall lines comprise 18 × 6 m at 7 kN/m and 12 × 6 m at 4 kN/m. These are separate from the structural wall. The source includes all three dead loads on level 25. Confirm wall locations against architectural drawings, especially if partitions already include specific walls.')
para('Live load is 4 kN/m² on levels 1–24. Changing the top level from 4 to 1.5 reduces full gravity by 1,200 kN and horizontal seismic weight by 576 kN. Gravity uses 1.0D + 1.0L for reconciliation, 1.2D + 1.5L for the factored check and D + 0.5L for the capacity calculation. The project omits roof live in the earthquake combinations.')
h('Member weight in kN')
table([['Beams','Columns','Slabs','Coupling','Net wall RC','P36'],
 [fmt(m[0][k+'_kN']) for k in ['Beams','Columns','Slabs','Coupling_beams','Wall_concrete','P36']]],[1.1,1.1,1.04,1.06,1.2,1],(0,1,2,3,4,5))
para('The 3,687.5 m total beam length uses end deductions. The floor uses full 140 mm thickness. The web replaces concrete over 3,230 m² and adds 6,048.41 kN net. Volumes use the adopted source convention. Intersection solids and native ETABS equivalence remain unverified.')
title('02    Seven complete linear rechecks')
para('The 91 stages include gravity, independent pattern paths, initial stability, combinations, Rayleigh periods, ESM drift with P–Delta, modal and spectrum runs. Each layout has 49 design combinations. The unrounded data are in Build/Weights.csv and Build/Periods.csv.')
table([['Layout','Dead, kN','D + L, kN','Active, kN','CHS, kN','Reserve¹']]+[[r['layout'],fmt(r['dead_kN']),fmt(r['full_D_L_kN']),fmt(r['active_Table5_kN']),fmt(z['CHS_kN']),fmt(z['Device_host_reserve_kN'])]for r,z in zip(w,m)],[.74,1.25,1.25,1.25,.97,1.04],(1,2,3,4,5))
para('¹ Reserved host weight in kN remains in damped bays. No CHS stiffness is assigned there. The horizontal ledger omits 2,112.16 kN at 76 source restraints. Other mesh nodes at base elevation retain 219.62 kN. Gravity reactions are taken at the 32 physical supports.')
h('ULS periods and design comparisons')
rays={(r['layout'],r['axis']):r for r in p if r['state']=='ULS'}
rows=[['Layout','X, s','Y, s','X shear¹','Y shear¹','Drift²']]
for r in w:
 name=r['layout']
 a,b=[rays[name,i] for i in 'XY']
 drift=max(float(row['peak_drift_pct']) for row in s if row['layout']==name and row['state']=='ULS')
 rows.append([name,*[f"{float(i['used_s']):.3f}"for i in (a,b)],*[fmt(i['ESM_kN'])for i in(a,b)],f'{drift:.3f}%'])
table(rows,[.84,.88,.88,1.35,1.35,1.2],(1,2,3,4,5))
para('¹ ESM comparison in kN. X uses the layout Rayleigh value. Y uses the 1.25 empirical cap. The 95 m tower is outside ULS ESM eligibility. ² Maximum spectrum drift. M2 controls ULS at 0.694% and SLS at 0.135%.')
para('Corrected signed modal support forces were summed before CQC. Across 84 spectra and 3,360 mode contributions, the worst CQC discrepancy was 0.000001124%. Raw and corrected forces remain side by side.')
title('03    Fe550 reinforcement and anchorage')
para('The common frame schedule envelopes all seven layouts. Of 3,572 beam faces, 3,076 use Ø40 and 496 use Ø36. Only 32 need a second layer. The calculation takes a 5.05 m sway length at 250 transverse wall returns. Beam 403 at level 13 reaches 3.99444 MPa against the 4 MPa limit. Its end has 8Ø36 each face.')
table([['Column cage','Longitudinal steel','Total','Steel ratio']]+[[tag,desc,str(n),f'{100*area/1300**2:.3f}%']for tag,desc,n,area in [('A','20Ø36',20,20*3.14159265359*324),('B','28Ø36',28,28*3.14159265359*324),('C','48Ø36',48,48*3.14159265359*324),('D','44Ø40 + 12Ø36',56,3.14159265359*(44*400+12*324))]],[1.5,2.45,1.05,1.5],(2,3))
para('Cage D requires the individual bar coordinates in Frame/ColumnCoordinates.csv. Keep the 4% column limit. All 1,800 local column faces meet the 25 mm projection target. At 64 perpendicular intersections the gap is below 25 mm. Another 24 wall-corner bands overlap. Verify the 290 differing opposing faces before developing bar ends.')
h('Each coupling diagonal at the 2 m openings')
table([['Levels','Bars per group','Angle','Links, mm'],['1–10','10Ø36','26.565°','Ø12 at 48.125'],['11–17','8Ø36','26.565°','Ø12 at 48.125'],['18–24','6Ø36','29°','Ø10 at 32'],['25','10Ø32','9.5°','Ø10 at 36']],[1.2,1.85,1.35,2.1])
para('M5 governs the in-plane diagonal area check at 10,072.82 mm² required and 10,178.76 mm² provided. The two-row arrangement still has 135° hook conflicts at all 76 confined jambs. Separate opening bars lack 10–32 mm at 200 edges. Merging bars needs revised development and confinement checks.')
para('Confirm the Fe550 mill certificate, elongation and strength ratio. The project uses up to 415 MPa for link shear. A provisional length of 60 bar diameters does not establish Fe550 development. NBC Annex A Table 4.3 ends at Fe500.')
title('04    Load transfer and release criteria')
h('Brace and device receivers')
para('CHS 406.4 × 20 mm braces have no ribs. Using the shorter restraint assumption gives 81.10% peak utilization. Workpoint length raises that to 85.55%. The proposed guided receiver must carry the vertical force, horizontal reaction, eccentricity and possible guide lock-up.')
para('Full capacity transfer plus gravity exceeds the 30 MPa bearing sensitivity at 28 of 128 column stations, reaching 1.135. Adding the full adverse amplified host action reaches 1.896. That extreme may contain overlap. The receiver proposal could add 25,905 kN in M5, including unmeasured allowances. Rebuild with accepted weights, eccentricities and connection stiffness before release.')
h('Centred 36 mm plate')
para('The two 282 mm leaves satisfy the geometric concept of two-sided encasement. The assumed perfect bond does not verify the system. Bare web buckling exceeds the comparison in 75 panels. Check composite stability, boundary framing, all-edge force development and anchor tension and shear.')
para('The collective stud index reaches 0.546 under a full expected-steel sensitivity, yet the local elastic index reaches 3.499. Establish the lesser expected plate or concrete-panel strength, test local slip and check the actual restraint. Keep the 700 local short-pier exceptions and 80 IS shear flags separate from the Annex B assessment.')
h('Sources and scope')
link(para(''), 'NBC 105:2025, §§3.6, 5.1–5.2 and Table 5-1',nbc+'53')
link(para(''), 'NBC 105:2025, Annex A §§2, 4 and 5.5–5.6',nbc+'81')
link(para(''), 'ANSI/AISC 341-22, §§H6.3–H6.6 and Commentary Fig. C-H6.2','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178')
para('See Frame, Ends and Plate for calculation records, references and sensitivity limits. The new schedules have not been installed as calibrated nonlinear fibres. No seismic history, damper qualification, foundation design or construction release is included.')
d.save(root/'Roof800.docx')
