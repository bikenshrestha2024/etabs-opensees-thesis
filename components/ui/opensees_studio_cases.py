"""Earthquake load cases, analyses, combinations and sized dampers for the two Studio project files.

[REF docs/source/components/ui/opensees_studio_cases.py.md]

The forces, periods, spectrum and damper sizes come from saved project results. Nothing is solved here.
"""
from __future__ import annotations

import json
from pathlib import Path

AXES = ("X", "Y")
MODES, MODAL_DAMPING, SPECTRUM_DAMPING = 40, 0.025, 0.05
PERIODS = tuple(round(0.05 * i, 2) for i in range(1, 121))
DRIFT_RESULT = "ESM_Drift_and_PDelta.json"


def latest_static_basis(case, state):
    """Newest saved site values and adopted periods of this exact model, or None.

    [REF docs/source/components/ui/opensees_studio_cases.py.md]
    """
    found = []
    folder = Path(case.root) / "09_SOFTWARE_DIAGNOSTICS" / "Run_All_Checks"
    for path in folder.glob(f"*/DRIFT_{state}/{DRIFT_RESULT}"):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if (saved["model_sha256"], saved["config_sha256"], saved["limit_state"]) == (case.model_sha256, case.config_sha256, state):
            found.append((path.stat().st_mtime, path, saved))
    return max(found, key=lambda row: row[0])[1:] if found else None


