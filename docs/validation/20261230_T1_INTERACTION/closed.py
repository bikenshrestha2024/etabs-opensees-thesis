"""Audit closed trials for Studio using verified local histories, without starting a worker.

[REF docs/source/docs/validation/20261230_T1_INTERACTION/closed.py.md]
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_FVD_T1"))
import members as m
from members import r

PINS = (
    "c9927cb49a6c1f5ed53c2c1b9d5d9395b67a27a8b07ae2987533e05d342461dc",
    "05ba27c5449ba66cd698bf17cae7799ce1d6c46088b1f70ae4ae908103851f2c",
    "ee147b94710e1976aedb7b24c2651210033f7429d6e49485d7e358076d6b79f1",
    "02ac6324f6ae5801ae0259531d9a86103aa61e881a5a6f315178ec210d4a5448",
)


def _common(target, folder, data, identity, end):
    from components.nonlinear_time_history import bar_pack
    job = identity["job"]
    layout = job["layout"]
    root = target.parents[1]
    bars = root / "Bars" / layout
    verified = r.read(bars / "Verified.json", identity["bars_sha256"])
    header = bars / "HeaderMap.csv"
    r.sha(header, verified["sha256"][header.name])
    design = r.read(folder / "Reinforcement_Design.json", identity["config"]["expected_reinforcement_sha256"])
    assert design["model_sha256"] == job["model_sha256"] == verified["model_sha256"]
    assert design["plate_schedule_mm"] == job["plate_schedule_mm"] == [55]*5 + [36]*20
    actual = r.read(data / "Designed_Reinforcement_In_Model.json")
    assert actual["design_sha256"] == identity["config"]["expected_reinforcement_sha256"]
    if layout == "M2":
        clock = m._bind(root, target, folder, data)[4]
    else:
        r.finish_check(end, identity, folder, data)
        clock = r.inventory(data)
    run = r.result_book.load_run(folder)
    aligned = bar_pack.design_rows(design, bar_pack.linear_results(folder))
    groups = defaultdict(list)
    for item in r.rd.member_rows(run, aligned):
        groups[item["check"]].append(item)
    m._extra(groups, run, data, design, actual, header)
    signed = {}
    r.signed_check(target, folder, data, identity, end, clock, run["members"], design, signed)
    count = len(run["members"].time)
    peaks = list(m._summary(groups, signed, states=len(clock), samples=count, m2_coverage=False))
    assert len(groups["brace_compression"]) == {"M0":0, "M1":20, "M2":0, "M3":56}[layout]
    if groups["brace_compression"]:
        legs = {str(b["source"]): b for b in r.read(data / r.rt.BRACES)["braces"]}
        assert len(legs) == len(groups["brace_compression"])
        for kind in ("compression", "tension"):
            items = []
            for row in groups["brace_" + kind]:
                leg = legs[row["member"]]
                assert leg["chs_basis"] == "CHS_IS800_PIN_V1" and leg["E_MPa"] == 200000
                limit = leg["design_" + kind + "_kN"]
                items.append(dict(row, limit=limit, use=row["demand"]/limit))
            peaks.append(m._peak("brace_design_" + kind, "Brace", "Design " + kind + " reference",
                                 "kN", True, items, "Pinned CHS comparison at saved axial demand."))
    return run, design, clock, peaks


def _gorkha(output, target, folder, data, identity, end):
    study = identity["job"]["study"]
    _, pin, location, header_pin = r.STUDIES[study]
    r.input_card(target, study, pin)
    header = output / location / "HeaderMap.csv"
    r.sha(header, header_pin)
    r.finish_check(end, identity, folder, data)
    clock = r.inventory(data)
    model = data.parent / "isolated_model" / r.rt.MODEL
    values, members, _, design = r.screens(folder, data, identity["job"], model, header)
    r.signed_check(target, folder, data, identity, end, clock, members, design, values)
    peaks = [dict(family=row["member"], key=key, check=m.SIGNED[key] if key in m.SIGNED else values[key][0]["check"], role=row["role"],
                  status=row["status"], ratio=row["ratio"], storey=row["storey"], object=row["object"],
                  record_s=row["record_s"], rows=row["entries"], above=row["above"],
                  coverage="Review 49 member method. Signed cuts use all states.")
             for key,row in r.aggregate(values).items()]
    with r.patch.object(r.rt, "payload", return_value=r.read(model)):
        run = r.result_book.load_run(folder)
    return run, design, clock, peaks


def _read_one(output, target, pin, label):
    end = r.read(target / "Finished.json")
    assert end["identity_sha256"] == pin and Path(end["run"]).name == end["run"]
    identity = r.read(target / "Identity.json", pin)
    job = identity["job"]
    folder = target / end["run"]
    assert job["id"] == target.name
    assert not any((p / f).exists() for p in (folder,target) for f in ("Failed.json","Error.json"))
    digest = identity["binding"]["inputs_sha256"]
    card = r.read(folder / "Inputs.json",digest)
    plan = job["plan"]
    assert card["plan"] == plan and card["model_sha256"] == job["model_sha256"]
    data = folder / "NONLINEAR_RC/XY"
    if label == "Common":
        run, design, clock, peaks = _common(target,folder,data,identity,end)
    else:
        run, design, clock, peaks = _gorkha(output,target,folder,data,identity,end)
    samples = len(run["members"].time)
    states = len(clock)
    assert 0 < samples < states
    ends, flags, _ = m._pmm(run,data,design,clock,start=plan["start_s"],samples=samples,alternatives=False)
    top = ends[0]
    peaks.append(dict(family="Column", key="column_pmm_sample", check="Sampled axial and biaxial bending",
                      role="Comparison", status="REVIEW" if flags else "WITHIN", ratio=top["ratio"],
                      storey=top["storey"], object=top["column"]+" "+top["end"], record_s=top["record_s"],
                      rows=900*samples, above=len(flags), coverage=f"900 ends at {samples} matched times."))
    for family, key, note in (
        ("Column","Moments between samples",f"{states-samples:,} states without paired moments."),
        ("Beam","Shear and torsion between samples",f"{states-samples:,} states without paired histories."),
        ("Joint","Dynamic joint response","Only elastic joint checks are available."),
        ("FVD","Terminal work sign" if card["devices"] else "Devices",
         "Terminal work sign unverified." if card["devices"] else "No dampers installed."),
        ("Brace","Steel braces","No retained steel braces.")):
        if family == "Brace" and any(p["family"]=="Brace" for p in peaks):
            continue
        status = "NA" if family=="Brace" or key=="Devices" else "GAP"
        peaks.append(dict(family=family,key=key,check=key,role="Coverage",status=status,ratio="",
                          storey="",object="",record_s="",rows="",above="",coverage=note))
    assert len({p["key"] for p in peaks}) == len(peaks)
    counts = Counter(p["status"] for p in peaks)
    screens = [p for p in peaks if p["role"] == "Screen"]
    max_screen = max(screens,key=lambda p:p["ratio"])
    receipt = dict(job=target.name, run=folder.name, variant=label, layout=card["layout"],event=plan["event"],
                   axis=plan["orientation"], states=states,samples=samples,checks=len(peaks),screens=len(screens),
                   over=counts["OVER"], references_above=counts["REVIEW"], gaps=counts["GAP"],
                   largest_screen=max_screen["ratio"], screen_check=max_screen["check"],
                   pmm=top["ratio"],plate=next(p["ratio"] for p in peaks if p["key"] in ("signed_plate_NMV","plate_NMV")),
                   finished_sha256=r.sha(target/"Finished.json"), identity_sha256=pin,inputs_sha256=digest,
                   completed_sha256=end["completed_sha256"],member_sha256=end["member_sha256"],
                   model_sha256=job["model_sha256"])
    print(target.name, states, samples, counts,receipt["plate"],receipt["pmm"],flush=True)
    fields = "family key check role status ratio storey object record_s rows above coverage".split()
    return receipt, [dict(job=target.name, **{k:p[k] for k in fields}) for p in peaks]


def _build(output, destination, l5):
    if not __debug__:
        raise RuntimeError("Verification requires enabled assertions")
    r.prepare(output)
    jobs = [(output/"OutriggerBeams/T1/Nonlinear_M0_M6/Runs"/f"OutriggerBeamsT1_M{i}_Loma-Prieta_XY_ULS_1",
             pin,"Common") for i,pin in enumerate(PINS)]
    for study in ([r.FIRST,r.BASE] if l5 else [r.FIRST]):
        location, pin, *_ = r.STUDIES[study]
        jobs.append((output/location/"Runs"/(study+"_"+r.RUN),pin,"Original" if study==r.FIRST else "L5R40"))
    sources, checks = [], []
    for job, pin, label in jobs:
        receipt, rows = _read_one(output, job, pin, label)
        sources.append(receipt)
        checks.extend(rows)
    assert len({s["job"] for s in sources}) == len(sources)
    destination.mkdir(exist_ok=True,parents=True)
    m._write(destination/"ClosedChecks.csv", checks)
    m._write(destination/"ClosedRuns.csv", sources)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--l5",action="store_true")
    args=parser.parse_args()
    _build(args.output.resolve(), args.destination.resolve(), args.l5)
