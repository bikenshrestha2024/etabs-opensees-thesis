"""Build Studio impact and receiver tables from verified local review inputs."""
from pathlib import Path
import io,sys,csv,hashlib,json
from collections import Counter
def read(path):
    with path.open(encoding='utf-8-sig',newline='')as fp:return list(csv.DictReader(fp))
def write(path,records):
    with path.open('x',encoding='utf8',newline='')as fp:
        w=csv.DictWriter(fp,fieldnames=list(records[0]),lineterminator='\n')
        w.writeheader();w.writerows(records)
def build(prior,folder,study):
    sys.path.insert(0,str(Path.cwd()))
    from components.ui.plate_comparison import impact_rows
    members=('Beam','Column','Shear wall','Coupling beam','Steel plate','Brace','FVD')
    tags=['C36R40','L5R40','U55R39']
    checked=read(folder/'ReviewChecks.csv')
    old=read(prior/'ReviewChecks.csv')
    assert checked[:len(old)]==old and checked[len(old):]==read(folder/'NewChecks.csv')
    sizing=read(prior/'Sizing.csv')
    for i,r in enumerate(checked[len(old):],len(old)+2):
        loc=' '.join(filter(None,[r['earthquake'],r['direction'],'part '+r['part'],'floor '+r['storey'] if r['storey'] else '',r['object']]))
        sizing.append(dict(model='P36',layout=r['layout'],method='NLTHA',member=r['member'],check=r['check'],
            status=r['status'],ratio=r['ratio'],location=loc,source='REVIEW_42/ReviewChecks.csv #'+str(i),
            action=r['role']+' | '+r['remark'],model_sha256=r['model_sha256']))
    write(folder/'Sizing.csv',sizing)
    impact=[]
    def add(k,m,method,axis,member,check,ratio,status,loc,note):
        assert member in members and status
        impact.append(dict(study=k,layout=m,method=method,axis=axis,member=member,check=check,
            ratio=ratio,status=status,location=loc,basis=note or 'Model-specific screen'))
    width=[]
    for k in tags:
        for r in read(study/'Components'/k/'Peaks.csv'):
            status={'WITHIN REFERENCE':'REFERENCE','ABOVE REFERENCE':'REVIEW'}.get(r['status'],r['status'])
            loc=' / '.join(filter(None,(r['object'],r['location'])))
            note=r['basis']
            if r['method']=='Gravity' and r['member'] in ('Steel plate','Shear wall'):
                note='Gravity layer actions are archived separately. No combined D/C in this screen.'
            add(k,r['layout'],r['method'],'',r['member'],r['check'],r['peak'],status,loc,note)
        width+=read(study/'Components'/k/'Width.csv')
    write(folder/'ReceiverWidths.csv',width)
    models=read(folder/'MatchedModels.csv')
    data={(r['study'],r['layout']):r for r in models}
    cases=[]
    for r in checked:
        if r['earthquake']!='Kocaeli':continue
        cases.append((r['layout'],r['direction']))
        st={'N/A':'NA','NO DATA':'MISSING'}.get(r['status'],r['status'])
        if r['role']=='Comparison' and r['ratio']:
            st='REFERENCE' if float(r['ratio'])<=1 else 'REVIEW'
        name=' / '.join(x for x in ('S'+r['storey'] if r['storey'] else '',r['object']) if x)
        add('P36',r['layout'],'NLTHA',r['direction'],r['member'],r['check'],r['ratio'],st,name,r['basis'] or r['remark'])
    def pending(key,m,axis):
        item=data['L5R40' if key=='P36' else key,m]
        for member in members:
            absent=member in ('Brace','FVD') and item['CHS' if member=='Brace' else 'FVD']=='0'
            add(key,m,'NLTHA',axis,member,'Installation' if absent else 'Kocaeli interval','',
                'NA' if absent else 'PENDING','','Absent in this layout' if absent else 'No verified result in this review')
    for k,m in data:
        for axis in ('XY','YX'):pending(k,m,axis)
    for a in range(7):
        for axis in ('XY','YX'):
            m='M'+str(a)
            if (m,axis) not in cases:pending('P36',m,axis)
    assert len(list(impact_rows(impact)))==len(impact)
    assert len({tuple(r[k] for k in ('study','layout','method','axis','member','check'))for r in impact})==len(impact)
    write(folder/'Impact.csv',impact)
    print('Sizing',len(sizing),'Impact',len(impact),Counter(r['status'] for r in impact))
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
