"""Hold only the running Depth650 workers if the system drive is almost full."""
import json
from pathlib import Path
import shutil
import sys
import time
sys.path.insert(0,str(Path.cwd()))
from components.nonlinear_time_history.pilot_control import read_status,request_pause

cases=Path(__file__).resolve().parents[1]/"Cases"
base=cases/"Nonlinear_Queue"/"20261227_182601"
held={}

def protect():
    while True:
        data=json.loads((base/"Status.json").read_bytes())
        free=shutil.disk_usage(cases).free/2**30
        if free<2.5:
            for job in data["jobs"]:
                if job["status"]!="RUNNING":continue
                try:
                    path=Path(job["log"])
                    with path.open(encoding="utf8",errors="replace") as f:
                        runs=[Path(x[9:].strip()) for x in f.read(50000).splitlines() if x.startswith("[OUTPUT] ")]
                    if len(runs)!=1 or not runs[0].resolve().is_relative_to((cases/job["layout"]).resolve()):continue
                    folder=runs[0]/"Control"
                    info=read_status(folder)
                    if info.get("live") and not info.get("pause_requested") and not (folder/"PAUSE").exists() and folder not in held:
                        request_pause(folder,True,run_id=info["run_id"])
                        held[folder]=(info["run_id"],(folder/"PAUSE").stat().st_mtime_ns)
                        print(time.ctime(),"LOW SPACE PAUSE",job["layout"],free,flush=True)
                except (ValueError,OSError,KeyError) as exc:print(type(exc).__name__,flush=True)
        elif free>=5 and held:
            for folder,(rid,stamp) in list(held.items()):
                try:
                    marker=folder/"PAUSE"
                    if marker.exists() and marker.stat().st_mtime_ns==stamp:
                        request_pause(folder,False,run_id=rid)
                        print(time.ctime(),"RESUME",rid,free,flush=True)
                    del held[folder]
                except (OSError,KeyError,ValueError):pass
        if data["status"] not in {"RUNNING","LOW_SPACE"}:return
        time.sleep(15)

if __name__=="__main__":protect()
