"""How every stiffness of the building model is calculated: one Excel and one Word file with formulas, sources and comments.

    python -m components.validation.stiffness_basis_report --case "<case folder>" "<folder of launcher 41>" ... [--static "<case>=<csv>"]

Launcher 41 writes both files for its own case. The module changes no model. It reads the members of a saved case, repeats the hand calculation
and compares it with the numbers of the program.

[REF NBC105-2025 §3.4 and Table 3-1, printed pp. 18–19: effective stiffness of cracked members]
[REF NBC105-2025 §1.3, printed p. 5, and §5.4.1.2, printed p. 33: soft storey]
[REF NBC105-2025 §6.3 Eq. 6.3(1), printed p. 39: share of each floor in the lateral force]
[REF IS 16700:2023 Table 5, p. 7: bending stiffness of a slab on beams, adopted for this project]
[REF docs/source/components/validation/stiffness_basis_report.py.md]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median

from components.nbc105.constants import GRAVITY_M_S2 as G, NBC105_TABLE_3_1_FLEXURAL as TABLE

DATA, CONFIG = "OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json"
RESPONSES, REVIEW = "NBC105_Irregularity_Response_V134.csv", "NBC105_Irregularity_Review_V134.json"
WORKBOOK, REPORT = "Stiffness_Basis.xlsx", "Stiffness_Basis.docx"
FIGURES = ("Stiffness_Method.png", "Stiffness_by_Storey.png")
REFERENCE, STATIC = "Reference load, 1% of the weight", "Static earthquake load, NBC §6.3"
STATES = ("ULS", "SLS")
SOFT, SOFT_MEAN = .7, .8        # [REF NBC105-2025 §5.4.1.2, printed p. 33]
HEAD = 4                        # header row of every table in the workbook
SCOPE = "Research output, not a design approval."

# --- sources and comments ---------------------------------------------------------------------------------------------------

_NBC = dict(kind="Code", title="NBC 105:2025 Seismic Design of Buildings in Nepal", year="2025", doi="",
            authors="Department of Urban Development and Building Construction (DUDBC), Government of Nepal",
            link="https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf",
            checked="Clause text read in the official PDF")
_DOI = "DOI, title and authors matched on Crossref"
SOURCES = [
    _NBC | dict(key="N1", place="§3.4 and Table 3-1, printed pp. 18–19", used_for="Cracked stiffness of beams, columns and walls; 10% torsion for compatibility torsion; gross steel"),
    _NBC | dict(key="N2", place="§1.3, printed p. 5, and §5.4.1.2, printed p. 33", used_for="Soft storey: below 70% of the storey above or below 80% of the mean of the three storeys above"),
    _NBC | dict(key="N3", place="§5.4.1.1, printed p. 33", used_for="Weak storey. This is a strength check and is not covered by a stiffness table"),
    _NBC | dict(key="N4", place="§5.1.1 Eq. 5.1(1), printed p. 28", used_for="Rayleigh period from the floor movements of the same model"),
    _NBC | dict(key="N5", place="§5.5.3, printed p. 37", used_for="Storey drift must use the effective stiffness of §3.4"),
    _NBC | dict(key="N6", place="§6.3 Eq. 6.3(1), printed p. 39", used_for="Share of each floor in the static earthquake force, with the exponent k"),
    _NBC | dict(key="N7", place="§8.1.1.3, printed p. 42, and §9.3.1.3, printed p. 45", used_for="P-Delta effects in time history analysis"),
    _NBC | dict(key="N8", place="§9.3.1.1, printed p. 45", used_for="Nonlinear members must follow yield, loss of strength and loss of stiffness"),
    dict(key="S1", kind="Code", title="IS 16700:2023 Criteria for Structural Safety of Tall Concrete Buildings", authors="Bureau of Indian Standards", year="2023",
         doi="", link="https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf", place="Table 5, p. 7",
         used_for="Bending stiffness of the slab, which stands on beams: 0.25 Ig (strength) and 0.35 Ig (service). Adopted by the project owner", checked="Values as recorded in the project code basis"),
    dict(key="S2", kind="Code", title="IS 456:2000 Plain and Reinforced Concrete, Code of Practice", authors="Bureau of Indian Standards", year="2000", doi="", link="",
         place="Cl. 6.2.3.1, printed p. 16", used_for="Ec = 5000√fck. The clause expects a scatter of ±20%", checked="Clause checked in the code"),
    dict(key="P1", kind="Report", title="Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03, PEER Report 2017/06",
         authors="PEER Tall Buildings Initiative", year="2017", doi="", link="https://peer.berkeley.edu/", place="Table 4-3, PDF p. 73",
         used_for="Coupling beams of the elastic and the nonlinear model: bending 0.07(ln/h) EcIg, not above 0.3, shear 0.4 EcAg and axial 1.0 EcAg", checked="Table read, printed p. 4-24"),
    dict(key="S3", kind="Code", title="ASCE/SEI 41-23 Seismic Evaluation and Retrofit of Existing Buildings", authors="American Society of Civil Engineers", year="2023",
         doi="10.1061/9780784416112", link="", place="§7.5.1, printed pp. 130–131",
         used_for="A beam element with bending and shear deformation for the coupling beams in linear analysis", checked="Clause read"),
    dict(key="P2", kind="Paper", title="A continuum mechanics based four-node shell element for general non-linear analysis",
         authors="Eduardo N. Dvorkin; Klaus-Jürgen Bathe", year="1984", doi="10.1108/eb023562", link="", place="Engineering Computations 1(1), 77–88",
         used_for="ShellMITC4 element of the walls and slabs", checked=_DOI),
    dict(key="P3", kind="Paper", title="Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls",
         authors="Kristijan Kolozvari; Carlos N. López; Leonardo M. Massone", year="2023", doi="10.1016/j.engstruct.2023.116700", link="",
         place="Engineering Structures 294, 116700", used_for="E_SFI_MVLEM_3D wall element of the nonlinear model", checked=_DOI),
    dict(key="P4", kind="Paper", title="Theoretical Stress-Strain Model for Confined Concrete", authors="J. B. Mander; M. J. N. Priestley; R. Park", year="1988",
         doi="10.1061/(ASCE)0733-9445(1988)114:8(1804)", link="", place="Journal of Structural Engineering 114(8), 1804–1826",
         used_for="Confined concrete inside the hoops of beams, columns and wall ends", checked=_DOI),
    dict(key="P5", kind="Paper", title="Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading",
         authors="Sarven Akcelyan; Dimitrios G. Lignos; Tsuyoshi Hikino", year="2018", doi="10.1016/j.soildyn.2018.06.021", link="",
         place="Soil Dynamics and Earthquake Engineering 113, 488–502", used_for="Damper as a spring in line with a viscous dashpot", checked=_DOI),
    dict(key="W1", kind="Software", title="OpenSeesPy: Python library for the OpenSees finite element framework", authors="Minjie Zhu; Frank McKenna; Michael H. Scott",
         year="2018", doi="10.1016/j.softx.2017.10.009", link="https://openseespydoc.readthedocs.io/en/latest/",
         place="SoftwareX 7, 6–11. Command pages elasticBeamColumn, ElasticMembranePlateSection and ViscousDamper", used_for="Meaning of the stiffness input of each element",
         checked=_DOI + ". Command pages read"),
]
COMMENTS = [
    ("What storey stiffness means", "K = V/δ is a secant value for one load. δ also holds the floor tilt that comes from shortening and stretching of columns and walls "
     "in the storeys below. K is therefore smaller than the sum of 12EI/h³ of the columns, above all in the upper storeys.",
     "Compare the storeys of one table. Do not compare K with a value from another load.", "N2"),
    ("Shape of the load", "NBC 105:2025 does not say which load to use for the soft storey check. The storeys were loaded twice: with a small reference load and with the static "
     "earthquake load. Single values of K change more than the ratios between storeys do.", "The decision rests on the ratios. See the sheet Summary.", "N2, N6"),
    ("Storey under an outrigger", "The braces of an outrigger make their own storey very stiff. The storey below then has a low ratio, although nothing is weak in it.",
     "Heavier braces lower this ratio further. Check it again after every change of the braces.", "N2"),
    ("Walls", "Table 3-1 names bending only. The model puts the factor on the modulus E of the wall, so the axial and shear stiffness of the wall fall by the same share. "
     "This makes the building softer and the drift larger.", "Conservative for drift. It also gives a longer period. The code limits the design period in §5.1.", "N1"),
    ("Slab", "The slab stands on beams, so the flat slab row of Table 3-1 is not used. IS 16700:2023 gives 0.25 Ig (strength) and 0.35 Ig (service).",
     "Decision of the project owner. The slab keeps its full stiffness in its own plane, its full thickness for weight and its mass.", "S1"),
    ("Slab input", "OpenSees gets E/√f and t√f. Bending stiffness follows E t³ and becomes f times the gross value. In-plane stiffness follows E t and does not change.",
     "Checked with a small OpenSees model in the tests.", "S1, W1"),
    ("Beams and columns", "The elastic elements have no shear deformation and no rigid length inside the joints. The first makes the frame slightly stiffer, the second softer.",
     "Known limits of the elastic model.", "W1"),
    ("Torsion of beams", "Only the listed beams with compatibility torsion use 10% of the torsional stiffness. Every other beam and all columns keep the full value.", "NBC allows the reduction for compatibility torsion only.", "N1"),
    ("Concrete modulus", "NBC 105:2025 gives no formula for Ec. The model uses the value of the ETABS material M45, which is 5000√fck.", "Real values can differ by ±20%.", "S2"),
    ("Dampers", "A damper has no stiffness under a slow load. The elastic model leaves out the braces that carry the dampers and keeps their weight.",
     "A layout with dampers can have almost the same storey stiffness as the building without outriggers.", "P5"),
    ("Nonlinear model", "The factors of Table 3-1 are not used there. Cracking, crushing and yielding of the fibres change the stiffness at every step.",
     "Never apply a table factor on top of a cracked fibre section.", "N8"),
    ("Stiffness is not strength", "A storey that passes this check can still be a weak storey.", "The weak storey check needs the lateral strength of each storey.", "N3"),
]
USES = [
    ("Gravity, 1.0D + 1.0L", "Elastic model with the factors of the chosen limit state", "N1, S1"),
    ("Modal analysis and Rayleigh period", "Same elastic model, after P-Delta under the seismic weight", "N1, N4"),
    ("Static method and response spectrum, ULS", "ULS factors", "N1"),
    ("Static method and response spectrum, SLS", "SLS factors", "N1"),
    ("Storey drift", "Same factors as the forces of that limit state", "N5"),
    ("Soft storey check", "Same elastic model, stiffness by storey from V/δ", "N2"),
    ("Linear time history", "Same elastic model, dampers added if the layout has them", "N1, N7"),
    ("Nonlinear time history", "No table factors for beams, columns, walls and coupling beams. The materials set the stiffness", "N8"),
]
NONLINEAR = [
    ("Beams and columns", "Force-based fibre elements with cover, confined core and every designed bar", "Concrete starts at 2fc/εc0 and carries no tension, so a section cracks at once under bending. Steel starts at Es.", "N8, P4"),
    ("Shear walls", "E_SFI_MVLEM_3D elements with FSAM panels", "Bending and shear act together. Each panel cracks, crushes and yields on its own.", "N8, P3"),
    ("Coupling beams", "Same beam elements as the elastic model, with a shear hinge in the middle", "Effective bending and shear stiffness of the beam. The hinge starts at 20 times the stiffness of the beam and yields at the design strength.", "P1"),
    ("Slab", "Elastic shells, same reduced bending stiffness as the elastic model", "The slab stays elastic.", "S1"),
    ("Steel braces", "Fibre elements that can buckle and yield", "The first stiffness is close to EA/L. It falls after buckling or yielding.", "N1, N8"),
    ("Dampers", "ViscousDamper material, a spring in line with a dashpot", "Force follows velocity. No stiffness under a slow load.", "P5"),
    ("Rayleigh damping", "Mass part and the stiffness of the last finished step", "Damping falls with the stiffness. Dampers and buckling braces are left out of it.", "N7"),
]


# --- hand calculation -------------------------------------------------------------------------------------------------------

def rectangle_torsion(b, h):
    """Torsion constant of a solid rectangle in m⁴, as ETABS gives it. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    short, long = min(b, h), max(b, h)
    return short ** 3 * long * (1 / 3 - .21 * short / long * (1 - short ** 4 / (12 * long ** 4)))


