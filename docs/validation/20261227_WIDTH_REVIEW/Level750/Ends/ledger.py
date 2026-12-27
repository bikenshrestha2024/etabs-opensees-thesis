"""Bridge unchanged direct line mass to fabrication sensitivities without editing the live model."""
import math,json
from calculate import metadata,read,save,cuts,BASE,OUT,GE,mech,STUDY
from math import pi

def run(legs,cages):
    records=[]
    lines=[]
    ref=read(OUT/'Summary.csv')
    weights=read(BASE/'Build/Weights.csv')
    lighter=read(OUT/'Lighter.csv')
    basic=next(r for r in lighter if int(r['web_mm'])==50)
    base=float(weights[0]['dead_kN'])
    for row,wgt in zip(ref,weights,strict=True):
        m=row['layout']
        assert m==wgt['layout']
        model=json.loads((STUDY/m/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        frames={r['object']:r for r in model['frames'] if r['category']=='BRACE'}
        active=[a for a in legs if a['layout']==m]
        col={r['column'] for r in active if r['role']=='Column'}
        assert len(col)==int(row['columns'])
        cut=sum(cages[k]['stock_reserve_kN'] for k in col)
        host=chs=clear=0.
        for a in active:
            b=frames[a['brace']]
            p=b['properties']
            unit=p['A']*p['weight']
            load=unit*b['length']
            g=mech.trial.geometry(650,70,150) if a['role']=='Column' else mech.trial.geometry(300,400,500)
            if a['mode']=='CHS':
                chs+=load
                clear+=unit*g['free_CHS_mm']/1000
            else:
                host+=load
                assert p['section']=='400*400*20 SHS'
            lines.append(dict(layout=m,source=b['object'],mode=a['mode'],host_node_i=b['nodes'][0],
                host_node_j=b['nodes'][1],leg_foot=a['foot'],leg_apex=a['apex'],role=a['role'],
                section_label=p['section'],length_m=b['length'],kg_equiv_per_m=unit*1000/9.81,
                line_kN=load,available_mm=g['pin_span_mm'],free_chs_mm=g['free_CHS_mm'] if a['mode']=='CHS' else '',
                status='FVD placeholder only' if a['mode']=='FVD' else 'Ideal CHS line'))
        add=float(row['added_kN'])
        diff=float(wgt['dead_kN'])-base-add-chs-host
        assert abs(diff)<1e-5,(m,diff)
        nb=int(row['bays'])
        # Do not subtract the supplier's unknown device or stub mass. Keep the complete fitting allowances.
        saving=float(basic['saved_kN'])*nb
        records.append(dict(layout=m,base_M0_kN=base,CHS_lines_kN=chs,FVD_placeholder_kN=host,
            stock_added_kN=add,of_which_fittings_kN=170*nb,actual_dead_kN=float(wgt['dead_kN']),
            residual_kN=diff,boring_reserve_kN=cut,net_added_kN=add-cut,light_reduction_kN=saving,
            net_light_added_kN=add-cut-saving,CHS_free_length_only_kN=clear,CHS_length_difference_kN=chs-clear,
            FVD_supplier_required=int(row['FVD_legs']),decision='HOLD'))
    assert len(records)==7 and len(lines)==376
    save('MassLedger',records)
    save('LineWeights',lines)
    return records
def fittings():
    # Geometric takeoff only. No credit for voids in the receiver seats.
    rows=[]
    for name,d,b,t in [('stack',260,480,[48,84,90,84,90,84,48]),('fork',320,465,[139,254,139])]:
        shaft=sum(t)+3*(len(t)-1)+40
        lug=(540*b-pi*(d+1)**2/4)*sum(t)*GE*1e-9
        pin=pi*d*d/4*shaft*GE*1e-9
        caps=2*pi*((d+80)**2-d**2)/4*20*GE*1e-9
        heel=2*.39*.56*.44*GE
        keys=4*pi*.18**2/4*.56*GE
        tip=lug+pin+caps
        rows.append(dict(geometry=name,pin_mm=d,stack_mm=shaft,plate_kN=lug,pin_kN=pin,retainer_kN=caps,
            two_heel_blocks_kN=heel,four_keys_kN=keys,apex_allowance_kN=40,
            unallocated_apex_kN=40-tip,heel_allowance_kN=45,unallocated_heel_kN=45-tip-heel-keys,
            status='Supplier takeoff required'))
    save('Fittings',rows)
if __name__=='__main__':
    ids,legs=metadata()
    src=BASE/'Frame'
    if not (src/'Columns.csv').is_file():raise FileNotFoundError('Run direct frame sizing before final ledger')
    run(legs,cuts(src)[1]);fittings()
