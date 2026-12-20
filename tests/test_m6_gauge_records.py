"""M6 gauge channel, prefix and cumulative counter checks."""

import json

import pytest

from tools.kobe_recovery import m6_gauge_records as g

TIMES = [0.0, 0.01, 0.0125]
GAUGES = "Failure_Window_405_474.csv"
ITERATIONS = "Committed_Iterations.csv"


def _fixture(root, *, legacy=False):
    core = [("WALL_405_BOTTOM_CUT", "405", k) for k in g.REACTIONS]
    core.extend(("WALL_405_STRAIN_GAUGE", tag, "vertical_strain") for tag in g.STRAINS)
    core.extend(
        ("SPANDREL_474_HINGE", "9000686" if legacy else "9000294", k)
        for k in ("shear_slip_m", "shear_kN")
    )
    core.extend((g.EQUILIBRIUM, "0", k) for k in g.RESIDUALS)
    if not legacy:
        core.extend((g.EQUILIBRIUM, "0", k) for k in g.OWNERS)
    registered = {"/".join(k): 0 for k in [*core, g.TEST]}
    (root / "Progress.json").write_text(json.dumps({"gauge": registered}))
    gauges = [*core, *sorted(g.DRIFTS)]
    gauges.extend(
        ("WALL_483_BOTTOM_CUT", "483", k) for k in ("Fx_kN", "Fz_kN", "My_x17_kNm")
    )
    gauges.extend(
        ("SPANDREL_722_HINGE", "9000700" if legacy else "9000300", k)
        for k in ("shear_slip_m", "shear_kN")
    )
    with (root / GAUGES).open("w") as f:
        f.write("time_s,group,tag,response,value\n")
        for i, t in enumerate(TIMES[1:], 1):
            for key in [*gauges, g.TEST]:
                value = -i if key[-1] in ("vertical_strain", "shear_kN") else 0
                f.write(f"{t},{','.join(key)},{value}\n")
    (root / ITERATIONS).write_text(
        "time_s,dt_s,iterations,failed_attempts,bisections,rollback_recoveries,tolerance\n"
        "0.01,0.01,4,1,1,1,1e-7\n0.0125,0.0025,3,2,2,1,1e-7\n"
    )
    return root


@pytest.mark.parametrize("legacy", [True, False])
def test_channels_and_sentinels(tmp_path, legacy):
    folder = _fixture(tmp_path, legacy=legacy)
    data = g.read_gauges(folder, TIMES)
    assert len(data) == 7 and "STORY_CENTRE" not in data
    traces = [
        r
        for tags in data.values()
        for responses in tags.values()
        for r in responses.values()
    ]
    assert len(traces) == (28 if legacy else 34)
    assert all(r[0] is None and len(r) == 3 for r in traces)
    assert data["WALL_405_STRAIN_GAUGE"]["lower_jamb"]["vertical_strain"] == [
        None,
        -1,
        -2,
    ]
    assert data["SPANDREL_722_HINGE"]["9000700" if legacy else "9000300"][
        "shear_kN"
    ] == [None, -1, -2]
    assert data["WALL_483_BOTTOM_CUT"]["483"]["My_x17_kNm"] == [None, 0, 0]
    assert ("force_kN_signed" in data[g.EQUILIBRIUM]["0"]) != legacy
    assert g.read_iterations(folder, TIMES) == {
        "dt_s": [0, 0.01, 0.0025],
        "iterations": [0, 4, 3],
        "failed_attempts": [0, 1, 2],
        "bisections": [0, 1, 2],
        "rollback_recoveries": [0, 1, 1],
        "tolerance": [0, 1e-7, 1e-7],
    }


@pytest.mark.parametrize(
    "bad",
    [
        "missing",
        "duplicate",
        "switch",
        "nonfinite",
        "clock",
        "owner_block",
        "extra",
        "tail",
    ],
)
def test_gauge_integrity(tmp_path, bad):
    path = _fixture(tmp_path) / GAUGES
    rows = path.read_text().splitlines(keepends=True)
    if bad == "missing":
        del rows[4]
    if bad == "duplicate":
        rows[4] = rows[3]
    if bad == "switch":
        rows[-2] = rows[-2].replace("9000300", "9000301")
    if bad == "nonfinite":
        rows[2] = rows[2].replace(",0\n", ",nan\n")
    if bad == "clock":
        rows[2] = rows[2].replace("0.01,", "0.02,")
    if bad == "owner_block":
        rows = [r for r in rows if not any(k in r for k in g.OWNERS)]
    if bad == "extra":
        rows.append(rows[-1])
    if bad == "tail":
        rows[-1] = rows[-1].rstrip()
    path.write_text("".join(rows))
    with pytest.raises(ValueError):
        g.read_gauges(tmp_path, TIMES)


@pytest.mark.parametrize(
    "bad",
    [
        "0.0125,0.001,3,2,2,1,1e-7",
        "0.0125,0.0025,3,0,2,1,1e-7",
        "0.0125,0.0025,0,2,2,1,1e-7",
        "0.0125,0.0025,3,2,2,1,nan",
        "0.0126,0.0025,3,2,2,1,1e-7",
    ],
)
def test_reject_bad_commit(tmp_path, bad):
    path = _fixture(tmp_path) / ITERATIONS
    path.write_text(
        "".join(path.read_text().splitlines(keepends=True)[:2]) + bad + "\n"
    )
    with pytest.raises(ValueError):
        g.read_iterations(tmp_path, TIMES)


@pytest.mark.parametrize(
    ("func", "name"), [(g.read_gauges, GAUGES), (g.read_iterations, ITERATIONS)]
)
def test_clock_and_unfinished_tail(tmp_path, func, name):
    path = _fixture(tmp_path) / name
    expected = func(tmp_path, TIMES)
    with path.open("a") as f:
        f.write("0.015,")
    assert func(tmp_path, TIMES) == expected
    assert func(tmp_path, TIMES[:2])
    for invalid in (
        [0],
        [0.01, 0.0125],
        [0, 0.01, 0.01],
        [0, 0.0125],
        [0, 0.01, 0.0125, 0.015],
    ):
        with pytest.raises(ValueError):
            func(tmp_path, invalid)
