"""Review 49. Concurrent sampled PMM for M5. Run on completed intervals only."""

import gzip, csv, io, json, math, sys, os, hashlib, collections, shutil
from pathlib import Path
import argparse
import psutil

if not __debug__:
    raise RuntimeError("Enable assertions")
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

repo = Path.cwd()
sys.path.insert(0, str(repo))
from components.nbc105 import rc_section_design as rc

out = repo.parent / "outputs"
BASE = "L5R40"
FIRST = "OutriggerBeamsT1"
CASES = {
    "YX": (
        "Study42/Trials/Runs/L5R40_M5_Kocaeli_YX_ULS_1",
        BASE,
        "Kocaeli",
        "YX",
        "822f430928bad95f1b5860036940c0a2167c2caeda655baa9a38b6dfe81d2452",
        "a7fe0dbb1c0620a091128d836cc0331d54e5771b45d490ab0e38f341b7cf9f87",
    ),
    "L5": (
        "Study42/Trials/Runs/L5R40_M5_Gorkha_XY_ULS_1",
        BASE,
        "Gorkha",
        "XY",
        "8b23c5aaad56208779b8b8ca0081c2dfcef6376a9aa0be209b8e7fc13635072c",
        "755a0bfa8059584753f6133a8e3bd25ce79e0e3a65b213d09f77fbc88e8245a5",
    ),
    "T1": (
        "OutriggerBeams/T1/Nonlinear/Runs/OutriggerBeamsT1_M5_Gorkha_XY_ULS_1",
        FIRST,
        "Gorkha",
        "XY",
        "14210df9701eff33788b37cfe7d6b0a17589f090d11b5299600941c8f0e154fe",
        "7d48841ff59dc3acd8104eb7afddda136d596f39f061b28874c80d4cbccb136d",
    ),
}


def read(f):
    return json.loads(f.read_bytes())


