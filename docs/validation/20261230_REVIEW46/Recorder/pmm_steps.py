"""Opt-in future M5 diagnostics only. No solver imports, process hooks or launch paths."""
from pathlib import Path
import csv
import hashlib
import json
import math
import numpy as np


COUNT = 450
FIELDS = ["N_I_kN", "My_I_kNm", "Mz_I_kNm", "N_J_kN", "My_J_kNm", "Mz_J_kNm"]
SELECT = (0, 4, 5, 6, 10, 11)
WIDTH = 1 + COUNT * len(FIELDS)
SCHEMA = "M5-column-PMM-1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def context(root, job, inputs):
    """Check the actual generated model, element grouping and design before opening a stream."""
    plan = job["plan"]
    axis = plan["orientation"]
    case = root / "NONLINEAR_RC" / axis
    require(axis in ("XY", "YX") and job["layout"] == "M5" and plan["limit_state"] == "ULS"
            and plan["peak_window"] and plan["duration_s"] > 0 and plan["start_s"] >= 0
            and plan["tolerance"] == 1e-7 and plan["dt_s"] == .0025, "Unexpected M5 run")
    card = read(root / "Inputs.json")
    require(sha(root / "Inputs.json") == inputs and card["plan"] == plan, "Plan mismatch")
    setup = read(root / "Nonlinear_RC_Config.json")
    design = root / "Reinforcement_Design.json"
    schedule = read(design)
    require(sha(design) == setup["expected_reinforcement_sha256"], "Unbound schedule")
    require(all(card[k] == job[k] == schedule[k] for k in ("layout", "model_sha256", "config_sha256"))
            and job["plate_schedule_mm"] == schedule["plate_schedule_mm"]
            and job["frame_sha256"] == schedule["mechanical_frame_sha256"]
            and job["design_table_sha256"] == schedule["table_digest_sha256"], "Model mismatch")
    assignments = []
    for link in schedule["frame_map"]:
        if link["kind"] == "COLUMN":
            sid = link["matched_id"]
            require(schedule["sections"][sid]["kind"] == "COLUMN", "Invalid section")
            assignments.extend((100001 + i, str(link["member"]), sid) for i in link["indices"])
    assignments.sort()
    tags, names, _ = zip(*assignments)
    require(len(tags) == len(set(tags)) == len(set(names)) == COUNT, "Incomplete column roster")
    index = read(case / "Member_History_Index.json")
    group, = [g for g in index["groups"] if g["category"] == "COLUMN"]
    require(list(tags) == group["tags"] and list(names) == group["members"]
            and "Frame N is positive in tension" in index["sign"], "Wrong member mapping")
    return dict(job_sha256=hashlib.sha256(encode(job)).hexdigest(), inputs_sha256=inputs,
                design_sha256=setup["expected_reinforcement_sha256"], model_sha256=job["model_sha256"],
                member_index_sha256=sha(case / "Member_History_Index.json"), id=job["id"],
                orientation=axis, event=plan["event"], start_s=plan["start_s"],
                duration_s=plan["duration_s"], dt_s=plan["dt_s"]), assignments


def nodes(ops, tags):
    require(set(tags).issubset(set(ops.getEleTags())), "Missing column element")
    result = []
    for tag in tags:
        i, j = map(int, ops.eleNodes(tag))
        a, b = np.asarray([ops.nodeCoord(i), ops.nodeCoord(j)], float)
        require(a.shape == b.shape == (3,) and np.isfinite([a, b]).all()
                and np.allclose(a[:2], b[:2], rtol=0, atol=1e-6)
                and abs(a[2] - b[2]) > 1e-6, f"Invalid vertical column {tag}")
        result.append([i, j, float(a[2]), float(b[2])])
    return result


def valid_times(times, identity):
    require(len(times) >= 2 and times[0] == 0 and np.isfinite(times).all()
            and np.all(np.diff(times) > 0) and np.all(np.diff(times) <= identity["dt_s"] + 1e-8)
            and abs(times[-1] - identity["duration_s"]) < 1e-8, "Incomplete or skipped time")