def slab_input(modulus, thickness, factor):
    """E and t for OpenSees: E t³ becomes factor × gross and E t keeps its gross value. [REF IS 16700:2023 Table 5, p. 7]"""
    root = math.sqrt(factor)
    return modulus / root, thickness * root


def brace_stiffness(modulus, area, length, run):
    """Horizontal stiffness EA/L · cos² of a pin-ended brace in kN/m. [REF NBC105-2025 §3.4, printed p. 19: gross steel]"""
    return modulus * area / length * (run / length) ** 2


# --- reading ----------------------------------------------------------------------------------------------------------------

def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _size(section):
    """Dimensions in m from a section name such as Beam 480*1000 or 400*400*16 SHS."""
    found = re.search(r"(\d+)\*(\d+)(?:\*(\d+))?", section)
    return tuple(int(v) / 1000 for v in found.groups() if v) if found else ()


def _members(data, hosts):
    names = dict(BEAM=("Beam", "beam"), COLUMN=("Column", "column"), BRACE=("Steel brace", None))
    found, braces = {}, {}
    for e in data["frames"]:
        p, (kind, row) = e["properties"], names.get(e["category"], (e["category"].title(), None))
        host = str(e["object"]) in hosts
        if host:
            kind = "Damper host brace, weight only"
        elif row is None and p["E"] < 1e8:
            raise ValueError(f"No stiffness rule for the {e['category']} section {p['section']}.")
        key = kind, p["section"]
        line = found.setdefault(key, dict(
            kind=kind, section=p["section"], size=_size(p["section"]), E=p["E"], G=p["G"], A=p["A"], I=max(p["Iy"], p["Iz"]), I2=min(p["Iy"], p["Iz"]),
            J=p["J"], factors=(0., 0.) if host else TABLE[row] if row else (1., 1.), axial=bool(e.get("hinged_brace")), count=0))
        line["count"] += 1
        if e["category"] == "BRACE" and not host:
            a, b = (data["nodes"][str(n)] for n in e["nodes"])
            length, run, top = math.dist(a, b), math.dist(a[:2], b[:2]), max(a[2], b[2])
            storey = next((g["storey_number"] for g in data["diaphragms"] if g["master_xyz"][2] >= top - 1e-3), None)
            key = p["section"], "X" if abs(a[0] - b[0]) >= abs(a[1] - b[1]) else "Y", storey, round(length, 4), round(run, 4)
            braces.setdefault(key, dict(zip(("section", "axis", "storey", "length", "run"), key), E=p["E"], A=p["A"], count=0))["count"] += 1
    return list(found.values()), sorted(braces.values(), key=lambda b: (b["storey"], b["axis"]))


def coupling_beam_stiffness(modulus, width, depth, span):
    """End shear for 1 m relative movement of the two fixed ends, with bending and shear of the beam (kN/m).

    [REF L046 PEER TBI Guidelines v2.03 Table 4-3, printed p. 4-24]
    """
    from components.sections.coupling_beam_hinge import stiffness_factors

    bending, shear = stiffness_factors(span / depth)
    return 1 / (span ** 3 / (12 * modulus * bending * width * depth ** 3 / 12) + span / (shear * modulus * width * depth))


def _headers(cfg):
    """Names of the wall objects above the doors: those of the size study, or the registered ones for an older model."""
    from components.model.lintel_beam_hinge import lintel_objects

    return {str(v) for v in (cfg.get("core_trial") or {}).get("beam_shell_objects") or lintel_objects()}


def _coupling_beams(data, cfg):
    """Coupling beams that the elastic model builds with beam elements, one row per size. Empty when shells model them.

    [REF docs/source/components/validation/stiffness_basis_report.py.md]
    """
    from components.model.lintel_beam_hinge import coupling_beam_basis
    from components.sections.coupling_beam_hinge import stiffness_factors

    basis = coupling_beam_basis(cfg, "elastic", data)
    if not basis:
        return []
    names, places, found = _headers(cfg), {}, {}
    for e in data["shells"]:
        if str(e["object"]) in names:
            points, _ = places.setdefault(str(e["object"]), ([], e["properties"]))
            points += [data["nodes"][str(n)] for n in e["nodes"]]
    for points, p in places.values():
        size = [max(v) - min(v) for v in zip(*points)]
        span, depth = round(max(size[:2]), 6), round(size[2], 6)
        bending, shear = stiffness_factors(span / depth, basis)
        row = found.setdefault((p["thickness"], depth, span), dict(width=p["thickness"], depth=depth, span=span, E=p["E"], bending=bending, shear=shear, count=0))
        row["count"] += 1
    return list(found.values())


def _shells(data, cfg):
    from components.model.lintel_beam_hinge import coupling_beam_basis
    from components.model.wall_effective_stiffness import wall_stiffness_factor

    basis = cfg.get("wall_flexural_stiffness_basis", "GROSS")
    walls = tuple(wall_stiffness_factor(basis, s) for s in STATES)
    slab = cfg["slab_bending_factor"], cfg.get("slab_bending_factor_sls", .35)
    beams, found = coupling_beam_basis(cfg, "elastic", data), {}
    headers = _headers(cfg) if beams or (cfg.get("core_trial") or {}).get("beam_shell_objects") else ()
    for e in data["shells"]:
        p, floor = e["properties"], e["category"] == "FLOOR"
        header = not floor and str(e["object"]) in headers
        if header and beams:
            continue
        kind = "Slab" if floor else "Coupling beam (wall panel above a door)" if header else "Shear wall"
        factors = slab if floor else TABLE["beam"] if header else walls
        line = found.setdefault((kind, p["property"]), dict(kind=kind, section=p["property"], t=p["thickness"], E=p["E"], nu=p["nu"], factors=factors,
                                                            in_plane=(1., 1.) if floor else factors, count=0))
        line["count"] += 1
    return list(found.values())


def _floors(data):
    """Height and seismic weight of every floor, bottom to top. [REF NBC105-2025 §5.2, printed p. 30]"""
    groups, base, out = sorted(data["diaphragms"], key=lambda g: g["master_xyz"][2]), data["base_z_m"], []
    low = base
    for g in groups:
        top = g["master_xyz"][2]
        mass = sum(float(m) for n, m in data["nodal_mass"].items() if low + 1e-7 < data["nodes"][str(n)][2] <= top + 1e-7)
        out.append(dict(storey=g["storey_number"], height=top - base, weight=mass * G))
        low = top
    return out


