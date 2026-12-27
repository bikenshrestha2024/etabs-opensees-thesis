"""Read all current direct action files and pair loads only within the same family."""
from calculate import *
import wallport,ledger

def run(frame=None,loaded=None):
    assert __debug__
    ids,legs=loaded or metadata()
    frame=frame or BASE/'Frame'
    shapes,assigned=cuts(frame)
    mech.ROOT=STUDY
    assert {r['layout']:r['model_sha256'] for r in read(frame/'Sources.csv')}=={r['layout']:r['trial_identity'] for r in ids}
    audit=[];columns=[];walls=[];braces=[]
    for identity in ids:
        m=identity['layout']
        locations=[q for q in legs if q['layout']==m]
        chs=[q for q in locations if q['mode']=='CHS']
        forces,host,w,sources,align=mech.load(identity,chs,locations)
        audit.extend(sources)
        for g in mech.group(locations).values():
            if g[0]['role']=='Column':
                columns.append(column(m,g,host,forces,assigned[g[0]['column']]))
            else:
                walls.extend(wallport.reserve(m,r,w) for r in g)
        for r in chs:
            p=[(qty[r['brace']],n) for n,qty in forces.items()]
            t,tn=max(p);c,cn=min(p)
            braces.append(dict(layout=m,brace=r['brace'],node=r['foot'],apex=r['apex'],tension_kN=t,tension=tn,
               compression_kN=-c,compression=cn,transfer_T=t/mech.T,transfer_C=-c/mech.C,status='HOLD'))
        print(m,len(sources),len(columns),len(walls),flush=True)
    assert len(audit)==343 and len(columns)==128 and len(walls)==80 and len(braces)==296
    save('Identities',ids);save('SourceFiles',audit); save('ContactAreas',shapes); save('ColumnContact',columns)
    save('WallContact',walls);save('ActiveBrace',braces)
    ledger.run(legs,assigned)
    summary=[]
    for items,keys in [(columns,['gravity_net_30','gravity_solid_30','gravity_half_30','gravity_three_quarter_30','gravity_elastic_30','gravity_net_35','paired_30','host_net_30',
          'adverse_net_30','adverse_elastic_30','guided_even','guided_graded','controlled_even','controlled_graded',
          'lock_even','plate_strip','edge_weld_shear']),
          (walls,['planar_elastic','planar_full','all_six_elastic','all_six_full']),
          (braces,['transfer_T','transfer_C'])]:
        for key in keys:
            present=[a for a in items if a[key] is not None]
            r=max(present,key=lambda a:a[key])
            summary.append(dict(check=key,count=len(present),peak=r[key],exceed=sum(a[key]>1 for a in present),
                           layout=r['layout'],node=r['node'],status='HOLD',width_mm=WIDTH,
                           frame_register=mech.trace(frame/'Columns.csv'),coordinates=mech.trace(frame/'ColumnCoordinates.csv')))
            print(key,round(r[key],5),summary[-1]['exceed'],r['layout'],r['node'])
    save('Checks',summary)
    prior={(r['layout'],int(r['node'])):float(r['transfer_gravity_30']) for r in read(ROOF/'ColumnReserve.csv')}
    assert len(prior)==len(columns)
    changes=[]
    for r in columns:
        m=r['layout'];node=r['node']
        changes.append(dict(layout=m,node=node,column=r['column'],cage=r['cage'],case='ULS_GRAVITY',
            old_roof_30=prior[m,node],new_net_30=r['gravity_net_30'],new_elastic_30=r['gravity_elastic_30'],
            required_bypass=r['min_bypass_fraction'],divert_kN=r['direct_diversion_required_kN'],
            required_cylinder_MPa=r['minimum_cylinder_MPa'],status='HOLD'))
    assert sum(r['old_roof_30']>1 for r in changes)==28
    save('Reconcile',changes)
if __name__=='__main__':run()
