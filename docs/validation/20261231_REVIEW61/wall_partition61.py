"""[REF docs/source/docs/validation/20261231_REVIEW61/wall_partition61.py.md]
Read archived T3 peak tables only. Run from the repository root with a fresh output CSV.

At 9d82ff626 record_demands.concrete_share uses sampled V minus V_PLATE.
cuts58.py checks those two channel groups against the total and plate in the
signed stream. tools/preview50_wall/step_cuts.py also separates the jamb link.
Consequently the remainder includes both RC and link. The 13 signed extrema
per cut do not reproduce sampled times or the full remainder envelope. Their
maximum is a lower bound for the latter. rc_V and link_V each identify their
own actual all-state absolute maximum. No independent peaks are combined.

The expected MPa comparison follows aci_wall_shear.limit(single=True). This
is a diagnostic, separate from the prior 0.8L RC reference and design checks.
"""

import csv
import hashlib
import io
import math
from pathlib import Path
import sys

MANIFEST = {
    58: "3fdbfa96135bc6dfedd20ff160d28ee15df31a949b9dff1be354a07572c5e44b",
    59: "350dbc01831e2c0e8fc5fb3573d0ccdf8acc13dae907933a20d3db7d2374fc57",
    60: "d80bdcfadd1b3a9813d2f0fe8b75eb254bfe40444a30bd9eb6a24f233be94546",
}
BASE = "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/"
CASES = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}
PSI = 4.4482216152605 / 25.4**2


def read(path, digest):
    """[REF docs/source/docs/validation/20261231_REVIEW61/wall_partition61.py.md]"""
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Evidence mismatch: " + path)
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def table(rev, name):
    """[REF docs/source/docs/validation/20261231_REVIEW61/wall_partition61.py.md]"""
    manifest = f"docs/validation/20261231_REVIEW{rev}/Evidence.csv"
    path = f"{BASE}REVIEW_{rev}/{name}{rev}.csv"
    (row,) = [r for r in read(manifest, MANIFEST[rev]) if r["path"] == path]
    return read(path, row["sha256"])


def expected():
    # Two horizontal curtains. Even using the gross 600 mm for the web
    # ratio, the single-pier ceiling controls every frozen mesh zone.
    """[REF docs/source/docs/validation/20261231_REVIEW61/wall_partition61.py.md]"""
    cap = 15 * math.sqrt(PSI * 36)
    zones = table(60, "WallZones")
    assert len(zones) == 6
    for z in zones:
        assert float(z["plain_MPa"]) == 0.8 * 45
        steel = 2 * math.pi * (float(z["web_horizontal_mm"]) / 2) ** 2
        rho = steel / (600 * float(z["horizontal_pitch_mm"]))
        assert 1.5 * (2 * math.sqrt(PSI * 1.3 * 36) + rho * 550) >= cap
    return cap


def audit(layout, rev, cap):
    """[REF docs/source/docs/validation/20261231_REVIEW61/wall_partition61.py.md]"""
    cuts = {r["cut"]: r for r in table(rev, layout + "WallCuts")}
    peaks = table(rev, layout + "WallPeaks")
    (info,) = table(rev, layout + "WallSummary")
    assert len(cuts) == int(info["cuts"]) == 375
    assert (
        len(peaks) == len({(p["cut"], p["criterion"]) for p in peaks}) == 13 * len(cuts)
    )
    assert int(info["state_cut_pairs"]) == len(cuts) * int(info["states"])
    assert float(info["max_V_residual_kN"]) < 1e-6
    assert info["job"].startswith("OutriggerBeamsT3_" + layout + "_")
    for r in cuts.values():
        area = float(r["length_mm"]) * (600 - float(r["plate_mm"]))
        assert area == float(r["rc_area_mm2"]) > 0
        r["capacity"] = area * cap / 1000
    linked = set()
    for p in peaks:
        r = cuts[p["cut"]]
        total, plate, rc, link = (
            float(p[k + "_V_kN"]) for k in ("total", "plate", "rc", "link")
        )
        assert abs(total - plate - rc - link) < 1e-6
        if p["criterion"] == "rc_V":
            assert abs(rc) == float(r["rc_peak_abs_kN"])
            assert p["record_s"] == r["rc_record_s"]
        if p["criterion"] == "link_V" and abs(link) > 1e-6:
            linked.add(p["cut"])
        p["rc"] = abs(rc) / r["capacity"]
        p["remainder"] = abs(total - plate) / r["capacity"]
        p["gap"] = abs(link) / r["capacity"]
    assert linked == {k for k, r in cuts.items() if r["varying_link_shear"] == "True"}
    assert len(linked) == int(info["varying_links"])
    assert all(
        sum(p["criterion"] == c for p in peaks) == 375 for c in ("rc_V", "link_V")
    )
    a = max((p for p in peaks if p["criterion"] == "rc_V"), key=lambda p: p["rc"])
    b = max(peaks, key=lambda p: p["remainder"])
    g = max((p for p in peaks if p["criterion"] == "link_V"), key=lambda p: p["gap"])
    return dict(
        layout=layout,
        job=info["job"],
        review=rev,
        states=info["states"],
        member_samples=info["samples"],
        cuts=len(cuts),
        varying_link_cuts=len(linked),
        extrema_rows=len(peaks),
        expected_MPa=cap,
        RC_peak_cut=a["cut"],
        RC_peak_record_s=a["record_s"],
        RC_peak_signed_kN=a["rc_V_kN"],
        RC_net_area_mm2=cuts[a["cut"]]["rc_area_mm2"],
        RC_peak_MPa=a["rc"] * cap,
        RC_peak_ratio=a["rc"],
        link_at_RC_peak_kN=a["link_V_kN"],
        remainder_witness_cut=b["cut"],
        witness_criterion=b["criterion"],
        witness_record_s=b["record_s"],
        witness_RC_kN=b["rc_V_kN"],
        witness_link_kN=b["link_V_kN"],
        witness_RC_ratio=b["rc"],
        remainder_peak_lower_bound=b["remainder"],
        lower_bound_minus_RC_peak=b["remainder"] - a["rc"],
        max_signed_gap_abs_ratio=g["gap"],
        gap_cut=g["cut"],
        gap_record_s=g["record_s"],
        sampled_remainder_peak="Unavailable from archived extrema",
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        sys.exit("Use python -B wall_partition61.py <new CSV> with assertions enabled")
    cap = expected()
    rows = [audit(m, n, cap) for m, n in CASES.items()]
    with Path(sys.argv[1]).open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 10) if isinstance(v, float) else v for k, v in row.items()}
            )
