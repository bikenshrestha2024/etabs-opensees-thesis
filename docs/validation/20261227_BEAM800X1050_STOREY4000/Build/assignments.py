"""U800 assignment, mass and load-path reconciliation. Run from the repository root."""
import csv, math, sys, json, hashlib
from pathlib import Path
from collections import Counter, defaultdict
sys.path.insert(0,str(Path.cwd()))
from components.model.outrigger_layout import MODEL, CONFIG, LOADS
from components.model.damper_hosts import trial_hosts
from components.shared.file_hashing import sha256_file

def read(p):
    with p.open(encoding="utf-8-sig") as f:return list(csv.DictReader(f))

def close(a,b):
    if abs(a-b)>1e-6 or not math.isfinite(a-b):raise ValueError((a,b))

def check(root,meta,outputs):
    name=root.name
    assert sha256_file(root/MODEL)==meta['model_sha256']
    p,c,src=[json.loads((root/f).read_bytes()) for f in (MODEL,CONFIG,LOADS)]
    assert sha256_file(root/CONFIG)==p['config_sha256']
    hosts=set(map(str,trial_hosts(root,meta['model_sha256'],p['config_sha256'],c)))
    assert not src['skipped_area_loads'] and not src['frame_loads_not_applied']
    assert [(i['pattern'],i['multiplier']) for i in src['etabs_load_pattern_self_weight_multipliers'] if i['multiplier']]==[('Self Weight',1)]
    area=src['applied_area_loads']
    lines=src['applied_frame_loads_as_equivalent_nodal_forces']
    assert len(area)==src['area_load_assignments_extracted']==1050 and len(lines)==src['frame_distributed_assignments_extracted']==750
    node=defaultdict(float)
    byobject=defaultdict(float)
    for r in p['load_provenance']:
        byobject[r['source'],r['pattern']]+=r['downward_kN']
        node[str(r['node']),r['pattern']]+=r['downward_kN']
    expected={}
    levels=defaultdict(Counter)
    def level(nodes):
        z,={round(src['coordinates'][str(n)][2],5) for n in nodes}
        i=round(z/4.0)
        close(i*4.0,z)
        assert i in range(1,26)
        return i
    def verify(key,pattern,q):
        assert (key,pattern) not in expected and q>0
        expected[key,pattern]=q
        close(byobject[key,pattern],q)
    totals=Counter()
    for r in area:
        i=level(r['node_names'])
        k=r['pattern']
        u={'Floor Finish':1.5,'Partition':1.5,('Roof Live' if i==25 else 'Live'):(1.5 if i==25 else 4.)}[k]
        assert r['direction_code']==10 and r['coordinate_system']=='Global' and r['value']==u
        q=u*r['area_m2']
        close(-r['total_force_raw_units'],q)
        verify('AREA:'+r['object'],k,q)
        levels[i][k]+=q
        levels[i][k+' objects']+=1
    for r in lines:
        i=level([r['equivalent_node_1'],r['equivalent_node_2']])
        u=r['value_start']
        assert (r['pattern'],r['coordinate_system'],r['direction_code'])==('Wall','Global',10)
        assert u==r['value_end'] and u in (4.,7.) and r['distance_start']==0 and r['distance_end']==r['length_m']==6
        verify('FRAME:'+r['object'],'Wall',6*u)
        levels[i]['Wall']+=6*u
        levels[i][f'wall_{u:g}_count']+=1
    for i in range(1,26):
        b=levels[i]
        assert (b['wall_7_count'],b['wall_4_count'],b['Wall'])==(18,12,1044)
        assert (b['Live'],b['Roof Live'])==((0,720) if i==25 else (1920,0))
        assert b['Partition']==b['Floor Finish']==720
        assert all(b[k+' objects']==14 for k in ('Partition','Floor Finish','Roof Live' if i==25 else 'Live'))
        outputs['Assignments'].append(dict(layout=name,level=i,area_m2=480,wall7_spans=b['wall_7_count'],wall4_spans=b['wall_4_count'],
            line_wall_kN=b['Wall'],finish_kN=b['Floor Finish'],partition_kN=b['Partition'],occupied_kN=b['Live'],roof_kN=b['Roof Live'],
            factored_live_for_mass_kN=.3*b['Live'],superimposed_D_L_kN=b['Wall']+1440+b['Live']+b['Roof Live']))
    gamma=24.992618
    sections=defaultdict(float)
    clear={r['etabs_object']:r for r in read(root/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv')}
    assert len(clear)==750
    lengths=Counter()
    for r in p['frames']:
        o=r['object']
        kind=r['category']
        key='FRAME:'+o
        prop=r['properties']
        if kind=='BEAM':
            lengths[o]+=r['length']
            continue
        if kind=='COLUMN':
            assert prop['section']=='Col 1300*1300'
            close(r['length'],4.0)
            q=1.3**2*4.0*gamma
            category='Columns'
        else:
            assert kind=='BRACE'
            category='Device host reserve' if o in hosts else 'CHS'
            steel=.4**2-.36**2 if o in hosts else math.pi*.02*(.4064-.02)
            close(prop['A'],steel)
            q=steel*r['length']*76.972865
        sections[category]+=q
        verify(key,'Self Weight',q)
    assert set(lengths)==set(clear)
    for o,r in clear.items():
        close(lengths[o],6)
        length=6-float(r['end_i_m'])-float(r['end_j_m'])
        close(length,float(r['clear_length_m']))
        q=.8*1.05*length*gamma
        sections['Beams']+=q
        verify('FRAME:'+o,'Self Weight',q)
    close(sections['Beams'],.8*1.05*3687.5*gamma)
    shells=Counter()
    headers=set(c['core_trial']['beam_shell_objects'])
    for r in p['shells']:
        o=r['object']
        a=r['area']
        slab=r['category']=='FLOOR'
        th=.14 if slab else .6
        plate=0 if slab or o in headers else .036
        assert r['properties'].get('steel_plate_m',0)==plate
        key='Slabs' if slab else 'Wall concrete' if plate else 'Coupling beams'
        sections[key]+=a*(th-plate)*gamma
        sections['P36']+=a*plate*7.85*9.81
        shells[o]+=a*((th-plate)*gamma+plate*7.85*9.81)
    for o,q in shells.items():verify('AREA:'+o,'Self Weight',q)
    close(sections['Slabs'],.14*12000*gamma)
    close(sections['Wall concrete'],.564*3400*gamma)
    close(sections['P36'],.036*3400*7.85*9.81)
    close(sections['Coupling beams'],.6*300*gamma)
    schedule=Counter()
    allocated=Counter()
    for stud in read(root.parent.parent/'Plate/Mass.csv'):
        schedule['STUDS:'+stud['pier']]+=float(stud['net_kN'])
    for point in read(root.parent.parent/'Plate/NodeMass.csv'):
        allocated['STUDS:'+point['pier'],int(point['node'])]+=float(point['net_kN'])
    for seat in read(root.parent.parent/'Ends/Mass.csv'):
        if seat['layout']==name:
            schedule['RECEIVER:'+seat['node']]+=float(seat['added_kN'])
            allocated['RECEIVER:'+seat['node'],int(seat['node'])]+=float(seat['added_kN'])
    assert len(schedule)>=225 and len(allocated)>0
    for event in p['load_provenance']:
        if event['source'] in schedule:
            assert event['pattern']=='Self Weight'
            close(allocated.pop((event['source'],int(event['node']))),event['downward_kN'])
    assert not allocated
    for source,weight in schedule.items():
        verify(source,'Self Weight',weight)
        sections[source.split(':')[0].title()]+=weight
    assert expected.keys()==byobject.keys()
    assert len(p['supports'])==76 and all(all(v) for v in p['supports'].values())
    for k,v in expected.items():totals[k[1]]+=v
    close(totals['Self Weight'],sum(sections.values()))
    mass=Counter()
    for k,values in p['unfactored_patterns'].items():
        factor={'Live':.3,'Roof Live':0}.get(k,1.)
        assert c['mass_factors'][k]==c['gravity_factors'][k]==factor
        for n,v in values.items():
            close(-v[2],node.pop((n,k),0))
            mass[n]+=-v[2]*factor
    assert not any(abs(v)>1e-7 for v in node.values())
    for n in set(mass)|set(p['nodal_mass']):close(mass[n],p['nodal_mass'].get(n,0)*9.81)
    close(sum(mass.values()),float(meta['model_D_03L_kN']))
    close(sum(totals.values()),float(meta['full_D_L_kN']))
    close(sum(v for n,v in mass.items() if n not in p['supports']),float(meta['active_Table5_kN']))
    paths=read(root/'09_SOFTWARE_DIAGNOSTICS/LOAD_PATH/Gravity_Load_Path.csv')
    assert len(paths)==6 and set(totals)=={r['pattern'] for r in paths}
    for r in paths:
        k=r['pattern']
        close(totals[k],float(r['applied_kN']))
        close(totals[k],float(r['supports_kN']))
        assert r['status']=='PASS'
        if k not in ('Wall','Self Weight'):close(float(r['floor_kN_m2']),4 if k=='Live' else 1.5)
        outputs['Paths'].append(dict(layout=name,**r,independent_kN=totals[k],residual_kN=float(r['supports_kN'])-totals[k]))
    outputs['Components'].append(dict(layout=name,model_sha256=meta['model_sha256'],objects_patterns=len(expected),mass_nodes=len(mass),
        source_supported_kN=sum(mass[n] for n in p["supports"]),active_base_mesh_kN=sum(v for n,v in mass.items() if n not in p["supports"] and p["nodes"][n][2]<1e-5),
        **{k.replace(' ','_')+'_kN':sections[k] for k in ('Beams','Columns','Slabs','Coupling beams','Wall concrete','P36','CHS','Device host reserve','Receiver','Studs')},
        total_self_kN=sum(sections.values()),net_plate_increment_kN=3400*.036*(7.85*9.81-gamma),status='RECONCILED'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    study,out=map(Path,sys.argv[1:])
    results=defaultdict(list)
    for row in read(out/'Weights.csv'):
        check(study/row['layout'],row,results)
        print(results['Components'][-1],flush=True)
    for filename,rows in results.items():
        with (out/(filename+'.csv')).open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,rows[0],lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
