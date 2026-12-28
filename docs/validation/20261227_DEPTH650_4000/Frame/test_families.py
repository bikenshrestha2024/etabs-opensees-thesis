"""Cross-check family aggregation independently on synthetic, asymmetric signed loads."""
from families import *
configure()
data=STUDY/'M0'/'OpenSees_Complete_Model_Data_V118.json'
p=json.loads(data.read_bytes())
f.geometry(p,'M0')
x=object.__new__(rd.Actions)
place={i:i for i in range(len(p['frames']))}
x.frames=p['frames']
x.names=['ESM_ULS_X','MRSM_ULS_X','ESM_SLS_X','MRSM_SLS_X']+['test'+str(k)for k in range(37)]
x.adjacent={i:(2.75 if i%2==0 else 1.75)for i in range(len(place))if i%3!=0}
x.signed=[True,False]*20+[True]
rng=np.random.default_rng(48)
x.frame_g=rng.uniform(-120,120,(41,len(place),2,6))
x.frame_e=rng.uniform(-150,150,(41,len(place),2,6))
x.frame_g[:,:,:,0]=0.
x.frame_e[:,:,:,0]=0.
for i,r in enumerate(p['frames']):
    if r['category']=='COLUMN':
        x.frame_g[:,i,:,0]=-8000
        x.frame_e[:,i,:,0]=1200
beams=[];cols=[];where=[]
for span in rd.beam_zones(p):
    for z in dict.fromkeys(span['zones']):
        beams.append(dict(beam=span['beam'],zone=z,depth_mm=f.depth_map()[span['beam']],width_mm=f.width_map()[span['beam']],hog_resistance_kNm=2700.,sag_resistance_kNm=1900.,top_d_mm=955.,bottom_d_mm=960.))
        where.append((span,z))
for i,r in enumerate(p['frames']):
    if r['category']=='COLUMN':cols.append(dict(storey=f.floor_number(p['nodes'][str(r['nodes'][-1])][2]),segment=i,column=r['object'],cage=CAGES[i%4].name))
b=audit_beams(p,x,place,beams)
c=audit_columns(p,x,place,cols)
for i in range(0,len(where),35):
    span,z=where[i]
    v,k=rd.zone_actions(p,x,place,span,z)
    twist=rc.torsion_moment(v[:,2],f.width_map()[span['beam']],f.depth_map()[span['beam']])
    u=np.maximum((v[:,1]*1.05+twist)/2700.,(twist-v[:,1]*1.05)/1900.)
    np.testing.assert_allclose(b['beam_flexure'][:,i],[u[k==a].max()for a in range(41)])
for i in range(0,len(cols),29):
    j=cols[i]['segment']
    cage=CAGES[j%4]
    v,k=x.bending_sets(j,[0,4,5])
    u=rc.column_use(cage,-v[:,0],v[:,1],v[:,2],size=1300,edge=56,fck=45,fy=550,height_mm=f.H(cols[i]['storey']),curve=curve(1300,cage,56,45,550))
    np.testing.assert_allclose(c['column_PM'][:,i],[u[k==a].max()for a in range(41)])
print('PASS 41 synthetic groups. Independent direct and raised beam and column signs.')

# Joint envelope uses highest section demand and independent T for an upper comparison.
col=dict(column=101,storey=1,V_analysis_kN=2100.,V_capacity_kN=2300.,T_kNm=260.,
         largest_bar_mm=40,hoop_mm=10,spacing_mm=60,legs=8,concrete_MPa=.6,stress_limit_MPa=4.,
         stress_MPa=2_300_000/(1300*(1300-56-20)))
r=torsion(col)
assert abs(r['V_equiv_kN']-2620.)<1e-9
assert abs(r['stress_equiv_MPa']-2_620_000/(1300*1224))<1.e-8
assert r['screen']=='SUPPLEMENTARY_ONLY' and r['links_ratio']<1.
assert torsion(col|dict(T_kNm=3600.))['stress_use']>1.
print('PASS equivalent-shear sensitivity, torsion included')
