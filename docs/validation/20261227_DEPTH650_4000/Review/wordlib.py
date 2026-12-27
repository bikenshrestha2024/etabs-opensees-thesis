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
sec.header.paragraphs[0].add_run('DAMPED OUTRIGGERS      99.6 m                                       DESIGN REVIEW').bold=True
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
