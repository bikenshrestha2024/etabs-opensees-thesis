"""Cross-module consistency matrix: gravity, ESM, MRSM, modal and the nonlinear model.

Reads saved result JSON files (nothing is recomputed, nothing edited) and flags where the modules disagree about the
model identity, support case, mass policy, periods, base shear and weights.  A flag is a review item, not a verdict.
[REF AGENTS.md "Soil C primary NLTHA data invariants"; NBC105-2025 §5.1, §7.4, §7.5, printed pp. 28–30, 41 (repo citations)]
"""
import argparse, json
from pathlib import Path


def _j(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig")) if p else None


def build_matrix(modal=None, mrsm=None, esm=None, gravity=None, nonlinear_modal=None, tol_pct=0.5):
    """Return {'rows': [...], 'flags': [...]} from already-parsed result dicts (any may be None)."""
    rows, flags = [], []

    def add(item, a_name, a, b_name, b, rel_tol=None, note=""):
        if a is None or b is None:
            rows.append(dict(item=item, a=f"{a_name}={a}", b=f"{b_name}={b}", status="NOT_AVAILABLE", note=note)); return
        if rel_tol is None:
            ok = a == b
        else:
            ok = abs(a - b) <= rel_tol / 100.0 * max(abs(a), abs(b), 1e-12)
        rows.append(dict(item=item, a=f"{a_name}={a}", b=f"{b_name}={b}", status="CONSISTENT" if ok else "DIFFERENT", note=note))
        if not ok: flags.append(item)

    m = mrsm or {}
    first = m.get("X_E0") or {}
    add("model SHA-256", "modal", (modal or {}).get("model_sha256"), "MRSM", first.get("model_sha256"))
    add("support case", "modal", ((modal or {}).get("selected_support_case_verification") or {}).get("selected_profile"), "MRSM", first.get("support_case"))
    add("seismic mass policy", "modal", (modal or {}).get("seismic_mass_policy"), "MRSM", first.get("seismic_mass_policy"))
    add("gravity profile", "modal", (modal or {}).get("gravity_profile"), "MRSM", first.get("gravity_profile"))
    add("limit state", "modal", (modal or {}).get("limit_state"), "MRSM", first.get("limit_state"))
    add("mass participation X %", "modal", (modal or {}).get("cumulative_UX_percent"), "MRSM", first.get("mass_participation_percent"), 1e-6)
    if esm and first:
        add("reference ESM base shear kN", "ESM", esm.get("base_shear_kN"), "MRSM reference", first.get("reference_ESM_base_shear_kN"), 1e-6)
        add("MRSM scaled base shear = ESM", "MRSM scaled", first.get("scaled_modal_base_shear_kN"), "ESM", esm.get("base_shear_kN"), 1e-6,
            "NBC 105 §7.5 scaling")
    if esm:
        add("ESM support case", "ESM", esm.get("support_case"), "MRSM", first.get("support_case"))
        w = esm.get("total_seismic_weight_kN")
        g = (gravity or {}).get("applied_vertical_load_kN")
        if w is not None and g is not None:
            rows.append(dict(item="seismic weight vs full gravity", a=f"ESM Table 5-1 weight={w:.2f} kN", b=f"gravity applied={g:.2f} kN",
                             status="DIFFERENT_BY_DESIGN", note=f"{g - w:+.2f} kN ({(g / w - 1) * 100:+.2f} %): seismic weight (Table 5-1) is a different case from 1.0D+1.0L, plus fixed-node weight"))
    if gravity:
        e = gravity.get("equilibrium_error_percent")
        rows.append(dict(item="gravity equilibrium", a=f"error={e:.3g} %", b=f"tolerance={gravity.get('equilibrium_tolerance_percent')} %",
                         status="CONSISTENT" if e is not None and e <= gravity.get("equilibrium_tolerance_percent", tol_pct) else "DIFFERENT", note="total reaction balance only; not native ETABS acceptance"))
    # periods
    p = {}
    nb = ((modal or {}).get("NBC_5_1_period_check") or {})
    for ax in ("X", "Y"):
        p[ax] = dict(rayleigh=nb.get(f"rayleigh_{ax}_s"), empirical_amplified=nb.get(f"amplified_empirical_{ax}_s"),
                     adopted=nb.get(f"adopted_design_period_{ax}_s"), modal_candidate=nb.get(f"candidate_modal_period_{ax}_s"))
    if nonlinear_modal:
        pe = nonlinear_modal.get("periods_s") or []
        p["nonlinear_T1_s"] = nonlinear_modal.get("model_period_T1_s")
        p["nonlinear_first_modes_s"] = pe[:3]
    rows.append(dict(item="period register", a=json.dumps(p, default=str), b="stiffness basis modal: "
                     + str(((modal or {}).get("modal_model_basis_audit") or {}).get("case_stiffness_basis")),
                     status="DIFFERENT_BY_BASIS", note="Linear modal (gross shell) and the nonlinear fibre model have different stiffness; compare only like with like."))
    return {"rows": rows, "flags": flags}


def to_markdown(m):
    out = ["# Cross-module consistency matrix", "", "Review items only; nothing recomputed.", "", "| Item | A | B | Status | Note |", "|---|---|---|---|---|"]
    for r in m["rows"]:
        out.append(f"| {r['item']} | {r['a']} | {r['b']} | {r['status']} | {r['note']} |")
    out += ["", "Flags: " + (", ".join(m["flags"]) if m["flags"] else "none"), ""]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("modal", "mrsm", "esm", "gravity", "nonlinear_modal"):
        ap.add_argument("--" + k.replace("_", "-"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    m = build_matrix(_j(a.modal), _j(a.mrsm), _j(a.esm), _j(a.gravity), _j(a.nonlinear_modal))
    Path(a.out).with_suffix(".json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    Path(a.out).write_text(to_markdown(m), encoding="utf-8")
    print("rows", len(m["rows"]), "flags", m["flags"])


if __name__ == "__main__":
    main()
