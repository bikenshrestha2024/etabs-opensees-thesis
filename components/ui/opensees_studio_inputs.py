"""Translate the GUI's verified load ledger and motion inputs for both Studios.

[REF docs/source/components/ui/opensees_studio_inputs.py.md]
"""
from __future__ import annotations

from hashlib import sha256
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.load_case_purpose import GRAVITY_ONLY_FACTORS, classify_load_pattern
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.linear_combination_schedule import build_schedule
from components.ui import opensees_studio_cases
from components.nonlinear_time_history.soil_c_nltha_suite import EVENT_ORDER, FIELD_TYPE, register_rows
from components.shared.file_hashing import sha256_file
from tools.verify_matched_waveforms import read_checked_matched


SLAB_TRANSFER_ACTION = "SLAB_TRANSFER_REVIEW"
SLAB_TRANSFER_LABEL = "Diaphragm and slab load transfer"
LINEAR_COMBINATIONS_ACTION = "NBC105_LINEAR_COMBINATIONS"
LINEAR_COMBINATIONS_LABEL = "NBC 105:2025 load cases and combinations"


def _motion_folder(case):
    return require_unlinked_export_path(case.root / "09_SOFTWARE_DIAGNOSTICS" /
                                        "OpenSees_Studio" / case.model_sha256 / "Motions")


def _identity(case):
    return dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                source_edb_sha256=case.source_edb_sha256)


def _publish_samples(folder, values):
    content = "".join(f"{sample!r}\n" for sample in values).encode("ascii")
    digest = sha256(content).hexdigest()
    target = require_unlinked_export_path(folder / f"{digest}.txt")
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if sha256_file(target) != digest:
            raise ValueError(f"Studio motion cache content changed for {target.name}.")
    else:
        with NamedTemporaryFile(dir=folder, delete=False) as stream:
            stage = Path(stream.name)
            stream.write(content)
        try:
            stage.replace(target)
        finally:
            stage.unlink(missing_ok=True)
    return digest


def link_registered_motions(case, source_folder):
    """Verify and link the GUI's eight registered A/B pairs on this export.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    source = require_unlinked_export_path(Path(source_folder)).resolve(strict=True)
    folder = _motion_folder(case)
    register = register_rows()
    entries = []
    for event in EVENT_ORDER:
        for component in ("A", "B"):
            row = register[event, component]
            path = require_unlinked_export_path(source / row["source_filename"])
            checked, values = read_checked_matched(path, row)
            if checked["status"] != "SOURCE_REGISTER_MATCH":
                raise ValueError(f"{event} {component} does not match the GUI waveform register.")
            entries.append(dict(event=event, component=component, source=str(path),
                                source_sha256=checked["sha256"], dt=checked["dt_s"],
                                npts=checked["samples"], duration=checked["end_time_s"],
                                content_hash=_publish_samples(folder, values)))
    path = folder / "Linked_Motions.json"
    atomic_json(path, dict(schema=1, identity=_identity(case), records=entries))
    return path


def _linked_motions(case):
    folder = _motion_folder(case)
    path = require_unlinked_export_path(folder / "Linked_Motions.json")
    if not path.is_file():
        return []
    data = json.loads(path.read_bytes())
    if data.get("schema") != 1 or data.get("identity") != _identity(case):
        raise ValueError("The linked time series belong to a different export.")
    register = register_rows()
    expected = [(event, component) for event in EVENT_ORDER for component in ("A", "B")]
    records = data["records"]
    if [(r["event"], r["component"]) for r in records] != expected:
        raise ValueError("The linked motion catalog has incomplete or duplicate components.")
    for row in records:
        original = register[row["event"], row["component"]]
        digest = row["content_hash"]
        if (row["source_sha256"] != original["matched_sha256"] or len(digest) != 64
                or any(c not in "0123456789abcdef" for c in digest)
                or not math.isclose(row["dt"], float(original["matched_dt_s"]), abs_tol=1e-10)
                or not math.isclose(row["duration"], float(original["matched_end_time_s"]), abs_tol=1e-8)
                or row["npts"] != round(row["duration"] / row["dt"]) + 1):
            raise ValueError(f"Invalid linked time series metadata for {row['event']} {row['component']}.")
        samples = require_unlinked_export_path(folder / f"{digest}.txt")
        if sha256_file(samples) != digest:
            raise ValueError(f"Studio motion samples changed for {row['event']} {row['component']}.")
        row["samples_path"] = samples.as_posix()
    return records


def linked_gui_pairs(case):
    """Return the pinned original waveform inputs for the two GUI history forms.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    motions = _linked_motions(case)
    return [
        dict(pair_id=a["event"].replace(" ", "-"), field_type=FIELD_TYPE[a["event"]],
             x_path=a["source"], y_path=b["source"],
             x_sha256=a["source_sha256"], y_sha256=b["source_sha256"])
        for a, b in zip(motions[::2], motions[1::2], strict=True)
    ]