def _profile(load, state, axis, rows, floors):
    """K = V/δ with both code ratios, and the exponent k that the storey shear shows."""
    if [r["storey"] for r in rows] != [f["storey"] for f in floors]:
        raise ValueError(f"The results have {len(rows)} storeys and the model has {len(floors)}.")
    below = 0.
    for r in rows:
        r["delta"], below = r["u"] - below, r["u"]
        r["K"] = r["V"] / abs(r["delta"])
    for i, r in enumerate(rows):
        above = [x["K"] for x in rows[i + 1:i + 4]]
        r["ratio"] = r["K"] / above[0] if above else None
        r["ratio_mean"] = r["K"] / (sum(above) / 3) if len(above) == 3 else None
        r["status"] = ("TOP STOREY" if not above else "SOFT" if r["ratio"] < SOFT or (r["ratio_mean"] or SOFT_MEAN) < SOFT_MEAN else "NOT SOFT")
    force = [r["V"] - (rows[i + 1]["V"] if i + 1 < len(rows) else 0.) for i, r in enumerate(rows)]
    top, share = floors[-1], force[-1] / floors[-1]["weight"]
    exponent = median(math.log(f / w["weight"] / share) / math.log(w["height"] / top["height"]) for f, w in zip(force[:-1], floors))
    return dict(load=load, state=state, axis=axis, rows=rows, exponent=exponent, base_ratio=rows[0]["V"] / sum(f["weight"] for f in floors))


def _reference(path, floors, sha):
    path = Path(path)
    if path.is_dir():
        path = next(p for p in (path / RESPONSES, path / "irregularity_review" / RESPONSES) if p.is_file())
    card = path.with_name(REVIEW)
    if card.is_file() and _json(card).get("model_sha256") not in (None, "", sha):
        raise ValueError(f"{path.name} belongs to another model. Run launcher 41 again for this case.")
    groups = defaultdict(list)
    for r in _rows(path):
        groups[r["limit_state"], r["axis"]].append(dict(storey=int(r["storey"]), V=float(r["reference_story_shear_kN"]), u=float(r["master_displacement_m"]),
                                                        program=float(r["story_stiffness_kN_per_m"])))
    return [_profile(REFERENCE, *key, sorted(rows, key=lambda r: r["storey"]), floors) for key, rows in groups.items()]


def _static(path, floors):
    """Mean of the load cases with +5% and -5% eccentricity, so the floor moves without the added twist."""
    groups = defaultdict(lambda: defaultdict(list))
    for r in _rows(path):
        if "_POS_" in r["case"]:
            groups[r["case"].split("_")[1], r["axis"]][int(r["storey"])].append((float(r["storey_shear_kN"]), float(r["master_pdelta_mm"]) / 1000))
    return [_profile(STATIC, *key, [dict(storey=s, V=sum(v for v, _ in rows[s]) / len(rows[s]), u=sum(u for _, u in rows[s]) / len(rows[s])) for s in sorted(rows)], floors)
            for key, rows in groups.items()]


def _periods(folder):
    """First two periods of the newest saved elastic modal run and of the newest nonlinear run, if there are any."""
    newest = lambda pattern: max(folder.glob(pattern), key=lambda p: p.stat().st_mtime, default=None)
    elastic = newest("04_MODAL/RUNS/ULS/**/NBC105_Modal_V111.csv")
    nonlinear = newest("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/NONLINEAR_RC/*/Initial_Modal_Damping.json")
    if not elastic or not nonlinear:
        return None
    return dict(elastic=[float(r["period_s"]) for r in _rows(elastic)[:2]], nonlinear=_json(nonlinear)["periods_s"][:2])


def read_case(name, folder, reviews, *, static=None):
    """Members, floors and storey stiffness of one saved case. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    from components.model import damper_hosts

    folder = Path(folder)
    raw = (folder / DATA).read_bytes()
    data, cfg, sha = json.loads(raw.decode("utf-8-sig")), _json(folder / CONFIG), hashlib.sha256(raw).hexdigest()
    hosts = set()
    if (cfg.get("outrigger_layout") or {}).get("damped"):
        hosts = {str(v) for v in damper_hosts.resolve(folder, data, cfg, damper_hosts.AUTO, model_sha256=sha,
                                                      config_sha256=hashlib.sha256((folder / CONFIG).read_bytes()).hexdigest())["frames"]}
    members, braces = _members(data, hosts)
    floors, trial = _floors(data), cfg.get("core_trial") or {}
    profiles = [p for review in reviews for p in _reference(review, floors, sha)] + (_static(static, floors) if static else [])
    order = {REFERENCE: 0, STATIC: 1}
    return dict(name=name, members=members, braces=braces, shells=_shells(data, cfg), coupling_beams=_coupling_beams(data, cfg), floors=floors, torsion_beams=len(trial.get("compatibility_candidates", ())),
                profiles=sorted(profiles, key=lambda p: (order[p["load"]], STATES.index(p["state"]), p["axis"])), periods=_periods(folder), model_sha256=sha)


def lowest(cases):
    """Smallest code ratios of every layout, limit state, direction and load. [REF NBC105-2025 §5.4.1.2, printed p. 33]"""
    out = []
    for case in cases:
        for p in case["profiles"]:
            one = min((r for r in p["rows"] if r["ratio"] is not None), key=lambda r: r["ratio"])
            mean = min((r for r in p["rows"] if r["ratio_mean"] is not None), key=lambda r: r["ratio_mean"])
            out.append(dict(layout=case["name"], load=p["load"], state=p["state"], axis=p["axis"], ratio=one["ratio"], storey=one["storey"],
                            ratio_mean=mean["ratio_mean"], storey_mean=mean["storey"],
                            status="SOFT" if any(r["status"] == "SOFT" for r in p["rows"]) else "NOT SOFT"))
    return out


def example(cases):
    """The narrowest reference result, used as the worked example. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    line = min((r for r in lowest(cases) if r["load"] == REFERENCE), key=lambda r: r["ratio"])
    profile = next(p for c in cases if c["name"] == line["layout"] for p in c["profiles"] if (p["load"], p["state"], p["axis"]) == (REFERENCE, line["state"], line["axis"]))
    here = next(i for i, r in enumerate(profile["rows"]) if r["storey"] == line["storey"])
    return line, profile["rows"][here], profile["rows"][here + 1]


