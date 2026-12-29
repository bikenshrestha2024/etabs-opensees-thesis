"""Offline numerical assignment checks, without OpenSees, gravity or dynamic solves."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import tempfile
import psutil

for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 15)

import matched_sections as a


class Trace:
    """Only the section, material and plate declarations are permitted."""
    def __init__(self):
        self.sections, self.plates, self.nd, self.uni, self.plate_sections = {}, {}, {}, {}, {}
        self.current = None

    def uniaxialMaterial(self, kind, tag, *params):
        assert tag not in self.uni and all(map(math.isfinite, params[:3]))
        self.uni[tag] = [kind, *params]

    def nDMaterial(self, kind, tag, *params):
        assert tag not in self.nd and kind in {"FSAM", "J2Plasticity", "PlateFiber"}
        self.nd[tag] = [kind, *params]

    def section(self, kind, tag, *params):
        if kind == "Fiber":
            assert params[0] == "-GJ" and params[1] > 0 and tag not in self.sections
            self.sections[tag] = self.current = dict(gj=params[1], fibers=[], patches=[])
        else:
            assert kind == "LayeredShell" and tag not in self.plate_sections
            self.plate_sections[tag] = params

    def patch(self, kind, tag, i, j, y1, z1, y2, z2):
        assert kind == "rect" and tag in self.uni and y2 > y1 and z2 > z1 and i > 0 and j > 0
        self.current["patches"].append((tag, (y2 - y1) * (z2 - z1)))

    def fiber(self, y, z, area, tag):
        assert self.uni[tag][0] == "Steel02" and area > 0
        self.current["fibers"].append((y, z, area))

    def element(self, kind, tag, *args):
        assert kind == "ASDShellQ4" and tag not in self.plates and args[-2:] == ("-noeas", "-drillingNL")
        self.plates[tag] = args[:4], self.plate_sections[args[4]]


def check_frames(arm, ops, installed):
    assert arm.thickness == installed["plates"]
    assert set(arm.thickness) == set(installed["walls"]) and len(installed["walls"]) == 3200
    assert len(installed["frames"]) == len(arm.sections) == 3750
    assert len(ops.sections) == len(set(installed["frames"].values()))
    from components.sections.definitions import RC_SECTION_CONFIG, rectangular_torsion_J
    cracked = set()
    for i, sec in arm.sections.items():
        kind, b, d, fc, pts = sec[:5]
        obj = str(arm.payload["frames"][i]["object"])
        factor = arm.torsion.get(obj, 1.) if kind == "BEAM" else 1.
        if factor != 1.:
            cracked.add(obj)
        tag = installed["frames"][i]
        row = ops.sections[tag]
        assert row["fibers"] == [(y/1e3, z/1e3, area*1e-6) for y, z, area in pts]
        assert len(row["patches"]) == 5 and math.isclose(sum(v for _, v in row["patches"]), b*d/1e6)
        assert ops.uni[row["patches"][0][0]][0] == "Concrete04"
        assert {ops.uni[p[0]][0] for p in row["patches"][1:]} == {"Concrete01"}
        template = next(v for k, v in RC_SECTION_CONFIG.items() if ("BEAM" in k) == (kind == "BEAM"))
        nu = float(template.get("poisson_ratio", .2))
        expected = arm.dr.DesignedModel._grade(fc)["Ec_mpa"] / (2*(1+nu)) * rectangular_torsion_J(b,d)*1e-9*factor
        assert math.isclose(expected, row["gj"])
    assert cracked == set(arm.torsion)

    w = arm.wp
    nodes = {i: arm.payload["shells"][i]["nodes"] for i in arm.thickness}
    tags = w.place(ops, nodes, arm.thickness)
    assert len(tags) == len(ops.plates) == 3200
    assert ops.nd[w.MATERIAL][0] == "J2Plasticity" and ops.nd[w.MATERIAL][3:5] == [345e3,345e3]
    assert ops.nd[w.FIBRE] == ["PlateFiber", w.MATERIAL]
    walls = {q["pier"]: q for q in arm.schedule["walls"]}
    topology = arm.wm.node_derived_pier_layout(arm.payload,arm.pin["model"])
    for pier in topology["piers"]:
        q = walls[pier["id"]]
        assert q["vertical_steel_mm2"] > 0
        for i in pier["source_shell_indices"]:
            xyz, plate = ops.plates[tags[i]]
            assert xyz == tuple(nodes[i]) and plate == (3, w.FIBRE, arm.thickness[i])
            net, flags = w.nonlinear_concrete(.6, arm.thickness[i])
            assert math.isclose(net*1000, q["net_mm"]) and flags[0] == "-ThickMod"
            web, end = installed["walls"][i]
            for t, rho in [(web, q["web_ratio"]), (end, q["end_ratio"] if q["end_bars"] else q["web_ratio"])]:
                rec = ops.nd[t]
                assert rec[0] == "FSAM"
                assert math.isclose(rec[5]*net, q["horizontal_ratio"]*.6, rel_tol=1e-5)
                assert math.isclose(rec[6]*net, rho*.6, rel_tol=1e-5)


def run(root, study, layout, destination):
    assert not destination.exists()
    arm = a._arm(root, study, layout)
    assert arm.pin["header"], "No 96-mode CQC receipt. Frame geometry only."
    raw = a.verify_header(arm)
    destination.mkdir()
    source = destination/"Reinforcement_Design.json"
    strength = destination/"Coupling_Beam_Strength.json"
    a.save(source, arm.schedule)
    a.save(destination/"Wall_Boundary_Zones.json", arm.boundary)
    originals = (arm.dr.DesignedModel.frames, arm.lh.lintel_beam_hinge_plan, arm.rd.latest_design,
                 arm.rd.FY, arm.wm.node_derived_manifest)
    os.environ.update(OPENSEES_REINFORCEMENT_DESIGN=str(source), OPENSEES_CONFINE_ALL_WALL_ENDS="1",
                      OPENSEES_LINTEL_HINGE_STIFFNESS="20", OPENSEES_LINTEL_HINGE_PINCHING="TESTED",
                      OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED")
    with a.bindings(arm, source) as ctx:
        a.save(strength,ctx.strength)
        inputs = a.SimpleNamespace(root=arm.case, model_sha256=arm.pin["model"],config_sha256=arm.pin["config"])
        assert ctx.runner.coupling_demand(inputs,"ULS") == arm.header
        assert arm.rd.latest_design(arm.case,arm.pin["model"]) == source
        assert arm.wm.node_derived_manifest(arm.payload,arm.pin["model"]) == arm.boundary
        ops=Trace()
        installed=arm.dr.install(ops,arm.payload,destination,arm.pin["model"],torsion=arm.torsion)
        check_frames(arm,ops,installed)
        hinges=arm.lh.lintel_beam_hinge_plan(arm.payload,"TBI",True,model_dir=arm.case,
            limit_state="ULS",support_case="PHYSICAL_32",mass_policy="SOURCE_DISTRIBUTED",demand_path=strength)
        assert len(hinges)==100
        rows=[]
        for r in raw["lintels"]:
            key=str(r["object"])
            h=hinges[key]
            row=arm.diagonal[key]
            assert h["story"]==r["story"] and h["bay"]==r["bay"]
            assert h["fy_mpa"]==550 and h["alpha_deg"]==row["diagonal_angle_deg"]
            assert math.isclose(.87*h["vn_kN"],row["design_strength_kN"])
            rows.append(dict(object=key,opening=row["beam"],story=r["story"],bay=r["bay"],
                             elastic_CQC_kN=r["vu_kN"],angle_deg=h["alpha_deg"],
                             diagonal_count=row["diagonal_bars"][0],bar_mm=row["diagonal_bars"][1],
                             design_strength_kN=row["design_strength_kN"],hinge_nominal_kN=h["vn_kN"],
                             CQC_over_design_strength=r["vu_kN"]/row["design_strength_kN"]))
        with (destination/"HeaderMap.csv").open("x",encoding="utf8",newline="") as fp:
            w=csv.DictWriter(fp,fieldnames=rows[0],lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        for action in [
            lambda: arm.rd.latest_design(arm.case,"0"*64),
            lambda: ctx.runner.coupling_demand(inputs,"SLS"),
            lambda: arm.wm.node_derived_manifest(arm.payload,"0"*64),
            lambda: arm.lh.lintel_beam_hinge_plan(arm.payload,"TBI",True,demand_path=arm.header),
            lambda: arm.dr.DesignedModel(Trace(),arm.schedule,True).frames(arm.payload,{}),
        ]:
            try:
                action()
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid input was accepted")
    assert originals==(arm.dr.DesignedModel.frames,arm.lh.lintel_beam_hinge_plan,arm.rd.latest_design,
                       arm.rd.FY,arm.wm.node_derived_manifest)
    ledger=a.read(destination/arm.dr.REPORT)
    assert ledger["frame_elements"]==3750 and ledger["wall_shells_with_steel_plate"]==3200
    assert ledger["frame_cores_confined"]=={"BEAM":True,"COLUMN":True}
    assert ledger["steel_law"]==arm.schedule["witness_rebar_law"]
    assert ledger["pier_ends_confined_beyond_the_design"]==132
    assert not any(k.startswith("openseespy")for k in sys.modules)
    receipt=dict(study=study,layout=layout,scope=a.SCOPE,verified_commands=True,solver_run=False,
                 model_sha256=arm.pin["model"],config_sha256=arm.pin["config"],header_sha256=arm.pin["header"],
                 mechanical_frame_sha256=a.FRAME_HASH,sections=len(ops.sections),beams=3300,columns=450,
                 pier_shells=3200,piers=225,headers=100,compatibility_torsion_objects=len(arm.torsion),
                 diagonal_groups=len(set(r["angle_deg"]for r in rows)),boundary_panels=len(arm.boundary["panels"]),
                 max_elastic_CQC_over_design_strength=max(r["CQC_over_design_strength"]for r in rows),
                 sha256={f.name:a.sha(f)for f in sorted(destination.iterdir())if f.is_file()})
    a.save(destination/"Verified.json",receipt)
    print(study,layout,receipt["sections"],"frame sections, 3200 wall/plate declarations, 100 hinges. Maximum elastic CQC/strength",receipt["max_elastic_CQC_over_design_strength"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study",choices=a.STUDIES)
    parser.add_argument("layout")
    parser.add_argument("destination",type=Path)
    parser.add_argument("--outputs",type=Path,default=a.HERE.parents[1])
    options=parser.parse_args()
    run(options.outputs,options.study,options.layout,options.destination.resolve())