def sha(f):
    with f.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def save(here, name, items):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(items[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    path = here / (name + ".csv")
    data = buf.getvalue().encode()
    if name == "Ends":
        path = path.with_suffix(".csv.gz")
        data = gzip.compress(data, mtime=0)
    if path.exists():
        assert path.read_bytes() == data
    else:
        with path.open("xb") as fd:
            fd.write(data)


# Keep Review 46 immutable. Import its section routines and require their published basis.
def basis():
    import importlib.util

    file = repo / "docs/validation/20261230_REVIEW46/Columns/pmm46.py"
    assert sha(file) == "18306d50ac01453dbdaf8cfcce536ca104afea5bb061c4ea2c31ded7a6f6ea9a"
    assert (
        sha(Path(rc.__file__).resolve())
        == "40cea5be2f046edd26ca1716b23742ff09b7562418f7284d2b5353a135585c26"
    )
    spec = importlib.util.spec_from_file_location("pmm46", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ref = basis()
ring, section, evaluate = ref.ring, ref.section, ref.evaluate


def inputs(R, case):
    _, _, event, direction, identity, card = CASES[case]
    assert psutil.virtual_memory().available > 4.25 * 2**30 and shutil.disk_usage(out).free > 18 * 2**30
    end = read(R / "Finished.json")
    if case == "YX":
        assert (
            sha(R / "Finished.json") == "d55bde19b3dbaaf68b5b32541c1a53b287caa6b2b4d9277aeac3c8ff33fd3dda"
        )
    d = R / end["run"]
    assert end["identity_sha256"] == identity and sha(d / "Inputs.json") == card
    assert not (d / "Failed.json").exists()
    cut = end["cuts" if case == "T1" else "signed"]
    assert cut["peak_matches"] == 375 and cut["states"] == end["gate"]["accepted_states"]
    assert d.resolve().parent == R.resolve()
    h = d / "NONLINEAR_RC" / direction
    assert (
        sha(d / "Completed.json") == end["completed_sha256"]
        and sha(R / "Identity.json") == end["identity_sha256"]
    )
    assert sha(h / "Member_History.f32") == end["member_sha256"]
    assert end["gate"]["status"] == "TRUNCATED_DIAGNOSTIC" and end["gate"]["accepted_channels_finite"]
    idx = read(h / "Full_Recorder_Index.json")
    schedule = read(d / "Reinforcement_Design.json")
    assert schedule["plate_schedule_mm"] == [55] * 5 + [36] * 20 and schedule["layout"] == "M5"
    assert schedule["model_sha256"] == read(R / "Identity.json")["job"]["model_sha256"]
    assert (
        sha(d / "Reinforcement_Design.json")
        == read(h / "Designed_Reinforcement_In_Model.json")["design_sha256"]
    )
    a = {j: v for v in schedule["frame_map"] if v["kind"] == "COLUMN" for j in v["indices"]}
    index = read(h / "Member_History_Index.json")
    assert "Frame N is positive in tension" in index["sign"]
    (group,) = [g for g in index["groups"] if g["category"] == "COLUMN"]
    m = np.memmap(h / index["data"], dtype="<f4", mode="r").reshape(-1, index["columns"])
    first = group["first"] + 1
    width = len(group["channels"])
    data = m[:, first : first + 450 * width].reshape(-1, 450, width)
    t = np.asarray(m[:, 0], float)
    n, my1, mz1, my2, mz2 = (
        np.array(data[:, :, group["channels"].index(c)], float)
        for c in ("N", "MY_I", "MZ_I", "MY_J", "MZ_J")
    )
    n = -n
    assert np.isfinite([n, my1, mz1, my2, mz2]).all()
    assert len(group["members"]) == len(a) == len(set(group["tags"])) == 450
    info = []
    for tag, member in zip(group["tags"], group["members"], strict=True):
        link = a[tag - idx["frame_tag_base"]]
        assert member == link["member"]
        info.append((tag, member, idx["storey_of"][str(tag)] + 1, link["matched_id"]))
    assert collections.Counter(z for _, _, z, _ in info) == {s: 18 for s in range(1, 26)}
    file = h / "Column_Axial_History.csv"
    with file.open(encoding="utf-8-sig") as fd:
        header = fd.readline().strip().split(",")
    assert header[1:] == [f"C{b}_S{z}_N_kN" for _, b, z, _ in info]
    axial = np.loadtxt(file, delimiter=",", skiprows=1)
    active = axial[:, 0]
    assert len(active) == end["gate"]["accepted_states"] and np.all(np.diff(active) > 0)
    ix = np.searchsorted(active, t - 1e-6)
    np.testing.assert_allclose(active[ix], t, rtol=0, atol=1e-6)
    np.testing.assert_allclose(axial[ix, 1:], n, rtol=1e-6, atol=1.0e-4)
    print("states", len(active), len(t), "axial", axial[:, 1:].min(), axial[:, 1:].max(), n.min(), n.max())
    return info, schedule, h, active, ix, axial[:, 1:], n, (my1, mz1, my2, mz2)


def main(case, here):
    relative, study, event, direction, _, _ = CASES[case]
    R = out / relative
    if case != "YX" and not all((out / CASES[key][0] / "Finished.json").is_file() for key in ("L5", "T1")):
        print("PENDING. Both Gorkha finish receipts are required.")
        return 2
    info, s, h, active, ix, alln, n, ms = inputs(R, case)
    d = h.parent.parent
    plan = read(d / "Inputs.json")["plan"]
    assert plan["event"] == event and plan["orientation"] == direction
    assert active[-1] == plan["duration_s"] and ix[-1] == len(active) - 1 and np.all(np.diff(ix) > 0)
    assert np.all(np.isfinite(alln))
    final = rows(h / "Concurrent_Final_Frame_Actions.csv")
    ends = {(int(r["element_tag"]), r["end"]): r for r in final}
    assert len(ends) == len(final)
    (peak,) = [
        g
        for g in read(h / "Full_Recorder_Index.json")["native"]
        if g["file"] == "Column_Peak_Local_Force.out"
    ]
    assert peak["channels"] == [f"{p}_{k}" for k in "IJ" for p in ("N", "Vy", "Vz", "T", "My", "Mz")]
    pos = {tag: i for i, tag in enumerate(peak["tags"])}
    assert len(pos) == 450
    values = np.loadtxt(h / peak["file"]).reshape(3, 450, 12)
    assert np.isfinite(values).all()
    misses = []
    for side, e in enumerate("IJ"):
        actual = [[float(ends[tag, e][k]) for k in ("N_kN", "My_kNm", "Mz_kNm")] for tag, *_ in info]
        np.testing.assert_allclose(
            actual,
            np.stack([n[-1] * (1 - 2 * side), ms[side * 2][-1], ms[side * 2 + 1][-1]], axis=1),
            rtol=2e-6,
            atol=5e-5,
        )
        for k in range(2):
            recorded = values[2, [pos[tag] for tag, *_ in info], 4 + side * 6 + k]
            sampled = np.max(abs(ms[side * 2 + k]), axis=0)
            assert (sampled <= recorded * 1.00001 + 0.0001).all()
            misses.append(recorded > sampled * 1.001 + 0.0001)
    if case == "YX":
        assert len(active) == 2359 and len(ix) == 276
    else:
        assert len(ix) == 376 and plan["duration_s"] == 7.5 and plan["start_s"] == 41.785
    summary = []
    details = []
    cages = {}
    flags = []
    for model in (BASE, "S1-12_1700_fixed_forces") if case == "YX" else (study,):
        raw_miss = miss = over = out_n = 0
        starts = len(details)
        mins = []
        ratios = []
        for j, (tag, m, z, sid) in enumerate(info):
            q = s["sections"][sid]
            assert q["kind"] == "COLUMN"
            assert [float(q[key]) for key in ("width_mm", "depth_mm", "fck_MPa", "fy_MPa")] == [
                1300,
                1300,
                45,
                550,
            ]
            original = [tuple(p) for p in json.loads(q["fibres_y_z_mm_area_mm2"])]
            assert len(original) == int(q["bars"])
            assert abs(sum(a for x, y, a in original) - float(q["As_mm2"])) < 0.001
            wide = model != study and z <= 12
            b = 1700 if wide else 1300
            rho0 = sum(a for x, y, a in original) / b**2
            pts = ring(max(32, len(original))) if wide else original
            c = section(b, pts)
            rho = c.area / b**2
            raw_miss += int(rho0 < 0.01)
            miss += int(not 0.01 <= rho <= 0.04)
            key = (model, sid, b)
            bars = collections.Counter(round(2 * (a / math.pi) ** 0.5) for _, _, a in pts)
            pmin, pmax = c.curve[0][[0, -1]]
            if key not in cages:
                cages[key] = dict(
                    variant=model,
                    source_id=sid,
                    size_mm=b,
                    bars=" + ".join(f"{v}d{i}" for i, v in sorted(bars.items())),
                    As_mm2=c.area,
                    original_pct=100 * rho0,
                    used_pct=100 * rho,
                    min_axial_kN=pmin,
                    max_axial_kN=pmax,
                    columns=0,
                )
            cages[key]["columns"] += 1
            mins.append(100 * rho)
            axial = alln[:, j]
            out_n += int(np.sum((axial < pmin) | (axial > pmax)))
            ratio = axial.max() / (0.4 * 45 * b * b / 1000)
            ratios.append(ratio)
            over += int(ratio > 1)
            for side, e in enumerate("IJ"):
                my, mz = ms[2 * side][:, j], ms[2 * side + 1][:, j]
                u, outside = evaluate(c, n[:, j], my, mz, 3800 if z in (13, 25) else 4000)
                valid = np.isfinite(u) & ~outside

                def peakrow(i):
                    return dict(
                        variant=model,
                        storey=z,
                        column=m,
                        tag=tag,
                        end=e,
                        record_s=plan["start_s"] + active[ix[i]],
                        compression_kN=n[i, j],
                        My_kNm=my[i],
                        Mz_kNm=mz[i],
                        PMM=u[i] if valid[i] else "",
                    )

                i = int(np.argmax(np.where(valid, u, -1)))
                high = np.flatnonzero(valid & (u > 1))
                flags.extend(peakrow(a) for a in high)
                details.append(
                    dict(
                        **peakrow(i),
                        samples=len(ix),
                        outside=int(outside.sum()),
                        unresolved=int((~valid).sum()),
                        over_one=len(high),
                        axial_ref=ratio,
                        source_id=sid,
                        size_mm=b,
                        steel_pct=100 * rho,
                        My_peak_gap=int(misses[2 * side][j]),
                        Mz_peak_gap=int(misses[2 * side + 1][j]),
                    )
                )
        rows1 = details[starts:]
        best = max((r for r in rows1 if r["PMM"] != ""), key=lambda r: r["PMM"])
        summary.append(
            dict(
                variant=model,
                columns=len(info),
                states=len(active),
                sampled=len(ix),
                missing_states=len(active) - len(ix),
                samples=len(ix) * len(rows1),
                outside_samples=sum(r["outside"] for r in rows1),
                unresolved_samples=sum(r["unresolved"] for r in rows1),
                outside_axial=out_n,
                above_one_samples=sum(r["over_one"] for r in rows1),
                flagged_columns=len({r["tag"] for r in rows1 if r["over_one"]}),
                peak_PMM=best["PMM"],
                column=best["column"],
                storey=best["storey"],
                end=best["end"],
                record_s=best["record_s"],
                axial_ref_above=over,
                axial_ref_max=max(ratios),
                retained_below_1pct=raw_miss,
                used_outside_1_4pct=miss,
                used_min_pct=min(mins),
                My_peak_gaps=sum(r["My_peak_gap"] for r in rows1),
                Mz_peak_gaps=sum(r["Mz_peak_gap"] for r in rows1),
            )
        )
        print(summary[-1])
    files = (
        [
            R / "Finished.json",
            R / "Identity.json",
            d / "Inputs.json",
            d / "Completed.json",
            d / "Reinforcement_Design.json",
        ]
        + [
            h / k
            for k in (
                "Column_Axial_History.csv",
                "Member_History.f32",
                "Full_Recorder_Index.json",
                "Member_History_Index.json",
                "Designed_Reinforcement_In_Model.json",
                "Column_Peak_Local_Force.out",
                "Concurrent_Final_Frame_Actions.csv",
            )
        ]
        + [Path(rc.__file__), Path(ref.__file__)]
    )
    here.mkdir(parents=True, exist_ok=True)
    save(
        here,
        "Sources",
        [
            dict(
                path=f.resolve().relative_to(repo.parent).as_posix(), bytes=f.stat().st_size, sha256=sha(f)
            )
            for f in files
        ],
    )
    save(here, "Summary", summary)
    save(here, "Cages", list(cages.values()))
    save(here, "Ends", details)
    if flags:
        save(here, "Flags", flags)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--case", choices=list(CASES), default="YX")
    args = parser.parse_args()
    raise SystemExit(main(args.case, args.destination.resolve()))
