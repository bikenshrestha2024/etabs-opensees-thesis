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
doc.core_properties.title='Depth650 • Member checks by method and Taper17'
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
 if s!='Which checks exceed their limits?':p.paragraph_format.page_break_before=True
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
for loc,left,right in [(sec.header,'DAMPED OUTRIGGER STUDY     /     DEPTH650','RESEARCH REVIEW     •     28 DEC 2026'),(sec.footer,'OpenSees   /   ULS quick checks     •     17 P36 windows','M0–M6     /     ')]:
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


nbc='https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'
peer='https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf'
data='https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_TAPER20/'
app='https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html'
pg('Which checks exceed their limits?')
para('The original P36 models have no exceedance in the direct checks below. Several nonlinear comparisons still warrant investigation. Member sizes remain provisional.','M0–M6 decision.')
table('P36 method|Largest ratio|Governing location and scope',[
['Gravity','0.465742','M2, column 20 on floor 1. Combined axial load and bending.'],
['ESM, ULS','0.999757','M2, beam 458 START on floor 22. Flexure and torsion comparison.'],
['ESM, SLS','0.999162','M4, beam 795 END on floor 6. Member force sensitivity.'],
['MRSM, ULS','0.960112','M5, coupling beam X12_Z14.5_gap14-16 on floor 4. Diagonal steel.'],
['MRSM, SLS','0.948650','M1, beam 886 END on floor 3. Member force sensitivity.'],
['Frame alone','0.993493','M6, beam 623 START on floor 8. P–Δ case at 25% force.'],
['NLTHA screen','0.916129','M5 Loma Prieta XY. This wall check assumes the plate can take the shear. Composite action remains open.'],
['NLTHA yield','17.313021','M1 Loma Prieta XY, beam 403 on floor 13. Ratio to first yield strain. Assess cyclic deformation.']
],[1.46,1.13,3.91],(1,),10.5,55)
sub('How to read Studio tab 12')
para('Choose the method, state, layout and member. Only an exceedance of the selected screen appears as a failed screen. A reference ratio above one opens a review. An absent component or missing recorder supplies no verdict.')
para('The earlier display sorted the largest values first. The 16-window image contained 304 checks within their screens, 84 within reference, 132 above reference, six missing and 16 absent. The new view covers 17 windows, searches entire beams and retains the original receiver segments.')
para('ULS ESM is a cross-check for this 99.6 m tower. SLS force comparisons do not establish serviceability. The spectrum checks use scaled force envelopes. No velocity-dependent FVD rating is assigned from static demands.',small=True)
cite([('NBC 105:2025 §§3.2 and 7',nbc),('P36 data and replay',data+'Elastic20')])

pg('Why the beam reading was 6.99')
para('M6, Loma Prieta XY, 4.355–9.855 s. Beam 287 is 1,100 mm wide and 1,150 mm deep at storey 13. It has four segments. The two dampers meet at node 3938 at the middle of a 6 m span.')
table('Location|Strain|Strain / yield|Peak stress',[
['100397 J, bottom bar','1.9235%','6.99274','577.92 MPa'],
['100395 I, top bar at support','2.5091%','9.12163','610.86 MPa'],
['FVD apex, adjacent ends','≤0.0462%','≤0.16781','See Beam 287']
],[2.66,1.15,1.32,1.37],(1,2,3))
para('The model gives a first-yield strain of 550 / 199,947.96 = 0.00275072. The reported 0.01923503 / 0.00275072 reproduces 6.99274. Stress reached about 1.051 times fy at that bar. Stress and strain are independent envelopes and can peak at different times.')
para('The original receiver view sampled adjacent segments. Its maximum occurred at the far end of one segment, 1.5 m from the device connection. The largest strain on the full beam occurred at the support. The apex itself remained below first yield.')
sub('Extent of yielding')
para('Across all 3,300 beam segments in M6 XY, 1,322 reached yield in 615 of 750 beams. Beam 538 on floor 17 controlled at 12.016 times yield. M6 YX reached 9.058 times yield in beam 544. Across all 17 windows, M1 beam 403 reached 4.7623% strain. This is substantial inelastic demand.')
para('Check bar buckling and fracture, confinement, cumulative cyclic response, hinge rotation, gravity support and sensitivity to the beam axial restraint before accepting the response. The measured strains cannot be compared with a tensile coupon elongation as a substitute for these checks.')
para('NBC §9.3.3.2 directs the member evaluation to material deformation limits. PEER §6.8 and Appendix E distinguish those demands from force checks such as shear and transfer actions. The PEER guidance is supplementary.',small=True)
cite([('NBC §9.3.3',nbc+'#page=71'),('PEER TBI 2017',peer+'#page=97'),('Recorder audit',data+'Trace20')])

