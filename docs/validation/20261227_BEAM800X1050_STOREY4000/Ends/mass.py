"""Receiver steel mass and first vertical moments for 4.00 m floors.
Use the corrected Level800/U800 plan identities only. No old loads are reused.
Run from the project repository. Validate the resulting model after assembly.
"""
from pathlib import Path
from math import pi, isclose
from collections import Counter, defaultdict
import json,csv,hashlib,sys
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
PRE=BASE.parent
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    with (ROOT/(name+'.csv')).open('w',encoding='utf-8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
H=4.00
DEPTH=1.05
SIDE=H-.14-.75
HEAD=H-DEPTH-.05-.59/2
BOTTOM=.025
TOP=H-DEPTH-.025
LEN=TOP-BOTTOM
MID=(TOP+BOTTOM)/2.
CHANGE=MID+.30
STEEL=7.85*9.81
RC=24.992618
LAYOUTS=('M0','M1','M3','M5')
FIELDS='box_kN head_kN apex_fittings_kN heel_fittings_kN sleeve_bottom_kN sleeve_top_kN diaphragm_net_kN post_kN return_net_kN'.split()
def build():
    if not __debug__:raise RuntimeError('Assertions required')
    assert isclose(SIDE,3.11) and isclose(HEAD,2.605) and isclose(LEN,2.90)
    src=read(PRE/'Roof800/Ends/Ports.csv')
    nodes=[];summary=[];ports=[];floors=[]
    for name in LAYOUTS:
        path=PRE/'Level800/U800'/name/'OpenSees_Complete_Model_Data_V118.json'
        p=json.loads(path.read_bytes())
        arms=[q for q in src if q['layout']==name]
        braces={str(f['object']):f for f in p['frames'] if f['category']=='BRACE'}
        assert set(braces)=={a['brace']for a in arms} and len(arms)==len(braces)
        xyz=p['nodes']
        def floor(n):
            k=round(xyz[n][2]/3.8)
            assert abs(k*3.8-xyz[n][2])<1.e-5 and 1<=k<=25
            return k
        seen=set()
        buckets=defaultdict(Counter)
        pairs=Counter()
        moments=Counter()
        for q in arms:
            a,b,c=q['foot'],q['upper'],q['apex']
            k=floor(a)
            assert floor(b)==floor(c)==k+1 and list(map(int,[a,c]))==list(map(int,braces[q['brace']]['nodes']))
            assert q['mode']=='CHS'
            assert all(abs(x-y)<1.e-6 for x,y in zip(xyz[a][:2],xyz[b][:2]))
            assert all(abs(float(q[j])-xyz[a][i])<1.e-6 for i,j in enumerate(('x_m','y_m')))
            assert all(abs(float(q[j])*3+xyz[a][i]-xyz[c][i])<1.e-6 for i,j in enumerate(('dx','dy')))
            pairs[c]+=1
            ports.append({key:q[key]for key in ['layout','brace','mode','role','column','foot','upper','apex','x_m','y_m','dx','dy','fixed']}|dict(floor=k,z_m=H*k,upper_m=H*(k+1)))
            def add(field,w,z):
                assert 0<z<H and w>0 and field in FIELDS
                buckets[a][field]+=w*(1-z/H)
                buckets[b][field]+=w*z/H
                moments['w']+=w
                moments['wz']+=w*(H*k+z)
            add('box_kN',(.3*1.5-.17*1.32)*4.4*STEEL,SIDE)
            add('head_kN',(1.3*.59-1.*.39)*.85*STEEL/2,HEAD)
            add('apex_fittings_kN',40.,HEAD)
            key=(2*.39*.56*.44+4*pi*.18**2/4*.56)*STEEL
            add('heel_fittings_kN',key,SIDE)
            if q['role']=='Column':
                add('heel_fittings_kN',45.-key,.720*H/3)
                if a not in seen:
                    add('sleeve_bottom_kN',(1.44**2-1.3**2)*(CHANGE-BOTTOM)*STEEL,(BOTTOM+CHANGE)/2)
                    add('sleeve_top_kN',(1.6**2-1.3**2)*(TOP-CHANGE)*STEEL,(TOP+CHANGE)/2)
                    # Gross replacement is a weight allowance. Deduct holes for bearing.
                    add('diaphragm_net_kN',1.3**2*.4*(STEEL-RC),MID)
                    seen.add(a)
            else:
                assert q['role']=='Wall'
                add('heel_fittings_kN',45.-key,.5*H/3)
                add('post_kN',.4*.56*LEN*STEEL,MID)
                # As in the corrected 800 weight schedule, 36 mm steel plus
                # 24 mm reinforcement allowance only inside a local return.
                add('return_net_kN',.3*.060*LEN*(STEEL-RC),MID)
        assert all(v==2 for v in pairs.values())
        level=Counter()
        for node,parts in sorted(buckets.items(),key=lambda x:int(x[0])):
            k=floor(node)
            w=sum(parts.values())
            level[k]+=w
            nodes.append(dict(layout=name,node=node,added_kN=w,z_m=H*k,**{j:parts[j]for j in FIELDS}))
        total=sum(level.values())
        assert abs(total-moments['w'])<1.e-7 and abs(sum(H*k*w for k,w in level.items())-moments['wz'])<1.e-6
        floors.extend(dict(layout=name,floor=k,z_m=H*k,added_kN=level[k],t=level[k]/9.81)for k in range(1,26))
        summary.append(dict(layout=name,parent_sha256=sha(path),nodes=len(buckets),bays=len(pairs),columns=len(seen),
             wall_arms=sum(q['role']=='Wall'for q in arms),FVD_legs=0,added_kN=total,t=total/9.81,
             hardware_allowance_kN=85*len(arms),side_m=SIDE,head_m=HEAD,receiver_moment_kNm=moments['wz'],
             status='4.00 m receiver weights. Column key and wall return allowances. Connection stiffness and bearing not qualified.'))
        print(name,len(buckets),round(total,6),dict(level),flush=True)
    for key,rows in [('MassHeight',nodes),('Mass',nodes),('SummaryHeight',summary),('Summary',summary),('FloorHeight',floors),('Ports',ports)]:save(key,rows)
if __name__=='__main__':build()
