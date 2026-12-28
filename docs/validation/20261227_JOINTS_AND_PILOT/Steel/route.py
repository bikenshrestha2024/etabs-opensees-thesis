"""Common550 P36, schedule 235303. Static connection screens, no FE model changes.

Use python route.py path/to/Connections235303 [path/to/Common550_CHS406x20_P36].
Input files and reference force units are listed in README.md. Only writes CSVs here.
"""
from __future__ import annotations
import csv
import sys
import hashlib
from collections import defaultdict
from pathlib import Path
from itertools import product
from math import sin, acos, hypot, sqrt, pi, isclose

HERE = Path(__file__).resolve().parent
AG = pi*386.4*20
T, C = 1.1*1.25*.345*AG, 1.25*.345*AG
L = hypot(3000, 3800)
CX, SZ = 3000/L, 3800/L
MODELS = tuple('M'+str(n) for n in range(7))


def require(ok, info):
    if not ok:
        raise ValueError(str(info))


def area(length, slot, saddle):
    """AISC 360-22 Table D3.1 case 5. mm². Common U on tube and strips is a trial."""
    radius = 386.4/2
    theta = acos(20/radius)
    xbar = radius*sin(theta)/theta-20
    U = (1+(xbar/length)**3.2)**-10
    return U*(AG-2*slot*20 + 2*saddle*16)


def fillet(leg, length):
    """AISC 360-22 Table J2.5. kN, two longitudinal weld lines."""
    return 2*.75*.6*.490*leg*length/sqrt(2)


def action(left, right):
    """Positive tensile leg actions give downward force at apex. kN."""
    return (left-right)*CX, -(left+right)*SZ


def reactions(H, V, W):
    """Signed forces on left and right supports. W down, V up, H right. kN."""
    return ((V-W)/2+.890*H/6, (V-W)/2-.890*H/6)


def box(H,V,d=1500,b=250,f=70,w=60,q=.60):
    """Paired closed girders. q of live transfer to one box. Full H on one span half."""
    A = b*d-(b-2*w)*(d-2*f)
    S = (b*d**3-(b-2*w)*(d-2*f)**3)/6/d
    ry = sqrt((d*b**3-(d-2*f)*(b-2*w)**3)/12/A)
    W = 77*A*6e-6
    e = (.14+d/2000)
    M = q*(1.5*abs(V) + abs(H)*e/2) + 1.5*W*6/8
    R = q*(abs(V)/2 + abs(H)*e/6) + .75*W
    N = q*abs(H)
    normal = N*1000/A + M*1e6/S
    shear = R*1000/(2*w*(d-2*f))
    Fe = pi**2*200000*(ry/6000)**2
    Fcr = 345*.658**(345/Fe) if 345/Fe <= 2.25 else .877*Fe
    n, m = N/(.9*Fcr*A*.001), M/(.9*345*S*1e-6)
    return dict(pair_kN=2*W,M_abs_kNm=M,V_abs_kN=R,P_abs_kN=N,
                H1_proxy=(n+8*m/9 if n>=.2 else n/2+m),shear_MPa=shear,
                max_normal_MPa=normal,index=hypot(normal,sqrt(3)*shear)/(.9*345),
                fork_imbalance_kNm=(2*q-1)*(.275+.025+b/2000)*hypot(H,V))


