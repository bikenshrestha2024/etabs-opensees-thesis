"""Offline recovery from a finished, hash-matched Studio M5 ULS spectrum."""
import csv, ctypes, hashlib, json, os, shutil, sys, time
from pathlib import Path
import psutil
if not __debug__:
    raise RuntimeError("Enable assertions")
for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
sys.path.insert(0,str(Path.cwd()))
from tools.preview50_wall import recover as rc
from components.ui import plate_batch as batch

def memory():
    class Mem(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ('phys','free','commit','commitFree','virt','vfree','extended')]
    m=Mem();m.size=ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    ram,head,disk=[round(t/2**30,4)for t in [m.free,m.commitFree,shutil.disk_usage('.').free]]
    print('Available RAM, commit, disk (GiB)',ram,head,disk,flush=True)
    if ram<4.25 or head<5 or disk<18: raise SystemExit(2)

def main(key, dest):
    assert rc._sha(Path(rc.__file__))=='790d1e5edc0a4c036d1ced7c28ac3ece773a6f449a88dcd00e413a59cc9edb32'
    schedule, model, config={
        'L5R40':([55]*5+[36]*20,'a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0','9de742a2fb7829ad202bb0c993e1bf42951acfaa6a879f449c3992a6eb673497'),
        'U55R39':([55]*25,'80165bc0a07cc0f4de0f85a740d4a1e6b9da0a1bfb23152896c235996cef07fe','2b8f7e36b87756d56908a8b6d278d8f901593339f25f51adaf58f0a4c381b670'),
        'C36R40':([36]*25,'a7d57acecf3a4278ede51d0fbc09fd76ce78e4d144a23da462da14f2bead9918','301795b5afd8f10c93a523346aa74b0816fe845da44e524d9e828ff7509e2729')
    }[key]
    home=batch.locate()
    m,logs,_=batch.paths(home,key)
    assert not dest.exists() and not dest.resolve().is_relative_to(m.resolve())
    def guard():
        assert batch.snapshot(home,key)[1]=='Complete'
        assert not (m/'Build/Elastic.lock').exists()
        for phase,count in [('baseline',3),('spectrum',5)]:
            f=logs/(phase+'Receipt.json')
            receipt=rc._json(f)
            assert receipt['status']=='FINISHED' and receipt['model_sha256']==model and receipt['config_sha256']==config
            assert len(receipt['jobs'])==count and all(q['status']=='DONE'for q in receipt['jobs'])
            assert Path(receipt['export']).resolve()==(m/'Cases/M5').resolve()
        return [rc._sha(logs/(s+'Receipt.json')) for s in ['baseline','spectrum']]
    before=guard()
    for i in range(3):
        if i: time.sleep(15)
        memory()
    assert before==guard()
    # Translate the build receipt field name for recover._layout only in this process.
    old=rc._json
    def read(path):
        data=old(path)
        if path==m/'Build/BuiltM5.json':
            assert data['model_sha256']==model and data['config_sha256']==config
            assert data.get('config',config)==config
            return dict(data,config=config)
        return data
    rc._json=read
    rc.PLATES=schedule
    lines,sources=rc._layout(m,'M5',['ULS'])
    assert len(lines)==450 and len(sources)==6 and before==guard()
    assert {s['model_sha256'] for s in sources}=={model}
    dest.mkdir(parents=True)
    for name,records in [('WallLines',lines),('Sources',sources)]:
        with (dest/(name+'.csv')).open('x',encoding='utf8',newline='') as fp:
            w=csv.DictWriter(fp,fieldnames=records[0],lineterminator='\n')
            w.writeheader()
            w.writerows(records)
    print(key,len(lines),len(sources),before)

if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]))
