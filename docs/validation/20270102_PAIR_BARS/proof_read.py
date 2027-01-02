"""The two values that the new bars should lower, in the runs solved again with them, beside the earlier runs of the same interval.

    python -B docs/validation/20270102_PAIR_BARS/proof_read.py <outputs folder>

Reads the member recorders with the functions of the other reports, writes ``Tables/Proof.csv`` and changes no run folder.
[REF docs/validation/20270102_PAIR_BARS/README.md]
"""
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "20261231_FINAL_RUNS"), str(HERE)]
COVER = .006                                                                  # strain at which the model drops the cover
FIELDS = "layout", "event", "direction", "bars", "wall_345", "wall_place", "wall_at_s", "wall_N_kN", "wall_M_kNm", "wall_379", "beam_cover", "beam", "beam_element", "pull", "pull_beam", "plate_alone"


def values(top, bars):
    """One row of a finished run."""
    import real_sections

    rows = {r["check"]: r for r in real_sections.read(top)}
    wall, pull = rows["wall_section"], rows["coupling_signed"]
    place = top / json.loads((top / "Finished.json").read_bytes())["run"] / "NONLINEAR_RC" / wall["direction"]
    with (place / "Material_States.csv").open(encoding="utf-8-sig", newline="") as file:
        low = min((r for r in csv.DictReader(file) if r["category"] == "BEAM"), key=lambda r: float(r["cover_compression_strain"]))
    return dict(layout=wall["layout"], event=wall["event"], direction=wall["direction"], bars=bars, wall_345=wall["use_345"], wall_place=wall["place_345"], wall_at_s=wall["time_345_s"],
                wall_N_kN=wall["N_345_kN"], wall_M_kNm=wall["M_345_kNm"], wall_379=wall["use"], beam_cover=round(-float(low["cover_compression_strain"]) / COVER, 5), beam=low["member"],
                beam_element=low["element"], pull=pull["use"], pull_beam=pull["place"], plate_alone=wall["beside"])


def main(outputs):
    import proof_runs
    import nonlinear_queue
    import nonlinear_setup

    nonlinear_setup.use_final()
    root, out = Path(outputs) / nonlinear_setup.BASE / nonlinear_setup.ALL, []
    for row in proof_runs.RUNS:
        name = nonlinear_queue.run_name(row)
        for folder in (root / "Runs", root / "Proof/Runs"):
            if (folder / name / "Finished.json").is_file():
                out.append(values(folder / name, "paired" if folder.parent.name == "Proof" else "latest"))
    with (HERE / "Tables/Proof.csv").open("w", encoding="utf-8", newline="") as file:
        table = csv.DictWriter(file, FIELDS, lineterminator="\n")
        table.writeheader()
        table.writerows(out)
    for r in out:
        print({k: r[k] for k in ("layout", "bars", "wall_345", "wall_place", "wall_379", "beam_cover", "beam", "pull", "plate_alone")})


if __name__ == "__main__":
    main(sys.argv[1])
