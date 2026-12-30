"""Read-only comparison of archived FVD studies. [REF docs/validation/20261230_REVIEW51/README_envelope.md]"""
import csv
from hashlib import sha256
import io
import itertools
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
SHELF = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/"
OLD = "docs/validation/20261227_NORTHRIDGE_550/Connections/FVD/"
PINS = {
    "ReducedCases.csv": "32ca2091e39db286ea1a9855e91beabed6da9eb4391e0e3da19a4c2850b2c5e9",
    "LegEnvelope.csv": "d74fea8802aaecf28efc973208dd1a0aa6e06daa2241dadbb416ea32e1b2efe6",
}
LAYOUTS = ("M2", "M4", "M6")
LEVELS = (("M2", "13"), ("M4", "13"), ("M6", "13"), ("M6", "25"))
EVENTS = ("Chi-Chi", "Gorkha", "Hector Mine", "Kobe", "Kocaeli", "Landers", "Loma Prieta", "Northridge")
GRID = set(itertools.product(EVENTS, ("XY", "YX"), (.85, 1., 1.15)))
CD, ALPHA, K = 5200, .4, 362478.46104403114


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _same(value, expected):
    _need(math.isclose(float(value), float(expected), rel_tol=1e-8, abs_tol=1e-8),
          f"Different values {value} and {expected}")


def _sources(log):
    with (ROOT / "REPORTS/INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        index = list(csv.DictReader(stream))

    def read(name):
        if name in PINS:
            file, digest, authority = OLD + name, PINS[name], "Pinned historical source"
        else:
            key = name if name.startswith("STUDIES/") else SHELF + name
            digest, = [r["sha256"] for r in index if r["file"] == key]
            file, authority = "REPORTS/" + key, "REPORTS/INDEX.csv"
        raw = (ROOT / file).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raw = raw.replace(b"\r\n", b"\n")
        _need(sha256(raw).hexdigest() == digest, "Changed evidence " + file)
        data = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True))
        _need(data and all(None not in r and None not in r.values() for r in data), file)
        log.append(dict(file=file, rows=len(data), sha256=digest, authority=authority))
        return data
    return read


def _group(rows, layout, level=None):
    return [r for r in rows if r["layout"] == layout and (level is None or r["level"] == level)]


def _key(r):
    factor = float(r["factor"]) if "factor" in r else float(r["cd"]) / CD
    return r["event"], r.get("orientation", r.get("axis")), factor


def _row(name, layout, level, rows, fields, notes, *, full=True):
    # Fields use their own maxima. No simultaneous demand tuple is inferred.
    motions = [r["event"] + " " + _key(r)[1] if full else r["event"] for r in rows]
    out = dict(source=name, scope="Reduced full motion" if full else "Building interval",
               layout=layout, level=level, records=len({s.rsplit(" ", 1)[0] for s in motions}),
               orientations=len(set(motions)), runs=48 if full else len({r["run"] for r in rows}),
               devices=40 if level == "13+25" else 20, cd=CD, alpha=ALPHA, K_kN_m=K)
    for label, key in zip(("force", "speed", "stroke", "work", "terminal", "terminal_speed"), fields, strict=True):
        if key:
            values = [float(r[key]) for r in rows]
            _need(all(math.isfinite(v) and v >= 0 for v in values), f"{name} invalid {key}")
            value = max(values)
            event = motions[values.index(value)]
        else:
            value = event = ""
        if label == "speed" and not key:
            value = (out["force_kN"] / CD)**(1 / ALPHA)
            event = out["force_event"]
        unit = dict(force="force_kN", speed="speed_m_s", stroke="stroke_mm", work="work_kJ",
                    terminal="terminal_mm", terminal_speed="terminal_m_s")[label]
        out[unit], out[label + "_event"] = value, event
    travel = out["stroke_mm"] if full else out["terminal_mm"]
    def check(factor):
        return max(out["force_kN"], CD * factor * (1.30 * out["speed_m_s"])**ALPHA)
    force, stroke, upper = check(1.15), 1.30 * travel + 10, check(1.20)
    out.update(force_check_kN=force, travel_check_mm=stroke, travel_basis="Piston" if full else "Terminal",
               force_ratio=force / 3000, travel_ratio=stroke / 125,
               status="OVER" if force > 3000 or stroke > 125 else "WITHIN",
               upper120_kN=upper, upper120_status="OVER" if upper > 3000 else "WITHIN", notes=notes)
    return out


