"""Reconcile saved host envelopes and schedule records without running solvers."""
from mass import *
def csvrows(name):return read(ROOT/(name+'.csv'))
def metrics(records,items):
    return {k:max(float(r[k])for r in records)for k in items.split()}
def run():
    assert __debug__
    for key in ('Summary','Mass'):assert sha(ROOT/f'{key}.csv')==sha(ROOT/f'{key}Height.csv')
    out=[]
    for receipt in csvrows('Receipts'):
        layout=receipt['layout']
        assert sha(BASE/'Cases'/layout/'OpenSees_Complete_Model_Data_V118.json')==receipt['model_sha256']
        assert sha(BASE/'Cases'/layout/'OpenSees_Complete_Model_Config_V118.json')==receipt['config_sha256']
        q,=[r for r in csvrows('WeightAudit')if r['layout']==layout]
        assert abs(float(q['gross_receiver_kN'])-float(receipt['receiver_kN']))<1.e-6
        if layout=='M0':assert int(receipt['arms'])==0;continue
        schedule=[r for r in csvrows('AssignedPerforations')if r['layout']==layout]
        col=csvrows('HostColumn_'+layout)
        w=csvrows('HostWall_'+layout)
        assert len(col)==37*int(receipt['receivers']) and len(w)==37*int(receipt['wall_legs'])
        pad=[r for r in csvrows('AdverseGuides')if r['layout']==layout and float(r['pad_variation'])==.05 and float(r['upper_over_lower'])==.5]
        values={f'pad_{tag}':max(float(r['DCR30'])for r in pad if r['trial']==tag)for tag in ('limited','backup','fault')}
        for tag in sorted({r['schedule']for r in schedule}):
            active=[r for r in schedule if r['schedule']==tag]
            assert len(active)==int(receipt['receivers'])
            folder=BASE/'Frame'/'Common'/tag
            assert {r['schedule_sha256']for r in active}=={sha(folder/'ColumnConfinement.csv')}
            assert {r['coordinates_sha256']for r in active}=={sha(folder/'ColumnCoordinates.csv')}
            row=dict(layout=layout,schedule=tag,stations=len(active),min_interrupted_ties=sum(int(r['min_intercepted_hoop_planes'])for r in active),
                **{f'cage_{k}':sum(1 for r in active if r['cage']==k)for k in 'ABCD'},
                **metrics(active,'added_PM30_bound added_PM_exp30_ULS_bound added_PM_exp30_bound'),
                over_exp30=sum(float(r['added_PM_exp30_bound'])>1 for r in active),
                **metrics(col,'side_equal30'),**metrics(w,'combined_vm full_steel_vm'),**values,approved=False)
            out.append(row)
    assert len(out)==12
    for key in sorted({r['schedule']for r in out}):
        rs=[r for r in out if r['schedule']==key]
        summary=[sum(r[k]for r in rs)for k in ('cage_A','cage_B','cage_C','cage_D','min_interrupted_ties','over_exp30')]
        print(key,summary,max(r['added_PM30_bound']for r in rs),max(r['added_PM_exp30_bound']for r in rs))
    save('ScheduleChecks',out)
if __name__=='__main__':run()