class Recorder:
    """Read localForce once per column immediately after each SignedCuts capture."""
    def __init__(self, folder, job, inputs, piers):
        self.folder = Path(folder)
        self.identity, self.mapping = context(self.folder.parent, job, inputs)
        self.tags = [tag for tag, _, _ in self.mapping]
        self.p = piers
        self.nodes = nodes(piers.ops, self.tags)
        self.digest = hashlib.sha256()
        self.states = 0
        self.time = None
        self.receipt_sha256 = None
        self._row = np.empty(WIDTH, dtype="<f8")
        self._signed = None

    def __enter__(self):
        self.folder.mkdir()
        self.stream = (self.folder / "EndForces.f64").open("xb")
        return self

    def capture(self, time_s, signed):
        if self._signed is None:
            self._signed = signed
        require(signed is self._signed and signed.p is self.p
                and signed.states == self.p.samples == self.states + 1
                and signed.time == self.p.time_s == time_s == self.p.ops.getTime()
                and math.isfinite(time_s) and 0 <= time_s <= self.identity["duration_s"] + 1e-8
                and (time_s == 0 if not self.states else 0 < time_s-self.time <= self.identity["dt_s"]+1e-8),
                "Column capture must immediately follow a new accepted signed cut")
        query = self.p.ops.eleResponse
        forces = np.asarray([query(tag, "localForce") for tag in self.tags], float)
        require(forces.shape == (COUNT, 12) and np.isfinite(forces).all(), "Invalid localForce")
        require(np.allclose(forces[:, 0], -forces[:, 6], rtol=1e-9, atol=1e-6), "Column axial imbalance")
        self._row[0] = time_s
        self._row[1:].reshape(COUNT, 6)[:] = forces[:, SELECT]
        row = self._row.tobytes()
        require(self.stream.write(row) == len(row), "Short PMM write")
        self.digest.update(row)
        self.states += 1
        self.time = time_s

    def __exit__(self, error, *_):
        self.stream.close()
        if error is not None:
            return
        require(self.states > 1 and self.p.samples == self._signed.states == self.states
                and self.time == self._signed.time == self.p.time_s
                and abs(self.time-self.identity["duration_s"]) < 1e-8, "Unfinished PMM capture")
        size = self.states * WIDTH * 8
        require((self.folder / "EndForces.f64").stat().st_size == size, "Incomplete PMM payload")
        receipt = encode(dict(schema=SCHEMA, identity=self.identity, states=self.states,
                              bytes=size, sha256=self.digest.hexdigest(), columns=self.mapping,
                              nodes_I_J_zI_zJ_m=self.nodes, channels=FIELDS, clock="elapsed_s",
                              encoding="little-endian float64, time then column-major six-tuples per state",
                              convention="OpenSees localForce. Compression = N_I = -N_J. Moments unmodified."))
        with (self.folder / "Capture.json").open("xb") as f:
            require(f.write(receipt) == len(receipt), "Incomplete PMM receipt")
        self.receipt_sha256 = hashlib.sha256(receipt).hexdigest()


def _stream(folder, identity, mapping, clock, receipt_sha256):
    receipt = folder / "Capture.json"
    require(sha(receipt) == receipt_sha256, "PMM receipt mismatch")
    meta = read(receipt)
    size = 8 * WIDTH * len(clock)
    data = folder / "EndForces.f64"
    require(meta["schema"] == SCHEMA and meta["identity"] == identity
            and meta["channels"] == FIELDS and meta["columns"] == [list(a) for a in mapping]
            and len(meta["nodes_I_J_zI_zJ_m"]) == COUNT and meta["states"] == len(clock)
            and data.stat().st_size == meta["bytes"] == size and sha(data) == meta["sha256"],
            "Truncated, mismatched or altered PMM payload")
    valid_times(np.asarray(clock), identity)
    table = np.memmap(data, mode="r", dtype="<f8", shape=(len(clock), WIDTH))
    require(np.allclose(table[:, 0], clock, rtol=0, atol=1e-9), "PMM clock mismatch")
    valid_times(table[:, 0], identity)
    actions = table[:, 1:].reshape(-1, COUNT, 6)
    require(np.isfinite(actions).all()
            and np.allclose(actions[:, :, 0], -actions[:, :, 3], rtol=1e-9, atol=1e-6),
            "Invalid or unbalanced N")
    return meta, actions


