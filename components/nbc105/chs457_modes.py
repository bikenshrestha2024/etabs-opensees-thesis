"""Replay identical signed eigenfields and integrate pier cuts before CQC.
[REF docs/validation/CHS457.md]
"""

import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from components.nbc105 import chs457 as trial
from components.nbc105 import chs457_walls as walls
from components.nbc105.p28_linear import NAMES, require, sha256_file


def project(obj, tags, sizes, modal):
    """Take four separate signed cuts including a simultaneous total. [REF docs/validation/CHS457.md]"""
    mesh = obj.native_mesh
    offsets = walls._offsets(np.asarray(tags), np.asarray(sizes), mesh.elements)

    def ids(keys, width):
        return (
            np.array([offsets[t] for t in keys])[:, None] + np.arange(width)
        ).ravel()

    rc = ids(obj.tags, 24)
    plate = ids([mesh.plates[t] for t in obj.tags], 24)
    corner = ids(obj.links, 30)
    mat = obj.map[: 375 * 12]
    shell = mat[:, : len(rc)]
    rc_force = (shell @ modal[:, rc].T).T
    plate_force = (shell @ modal[:, plate].T).T
    corner_force = (mat[:, len(rc) :] @ modal[:, corner].T).T
    return np.stack(
        [rc_force, plate_force, corner_force, rc_force + plate_force + corner_force],
        axis=1,
    ).reshape(len(modal), -1)


def replay(root, study, name, *, net45=False):
    """Replay only spectra. Refuse any change in reference response. [REF docs/validation/CHS457.md]"""
    from components.nbc105 import chs406
    spec = chs406.plan(root,name) if net45 else trial.plan(root, name)
    source = root / "OpenSees_Python" / trial.EXPORT / (name + ".py")
    folder = study / "Run" / name
    _, sha = walls._identity(folder, name, net45=net45)
    card = json.loads((folder / "Trial.json").read_bytes()).get("wall_trial")
    if card is not None:
        from components.nbc105.chs457_net import wall_card

        require(card == wall_card(45 if net45 else 60), "invalid net wall card")
        spec["wall_trial"] = card
    report = json.loads((folder / "complete.json").read_bytes())
    target = study / "Modes" / name
    target.mkdir(exist_ok=False, parents=True)
    obj = walls.sections(root, name)
    text = trial.mv.rewrite(source.read_text(encoding="utf-8-sig"), spec)
    start = text.index("            envelope = np.concatenate([cqc(modal")
    end = text.index("            print(state, key, results[key]", start)
    # Retain the native excitation, participation, CQC kernel and scale.
    text = (
        text[:start]
        + """            if not i and not ecc:
                pier = integrate(tags,sizes,modal)
            result = scale*cqc(pier*gamma[:,None],rho)
            np.save(folder/(prefix+"_pier.npy"),result.reshape(4,375,2,6))
"""
        + text[end:]
    )
    ns = {
        "__name__": "_chs_projection",
        "__file__": str(source),
        "integrate": lambda *args: project(obj, *args),
    }
    exec(compile(text, str(source), "exec"), ns)  # noqa: S102
    ns["INPUT"] = report["inputs"]
    checks = []
    with threadpool_limits(limits=1):
        for state in ("uls", "sls"):
            found = ns["_spectrum"](target, state, report[state]["reference"])
            modes = state + "_modes.csv"
            t0 = np.loadtxt(folder / modes, delimiter=",")[:, 0]
            t1 = np.loadtxt(target / modes, delimiter=",")[:, 0]
            require(np.allclose(t0, t1, rtol=1e-6, atol=1e-9), "mode change")
            for key, items in found.items():
                original = report[state]["mrsm"][key]
                for k in ("raw_kN", "scaled_kN", "mass_pct", "scale", "drift"):
                    require(
                        np.isclose(original[k], items[k], rtol=1e-5, atol=1e-8),
                        "changed spectrum " + k,
                    )
                path = target / (state + "_" + key + "_pier.npy")
                v = np.load(path, allow_pickle=False)
                require(
                    v.shape == (4, 375, 2, 6)
                    and np.isfinite(v).all()
                    and np.min(v) >= 0,
                    "pier signals",
                )
                checks.append(
                    {
                        "layout": name,
                        "trial": sha,
                        "case": state + "_" + key,
                        "period_error_s": max(abs(t1 - t0)),
                        "base_error_kN": abs(
                            original["scaled_kN"] - items["scaled_kN"]
                        ),
                        "drift_error": abs(original["drift"] - items["drift"]),
                        "file": sha256_file(path),
                    }
                )
    require(len(checks) == 12, "spectrum count")
    from components.nbc105.p28_linear import save

    save(target / "Audit.csv", checks)