def _full(read):
    t1 = read("FVD_T1/Motions.csv")
    expected = {(layout, level, cd, key) for layout, level in LEVELS
                for cd in ("4800", "5200", "5800") for key in GRID}
    _need(len(t1) == 576 and {(r["layout"], r["level"], r["Cd"], _key(r)) for r in t1} == expected
          and all(r["devices"] == "20" for r in t1),
          "Incomplete T1 sweep")
    fine = read("FVD_T1/Refined.csv")
    sizing = read("FVD_T1/Sizing.csv")
    p36 = read("FVD_M246/Selected.csv")
    refined = read("FVD_M246/Refined.csv")
    _need(len(fine) == 26 and len({(r["layout"], _key(r)) for r in fine}) == 19
          and all((r["layout"], r["level"]) in LEVELS for r in fine)
          and len(refined) == 18 and len(p36) == 144 and len(sizing) == 12,
          "Wrong refinement coverage")
    for newer in (True, False):
        for layout, level in (LEVELS if newer else [(m, None) for m in LAYOUTS]):
            rows = [r for r in _group(t1 if newer else p36, layout, level) if (r.get("Cd") or r.get("cd")) == "5200"]
            lookup = {_key(r): r for r in rows}
            _need(len(rows) == 48 and set(lookup) == GRID, "Incomplete reduced record set")
            extra = _group(fine if newer else refined, layout, level)
            _need(len(extra) == len({_key(r) for r in extra}), "Duplicate refinement")
            stroke = "piston_mm" if newer else "stroke_mm"
            for r in extra:
                coarse = lookup[_key(r)]
                _same(r["step_s"], .00125)
                if newer:
                    _need(r["Cd"] == "5200" and all(r[k] == coarse[k] for k in
                          ("model_sha256", "x_sha256", "y_sha256")), "Different T1 refinement")
                else:
                    _same(r["previous_kN"], coarse["force_kN"])
                    _same(r["previous_mm"], coarse[stroke])
                    r.update(force_kN=r["peak_force_kN"], stroke_mm=r["dashpot_mm"])
                for k in ("force_kN", stroke):
                    _need(abs(float(r[k]) / float(coarse[k]) - 1) < .001, "Refinement changed by over 0.1%")
            fields = ("force_kN", "speed_m_s", stroke, "work_kJ" if newer else "", "", "")
            name = "T1 full" if newer else "P36 full"
            storey = level or ("13+25" if layout == "M6" else "13")
            if newer:
                saved, = [r for r in _group(sizing, layout, level) if r["Cd"] == "5200"]
                coarse = _row(name, layout, storey, rows, fields, "")
                for k in ("force_kN", "speed_m_s", "work_kJ", "force_check_kN", "travel_check_mm"):
                    _same(coarse[k], saved[k])
                _same(coarse["stroke_mm"], saved["piston_mm"])
            note = f"Elastic frame. Includes {len(extra)} half-step level checks. "
            note += "Per-leg dashpot work." if newer else "Only total energy available."
            yield _row(name, layout, storey, rows + extra, fields, note)


