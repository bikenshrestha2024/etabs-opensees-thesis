"""Offline geometry and action checks. Use from the kobe checkout with a fresh destination."""
from pathlib import Path
import csv, gzip, hashlib, itertools, json, math, os, sys
from collections import defaultdict
from functools import lru_cache
import psutil
if not __debug__: raise RuntimeError('Assertions required')
for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
repo=Path.cwd()
sys.path.insert(0,str(repo))
from components.nbc105 import rc_section_design as rc
out=repo.parent/'outputs'
dest=Path(sys.argv[1])
p=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37'
def rows(f):
 with f.open(encoding='utf-8-sig',newline='')as h:return list(csv.DictReader(h))
def save(n,r):
 with (dest/(n+'.csv')).open('x',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(r[0]),lineterminator='\n')
  w.writeheader()
  for q in r:w.writerow({k:round(v,6) if isinstance(v,float)else v for k,v in q.items()})
def sha(f):
 with f.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def near(x,y,tol=1e-5):assert abs(x-y)<tol,(x,y)
def gap(b):return min(math.dist(x[:2],y[:2])-(x[2]+y[2])/2 for x,y in itertools.combinations(b,2))
def main(r):
 a,b=float(r['inner_mm']),float(r['outer_mm'])
 return [(x,float(r[y]),40)for y in ['top_mm','bottom_mm']for x in [-b,-a,0,a,b]]
def side(r,s=None):
 return [(i*(s or float(r['side_offset_mm'])),float(r[k]),20)for i in (-1,1) for k in ['row1_mm','row2_mm','row3_mm']]
def proj(bars,c,axis):
 return min(abs(abs(x)-abs(point[axis]))-(d+point[2])/2 for x,z,d in bars for point in c)
def move(c,shifted):
 return [(math.copysign(464,x)if shifted and abs(x)==486 else math.copysign(392,x)if shifted and abs(x)==396 else x,
          math.copysign(464,y)if shifted and abs(y)==486 else math.copysign(392,y)if shifted and abs(y)==396 else y,d)for x,y,d in c]
rts=rows(p/'Routing_Routes.csv')
mapping={(r['beam'],r['end']):r for r in rts}
assert len(mapping)==72
targets={int(r['node'])for r in rts}
ret={int(r['node']):r for r in rows(out/'Study37/RobustFit/Tables/Returns.csv')if r['layout']=='M0'}
far={int(r['opposite_node']):r for r in rows(out/'Study37/RobustFit/Tables/Exterior.csv')if r['layout']=='M0'}
assert len(ret)==len(far)==4
summary=[];start=None
for s in rows(out/'Study36/Supports/Sources.csv'):
 k=s['layout'];f=out/'Study33/Cages'/k/'FrameSections.json.gz'
 model=out/'Study33/TrialF/Cases'/k/'OpenSees_Complete_Model_Data_V118.json'
 assert sha(f)==s['frame_sha256'] and sha(model)==s['model_sha256']
 frame=json.loads(gzip.decompress(f.read_bytes()))
 with model.open('rb')as src:
  m=json.loads(src.read(10*2**20).partition(b'  "gravity":')[0]+b'"gravity":{}}')
 assert frame['layout']==k and frame['trial']=='F'
 cols=defaultdict(list);adj=defaultdict(list)
 for r in frame['columns']:
  for n in m['frames'][r['segment']]['nodes']:
   if n in targets:cols[n].append((r['column'],r['cage'],r['section_bar_centres_mm']))
 for r in frame['beams']:
  if r['zone']=='MIDDLE':continue
  j=0 if r['zone']=='START' else -1
  seg=m['frames'][r['segments'][j]]
  n=seg['nodes'][j]
  if n not in targets|set(ret): continue
  key=(r['beam'],r['zone'])
  axis='XY'[seg['basis'][0].index(1)]
  if key in mapping: assert int(mapping[key]['node'])==n and mapping[key]['axis']==axis
  pos=[(x,r['depth_mm']/2-z,d)for x,z,d in frame['beam_bar_centres_mm']['_'.join(key)]]
  adj[n].append((key,axis,pos))
 for n,r in ret.items():
  assert m['nodes'][str(n)]==[float(r['x_m']),float(r['y_m']),51.8]
  assert {v[0][0]for v in adj[n]}=={r['Y'],r['X']}
  ss=[x for x in m['shells']if n in x['nodes'] and x['category']=='SHEAR WALL']
  assert len(ss)==4 and all(x['properties']['thickness']==.6 and x['properties']['steel_plate_m']==.036 for x in ss)
 assert sum(key in mapping for n,ab in adj.items()for key,a,bars in ab)==72
 if start is None:start=cols,adj
 else:assert start==(cols,adj)
 summary.append(dict(layout=k,trial_sha256=s['model_sha256'],frame_sha256=s['frame_sha256'],
  project_ends=72,wall_receivers=4,wall_model_thickness_mm=36,overlay_mm=55))
 del m,frame