def _wall_rows(root, study, info, *, net45=False):
    from components.nbc105 import chs457_forces as ff
    from components.nbc105.p28_linear import rows
    from components.nbc105.p28_move_members import _cases
    from components.nonlinear_time_history.wall_steel_plates import elastic_use

    name = info["layout"]
    archive = study / "Walls" / name / "Signed.npz"
    require(
        sha256_file(archive) == info["archive_sha256"] and info["signed_cases"] == "36",
        "static cuts",
    )
    folder = study / "Modes" / name
    checks = rows(folder / "Audit.csv")
    require(len(checks) == len({r["case"] for r in checks}) == 12, "modal count")
    modal = {}
    for r in checks:
        key = r["case"]
        path = folder / (key + "_pier.npy")
        require(
            path.resolve().parent == folder.resolve()
            and r["trial"] == info["model"]
            and r["layout"] == name
            and sha256_file(path) == r["file"],
            "modal source",
        )
        modal[key] = np.load(path, allow_pickle=False)
    schedule = (
        root
        / name
        / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
    )
    require(sha256_file(schedule) == ff.DESIGN[name], "wall schedule")
    design = json.loads(schedule.read_bytes())["walls"]
    with np.load(archive, allow_pickle=False) as v:
        stat = {
            k: np.concatenate([a, a.sum(axis=0, keepdims=True)])
            for k, a in zip(v["cases"], v["actions"], strict=True)
        }
        members = v["members"]
        elevations = v["z_m"]
        faces = v["faces"]
        require(
            tuple(faces) == ("bottom", "top") and elevations.shape == (375, 2),
            "pier faces",
        )
    require(
        len(design) == len(set(members)) == 225
        and set(members) == {r["pier"] for r in design},
        "wall identity",
    )
    current = json.loads((study / "Run" / name / "complete.json").read_bytes())
    require(info["model"] == current["model_sha256"], "changed wall trial")
    card = json.loads((study / "Run" / name / "Trial.json").read_bytes()).get(
        "wall_trial"
    )
    if card is not None:
        from components.nbc105.chs457_net import wall_card

        require(card == wall_card(45 if net45 else 60), "invalid wall properties")
    combos = _cases(current["inputs"])
    keys_by_group = {
        group.removesuffix("_bound"): keys for group, keys in combos.items()
    }
    values = {}
    for group, keys in combos.items():
        if group.startswith("MRSM"):
            preload = stat[keys[0][:3] + "_preload"]
            values[group.removesuffix("_bound")] = np.stack(
                [abs(preload) + modal[k] for k in keys]
            )
        else:
            values[group] = abs(np.stack([stat[k] for k in keys]))
    for row in design:
        idx = np.flatnonzero(members == row["pier"])
        L, b, t = row["length_mm"], row["thickness_mm"], row["plate_mm"]
        require(t == 28 and b == 600 and L > 0, "section")
        if card is not None:
            # [REF NBC105-2025 Annex A §5.2, p. 77] Keep the archived IS
            # reference labelled and separate from this grade-dependent limit.
            row = dict(row, shear_stress_limit_MPa=0.62 * np.sqrt(card["grade_MPa"]))
        for group, x in values.items():
            # Total is obtained from the signed layers in every mode before CQC.
            rc, steel, _, total = np.moveaxis(np.take(x, idx, axis=2), 1, 0)
            shear = total[..., 1]
            case_idx, strip, face = np.unravel_index(shear.argmax(), shear.shape)
            gross = shear.max() * 1000 / (0.8 * b * L)
            net = rc[..., 1].max() * 1000 / (0.8 * (b - t) * L)
            plate, _ = elastic_use(row, steel[..., 0], steel[..., 4], steel[..., 1])
            yield {
                "layout": name,
                "pier": row["pier"],
                "action": group,
                "L_mm": L,
                "L_over_b": L / b,
                "gross_MPa": gross,
                # [REF VIVA/14D_SYSTEM_EVIDENCE.md] L175 Fig. 12 uses the full web.
                # Same cut, different denominator. Leave both design indices unchanged.
                "web_average_MPa": total[..., 1].max() * 1000 / (b * L),
                "rc_net_MPa": net,
                "saved_limit_MPa": row["shear_stress_limit_MPa"],
                "gross_index": gross / row["shear_stress_limit_MPa"],
                "rc_net_index": net / row["shear_stress_limit_MPa"],
                "IS_saved_limit_MPa": row["is_limit_MPa"],
                "IS_fixed_reference": gross / row["is_limit_MPa"],
                "plate_V_kN": steel[..., 1].max(),
                "plate_V_index": plate["plate_shear_use"],
                "plate_interaction": plate["plate_use"],
                "V_case": keys_by_group[group][case_idx],
                "V_face": faces[face],
                "V_z_m": elevations[idx[strip], face],
                "V_total_kN": shear[case_idx, strip, face],
            }


def build(root, study, *, net45=False):
    """Join mode-wise and static results at the physical pier. [REF docs/validation/CHS457.md]"""
    from components.nbc105.p28_linear import rows, save

    index = rows(study / "Walls/Index.csv")
    require([r["layout"] for r in index] == list(NAMES), "layouts")
    save(
        study / "Modes/Audit.csv",
        (r for n in NAMES for r in rows(study / "Modes" / n / "Audit.csv")),
    )
    save(
        study / "Modes/WallChecks.csv",
        (r for entry in index for r in _wall_rows(root, study, entry, net45=net45)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("name", choices=NAMES)
    args = parser.parse_args()
    replay(args.root.resolve(), args.study.resolve(), args.name)
