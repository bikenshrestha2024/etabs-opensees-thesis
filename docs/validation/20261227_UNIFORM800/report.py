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
para('M0–M6  •  U800  •  Research comparison  •  27 December 2026')
para('Keep the earthquake analyses on hold. All seven linear runs completed, but the revised frame clears strength only under specific bar assumptions. Joint congestion, brace receivers and wall transfer still prevent release. No peak window or full earthquake record was run on these sections.')
h('What changed in the building')
para('Every layout uses 750 ordinary beams of 800 × 1,000 mm and 450 square columns of 1,300 mm. The M45 core retains 100 coupling beams of 600 × 1,500 mm and the original openings. The slabs use 140 mm ShellDKGQ panels with rigid diaphragms. The circular braces are 406.4 × 20 mm without ribs. M0 has no diagonals. M2 has 20 damper legs and no steel braces.')
h('Loads and adopted ULS periods')
rr=[['Layout','D + L, kN','Active W, kN','X, s','Y, s','X shear, kN']]
for r in g:
 m=r['layout']
 axes={a['axis']:a for a in u if a['state']=='ULS' and a['layout']==m}
 rr.append([m,f"{float(r['full_D_L_kN']):,.1f}",f"{float(r['active_Table5_kN']):,.1f}",*[f"{float(axes[a]['used_s']):.3f}" for a in 'XY'],f"{float(axes['X']['ESM_kN']):,.1f}"])
table(rr,[.72,1.32,1.42,.8,.8,1.44],(1,2,3,4,5))
para('The X shear is an equivalent static comparison. This 95 m tower does not qualify for that ULS design route on the supplied inputs. Use the dynamic results for the applicable design comparisons.')
para('Using 650 mm at each column end gives 3,687.5 m of clear beam per layout. The wall-end offsets stay unchanged. The frame adds 18,806.9 kN to dead load relative to U700. Proposed receivers and extra connection steel are excluded.')
p=para('The period and eligibility rules follow ')
link(p,'NBC 105:2025 §§3.2.1 and 5.1–5.2',nbc+'51')
p.add_run('. The workbook identifies each direction, limit state and assigned mass.')
title('Load transfer and dynamic response')
h('Keep the load bases separate')
para('The full gravity check uses D + L. The capacity mechanism uses D + 0.5L. The active seismic weight starts from D + 0.3L and excludes 2,112.16 kN at restrained nodes. All 25 storeys carry 1,920 kN each of ordinary live load. Confirm level 25 occupancy before treating any area as a roof with zero seismic live load.')
para('The five load paths balance on 32 physical supports in every layout. The maximum absolute full gravity residual is 9.90 × 10⁻¹⁰ kN. Null-line nodes do not supply artificial support reactions. A separate stability sensitivity uses 1.2D + 0.5L with ±1.5E.')
h('Why the Y periods agree')
para('The ULS Rayleigh results span 2.115–2.272 s in Y. The common 1.922 s ceiling governs every layout. In X the ceiling is 1.981 s and the shorter Rayleigh value governs each case. The effective areas used were 2.073175 m² and 2.203080 m² in X and Y respectively.')
h('Maximum drift over the seven layouts')
rows=[['State','ESM with P–Δ','MRSM','Limit','Governing MRSM']]
for st in ['ULS','SLS']:
 dr=max([r for r in u if r['state']==st],key=lambda r:float(r['drift_pct']))
 sp=max([r for r in v if r['state']==st],key=lambda r:float(r['peak_drift_pct']))
 rows.append([st,f"{float(dr['drift_pct']):.3f}%",f"{float(sp['peak_drift_pct']):.3f}%",dr['limit_pct']+'%',sp['layout']+'  '+sp['case']])
