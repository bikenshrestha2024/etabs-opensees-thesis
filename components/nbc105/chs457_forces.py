"""Check signed static actions and CQC component bounds of the rib-free trial.
[REF docs/validation/CHS457.md]
"""

import ast
import hashlib
import json
import math

import numpy as np

from components.nbc105 import chs457 as trial
from components.nbc105 import combination_checks as combos
from components.nbc105 import p28_move_members as members
from components.nbc105 import p28_move_report as report
from components.nbc105 import p28_recorders as rec
from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS
from components.nbc105.p28_channels import align
from components.nbc105.p28_linear import FRAME_SOLVER_TAG_BASE as BASE
from components.nbc105.p28_linear import NAMES, rd, require, rows, save, sha256_file
from components.nbc105.wall_section_actions import _terms
from components.ui.opensees_studio_case import load_case

DEVICES = dict(zip(NAMES, (0, 0, 20, 0, 20, 0, 40), strict=True))
DESIGN = dict(
    zip(
        NAMES,
        (
            "267c47f92d8c3829052b19e6eafa945cd6244b479b879dbfb08a2cc802e2e725",
            "0917bcd25519bfbec16bc03a415272eebcfc6d493233f04632246c022f3b2f6e",
            "ec8c5baeac8082dc407372c166c029af277f93e60fa48c448c08ad3c74c02cbe",
            "1d81987404d3d83f299c2f2bbaee85b9e8c762cf9cf6243ae7bb7d5828acd44a",
            "ffe6173c4c6b00a8617c0d1660b651e4a7916fb9b5f74f32cb7259e372b75205",
            "9c2f42cfb459b74042ebd00daab8e18f6fc817a39f277cbd7eeb99231ed2c1d3",
            "37b4459b2e39d6a0294f30e8673fecbb50d1702e15070610bff7814df970ae51",
        ),
        strict=True,
    )
)


NET20_DESIGN = {
    "M0": "5a3ce3de5e65b2b0640d380616577e03d5a52757f4dd9fa2558425238d7f947e",
    "M1": "3819b5860d9a4d09f61b51f9894b550f5be86ae18332cb6a8116fe45b5016f4e",
    "M2": "00b8f194ce2981c32718203502bca425d2a748dd077c5dd56721524ca325b291",
    "M3": "3a59eb9a2e66ffe56019b9f2909f868e206c8fe62bb1d2d2f028db22b16bb5ab",
    "M4": "6231187c6975b58e541b4613a460ee048bd574f7c1b5bb9ad4e6a82725d353ee",
    "M5": "041e4468473c9f887308c2efedf3c755f31cdfffdf4a1732299607c909c55750",
    "M6": "056218c616a6a66bd331c9ab41691e9149a23ca607f458d4ce5ec80d84caba78"
}


def schedule(root, study, name):
    """Use one approved input identity per study. No cross-study fallbacks. [REF docs/validation/NET20_406.md]"""
    from components.nbc105 import chs406
    current = study.name == chs406.NET20
    if current:
        _, folder, timestamp = chs406.profile(study)
        root20 = root.parent / folder / name / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
        require(max(p.parent.name for p in root20.glob("*/Reinforcement_Design.json") if p.parent.name.replace("_","").isdigit()) == timestamp,
                "Newer CHS20 reinforcement available. Reconcile its model and refresh all seven pins.")
        source = root.parent / folder
        expected = NET20_DESIGN[name]
    else:
        source, timestamp, expected = root, "20261226_114843", DESIGN[name]
    path = source / name / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN" / timestamp / "Reinforcement_Design.json"
    require(sha256_file(path) == expected, "unexpected schedule " + name)
    return path