def load_difference(cases):
    """Largest change of K and of its ratio when the second load replaces the reference load. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    stiffness, ratio = [0.], [0.]
    for case in cases:
        first = {(p["state"], p["axis"]): p["rows"] for p in case["profiles"] if p["load"] == REFERENCE}
        for p in case["profiles"]:
            if p["load"] == STATIC and (p["state"], p["axis"]) in first:
                pairs = list(zip(first[p["state"], p["axis"]], p["rows"]))
                stiffness += [abs(b["K"] / a["K"] - 1) for a, b in pairs]
                ratio += [abs(min(b["ratio"] for _, b in pairs[:-1]) - min(a["ratio"] for a, _ in pairs[:-1]))]
    return max(stiffness), max(ratio)



def compare_loads(cases):
    """One sentence: do both loads lead to the same soft storey result? [REF NBC105-2025 §5.4.1.2, printed p. 33]"""
    found = {(r["layout"], r["state"], r["axis"], r["load"]): r["status"] for r in lowest(cases)}
    both = [key[:3] for key in found if key[3] == STATIC and (*key[:3], REFERENCE) in found]
    differ = [" ".join(key) for key in both if found[*key, STATIC] != found[*key, REFERENCE]]
    if differ:
        return f"The two loads give a different result for {', '.join(differ)}. Review it before using the table."
    return f"At {' and '.join(s for s in STATES if any(key[1] == s for key in both))}, both loads give the same result."


# --- figures ----------------------------------------------------------------------------------------------------------------

def _method_figure():
    """How K is measured: floor forces, floor movements and the cut through one storey."""
    from components.nonlinear_time_history.result_book import COLOURS, INK, MUTED, _figure

    fig, (left, right) = _figure(2, 1, (9.2, 3.7))
    storeys, h = 5, 1.
    moved = [.16 * (z / storeys) ** 1.5 * storeys for z in range(storeys + 1)]
    for ax in (left, right):
        ax.set_axis_off()
    for z in range(storeys + 1):
        left.plot([moved[z], moved[z] + 2.2], [z * h] * 2, color=INK, linewidth=2 if z else 3)
    for x in (0, 1.1, 2.2):
        left.plot([v + x for v in moved], range(storeys + 1), color=COLOURS[0], linewidth=1.8)
        left.plot([x, x], [0, storeys], color=MUTED, linewidth=.8, linestyle=":")
    for z in range(1, storeys + 1):
        size = .18 + .16 * z
        left.annotate("", (moved[z] - .06, z), (moved[z] - .06 - size, z), arrowprops=dict(arrowstyle="-|>", color=COLOURS[1], linewidth=1.6))
        left.text(moved[z] - .12 - size, z, f"F{z}", ha="right", va="center", fontsize=9, color=INK)
    left.plot([-1.2, 3.6], [2.5, 2.5], color=INK, linewidth=1, linestyle="--")
    left.text(3.65, 2.5, "Cut in storey 3:\nV₃ = F₃ + F₄ + F₅", va="center", fontsize=9, color=INK)
    left.set(xlim=(-1.8, 6.2), ylim=(-.3, 5.5))
    left.set_title("1. Push the floors and add the forces above the cut", fontsize=9.5, color=INK, loc="left")
    low, bent = .5, [k / 30 for k in range(31)]
    right.plot([0, 2.2], [0, 0], color=INK, linewidth=2)
    right.plot([low, low + 2.2], [2.2, 2.2], color=INK, linewidth=2)
    for x in (0, 1.1, 2.2):
        right.plot([x + low * (3 * s * s - 2 * s ** 3) for s in bent], [2.2 * s for s in bent], color=COLOURS[0], linewidth=1.8)
    right.plot([0, 0], [0, 2.75], color=MUTED, linewidth=.8, linestyle=":")
    right.plot([low, low], [2.2, 2.75], color=MUTED, linewidth=.8, linestyle=":")
    right.annotate("", (low, 2.62), (0, 2.62), arrowprops=dict(arrowstyle="<|-|>", color=INK, linewidth=1))
    right.text(low + .08, 2.62, "δ₃ = u₃ − u₂", va="center", fontsize=9, color=INK)
    right.annotate("", (low - .08, 2.2), (low - 1., 2.2), arrowprops=dict(arrowstyle="-|>", color=COLOURS[1], linewidth=1.8))
    right.text(low - 1.05, 2.2, "V₃", ha="right", va="center", fontsize=10, color=INK)
    right.text(low + 2.45, 1.1, "K₃ = V₃ / δ₃", va="center", fontsize=13, color=INK, fontweight="bold")
    right.set(xlim=(-1.1, 5.2), ylim=(-.4, 3.))
    right.set_title("2. Divide by the movement between the two floors", fontsize=9.5, color=INK, loc="left")
    return fig


def _storey_figure(cases, load=REFERENCE):
    """Stiffness and ratio to the storey above, for the first limit state that every case has."""
    from components.nonlinear_time_history.result_book import COLOURS, INK, _figure

    state = next(s for s in STATES if all(any(p["load"] == load and p["state"] == s for p in c["profiles"]) for c in cases))
    fig, axes = _figure(2, 2, (9.2, 8.6))
    for k, axis in enumerate("XY"):
        for n, case in enumerate(cases):
            rows = next(p["rows"] for p in case["profiles"] if (p["load"], p["state"], p["axis"]) == (load, state, axis))
            look = dict(color=COLOURS[n % len(COLOURS)], linewidth=1.7, linestyle="--" if any("weight only" in m["kind"] for m in case["members"]) else "-", label=case["name"])
            axes[k].plot([r["K"] / 1e6 for r in rows], [r["storey"] for r in rows], **look)
            axes[2 + k].plot([r["ratio"] for r in rows[:-1]], [r["storey"] for r in rows[:-1]], **look)
        axes[k].set(xlabel=f"Storey stiffness K in {axis} (million kN/m, log scale)", ylabel="Storey", xscale="log")
        axes[k].set_xticks([.3, 1, 3, 10], ["0.3", "1", "3", "10"])
        axes[2 + k].set(xlabel=f"K / K of the storey above in {axis}", ylabel="Storey", xlim=(.6, 1.6))
        axes[2 + k].axvline(SOFT, color=INK, linewidth=1.2, linestyle=":")
        axes[2 + k].text(SOFT - .012, .3, "Soft storey limit 0.70", rotation=90, ha="right", va="bottom", fontsize=8, color=INK)
    fig.suptitle(f"Storey stiffness at {state}. Dashed lines: layouts with dampers", fontsize=10, color=INK)
    if len(cases) > 1:
        fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=8.5, loc="outside lower center", ncols=len(cases))
    return fig


# --- workbook ---------------------------------------------------------------------------------------------------------------

class _Book:
    """Tables with live formulas. Blue figures are inputs from the model, black figures are formulas."""

    def __init__(self, path):
        import xlsxwriter

        self.book, self.formats, self.path = xlsxwriter.Workbook(str(path)), {}, path
        self.book.set_calc_mode("auto")

    def style(self, **options):
        key = tuple(sorted(options.items()))
        if key not in self.formats:
            self.formats[key] = self.book.add_format(dict(font_name="Arial", font_size=10, valign="vcenter") | options)
        return self.formats[key]

    def sheet(self, name, title, note, columns, *, freeze=0):
        """``columns``: (header, width, cell comment)."""
        sheet = self.book.add_worksheet(name)
        sheet.hide_gridlines(2)
        sheet.write(0, 0, title, self.style(bold=True, font_size=14, font_color="#182941"))
        sheet.write(1, 0, note, self.style(font_size=9, font_color="#666666"))
        for k, (header, width, comment) in enumerate(columns):
            sheet.write(HEAD - 1, k, header, self.style(bold=True, font_color="#FFFFFF", bg_color="#182941", text_wrap=True, font_size=9, **({} if width > 25 else dict(align="center"))))
            sheet.set_column(k, k, width)
            if comment:
                sheet.write_comment(HEAD - 1, k, comment, dict(x_scale=2.4, y_scale=1.5, font_name="Arial", font_size=9))
        sheet.set_row(HEAD - 1, 42)
        sheet.freeze_panes(HEAD, freeze)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        sheet.repeat_rows(HEAD - 1)
        return sheet

    def put(self, sheet, row, column, value, fmt="General", *, formula=None, wrap=False, bold=False):
        """An input in blue, a formula in black with its calculated value stored beside it."""
        look = dict(num_format=fmt) | (dict(text_wrap=True, valign="top") if wrap else {}) | (dict(bold=True) if bold else {})
        if not wrap and isinstance(value, str) and (formula or len(value) <= 3):
            look["align"] = "center"
        if formula:
            sheet.write_formula(row, column, "=" + formula, self.style(**look), "" if value is None else value)
        elif isinstance(value, (int, float)):
            sheet.write_number(row, column, value, self.style(font_color="#0000FF", **look))
        else:
            sheet.write_string(row, column, "" if value is None else str(value), self.style(**look))


def _workbook(cases, path):
    book = _Book(path)
    put = book.put
    line, here, above = example(cases)
    low, places = lowest(cases), {}
    first = HEAD     # zero-based row of the first data row

    # Read first
    start = book.sheet("Read first", "How the stiffness of the building is calculated", SCOPE, [("Item", 26, ""), ("Explanation", 120, "")])
    text = [("Question", "How is the stiffness calculated?"),
            ("1. Members", "Gross stiffness from concrete modulus and dimensions, times the cracked stiffness factor of NBC 105:2025 Table 3-1. See Factors, Members, Walls and slab."),
            ("2. Building", "OpenSees joins all members in one model on its supports and adds P-Delta under the seismic weight. No stiffness is typed in by storey."),
            ("3. Storey", "The floors are pushed sideways. Storey stiffness K = V / δ: storey shear divided by the movement between the floors. See Storey stiffness."),
            ("4. Code check", "NBC 105:2025 §5.4.1.2, printed p. 33: a storey is soft if K is below 70% of the storey above or below 80% of the mean of the three storeys above. See Summary."),
            ("Example", f"{line['layout']}, {line['state']}, direction {line['axis']}, storey {line['storey']}: K = {here['V']:,.1f} / {here['delta']:.7f} = {here['K']:,.0f} kN/m. "
                        f"The storey above has {above['K']:,.0f} kN/m, so the ratio is {line['ratio']:.3f}. The limit is 0.70."),
            ("Colours", "Blue: input from the model or the code. Black: formula. Point at a header with a red corner to read the comment."),
            ("Units", "kN, m, kN/m, unless the header says otherwise."),
            ("Status", SCOPE)]
    for n, (a, b) in enumerate(text):
        put(start, first + n, 0, a, bold=True, wrap=True)
        put(start, first + n, 1, b, wrap=True)
        start.set_row(first + n, 30 if len(b) > 115 else 18)
    summary = book.sheet("Summary", "Soft storey check of every layout", "Lowest ratio of all storeys. The formulas read the storey tables of this file.", [
        ("Layout", 9, ""), ("Load", 34, "Reference: small load on every floor, 1% of the seismic weight. Static: earthquake load of NBC 105:2025 §6.3, printed p. 39."),
        ("Limit state", 9, ""), ("Direction", 10, ""), ("Lowest K / K above", 12, "NBC 105:2025 §5.4.1.2, printed p. 33. Limit 0.70."), ("At storey", 9, ""),
        ("Lowest K / mean of three above", 14, "NBC 105:2025 §5.4.1.2, printed p. 33. Limit 0.80."), ("At storey", 9, ""), ("Result", 12, "")], freeze=1)

    # Factors and constants
    factors = book.sheet("Factors", "Stiffness factors and constants", "Share of the gross stiffness that the elastic model uses.", [
        ("Member", 36, ""), ("ULS", 8, "Ultimate limit state column of Table 3-1."), ("SLS", 8, "Serviceability column of Table 3-1."), ("Stiffness changed", 34, ""),
        ("How the model applies it", 54, ""), ("Source", 48, "")], freeze=1)
    source = "NBC 105:2025 §3.4 Table 3-1, printed p. 19"
    slab = next((s["factors"] for c in cases for s in c["shells"] if s["kind"] == "Slab"), (.25, .35))
    wall = next((s["factors"] for c in cases for s in c["shells"] if s["kind"] == "Shear wall"), TABLE["wall_cracked"])
    torsion = max(c["torsion_beams"] for c in cases)
    beams = {(b["width"], b["depth"], b["span"]): b for c in cases for b in c["coupling_beams"]}
    beam, peer = next(iter(beams.values()), None), "PEER Report 2017/06 Table 4-3, printed p. 4-24. NBC 105:2025 §3.4, printed p. 18, allows a rational analysis"
    table = [("Beam", TABLE["beam"], "Bending, both axes", "I × factor", source + ", row 1"), ("Column", TABLE["column"], "Bending, both axes", "I × factor", source + ", row 2"),
             ("Shear wall", wall, "All stiffness of the panel", "E × factor. Thickness and weight stay", source + ", row 3 (cracked wall)"),
             *([("Coupling beam, bending", (beam["bending"],) * 2, "Bending in the plane of the wall", "Beam element at mid-depth, I × factor. 0.07 × span / depth, not above 0.3", peer),
                ("Coupling beam, shear", (beam["shear"],) * 2, "Shear in the plane of the wall", "0.4 × E × A of the same beam element. Axial stiffness E × A, gross", peer)] if beam else
               [("Coupling beam (wall panel above a door)", TABLE["beam"], "All stiffness of the panel", "E × factor. Thickness and weight stay", source + ", row 1")]),
             ("Slab", slab, "Bending out of its plane", "E/√f and t√f, so the stiffness in its plane stays gross", "IS 16700:2023 Table 5, p. 7. Slab on beams, decision of the project owner"),
             ("Steel brace", (1., 1.), "Axial", "EA. Pinned at both ends, no bending", "NBC 105:2025 §3.4, printed p. 19: gross stiffness of steel"),
             ("Damper", (0., 0.), "None under slow load", "Left out of the elastic static model", "Force follows velocity, source P5"),
             (f"Torsion of {torsion} listed beams", (.1, .1), "Torsion", "J × 0.10 for compatibility torsion", "NBC 105:2025 §3.4, printed p. 19"),
             ("Torsion of other members", (1., 1.), "Torsion", "J, gross", "NBC 105:2025 §3.4, printed p. 19: no reduction")]
    at = {}
    for n, (name, values, what, how, where) in enumerate(table):
        r = first + n
        at[name] = r + 1
        for k, v in enumerate((name, *values, what, how, where)):
            put(factors, r, k, v, "0.00" if k in (1, 2) else "General")
    r = first + len(table) + 1
    constants = {}
    for name, value, fmt, note in (("Concrete grade fck (MPa)", 45., "0", "Material M45 of the ETABS model"), ("Coefficient of Ec", 5000., "0", "IS 456:2000 Cl. 6.2.3.1, printed p. 16"),
                                   ("Ec (kN/m²)", None, "#,##0", "Ec = 5000√fck MPa"), ("Poisson ratio of concrete", .2, "0.00", "ETABS material M45"),
                                   ("Soft storey limit, storey above", SOFT, "0.00", "NBC 105:2025 §5.4.1.2, printed p. 33"),
                                   ("Soft storey limit, mean of three above", SOFT_MEAN, "0.00", "NBC 105:2025 §5.4.1.2, printed p. 33"), ("g (m/s²)", G, "0.00", "NBC 105:2025 notation, printed p. 7")):
        put(factors, r, 0, name)
        constants[name] = f"Factors!$B${r + 1}"
        formula = f"{constants['Coefficient of Ec'].split('!')[1]}*SQRT({constants['Concrete grade fck (MPa)'].split('!')[1]})*1000" if value is None else None
        put(factors, r, 1, 5000 * math.sqrt(45) * 1000 if value is None else value, fmt, formula=formula)
        put(factors, r, 4, note)
        r += 1
    factors.set_column(1, 2, 12)

    # Members
    members = book.sheet("Members", "Beams, columns and braces", "Hand calculation from the dimensions, compared with the values inside the model.", [
        ("Member", 27, ""), ("Section", 17, ""), ("b (m)", 8, ""), ("h (m)", 8, ""), ("Wall of tube (m)", 9, ""), ("E (kN/m²)", 13, "Concrete: 5000√fck. Steel: value of the ETABS model."),
        ("A (m²)", 10, "Rectangle b·h. Tube: outer minus inner square."), ("Ig, strong axis (m⁴)", 12, "Rectangle b·h³/12."), ("Ig, weak axis (m⁴)", 12, "Rectangle h·b³/12."),
        ("J (m⁴)", 11, "Rectangle b³h(1/3 − 0.21 b/h (1 − b⁴/12h⁴)), b is the shorter side."), ("Largest difference to the model", 12, "Largest relative difference of A, I and J."),
        ("Factor ULS", 8, source), ("Factor SLS", 8, source), ("E·I strong axis, ULS (kN·m²)", 15, ""), ("E·I strong axis, SLS (kN·m²)", 15, ""), ("E·A (kN)", 14, "Axial stiffness is never reduced."),
        *((c["name"], 7, "Number of elements in the model") for c in cases)], freeze=2)
    union = {}
    for c in cases:
        for m in c["members"]:
            union.setdefault((m["kind"], m["section"]), m)
    n = 0
    for (kind, section), m in sorted(union.items(), key=lambda v: (v[1]["axial"], v[0])):
        r, x, size = first + n, first + n + 1, m["size"]
        concrete, tube = m["E"] < 1e8, len(size) == 3
        b, h, t = (*size, 0, 0, 0)[:3] if size else (None, None, None)
        put(members, r, 0, kind)
        put(members, r, 1, section)
        for k, v in ((2, b), (3, h), (4, t if tube else None)):
            put(members, r, k, v, "0.000")
        put(members, r, 5, m["E"], "#,##0", formula=constants["Ec (kN/m²)"] if concrete and abs(m["E"] / (5e6 * math.sqrt(45)) - 1) < 1e-6 else None)
        if tube and b == h:
            exact = (b * b - (b - 2 * t) ** 2, (b ** 4 - (b - 2 * t) ** 4) / 12, (b ** 4 - (b - 2 * t) ** 4) / 12, m["J"])
            formulas = (f"C{x}^2-(C{x}-2*E{x})^2", f"(C{x}^4-(C{x}-2*E{x})^4)/12", f"H{x}", None)
        elif len(size) == 2:
            exact = (b * h, b * h ** 3 / 12, h * b ** 3 / 12, rectangle_torsion(b, h))
            formulas = (f"C{x}*D{x}", f"C{x}*D{x}^3/12", f"D{x}*C{x}^3/12", f"MIN(C{x},D{x})^3*MAX(C{x},D{x})*(1/3-0.21*MIN(C{x},D{x})/MAX(C{x},D{x})*(1-MIN(C{x},D{x})^4/(12*MAX(C{x},D{x})^4)))")
        else:
            exact, formulas = (m["A"], m["I"], m["I2"], m["J"]), (None,) * 4
        for k, (v, f) in enumerate(zip(exact, formulas)):
            put(members, r, 6 + k, v, "0.000000", formula=f)
        inside = (m["A"], m["I"], m["I2"], m["J"])
        put(members, r, 10, max(abs(a / b_ - 1) for a, b_ in zip(exact, inside)), "0.0E+00",
            formula="MAX(" + ",".join(f"ABS({col}{x}/{v!r}-1)" for col, v in zip("GHIJ", inside)) + ")")
        name = kind if kind in at else "Damper"
        for k in (0, 1):
            put(members, r, 11 + k, m["factors"][k], "0.00", formula=f"Factors!${'BC'[k]}${at[name]}")
            put(members, r, 13 + k, 0. if m["axial"] else m["E"] * exact[1] * m["factors"][k], "#,##0", formula="0" if m["axial"] else f"F{x}*H{x}*{'LM'[k]}{x}")
        host = "weight only" in kind
        put(members, r, 15, 0. if host else m["E"] * exact[0], "#,##0", formula="0" if host else f"F{x}*G{x}")
        for k, c in enumerate(cases):
            put(members, r, 16 + k, next((v["count"] for v in c["members"] if (v["kind"], v["section"]) == (kind, section)), 0), "#,##0;;-")
        n += 1

    # Walls and slab
    shells = book.sheet("Walls and slab", "Walls, coupling beams and slab", "What OpenSees receives, and the stiffness that follows from it for a strip of 1 m width.", [
        ("Member", 38, ""), ("Property", 18, ""), ("Limit state", 9, ""), ("Thickness t (m)", 10, ""), ("E gross (kN/m²)", 14, ""), ("Poisson ratio", 8, ""), ("Factor f", 8, ""),
        ("E in OpenSees", 14, "Wall: f·E. Slab: E/√f."), ("t in OpenSees (m)", 10, "Wall: t. Slab: t·√f."), ("Bending E·t³/12(1−ν²) (kN·m)", 15, "Plate stiffness per metre."),
        ("In plane E·t (kN/m)", 14, ""), ("Bending / gross", 10, "Must equal the factor f."), ("In plane / gross", 10, "Slab 1.00. Wall equal to f, because the factor acts on E.")], freeze=1)
    n, seen = 0, {}
    for c in cases:
        for s in c["shells"]:
            seen.setdefault((s["kind"], s["section"]), s)
    for (kind, section), s in seen.items():
        for k, state in enumerate(STATES):
            r, x, f, floor = first + n, first + n + 1, s["factors"][k], kind == "Slab"
            modulus, thick = slab_input(s["E"], s["t"], f) if floor else (f * s["E"], s["t"])
            for j, v in enumerate((kind, section, state)):
                put(shells, r, j, v)
            put(shells, r, 3, s["t"], "0.000")
            put(shells, r, 4, s["E"], "#,##0", formula=constants["Ec (kN/m²)"] if abs(s["E"] / (5e6 * math.sqrt(45)) - 1) < 1e-6 else None)
            put(shells, r, 5, s["nu"], "0.00")
            put(shells, r, 6, f, "0.00", formula=f"Factors!${'BC'[k]}${at[kind]}" if kind in at else None)
            put(shells, r, 7, modulus, "#,##0", formula=f"E{x}/SQRT(G{x})" if floor else f"E{x}*G{x}")
            put(shells, r, 8, thick, "0.0000", formula=f"D{x}*SQRT(G{x})" if floor else f"D{x}")
            put(shells, r, 9, modulus * thick ** 3 / 12 / (1 - s["nu"] ** 2), "#,##0", formula=f"H{x}*I{x}^3/(12*(1-F{x}^2))")
            put(shells, r, 10, modulus * thick, "#,##0", formula=f"H{x}*I{x}")
            put(shells, r, 11, f, "0.000", formula=f"J{x}/(E{x}*D{x}^3/(12*(1-F{x}^2)))")
            put(shells, r, 12, s["in_plane"][k], "0.000", formula=f"K{x}/(E{x}*D{x})")
            n += 1

    # Coupling beams
    if beams:
        sheet = book.sheet("Coupling beams", "Coupling beams above the doors", "Two beam elements in line at mid-depth of the beam, with bending and shear deformation. The same elements serve gravity, ESM, MRSM and time histories.", [
            ("Width b (m)", 10, ""), ("Depth h (m)", 10, ""), ("Clear span ln (m)", 10, "Width of the door."), ("ln / h", 8, ""), ("E (kN/m²)", 13, "5000√fck."), ("Ig = b·h³/12 (m⁴)", 12, ""),
            ("Bending factor", 10, "0.07·ln/h, not above 0.3. " + peer), ("Shear factor", 8, "Shear stiffness 0.4·E·A. " + peer), ("E·I in the model (kN·m²)", 14, ""), ("Shear stiffness (kN)", 14, "0.4·E·b·h"),
            ("Stiffness of the beam (kN/m)", 14, "End shear for 1 m relative movement of two fixed ends: 1 / (ln³/(12·E·I) + ln/(0.4·E·A))."),
            *((c["name"], 7, "Number of coupling beams in the model") for c in cases)], freeze=1)
        for n, (size, b) in enumerate(beams.items()):
            r, x = first + n, first + n + 1
            modulus = constants["Ec (kN/m²)"] if abs(b["E"] / (5e6 * math.sqrt(45)) - 1) < 1e-6 else None
            inertia, area = b["width"] * b["depth"] ** 3 / 12, b["width"] * b["depth"]
            for k, (v, look, formula) in enumerate((
                    (b["width"], "0.000", None), (b["depth"], "0.000", None), (b["span"], "0.000", None), (b["span"] / b["depth"], "0.000", f"C{x}/B{x}"), (b["E"], "#,##0", modulus),
                    (inertia, "0.000000", f"A{x}*B{x}^3/12"), (b["bending"], "0.0000", f"MIN(0.3,0.07*D{x})"), (b["shear"], "0.00", None), (b["E"] * inertia * b["bending"], "#,##0", f"E{x}*F{x}*G{x}"),
                    (b["shear"] * b["E"] * area, "#,##0", f"H{x}*E{x}*A{x}*B{x}"),
                    (coupling_beam_stiffness(b["E"], *size), "#,##0", f"1/(C{x}^3/(12*I{x})+C{x}/J{x})"))):
                put(sheet, r, k, v, look, formula=formula)
            for k, c in enumerate(cases):
                put(sheet, r, 11 + k, sum(v["count"] for v in c["coupling_beams"] if (v["width"], v["depth"], v["span"]) == size), "#,##0;;-")

    # Braces
    braces = book.sheet("Braces", "Steel braces of the outriggers", "Horizontal stiffness of the braces alone. It cannot be added to the storey stiffness, because beams, columns and walls at both ends move too.", [
        ("Layout", 9, ""), ("Storey", 8, ""), ("Direction", 10, ""), ("Section", 18, ""), ("Number", 8, ""), ("E (kN/m²)", 13, ""), ("A (m²)", 10, ""), ("Length L (m)", 10, ""),
        ("Horizontal part (m)", 10, ""), ("E·A/L (kN/m)", 13, "Axial stiffness of one brace. NBC 105:2025 §3.4, printed p. 19: gross stiffness of steel."),
        ("One brace, horizontal (kN/m)", 14, "E·A/L · cos², cos = horizontal part / L."), ("All braces of the storey (kN/m)", 15, "")], freeze=1)
    n = 0
    for c in cases:
        for b in c["braces"]:
            r, x = first + n, first + n + 1
            one = brace_stiffness(b["E"], b["A"], b["length"], b["run"])
            for k, (v, f) in enumerate(((c["name"], None), (b["storey"], "0"), (b["axis"], None), (b["section"], None), (b["count"], "0"), (b["E"], "#,##0"), (b["A"], "0.000000"),
                                        (b["length"], "0.000"), (b["run"], "0.000"))):
                put(braces, r, k, v, f or "General")
            put(braces, r, 9, b["E"] * b["A"] / b["length"], "#,##0", formula=f"F{x}*G{x}/H{x}")
            put(braces, r, 10, one, "#,##0", formula=f"J{x}*(I{x}/H{x})^2")
            put(braces, r, 11, one * b["count"], "#,##0", formula=f"K{x}*E{x}")
            n += 1

    # Floor loads
    floors = book.sheet("Floor loads", "Where the storey shear comes from", "F = V · W·h^k / Σ(W·h^k), NBC 105:2025 §6.3 Eq. 6.3(1), printed p. 39. Then V of a storey is the sum of all F at and above it.", [
        ("Layout", 9, ""), ("Load", 34, ""), ("Limit state", 9, ""), ("Direction", 10, "X stands for both directions where the load is the same."), ("Storey", 8, ""), ("Height h (m)", 9, ""),
        ("Seismic weight W (kN)", 13, "Mass of the floor × g. NBC 105:2025 §5.2 Table 5-1, printed p. 30."), ("Exponent k", 9, "Found from the forces. NBC §6.3: k = 1 up to T = 0.5 s, 2 from T = 2.5 s, linear between. "
        "The reference load is a straight line, k = 1, when the case holds no saved period."), ("W·h^k", 15, ""), ("Base shear (kN)", 12, ""), ("Floor force F (kN)", 12, ""),
        ("Storey shear V (kN)", 12, ""), ("V used by the program (kN)", 13, ""), ("Difference", 10, "Small differences come from the weight of walls and columns between two floors.")], freeze=5)
    n = 0
    for c in cases:
        known = set()
        for p in c["profiles"]:
            key = p["load"], round(p["rows"][0]["V"], 3), round(p["exponent"], 5)
            if key in known:
                continue
            known.add(key)
            top, last = first + n + 1, first + n + len(p["rows"])
            shares = [f["weight"] * f["height"] ** p["exponent"] for f in c["floors"]]
            forces = [p["rows"][0]["V"] * s / sum(shares) for s in shares]
            for i, (f, row) in enumerate(zip(c["floors"], p["rows"])):
                r, x = first + n, first + n + 1
                for k, (v, fmt) in enumerate(((c["name"], "General"), (p["load"], "General"), (p["state"], "General"), (p["axis"], "General"), (row["storey"], "0"),
                                              (f["height"], "0.00"), (f["weight"], "#,##0.0"))):
                    put(floors, r, k, v, fmt)
                put(floors, r, 7, p["exponent"], "0.000", formula=f"H${top}" if i else None)
                put(floors, r, 8, shares[i], "#,##0", formula=f"G{x}*F{x}^H{x}")
                put(floors, r, 9, p["rows"][0]["V"], "#,##0.0", formula=f"J${top}" if i else None)
                put(floors, r, 10, forces[i], "#,##0.0", formula=f"J{x}*I{x}/SUM(I${top}:I${last})")
                put(floors, r, 11, sum(forces[i:]), "#,##0.0", formula=f"SUM(K{x}:K${last})")
                put(floors, r, 12, row["V"], "#,##0.0")
                put(floors, r, 13, sum(forces[i:]) / row["V"] - 1, "0.00%", formula=f"L{x}/M{x}-1")
                n += 1

    # Storey stiffness, both loads
    def storeys(name, load, title, note):
        own = [("Layout", 9, ""), ("Limit state", 9, ""), ("Direction", 10, ""), ("Storey", 8, ""), ("Storey shear V (kN)", 12, "Sum of the floor forces at and above the storey."),
               ("Floor movement u (m)", 13, "Movement of the floor master node in the direction of the load, after taking off the movement under gravity."),
               ("Storey movement δ (m)", 13, "u of this floor minus u of the floor below. It includes the tilt from shortening of columns and walls below."),
               ("Stiffness K = V/δ (kN/m)", 14, "Secant stiffness of the storey for this load."), ("K / K above", 9, "Limit 0.70. NBC 105:2025 §5.4.1.2, printed p. 33."),
               ("K / mean of three above", 11, "Limit 0.80. NBC 105:2025 §5.4.1.2, printed p. 33."), ("Result", 13, "NBC 105:2025 §1.3, printed p. 5, and §5.4.1.2, printed p. 33. The top storey has no storey above.")]
        sheet = book.sheet(name, title, note, own + ([("K of the program (kN/m)", 14, "Value written by launcher 41."), ("Difference", 10, "")] if load == REFERENCE else []), freeze=4)
        n = 0
        for c in cases:
            for p in (p for p in c["profiles"] if p["load"] == load):
                top, count = first + n + 1, len(p["rows"])
                last = top + count - 1
                places[c["name"], load, p["state"], p["axis"]] = name, top, last
                for i, row in enumerate(p["rows"]):
                    r, x, more = first + n, first + n + 1, count - 1 - i
                    for k, (v, fmt) in enumerate(((c["name"], "General"), (p["state"], "General"), (p["axis"], "General"), (row["storey"], "0"), (row["V"], "#,##0.0"), (row["u"], "0.00000000"))):
                        put(sheet, r, k, v, fmt)
                    put(sheet, r, 6, row["delta"], "0.00000000", formula=f"F{x}-F{x - 1}" if i else f"F{x}")
                    put(sheet, r, 7, row["K"], "#,##0", formula=f"E{x}/ABS(G{x})")
                    put(sheet, r, 8, row["ratio"], "0.000", formula=f"H{x}/H{x + 1}" if more else None)
                    put(sheet, r, 9, row["ratio_mean"], "0.000", formula=f"H{x}/AVERAGE(H{x + 1}:H{x + 3})" if more >= 3 else None)
                    one, mean = constants["Soft storey limit, storey above"], constants["Soft storey limit, mean of three above"]
                    test = f"OR(I{x}<{one},J{x}<{mean})" if more >= 3 else f"I{x}<{one}"
                    put(sheet, r, 10, row["status"], formula=f'IF({test},"SOFT","NOT SOFT")' if more else None)
                    if load == REFERENCE:
                        put(sheet, r, 11, row["program"], "#,##0")
                        put(sheet, r, 12, row["K"] / row["program"] - 1, "0.0E+00", formula=f"H{x}/L{x}-1")
                    n += 1
        if n:
            sheet.conditional_format(first, 8, first + n - 1, 8, dict(type="cell", criteria="between", minimum=.0001, maximum=.75, format=book.book.add_format(dict(bg_color="#FFF1CC", bold=True))))
            sheet.conditional_format(first, 10, first + n - 1, 10, dict(type="cell", criteria="==", value='"SOFT"', format=book.book.add_format(dict(bg_color="#FBE3E3", bold=True))))
            sheet.autofilter(HEAD - 1, 0, first + n - 1, 12 if load == REFERENCE else 10)

    storeys("Storey stiffness", REFERENCE, "Storey stiffness, reference load", "Every floor is pushed through its centre of mass. The load is 1% of the seismic weight. Ratios up to 0.75 have a yellow field.")
    if any(p["load"] == STATIC for c in cases for p in c["profiles"]):
        storeys("Second load", STATIC, "Storey stiffness, static earthquake load", "Same calculation with the full static load and P-Delta. u is the mean of the cases with +5% and −5% eccentricity.")
    for n, row in enumerate(low):
        r, x = first + n, first + n + 1
        sheet, top, last = places[row["layout"], row["load"], row["state"], row["axis"]]
        cells = lambda column: f"'{sheet}'!${column}${top}:${column}${last}"
        for k, v in enumerate((row["layout"], row["load"], row["state"], row["axis"])):
            put(summary, r, k, v)
        put(summary, r, 4, row["ratio"], "0.000", formula=f"MIN({cells('I')})")
        put(summary, r, 5, row["storey"], "0", formula=f"INDEX({cells('D')},MATCH(E{x},{cells('I')},0))")
        put(summary, r, 6, row["ratio_mean"], "0.000", formula=f"MIN({cells('J')})")
        put(summary, r, 7, row["storey_mean"], "0", formula=f"INDEX({cells('D')},MATCH(G{x},{cells('J')},0))")
        put(summary, r, 8, row["status"], formula=f'IF(OR(E{x}<{constants["Soft storey limit, storey above"]},G{x}<{constants["Soft storey limit, mean of three above"]}),"SOFT","NOT SOFT")', bold=True)
    summary.conditional_format(first, 4, first + len(low) - 1, 4, dict(type="cell", criteria="between", minimum=.0001, maximum=.75, format=book.book.add_format(dict(bg_color="#FFF1CC", bold=True))))
    summary.conditional_format(first, 8, first + len(low) - 1, 8, dict(type="cell", criteria="==", value='"SOFT"', format=book.book.add_format(dict(bg_color="#FBE3E3", bold=True))))
    summary.autofilter(HEAD - 1, 0, first + len(low) - 1, 8)

    # Periods
    known = [c for c in cases if c["periods"]]
    if known:
        sheet = book.sheet("Periods", "Check with the periods", "T = 2π√(M/K). With the same mass, the ratio of the stiffness is the square of the ratio of the periods.", [
            ("Layout", 9, ""), ("Period", 8, ""), ("Elastic model, ULS (s)", 13, "Modal analysis with the factors of Table 3-1."), ("Nonlinear model at the start (s)", 14, "Before the earthquake, after gravity."),
            ("Stiffness nonlinear / elastic", 14, "(T elastic / T nonlinear)²")], freeze=1)
        n = 0
        for c in known:
            for i, (a, b) in enumerate(zip(c["periods"]["elastic"], c["periods"]["nonlinear"])):
                x = first + n + 1
                for k, (v, fmt) in enumerate(((c["name"], "General"), (f"T{i + 1}", "General"), (a, "0.000"), (b, "0.000"))):
                    put(sheet, first + n, k, v, fmt)
                put(sheet, first + n, 4, (a / b) ** 2, "0.00", formula=f"(C{x}/D{x})^2")
                n += 1

    # Text tables
    def words(name, title, note, columns, rows, high=30):
        sheet = book.sheet(name, title, note, [(c, w, "") for c, w in columns])
        for n, row in enumerate(rows):
            for k, v in enumerate(row):
                if str(v).startswith("https://"):
                    sheet.write_url(first + n, k, v, book.style(font_color="#0563C1", underline=1, valign="top", text_wrap=True), v)
                else:
                    put(sheet, first + n, k, v, wrap=True)
            sheet.set_row(first + n, high)

    words("Use", "Which stiffness each analysis uses", "Keys such as N1 point to the sheet Sources.", [("Analysis", 42), ("Stiffness", 80), ("Source", 12)], USES, 18)
    words("Nonlinear model", "Stiffness in the nonlinear time history", "Keys such as N8 point to the sheet Sources.", [("Member", 20), ("Element", 56), ("Stiffness", 90), ("Source", 10)], NONLINEAR, 30)
    words("Comments", "Comments and limits", "Read these before using a number from this file.", [("Subject", 28), ("Comment", 95), ("What it means", 62), ("Source", 10)], COMMENTS, 44)
    words("Sources", "Sources", "Printed page means the number printed on the page, not the page of the PDF viewer.", [
        ("Key", 6), ("Title", 52), ("Authors", 40), ("Year", 7), ("Place", 40), ("DOI", 34), ("Link", 44), ("Used for", 56), ("How it was checked", 30)],
        [[s[k] for k in ("key", "title", "authors", "year", "place", "doi", "link", "used_for", "checked")] for s in SOURCES], 44)
    book.book.close()
    return path


# --- Word report ------------------------------------------------------------------------------------------------------------

def _link(paragraph, text, address, size=None):
    """Add a working link to a Word paragraph."""
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    run = paragraph.add_run(text)
    run.font.color.rgb, run.font.underline = RGBColor(0x05, 0x63, 0xC1), True
    if size:
        run.font.size = Pt(size)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(address, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run._r.addprevious(link)
    link.append(run._r)


def _word(cases, path, figures):
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    page = doc.sections[0]
    page.orientation, page.page_width, page.page_height = WD_ORIENT.PORTRAIT, Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2)
    page.top_margin = page.bottom_margin = Cm(2)
    for name, size in (("Normal", 10.5), ("Heading 1", 14), ("Heading 2", 12), ("Title", 20)):
        style = doc.styles[name]
        style.font.name, style.font.size = "Arial", Pt(size)
        style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Arial")
        for kind in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            style.element.rPr.rFonts.attrib.pop(qn("w:" + kind), None)
        if name != "Normal":
            style.font.color.rgb = RGBColor(0x18, 0x29, 0x41)
    line, here, above = example(cases)
    low = lowest(cases)

    def say(text, comment=None, style=None):
        """A paragraph. The comment is attached to it as a Word comment."""
        p = doc.add_paragraph(style=style)
        run = p.add_run(text)
        if comment:
            doc.add_comment(run, text=comment, author="Model review", initials="MR")
        return p

    def table(headers, rows, widths, size=8.5):
        t = doc.add_table(rows=1, cols=len(headers), style="Light Grid Accent 1")
        t.autofit = False
        for k, h in enumerate(headers):
            t.rows[0].cells[k].text = h
        mark = OxmlElement("w:tblHeader")
        t.rows[0]._tr.get_or_add_trPr().append(mark)
        for row in rows:
            cells = t.add_row().cells
            for k, v in enumerate(row):
                cells[k].text = str(v)
        for row in t.rows:
            keep = OxmlElement("w:cantSplit")
            row._tr.get_or_add_trPr().append(keep)
            for k, cell in enumerate(row.cells):
                cell.width = Cm(widths[k])
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(1)
                    for run in p.runs:
                        run.font.size = Pt(size)
        doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    doc.add_heading("How the stiffness of the building is calculated", 0)
    names = [c["name"] for c in cases]
    say(f"Layouts: {names[0]}{' to ' + names[-1] if len(names) > 1 else ''}. {SCOPE}")

    doc.add_heading("Short answer", 1)
    say("Each concrete member starts with its gross stiffness, from the concrete modulus and its dimensions. NBC 105:2025 then reduces it for cracking (Table 3-1, printed p. 19).",
        "§3.4, printed p. 18, asks for a rational analysis of the cracked section. Without one, Table 3-1 applies.", "List Number")
    say("OpenSees joins all members in one model and finds how far each floor moves. No storey stiffness is typed in.", None, "List Number")
    say("Storey stiffness is the storey shear divided by the movement between the floor above and the floor below: K = V / δ.",
        "This is a secant stiffness for one load. It also holds the tilt of the floors from the storeys below.", "List Number")
    say("NBC 105:2025 §5.4.1.2 (printed p. 33) then compares each storey with the storeys above it.", None, "List Number")
    soft = [r for r in low if r["status"] == "SOFT"]
    say(("No layout has a soft storey. " if not soft else f"{len(soft)} results show a soft storey. ")
        + f"The lowest ratio is {line['ratio']:.3f} at storey {line['storey']} of {line['layout']} in direction {line['axis']}. The limit is 0.70.",
        "The storey above holds the outrigger braces, so it is very stiff. Heavier braces lower this ratio further." if above["K"] > here["K"] and any(c["braces"] for c in cases) else
        "The ratio compares this storey with the storey above it.")

    doc.add_heading("Stiffness of the members", 1)
    say("Concrete modulus: Ec = 5000√fck = 5000 × √45 = 33,541 MPa.", "IS 456:2000 Cl. 6.2.3.1, printed p. 16. NBC 105:2025 has no formula for Ec. IS 456 expects a scatter of ±20%.")
    get = lambda kind: next((s["factors"] for c in cases for s in c["shells"] if s["kind"] == kind), None)
    rows = [("Beam", *TABLE["beam"], "I × factor", "NBC Table 3-1, printed p. 19"), ("Column", *TABLE["column"], "I × factor", "NBC Table 3-1, printed p. 19")]
    if get("Shear wall"):
        rows.append(("Shear wall, cracked", *get("Shear wall"), "E × factor", "NBC Table 3-1, printed p. 19"))
    beams = {(b["width"], b["depth"], b["span"]): b for c in cases for b in c["coupling_beams"]}
    if beams:
        b = next(iter(beams.values()))
        rows += [("Coupling beam, bending", b["bending"], b["bending"], "I × 0.07 ln/h", "PEER 2017/06 Table 4-3, printed p. 4-24"),
                 ("Coupling beam, shear", b["shear"], b["shear"], "0.4 E × A", "PEER 2017/06 Table 4-3, printed p. 4-24")]
    if get("Coupling beam (wall panel above a door)"):
        rows.append(("Coupling beam above a door", *TABLE["beam"], "E × factor", "NBC Table 3-1, printed p. 19"))
    if get("Slab"):
        rows.append(("Slab, bending", *get("Slab"), "E/√f and t√f", "IS 16700:2023 Table 5, p. 7"))
        rows.append(("Slab, in its plane", 1., 1., "E × t", "Gross"))
    rows += [("Steel brace", 1., 1., "E × A", "NBC §3.4, printed p. 19"), ("Damper", 0., 0., "Left out", "No stiffness under a slow load")]
    if any(c["torsion_beams"] for c in cases):
        rows.append((f"Torsion of {max(c['torsion_beams'] for c in cases)} beams", .1, .1, "J × 0.10", "NBC §3.4, printed p. 19, compatibility torsion"))
    table(("Member", "ULS", "SLS", "In the model", "Source"), [(a, f"{b:.2f}", f"{c:.2f}", d, e) for a, b, c, d, e in rows], (4.6, 1.4, 1.4, 3.4, 6.2))
    union = {}
    for c in cases:
        for m in c["members"]:
            if not m["axial"]:
                union.setdefault(m["section"], m)
    if union:
        say("Hand calculation of the bending stiffness, strong axis:")
        table(("Section", "Gross I = b·h³/12 (m⁴)", "E·I gross (kN·m²)", "E·I at ULS", "E·I at SLS"),
              [(m["section"], f"{m['I']:.6f}", f"{m['E'] * m['I']:,.0f}", *(f"{m['E'] * m['I'] * f:,.0f}" for f in m["factors"])) for m in union.values()], (4., 3.6, 3.4, 3., 3.))
    for (width, depth, span), b in beams.items():
        say(f"Coupling beam {width:g} × {depth:g} m over a {span:g} m door: a beam element at mid-depth with bending and shear. "
            f"Its stiffness is {coupling_beam_stiffness(b['E'], width, depth, span):,.0f} kN/m.",
            "End shear for 1 m relative movement of two fixed ends: 1 / (ln³/(12·E·I) + ln/(0.4·E·A)). ASCE/SEI 41-23 §7.5.1 (printed pp. 130–131) asks for a beam element with bending "
            "and shear deformation in linear analysis. The same element with a shear hinge serves the nonlinear runs.")
    say("The factor of a wall acts on E. Bending, shear and axial stiffness of the wall all fall by this share, while Table 3-1 names bending only. The model is therefore on the soft side.",
        "Softer walls give more drift. They also give a longer period, but §5.1 (printed p. 28) takes the lesser of the Rayleigh period and the modified empirical period.")
    say("The slab stands on beams. The flat slab row of Table 3-1 does not fit it, so the project uses IS 16700:2023 for the slab.", "Decision of the project owner.")

    doc.add_heading("Stiffness of a storey", 1)
    say("How it is measured, step by step:")
    for text in ("Load the model with the seismic weight and P-Delta. Note the position of every floor.",
                 "Push every floor through its centre of mass. The forces add up to 1% of the seismic weight.",
                 "Read the movement u of every floor and take off the position under gravity.",
                 "Storey shear V is the sum of the floor forces at and above the storey.",
                 "Storey movement δ is u of the floor above minus u of the floor below.",
                 "Stiffness K = V / δ."):
        say(text, style="List Bullet")
    doc.add_picture(str(figures[0]), width=Cm(16.5))
    say("Figure 1. How storey stiffness is measured.")
    say(f"Example: {line['layout']}, {line['state']}, direction {line['axis']}, storey {line['storey']}.")
    table(("Storey", "V (kN)", "δ (m)", "K = V / δ (kN/m)"), [(r["storey"], f"{r['V']:,.2f}", f"{r['delta']:.8f}", f"{r['K']:,.0f}") for r in (above, here)], (2.5, 4., 4.5, 5.))
    say(f"Ratio = {here['K']:,.0f} / {above['K']:,.0f} = {line['ratio']:.3f}.", "NBC 105:2025 §5.4.1.2, printed p. 33: soft below 0.70.")

    doc.add_heading("Soft storey check", 1)
    table(("Layout", "Load", "State", "Dir.", "K / K above, limit 0.70", "Storey", "K / mean of three, limit 0.80", "Storey", "Result"),
          [(r["layout"], "Reference" if r["load"] == REFERENCE else "Static", r["state"], r["axis"], f"{r['ratio']:.3f}", r["storey"], f"{r['ratio_mean']:.3f}", r["storey_mean"],
            "Soft" if r["status"] == "SOFT" else "Not soft") for r in low], (1.6, 2.1, 1.3, 1., 2.7, 1.5, 3.1, 1.5, 2.2), 8)
    if any(p["load"] == STATIC for c in cases for p in c["profiles"]):
        k, ratio = load_difference(cases)
        say(f"The load changes the stiffness of single storeys by up to {100 * k:.0f}%. The lowest ratio of a layout changes by no more than {ratio:.3f}. {compare_loads(cases)}",
            "NBC 105:2025 does not name a load for this check, so two different loads were used.")
    doc.add_picture(str(figures[1]), width=Cm(16.5))
    say("Figure 2. Storey stiffness, and its ratio to the storey above.")

    doc.add_heading("Where each stiffness is used", 1)
    table(("Analysis", "Stiffness", "Source"), USES, (5.2, 9.8, 2.))
    doc.add_heading("Nonlinear model", 1)
    say("Table 3-1 is not used here. The materials set the stiffness at every step, as §9.3.1.1 (printed p. 45) asks.")
    table(("Member", "Element", "Stiffness"), [row[:3] for row in NONLINEAR], (3., 5.4, 8.6))
    known = [c for c in cases if c["periods"]]
    if known:
        say("Check with the periods. A shorter period means a stiffer model.")
        table(("Layout", "Elastic model at ULS, first two periods (s)", "Nonlinear model at the start, first two periods (s)"),
              [(c["name"], *(" and ".join(f"{t:.2f}" for t in c["periods"][k]) for k in ("elastic", "nonlinear"))) for c in known], (3., 6.5, 7.5))

    doc.add_heading("Comments and limits", 1)
    table(("Subject", "Comment", "What it means", "Source"), COMMENTS, (2.7, 7.4, 5.2, 1.7), 8)
    doc.add_heading("Sources", 1)
    code = [s for s in SOURCES if s["title"] == _NBC["title"]]
    p = say(f"{_NBC['title']}. {_NBC['authors']}, {_NBC['year']}. ")
    _link(p, "Official PDF", _NBC["link"])
    p.add_run(". Page numbers are the printed ones.")
    table(("Key", "Clause and page", "Used for"), [(s["key"], s["place"], s["used_for"]) for s in code], (1.4, 6., 9.6), 8)
    say("Other sources:")
    others = [s for s in SOURCES if s not in code]
    t = table(("Key", "Title and authors", "Place", "DOI or link", "Used for"),
              [(s["key"], f"{s['title']}. {s['authors']}, {s['year']}.", s["place"], "", s["used_for"]) for s in others], (1.1, 5.4, 3.6, 3.4, 3.5), 7.5)
    for row, s in zip(t.rows[1:], others):
        if s["doi"] or s["link"]:
            _link(row.cells[3].paragraphs[0], s["doi"] or "Open the document", "https://doi.org/" + s["doi"] if s["doi"] else s["link"], 7.5)
    doc.save(path)
    return path


def publish(cases, folder):
    """Write the workbook, the Word report and the two figures. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    if not cases or not all(any(p["load"] == REFERENCE for p in c["profiles"]) for c in cases):
        raise ValueError("Every case needs the storey results of launcher 41.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    figures = [folder / name for name in FIGURES]
    for path, figure in zip(figures, (_method_figure(), _storey_figure(cases))):
        figure.savefig(path)
    return [_workbook(cases, folder / WORKBOOK), _word(cases, folder / REPORT, figures), *figures]


def main(argv=None):
    """Write one pair of files for several saved cases. [REF docs/source/components/validation/stiffness_basis_report.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", nargs="+", action="append", required=True, metavar="FOLDER",
                        help="Case folder, then one or more result folders of launcher 41 for it. Repeat for each layout")
    parser.add_argument("--static", action="append", default=[], metavar="CASE=CSV", help="ESM_Drift_and_PDelta.csv of a case, as a second load")
    parser.add_argument("--out", help="Output folder. Default: Stiffness_Basis beside the first case, where the report collector finds it")
    args = parser.parse_args(argv)
    static = dict(v.split("=", 1) for v in args.static)
    cases = [read_case(Path(folder).name, folder, reviews, static=static.get(Path(folder).name)) for folder, *reviews in args.case]
    for path in publish(cases, args.out or Path(args.case[0][0]).resolve().parent / "Stiffness_Basis"):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