def linked_gui_pairs_for_export(folder):
    """Find the linked inputs from the main GUI's selected export folder.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    owner = require_unlinked_export_path(Path(folder) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio")
    if not any(owner.glob("*/Motions/Linked_Motions.json")):
        return []
    from components.ui.opensees_studio_case import load_case

    return linked_gui_pairs(load_case(folder))


def motion_choice(case, pairs, selected=None):
    """Persist a subset of a verified catalogue without truncating it.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    path = require_unlinked_export_path(_motion_folder(case) / "Selection.json")
    catalogue = {p["pair_id"]: [p["x_sha256"], p["y_sha256"]] for p in pairs}
    if not catalogue or len(catalogue) != len(pairs):
        raise ValueError("Link unique registered earthquake pairs before selecting.")
    identity = dict(case=_identity(case), catalogue=catalogue)
    if selected is None:
        if not path.is_file():
            return []
        saved = json.loads(path.read_bytes())
        if saved["identity"] != identity:
            raise ValueError("The saved motion selection changed. Reselect the registered pairs.")
        ids = saved["pairs"]
    else:
        ids = list(selected)
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= catalogue.keys():
        raise ValueError("Select one or more distinct registered pairs.")
    if selected is not None:
        atomic_json(path, dict(identity=identity, pairs=ids))
    return ids


def restore_motion_choice(gui, case, pairs):
    """[REF docs/source/components/ui/opensees_studio_inputs.py.md]"""
    if not pairs or not hasattr(gui, "pair_selector"):
        return
    ids = motion_choice(case, pairs)
    if not ids:
        return
    selector = gui.pair_selector
    if selector.manifest.get().strip() or selector.rows != pairs:
        raise ValueError("The history form changed its linked inputs. Check the motion manifest.")
    selector.clear()
    for i, row in enumerate(pairs):
        if row["pair_id"] in ids:
            selector.list.selection_set(i)
    selector.update()


def _verified_config(case):
    config = require_unlinked_export_path(case.config_path).read_bytes()
    if sha256(config).hexdigest() != case.config_sha256:
        raise ValueError("The load configuration changed. Reopen the current export.")
    return json.loads(config)


