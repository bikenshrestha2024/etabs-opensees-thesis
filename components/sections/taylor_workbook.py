"""Read and independently screen the Taylor FVD preliminary design workbook.

[REF excel/verification/damper_design/README.md, T1–T4 and Taylor_FVD_Design.xlsx]
The source is read once. This module has no GUI, solver or assignment side effects.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from zipfile import BadZipFile

TEMPLATE_PATH = Path("excel/verification/damper_design/Taylor_FVD_Design.xlsx")
TEMPLATE_SHA256 = "a3a91091c668907fdf870b9c66a992436dac039293aebe058b655f38135e3335"
_GROUPS = "CDEF"
_INPUT_ROWS = (*range(6, 18), 48, 49, 50, 52)
_EDITABLE = {
    "Sizing": {f"{col}{row}" for col in _GROUPS for row in _INPUT_ROWS},
    "Locations": {f"{col}{row}" for col in "GH" for row in range(5, 45)},
}

# The staged runtime can verify the published sheets without a second workbook.
_FIXED = {
    "Catalog": "70b6b669bd3c437212aed409ef0259ce7fd3286c89187fd389e415f9888ad31a",
    "Sizing": "d96ec356f66e8a890fafbcef2375dcd5eb5d0efcdc2279ddca05c8d99c9e5d33",
    "Locations": "9a51a58b36d10d566c9f87d9a8a4ba2073e724cfbc38cffb973bcaca2de9adc7",
    "Review": "c188608030fea9bfc38a599e337d661b584f28b7df3234e55eec3e73767fb166",
    "Coefficients": "533315e6ca3da76921ee986531029350d0d91fc4ee5db5fb8c182e2e4c1c862d",
    "Bay plan": "fec47670afac933770204d3ca608bb7a577e4aced6cbd636be1cf06fd60d004a",
    "Sources": "a8b4d336febd7191cde960557826f4e4ef0847bad94ba7f007b3f704cdaf3e98",
}
_LEGACY_LAYOUT = {
    "Locations": "26a69a564983041cfd0d9583a6736d297e3e5590d1c3105d900aabb34748ea73",
    "Bay plan": "245e61f18171aae52540e52ae54590cae6270241640b12fee9b16bcfd1fe356e",
}


def _signature(sheet):
    """Fingerprint the fixed template cells, including formulas but excluding Excel caches."""
    # Keep malformed sheet dimensions from forcing iteration over a complete
    # Excel grid. The published sheets are at most 59 rows by 16 columns.
    if sheet.max_row > 1000 or sheet.max_column > 100:
        raise ValueError(f"{sheet.title} has unexpected worksheet dimensions")
    cells = []
    editable = _EDITABLE.get(sheet.title, ())
    for row in sheet:
        for cell in row:
            if cell.value is None or cell.coordinate in editable:
                continue
            if sheet.title == "Sizing" and cell.column == 7 and cell.row > 4:
                continue  # The amber example never participates in an import.
            value = cell.value
            if cell.data_type == "n":
                value = float(value)
            cells.append((cell.coordinate, cell.data_type, value))
    return sha256(json.dumps(cells, separators=(",", ":")).encode()).hexdigest()


def _number(value, ref, *, integer=False, allow_zero=False):
    if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
            or (value == 0 and not allow_zero)):
        expected = "nonnegative" if allow_zero else "positive"
        raise ValueError(f"{ref} requires a finite {expected} number")
    if integer:
        if int(value) != value or value > 2**53 - 1:
            raise ValueError(f"{ref} requires an exactly representable positive integer")
        return int(value)
    return value


def _inputs(sheet, col):
    values = {}
    for row in _INPUT_ROWS:
        cell = sheet[f"{col}{row}"]
        ref = f"Sizing!{col}{row}"
        value = cell.value
        if value is not None:
            if row == 13:
                if value not in ("HSS", "Integral", "Telescopic"):
                    raise ValueError(f"{ref} requires HSS, Integral or Telescopic")
            else:
                # The Excel validation dropdown can return a model ID as text.
                if row == 17 and isinstance(value, str) and value.isdecimal():
                    value = int(value)
                value = _number(value, ref, integer=row in (12, 17), allow_zero=row == 10)
                if (row == 11 and value < 1) or (row == 52 and value > 1):
                    raise ValueError(f"{ref} property bound is on the wrong side of nominal")
        values[row] = value
    return values


def _check_cache(sheet, coordinate, expected):
    """Allow empty caches after an openpyxl save. Never use them as inputs."""
    ref = f"{sheet.title}!{coordinate}"
    if type(expected) in (float, int) and not math.isfinite(expected):
        raise ValueError(f"{ref} calculation is nonfinite")
    actual = sheet[coordinate].value
    if actual is None or actual == "":
        return
    if type(expected) in (float, int) and type(actual) in (float, int):
        if math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-14):
            return
    elif type(expected) is type(actual) and actual == expected:
        return
    raise ValueError(f"{ref} has a stale or invalid formula result. Recalculate and save the workbook.")


def _catalog(book, cached):
    sheet = book["Catalog"]
    kip, inch = sheet["B19"].value, sheet["B20"].value
    models = {}
    for row in range(6, 17):
        model, metric, us, _, _, stroke, spring, _, body = (
            cell.value for cell in sheet[row][:9]
        )
        converted = us * kip
        limit = min(converted, metric)
        kd = spring * kip / inch if spring else None
        for column, value in (("D", converted), ("E", limit), ("H", kd)):
            _check_cache(cached["Catalog"], f"{column}{row}", value)
        models[model] = (metric, converted, limit, stroke, kd, body)
    library = book["Coefficients"]
    alpha = library["B3"].value
    coefficients = []
    for row in range(5, 35):
        coefficient = library[f"C{row}"].value
        coefficients.append(coefficient)
        for column, speed in (("D", .1), ("E", .5)):
            _check_cache(cached["Coefficients"], f"{column}{row}", coefficient * speed**alpha)
    return models, coefficients, alpha


def _calculate(v, models, coefficients, alpha):
    """Reproduce Sizing by row. [REF Taylor T3 Table 4.1, Eqs. 7.1.1 and 7.1.6]"""
    results = {20: alpha, 51: v[14]}
    if v[14] is None and all(v[i] for i in (48, 49, 50)):
        results[51] = _number(v[48] * v[49] / v[50], "Extender stiffness")
    ke = results[51]
    missing = sum(v[r] is None for r in range(6, 14))
    if missing:
        results[18] = results[43] = "Enter inputs" if missing == 8 else "HOLD inputs"
        return results
    results[18] = "Ready"
    n, extender, length = v[12], v[13], v[15]
    demand = _number(v[6] / (n * v[7]**alpha), "Required C")
    travel = v[9] + v[10]
    results[21], results[27] = demand, travel
    cd = next((c for c in coefficients if c >= demand), None)
    if cd is None:
        results[22] = results[43] = "Custom C"
        return results

    upper = cd * v[11]
    nominal_force = n * cd * v[7]**alpha
    upper_force = n * upper * v[8]**alpha
    force = max(nominal_force, upper_force, v[16] or 0) / n
    first = next((model for model, (_, _, rating, stroke, _, _) in models.items()
                  if rating >= force and stroke >= travel), "Custom")
    selected = first if v[17] is None else v[17] if v[17] in models else "Invalid ID"
    results.update({
        22: cd, 23: upper, 24: nominal_force, 25: upper_force, 26: force,
        28: first, 29: selected, 39: n * cd, 40: n * upper,
        53: n * cd * v[52] if v[52] else None, 54: force * n,
        55: nominal_force / v[6] - 1,
    })
    if selected not in models:
        results[43] = selected
        return results

    metric, us, limit, stroke, kd, body = models[selected]
    results.update({30: metric, 31: us, 32: limit, 33: stroke,
                    34: force / limit, 35: travel / stroke, 36: kd})
    if kd and ke:
        results[37] = _number(1 / (1 / kd + 1 / ke), "Series stiffness")
        results[38] = n * results[37]
    if not length:
        fit = "Need length"
    elif extender == "HSS":
        results[41] = length - body if body else "Factory"
        fit = "Factory" if not body else "Check ends" if length > body else "HOLD fit"
    else:
        fit = "Factory" if length > 9144 else "Check T4"
    results[42] = fit
    if force > limit or travel > stroke:
        status = "REVISE"
    elif fit in ("HOLD fit", "Factory"):
        status = fit
    elif 38 not in results:
        status = "Need K"
    elif not length:
        status = "Need length"
    elif not v[16] or not results[53]:
        status = "Trial only"
    else:
        status = "Review"
    results[43] = status
    return results


def _group(book, cached, col, catalog, count, index):
    values = _inputs(book["Sizing"], col)
    results = _calculate(values, *catalog)
    for row in (18, *range(20, 44), 51, 53, 54, 55):
        _check_cache(cached["Sizing"], f"{col}{row}", results.get(row))
    total = count * values[12] if results[18] == "Ready" else None
    summary = (count, total, *(results.get(r) for r in (29, 35, 34, 38, 39, 43)))
    for letter, value in zip("BCDEFGHI", summary):
        _check_cache(cached["Review"], f"{letter}{index}", value)
    return {
        "status": results[43], "K": results.get(38), "alpha": results[20],
        "Cd": results.get(39), "Cd_lower": results.get(53), "Cd_upper": results.get(40),
        "total_units": total, "units": values[12], "model": results.get(29), "extender": values[13],
        "pin_length_mm": values[15], "allowance_mm": values[10], "coupled_force_kN": values[16],
        "force_limit_kN": results.get(32), "stroke_limit_mm": results.get(33),
        "governing_force_kN": results.get(26), "required_stroke_mm": results.get(27),
        "inputs": {f"Sizing!{col}{row}": value for row, value in values.items()},
    }


def _placement(book, cached, groups, require_complete, resolve_ids):
    seen = {"G": set(), "H": set()}
    rows = []
    schedule = book["Locations"]
    for row in range(5, 45):
        level, axis, bay, pair, group = (cell.value for cell in schedule[row][:5])
        tags = {}
        for col, known in seen.items():
            ref = f"Locations!{col}{row}"
            value = schedule[f"{col}{row}"].value
            if value is not None:
                value = _number(value, ref, integer=True)
                if value in known:
                    raise ValueError(f"{ref} duplicates an earlier ID in column {col}")
                known.add(value)
            elif require_complete and (not resolve_ids or (col == "G" and level == 13)):
                raise ValueError(f"{ref} requires an ID for this layout")
            tags[col] = value
        design = groups[group]
        identity = "Verify chord" if all(tags.values()) else "Pending"
        expected = (design["model"], design["units"], design["extender"], identity)
        for col, value in zip("IJKL", expected):
            _check_cache(cached["Locations"], f"{col}{row}", value)
        rows.append(dict(level=level, axis=axis, bay=bay, pair=pair, group=group,
                         export_tag=tags["G"], solver_tag=tags["H"], cell=f"Locations!G{row}"))
    for row in book["Bay plan"]:
        for cell in row:
            if cell.data_type == "f":
                # All 20 pinned formulas are simple references to Locations!C.
                bay = schedule[cell.value.split("!")[1]].value
                _check_cache(cached["Bay plan"], cell.coordinate, bay)
    return rows


def read_design(path, *, require_complete=False, resolve_ids=False):
    """Return the source SHA-256, per-link parallel properties and 40 proposed placements.

    [REF excel/verification/damper_design/Taylor_FVD_Design.xlsx Sizing and Locations]
    K is kN/m, Cd is kN/(m/s)^alpha. Force and half-stroke limits apply per unit.
    Raise ValueError for unsafe input or failed required screens. In exploratory
    geometry-binding mode, the caller must resolve missing solver and cap IDs and
    obtain the coupled force. This function never approves, binds or runs a design.
    """
    from openpyxl import load_workbook

    payload = Path(path).read_bytes()
    try:
        book = load_workbook(BytesIO(payload), keep_links=False)
        cached = load_workbook(BytesIO(payload), data_only=True, keep_links=False)
    except (BadZipFile, KeyError, OSError, ValueError, OverflowError) as exc:
        raise ValueError("Cannot read Taylor design workbook") from exc
    try:
        signatures = {name: _signature(book[name]) for name in _FIXED if name in book}
        expected = _FIXED
        if all(signatures.get(name) == digest for name, digest in _LEGACY_LAYOUT.items()):
            expected = {**_FIXED, **_LEGACY_LAYOUT}
        for name, digest in expected.items():
            if signatures.get(name) != digest:
                raise ValueError(f"{name} differs from the published Taylor template. Check formulas and fixed cells.")
        catalog = _catalog(book, cached)
        schedule = [cell.value for cell in book["Locations"]["E"][4:44]]
        groups = {col: _group(book, cached, col, catalog, schedule.count(col), index)
                  for index, col in enumerate(_GROUPS, 6)}
        totals = [group["total_units"] for group in groups.values()]
        _check_cache(cached["Review"], "B10", len(schedule))
        _check_cache(cached["Review"], "C10", sum(totals) if all(totals) else "Pending")
        if require_complete:
            for col, group in groups.items():
                trial = (resolve_ids and group["status"] == "Trial only"
                         and group["coupled_force_kN"] is None and group["Cd_lower"] is not None)
                if group["status"] != "Review" and not trial:
                    raise ValueError(f"Sizing!{col}43 reports {group['status']}. Check the group inputs.")
        placement = _placement(book, cached, groups, require_complete, resolve_ids)
        return {"workbook_sha256": sha256(payload).hexdigest(), "groups": groups, "placement": placement}
    except (ArithmeticError, TypeError) as exc:
        raise ValueError("Invalid Taylor workbook data or numerical overflow") from exc
    finally:
        book.close()
        cached.close()
