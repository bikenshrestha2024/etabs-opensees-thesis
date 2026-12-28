from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from lxml import etree as E
from copy import deepcopy
import sys,subprocess,json
X='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RR='{http://schemas.openxmlformats.org/package/2006/relationships}'
CT='{http://schemas.openxmlformats.org/package/2006/content-types}'
def xml(z):return E.tostring(z,encoding='utf-8',xml_declaration=True,standalone=True)
def C(i):return chr(65+i)
args=[];title=[]

tabs=json.loads(Path('v20tabs.json').read_bytes())
dest='v20/Depth650_Progress.xlsx'
with ZipFile('v20base.xlsx')as audit,ZipFile(dest,'w',compression=ZIP_DEFLATED,compresslevel=5) as out:
 for path in audit.namelist():
  if not path.startswith("xl/worksheets/sheet") or not path.endswith('.xml'):
   out.writestr(path,audit.read(path));continue
  n=int(path.split("sheet")[-1].split('.')[0]);sn=list(tabs)[n-1];t=tabs[sn];root=E.fromstring(audit.read(path))
  view=root.find('.//'+X+'sheetView')
  if view.find(X+'pane')is None:
   view.insert(0,E.Element(X+'pane',ySplit="5",topLeftCell="A6",activePane="bottomLeft",state="frozen"))
  rows=root.find(X+'sheetData')
  rows[2].set('ht','55')
  for m in root.find(X+'mergeCells'):
   start,stop=m.get('ref').split(':')
   for j in range(ord(start[0])+1,ord(stop[0])+1):
    sc=root.find(".//"+X+"c[@r='"+chr(j)+start[1:]+"']")
    if sc is not None:
     for el in list(sc):sc.remove(el)
     sc.attrib.pop('t',None)
  if sn not in ('Decision','Basis','Recalculate'):
   af=E.Element(X+'autoFilter',ref='B5:'+C(len(t['heads']))+str(5+len(t['rows'])));root.insert(root.index(root.find(X+'mergeCells')),af)
  out.writestr(path,xml(root))

for i,(sn,t)in enumerate(tabs.items()):
 args.extend(['--print-output' if i<3 else '--print-support',sn])
 title+=['--title',sn+'!B2:'+C(min(len(t['heads']),11))+'2','--gutter',sn+'!A']
tools=Path(sys.argv[1])/'container_tools'
for fn,argsx in [('set_default_font',['--middle']+args),('check_formulas',[]),('check_worksheet_order',[]),('check_style',['--middle']+title+args)]:
 cmd=[sys.executable]
 if fn=='set_default_font' and sys.platform=='win32':
  cmd+=['-c',"import os,sys,runpy;sys.argv=sys.argv[1:];sys.path.insert(0,os.path.dirname(sys.argv[0]));os.fchmod=lambda fd,mode:None;runpy.run_path(sys.argv[0],run_name='__main__')"]
 subprocess.run(cmd+[str(tools/(fn+'.py')),dest]+argsx,check=True,stdout=subprocess.PIPE)
 print(fn,'verified')
