"""Display verified M6 direct histories without writing to any solver directory."""

import argparse
import html
import json
import math
import os
import time
from datetime import datetime

if __package__:
    from .m6_committed_summary import summary
    from .m6_direct_queue import AXES, DEST, NPT, TARGET, FIELDS, read, write
    from .m6_direct_view import verify
else:
    from m6_committed_summary import summary
    from m6_direct_queue import AXES, DEST, NPT, TARGET, FIELDS, read, write
    from m6_direct_view import verify

METRICS = (
    "Case",
    "Checked (s)",
    "s per 10 ms",
    "Wall Fz (kN)",
    "Strain (µε)",
    "FVDs",
    "Force (kN)",
    "Residual (kN)",
    "Moment (kN·m)",
    "Gap (%)",
)
UNAVAILABLE = ("—",) * (len(METRICS) - 1)


def metrics(label, r):
    if not r:
        return (label, *UNAVAILABLE)
    wall = r["wall_405"]
    fvd = r["fvd"]
    residual = r["residual"]
    gap = r["energy"]["gap_to_peak_input"]
    return (
        label,
        f"{r['end_s']:.2f}",
        f"{r['receipt']['wall_s_per_10ms']:.2f}",
        f"{wall['Fz_kN']['signed']:,.1f}",
        f"{wall['vertical_strain']['signed'] * 1e6:,.2f}",
        str(fvd["finite_tags"]),
        f"{fvd['force_kN']['peak_abs']:,.4g}",
        f"{residual['force_kN']['peak_abs']:.4g}",
        f"{residual['moment_kNm']['peak_abs']:.4g}",
        "—" if gap is None else f"{gap * 100:.4g}",
    )


def override_holds(data, hold, now):
    for row in data["rows"][2:]:
        axis = row[0].split()[-1]
        info = hold.get("cases", {}).get(axis, {})
        if info.get("status") == "Paused in memory":
            row[1] = (
                "Paused in memory"
                if 0 <= now - hold.get("updated", 0) < 90
                else "Verify pause"
            )
            row[-1] = "—"
    return data


def table(names, rows):
    def cells(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        "<div><table>"
        + cells("th", names)
        + "".join(cells("td", r) for r in rows)
        + "</table></div>"
    )