def static_earthquake_patterns(case, state, basis):
    """Unfactored storey forces and torsion moments: {(axis, eccentricity): {master node: six components}}.

    [REF NBC105-2025 §6.1, printed p. 38 and components/nbc105/linear_foundation_combinations.py _esm_loads]
    """
    from components.equivalent_static.calculation_and_gui import read_story_csv
    from components.equivalent_static.code_basis import calculate_esm
    from components.nbc105.linear_foundation_combinations import ECCENTRICITY, _esm_loads, _floor_geometry

    site = basis["site"]
    stories = read_story_csv(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    widths = _floor_geometry(case.payload, sorted(case.payload["diaphragms"], key=lambda g: g["master_xyz"][2]))
    out = {}
    for index, axis in enumerate(AXES):
        saved = basis["esm_axes"][axis]
        esm = calculate_esm(stories, period_s=saved["adopted_s"], soil_type=site["soil"], zoning_factor_z=site["Z"],
                            importance_factor_i=site["I"], limit_state=state, r_mu=site["rmu"], omega_u=site["omegau"],
                            omega_s=site["omegas"], diagnostic_reference=True)
        if abs(esm["base_shear_kN"] - saved["base_shear_kN"]) > 1e-6 * saved["base_shear_kN"]:
            raise ValueError(f"The {state} {axis} static forces differ from the saved drift check. Run it again.")
        for ecc, sign in ECCENTRICITY.items():
            out[axis, ecc] = {node: [float(v) for v in vector] for node, vector in
                              _esm_loads(esm, index, widths[axis], sign).items()}
    return out


def design_spectrum(state, site):
    """Design spectrum of the MRSM stage as (periods in s, accelerations in m/s²).

    [REF NBC105-2025 §§4.1.1, 4.2, 7.1, printed pp. 21–22, 27, 40 through components/response_spectrum/model_analysis.py design_cd]
    """
    from components.nbc105.constants import GRAVITY_M_S2
    from components.response_spectrum.model_analysis import design_cd

    config = dict(site, limit_state=state)
    return list(PERIODS), [GRAVITY_M_S2 * design_cd(t, config) for t in PERIODS]


def earthquake_catalog(case, schedule):
    """Patterns, signed static combinations and spectrum combinations that this case can support.

    [REF docs/source/components/ui/opensees_studio_cases.py.md]
    """
    from components.nbc105.linear_foundation_combinations import _signed_response_terms

    catalog = dict(patterns=[], static=[], spectra={}, peaks=[], not_exported=[], sources=[])
    ready = [r for r in schedule if r["status"] == "REQUIRES_RESPONSE_BASIS"]
    for state in ("ULS", "SLS"):
        rows = [r for r in ready if r["state"] == state]
        if not rows:
            continue
        found = latest_static_basis(case, state)
        if found is None:
            catalog["not_exported"].append(f"{state} earthquake cases: run the ESM drift stage in Run all checks first.")
            continue
        path, basis = found
        catalog["sources"].append(path.relative_to(case.root).as_posix())
        names = {}
        for (axis, ecc), loads in static_earthquake_patterns(case, state, basis).items():
            names[axis, ecc] = f"ESM {state} E{axis} {'+' if ecc == 'Eplus' else '-'}5% ecc"
            catalog["patterns"].append(dict(name=names[axis, ecc], loads=sorted(loads.items())))
        catalog["spectra"][state] = design_spectrum(state, basis["site"])
        if state == "ULS":
            # Never pair a signed initial case with another run's ESM vectors.
            initial = path.parent.parent / "IS_INITIAL" / "Initial.json"
            if initial.is_file():
                from components.model.linear_layout_matrix import bound
                from components.nbc105.esm_drift_pdelta import checked_initial_rows
                data = json.loads(initial.read_bytes())
                bound(data, case.model_sha256, case.config_sha256)
                checked = checked_initial_rows(data, case.payload, json.loads(case.config_path.read_bytes()), static=basis)
                rows.extend(dict(row, method="ESM") for row in checked)
                catalog["sources"].append(initial.relative_to(case.root).as_posix())
            else:
                catalog["not_exported"].append("Run IS initial P-Delta and ULS ESM together to include §7.2(d).")
        seen = set()
        for row in rows:
            terms = [[name, factor] for name, factor in row["load_pattern_factors"].items() if factor]
            lateral = _signed_response_terms(row)
            if row["method"] == "ESM":
                catalog["static"].append(dict(name=row["case"], gravity=terms,
                                              earthquake=[[names[axis, ecc], factor] for axis, factor, ecc in lateral]))
                continue
            # A spectrum result is a peak without sign, so one combination covers both signs.
            parts = tuple((axis, abs(factor)) for axis, factor, _ in lateral)
            key = tuple(map(tuple, terms)), parts
            if key not in seen:
                seen.add(key)
                stem = row["case"].replace("_POS", "").replace("_NEG", "").split(f"_{row['system'].upper()}")[0]
                catalog["peaks"].append(dict(name=stem, state=state, gravity=terms, earthquake=list(map(list, parts))))
    catalog["not_exported"] += sorted({f"{r['case']}: {r['status']}. {r['note']}".strip() for r in schedule
                                       if r["status"] not in ("REQUIRES_RESPONSE_BASIS", "STATIC_LOADS_BOUND")})
    return catalog


def portable_fields(catalog, patterns, excitation, motions, first_analysis):
    """Extra load patterns, spectra, analyses and combinations of the OpenSeesPy edition.

    [REF docs/source/components/ui/opensees_studio_cases.py.md]
    """
    ids = {p["name"]: p["id"] for p in patterns}
    next_id = max([*ids.values(), *(e["id"] for e in excitation)], default=0) + 1
    loads = []
    for row in catalog["patterns"]:
        ids[row["name"]] = next_id
        loads.append(dict(id=next_id, name=row["name"], type="Plain", time_series_id=1,
                          nodal_loads=[dict(node_id=n, forces=v) for n, v in row["loads"]]))
        next_id += 1
    analyses, combinations = [], []

    def add(kind, name, **fields):
        analyses.append(dict(id=first_analysis + len(analyses), type=kind, name=name, **fields))
        return analyses[-1]["id"]

    def static(name, terms):
        return add("Static", name, constraints="Transformation", system="UmfPack", algorithm="Newton", tolerance=1e-6,
                   p_delta=True, pattern_ids=[ids[n] for n, _ in terms], pattern_factors=[f for _, f in terms])

    for state in ("ULS", "SLS"):
        cases = [static(row["name"], row["gravity"] + row["earthquake"]) for row in catalog["static"]
                 if row["name"].startswith(f"ESM_{state}_")]
        if cases:
            combinations.append(dict(id=len(combinations) + 1, name=f"ESM_{state}_ENVELOPE", combination_type="Envelope",
                                     terms=[dict(ref_id=i, factor=1.0) for i in cases]))
    # These signed runs use the same NBC lateral patterns, but form no part of
    # either NBC envelope.
    for row in catalog["static"]:
        if row["name"].startswith("IS_INITIAL_"):
            static(row["name"], row["gravity"] + row["earthquake"])
    spectra, gravity_cases = [], {}

    def gravity(terms):
        key = tuple(map(tuple, terms))
        if key not in gravity_cases:
            gravity_cases[key] = static(f"SEISMIC_GRAVITY_{len(gravity_cases) + 1}", terms)
        return gravity_cases[key]

    if catalog["spectra"]:
        modal = add("Modal", f"MODAL_{MODES}", n_modes=MODES)
        cases = {}
        for state, (periods, accelerations) in catalog["spectra"].items():
            spectra.append(dict(id=len(spectra) + 1, name=f"NBC 105:2025 {state} design spectrum", periods=periods,
                                accelerations=accelerations, damping_ratio=SPECTRUM_DAMPING))
            for direction, axis in enumerate(AXES, 1):
                cases[state, axis] = add("ResponseSpectrum", f"MRSM_{state}_{axis}_CENTRED", modal_case_id=modal,
                                         spectrum_id=spectra[-1]["id"], direction=direction, combination="CQC")
        for row in catalog["peaks"]:
            combinations.append(dict(id=len(combinations) + 1, name=row["name"], combination_type="LinearAdd", terms=[
                dict(ref_id=gravity(row["gravity"]), factor=1.0),
                *(dict(ref_id=cases[row["state"], axis], factor=factor) for axis, factor in row["earthquake"])]))
        uls = next((row["gravity"] for row in catalog["peaks"]), None)
        for a, b in zip(motions[::2], motions[1::2], strict=True) if uls else ():
            for order, pair in (("XY", (a, b)), ("YX", (b, a))):
                wanted = [f"{r['event']} {r['component']} → {axis}" for r, axis in zip(pair, AXES)]
                add("Transient", f"LTHA_{a['event']}_{order}", dt=a["dt"], n_steps=min(a["npts"], b["npts"]) - 1,
                    pattern_ids=[next(e["id"] for e in excitation if e["name"] == name) for name in wanted],
                    constraints="Transformation", system="UmfPack", modal_damping=MODAL_DAMPING, modal_damping_modes=MODES,
                    preload_case_ids=[gravity(uls)])
    return dict(load_patterns=loads, analyses=analyses, combinations=combinations, spectra=spectra)


def horizontal_masses(payload):
    """Seismic mass per node in tonnes, as the thesis model applies it.

    [REF components/model/assembly.py SOURCE_DISTRIBUTED]
    """
    supports = payload.get("supports", {})
    return {int(n): (0.0 if all(supports.get(str(n), [0] * 6)[:2]) else float(m), float(m))
            for n, m in payload.get("nodal_mass", {}).items()}


def sized_dampers(case):
    """Damper legs, replaced brace tags and the nominal size from the saved sizing review, or None.

    [REF components/nonlinear_time_history/damped_outrigger.py select_devices]
    """
    from components.nonlinear_time_history.damped_outrigger import host_element_tags, select_devices
    from components.ui.studio_device_workflow import _receipt

    path = _receipt(case)
    if not path.is_file():
        return None
    review = json.loads(path.read_bytes())
    legs = select_devices(case, review)
    return dict(legs=legs, hosts=host_element_tags(case.payload, legs) if legs else [], nominal=review["selected"])
