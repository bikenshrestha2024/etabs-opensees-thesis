"""Inspect one matched export and count its section assignments, with no solver imports."""
import argparse
import csv
import os
import sys
from pathlib import Path
from collections import Counter

import psutil
for k in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
sys.dont_write_bytecode=True
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 15)

import matched_sections as a


def inventory(arm):
    sizes = Counter(v[0] for v in arm.sections.values())
    plate = Counter(r["plate_mm"] for r in arm.schedule["walls"])
    counts = Counter(v["kind"] for v in arm.schedule["frame_map"])
    assert sum(plate.values()) == 225
    assert counts == {"BEAM":1778,"COLUMN":450}
    assert len({row["matched_id"] for row in arm.schedule["frame_map"]})==83
    assert len({arm.payload["frames"][i]["object"] for i,v in arm.sections.items() if v[0]=="BEAM"}) == 750
    build = a.read(arm.root / "Build" / f"Built{arm.case.name}.json")
    return dict(study=arm.schedule["study"],layout=arm.schedule["layout"],model_sha256=arm.pin["model"],
                config_sha256=arm.pin["config"],frame_sha256=a.FRAME_HASH,templates=83,
                beam_members=750,beam_zones=counts["BEAM"],beam_segments=sizes["BEAM"],
                columns=sizes["COLUMN"],reduced_torsion_objects=len(arm.torsion),
                walls_36=plate[36],walls_55=plate[55],paired_shells=len(arm.thickness),
                boundary_panels=len(arm.boundary["panels"]),headers=len(arm.diagonal),
                model_CHS=build["CHS"],model_FVD=build["FVD"],
                raw_CQC_sha256=arm.pin["header"] or "",
                assignment_test="PROFILE_AND_COMMANDS" if arm.pin["header"] else "PROFILE_ONLY",
                analysis="NO_SOLVE")


def command(study, layout, root, folder):
    if psutil.virtual_memory().available < 4.25 * 2**30:
        raise SystemExit("Insufficient physical headroom for offline inventory")
    if layout == "M5":
        with a.runtime(study,layout,folder/study,outputs=root) as ctx:
            from components.ui.opensees_studio_case import load_case
            case = load_case(ctx.arm.case)
            assert case.can_launch_analyses and ctx.runner.coupling_demand(case,"ULS") == ctx.arm.header
            assert ctx.arm.rd.latest_design(case.root,case.model_sha256) == ctx.source
            assert len(ctx.arm.wm.node_derived_manifest(ctx.arm.payload,case.model_sha256)["panels"]) == 1150
            data = inventory(ctx.arm)
    else:
        arm = a._arm(root,study,layout)
        data = inventory(arm)
        try:
            a.verify_header(arm)
        except ValueError:
            pass
        else:
            raise AssertionError("This new receipt needs an independent check and fresh input pack")
    assert not any(k.startswith("openseespy")for k in sys.modules)
    print(",".join(str(i) for i in data.values()))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study",choices=a.STUDIES)
    parser.add_argument("layout")
    parser.add_argument("--outputs",type=Path,default=a.HERE.parents[1])
    parser.add_argument("--packs",type=Path,default=a.HERE)
    options=parser.parse_args()
    command(options.study,options.layout,options.outputs,options.packs)