assert len(summary)==7
# Orthogonal axes are projected through the union of the two column cages.
# Full-height column envelope, no lateral movement or end plate assumed.
slot=[];other=[]
for n in sorted(targets):
 co=[pt for cid,typ,b in cols[n]for pt in b]
 isB=any(typ=='B'for cid,typ,b in cols[n])
 alt=[pt for cid,typ,b in cols[n]for pt in move(b,typ=="B")]
 for cid,typ,b in cols[n]:
  assert gap(move(b,isB))>=36-1e-8
 for key,axis,bars in adj[n]:
  ax=int(axis=='X')
  if key not in mapping:
   other.append(dict(node=n,beam=key[0],end=key[1],axis=axis,
    current_projection_mm=proj(bars,co,ax),trial_projection_mm=proj(bars,alt,ax),
    model='Trial F before local receiver edits'))
   continue
  r=mapping[key];assert isB==(r['column']=='B')
  old=main(r)+side(r);new=main(r)+side(r,522 if isB else None)
  near(proj(old,co,ax),17 if isB else 38)
  near(proj(new,alt,ax),26 if isB else 38)
  slot.append(dict(node=n,beam=key[0],end=key[1],axis=axis,cage=r['column'],below_and_above=' '.join(c for c,typ,b in cols[n]),
   old_side_mm=float(r['side_offset_mm']),candidate_side_mm=522 if isB else float(r['side_offset_mm']),
   old_gap_mm=proj(old,co,ax),new_gap_mm=proj(new,alt,ax),new_gap_inside_mm=gap(new),
   minimum_column_bar_gap_mm=min(gap(move(b,isB))for c,typ,b in cols[n]),
   side_if_no_column_change_mm=proj(new,co,ax)))
assert len(slot)==72 and sum(q['new_gap_mm']==26 for q in slot)==16
print('slots',len(slot),len(other))
# Reference cases from NBC Annex A 4.4.2(a). The material grade is varied
# separately from the actual physical limits and this is not an anchorage approval.
def ldh(d,fy):return d*fy/(4.85*math.sqrt(45))
hooks=[]
for d,fy in [(40,550),(36,550),(32,550),(32,500),(28,500),(25,500),(20,500),(16,500)]:
 hooks.append(dict(grade=fy,diameter_mm=d,ldh_mm=ldh(d,fy),tail_mm=12*d,
   actual_bare_margin_mm=272.5-ldh(d,fy),seat_bare_margin_mm=622.5-ldh(d,fy),
   actual_margin_with_25_gap_mm=272.5-25-ldh(d,fy),seat_margin_with_25_gap_mm=622.5-25-ldh(d,fy),
   projected_wall_face_needed_mm=27.5+25+ldh(d,fy),bars_for_old_9x40_yield=math.ceil(9*40**2*550/(d**2*fy))))
# Check sampled bars against all transverse bar lines. Lower bound subtracts
# 0.2 mm to cover the half increment on radius 144 mm (0.125 degree sampling).
def bend(z,y,sg,r=144):
 for j in range(721):
  t=math.pi*j/1440
  yield y-r+r*math.sin(t),z+sg*r*(1-math.cos(t))
def clearance(z,y,other):
 sg=1 if z<584 else -1
 path=list(bend(z,y,sg))
 def check(v,t,d):
  a=math.hypot(max(0,v-(y-144)),t-z)
  b=math.hypot(v-y,max(0,144-(t-z)*sg,(t-z)*sg-528))
  c=min(math.hypot(v-X,t-Z)for X,Z in path)-.2
  return min(a,b,c)-16-d/2
 return min(check(*q) for q in other)
