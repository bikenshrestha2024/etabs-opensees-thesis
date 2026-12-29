"""Read-only coverage tests for signed pier streams.

[REF tools/preview50_wall/README.md]
"""

import io
import struct

import pytest

from tools.preview50_wall import coverage as c


def _input(steps=(0, 1, 2), width=12):
    clock = [0.0, 0.0025, 0.005]
    channels = list(c.CHANNELS[:width])
    idx = dict(
        data="Member_History.f32",
        first_column="time_s",
        units="kN, m, rad, s",
        number="float32, little endian, one row per sample",
        groups=[dict(category="PIER", first=0, channels=channels, members=["A@4"])],
        columns=1 + width,
    )
    cuts = [
        dict(
            pier="A",
            z_m=4.0,
            peak_shear_time_s=0.0025,
            link_shear_kN=[0.0, 0.0],
            **{name: [0.0, 3.0] for name in c.BOUNDS.values()},
        )
    ]
    stream = io.BytesIO(
        b"".join(
            struct.pack(f"<{width+1}f", clock[i], *([0.0, 3.0, 1.0][i : i + 1] * width))
            for i in steps
        )
    )
    return stream, idx, cuts, clock


def _run(args):
    return c._scan(*args, start=41.0, expected_cuts=1, expected_piers=1)


def test_complete():
    """Check the step mapping and exact peak. [REF tools/preview50_wall/README.md]"""
    result = _run(_input())
    assert result["status"] == "ALL_STEPS"
    assert result["peak_rows"][0]["peak_step"] == 1
    assert result["peak_rows"][0]["record_s"] == pytest.approx(41.0025)
    assert result["peaks_with_12_channels"] == 1


@pytest.mark.parametrize(
    "bad", ["clock", "digest", "status", "motion", "missing", "plan"]
)
def test_cross_run_evidence(bad):
    """Reject borrowed clocks or histories. [REF tools/preview50_wall/README.md]"""
    gate = dict(
        status="TRUNCATED_DIAGNOSTIC", achieved_time_s=7.5, requested_duration_s=7.5
    )
    rec = dict(status="COMPLETE", unread_elements=[], unavailable_responses=[])
    spec = dict(
        model_sha256="x",
        plan=dict(event="Gorkha", orientation="XY", start_s=41.0, duration_s=7.5),
    )
    summary = dict(
        model_sha256="x",
        status="COMPLETED_TRUNCATED_TRIAL",
        completion_gate=gate,
        physical_time_s=7.5,
        record_start_s=41.0,
        pair_id="Gorkha",
        orientation="XY",
    )
    c._identity(summary, gate, rec, spec)
    if bad == "clock":
        summary["record_start_s"] = 0.0
    if bad == "digest":
        summary["model_sha256"] = "y"
    if bad == "status":
        gate["status"] = "FAILED"
    if bad == "motion":
        summary["orientation"] = "YX"
    if bad == "missing":
        rec["unread_elements"] = [10]
    if bad == "plan":
        spec["plan"]["duration_s"] = 8.0
    with pytest.raises(ValueError):
        c._identity(summary, gate, rec, spec)


def test_gap_is_a_hold_even_if_all_channels_are_present():
    """Check an unsampled accepted peak. [REF tools/preview50_wall/README.md]"""
    result = _run(_input((0, 2)))
    assert result["status"] == "INCOMPLETE"
    assert result["missing_states"] == 1
    assert result["peak_rows"][0]["sample"] is None
    assert result["missing_cells"] == 12


@pytest.mark.parametrize("width", [7, 9])
def test_short_plate_group(width):
    """Keep early plate records incomplete. [REF tools/preview50_wall/README.md]"""
    result = _run(_input(width=width))
    assert result["status"] == "INCOMPLETE"
    assert len(result["missing_channels"]) == 12 - width
    assert result["peaks_with_12_channels"] == 0


@pytest.mark.parametrize(
    "problem",
    [
        "clock",
        "clock_alias",
        "duplicate",
        "order",
        "short",
        "offset",
        "nan",
        "peak",
        "extrema",
        "cut",
        "labels",
        "tuple",
    ],
)
def test_reject_bad_stream(problem):
    """A corrupt record cannot establish coverage. [REF tools/preview50_wall/README.md]"""
    stream, idx, cuts, clock = _input()
    if problem == "clock":
        clock[1] += 0.00002
    if problem == "clock_alias":
        clock[2] = clock[1] + 1.0e-12
    if problem == "duplicate":
        stream = _input((0, 1, 1))[0]
    if problem == "order":
        stream = _input((0, 2, 1))[0]
    if problem == "short":
        stream.truncate(155)
    if problem == "offset":
        idx["groups"][0]["first"] = 1
    if problem == "nan":
        stream.seek(48)
        stream.write(struct.pack("<f", float("nan")))
    if problem == "peak":
        cuts[0]["peak_shear_time_s"] = 0.005
    if problem == "extrema":
        cuts[0]["vertical_kN"] = [0, 12]
    if problem == "cut":
        cuts[0]["z_m"] = 8
    if problem == "labels":
        idx["groups"][0]["channels"][-1] = "V_kN"
    if problem == "tuple":
        cuts[0]["at_peak_shear_kN"] = dict(total=3.0, plate=3.0, rc=1.0, link=0.0)
    stream.seek(0)
    with pytest.raises(ValueError):
        _run((stream, idx, cuts, clock))
