"""Build the offline review from the same schedules and linked sources."""
from pathlib import Path
import csv,json,re,markdown_it
v=Path(__file__).resolve().parent
root=v.parent
pages={'Study':'README.md','Manuals':'Review/ProductManuals.md','Brace seats':'Ends/ReceiverManuals.md','Studs':'Plate/StudManuals.md','Receivers':'Ends/README.md','Walls':'Plate/README.md','Frame':'Frame/README.md'}
def content(name):
    p=root/name
    def rewrite(m):
        x=m.group(1)
        if x.startswith('http'):return m[0]
        target=(p.parent/x).resolve()
        if not target.is_relative_to(root):return m[0]
        uri=target.relative_to(root).as_posix()
        return '](#p'+str(list(pages.values()).index(uri))+')' if uri in pages.values() else ']('+uri+')'
    md=re.sub(r'\]\(([^)]+)\)',rewrite,p.read_text(encoding='utf8'))
    return markdown_it.MarkdownIt('commonmark').enable('table').render(md).replace('<table>','<div class="scroll"><table>').replace('</table>','</table></div>')
def rows(k):
    with (root/k).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
html="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>4 m storeys | Connection evidence</title><style>
*{box-sizing:border-box}body{font:16px/1.58 system-ui,sans-serif;color:#22394a;margin:0;background:#f3f6f7}header{background:#122f43;color:white}header>div,main,nav div{max-width:1150px;padding:18px 4vw;margin:auto}h1,h2{line-height:1.18;letter-spacing:-.025em}h1{font-size:clamp(24px,3vw,36px)}h2{font-size:23px;margin:28px 0 8px}header small{color:#92ded2;letter-spacing:.16em;font-weight:650}header a{color:#c9f5ec}a{color:#056561;text-underline-offset:4px}nav{background:white;border-bottom:1px solid #ccd9e0;position:sticky;top:0;z-index:1}nav div{display:flex;gap:19px;overflow:auto;white-space:nowrap;padding-block:11px}nav a{font-weight:600;text-decoration:none}nav a[aria-current]{color:#903e12;text-decoration:underline}section,aside{background:white;padding:clamp(14px,3vw,32px);border:1px solid #dce6ea;margin-bottom:18px}section h1,aside h2{margin-top:0}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:9px 12px;vertical-align:top;border-bottom:1px solid #d7e1e7;min-width:92px}th{background:#146865;color:white}tr:nth-child(even){background:#f3f7f8}td:nth-child(1){font-weight:600}.scroll,pre{overflow:auto}code{white-space:pre-wrap;overflow-wrap:anywhere}li{margin-bottom:10px}select{font:inherit;background:#f5fbfb;padding:5px 15px;color:#12515d;border:1px solid #96b9be}#bar{height:20px;display:flex;background:#f4f4f4;margin:10px 0}#bar div{background:#167771}#bar div+div{background:#629ac4}#bar div+div+div{background:#c77930}.legend{display:flex;gap:28px;flex-wrap:wrap}b{font-variant-numeric:tabular-nums}strong{color:#73370d}summary{cursor:pointer;color:#11635c}p{max-width:90ch}
@media print{nav,aside{display:none}section[hidden]{display:block}section{page-break-before:always;padding:0;border:0}.scroll{overflow:visible}td,th{min-width:0;padding:3px;font-size:10px}body{background:white;font-size:11pt}}</style>
<header><div><small>STRUCTURAL RESEARCH &nbsp; / &nbsp; M0 · M1 · M3 · M5</small><h1>Receiver weight and connection checks</h1>4 m floor to floor &nbsp; · &nbsp; M45 &nbsp; · &nbsp; Fe550 &nbsp; · &nbsp; P36 &nbsp; · &nbsp; Research hold<p><a href="Review/ConnectionReview.pdf">PDF report</a> &nbsp; <a href="Review/ConnectionReview.docx">Word</a> &nbsp; <a href="Review/ConnectionReview.xlsx">Excel</a> &nbsp; <a href="Review/SupplierReturn.csv">Supplier schedule</a></p></div></header><nav><div>"""
html+=''.join(f'<a href="#p{i}">{k}</a>'for i,k in enumerate(pages))+'</div></nav><main>'
html+="""<aside><label>Inspect receiver weight &nbsp; <select id="layout"><option>M0</option><option>M1</option><option>M3</option><option selected>M5</option></select></label><h2 id="total"></h2><div id="bar"></div><div class="legend" id="leg"></div><p id="hint"></p><details><summary>Inspect quantities and assumptions</summary><div class="scroll"><table id="parts"></table></div></details></aside>"""
html+=''.join(f'<section id="p{i}" {"hidden" if i else ""}>{content(x)}</section>' for i,x in enumerate(pages.values()))
html+='</main><script>const w='+json.dumps(rows('Ends/WeightAudit.csv'))+',r='+json.dumps(rows('Review/ReceiverLedger.csv'))+';'
html+="""const el=x=>document.getElementById(x),fmt=x=>Number(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
function show(){const m=el('layout').value,a=w.find(x=>x.layout===m),sum=+a.gross_receiver_kN;el('total').textContent=fmt(sum)+' kN across '+a.CHS_legs+' brace legs';let d=[a.dimensioned_except_fittings_kN,a.keys_within_heel_allowance_kN,a.unmeasured_hardware_remaining_kN];el('bar').innerHTML=d.map(x=>'<div style="width:'+(sum?x/sum*100:0)+'%"></div>').join('');el('leg').innerHTML=d.map((x,i)=>'<span>'+['Proposed volumes','Keys within heel budget','Unallocated fittings'][i]+'<br><b>'+fmt(x)+' kN</b></span>').join('');el('hint').textContent=sum?fmt(d[2]/sum*100)+'% remains unallocated. No part has a verified assembly mass.':'M0 has no receiver assemblies.';el('parts').innerHTML='<tr><th>Part</th><th>Count</th><th>kN each</th><th>kN total</th><th>Basis</th></tr>'+r.filter(x=>x.layout===m).map(x=>'<tr><td>'+x.component+'</td><td>'+x.count+'</td><td>'+fmt(x.unit_kN)+'</td><td>'+fmt(x.total_kN)+'</td><td>'+x.basis+'</td></tr>').join('')}
function visit(){const id=document.querySelector('section'+(/^#p[0-6]$/.test(location.hash)?location.hash:'#p0')).id;document.querySelectorAll('section').forEach(x=>x.hidden=x.id!==id);document.querySelectorAll('nav a').forEach(x=>x.toggleAttribute('aria-current',x.hash==='#'+id));document.querySelector('aside').hidden=!['p0','p1','p2','p4'].includes(id);window.scrollTo(0,0)}el('layout').onchange=show;window.onhashchange=visit;show();visit()</script></html>"""
(root/'index.html').write_text(html,encoding='utf8')