def verify(root, study, name, *, geometry=None, net45=False):
    """Cross-check a completed replay with its pinned source and independent model. [REF docs/validation/CHS457.md]"""
    run = study / "Run"
    folder = run / name
    direct = root / "OpenSees_Python" / trial.EXPORT
    files = trial.mv.receipt(folder)
    from components.nbc105 import chs406
    if net45:
        require(geometry is None, "select a single net study")
        expected=chs406.plan(root, name, study=study)
        geometry=root.parent / chs406.profile(study)[1]
    else:
        expected = trial.plan(root, name)
    if geometry is not None and not net45:
        # Only the frame/connection topology comes from the M45 Studio file.
        # Grade-specific results must carry the wall card inside the domain hash.
        from components.nbc105.chs457_net import wall_card
        expected["wall_trial"] = wall_card()
    text = (direct / (name + ".py")).read_text(encoding="utf-8-sig")
    data = ast.literal_eval(text.split("\nINPUT = ", 1)[1].split("\n#", 1)[0].strip())
    expected.update(
        reference_model=expected["model"],
        reference_full_kN=data["fullWeight"],
        reference_seismic_kN=sum(data["weights"]),
    )
    sha = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    spec = json.loads((folder / "Trial.json").read_bytes())
    current = json.loads((folder / "complete.json").read_bytes())
    require(
        json.loads(json.dumps(expected)) == spec
        and current["model_sha256"] == sha
        and current["layout"] == name
        and current["stage"] == "all",
        "trial identity",
    )
    case = load_case((study if geometry is None else geometry) / name)
    p = case.payload
    require(
        math.isclose(
            p["gravity_by_pattern_kN"]["Live"],
            NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS["other_live"]
            * current["inputs"]["liveWeight"],
            abs_tol=0.001,
        )
        and math.isclose(
            p["total_downward_load_kN"] + 0.7 * current["inputs"]["liveWeight"],
            current["gravity_kN"],
            abs_tol=0.01,
        ),
        "independent gravity",
    )
    for tag, leg in expected["changes"].items():
        f = p["frames"][tag - BASE]
        a = f["properties"]
        require(
            f["object"] == leg["member"]
            and f["nodes"] == leg["nodes"]
            and not a.get("ribs_m")
            and tuple(a["round_m"]) == (chs406.profile(study)[0] if net45 else trial.SIZE)
            and np.allclose(
                [a["A"], a["Iy"], a["Iz"]],
                [leg["area"], leg["iy"], leg["iz"]],
                atol=1e-12,
                rtol=0,
            ),
            "studio section",
        )
    spec.update(
        dampers=DEVICES[name],
        beams=[],
        added_kN={"BEAM": 0, "BRACE": sum(spec["storey_kN"]), "STUB": 0},
    )
    info, initial, spectra = report._verify_outputs(
        direct, run, name, (), spec, current, {"inputs": data}, sha, files
    )
    for k in (
        "levels",
        "deeper",
        "beam_added_kN",
        "stub_added_kN",
        "uls_old_mrsm_pct",
        "sls_old_mrsm_pct",
    ):
        info.pop(k)
    info.update(
        model=case.model_sha256,
        config=case.config_sha256,
        source_config=spec["config"],
        reinforcement=NET20_DESIGN[name] if study.name == chs406.NET20 else DESIGN[name],
    )
    for r in spectra:
        r.pop("old_mrsm")
    return info, initial, spectra, case, current, files


def _faces(section, offsets):
    # At a wall face there is no eccentric arm. Each local component is a signed
    # permutation, so the corresponding single CQC magnitude is preserved exactly.
    ids = []
    signs = []
    cuts = []
    for index, axis, ends in section.line_faces:
        require(len(ends) == 2 and axis in (0, 1), "coupling ends")
        cuts.append(section.cuts[index])
        for half, (tag, end) in enumerate(ends):
            terms = sorted(
                (k, d, z) for k, d, z in _terms(axis, 1 - 2 * half, 0.0, True) if z
            )
            require(
                [k for k, d, z in terms] == list(range(6)) and end in (0, 1),
                "face mapping",
            )
            ids.append([offsets[tag] + 6 * end + d for k, d, z in terms])
            signs.append([z for k, d, z in terms])
    require(
        len(cuts) == len({c["member"] for c in cuts}) == 100
        and np.unique(ids).size == 1200,
        "coupling coverage",
    )
    return cuts, np.array(ids).reshape(-1, 2, 6), np.array(signs).reshape(-1, 2, 6)