def save(name, rows):
    with (HERE/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(src,study=None):
    tokens=[]
    def read(file):
        raw=(src/file).read_bytes()
        tokens.append(dict(file=file,sha256=hashlib.sha256(raw).hexdigest()))
        return list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    ids=read('Plate/Sources.csv')
    require(tuple(i['layout'] for i in ids)==MODELS,'M0-M6')
    for row in ids:
        require(row['archive']=='20261226_235303' and row['cases']=='49','archive')
        if study is not None:
            root=study/row['layout']
            for path,field in [('OpenSees_Complete_Model_Data_V118.json','model'),
                ('09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_235303/Reinforcement_Design.json','schedule')]:
                require(hashlib.sha256((root/path).read_bytes()).hexdigest()==row[field],(path,field))
    receipts=read('Brace/Sources.csv')
    require(len(set((x['layout'],x['case']) for x in receipts))==343,'cases')
    for r in receipts:
        c=ids[MODELS.index(r['layout'])]
        require(r['design_sha256']==c['schedule'] and r['model_sha256']==c['model'],'case identity')
    apices=read('Brace/ApexCages.csv')
    legs=read('Brace/BraceLegs.csv')
    joints=read('Brace/Joints.csv')
    cols=read('Brace/ColumnBounds.csv')
    grids=read('Brace/GridComparison.csv')
    old=next(x for x in grids if x['detail']=='shift336')
    trial=read('Brace/ApexTargets.csv')
    web=next(i for i in read('Plate/PlateWeldAndBoundaries.csv') if i['t_mm']=='36')
    require(isclose(7.452/fillet(19,1),float(web['fillet19_use'])),'plate')
    require(isclose(hypot(*action(T,-C))/float(old['pryout_reference_kN']),float(
        next(x['pryout_index'] for x in trial if x['case']=='T_vs_C' and x['grid']=='shift336'))),'pryout')
    checks=[]
    def add(item,D,R,unit,note):
        checks.append(dict(item=item,demand=D,resistance=R,unit=unit,ratio=D/R,condition=note))
    add('P36 two 19 mm fillets',7.452,fillet(19,1),'kN/mm','Reject')
    add('P36 two 27 mm fillets',7.452,fillet(27,1),'kN/mm','Weld metal only')
    add('P36 specified parent shear',7.452,36*min(.6*.345,.75*.6*.45),'kN/mm','Reject at specified properties')
    add('P36 parent CJP nominal',7.452,36*min(.6*1.1*.345,.75*.6*1.2*.45),'kN/mm','Only same-member A3.2')
    add('P36 parent CJP expected',36*.6*1.1*.345,36*min(.6*1.1*.345,.75*.6*1.2*.45),'kN/mm','Conditional zero margin')
    add('60 mm receiver shear',8.1972,60*min(.6*.345,.75*.6*.45),'kN/mm','Shear alone')
    add('60 mm receiver tension',13.662,60*min(.9*.345,.75*.45),'kN/mm','Axial alone')
    add('60 mm receiver simultaneous gross elastic',hypot(13.662,sqrt(3)*8.1972),.9*.345*60,'kN/mm','Conservative stress probe')
    add('70 mm receiver simultaneous gross elastic',hypot(13.662,sqrt(3)*8.1972),.9*.345*70,'kN/mm','Probe only, excludes RC contribution')
    add('Legacy slot 42 mm',AG,area(750,42,0),'mm2','Reject')
    add('Revised slot and two 106 x 16 strips',AG,area(720,52,106),'mm2','Common U, root relief included to 52 mm')
    D=1.25*.345*106*16
    add('Two 14 mm x 180 welds per strip per side',D,fillet(14,180),'kN','Check actual curvature and weldability')
    add('Strip shear along two seams',D,2*180*16*.2025,'kN','Straight shear strips only')
    add('Tube shear at gusset',T,4*720*20*.2025,'kN','4 effective CJP seams')
    add('40 x 1000 gusset axial',T,.9*.345*40*1000,'kN','Requires effective width')
    add('Gusset 300 mm free',C,.9*.345*40*1000*.658**(345*(1.2*300*sqrt(12)/40)**2/(pi*pi*200000)),'kN','K 1.2 assumed')
    add('Gusset block path',T,.75*(.6*.345*2*720*40+.45*406.4*40),'kN','Postulated block only')
    add('Prior apex pryout T vs C',hypot(*action(T,-C)),float(old['pryout_reference_kN']),'kN','Reference failure, no credit')
    add('Prior apex edge T vs T',2*T*SZ,float(old['edge_reference_kN']),'kN','Sensitivity only, no credit')
    save('Local',checks)
    by_leg={}
    widths={(x['layout'],x['node']):float(x['section'].split(' ')[1].split('*')[0])/2 for x in cols}
    for i in joints:
        if i['joint'] in ('Column','Wall'):
            for tag in i['leg_ids'].split('|'):
                by_leg[i['layout'],tag]=(i['node'],i['joint'])
    ends=[]
    for row in legs:
        layout=row['layout']
        node,role=by_leg[layout,row['brace']]
        a=300 if role=='Wall' else widths[layout,node]
        tube=L-(a+219.2*SZ+80)/CX-(1000+219.2*CX+80)/SZ
        ends.append(dict(layout=layout,brace=row['brace'],foot=node,role=role,half_mm=a,
                         trial_clear_tube_mm=tube,old_gap_mm=tube-2*(750+260),
                         revised_gap_mm=tube-2*(720+180+20),centre_quarter_margin_mm=.75*tube-1840,
                         status='HOLD joint geometry'))
    require(len(ends)==296 and len(apices)==148,'counts')
    save('Lengths',ends)
    pairs=[]
    states={'T':T,'C':-C,'post':-.3*C,'zero':0}
    for left,right in product(states,repeat=2):
        H,V=action(states[left],states[right])
        a,b=reactions(H,V,1.5*box(H,V)['pair_kN'])
        pairs.append(dict(left=left,right=right,H_kN=H,V_kN=V,
                     on_left_kN=a,on_right_kN=b,old_equal=box(H,V,1350,225,65,35,.50)['index'],
                     **box(H,V),split70=box(H,V,q=.70)['index']))
    save('Pairs',pairs)
    options=[]
    for q in [.5,.6,.7]:
        for d in [1200,1350,1500,1650,1800]:
            candidates=[]
            for f,w in product(range(40,101,5),range(25,91,5)):
                if (d-2*f)/w>32 or (250-2*w)/f>10: continue
                res=[box(r['H_kN'],r['V_kN'],d,250,f,w,q) for r in pairs]
                idx=max(max(item['index'],item['H1_proxy']) for item in res)
                if idx<=.95:
                    candidates.append((res[0]['pair_kN'],idx,f,w))
            if candidates:
                weight,idx,f,w=min(candidates)
                options.append(dict(split=q,depth=d,width=250,flange=f,web=w,kg_m_approx_pair=weight/6*1000/9.81,
                    pair_kN=weight,index=idx,M5_box_kN=56*weight,
                    clear_to_below_floor_mm=3800-d-140))
    save('GirderSweep',options)
    loads=defaultdict(list)
    for x in joints:
        if x['joint']=='Apex':
            loads[x['layout'],x['node']].append(x)
    support=defaultdict(list)
    actual=[]
    for a in apices:
        key=a['layout'],a['node']
        for end in a['supports'].split('|'):
            support[a['layout'],end].append(a['beam'])
        for basis in ['Gravity','ESM_ULS','MRSM_ULS','ESM_SLS','MRSM_SLS']:
            sub=[i for i in loads[key] if i['basis']==basis]
            H=max(float(i['H_kN']) for i in sub)
            V=max(float(i['absV_kN']) for i in sub)
            actual.append(dict(layout=a['layout'],apex=a['node'],beam=a['beam'],basis=basis,
                     supports=a['supports'],H_bound_kN=H,V_bound_kN=V,
                     **box(H,V),old_full_rule_use=a['full_rule_use']))
    save('ApexBounds',actual)
    W=box(0,0)['pair_kN']
    Vdown=max(-v['on_left_kN'] for v in pairs)
    Vup=max(reactions(v['H_kN'],v['V_kN'],0)[0] for v in pairs)
    Hmax=max(abs(v['H_kN']) for v in pairs)
    upper=[]
    for (layout,end),beams in sorted(support.items()):
        n=len(beams)
        upper.append(dict(layout=layout,node=end,beams='|'.join(beams),bays=n,
                        down_bound_kN=n*Vdown,up_bound_kN=n*Vup,full_H_bound_kN=n*Hmax,
                        status='Bound per component, add frame/diaphragm separately'))
    save('UpperNodes',upper)
    layouts=[]
    for name in MODELS:
        count=sum(a['layout']==name for a in apices)
        subset=[i for i in ends if i['layout']==name]
        up=[i for i in upper if i['layout']==name]
        layouts.append(dict(layout=name,braces=len(subset),apices=count,receivers=len(up),
                           multi_bay=sum(i['bays']>1 for i in up),
                           old_overlap=sum(i['old_gap_mm']<0 for i in subset),
                           new_overlap=sum(i['revised_gap_mm']<0 for i in subset),
                           quarter_conflicts=sum(i['centre_quarter_margin_mm']<0 for i in subset),
                           additional_boxes_kN=count*W,
                           additional_strips_kN=len(subset)*4*106*16*400*77/1e9,
                           apex_envelope=max((i['index'] for i in actual if i['layout']==name),default='NA'),
                           status='HOLD'))
    save('Layouts',layouts)
    save('Inputs',tokens)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
