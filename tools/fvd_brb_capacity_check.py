"""FVD capacity / stroke envelope and BRB qualification-metric check against repo-held literature.

Sources (all in LITERATURE/, text read earlier in the repo, standards NOT opened):
  L010 Korkmaz & Kircil (2026) Table 4: rated force 100/250/500/750 kN, stroke 7.6/7.6/10.2/10.2 cm.
  L012 Guerrero Bobadilla et al., L054 Aguaguina et al. (2019): BRB cumulative inelastic deformation >= 200*dby (AISC 341), mu_max.
NOT covered by any repo source: FVD temperature effect and FVD fatigue/wear life. Those need the vendor prototype-test
report (ASCE 7 Chapter 18 / EN 15129 route, text not opened here) and are reported as MISSING, never defaulted.
[REF LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md L010, L012, L054]
"""
import argparse, json, math
from pathlib import Path

RATED = [(100.0, 0.076), (250.0, 0.076), (500.0, 0.102), (750.0, 0.102)]  # kN, m  (L010 Table 4)
MAX_RATED_KN, MAX_STROKE_M = 750.0, 0.102


def fvd_envelope(cd_kn_s_m, velocities_m_s=(0.02, 0.05, 0.10, 0.20), alpha=1.0):
    """Force at a velocity and the number of 750 kN catalogue devices in parallel it would take (alpha=1 law F=Cd*v)."""
    if not (math.isfinite(cd_kn_s_m) and cd_kn_s_m > 0):
        raise ValueError("Cd must be finite and positive")
    rows = []
    for v in velocities_m_s:
        f = cd_kn_s_m * abs(v) ** alpha
        rows.append({"velocity_m_s": v, "force_kN": f, "catalogue_750kN_devices_in_parallel": math.ceil(f / MAX_RATED_KN)})
    return rows


def stroke_check(peak_disp_m):
    """Compare a device stroke demand (m, peak) with the largest catalogue stroke; None demand stays UNKNOWN."""
    if peak_disp_m is None:
        return "UNKNOWN_NEEDS_NLTHA_DEMAND"
    return "WITHIN_CATALOGUE_STROKE" if abs(peak_disp_m) * 2 <= MAX_STROKE_M else "EXCEEDS_CATALOGUE_STROKE"


def brb_metrics(axial_deformation_m, yield_deformation_m):
    """mu_max and cumulative inelastic deformation in units of dby from a brace axial-deformation history."""
    if not yield_deformation_m or yield_deformation_m <= 0:
        raise ValueError("yield deformation dby must be positive")
    d = [float(x) for x in axial_deformation_m]
    mu = max((abs(x) for x in d), default=0.0) / yield_deformation_m
    cum = sum(max(0.0, abs(b - a) - 0.0) for a, b in zip(d, d[1:])) / yield_deformation_m
    return {"mu_max": mu, "cumulative_travel_over_dby": cum,
            "AISC341_min_cumulative_inelastic_dby": 200.0,
            "note": "total travel is an upper bound of cumulative INELASTIC deformation; compare only after removing the elastic part"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lot", required=True); p.add_argument("--peaks"); p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    lot = json.loads(Path(a.lot).read_text(encoding="utf-8"))
    peaks = json.loads(Path(a.peaks).read_text(encoding="utf-8"))["data"] if a.peaks else {}
    rows = []
    for key, item in lot["assignments"].items():
        tag = key.split(":")[1]; cd = item["parameters"]["Cd"]
        pd = max((peaks.get(o, {}).get(tag, {}).get("peak_disp_m", 0.0) for o in peaks), default=None) if peaks else None
        rows.append({"device": key, "Cd_kN_s_m": cd, "envelope": fvd_envelope(cd), "stroke_check": stroke_check(pd),
                     "peak_disp_m_in_run": pd, "temperature_effect": "MISSING_NO_SOURCE_IN_REPO",
                     "fatigue_wear_life": "MISSING_NO_SOURCE_IN_REPO"})
    Path(a.out).write_text(json.dumps({"scope": "literature envelope screen, not a qualification", "rows": rows}, indent=1), encoding="utf-8")
    print("wrote", a.out, "devices", len(rows))


if __name__ == "__main__":
    main()