planes=[];cross=[]
for kind,locs in [('Wall',ret),('Column',far)]:
 for n,b in locs.items():
  if kind=='Wall':
   v=b['Y'];x=b['X']
   legacy=next(bar for key,axis,bar in adj[n] if axis=='X')
   xx=[(a, (145 if z<625 else 1023) if d==40 else z,d)for a,z,d in legacy]
   sides=(260,560,860)
   bars=[(72,-80),(1096,-148)]
  else:
   v=b['beam'];x=b['far_X']
   r=[mapping[key]for key,axis,bar in adj[n] if axis=='X']
   assert len(r)==2 and main(r[0])==main(r[1]) and side(r[0])==side(r[1])
   legacy=main(r[0])+side(r[0])
   xx=[(a,165 if z<580 else 1003,40)for a,z,d in main(r[0])]
   xx+=[(a,z,20) for z in (290,590,880)for a in (-522,522)]
   sides=(345,645,935)
   bars=[(72,401),(1096,465),(232,100),(936,190)]
  for z,y in bars:
   cross.append(dict(node=n,kind=kind,beam=v,crossing_beam=x,bar_depth_mm=z,tail_station_from_joint_mm=y,
     reach_to_axis_mm=650+y,clear_to_plate_mm=-y-16-27.5 if kind=='Wall'else None,
     old_x_gap_mm=clearance(z,y,legacy),trial_x_gap_mm=clearance(z,y,xx),
     nominal_axis_margin_mm=650+y-ldh(32,500)))
  planes.append(dict(node=n,kind=kind,beam=v,crossing_beam=x,
    old_x_side_gap_mm=min(abs(t-z)-d/2-10 for a,t,d in legacy for z in sides),
    trial_x_side_gap_mm=min(abs(t-z)-d/2-10 for a,t,d in xx for z in sides),
    internal_x_gap_mm=gap(xx),minimum_opposed_tail_gap_mm=abs(bars[0][1]-bars[1][1])-32,
    main_projection_to_column_mm=proj([(u,0,32)for u in (172,240,308)],move([pt for cid,typ,q in cols[n]for pt in q],True),0)if kind=='Column' else None))
print('cross',[(x['bar_depth_mm'],x['old_x_gap_mm'],x['trial_x_gap_mm'])for x in cross[:2]+cross[-4:]])
print('sides',planes[0],planes[-1])

# Alternate local cages. 6 bars at each face continue between supports.
# 10 more span from wall end and 6 more from column end, per face.
# The first row uses pitch 67 to 69 mm. Retain target side cover 40 for square.
U=[x*i for x in (34,103,172,240,308,374,440,506) for i in (-1,1)]
K=[x*i for x in (172,240,308) for i in (-1,1)]
HE=1168
rowspec={'Wall':[(72,U)],'Middle':[(72,U),(232,K)],'Opposite':[(72,K),(232,K)]}
def face(zone):
 return [(x,z,32)for dep,col in rowspec[zone]for x in col for z in (dep,HE-dep)]
def sidebar(zone):
 return [(x,z,20)for z in {'Wall':(260,560,860),'Middle':(300,590,888),'Opposite':(345,645,935)}[zone] for x in (-518,518)]
def cap(B,H,steel,fy,sign):
 return float(rc.moment_capacity(rc.interaction(B,H,[(z if sign==1 else H-z,rc.bar_area(d)) for x,z,d in steel],45.,fy),0.))
def force(ps):return 1.25*500*sum(rc.bar_area(d)for x,z,d in ps if z<584)/1000
@lru_cache(None)
def shape(B,zone):
 bars=face(zone);cage=bars+sidebar(zone)
 d=HE-sum(z for u,z,dia in bars if z<HE/2)/(len(bars)/2)
 assert gap(cage)>=32
 assert min(min(z,HE-z,B/2-abs(u))-dia/2-16 for u,z,dia in cage)>=40
 rho=len(bars)*rc.bar_area(32)/2/(B*d)
 assert rc.beam_minimum_ratio(45,500)<=rho<=.025
 return d,min(cap(B,HE,bars,500,i)for i in (-1,1)),max(cap(B,HE,cage,500,i)for i in (-1,1)),force(bars),gap(cage)
for n in far:
 c=[pt for cid,typ,b in cols[n]for pt in move(b,typ=='B')]
 assert proj(face('Opposite'),c,0)>=25
 near(proj(sidebar('Opposite'),c,0),26)
