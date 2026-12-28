"""Map each stud to shell quadrant weights. Exclude duplicate upper edges. [REF Plate/README.md]"""
from mass import read,save,here,ref,np,json
from collections import defaultdict
def mapping(model):
    m=json.loads(model.read_bytes());groups=defaultdict(list)
    for r in m['shells']:
        if r['category']!='SHEAR WALL' or r['properties'].get('steel_plate_m')!=.036:continue
        xyz=np.round([[v*1e3 for v in m['nodes'][str(t)][:3]] for t in r['nodes']]).astype(int)
        i=0 if np.ptp(xyz[:,1])==0 else 1
        groups['XY'[i]+str(xyz[0,1-i]//1000),min(xyz[:,2])].append((r['object'],tuple(r['nodes']),tuple(xyz[:,i]),tuple(xyz[:,2])))
    return groups
def run():
    source='OpenSees_Complete_Model_Data_V118.json'
    groups=mapping(ref/'U800/M0'/source)
    masks={r['pier']:r for r in read(here/'Grid.csv')}
    output=[];nodes=[]
    for r in read(here/'Mass.csv'):
        key=r['pier'];line,band,span=key.split('_')
        base=3800*(int(r['floor'])-1);x0=int(span[1:].split('-')[0])*1000
        g=masks[key]
        a=np.array([[list(row) for row in g[k].split()] for k in ('minus','plus')])=='1'
        x=np.array(g['x_mm'].split(),int)[a.nonzero()[2]]+x0
        z=np.array(g['z_mm'].split(),int)[a.nonzero()[1]]+base
        acc=np.zeros(len(x),int)
        weight=float(r['net_kN'])/len(x)
        forces=defaultdict(float)
        for obj,ids,xx,zz in groups[line,base]:
            match=(x>=min(xx))&(x<max(xx))&(z>=min(zz))&(z<max(zz))
            if not np.any(match):continue
            acc+=match
            t=weight*match.sum()
            output.append(dict(pier=key,object=obj,nodes=' '.join(map(str,ids)),shanks=int(match.sum()),net_kN=t))
            for i,u,v in zip(ids,xx,zz):
                forces[i]+=sum((1-abs(x[match]-u)/np.ptp(xx))*(1-abs(z[match]-v)/np.ptp(zz)))*weight
        assert np.all(acc==1) and len(x)==int(r['shanks'])
        assert abs(sum(forces.values())-float(r['net_kN']))<1e-8
        for node,t in forces.items():
            if t>1e-10:nodes.append(dict(pier=key,node=node,net_kN=t))
    save('ShellMass',output);save('NodeMass',nodes)
    print(len(output),len(nodes),sum(j['net_kN']for j in nodes),flush=True)
    for i in range(1,7):
        assert groups==mapping(ref/f'U800/M{i}'/source),i
    print('Seven identical shell maps')
if __name__=='__main__':run()
