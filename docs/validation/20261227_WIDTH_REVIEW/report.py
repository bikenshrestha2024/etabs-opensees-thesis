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
from page import both, spectrum
a,b=pair=both()

def comparison(keys):
    return [[a['table'][j][0],a['table'][j][1],b['table'][j][1]] for j in keys]
def common(rows):
    table([['Check','750 × 1,000','800 × 1,000']]+rows,[3.38,1.56,1.56],(1,2))

from first import matrix
title('M0 first    /    gravity, static and spectral checks',False)
para('Direct OpenSees   ·   M45 concrete   ·   Fe550   ·   25 storeys   ·   Research hold')
h('Why the earlier frame appeared to pass')
para('The archived 600 × 800 mm frame passed its preliminary MRSM member checks. One M3 pier reached 1.039. In M0, active weight rose from 274,758 to 316,691 kN with U750. The adopted X period fell from 2.039 to 1.844 s. X base shear increased by 27.44% while peak drift fell. Several modelling assumptions changed together.')
h('Common U800 frame with revised reinforcement')
table([['Model','Gravity','ESM','MRSM','Drift %','CB','Upper']]+matrix(),[.61,1.25,1.24,1.24,.72,.74,.70],(1,2,3,4,5,6))
para('Pairs show ULS beam flexure / column axial and biaxial utilization. Each maximum can occur at a different location. M6 rounds from 0.999866. Drift is the ULS MRSM maximum. CB checks the diagonal area at 27.1° on floors 3–5. Upper counts zones with insufficient links when the larger brace reaction acts at both ends.')
para('At 95 m with periods above 0.5 s, MRSM is the linear ULS basis. Static ULS is a comparison. SLS checks remain separate. The three layouts with dampers retain their host mass without device damping.')
h('Sizing decision')
para('Keep the 800 × 1,000 mm beams and 1,300 mm square columns for verification. The support-specific frame screen cleared with the 65 mm bar offset. With 750 mm beams, 56 zones exceeded the shear ceiling. Hold the nonlinear model until the adjacent-member, wall, connection and detailing checks close.')
p=para('');link(p,'NBC 105:2025 §§3.2.1–3.2.2, analysis method applicability',nbc+'38')
title('What the full load path changes')
h('How the forces redistribute')
para('In M0 with U800, the columns carry 63.6% of full gravity. The wall path carries 62.5% of X and 70.0% of Y base shear under centred ULS spectra. In M3 the X brace contribution at level 13 reaches 180.1% while other paths oppose it. These signed spectral shares sum to 100%. They are not simultaneous time histories.')
h('Separate the design assumptions')
para('The common RC check includes 1,786 beam zones, 450 columns, 900 joint directions, 1.4 sway and a project allowance of 1.05. It uses unamplified direct member actions with the assumed lever arms at brace apices. The 36 roof exemptions concern the column-to-beam moment ratio only.')
para('Tighter pitches of 55–80 mm clear the link-area check at all 20 flagged ends. Eight still exceed 4 MPa. They need 917–919 mm effective depth versus 874 mm available. M5 beam 379 reaches 4.103 MPa. The nominal brace mechanism needs verification against expected tension, buckling, connection stiffness and the actual load path.')
para('Pages 3–5 compare a different schedule with the full Annex B multiplier on adjacent earthquake axial force and bending. Its applicability to the hybrid outrigger remains open. At 800 mm, even the four-layout redesign leaves four beam zones and six columns over that check. Removing a factor cannot qualify the connection.')
h('Detailing before nonlinear modelling')
para('The revised coupling angles clear the area check but leave 12 seats short of the planned working gap. The 250 wall terminations still need anchorage. Keep covering concrete, confined core and reinforcement separate. Map bar coordinates, tie spacing, material data and effective confinement before cyclic section testing.')
p=para('');link(p,'NBC Annex A §4.1.3(e), Fig. 4-3, beam shear',nbc+'85')
p=para('');link(p,'NBC Annex A §5.5, coupling beams',nbc+'102')
p=para('');link(p,'NBC Annex B §6.2, adjacent beams and columns',nbc+'117')
title('Amplified frame    /    floor 12 transfer')
para('M0–M6   /   Direct OpenSees   /   27 December 2026   /   Research assessment')
p=para('');p.add_run('Hold both designs. ').bold=True
p.add_run('Reducing beam width removes 4,608 kN per building. With the adopted 1,300 mm square columns, the lighter design still exceeds the retained frame limits. Keep the 800 mm model as the reference for comparisons.')
h('Strength of the common schedule')
common(comparison(range(9)))
para('A cell shows the number above unity, total assessed and peak utilization. The joint row counts flags. Beam zones and columns use envelopes across layouts. The two beam branches overlap. Piers, coupling beams, panels and braces count layout instances.')
h('Where the beam check governs')
for v in pair:
    f=v['f']; e=v['worst']
    para(f"{v['width']} mm width. {len(v['flags'])} flagged zones cover {v['affected']} spans. Floor 12 accounts for {v['floor']['12']} zones. Beam {e['beam']} at floor {e['storey']}, {e['zone'].lower()}, reaches {float(e['tau_MPa']):.3f} MPa against the 4.000 MPa limit. Column {f['critical_column']} governs under {f['critical_case'].replace('_',' ')}.")
