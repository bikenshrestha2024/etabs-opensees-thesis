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
doc.core_properties.title='Depth650 | M5 response spectra and composite wall forces'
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
 if s!='M5 response spectra and composite wall forces':p.paragraph_format.page_break_before=True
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
for loc,left,right in [(sec.header,'DAMPED OUTRIGGER STUDY     /     DEPTH650','RESEARCH REVIEW     29 DEC 2026'),(sec.footer,'OpenSees   /   Preview50 and P36     Research review','M0–M6     /     ')]:
 p=loc.paragraphs[0];p.style="Normal";p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5),WD_TAB_ALIGNMENT.RIGHT);txt(p,left+'\t'+right,9,False,'425865')
 if loc._element.tag.endswith('ftr'):p._p.append(el('fldSimple',instr='PAGE'))


def cite(links):
 p=doc.add_paragraph()
 for j,(s,href) in enumerate(links):
  if j:txt(p,'      ',10)
  link(p,s,href)