pg('M5 wall shear requires review')
para('Loma Prieta XY, floor 2, pier Y12_Z4-8_X6-12. The recorded total shear peaks at 7.6625 s of the original motion. The P36 plate has only shear output for this window.')
table('Quantity|Result|Interpretation',[
['Effective RC area','2.88 m²','600 mm × 0.8 × 6,000 mm.'],
['Total shear','28,358 kN','Peak magnitude from the full wall cut.'],
['RC stress ratio','2.36750','9.84663 / 4.15909 MPa. Total demand applied to the gross RC comparison.'],
['RC bar area ratio','2.32765','1,462.51 / 628.32 mm². Extrapolated past the RC stress ceiling.'],
['Nearest paired sample','7.655 s','Total −28,255.53 kN and plate −12,866.71 kN at the same recorded instant.'],
['Sample difference','1.28474','15,388.82 kN / 11,978.17 kN gross RC reference.']
],[1.94,1.09,3.47],(1,),10.5,52)
para('For a factored RC design demand above the maximum stress, NBC Annex A §5.2 requires section redesign. Adding the extrapolated steel area alone cannot address that condition. The quick window uses composite forces and an RC reference. Its force split needs verification.')
para('The nearest sample is 0.0075 s before the peak. Its difference still exceeds the reference. Verify matching local axes, plate and concrete force recovery, interface transfer, restraint against buckling and boundary forces. Independently peaked envelopes cannot supply a simultaneous interaction check.')
para('M6 has sampled plate interaction ratios of 1.902 XY and 1.667 YX. Both remain open. AISC 341 H6 describes an encased composite plate system with specific detailing and stability requirements. The model has yet to demonstrate that scope.')
para('Repeat Loma Prieta XY for M0–M5 at the end with complete plate output. M0 Loma Prieta YX and Gorkha YX also require a repeat for six components. Available in-plane data and missing components are identified separately.',small=True)
cite([('NBC Annex A §5.2',nbc+'#page=100'),('AISC 341-22 H6',aisc+'#page=180'),('PEER Table E-1',peer+'#page=144')])

