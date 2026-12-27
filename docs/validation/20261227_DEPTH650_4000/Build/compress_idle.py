"""Lossless, low-priority compression of inactive analysis artifacts, only in outputs."""
import json
import os
from pathlib import Path
import shutil
import sys
import time
sys.path.insert(0,str(Path.cwd()))
from components.shared import disk_space as disk

here=Path(__file__).resolve().parent
study=here.parent
root=study.parent
safe={'.bin','.csv','.dat','.f32','.f64','.json','.jsonl','.log','.md','.npz','.out','.txt','.tsv','.xml','.html','.tcl','.npy','.vtk','.vtu','.yaml','.yml','.svg','.ifc'}
def main():
    if root != Path.cwd().parent/'outputs' or study.name!='Depth650_4000' or not disk.AVAILABLE:
        raise RuntimeError("Unexpected output location or unsupported filesystem")
    import psutil
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    cutoff=time.time()-3600
    # Reuse the project compressor's SHA-256 and time verification on each batch.
    orig=disk.candidates
    totals=dict(files=0,saved=0,errors=0,finished=False)
    first=['TransferCheck','NBC105_Studio_Linear_Verification','SLS13_Review','SizeInv','HierarchyCheck',
           'Slab_Transfer_550','Export5_ULS_Kobe_Full_Pilot','Export5_RC_Detailing','NET20_406']
    omit={'Cases','Nonlinear_Queue','Control','Build','Review','.git','.venv','__pycache__'}
    folders=[root/name for name in first]+[d for d in root.iterdir() if d.is_dir() and d!=study and d.name not in first]
    folders += [d for d in study.iterdir() if d.is_dir() and d.name not in omit]
    for directory in folders:
        if not directory.is_dir() or disk._linked(directory) or directory.resolve()!=directory or directory==study:
            continue
        try:
            paths=[p for p in orig(directory,until=cutoff,skip={'.git','.venv','Control','Nonlinear_Queue'})
                   if p.suffix.lower() in safe and p.stat().st_nlink==1 and p.resolve().is_relative_to(directory)]
            paths.sort(key=lambda p: -p.stat().st_size)
            for i in range(0,len(paths),50):
                pending=paths[i:i+50]
                if (here/'StopCompression').exists():return
                disk.candidates=lambda *a,**kw: [p for p in pending if p.stat().st_mtime < cutoff and not disk._linked(p)]
                try:
                    stats=disk.compress(directory)
                    totals['files']+=stats['files']
                    totals['saved']+=stats['bytes_before']-stats['bytes_after']
                except OSError as err:
                    totals['errors']+=1
                    print(directory.name,type(err).__name__,str(err)[:180],flush=True)
                    if 'changed' in str(err): raise RuntimeError('File changed during compression') from err
                finally:
                    disk.candidates=orig
                (here/'ColdStorage.json').write_text(json.dumps(totals)+'\n',encoding='utf8')
            if paths:print(directory.name,len(paths),totals,flush=True)
        except OSError as err:
            totals['errors']+=1
            print(directory.name,type(err).__name__,flush=True)
    totals['finished']=True
    (here/'ColdStorage.json').write_text(json.dumps(totals)+'\n',encoding='utf8')
    print(totals,flush=True)

if __name__=='__main__':main()
