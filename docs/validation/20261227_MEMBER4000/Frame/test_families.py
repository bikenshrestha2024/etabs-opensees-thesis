"""Cross-check family aggregation independently on synthetic, asymmetric signed loads."""
from families import *
configure()
data=STUDY/'M0'/'OpenSees_Complete_Model_Data_V118.json'
p=json.loads(data.read_bytes())
f.geometry(p,'M0')
x=object.__new__(rd.Actions)
place={i:i for i in range(len(p['frames']))}
x.frames=p['frames']
x.names=['test'+str(k)for k in range(41)]
x.adjacent={}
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
        beams.append(dict(beam=span['beam'],zone=z,hog_resistance_kNm=2700.,sag_resistance_kNm=1900.,top_d_mm=955.,bottom_d_mm=960.))
        where.append((span,z))
for i,r in enumerate(p['frames']):
    if r['category']=='COLUMN':cols.append(dict(segment=i,column=r['object'],cage=CAGES[i%4].name))
b=audit_beams(p,x,place,beams)
c=audit_columns(p,x,place,cols)
for i in range(0,len(where),35):
    span,z=where[i]
    v,k=rd.zone_actions(p,x,place,span,z)
    twist=rc.torsion_moment(v[:,2],800.,1050.)
    u=np.maximum((v[:,1]*1.05+twist)/2700.,(twist-v[:,1]*1.05)/1900.)
    np.testing.assert_allclose(b['beam_flexure'][:,i],[u[k==a].max()for a in range(41)])
for i in range(0,len(cols),29):
    j=cols[i]['segment']
    cage=CAGES[j%4]
    v,k=x.bending_sets(j,[0,4,5])
    u=rc.column_use(cage,-v[:,0],v[:,1],v[:,2],size=1300,edge=56,fck=45,fy=550,height_mm=4000,curve=curve(1300,cage,56,45,550))
    np.testing.assert_allclose(c['column_PM'][:,i],[u[k==a].max()for a in range(41)])
print('PASS 41 synthetic action groups. Independent beam face, axial and biaxial sign checks.')
