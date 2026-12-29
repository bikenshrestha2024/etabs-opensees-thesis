"""Run from the repository root against the sibling Study39 working data."""
from review39_common import *

import re, runpy, zipfile
from dataclasses import replace
sys.path.insert(0,str(repo))
from tools.preview50_wall import trial_ifc as old
def parse(f):
    parts=dict(re.findall(r'^#(\d+)=(.*?);$',f.read_text(),re.M))
    def refs(i):return re.findall(r'#(\d+)',parts[i])
    def solid(i):
        profile,pos,axis=refs(i)
        assert parts[i].startswith('IFCEXTRUDEDAREASOLID(')and parts[profile].startswith('IFCRECTANGLEPROFILEDEF(')
        origin,z,x=refs(pos)
        vector=lambda id:tuple(map(float,parts[id].split('((')[1].split('))')[0].split(',')))
        assert vector(z)==vector(axis)==(0,0,1)
        L,t=map(float,parts[profile][:-1].split(',')[-2:])
        if L<t:L,t,x=t,L,(-vector(x)[1],vector(x)[0],0)
        else:x=vector(x)
        return L,t,float(parts[i].split(',')[-1][:-1]),vector(origin),x
    pairs={}
    for i,desc in parts.items():
        if not desc.startswith(('IFCPLATE(','IFCWALL(')):continue
        a,b=desc.split("'")[1],desc.split("'")[-2]
        role,pier=b.split('-',1)
        assert len(a)==22 and role in ('W','P') and (role,pier)not in pairs
        _,place,shape=refs(i)
        rep,=refs(shape)
        pairs[role,pier]=a,[solid(k)for k in refs(rep)[1:]],refs(place)[0]
    assert len(pairs)==450 and len({v[0]for v in pairs.values()})==450
    return pairs
assert sha(old.EXPORTER)=='99b28e374f0e26ee9d44f070613d52c62b3a92508d20a0d377ed180c843e6252'
lib=runpy.run_path(str(old.EXPORTER))
geo=lib['read_snapshot']()
outifc=study/'Coordination'
outifc.mkdir(exist_ok=True)
index=[];identities=set();mapping=[]
for name in names:
    tag='U55R39_'+name
    cfg=read(root/'Inputs'/name/cfgfile)
    receipt=read(root/'Build'/('Built'+name+'.json'))
    assert read(root/'Cases'/name/cfgfile)==cfg and sha(root/'Cases'/name/model)==receipt['model_sha256']
    trial=old._model(lib,tag,1798480200)
    results={};plates=[]
    for part in lib['parts'](geo,name,[55]*25,plates):
        if part.kind=='BEAM':
            k=part.key[5:]
            w,d=cfg['beam_widths_mm'][k],cfg['beam_depths_mm'][k]
            (body,)=part.bodies
            x,y,z=body.centre
            dx,dy,dz=body.size
            level=z+dz/2
            assert math.isclose(level,trial.level_z[part.level])
            assert max(dx,dy)==6
            size=(6.,w/1000,d/1000) if dx>dy else (w/1000,6.,d/1000)
            part=replace(part,section='x'.join(str(round(v*1000))for v in size)+' mm XYZ',bodies=(lib['r'].box((x,y,level-d/2000),size),))
            results[part.key]=dict(storey=part.level,level_m=level,b_mm=w,h_mm=d,global_id=trial.add(part))
            if w>=1168:mapping.append(dict(layout=name,beam=k,**results[part.key]))
        else:
            if part.kind=='COUPLING':assert part.bodies[0].size[2]==1.5
            trial.add(part)
    expected=collections.Counter(lib['r'].FIXED_COUNTS)
    expected.update(BRACE=receipt['CHS'],FVD=receipt['FVD'])
    text=old._finish(trial).replace("'"+tag+"'","'"+tag+" COORDINATION ONLY'")
    assert len(results)==750 and len(plates)==225
    ids=old._verify(text,results,trial,expected)
    assert identities.isdisjoint(ids)
    identities.update(ids)
    target=outifc/(tag+'.ifc')
    emit(target,text)
    vol=0
    pairs=parse(target)
    for r in plates:
        _,[(L,t,H,orig,x)],lv=pairs['P',r['pier']]
        _,skins,lv2=pairs['W',r['pier']]
        assert lv==lv2 and t==.055 and len(skins)==2 and math.isclose(H,r['height_mm']/1000) and math.isclose(L,r['width_mm']/1000)
        offsets=[]
        for ll,tc,hh,pos,ax in skins:
            assert ll==L and H==hh and ax==x and abs(tc*2+t-.600)<1e-7
            dx,dy,dz=[a-b for a,b in zip(pos,orig)]
            assert dz==0 and abs(dx*x[0]+dy*x[1])<1e-7
            offsets.append(round(1000*(-dx*x[1]+dy*x[0]),5))
        assert sorted(offsets)==[-163.75,163.75]
        vol+=L*t*H
    assert math.isclose(vol,186.252)
    index.append(dict(layout=name,file=target.name,sha256=sha(target),model_sha256=receipt['model_sha256'],products=len(ids),piers=225,skins=450,headers_mm=1500,steel_m3=round(vol,4),FVD=receipt['FVD'],CHS=receipt['CHS'],status='COORDINATION ONLY'))
    save(rel/'PlateGeometry.csv',plates)
    print(name,len(ids),flush=True)
save(rel/'IFC39.csv',index)
save(rel/'ReceiverIFC.csv',mapping)
with zipfile.ZipFile(study/'U55R39_IFC.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as arc:
    for item in index:arc.write(outifc/item['file'],item['file'])
    arc.write(rel/'IFC39.csv','IFC39.csv')
    arc.writestr('README.txt','Coordination geometry only. D1500 unplated headers. The deeper coupling option and revised anchorage are excluded. No connection or cage solids. FVD axes are illustrative. No construction use.')
