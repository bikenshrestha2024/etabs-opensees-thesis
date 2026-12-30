"""Rebuild T1 gravity and damper terminal modes in a disposable copy of each case.

[REF docs/source/docs/validation/20261230_FVD_T1/basis.py.md]
"""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT.parent / "outputs"
T1 = OUT / "OutriggerBeams/T1"
COMMON = T1 / "Nonlinear_M0_M6"
ENGINE = T1 / "Engine"
sys.path[:0] = list(map(str, [ENGINE, ROOT, Path(__file__).parent.parent / "20261230_OUTRIGGER_BEAMS",
                              Path(__file__).parent.parent / "20261230_FVD_M246"]))
import nonlinear_run as nr
from components.model import common_sections, damper_hosts
from components.ui.opensees_studio_case import load_case
from components.nonlinear_time_history import damped_outrigger as runner
from components.sections import fvd_building_sizing as sizing
import ifc_check


def _basis(name, work):
    if not __debug__ or name not in nr.DAMPERS or not Path(common_sections.__file__).is_relative_to(ENGINE):
        raise RuntimeError(f"Use the pinned T1 engine and one damped case, got {common_sections.__file__}")
    for i in range(3):
        if i:
            time.sleep(3)
        free = nr.free()
        print(name, "free GiB", free, flush=True)
        if any(free[k] < v for k, v in dict(ram=6, commit=7, disk=25).items()):
            raise RuntimeError("Insufficient headroom")
    common_sections.require_current_study(T1 / "Cases")
    source = T1 / "Cases" / name
    model = load_case(source)
    ids = dict(model_sha256=model.model_sha256, config_sha256=model.config_sha256)
    built = nr.read(T1 / f"Built_{name}.json")
    assert all(built[k] == v for k, v in ids.items())
    assert (built["width_mm"], built["depth_mm"], built["beams"], built["brace_mm"]) == (950,1150,56,[406.4,20])
    assert built["study"] == "OutriggerBeamsT1" and built["trial"] == "T1"
    prepared, count = ifc_check._prepared(COMMON, name, ids)
    schedule = nr.dampers(runner, model, name, nr.DAMPERS[name])
    assert prepared == {leg["source_frame"]:leg for leg in schedule}
    for axis in ("XY", "YX"):
        key = f"{name}_Kocaeli_{axis}_ULS_1"
        top = COMMON / "Prepared" / ("OutriggerBeamsT1_" + key)
        receipt, inputs = nr.read(top / "Identity.json"), top / key / "Inputs.json"
        assert receipt["inputs_sha256"] == nr.sha(inputs)
        assert nr.read(inputs)["devices"] == schedule
    target = work / "Modes" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(target)

    def _matched(case, layout):
        assert layout["variant"] == name and layout["damped"]
        assert (case.model_sha256,case.config_sha256) == (model.model_sha256,model.config_sha256)
        assert nr.dampers(runner, case, name, nr.DAMPERS[name]) == schedule
        return schedule

    with tempfile.TemporaryDirectory(dir=work) as tmp:
        clone = Path(tmp) / name
        clone.mkdir()
        for p in source.iterdir():
            if p.is_file() and p.suffix.lower() in (".json",".csv"):
                shutil.copyfile(p, clone / p.name)
        src = damper_hosts.review_path(source, model.model_sha256)
        dst = clone / src.relative_to(source)
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
        os.environ["OPENSEES_LINTEL_FY_MPA"] = "550"
        print(name, "verified links", len(schedule), "prepared intervals", count, flush=True)
        # Only this isolated modal process uses the exact prepared research schedule.
        with patch.object(sizing, "sizing_links", _matched):
            sizing.modal_basis(clone, target, modes=96)
    result = sizing.load_basis(target,model_sha256=model.model_sha256)
    assert result["links"] == schedule and result["config_sha256"] == model.config_sha256
    assert min(result["mass_percent"]) >= 90 and result["braces_left_out"] == len(schedule)
    print(name, result["first_periods_s"],result["mass_percent"], nr.sha(target/"Modes.npz"), flush=True)


if __name__ == "__main__":
    _basis(sys.argv[1], Path(sys.argv[2]).resolve())
