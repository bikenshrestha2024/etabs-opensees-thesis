"""Recompute signed equilibrium and equal-damping CQC from the P36 study files."""
from pathlib import Path
import csv,hashlib
import json
import sys

import numpy as np


def export(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit(root, study):
    summary, modal = [], []
    for i, count in enumerate((3750, 3770, 3750, 3806, 3786, 3862, 3822)):
        if i not in (0,1,3,5):continue
        model = f"M{i}"
        for state in ("ULS", "SLS"):
            name = "MRSM_Results_V132.json"
            path, = (study/model/"05_MRSM/RUNS"/state).rglob(name)
            new=json.loads(path.read_bytes())
            with (study/model/"OpenSees_Complete_Model_Data_V118.json").open('rb') as f:
                expected=hashlib.file_digest(f,"sha256").hexdigest()
            assert len(new)==6
            for case,r in sorted(new.items()):
                assert r["model_sha256"]==expected
                assert r["modal_tangent_frame_count"] == count
                assert r["modal_support_recovery"] == "GRAVITY_TANGENT"
                with (path.parent/f"{state}_{case}_Modal_Force_Equilibrium_V132.csv").open(encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
                assert len(rows) == len(r["modal_rows"]) == 40
                omega = np.array([a["omega_rad_s"] for a in r["modal_rows"]])
                b = omega[None, :] / omega[:, None]
                # Five percent damping in both directions and limit states.
                rho = .02*(1+b)*b**1.5 / ((1-b**2)**2 + .01*b*(1+b)**2)
                def cqc(v):
                    return float(np.sqrt(v @ rho @ v) * r["force_scale"])
                def col(key):
                    return np.array([float(row[key]) for row in rows])
                v = col("modal_inertia_base_shear_kN")
                reaction = col("modal_support_reaction_kN")
                native = col("native_support_kN")
                np.testing.assert_allclose(v, r["modal_base_shears_kN"])
                np.testing.assert_allclose(reaction, native+col("tangent_increment_kN"), atol=1e-9)
                np.testing.assert_allclose(v+reaction, col("error_kN"), atol=1e-9)
                np.testing.assert_allclose([cqc(v), cqc(reaction)],
                    [r["scaled_modal_base_shear_kN"], r["scaled_support_base_shear_kN"]], rtol=1e-9)
                relevant = abs(v) > max(1., abs(v).max()*1e-4)
                peak = 100*abs((v+reaction)[relevant]/v[relevant]).max()
                error = 100*abs(cqc(v)-cqc(reaction))/cqc(v)
                np.testing.assert_allclose([peak, error], [r["modal_force_equilibrium_max_relevant_percent"],
                                                          r["support_cqc_error_percent"]], atol=1e-10)
                assert peak < 0.001 and error < 0.001
                label = dict(layout=model, state=state, case=case)
                summary.append(dict(**label, frames=count, peak_drift_pct=100*max(v["design_drift_ratio"] for v in r["stories"]),
                    corrected_mode_pct=peak, inertia_CQC_kN=cqc(v), raw_support_CQC_kN=cqc(native),
                    corrected_support_CQC_kN=cqc(reaction), corrected_CQC_pct=error,
                    scale=r["force_scale"], model_sha256=r["model_sha256"]))
                for j, row in enumerate(rows):
                    assert int(row["mode"]) == r["modal_rows"][j]["mode"]
                    modal.append(dict(**label, omega_rad_s=omega[j], relevant=int(relevant[j]), **row))
    assert len(summary) == 48 and len(modal) == 1920
    out = root
    export(out/"Spectrum.csv", summary)
    export(out/"Modal.csv", modal)
    for key in ("corrected_mode_pct", "corrected_CQC_pct"):
        top = max(summary, key=lambda r: r[key])
        print(key, top["layout"], top["state"], top["case"], top[key])


if __name__ == "__main__":
    assert __debug__
    audit(*map(Path, sys.argv[1:]))