z=defaultdict(list)
for r in rows(out/'Study37/Beam/LocalActions.csv'):z[r['layout'],r['beam'],r['zone']].append(r)
assert len(z)==84 and all(len(q)==25 for q in z.values())
j={(r['layout'],r['beam']):float(r['sum_Mc_kNm'])for r in rows(p/'Beam_RobustJoints.csv')}
assert len(j)==28
sec=[];method=[];load=[];cases=[]
for B in (1168,1300):
 for r in rows(p/'Beam_RobustChecks.csv'):
  k,beam,zone,role=[r[q]for q in ('layout','beam','zone','role')]
  g=z[k,beam,zone];s=g[0]
  d,mr,mc,fj,inner=shape(B,role)
  pull=float(s['pull_kN']);G=float(s['all_gravity_kN'])
  l,rgt=float(s['left_m']),float(s['right_m'])
  T=max(float(a['T_kNm'])for a in g)
  direct=max(float(a['direct_kN'])for a in g)
  def flex(a):return max(float(a['hog_kNm']),float(a['sag_kNm']))/mr
  for met in sorted({a['method']for a in g}):
   row=max((a for a in g if a['method']==met),key=flex)
   method.append(dict(width_mm=B,layout=k,beam=beam,zone=zone,method=met,case=row['case'],flexure=flex(row)))
  wall=shape(B,'Wall');opp=shape(B,'Opposite')
  sway=1.4*(wall[2]+opp[2])/4.7+float(s['zone_gravity_kN'])
  leg=G+pull*max(l,rgt)/(l+rgt) if pull else 0.
  seat=G+pull/2 if pull else 0.
  V=1.05*max(direct,sway,leg)
  Vs=1.05*max(direct,sway,seat)
  stress=lambda v:(v+1.6*T*1000/B)*1000/(4*B*d)
  mech=0
  if pull and role=='Middle':
   wt=wall[1]if zone=='MIDDLE'and beam in ['295','331']else opp[1]
   rt=opp[1]if wt==wall[1]else wall[1]
   mech=(pull*l*rgt/(l+rgt)+G*(l+rgt)**2/(4*float(s['L_m'])))/((wt*rgt+rt*l)/(l+rgt)+mr)
  sec.append(dict(width_mm=B,height_mm=HE,layout=k,beam=beam,zone=zone,role=role,depth_mm=d,M_no_side_kNm=mr,M_with_side_kNm=mc,
    flexure=max(map(flex,g)),V_direct_kN=direct,V_sway_kN=sway,V_pull_kN=leg,V_load_kN=V,T_kNm=T,stress=stress(V),V_assumed_seats_kN=Vs,
    stress_assumed_seats=stress(Vs),apex_mechanism=mech if role=='Middle'else None,
    hierarchy_prior_column_proxy=j[k,beam]/mc if role=='Opposite' else None,bar_gap_mm=inner,status='HOLD'))
  if role=='Wall':
   jh=wall[3];jc=B*622.5*math.sqrt(45)/1000
   load.append(dict(width_mm=B,layout=k,beam=beam,V_design_kN=V,seat_M_kNm=float(r['Mseat_kNm']),
    shifted_wall_M_kNm=float(r['Mseat_kNm'])+.35*V,shifted_node_M_kNm=float(r['Mseat_kNm'])+.65*V,
    wall_face_tie_kN=(float(r['Mseat_kNm'])+.35*V)/1.024,
    wall_face_nominal_design_kN=jh*.87/1.25,Vjh_analogy_kN=jh,Vjc_622p5_analogy_kN=jc,
    extra_Ajh_analogy_mm2=max(0,jh-jc)*1000/500,analogous_joint_depth_mm=jh*1000/(B*math.sqrt(45)),
    column_end_Vjh_kN=opp[3],old_column_concrete_proxy_kN=B*1300*math.sqrt(45)/1000))
 for role in rowspec:
  rr=[r for r in sec if r['width_mm']==B and r['role']==role]
  worst=max(rr,key=lambda v:v['stress'])
  cases.append(dict(width_mm=B,role=role,rows=len(rr),max_flexure=max(r['flexure']for r in rr),
    max_stress=worst['stress'],layout=worst['layout'],beam=worst['beam'],zone=worst['zone'],
    over=sum(r['stress']>1 for r in rr),max_stress_assumed_seats=max(r['stress_assumed_seats']for r in rr),
    max_apex=max(r['apex_mechanism'] or 0 for r in rr),min_prior_hierarchy=min(r['hierarchy_prior_column_proxy'] for r in rr) if role=='Opposite' else None))
print([(x['width_mm'],x['role'],round(x['max_flexure'],4),round(x['max_stress'],5),round(x['max_stress_assumed_seats'],5),x['over'],round(x['max_apex'],5))for x in cases])
print('neighbor problems',sum(r['trial_projection_mm']<0 for r in other))

