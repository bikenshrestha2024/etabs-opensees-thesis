"""Plot computed bar centrelines directly from the R1168 evidence in local coordinates."""
from pathlib import Path
import csv
from html import escape

def schematic(root, target):
    src=root/"REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37"
    with (src/"RobustFit_Bars.csv").open(encoding="utf-8-sig")as fd:
        data=[r for r in csv.DictReader(fd)if r['beam']=='287']
    assert len(data)==70
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="1310" height="755" viewBox="0 0 1310 755">','<rect width="1310" height="755" fill="white"/>']
    ink='#143344'
    def label(x,y,text,size=18,colour=ink,bold=False):
        a.append(f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-weight="{700 if bold else 400}" fill="{colour}" font-size="{size}">{escape(text)}</text>')
    label(46,42,'REVIEW 37     /     STOREY 13     /     R1168     /     HELD FOR DETAILING',16,'#086962',True)
    label(46,87,'Beam 287     ·     Local sections from wall to exterior column',32,ink,True)
    label(46,121,'All three sections are 1,168 mm square. Main bar centres are 76 mm from the top and bottom faces.',20)
    s=355/1168
    for x,zone,name,desc in [(60,'WALL','Wall end     /     Node 1308','9 top and 9 bottom'),(480,'MIDDLE','Middle     /     Apex 3938','7 top and 13 bottom'),(900,'EXTERIOR','Exterior     /     Node 1307','7 top and 7 bottom')]:
        label(x,174,name,21,ink,True)
        label(x,201,desc+'   ·   Ø40',18)
        y=223
        a.append(f'<rect x="{x}" y="{y}" width="355" height="355" fill="#f2f6f8" stroke="#557785" stroke-width="2"/>')
        for r in data:
            if r['zone']!=zone:continue
            u=x+(584+float(r['u_mm']))*s
            z=y+float(r['depth_from_top_mm'])*s
            d=int(r['dia'])*s/2
            colour='#016861' if r['shared_all']=='1'else '#5552ab'
            a.append(f'<circle cx="{u:.3f}" cy="{z:.3f}" r="{d:.3f}" fill="{colour}"/>')
            if zone=='WALL' and r['X_plate_if_extended']=='1':
                a.append(f'<circle cx="{u:.3f}" cy="{z:.3f}" r="{d+3:.3f}" fill="none" stroke="#b64319" stroke-width="2.5"/>')
        label(x+85,407,'3 side bars Ø20 each side',16,'#405966')
    for x,c,t in [(63,'#016861','Shared bar position'),(394,'#5552ab','Additional bar'),(690,'#b64319','X plate clash if extended straight from the wall end')]:
        a.append(f'<circle cx="{x}" cy="622" r="6" fill="{c}"/>')
        label(x+17,628,t)
    label(60,674,'At the wall, 13 of 24 straight extensions hit the X plate. The two centreline bars also intersect the Y plate.',19,ink,True)
    label(60,707,'The circles show longitudinal steel only. Collector connections, link bends, bar terminations and anchorage remain open.',18)
    label(60,734,'Source     RobustFit_Bars.csv     /     local u increases to the right     /     coordinate drawing for review only',15,'#405966')
    target.write_text('\n'.join(a+['</svg>'])+'\n',encoding='utf8')

if __name__=="__main__":
    here=Path(__file__).resolve().parent
    schematic(here.parents[2],here/'Beam287.svg')