para('The first check splits apex force by lever arm. The second applies the larger reaction at both supports. At 750 mm, beam 403 on floor 13 needs 1,000.22 mm of effective depth with the 1.05 reserve and torsion, against 943 mm provided. More hoops alone cannot resolve that limit.')

title('Loads, periods and response')
para('Both series use M45, Fe550, fixed openings, 600 × 1,500 mm explicit coupling beams and a 140 mm ShellDKGQ slab. CHS 406.4 × 20 mm braces have no ribs. M0 has no outriggers. M2 has 20 damper legs and no CHS. Damper host mass remains in the linear models. The devices are inactive.')
h('Ultimate limit state comparison')
rows=[]
for row in spectrum(pair,'ULS'):
    name,w1,x1,y1,vx1,vy1,w2,x2,y2,vx2,vy2=row
    rows.append([name,w1,w2,x1,x2,vx1,vx2])
table([['Model','W750','W800','Tx750','Tx800','Vx750','Vx800']]+rows,[.74,1.05,1.05,.78,.78,1.05,1.05],(1,2,3,4,5,6))
para('W is the active seismic weight in kN. Tx is the adopted X period in seconds. Vx is the static X base shear in kN. Each direction uses the smaller of the Rayleigh value and 1.25 times the empirical period. ESM is a comparison at ULS and permitted at SLS under §3.2.1. Only the static stability comparison flags the ten columns. Peak MRSM interaction is 0.7570 at 750 mm and 0.7670 at 800 mm.')
h('Mass and equilibrium')
para('Every 480 m² level carries 720 kN of finish, 720 kN of partition and 1,044 kN of line wall load. Occupied live load is 1,920 kN per floor on levels 1–24. The accessible roof carries 720 kN. Full D + L includes the roof. Participating mass includes 30% of the occupied live load and zero roof live load. Capacity gravity uses D + 0.5L.')
para('Each layout includes 570.83 kN of net studs. The receiver mass uses heights of 2.910 and 2.455 m above the lower floor. The 36 mm steel plate displaces concrete between two 282 mm leaves. Receiver adjustment affects the force distribution and modal response.')
para(f"The 84 gravity paths reconcile. Across 168 spectrum cases, the maximum CQC difference is {max(v['balance'] for v in pair):.7f}% after recovering reactions using the gravity tangent. The largest spectrum drift is {max(v['drift'] for v in pair):.3f}%. Drift alone does not qualify the members.")
p=para('');link(p,'NBC 105:2025, Seismic Design of Buildings in Nepal, §§5.1–5.2 and Table 5-1',nbc+'1')

title('Connections and the next sizing check')
common(comparison([9,10,11,12,13,14,15]))
para('The receiver results are load-path sensitivities. A narrower beam increases the nominal side gap from 25 to 50 mm. The box still touches the slab soffit. Net-area bearing, six-component contact and boundary continuity need a consistent load path. Sampled jamb geometry does not establish three-dimensional hook and plate clearance.')
para('A vertical plate between concrete leaves is a possible encased arrangement. The connection still needs buckling restraint, boundary attachment and verified transfer through steel anchors. The full-cut and contact cases bound specific assumptions. Neither verifies inelastic cyclic transfer. The 2,000 / 600 = 3.33 local proportion remains for classification with fixed openings.')
h('Frozen-force sensitivities only')
common([['Depth with 1,300 columns, mm',a['d13'],b['d13']],['Depth with 1,350 columns, mm',a['d135'],b['d135']],['Columns with 4.4% allowance',a['alt'],b['alt']],['1,350 mm column sensitivity',a['larger'][0],b['larger'][0]],['1,400 mm column sensitivity',a['larger'][1],b['larger'][1]]])
para('Depth is the first tested 25 mm step with a complete schedule using the larger support reaction. Column alternatives apply to the heavily reinforced subset only. Keep 4% as the design ceiling. Rebuild mass, stiffness, forces, joint geometry and detailing before selecting a section.')
para('The 182 completed stages include gravity, stability, modal and spectrum checks. Member combinations are first order, with separate P–Δ and isolated-frame checks. No peak-window or Northridge history has been run for this pair.')
p=para('');link(p,'NBC 105:2025, Annex A §§4.2.2(c), 5.1 and 5.5',nbc+'88')
p=para('');link(p,'ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings, §H6','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181')
d.core_properties.title='M0–M6 | Uniform beam width and load transfer'
d.core_properties.author='Structural engineering thesis study'
d.save(root/'WidthReview.docx')