# One upper face schedule per Y receiver. Lower face bars are reflected.
paths=[]
for depth,barset in rowspec['Middle']:
 for u in barset:
  for face_name,z0 in [('top',depth),('bottom',1168-depth)]:
   at_wall=depth==72;at_col=u in K
   ywall=(-80 if face_name=='top' else -148) if at_wall else None
   ycol=((401 if face_name=='top' else 465)if depth==72 else (100 if face_name=='top'else 190))if at_col else None
   paths.append(dict(face=face_name,u_mm=u,depth_mm=z0,bar_mm=32,
     starts_from_wall_face_mm='hook'if at_wall else 2350-1152,ends_from_wall_face_mm='hook'if at_col else 2350+1152,
     axis_from_wall_node_mm=ywall,axis_from_column_node_mm=ycol))
legs=[]
for zone in rowspec:
 bars=face(zone)+sidebar(zone)
 for v in (-536,-332,-216,-148,148,216,332,536):
  gg=[abs(v-x)-dia/2-8 for x,z,dia in bars]
  assert min(gg)>=0
  legs.append(dict(zone=zone,leg_axis_mm=v,min_gap_mm=min(gg),contacts=gg.count(0),min_other_gap_mm=min(q for q in gg if q>0)))
# Explicit contact limits. Recheck detail at both ends of all diameters.
sensitivity=[]
for t in (20,19,18):
 fac=t*(406.4-t)/(20*(406.4-20))
 for role in rowspec:
  gg=[]
  for a in sec:
   if a['width_mm']!=1168 or a['role']!=role: continue
   g=z[a['layout'],a['beam'],a['zone']][0]
   gm=float(g['all_gravity_kN'])
   V=1.05*max(a['V_direct_kN'],a['V_sway_kN'],(a['V_pull_kN']-gm)*fac+gm if a['V_pull_kN'] else 0)
   gg.append(((V+1.6*a['T_kNm']*1000/1168)*1000/(4*1168*a['depth_mm']),a['layout'],a['beam'],a['zone']))
  mx=max(gg)
  sensitivity.append(dict(thickness_mm=t,EA_factor=fac,role=role,stress=mx[0],layout=mx[1],beam=mx[2],zone=mx[3],
    over=sum(i[0]>1 for i in gg),status='Y receiver sensitivity only'))
print('CHS stress',[(r['thickness_mm'],r['role'],round(r['stress'],4))for r in sensitivity])
# X members at the four column nodes. Retain adverse old shear. Upper bound on
# flexural use multiplies the old row ratio by the larger signed capacity factor.
xad=[]
idx={(k[0],k[1]):r for k,r in mapping.items()if int(r['node'])in far}
for r in rows(out/'Study37/Shifted/Zones.csv'):
 if (r['beam'],r['zone']) not in idx:continue
 q=idx[(r['beam'],r['zone'])]
 old=main(q)+side(q)
 for sg,key in [(-1,'hog_kNm'),(1,'sag_kNm')]:near(cap(1175,1175,old,550,sg),float(r[key]))
 alternate=[(a,165 if z<580 else 1003,40)for a,z,d in main(q)]
 alternate+=[(a,z,20)for z in (290,590,880)for a in (-522,522)]
 hog,sag=[cap(1175,1175,alternate,550,i)for i in (-1,1)]
 mult=max(float(r['hog_kNm'])/hog,float(r['sag_kNm'])/sag)
 assert hog<=float(r['hog_kNm']) and sag<=float(r['sag_kNm'])
 xad.append(dict(layout=r['layout'],node=q['node'],beam=r['beam'],zone=r['zone'],
   hog_kNm=hog,sag_kNm=sag,max_flexure_bound=mult*float(r['moment_use']),
   stress_at_old_shear=float(r['tau_MPa'])/4*1049/1003,status='Apex and strength interaction open'))
assert len(xad)==56
print('X',max(v['stress_at_old_shear']for v in xad),max(v['max_flexure_bound']for v in xad))
# Synchronization data already checked in the archived Review 38 audits.
base=out/'Study38'
fv=rows(base/'Devices/Pair/Apex.csv')
br=rows(base/'Braces/Tables42/Pairs.csv')
apex=[]
for b in rows(out/'Study37/RobustFit/Tables/Exterior.csv'):
 k,v=b['layout'],b['beam']
 matches=lambda data:[r for r in data if r['layout']==k and r['beam']==v]
 cs,ds=matches(br),matches(fv)
 assert not (cs and ds)
 assert (not cs and not ds)==(k=='M0')
 if k!='M0':
  assert len(cs+ds)==6 and {int(r['apex'])for r in cs+ds}=={int(b['apex'])}
 H=max([float(r['Habs_kN'])for r in cs]+[float(r['peak_abs_H_kN'])for r in ds],default=None)
 V=max([float(r['Vabs_kN'])for r in cs]+[float(r['peak_abs_Z_kN'])for r in ds],default=None)
 apex.append(dict(layout=k,beam=v,node=b['apex'],source='CHS'if cs else 'FVD'if ds else 'Absent',
  active_windows=len(cs+ds),H_abs_kN=H,V_abs_kN=V,clear_between_links_mm=4600/63-16,
  basis='Separate P36 projected peaks, no plate, gusset or stud envelope verified'))