def _short(read):
    legs = read("FVD_T1/Legs.csv")
    actual, = read("FVD_T1/Actual.csv")
    old = read("FVD_M246/Replay.csv")
    summaries = read("FVD_M246/Summary.csv")
    _need(len(legs) == len({r["device"] for r in legs}) == 20 and
          all((r["layout"], r["level"], r["stage"], r["states"]) == ("M2", "13", "INTERVAL DONE", "2249")
              for r in legs), "M2 leg coverage")
    for r in legs:
        r["event"] = r["motion"] + " " + r["axis"]
    row = _row("T1 NLTHA", "M2", "13", legs, ("force_kN", "", "", "work_kJ", "travel_mm", "speed_m_s"),
               "Force-implied piston speed. Per-leg terminal work sign unverified.", full=False)
    for k in ("force_check_kN", "travel_check_mm"):
        _same(row[k], actual[k])
    yield row
    _need(len(old) == len({(r["run"], r["device"]) for r in old}) == 520 and
          len({r["run"] for r in old}) == 20, "P36 duplicate history")
    for layout, level in LEVELS:
        rows = _group(old, layout, level)
        summary, = _group(summaries, layout, level)
        count = 6 if layout == "M6" else 7
        _need(len(rows) == 20 * count and len({r["event"] for r in rows}) == count
              and len({r["device"] for r in rows}) == 20
              and all(sum(s["run"] == run for s in rows) == 20 for run in {r["run"] for r in rows}),
              "P36 incomplete level")
        for r in rows:
            _same(r["force_kN"], r["replay_peak_kN"])
            _same((float(r["force_kN"]) / CD)**(1 / ALPHA), r["dashpot_speed_m_s"])
        for k, value in (("cd", CD), ("alpha", ALPHA), ("K_kN_m", K)):
            _same(summary[k], value)
        row = _row("P36 NLTHA", layout, level, rows,
                   ("force_kN", "dashpot_speed_m_s", "dashpot_mm", "work_kJ", "travel_mm", "speed_m_s"),
                   "Reconstructed piston stroke and per-leg dashpot work. Sign unverified.", full=False)
        for k in ("force_kN", "force_check_kN", "travel_check_mm", "work_kJ"):
            _same(row[k], summary[k])
        _same(row["terminal_mm"], summary["travel_mm"])
        _same(row["stroke_mm"], summary["dashpot_mm"])
        yield row


def _legacy(read):
    archive, published = read("ReducedCases.csv"), read("LegEnvelope.csv")
    chs = read("STUDIES/CHS406/FVD/Records.csv")
    r90 = read("STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Time_step.csv")
    for layout in LAYOUTS:
        level = "13+25" if layout == "M6" else "13"
        for name, data in (("Legacy archive", archive), ("Legacy CHS406 P28", chs), ("Legacy SHS R90", r90)):
            rows = _group(data, layout)
            _need(len(rows) == 48 and {_key(r) for r in rows} == GRID, "Incomplete " + name)
            fields = ("force", "speed", "stroke") if data is archive else ("force_kN", "speed_m_s", "stroke_mm")
            if data is r90:
                rows += [dict(r, **{k: r["fine_" + k] for k in fields}) for r in rows]
            row = _row(name, layout, level, rows, fields + ("", "", ""),
                       "Historical reduced model only. Exclude from matched T1 evidence.")
            if data is archive:
                source, = _group(published, layout)
                for k, dest in (("archive_max_force_kN", "force_kN"), ("max_speed_m_s", "speed_m_s"),
                                ("max_disp_mm", "stroke_mm"), ("design_force_kN", "force_check_kN"),
                                ("design_stroke_mm", "travel_check_mm"), ("Cd120_fixed_speed_kN", "upper120_kN")):
                    _same(source[k], row[dest])
            yield row


def _main(target):
    sources = []
    read = _sources(sources)
    results = [*_full(read), *_short(read), *_legacy(read)]
    _need(len(results) == len({(r["source"], r["layout"], r["level"]) for r in results}) == 21,
          "Repeated or missing envelope")
    target.mkdir(parents=True, exist_ok=True)
    for name, rows in (("DamperEnvelope", results), ("DamperSources", sources)):
        with (target / (name + ".csv")).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    _main(Path(sys.argv[1]))
