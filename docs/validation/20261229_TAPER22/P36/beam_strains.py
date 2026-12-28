"""Trace completed Depth650 beam bar envelopes without loading the solver or member histories."""
import csv
import ctypes
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys

for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name] = "1"
if os.name == "nt" and not ctypes.WinDLL("kernel32").SetPriorityClass(ctypes.c_void_p(-1), 0x4000):
    raise OSError("Could not lower priority")
import numpy as np


def js(p):
    return json.loads(p.read_bytes())


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(folder, hashes):
    """One observed peak over all eight monitored bar fibers per segment."""
    root = folder.parent.parent
    case = root.name.split("_")[0]
    index = js(folder / "Full_Recorder_Index.json")
    card = js(folder / "Designed_Reinforcement_In_Model.json")
    summary = js(folder / "Case_Summary.json")
    done = js(root / "Completed.json")
    gate = summary["completion_gate"]
    assert done["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
    assert done["model_sha256"] == summary["model_sha256"]
    assert done["summary"]["cases"][0]["record_sha256"] == summary["record_sha256"]
    assert gate["accepted_channels_finite"] and gate["accepted_states"] == index["samples"]
    assert abs(gate["requested_duration_s"] - gate["achieved_time_s"]) < 1e-7
    assert abs(index["through_s"] - gate["achieved_time_s"]) < 1e-7
    assert summary["orientation"] == folder.name
    fy, E = card["steel_fy_MPa"], card["steel_E_MPa"]
    assert np.allclose(card["steel_law"][1:3], [fy*1000, E*1000])
    assert card["steel_law"][0] == "Steel02" and fy == 550
    base = dict(run=root.name, layout=case, earthquake=summary["pair_id"], direction=folder.name,
                start_s=summary["record_start_s"], duration_s=gate["achieved_time_s"])
    files = sorted((r for r in index["native"] if r["file"].startswith("Beam_Peak_Bar_")),
                   key=lambda r:r["file"])
    assert len(files) == 8
    tags, members = files[0]["tags"], files[0]["source"]
    count = len(tags)
    assert len(set(tags)) == count == 3300 and len(set(members)) == 750
    peaks, first, labels = [], [], []
    for rec in files:
        assert rec["tags"] == tags and rec["source"] == members
        assert rec["channels"] == ["bar_stress_kN_m2", "bar_strain"]
        assert rec["request"][-2] == card["bar_material_tag"]
        f = folder / rec["file"]
        z = np.loadtxt(f)
        assert z.shape == (3, 2*count) and np.isfinite(z).all()
        peak = z.reshape(3, count, 2)[:, :, 1]
        assert np.allclose(np.maximum(abs(peak[0]), abs(peak[1])), peak[2])
        peaks.append(peak)
        first.append(np.loadtxt(str(f)+".first_time").reshape(count,2)[:,1])
        labels.append(f.stem.removeprefix("Beam_Peak_Bar_").split("_"))
    peaks = np.array(peaks)
    t_first = np.fmin.reduce(first)
    state = {}
    with (folder/"Member_States.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["category"] == "BEAM":
                state[int(row["element"])] = row
    assert set(state) == set(tags)
    hashes.append(base | dict(model_sha256=summary["model_sha256"], record_sha256=summary["record_sha256"],
                 design_sha256=card["design_sha256"], beam_axial=done["beam_axial"],
                 Fy_MPa=fy, E_MPa=E, active_states=index["samples"],
                 **{k:digest(folder/k) for k in ["Full_Recorder_Index.json","Designed_Reinforcement_In_Model.json",
                    "Member_States.csv", *[x["file"]+ext for x in files for ext in ("",".first_time")]]}))
    for i, tag in enumerate(tags):
        p, r = peaks[:, :, i], state[tag]
        hi, lo = int(p[:,1].argmax()), int(p[:,0].argmin())
        max_e, min_e = p[hi,1], p[lo,0]
        j = hi if max_e >= -min_e else lo
        signed_e = max_e if j == hi and max_e >= -min_e else min_e
        ratio = abs(signed_e)/(fy/E)
        end, bar = labels[j]
        y = r["state"]
        assert str(members[i]) == r["member"] and int(r["storey"]) == index["storey_of"][str(tag)]+1
        assert abs(float(r["yield_ratio"])-ratio) <= max(1e-8, 6e-6*ratio)
        yield base | dict(storey=int(r["storey"]), member=members[i], element=tag,
                          end=end, bar=bar, signed_peak_strain=signed_e, yield_strain=fy/E,
                          yield_ratio=ratio, state=y, max_strain=max_e, max_at="_".join(labels[hi]),
                          min_strain=min_e, min_at="_".join(labels[lo]),
                          first_yield_before_s="" if np.isnan(t_first[i]) else t_first[i],
                          section=card["frame_section"][str(tag-index["frame_tag_base"])])


def save(path, seq):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(seq[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(seq)


def main(cases, out):
    if not __debug__ or out.is_relative_to(cases):
        raise ValueError("Use assertions and a separate destination")
    out.mkdir(exist_ok=True, parents=True)
    complete = sorted(cases.glob("M*/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/Completed.json"))
    assert complete
    hashes, summary = [], []
    with (out/"BeamStrains.csv.gz").open("wb") as data, \
            gzip.GzipFile(filename="BeamStrains.csv", fileobj=data, mode="wb", compresslevel=3, mtime=0) as gz, \
            io.TextIOWrapper(gz, encoding="utf-8-sig", newline="") as f:
        for p in complete:
            folder = p.parent / "NONLINEAR_RC" / js(p)["orientation"]
            local = list(rows(folder, hashes))
            if not summary:
                wr = csv.DictWriter(f, fieldnames=list(local[0]), lineterminator="\n")
                wr.writeheader()
            wr.writerows(local)
            peak = max(local, key=lambda r:r["yield_ratio"])
            yielded = [r for r in local if r["yield_ratio"] >= 1.]
            summary.append(peak | dict(segments=len(local), segments_at_yield_or_above=len(yielded),
                         beams_at_yield_or_above=len({r["member"] for r in yielded})))
            print(peak["run"], peak["member"], peak["element"], peak["yield_ratio"], len(yielded))
    save(out/"BeamWindows.csv", summary)
    save(out/"BeamSources.csv", hashes)


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