def render(data, now):
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="20"><title>M6 · Kobe nonlinear results</title>
<style>body{{font:15px/1.45 system-ui;color:#18334a;background:#fff;max-width:1160px;margin:14px auto;padding:0 12px}}
header{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;border-bottom:3px solid #088073}}h1{{font-size:22px}}
h2{{font-size:17px;margin:16px 0 7px}}div{{overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:right;font-variant-numeric:tabular-nums}}
td,th{{padding:7px 9px;border-bottom:1px solid #d8e0eb;white-space:nowrap}}th{{background:#203e58;color:white;font-size:13px}}td:first-child,th:first-child{{text-align:left}}
tr:nth-child(2),tr:nth-child(3){{background:#e8f7f3}}small{{color:#465d6e}}a{{color:#00665d;margin-right:1.2em}}
#age{{color:#994619}}</style>
<header><h1>M6 · Kobe nonlinear histories</h1><b>{data["updated"]} · <span id="age"></span></b></header>
<p>Full 40.94 s target · 25 storeys · 32 supports · 40 FVDs · 10 ms adaptive · 10⁻⁷ · 24 iterations</p>
{table(FIELDS, data["rows"])}
<h2>Peaks through the last verified sample</h2>
{table(METRICS, data["metrics"])}
<p>{html.escape(data["audit"])}</p>
<small>¹ The upper table shows the latest recorded residual. The lower table includes every accepted subdivision through the checked time. Wall 405 shows signed peaks at the bottom cut and the vertical strain gauges. Device force is the maximum magnitude across the 40 dampers. Residuals are separate maxima across free equations. Gap is peak absolute energy error divided by peak absolute input work. Small early inputs can exaggerate percentages.</small>
<p><small>Time per 10 ms includes retries and excludes gravity. Finish times are estimates from accepted progress. They can change rapidly with shaking and memory pressure. A paused worker resumes after the matching optimized worker exits. These partial results do not establish structural safety or engineering acceptance.</small></p>
<p><a target="_blank" href="Evidence.html">Full view</a><a target="_blank" href="../Timing.html">Timing study</a><a target="_blank" href="Evidence.json">Numerical evidence</a></p>
<script>if(Date.now()/1000-{now:.2f}>90){{document.getElementById('age').textContent='Stale snapshot · check controller';document.querySelectorAll("table:first-of-type td:last-child").forEach(e=>{{if(e.closest("table")===document.querySelector("table"))e.textContent='—'}})}}</script></html>"""


def publish(cache):
    now = time.time()
    live = DEST / "Live.json"
    data = read(live)
    hold = DEST / "Reference_Hold.json"
    if hold.exists():
        override_holds(data, read(hold), now)
    warnings = []
    if now - live.stat().st_mtime > 90 and not (DEST / "Exit.json").exists():
        warnings.append("Queue update is stale. Check the worker processes.")
        for row in data["rows"]:
            row[-1] = "—"
    for axis in AXES:
        folder = DEST / axis
        path = folder / "Progress.json"
        if not path.exists():
            continue
        p = read(path)
        upper = next(row for row in data["rows"] if row[0] == "Trial " + axis)
        stop = math.floor(100 * min(float(upper[2]), p["accepted_s"]) + 1e-5) / 100
        if stop < 0.01:
            continue
        try:
            if (
                p["orientation"] != axis
                or not p.get("step_trial")
                or p["target_s"] != TARGET
            ):
                raise ValueError("Unexpected trial identity")
            previous = cache.get(axis)
            interval = 0.01 if p["accepted_s"] < 0.50 else 0.10
            if (
                not previous
                or stop - previous["end_s"] >= interval - 1e-9
                or p["status"] != previous["receipt"]["status"]
            ):
                current = summary(folder, stop)
                if current["incomplete_tail"]:
                    warnings.append(axis + " still writing the latest interval.")
                else:
                    cache[axis] = current
        except (OSError, ValueError, KeyError, StopIteration) as err:
            warnings.append(f"{axis} awaiting verified rows. {err}")
    data["audit"] = (
        " ".join(warnings)
        or "Times begin at zero. Blank cells indicate that a complete sample is pending."
    )
    data["metrics"] = [metrics(a, cache.get(a)) for a in AXES]
    data["note"] = (
        "See individual process status, including any paused reference histories."
    )
    data["results"] = cache
    data["sample_npt"] = datetime.fromtimestamp(now, NPT).isoformat()
    write(DEST / "Evidence.json", json.dumps(data, allow_nan=False, indent=2))
    write(DEST / "Evidence.html", render(data, now))


def link_studios():
    page, _ = verify()
    text = page.read_text(encoding="utf-8")
    legacy = (DEST.parents[1] / "SharedPair/Progress.html").resolve().as_uri()
    frame_old = f'<iframe title="M6 progress" style="width:100%;height:355px;border:0" src="{legacy}"></iframe>'
    if frame_old in text:
        text = text.replace(frame_old, "", 1).replace(
            "Shared node trial | M6 Kobe XY and YX, live timing and reports",
            "Earlier shared-joint reference reports",
            1,
        )
        if 'id="m6-evidence"' in text:
            if not (DEST / "Before_Evidence_Link.html").is_file():
                raise ValueError("Missing previous Studio page backup")
            write(page, text)
    if 'id="m6-evidence"' in text:
        return
    if text.count("</h1>") != 1 or not (DEST / "Evidence.html").exists():
        raise ValueError("Expected the linked dashboard and one page heading")
    link = html.escape(
        os.path.relpath((DEST / "Evidence.html").resolve(), page.parent).replace(
            os.sep, "/"
        ),
        quote=True,
    )
    frame = f'<section id="m6-evidence"><a href="{link}">Live M6 response and ETA</a><iframe title="M6 nonlinear histories" style="display:block;width:100%;height:700px;border:0" src="{link}"></iframe></section>'
    if '<p id="m6-direct">' in text:
        before, _, rest = text.partition('<p id="m6-direct">')
        if "</p>" not in rest or "Progress.html" not in rest.partition("</p>")[0]:
            raise ValueError("Unexpected older monitor link")
        text = before + rest.partition("</p>")[2]
    with (DEST / "Before_Evidence_Link.html").open("xb") as f:
        f.write(page.read_bytes())
    write(page, text.replace("</h1>", "</h1>" + frame, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--link-studios", action="store_true")
    args = parser.parse_args()
    cache = {}
    publish(cache)
    if args.link_studios:
        link_studios()
    while args.watch:
        time.sleep(20)
        try:
            publish(cache)
            if (DEST / "Exit.json").exists():
                break
        except (PermissionError, FileNotFoundError, json.JSONDecodeError) as error:
            print(error, flush=True)


if __name__ == "__main__":
    main()