pg('Taper17 M0 and two wall-end beams')
para('The candidate uses Fe550, 55/55/45/45 mm plates at floors 1–4 and 36 mm above. Storeys 13 and 25 are 3.8 m, the others 4.0 m. The separate M0 calculation balances 353,915.87 kN gravity against reactions. Seismic weight is 318,665.78 kN.')
table('M0 ULS|X|Y',[
['Rayleigh / adopted period, s','1.9041 / 1.9041','2.3424 / 1.9931'],
['Mass in 96 modes','95.2961%','93.1326%'],
['Scaled base shear, kN','29,886','28,550'],
['Peak drift / floor','0.5485% / 9','0.682% / 15'],
['Peak ESM stability coefficient','0.01799','0.02956']
],[3.06,1.72,1.72],(1,2))
para('The loaded spectrum uses 96 modes. The separate first-order combinations use 48 and residual inertia. The ULS first-order beam and column ratios peak at 0.8550 and 0.5306. The two flags below came from the ESM comparison. M1’s 48-mode mass reached 93.9078% and 90.1544%. M1 ULS MRSM reached 0.5482% at floor 9 in X and 0.6553% at floor 17 in Y. Scaled forces were 30,923 and 28,567 kN. Further checks remain open.',small=True)
sub('Local checks at floor 20')
table('Bars per face|Mid links|End flexure|Local link use|Flags',[
['3Ø40 existing','300 mm','1.000354','0.957068','2'],
['5Ø32','300 mm','0.943615','0.995242','0'],
['4Ø40','300 mm','0.789202','1.126925','2'],
['5Ø32','250 mm','0.943615','0.829368','0'],
['4Ø36','250 mm','0.937059','0.833292','0'],
['4Ø40','250 mm','0.789202','0.939104','0']
],[1.58,1.15,1.4,1.42,.95],(1,2,3,4))
para('Carry 4Ø36 per face with six-leg Ø12 middle links at 250 mm into the next local check. It matches the existing middle bar diameter and leaves a nominal 98 mm clear gap. Keep 4Ø40 with the tighter links as an alternative. Check continuity, grade and ductility certification, actual clearances and anchorage at both wall nodes.')
para('Only beam 298 END and 306 START changed. The building-wide link maximum remains 0.999173. Minimum column-to-beam ratio is 1.802 at nonroof column joints. Neither wall connection is covered by that ratio.',small=True)
cite([('NBC §§5 and 7',nbc),('Trial checks',data+'Study20'),('Nepal bar sizes','https://premiersteel.com.np/images/setting/file/67a1093bc61d221f2a17dd0aa5999c63.pdf#page=3')])

pg('Damper participation and axial restraint')
para('For each device, the replay follows the measured motion, including variable accepted steps. At Cd 5,200 and α = 0.4, the largest recovered force discrepancy across 160 histories was under 0.00001 kN. The input-work fractions below apply to the studied interval only.')
table('Layout|Devices|Work share XY / YX|Peak force XY / YX',[
['M2','20','5.00% / 5.99%','1,884 / 1,844 kN'],
['M4','20','3.70% / 4.53%','1,809 / 1,612 kN'],
['M6','40','6.27% / 7.74%','1,897 / 1,741 kN']
],[1.03,1,2.24,2.23],(1,2,3))
sub('Keep the baseline while testing a split')
para('The study varied Cd in 4,091 schedules at fixed total coefficient per layout. The conservative choice limits the change per leg to 10% and ranks the smaller of the two work gains. Both one-level cases prefer uniform Cd. M6 favors moving some coefficient toward floor 13.')
table('Cd on 13 / 25|Gain XY / YX|Peak leg|Vertical pair',[
['5,200 / 5,200','Baseline','1,897 kN','530 kN'],
['5,700 / 4,700','1.69% / 1.59%','1,927 kN','556 kN'],
['6,300 / 4,100','2.95% / 2.54%','2,098 kN','594 kN']
],[1.69,1.9,1.41,1.5],(1,2,3))
para('The 3,000 kN and 125 mm ratings are study assumptions. The peak values above exclude separate sizing margins. At fixed motion the larger split increases demand on the receiving beam. Re-solve the coupled building before relying on any drift, displacement or force reduction.')
sub('What remains open')
para('The matched M6 full-building trial varies only the beam axial multiplier from 0.00001 to 1.0. It uses the same P36 model, motions, 0.0025 s nominal step and 10⁻⁷ m tolerance. XY and YX are short Loma Prieta windows. The 1.0 response is pending. No Taper17 nonlinear results are inferred.')
para('Hold adoption and full Northridge until the required checks are resolved. The separate elastic and nonlinear studies cannot be pooled as a single design.',small=True)
cite([('OpenSees damper model',app),('Replays',data+'FVD20'),('Axial inputs',data+'Axial')])
doc.save('v20/Depth650_M0-M6_ESM_MRSM_NLTHA_Taper17_FVD_2026-12-28.docx')