def _actions(root, study, name, p, current, files):
    from components.nbc105.chs457_walls import sections

    batch = root / "OpenSees_Python" / trial.EXPORT / "Run"
    nodes, tags = rec._ids(batch, name)
    widths, _ = rec._family_widths(batch, name, nodes, tags)
    offsets = dict(
        zip(tags[widths == 12], (widths.cumsum() - widths)[widths == 12], strict=True)
    )
    place = {}
    for r in rows(batch.parent / (name + "_Elements.csv")):
        if r["family"] not in ("BEAM", "COLUMN", "BRACE"):
            continue
        idx = int(r["element"]) - BASE
        f = p["frames"][idx]
        require(
            idx >= 0
            and f["object"] == r["source"]
            and f["category"] == r["family"]
            and idx not in place
            and f["nodes"] == [int(r["node_1"]), int(r["node_2"])],
            "frame mismatch",
        )
        place[idx] = len(place)
    require(len(place) == 3750 + trial.LEGS[name], "active count")
    basis = np.array([p["frames"][i]["basis"] for i in place])
    require(
        np.allclose(basis @ basis.transpose(0, 2, 1), np.eye(3))
        and np.all(np.linalg.det(basis) > 0),
        "basis",
    )
    ids = np.array([offsets[i + BASE] for i in place])[:, None] + np.arange(12)
    a = rd.Actions.__new__(rd.Actions)
    a.walls, wall_ids, signs = _faces(sections(root, name), offsets)

    def read(key, modal=False):
        path = key + ("_elements.npz" if modal else "_domain.npz")
        require(path in files, "unverified actions")
        with np.load(study / "Run" / name / path, allow_pickle=False) as x:
            v = align(tags, widths, x["tags"], x["sizes"], x["global_end_forces"])
        require(not modal or np.all(v[wall_ids] >= 0), "negative CQC")
        frame = v[ids]
        if modal and study.name == "NET20_406":
            # Every active frame force comes from K(preload) times modal displacements.
            # The opening links are linear and use the independently verified original cuts.
            from components.nbc105 import net20_frames
            frame = net20_frames.read(study, name, key, current["model_sha256"],
                                      np.array(list(place))+BASE)
        return members._section(frame, basis, modal), v[wall_ids] * (
            1 if modal else signs
        )

    groups = {}
    a.names = []
    a.signed = []
    a.adjacent = {}
    stack = []
    for group, keys in members._cases(current["inputs"]).items():
        groups[group.removesuffix("_bound")] = slice(
            len(a.names), len(a.names) + len(keys)
        )
        modal = group.startswith("MRSM")
        if modal:
            preload = read(keys[0][:3] + "_preload")
        for key in keys:
            a.names.append(key)
            a.signed.append(not modal)
            f, w = read(key, modal)
            stack.append(
                (*preload, f, w)
                if modal
                else (f, w, np.zeros_like(f), np.zeros_like(w))
            )
    a.frame_g, a.wall_g, a.frame_e, a.wall_e = map(np.stack, zip(*stack, strict=True))
    return a, place, groups


def extrema(center, bounds):
    """Separate compression and tension as positive magnitudes. [REF docs/validation/CHS457.md]"""
    require(
        np.isfinite(center).all() and np.isfinite(bounds).all() and np.all(bounds >= 0),
        "invalid bounds",
    )
    return max(0.0, float(np.max(bounds - center))), max(
        0.0, float(np.max(center + bounds))
    )


def _braces(name, p, a, place, groups):
    free = rd.brace_free_lengths(p)
    for i, at in place.items():
        f = p["frames"][i]
        if f["category"] != "BRACE":
            continue
        q = f["properties"]
        radius = math.sqrt(min(q["Iy"], q["Iz"]) / q["A"])
        alpha = rd.brace_curve(q["section"])
        cap = [
            rd.brace_strengths(q["A"] * 1e6, L / radius, rd.BRACE_FY, alpha)
            for L in (free[i], f["length"])
        ]
        row = {
            "layout": name,
            "brace": f["object"],
            "tag": i + BASE,
            "full_m": f["length"],
            "face_m": free[i],
            "full_KL_r": f["length"] / radius,
            "fy_MPa": rd.BRACE_FY,
            "alpha": alpha,
            "yield_kN": cap[0][0],
            "face_kN": cap[0][1],
            "full_kN": cap[1][1],
        }
        for label, part in groups.items():
            c, t = extrema(a.frame_g[part, at, :, 0], a.frame_e[part, at, :, 0])
            row[label + "_C_kN"] = c
            row[label + "_T_kN"] = t
            for k, (y, b) in zip(("face", "full"), cap, strict=True):
                row[label + "_" + k] = max(c / b, t / y)
        yield row