table(rows,[.7,1.55,1.,.85,2.4],(1,2,3))
para('Forty modes captured at least 90.49% of the horizontal mass in each direction. All 3,360 signed modal rows were recombined independently. The largest support-to-inertia CQC difference was 0.000001116% in M5 SLS Y with negative eccentricity. The support correction uses axial load from the preloaded gravity state.')
para('Member design uses the 343 saved first-order action files. P–Δ drift and gravity-tangent spectrum results are separate checks. The models reserve the FVD locations without crediting a dynamic damper response. No device qualification follows from these drift values.')
title('Frame strength and constructibility')
para('The seven layouts share 750 ordinary spans, 1,786 design zones, 450 columns and 900 joint directions. The comparison includes a separate 25% frame case. The uncapped check uses 2.75 on adjacent actions, a 1.05 beam margin and a trial residual brace fraction of 0.30. These assumptions need system-specific review.')
h('Common schedules under the same actions')
table([['Schedule','Beam flags','Column flags','Peak MPa','Peak col.'],
 ['Fe500, first selection','32','10','4.095','1.272'],
 ['Fe500, revised bars','24','10','4.087','1.272'],
 ['Fe500, shift X layers','114','10','4.801','1.272'],
 ['Balanced, shell axis','0','0','3.994','0.987'],['Revised, near face','0','0','3.998','0.987']], [2.2,1.08,1.22,1,1], (1,2,3,4))
para('Fe550 columns with Fe500 beams clear strength at 5.35 m. The 5.05 m wall face reopens 24 shear flags on 12 spans. Revising 48 zones on 16 spans with bars up to Ø40 clears them at fixed actions. Peak beam use is 0.99997. M5 column 1159 governs. Still, 804 of 1,800 bar lanes conflict. All 900 crossings clash if bars continue both ways. Shifting layers reduces effective depth.')
p=para('The column reinforcement limit stays at 4%. Confirm the actual tensile properties of any proposed high-strength grade under ')
link(p,'NBC 105:2025 Annex A §§2.1–2.2',nbc+'81')
p.add_run(' and ')
link(p,'§4.2.2',nbc+'88')
p.add_run('. The grade label alone cannot qualify the steel.')
h('Independent member checks')
para('All 2,450 gravity slab panels meet the strip checks, with peak use 0.99457. The separate net wall sizing peaks at 0.99903 across 1,575 layout-specific piers. It assumes composite behavior. Keep the 80 IS shear exceedances separate from the main calculation. The 700 short pier exceptions remain with the openings fixed.')
para('M1 brace 1232 reaches 5,870 kN compression, giving 0.814 between beam faces or 0.858 at workpoint length. Neither length establishes restraint at the new pin detail. Compared with U700, 160 braces carry more compression.')
title('Connection checks and release decision')
h('Brace receivers and added weight')
para('The 540 mm end assembly, 260 mm pin and side girder axes at ±575 mm restore a 19.23 mm middle margin and 16 mm return margin. The revised steel box reaches 0.938 in the gross check. The two-level receiver option crosses 240 floor positions. The shared FVD fittings, receiver anchorage and wall return remain unresolved.')
para('The one-level steel estimate adds 13,726 kN in M5 before the missing fittings. A full 6 m girder sensitivity raises it to 16,839 kN before trimming overlaps. The building weights on page 1 exclude those options. Update weight, inertia, offsets and stiffness together after choosing a viable path.')
h('Coupling beam and wall detailing')
para('Each lower-storey diagonal has 12 Ø32 and 8 Ø36 bars at 15.5°. The largest required area ratio is 0.9832 at M5. The upper groups use 16 Ø32 bars. All 200 common jamb positions obstruct straight ties. The common boundary trigger identifies 76 seats. The two-row trial fails at all 76. A one-row alternative fits 48 by geometry only.')
para('The 36 mm web sits between two 282 mm concrete leaves. The collective connector check uses the lesser expected steel or concrete shear. The full steel sensitivity gives an elastic local index of 3.716. Capped redistribution requires up to 2.825 mm shank slip across the tested stiffness range. Forty-eight isolated OpenSeesPy checks reproduce equilibrium. They do not establish cyclic capacity, buckling restraint, concrete breakout or weld development.')
p=para('Review the steel boundary members, anchor tension and shear under ')
link(p,'AISC 341-22 §§H6.3–H6.6','https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179')
p.add_run('. The dashboard links the geometry and the numerical evidence for each check.')
h('Earthquakes remain on hold')
para('Recheck the common details and complete load path before the 56 bidirectional peak tests. Only after all pass should full Northridge histories start. No dynamic damper performance or physical qualification is inferred.')
d.save(root/'Trial800.docx')
