"""[REF docs/source/docs/validation/20261231_REVIEW62/wall62.py.md]
Bound plate interaction and separate coupling yield from rotation using published T3 cuts only.
"""

import csv
import math
from pathlib import Path
import sys

ROOT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
FY = 345.0


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write(path, data):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def _ratio(n, m, tau, fy):
    s = math.sqrt(fy**2 - 3 * tau**2)
    return max(tau / (0.6 * fy), m / s + (n / s) ** 2)


def _compare(geo, witnesses):
    length = float(geo["length_mm"])
    area = length * float(geo["plate_mm"])
    scale = 1000 / area
    U = float(geo["NMV_reference"])
    vals = []
    for x in witnesses:
        n = abs(float(x["plate_N_kN"])) * scale
        m = abs(float(x["plate_M_kNm"])) * 4000 * scale / length
        tau = abs(float(x["plate_V_kN"])) * scale
        assert math.isclose(
            _ratio(n, m, tau, 0.9 * FY), float(x["NMV_reference"]), abs_tol=1e-9
        )
        vals.append((_ratio(n, m, tau, 1.1 * FY), _ratio(n, m, tau, FY), m, tau, x))
    assert len(vals) == 13 and len({v[-1]["criterion"] for v in vals}) == 13
    assert math.isclose(
        U, max(float(v[-1]["NMV_reference"]) for v in vals), abs_tol=1e-9
    )
    # U bounds the sum a + b (moment and squared axial terms).
    # At the higher strength a scales by q and b by q², with q <= 0.9/1.1.
    # Bound a by the peak absolute moment and minimum remaining stress.
    # The extrema only bound each term. They never form a synthetic demand.
    tau_max = max(v[3] for v in vals)
    assert math.isclose(
        tau_max / (0.6 * 0.9 * FY), float(geo["plate_screen"]), abs_tol=1e-9
    )
    m_max = max(v[2] for v in vals)
    q = 0.9 / 1.1
    a_cap = min(U, m_max / math.sqrt((0.9 * FY) ** 2 - 3 * tau_max**2))
    hi = max(tau_max / (0.6 * 1.1 * FY), q * q * U + (q - q * q) * a_cap)
    lo, _, _, _, w = max(vals, key=lambda v: v[0])
    assert lo <= hi + 1e-10 and hi <= q * U + 1e-10
    return dict(
        storey=int(geo["storey"]),
        cut=geo["cut"],
        plate_mm=geo["plate_mm"],
        design_peak=U,
        nominal_witness=max(v[1] for v in vals),
        expected_lower=lo,
        expected_upper=hi,
        expected_status=(
            "Above" if lo > 1 else ("Within bound" if hi <= 1 else "Unresolved")
        ),
        witness=w["criterion"],
        record_s=w["record_s"],
        N_kN=w["plate_N_kN"],
        M_kNm=w["plate_M_kNm"],
        V_kN=w["plate_V_kN"],
    )


def _headers(layout, headers):
    assert len(headers) == len({x["beam"] for x in headers}) == 100
    for r in headers:
        V, N, M = [abs(float(r["sample_" + k])) for k in ("V_kN", "N_kN", "M_kNm")]
        veq = V + 2 * M / 2.0 + N * math.tan(math.radians(float(r["angle_deg"])))
        assert math.isclose(
            veq / float(r["design_kN"]), float(r["sampled_combined_ref"]), rel_tol=1e-8
        )
        assert math.isclose(
            float(r["design_kN"]), 0.87 * float(r["nominal_kN"]), rel_tol=1e-8
        )
    gov = lambda k: max(headers, key=lambda r: float(r[k]))
    x = gov("sampled_combined_ref")
    return dict(
        layout=layout,
        headers=len(headers),
        yield_class_count=sum(h["screen"] == "YIELDED" for h in headers),
        over_design_shear=sum(float(h["diagonal_shear_ref"]) > 1 for h in headers),
        peak_shear_over_nominal=float(gov("nominal_ref")["nominal_ref"]),
        peak_rotation_ratio=float(gov("rotation_screen")["rotation_screen"]),
        rotation_beam=gov("rotation_screen")["beam"],
        sampled_over_design=sum(float(h["sampled_combined_ref"]) > 1 for h in headers),
        sampled_over_nominal=sum(
            0.87 * float(h["sampled_combined_ref"]) > 1 for h in headers
        ),
        sampled_combined_design=float(x["sampled_combined_ref"]),
        sampled_combined_nominal=0.87 * float(x["sampled_combined_ref"]),
        combined_beam=x["beam"],
        storey=x["storey"],
        record_s=x["sample_record_s"],
        shear_term_kN=abs(float(x["sample_V_kN"])),
        moment_term_kN=abs(float(x["sample_M_kNm"])) * 2 / 2.0,
        axial_term_kN=abs(float(x["sample_N_kN"]))
        * math.tan(math.radians(float(x["angle_deg"]))),
        nominal_kN=x["nominal_kN"],
    )


def main(target):
    """[REF docs/source/docs/validation/20261231_REVIEW62/wall62.py.md] Keep sampled histories separate from exact original T3 extrema."""
    target.mkdir(parents=True, exist_ok=False)
    summaries, flags, headers = [], [], []
    (ref,) = [
        r
        for r in _rows(ROOT / "NONLINEAR_STRENGTH/References.csv")
        if r["member"] == "Steel plates"
    ]
    for case, issue in [("M0", 60), ("M2", 59), ("M4", 58), ("M5", 59), ("M6", 59)]:

        def source(table):
            return _rows(ROOT / f"REVIEW_{issue}" / f"{case}Wall{table}{issue}.csv")

        cuts = source("Cuts")
        lookup = {x["cut"]: [] for x in cuts}
        assert len(cuts) == len(lookup) == 375
        for x in source("Peaks"):
            lookup[x["cut"]].append(x)
        data = [dict(layout=case, **_compare(c, lookup[c["cut"]])) for c in cuts]
        flags.extend(r for r in data if r["design_peak"] > 1)
        worst = max(data, key=lambda r: r["expected_lower"])
        (sampled,) = [float(v) for k, v in ref.items() if k.startswith(case + " ")]
        upper = max(r["expected_upper"] for r in data)
        assert sampled <= upper + 1e-6
        summaries.append(
            dict(
                layout=case,
                cuts=len(data),
                original_09_peak=max(r["design_peak"] for r in data),
                over_09=sum(r["design_peak"] > 1 for r in data),
                nominal_lower=max(r["nominal_witness"] for r in data),
                sampled_11=sampled,
                expected_lower=worst["expected_lower"],
                expected_upper=upper,
                above=sum(r["expected_lower"] > 1 for r in data),
                uncertain=sum(r["expected_status"] == "Unresolved" for r in data),
                within_bound=sum(r["expected_upper"] <= 1 for r in data),
                witness_cut=worst["cut"],
                record_s=worst["record_s"],
            )
        )
        headers.append(_headers(case, source("Headers")))
        (summary,) = source("Summary")
        assert int(summary["NMV_above"]) == summaries[-1]["over_09"]
        assert int(summary["yielded"]) == headers[-1]["yield_class_count"]
    for name, records in [
        ("PlateFlags", flags),
        ("PlateSummary", summaries),
        ("HeaderSummary", headers),
    ]:
        _write(target / (name + "62.csv"), records)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