def _checks(name, p, a, place, groups, design):
    records = []
    summary = []
    for family, fn in (
        ("coupling_beams", combos._coupling_beams),
        ("columns", combos._columns),
        ("beams", combos._beams),
    ):
        schedule = design[family]
        uses = np.stack(list(fn(p, schedule, a, place)))
        require(
            uses.shape == (len(schedule), len(a.names))
            and np.isfinite(uses).all()
            and np.min(uses) >= 0,
            "member use",
        )
        table = [
            {
                "layout": name,
                "family": family,
                "member": r.get("beam", r.get("column")),
                "zone": r.get("zone", ""),
            }
            for r in schedule
        ]
        if family == "coupling_beams":
            for r, t in zip(schedule, table, strict=True):
                t.update(
                    bars=" x ".join(str(z) for z in r["diagonal_bars"]),
                    provided_mm2=r["diagonal_provided_mm2"],
                )
        for label, sl in groups.items():
            u = uses[:, sl]
            peak = u.argmax(axis=1)
            maximum = u.max(axis=1)
            for i, r in enumerate(table):
                r[label] = maximum[i]
                r[label + "_case"] = a.names[sl][peak[i]]
            worst = int(maximum.argmax())
            summary.append(
                {
                    "layout": name,
                    "family": family,
                    "action": label,
                    "count": len(schedule),
                    "over": int((maximum > 1 + 1e-9).sum()),
                    "peak": maximum[worst],
                    "member": table[worst]["member"],
                    "zone": table[worst]["zone"],
                    "case": table[worst][label + "_case"],
                    "basis": "CQC absolute upper bound"
                    if label.startswith("MRSM")
                    else "signed",
                }
            )
        records.extend(table)
    return records, summary


def extract(root, study, name, *, geometry=None,net45=False):
    """Process one verified run. No response-history solver. [REF docs/validation/CHS457.md]"""
    info, initial, spectra, case, current, files = verify(root, study, name, geometry=geometry,net45=net45)
    from components.nbc105 import chs406
    source = schedule(root, study, name)
    design = json.loads(source.read_bytes())
    require(design["model_sha256"] == info["model" if study.name == chs406.NET20 else "reference"], "cross-layout schedule")
    p = case.payload
    a, place, groups = _actions(root, study, name, p, current, files)
    braces = list(_braces(name, p, a, place, groups))
    table, summary = _checks(name, p, a, place, groups, design)
    if study.name == chs406.NET20:
        info.update(frame_receipt=sha256_file(study/"Frame20"/name/"Audit.csv"))
    result = {
        "Layouts": [info],
        "Initial": initial,
        "Spectra": spectra,
        "Braces": braces,
        "Members": summary,
        "Coupling": [r for r in table if r["family"] == "coupling_beams"],
        "Frames": [r for r in table if r["family"] != "coupling_beams"],
    }
    for key, data in result.items():
        if data:
            save(study / "Extract" / name / (key + ".csv"), data)
    return result


def combine(study):
    """Join only complete, unmodified extracts. [REF docs/validation/CHS457.md]"""
    for name in NAMES:
        path = study / "Extract" / name / "Layouts.csv"
        (r,) = rows(path)
        if study.name == "NET20_406":
            require(r.get("frame_receipt") == sha256_file(study/"Frame20"/name/"Audit.csv")
                    and r["reinforcement"] == NET20_DESIGN[name], "stale member extract")
        require(
            r["layout"] == name
            and sha256_file(study / "Run" / name / "Verified.json") == r["manifest"],
            "receipt",
        )
    for key in (
        "Layouts",
        "Initial",
        "Spectra",
        "Braces",
        "Members",
        "Coupling",
        "Frames",
    ):
        data = []
        for name in NAMES:
            if key == "Braces" and not trial.LEGS[name]:
                continue
            group = rows(study / "Extract" / name / (key + ".csv"))
            require(all(r["layout"] == name for r in group), "mixed extracts")
            data.extend(group)
        save(study / "Forces" / (key + ".csv"), data)
