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
 with (root/f).open(encoding='utf-8-sig') as r:return list(csv.DictReader(r))
g=read('Build/Weights.csv')
u=read('Build/Periods.csv')
v=read('Build/Spectrum.csv')
assert len(g)==7 and len(u)==28 and len(v)==84 and all(r['status']=='DONE' for r in read('Build/Jobs.csv'))
title('Uniform frame trial for damped outriggers',False)
para('M0–M6  •  U700  •  Research comparison  •  27 December 2026')
para('Keep the earthquake analyses on hold. All seven linear runs completed, but the common frame fails the member checks. The brace connections and encased wall still lack a verified load path. No peak window or full earthquake record was run on these sections.')
h('What changed in the building')
para('Every layout uses 750 ordinary beams of 700 × 1,000 mm and 450 square columns of 1,200 mm. The M45 core retains 100 coupling beams of 600 × 1,500 mm and the original openings. The slabs use 140 mm ShellDKGQ panels with rigid diaphragms. The circular braces are 406.4 × 20 mm without ribs. M0 has no diagonals. M2 has 20 damper legs and no steel braces.')
h('Loads and adopted ULS periods')
rr=[['Layout','D + L, kN','Active W, kN','X, s','Y, s','X shear, kN']]
for r in g:
 m=r['layout']
 axes={a['axis']:a for a in u if a['state']=='ULS' and a['layout']==m}
 rr.append([m,f"{float(r['full_D_L_kN']):,.1f}",f"{float(r['active_Table5_kN']):,.1f}",*[f"{float(axes[a]['used_s']):.3f}" for a in 'XY'],f"{float(axes['X']['ESM_kN']):,.1f}"])
table(rr,[.72,1.32,1.42,.8,.8,1.44],(1,2,3,4,5))
para('The X shear is an equivalent static comparison. This 95 m tower does not qualify for that ULS design route on the supplied inputs. Use the dynamic results for the applicable design comparisons.')
para('Using 600 mm at each column end gives 3,750 m of clear beam per layout. The wall-end offsets stay unchanged. The frame adds 18,471.1 kN to dead load relative to the 550 mm study. Proposed receivers and extra connection steel are excluded.')
p=para('The period and eligibility rules follow ')
link(p,'NBC 105:2025 §§3.2.1 and 5.1–5.2',nbc+'51')
p.add_run('. The workbook identifies each direction, limit state and assigned mass.')
title('Load transfer and dynamic response')
h('Keep the load bases separate')
para('The full gravity check uses D + L. The capacity mechanism uses D + 0.5L. The active seismic weight starts from D + 0.3L and excludes 1,898.48 kN at restrained nodes. All 25 storeys carry 1,920 kN each of ordinary live load. Confirm level 25 occupancy before treating any area as a roof with zero seismic live load.')
para('The five load paths balance on 32 physical supports in every layout. The maximum absolute full gravity residual is 1.05 × 10⁻⁹ kN. Null-line nodes do not supply artificial support reactions. A separate stability sensitivity uses 1.2D + 0.5L with ±1.5E.')
h('Why the Y periods agree')
para('The ULS Rayleigh results span 2.155–2.328 s in Y. The common 1.922 s ceiling governs every layout. In X the ceiling is 1.981 s and the shorter Rayleigh value governs each case. The effective areas used were 2.073175 m² and 2.203080 m² in X and Y respectively.')
h('Maximum drift over the seven layouts')
rows=[['State','ESM with P–Δ','MRSM','Limit','Governing MRSM']]
for st in ['ULS','SLS']:
 dr=max([r for r in u if r['state']==st],key=lambda r:float(r['drift_pct']))
 sp=max([r for r in v if r['state']==st],key=lambda r:float(r['peak_drift_pct']))
 rows.append([st,f"{float(dr['drift_pct']):.3f}%",f"{float(sp['peak_drift_pct']):.3f}%",dr['limit_pct']+'%',sp['layout']+'  '+sp['case']])
