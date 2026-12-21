"""Beam torsion check for the NBC 105:2025 Table 3-1 note (10% torsional stiffness).

Usage: python beam_torsion_check.py <gravity Member_Actions.csv> <mrsm_dir>
Combines |T| per beam: gravity 1.0D+1.0L (bounds D+0.3L) + MRSM envelope max over all
six cases. Compares with the ACI 318 threshold and cracking torques for a 600x800 M45 beam.
"""
import csv, math, sys
from collections import defaultdict
from pathlib import Path

def peaks(path):
    out = defaultdict(float)
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["category"] == "BEAM":
                out[r["solver_tag"]] = max(out[r["solver_tag"]], abs(float(r["T_kNm"])))
    return out

grav = peaks(sys.argv[1])
seis = defaultdict(float)
for p in Path(sys.argv[2]).glob("ULS_*_Member_Actions.csv"):
    for k, v in peaks(p).items():
        seis[k] = max(seis[k], v)
fc = 0.8 * 45            # fc' ~ 0.8 fck, MPa
b, h = 0.6, 0.8
acp, pcp = b * h, 2 * (b + h)
tth = 0.083 * math.sqrt(fc) * 1e3 * acp ** 2 / pcp   # kN m (lambda=1, phi omitted)
tcr = 4 * tth
comb = sorted(grav[k] + seis.get(k, 0.0) for k in grav)
g15 = sorted(1.5 * v for v in grav.values())
print(f"beams {len(comb)} seismic envelope peak {max(seis.values()):.1f} kN m")
print(f"seismic comb max {comb[-1]:.1f} p95 {comb[int(.95*len(comb))]:.1f} "
      f"n>Tth {sum(v > tth for v in comb)} n>Tcr {sum(v > tcr for v in comb)}")
print(f"gravity x1.5 max {g15[-1]:.1f} n>Tth {sum(v > tth for v in g15)} n>Tcr {sum(v > tcr for v in g15)}")
print(f"Tth {tth:.1f} Tcr {tcr:.1f} max/Tcr {comb[-1]/tcr:.3f}")
