"""Shared sizing checks that also run before solver startup. [REF diagonal_rating.py.md]"""

FORCE_LIMIT = 3000.0
STROKE_LIMIT = 125.0
ALLOWANCE = 10.0


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def envelope(rows):
    keys = ("drift", "roof", "base", "accel", "force", "speed", "stroke", "balance_pct")
    require(
        len({(r["event"], r["axis"]) for r in rows}) == len(rows) == 16
        and all(0 <= r[k] < float("inf") for r in rows for k in keys),
        "Incomplete envelope",
    )
    return dict(
        mean_drift=sum(r["drift"] for r in rows) / len(rows),
        **{k: max(r[k] for r in rows) for k in keys},
    )


def eligible(record):
    return record["force"] <= FORCE_LIMIT and record["stroke"] <= STROKE_LIMIT


def rating(rows, cd):
    require(
        len(rows) == 3 and {r["factor"] for r in rows} == {1.0, 0.85, 1.15},
        "Missing coefficient extremes",
    )
    limit = max(
        max(r["force"] for r in rows), 1.15 * cd * max(r["speed"] for r in rows) ** 0.4
    )
    stroke = max(r["stroke"] for r in rows) + ALLOWANCE
    return {"force": limit, "stroke": stroke}