table(rows,[.7,1.55,1.,.85,2.4],(1,2,3))
para('Forty modes captured at least 90.46% of the horizontal mass in each direction. All 3,360 signed modal rows were recombined independently. The largest support-to-inertia CQC difference was 0.0000013742% in M5 SLS Y with negative eccentricity. The support correction uses axial load from the preloaded gravity state.')
para('Member design uses the 343 saved first-order action files. P–Δ drift and gravity-tangent spectrum results are separate checks. The models reserve the FVD locations without crediting a dynamic damper response. No device qualification follows from these drift values.')
title('Frame design and reinforcement')
para('The frame check shares one cage schedule across layouts. It includes the isolated 25% frame check, 1.05 moment and shear factors and the project’s uncapped adjacent-member sensitivity. Applying the steel amplification rule to these hybrid members remains a design assumption.')
table([['Trial','Beam zones over','Columns over','Peak, MPa'],['0.517 residual','24','10','4.245'],['0.30 residual','132','10','4.588'],['0.30, revised bars','116','10','4.588'],['Capped, 0.517','0','6','3.591']],[2.05,1.65,1.55,1.25],(1,2,3))
para('Residual means the compression retained by the buckled brace in the trial. Lower residual compression increases the force imbalance at the beam. The value 0.30 is an assumed sensitivity and has no measured calibration here.')
h('Where an increase in steel cannot work')
para('The revised 0.30 case leaves 116 of 1,786 zones over the project shear screen on 48 beams. In 60 zones the required effective depth exceeds the entire beam depth. Beam 523 reaches 4.588 MPa against 4.0 MPa. The check uses IS 456:2000 §§40–41 and Table 20, including equivalent shear from torsion.')
p=para('M1 storey 12, column 230 needs at least 4.546% Fe500 steel even before cover and full biaxial interaction. The optimistic lower bound is 22,414.6 + 2 × 3,636.9 / 1.2 = 28,476.1 kN. A 4% cage supplies 25,056 kN at 0.87fy. ')
link(p,'NBC 105:2025 Annex A §4.2.2(c)',nbc+'88')
p.add_run(' caps column steel at 4%. Wall boundary guidance is separate.')
h('Two larger sections using unchanged forces')
para('At 1,300 mm square columns, 800 × 1,000 and 700 × 1,150 mm beams clear the frame screen. The first overlaps a side girder by 25 mm. The second overlaps the crosshead by 100 mm. With the same collar projections, end clearance falls short by 41.1 and 92.2 mm respectively. Neither is a released size.')
para('The trial schedules include all zones and columns. Where both axes pass through a joint, a vertical offset of up to 128 mm may be needed. Recheck effective depth, anchorage and confinement before scheduling bars for placement.')
title('Connections and release criteria')
h('Brace ends and shared damper joints')
para('The proposed Ø260 pin and three eyes leave 9.75 mm at each end under the U700 envelope check. Only 433 mm of free tube remains at column joints. A simplified closed steel crosshead equilibrates the applied load. The global model still uses the original work points. Its response does not include these end blocks, local slip or connection weight.')
para('M1 governs at 5,672 kN brace tension and 5,833 kN compression. Node 1234 sees 7,398 kN under a signed static combination. The 7,282 kN apex value is a modal envelope bound. Resolve diaphragms, weld development, positive anchorage and concurrent FVD forces at shared M4 and M6 joints.')
h('Steel plate and coupling beam jambs')
p=para('The 600 mm wall comprises two 282 mm concrete leaves and a central 36 mm vertical plate. The concrete stiffness excludes displaced material. ')
link(p,'AISC 341-22 §§H6.1–H6.6', 'https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178')
p.add_run(' permits two-sided encasement with appropriate boundary members. Check plate buckling, continuous edge transfer and anchorage separately. The dense grid’s collective index reaches 0.799, yet the elastic peak shank index reaches 3.879 in the upper steel sensitivity. The latter needs a verified panel demand and connector law.')
para('Four M5 level 4 coupling beams exceed the trial diagonal steel area by up to 0.51%. Changing the angle to 16.70° leaves only 0.202 mm of spare cover. All 200 tested tie paths remain obstructed. The common boundary trigger applies at 76 seats on gross area and 80 on net area. Preserve the openings and redesign the crossing detail.')
h('Evidence and next decision')
p=para('')
link(p,'Wang, Wang and Lu (2018), Table 1 and Fig. 2','https://doi.org/10.1016/j.engstruct.2018.01.050')
p.add_run(' and ')
link(p,'Ji et al. (2023), Figs. 2, 11 and 16','https://doi.org/10.1061/JSENDH.STENG-11803')
p.add_run(' document embedded plates and connector arrangements in thinner test specimens. They do not validate this 36 mm connection.')
para('Rebuild the selected geometry, mass, stiffness and device connections together. Repeat the member and clearance checks. Only after acceptance should all eight bidirectional peak tests precede a full Northridge run.')
d.save(root/'Trial700.docx')