print('hardware',[(k,max(r['H_abs_kN']for r in apex if r['source']==k),max(r['V_abs_kN']for r in apex if r['source']==k))for k in ('CHS','FVD')])
print('loads',load[0],load[-1])
print('other',[(r['node'],r['beam'],r['trial_projection_mm'])for r in other[:9]])
assert len(rows(p.parent/'REVIEW_38/Receivers.csv'))==280
assert len(apex)==28 and len(sec)==168 and len(method)==840

def test_crossing(adjust):
 # Combined top-flush continuation probe for all 36 Shift55 and every incident
 # endpoint. The four Y trial bars replace the original bars at their columns.
 # Compare projections, never count traces in a common direction as separate
 # verified anchorage. Check the receiving columns above and below together.
 result=[];tests=[]
 for n in sorted(targets):
  c=[pt for cid,typ,b in cols[n]for pt in move(b,typ=='B')]
  bb=any(typ=='B'for cid,typ,b in cols[n])
  final=[]
  for key,axis,legacy in adj[n]:
   if key in mapping:
    q=mapping[key]
    test=main(q)+side(q,522 if bb else None)
    if n in far:
     test=[(a,165 if z<580 else 1003,40)for a,z,d in main(q)]
     test+=[(a,z,20)for z in (290,590,880)for a in (-522,522)]
    source='Shift55'
   elif n in far:
    test=face('Opposite')+sidebar('Opposite')
    source='Four Y'
   else:
    source='Incident'
    if len(legacy)==10:test=legacy
    elif key[0]in ('269','341'):
     test=[(math.copysign((318 if abs(x)>300 else 238) if d==40 else 338,x)if x else x,t,d)for x,t,d in legacy]
    else:
     assert len(legacy)==16
     test=[(math.copysign(((318 if bb else 498) if abs(x)>300 else (238 if bb else 263))if d==40 else (522 if bb else 510),x)if x else x,t,d)for x,t,d in legacy]
   if adjust and key[0] in ('269','341'):
    test=[(x,{1089:1059,287.5:267.5,575:567.5}.get(t,t),d)for x,t,d in test]
   if adjust and key[0] in ('528','530','529','531'):
    test=[(x,{625:600,937.5:873,1189:1173}.get(t,t),d)for x,t,d in test]
   cp=proj(test,c,int(axis=='X'))
   assert cp>=25 and gap(test)>=32
   result.append(dict(node=n,beam=key[0],end=key[1],axis=axis,source=source,slot_gap_mm=cp,
    offsets_mm=' '.join(str(int(t))for t in sorted({abs(x)for x,z,d in test})),
    min_inside_mm=gap(test),status='Projection only'))
   final.append((key,axis,test))
  for (a,ax,b0),(b,bx,b1) in itertools.combinations(final,2):
   if ax==bx:continue
   space=min(abs(z-w)-(d+f)/2 for u,z,d in b0 for v,w,f in b1)
   tests.append(dict(node=n,beam=a[0],other=b[0],gap_mm=space,status='Top flush projection only'))
 assert len(result)==100

 return result,tests
combined,gaps=test_crossing(False)
_,gaps2=test_crossing(True)
assert sum(r["gap_mm"]<25 for r in gaps)==8
assert len(gaps2)==72 and min(r["gap_mm"] for r in gaps2)>=25
dest.mkdir(parents=True,exist_ok=False)
save('Combined',combined)
save('CrossAxes',gaps)
save('CrossAdjusted',gaps2)

for key,data in [('Models',summary),('Hooks',hooks),('Slots',slot),('Neighbors',other),('Crossings',cross),('Planes',planes),
                 ('Summary',cases),('YSections',sec),('Methods',method),('Boundary',load),('CHS',sensitivity),('XSections',xad),
                 ('Apex',apex),('MainPaths',paths),('Legs',legs)]:
 save(key,data)