def crosscheck(case, mapping, clock, actions):
    """Verify the entire axial trace, sparse native samples and all final end tuples."""
    tags, names, _ = zip(*mapping)
    full = read(case / "Full_Recorder_Index.json")
    require(full["frame_tag_base"] == 100001 and full["samples"] == len(clock)
            and full["status"] == "COMPLETE" and not full["unread_elements"]
            and not full["unavailable_responses"], "Incomplete native recorders")
    floors = [full["storey_of"][str(tag)] + 1 for tag in tags]
    require(sorted(floors) == np.repeat(np.arange(1, 26), 18).tolist(), "Floor map mismatch")
    axial = case / "Column_Axial_History.csv"
    with axial.open(encoding="utf-8-sig") as f:
        require(next(csv.reader(f))[1:] == [f"C{name}_S{z}_N_kN" for name,z in zip(names,floors)],
                "Axial trace header mismatch")
    trace = np.loadtxt(axial, delimiter=",", skiprows=1)
    require(trace.shape == (len(clock), COUNT+1)
            and np.allclose(trace[:, 0], clock, atol=1e-9, rtol=0)
            and np.allclose(trace[:, 1:], actions[:, :, 0], atol=1e-5, rtol=2e-9),
            "Axial history mismatch")
    index = read(case / "Member_History_Index.json")
    group, = [g for g in index["groups"] if g["category"] == "COLUMN"]
    require(index["data"] == "Member_History.f32", "Unknown history file")
    data = np.memmap(case / index["data"], mode="r", dtype="<f4").reshape(-1, index["columns"])
    ix = np.searchsorted(clock, data[:, 0].astype(float)-1e-6)
    require(len(ix) >= 2 and ix[0] == 0 and ix[-1] < len(clock) and (np.diff(ix)>0).all()
            and np.allclose(clock[ix], data[:, 0], rtol=0, atol=1e-6), "Sparse clock mismatch")
    width, start = len(group["channels"]), 1+group["first"]
    sparse = data[:, start:start+COUNT*width].reshape(-1, COUNT, width)
    for k, channel in enumerate(("N", "MY_I", "MZ_I", "N", "MY_J", "MZ_J")):
        expected = sparse[:, :, group["channels"].index(channel)]
        require(np.allclose(actions[ix, :, k], -expected if k == 0 else expected,
                            rtol=1e-6, atol=5e-5), f"Sparse mismatch {k}")
    with (case / "Concurrent_Final_Frame_Actions.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    lookup = {(int(r["element_tag"]), r["end"]): r for r in rows}
    require(len(lookup) == len(rows), "Duplicate end forces")
    for k, end in enumerate("IJ"):
        final = [lookup[tag, end] for tag in tags]
        expected = [[float(r[field]) for field in ("N_kN","My_kNm","Mz_kNm")] for r in final]
        require(all(abs(float(r["time_s"])-clock[-1]) < 1e-8 for r in final)
                and np.allclose(actions[-1, :, 3*k:3*k+3], expected, rtol=1e-9, atol=1e-6),
                "Terminal end forces mismatch")
    return floors, len(ix)


def replay(folder, job, inputs, clock, receipt_sha256):
    """Return validation receipt, ordered section map and signed end actions at every accepted state."""
    folder = Path(folder)
    clock = np.asarray(clock, float)
    identity, mapping = context(folder.parent, job, inputs)
    case = folder.parent / "NONLINEAR_RC" / identity["orientation"]
    summary = read(case / "Case_Summary.json")
    gate = summary["completion_gate"]
    diag = summary["diagnostics"]
    require(summary["orientation"] == identity["orientation"] and summary["pair_id"] == identity["event"]
            and summary["model_sha256"] == identity["model_sha256"] and gate["accepted_states"] == len(clock)
            and gate["status"] == "TRUNCATED_DIAGNOSTIC" and gate["time_monotonic"]
            and gate["accepted_channels_finite"] and not gate["full_record_completed"]
            and diag["accepted_test_tolerance"] <= 1e-7 and not diag.get("relaxed_tolerance_steps")
            and diag["final_relaxed_tolerance"] is None, "No completed diagnostic gate")
    meta, actions = _stream(folder, identity, mapping, clock, receipt_sha256)
    floors, samples = crosscheck(case, mapping, clock, actions)
    info = [(tag, member, z, sid) for (tag,member,sid),z in zip(mapping,floors)]
    proof = dict(receipt_sha256=receipt_sha256, states=len(clock), columns=COUNT, bytes=meta["bytes"],
                 payload_sha256=meta["sha256"], sparse_clocks=samples, terminal_ends=2*COUNT)
    return proof, info, actions


def verify(folder, job, inputs, clock, receipt_sha256):
    return replay(folder, job, inputs, clock, receipt_sha256)[0]


def screen(folder, job, inputs, clock, receipt_sha256, pmm46):
    """Offline generator of one signed governing sample and coverage counters per end.

    Pass the Study46 Columns/pmm46.py module, imported offline only. This reads
    the candidate's assigned square M45/Fe550 cages, never a sensitivity cage.
    """
    _, info, actions = replay(folder, job, inputs, clock, receipt_sha256)
    schedule = read(Path(folder).parent / "Reinforcement_Design.json")
    capacities = {}
    for j, (tag, member, floor, sid) in enumerate(info):
        if sid not in capacities:
            q = schedule["sections"][sid]
            b = float(q["width_mm"])
            require(b == float(q["depth_mm"]) and float(q["fck_MPa"]) == 45
                    and float(q["fy_MPa"]) == 550, "Unsupported PMM section")
            pts = [tuple(p) for p in json.loads(q["fibres_y_z_mm_area_mm2"])]
            require(len(pts) == int(q["bars"]) and abs(sum(p[2] for p in pts)-float(q["As_mm2"])) < .001,
                    "Bar count or area mismatch")
            capacities[sid] = pmm46.section(b, pts)
        c = capacities[sid]
        for k, label in enumerate("IJ"):
            n, my, mz = actions[:, j, 3*k:3*k+3].T
            if k == 1:
                n = -n
            u, outside = pmm46.evaluate(c, n, my, mz, 3800 if floor in (13, 25) else 4000)
            valid = np.isfinite(u) & ~outside
            record = dict(tag=tag, member=member, floor=floor, end=label, section=sid,
                          states=len(u), above_one=int(np.count_nonzero(valid & (u > 1))),
                          outside=int(np.count_nonzero(outside)), unresolved=int(np.count_nonzero(~valid)),
                          PMM=None, record_s=None, compression_kN=None, My_kNm=None, Mz_kNm=None)
            if valid.any():
                i = int(np.argmax(np.where(valid, u, -np.inf)))
                record.update(PMM=float(u[i]), record_s=float(clock[i]+job["plan"]["start_s"]),
                              compression_kN=float(n[i]), My_kNm=float(my[i]), Mz_kNm=float(mz[i]))
            yield record