def linked_linear_combinations(case, *, method=None, state=None, zoning=None):
    """Build both elastic analysis schedules from the same Studio case.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    if not case.payload.get("unfactored_patterns"):
        return []
    return build_schedule(case.payload, _verified_config(case), method=method, state=state, zoning=zoning,
                          review_root=getattr(case, "root", None),
                          model_sha256=case.model_sha256, model_config_sha256=case.config_sha256)


def _load_catalog(case):
    saved = case.payload.get("unfactored_patterns", {})
    if not saved:
        return [], [], []
    config = _verified_config(case)
    explicit = config.get("seismic_load_categories", {})
    patterns = []
    for tag, (name, values) in enumerate(sorted(saved.items(), key=lambda pair: pair[0].casefold()), 1):
        category = classify_load_pattern(name, explicit_category=explicit.get(name))
        loads = sorted((int(node), vector) for node, vector in values.items() if any(vector))
        patterns.append(dict(id=tag, name=name, category=category, loads=loads))
    if len({row["name"].casefold() for row in patterns}) != len(patterns):
        raise ValueError("Load-pattern names must be unique in both Studio editions.")
    configured = config.get("gravity_factors", {})
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in configured.values()):
        raise ValueError("Invalid gravity factor in the verified export configuration.")
    profiles = []
    for name, factors in (
        ("GRAVITY_1.0D_1.0L", {p["name"]: GRAVITY_ONLY_FACTORS[p["category"]]
                             for p in patterns if p["category"] in GRAVITY_ONLY_FACTORS}),
        ("AS_CONFIGURED", configured),
    ):
        terms = [dict(pattern_id=p["id"], name=p["name"], factor=factors[p["name"]])
                 for p in patterns if p["loads"] and p["name"] in factors and factors[p["name"]] != 0]
        if name == "GRAVITY_1.0D_1.0L" and any(p["name"] not in factors for p in patterns if p["loads"]):
            continue  # The GUI needs a reviewed classification before this case can be defined.
        if terms:
            profiles.append(dict(name=name, terms=terms))
    schedule = build_schedule(case.payload, config, model_sha256=case.model_sha256, review_root=getattr(case, "root", None),
                              model_config_sha256=case.config_sha256)
    for row in schedule:
        if row["status"] == "STATIC_LOADS_BOUND":
            factors = row["load_pattern_factors"]
            terms = [dict(pattern_id=p["id"], name=p["name"], factor=factors[p["name"]])
                     for p in patterns if p["name"] in factors]
            profiles.append(dict(name="NBC105_" + row["case"], terms=terms))
    return patterns, profiles, schedule


def studio_input_fields(case, suffix):
    """Adapt one load and motion catalog to the two native project schemas.

    [REF docs/source/components/ui/opensees_studio_inputs.py.md]
    """
    patterns, profiles, schedule = _load_catalog(case)
    motions = _linked_motions(case)
    plain_series = [dict(id=1, name="Static load ramp", type="Linear")] if patterns else []
    series, excitation, ogunc_records, tcl_records = [], [], [], []
    for tag, row in enumerate(motions, 1):
        name = f"{row['event']} {row['component']}"
        dt, npts, duration = (row[key] for key in ("dt", "npts", "duration"))
        path, digest = row["samples_path"], row["content_hash"]
        note = f"Registered Acc(g), source SHA-256 {row['source_sha256']}"
        ogunc_records.append(dict(id=tag, name=name, source_path=path, content_hash=digest,
                                  format="single_column", dt=dt, npts=npts, accel_units="g",
                                  total_duration=duration, source_note=note))
        tcl_records.append(dict(tag=tag, name=name, path=path, format="single_column",
                                dt=dt, npts=npts, scale=1.0, note=note))
        series.append(dict(id=tag + 1, name=name, type="Path", record_id=tag,
                           dt=dt, factor=GRAVITY_M_S2))
        for direction, axis in enumerate(("X", "Y"), 1):
            excitation.append(dict(id=len(patterns) + len(excitation) + 1, name=f"{name} → {axis}",
                                   type="UniformExcitation", direction=direction, accel_series_id=tag + 1))

    earthquake = opensees_studio_cases.earthquake_catalog(case, schedule) if patterns else dict(
        patterns=[], static=[], spectra={}, peaks=[], not_exported=[], sources=[])
    trace = dict(earthquake_cases=dict(
        static_patterns=[p["name"] for p in earthquake["patterns"]], static_combinations=[r["name"] for r in earthquake["static"]],
        spectrum_combinations=[r["name"] for r in earthquake["peaks"]], sources=earthquake["sources"],
        not_exported=earthquake["not_exported"]), static_series=plain_series, load_patterns=[
        dict(id=p["id"], name=p["name"], category=p["category"], nodal_load_count=len(p["loads"]))
        for p in patterns], gravity_profiles=profiles,
        linear_design_combinations=schedule, motion_series=[
        dict(id=i + 2, name=f"{row['event']} {row['component']}", dt=row["dt"], npts=row["npts"],
             sha256=row["source_sha256"]) for i, row in enumerate(motions)],
        uniform_excitation=excitation)
    if suffix == ".osmodel":
        fields = dict(time_series=plain_series + series, ground_motions=ogunc_records,
                      load_patterns=[dict(id=p["id"], name=p["name"], type="Plain", time_series_id=1,
                                          nodal_loads=[dict(node_id=n, forces=v) for n, v in p["loads"]])
                                     for p in patterns] + excitation,
                      analyses=[dict(id=i, type="Static", name=p["name"], constraints="Transformation",
                                     pattern_ids=[t["pattern_id"] for t in p["terms"]],
                                     pattern_factors=[t["factor"] for t in p["terms"]])
                                for i, p in enumerate(profiles, 1)])
        extra = opensees_studio_cases.portable_fields(earthquake, patterns, excitation, motions, len(profiles) + 1)
        for key, rows in extra.items():
            if rows:
                fields[key] = fields.get(key, []) + rows
        if patterns:
            fields["view"] = {"show_loads": False}
    else:
        kinds = dict(DEAD="Dead", STORAGE_LIVE="Live", OTHER_LIVE="Live", ROOF_LIVE="Live")
        tcl_loads = [
            dict(node=n, case=p["name"], values=[*v[:3], *(1000 * moment for moment in v[3:])])
            for p in [*patterns, *earthquake["patterns"]] for n, v in p["loads"]
        ]
        fields = dict(
            cases=[dict(name=p["name"], kind=kinds.get(p["category"], "Other"),
                        note="Unfactored equivalent nodal loads from the thesis assembly") for p in patterns] + [
                dict(name=p["name"], kind="Seismic", note="Unfactored NBC 105:2025 static earthquake force, factor 1.0")
                for p in earthquake["patterns"]],
            nodal_loads=[dict(tag=i, **row) for i, row in enumerate(tcl_loads, 1)],
            self_weight={}, combos=[dict(name=p["name"], kind="Add",
                                         factors=[[t["name"], t["factor"]] for t in p["terms"]])
                                    for p in profiles] + [
                dict(name=r["name"], kind="Add", factors=r["gravity"] + r["earthquake"]) for r in earthquake["static"]],
            ground_motions=tcl_records)
    return fields, trace
