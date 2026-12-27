"""Verify each registered bidirectional pair. This script never starts NLTHA."""
from pathlib import Path
import sys,csv,hashlib
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from components.model.common_sections import CURRENT_STUDY,case_differences
from components.ui.opensees_studio_inputs import _linked_motions
from components.ui.opensees_studio_case import load_case
from components.nonlinear_time_history.peak_window import peak_window
from components.inputs.records import _read_peer_text_record

def _plan(study,out):
    if study.name != CURRENT_STUDY:
        raise ValueError("Select the current study")
    rows=[]
    for i in range(7):
        m=f"M{i}"
        if case_differences(study/m):
            raise ValueError("Sections changed in "+m)
        recs=_linked_motions(load_case(study/m))
        if len(recs)!=16:
            raise ValueError("Missing motion components for "+m)
        for a,b in zip(recs[::2],recs[1::2],strict=True):
            rec=[]
            for d in (a,b):
                src=Path(d["source"])
                if hashlib.sha256(src.read_bytes()).hexdigest()!=d["source_sha256"]:
                    raise ValueError(d["event"]+" changed")
                y,dt,units=_read_peer_text_record(src)[:3]
                if len(y)!=int(d["npts"]) or abs(float(d["dt"])-dt)>1.e-9:
                    raise ValueError("Incorrect record length or step")
                rec.append((y,dt,units))
            w=peak_window(rec)
            start=w["start_s"]
            end=round(start+w["duration_s"],9)
            if not all(start <= t <= end for t in w["peak_s"]):
                raise ValueError("Window misses a peak")
            end_times=[float(d["duration"]) for d in (a,b)]
            rows.append(dict(layout=m,event=a["event"],pga_A_g=w["peak_g"][0],pga_B_g=w["peak_g"][1],
                             t_A_s=w["peak_s"][0],t_B_s=w["peak_s"][1],window_start_s=start,
                             window_end_s=end,dt_record_s=w.get("dt_s",dt),duration_A_s=end_times[0],
                             duration_B_s=end_times[1],samples_A=a["npts"],samples_B=b["npts"],
                             A_sha256=a["source_sha256"],B_sha256=b["source_sha256"],
                             end_check="match" if end_times[0]==end_times[1] else "review final sample",
                             status="INPUTS ONLY - HOLD"))
    if len(rows)!=56 or len({(r['event'],r['A_sha256'],r['B_sha256']) for r in rows})!=8:
        raise ValueError("Layouts do not share all eight input pairs")
    with out.open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print('Paired inputs only',len(rows))
if __name__=='__main__':
    _plan(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
