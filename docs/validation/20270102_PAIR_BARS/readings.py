"""Five comparisons above 1 on 2 January 2027: their highest values, the check that decides, and the values with the bars of this folder.

    python -B docs/validation/20270102_PAIR_BARS/readings.py <outputs folder>

Rules and words come from ``check_sources.READINGS``. The values of the 49 intervals of the member review come from its published tables, the others from
``Sections.csv`` and ``Checks.csv``. The whole wall is calculated again with the second bars at the forces that every run saved, with the same function.
The beam cover is an estimate at the recorded curvature. Solved runs stand in ``Proof.csv``, see ``proof_read.py``, and ``size_report.solved`` shows them in the reports.
[REF docs/validation/20270102_PAIR_BARS/README.md] [REF docs/source/components/validation/check_sources.py.md]
"""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261231_FINAL_RUNS")]
FIELDS = "name", "highest", "where", "decides", "decides_use", "decides_where", "paired", "paired_basis", "compares", "clause", "why"


def cover_strain(section, curvature, axial_kN=0.):
    """Compression strain of the edge of a beam section and its moment in kN·m, at a curvature per m, by a fibre sum with the laws of the model."""
    import numpy as np
    from components.nbc105 import member_details as details

    core, plain = details.curves()["sections"][section["id"]], details.law("cover")
    held, bar = details.law(core["law"]), details.law("bar")
    b, h, edge, n = section["width_mm"], section["depth_mm"], section["cover_mm"] + section["link_mm"] / 2, 600
    y = (np.arange(n) + .5) * h / n - h / 2
    concrete = lambda e, law: np.interp(e, law["strain"], law["stress"], left=0., right=0.)
    steel = lambda e: np.sign(e) * np.interp(abs(e), bar["strain"], bar["stress"])
    z, area = np.array([[z, math.pi / 4 * d * d] for _, z, d in section["bars"]]).T
    inside = 1 - 2 * edge / b

    def force(middle):
        e, s = middle + curvature / 1e3 * y, middle + curvature / 1e3 * z
        f = np.where(abs(y) < h / 2 - edge, inside * concrete(e, held) + (1 - inside) * concrete(e, plain), concrete(e, plain)) * b * h / n
        return (f.sum() + (steel(s) * area).sum()) / 1e3 - axial_kN, ((f * y).sum() + (steel(s) * area * z).sum()) / 1e6

    low, high = -.05, .05
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (low, middle) if force(middle)[0] > 0 else (middle, high)
    return middle + curvature / 1e3 * h / 2, force(middle)[1]


def _wall(job):
    import real_sections

    top, bars = job
    row = next(r for r in real_sections.read(top, bars) if r["check"] == "wall_section")
    return row["use_345"], f"{label(row)}, {row['place_345']}"


def label(r):
    return f"{r['layout']} {r['event']} {r['direction']}" + (f" part {r['part']}" if int(r["part"]) > 1 else "")


def beam_cover(row, audit):
    """(ratio with the bars of this folder, moment before, moment after) for one audited beam end: the curvature that gives the recorded strain, then the new bars."""
    from components.nbc105 import member_details as details

    beam = next(m for m in details.members("M1", "Beam", int(audit["storey"])) if m["member"] == audit["member"])
    zone = {"I": "START", "J": "END"}[audit["end"]]
    before, after = details.scheduled(beam, zone, audit["schedule"]), details.scheduled(beam, zone, "paired")
    low, high = 0., 1.
    for _ in range(50):
        turn = (low + high) / 2
        low, high = (low, turn) if cover_strain(before, turn)[0] > float(audit["strain"]) else (turn, high)
    (new, strength), (_, old) = cover_strain(after, turn), cover_strain(before, turn)
    return new / float(audit["limit"]), old, strength


def main(outputs):
    from components.ui import nbc_book, size_results
    from components.validation.check_sources import READINGS

    data = size_results.read(size_results.FOLDER)
    runs, checks = {r["run"]: r for r in data["Response"]}, data["Checks"]
    sections = lambda check, field: max((r for r in data["Sections"] if r["check"] == check and r[field]), key=lambda r: float(r[field]))
    net = max(nbc_book._recorders(data)[1], key=lambda r: float(r["rc_ratio"]))
    with (ROOT / "docs/validation/20261231_MEMBER_DETAILS/Tables/Cover_Audit.csv").open(encoding="utf-8-sig", newline="") as file:
        covers = sorted((r for r in csv.DictReader(file) if r["kind"] == "Beam"), key=lambda r: -float(r["ratio"]))
    wall, plate, pull = sections("wall_section", "use_345"), sections("wall_section", "beside"), sections("coupling_signed", "use")
    highest = [(net["rc_ratio"], f"{label(runs[net['run']])}, {net['pier']}"), (plate["beside"], label(plate)), (wall["use_345"], f"{label(wall)}, {wall['place_345']}"),
               (pull["use"], f"{label(pull)}, beam {pull['place']}"), (covers[0]["ratio"], f"{covers[0]['run']}, beam {covers[0]['member']}")]

    bars = {w["pier"]: w for w in json.loads((HERE / "Tables/WallAndHeader.json").read_text("utf8"))["walls"]}
    tops = [size_results.case_folder(Path(outputs), name).parent for name in runs]
    with ProcessPoolExecutor(6) as pool:
        walls = sorted(pool.map(_wall, [(top, bars) for top in tops]), reverse=True)
    four = [beam_cover(r, r) for r in covers if float(r["ratio"]) > .94 and r["member"] in ("287", "295", "321", "331")]
    other = max(float(r["ratio"]) for r in covers if r["member"] not in ("287", "295", "321", "331") and r["schedule"] == "latest")
    paired = {2: (walls[0][0], f"calculated at the saved forces of {len(walls)} runs, highest in {walls[0][1]}"),
              4: (max(v[0] for v in four), f"estimate at the recorded curvature of the four beams, other beams with these bars up to {other:.2f}")}
    with (HERE / "Tables/Readings.csv").open("w", encoding="utf-8", newline="") as file:
        table = csv.DictWriter(file, FIELDS, lineterminator="\n")
        table.writeheader()
        for k, (r, (use, where)) in enumerate(zip(READINGS, highest)):
            top = max((c for c in checks if c["check"] in r.decides), key=lambda c: float(c["use"]))
            new, basis = paired.get(k, ("", "not changed by these bars"))
            table.writerow(dict(name=r.name, highest=f"{float(use):.5f}", where=where, decides=size_results.PLAIN[top["check"]], decides_use=f"{float(top['use']):.5f}",
                                decides_where=f"{label(top)}, {top['place']}", paired=new and f"{float(new):.3f}", paired_basis=basis, compares=r.compares, clause=r.clause, why=r.why))
            print(f"{r.name:38s} {float(use):.3f} {where:60.60s} decides {float(top['use']):.3f} {top['check']} paired {new and round(float(new), 3)} {basis}")
    print("bending of the four beams, kN·m before and after", [(round(a), round(b)) for _, a, b in four], "walls above 1:", sum(w[0] > 1 for w in walls))


if __name__ == "__main__":
    main(sys.argv[1])
