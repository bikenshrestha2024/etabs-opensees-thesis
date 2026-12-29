"""Method and side-bar sensitivity for the two short-span series. [REF tools/preview50_sizing/README.md]"""

from sections import rc, rp, zones, dest, sys, math
from functools import lru_cache


@lru_cache(None)
def capacity(h, n, m, ds):
    layers = [(76, n * rc.bar_area(40)), (h - 76, m * rc.bar_area(40))]
    layers.extend((h * j / 4, 2 * rc.bar_area(d)) for j, d in enumerate(ds, 1))
    return float(rc.moment_capacity(rc.interaction(h, h, layers, 45, 550), 0.0))


def use(r, hog, sag):
    return max(float(r["hog_kNm"]) / hog, float(r["sag_kNm"]) / sag)


methods = []
for prefix, count in [("Short", 252), ("Robust", 84)]:
    source = rp.read(dest / (prefix + "Checks.csv"))
    assert len(source) == count
    for r in source:
        h, top, bot = map(int, (r["square_mm"], r["top"], r["bottom"]))
        ds = tuple(int(v) for v in r["side_bars_per_side_mm"].split("/"))
        key = {k: r[k] for k in ("trial", "layout", "beam", "zone", "role")}
        group = zones[r["layout"], r["beam"], r["zone"]]
        pairs = [
            (capacity(h, bot, top, d), capacity(h, top, bot, d))
            for d in (ds, (20, 20, 20), ())
        ]
        assert all(
            math.isclose(c, float(r[f]))
            for c, f in zip(pairs[0], ("hog_R_kNm", "sag_R_kNm"))
        )
        assert math.isclose(
            float(r["flexure_torsion"]), max(use(a, *pairs[0]) for a in group)
        )
        if prefix == "Robust":
            assert math.isclose(
                float(r["flexure_no_side"]), max(use(a, *pairs[2]) for a in group)
            )
        for method in sorted({a["method"] for a in group}):
            sub = [a for a in group if a["method"] == method]
            peaks = [max(sub, key=lambda a: use(a, *p)) for p in pairs]
            val, old, bare = [use(z, *p) for z, p in zip(peaks, pairs)]
            methods.append(
                dict(
                    **key,
                    method=method,
                    signed_groups=len(sub),
                    critical=peaks[0]["case"],
                    flexure_torsion=val,
                    critical_3x20=peaks[1]["case"],
                    flexure_3x20=old,
                    critical_no_side=peaks[2]["case"],
                    flexure_no_side=bare,
                    release="HELD"
                )
            )
assert len(methods) == 1680
for trial in sorted({a["trial"] for a in methods}):
    for method in sorted({a["method"] for a in methods}):
        sub = [a for a in methods if a["method"] == method and a["trial"] == trial]
        print(
            trial,
            method,
            *[
                round(max(a[k] for a in sub), 6)
                for k in ("flexure_torsion", "flexure_3x20", "flexure_no_side")
            ]
        )
if "--method-write" in sys.argv:
    rp.save(dest / "ShortMethods.csv", methods)
