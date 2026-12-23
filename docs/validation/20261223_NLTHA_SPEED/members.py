"""Cycle one designed column or one designed 6 m beam with other integration points, element lengths and fibres.

The beam bends vertically, about the axis that its top and bottom bars resist.
Run from the repository root, with the core fibres per side and the cover layers of a column, or the core fibres
across the width x over the depth x side-cover layers of a beam:
    python docs/validation/20261223_NLTHA_SPEED/members.py COLUMN 5 1 Reinforcement_Design.json 16 2
    python docs/validation/20261223_NLTHA_SPEED/members.py BEAM 5 4 Reinforcement_Design.json 2x24x1 2
"""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import openseespy.opensees as ops
from components.sections.definitions import RC_SECTION_CONFIG
from components.nbc105.reinforcement_design import HOOP_ALLOWANCE
from components.nonlinear_time_history import designed_reinforcement
from components.nonlinear_time_history.designed_reinforcement import DesignedModel as Build, beam_bars, column_bars
kind, points, parts, design = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
if len(sys.argv) > 5:
    designed_reinforcement.COVER_LAYERS = int(sys.argv[6])
    if kind == "BEAM":
        designed_reinforcement.BEAM_FIBRES = tuple(int(v) for v in sys.argv[5].split("x"))
    else:
        for card in RC_SECTION_CONFIG.values():
            card.update(core_fibers=int(sys.argv[5]))
ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
b, cover = Build(ops, design), design["cover_mm"]
if kind == "COLUMN":
    row = max(design["columns"], key=lambda r: r["N_kN"]); h, s, L, N = row["hoops"], row["size_mm"], 3.8, .5 * row["N_kN"]
    sec = b.section("COLUMN", s, s, row["fck_MPa"], column_bars(s, row["bars_per_side"], row["bar_mm"], cover["COLUMN"] + HOOP_ALLOWANCE), cover["COLUMN"], h["hoop_mm"], h["spacing_mm"], row["bar_mm"], h["legs"], h["legs"])
else:
    row = max(design["beams"], key=lambda r: r["bending_use"]); h, L, N = row["hoops"], 6.0, 0.
    sec = b.section("BEAM", row["width_mm"], row["depth_mm"], row["fck_MPa"], beam_bars(row["width_mm"], row["depth_mm"], row["top"], row["bottom"], row["side"], cover["BEAM"] + HOOP_ALLOWANCE), cover["BEAM"], h["hoop_mm"], h["spacing_mm"], min(row["top"][1], row["bottom"][1]), h["legs"], 2 + row["side"][0])
for i in range(parts + 1): ops.node(i + 1, L * i / parts, 0., 0.)
# Push along local y for the column and along local z, the depth, for the beam. Each bends in one plane.
push = 2 if kind == "COLUMN" else 3
turn = 8 - push
ops.fix(1, 1, 1, 1, 1, 1, 1); ops.fix(parts + 1, *(int(d not in (1, push)) for d in range(1, 7)))
for i in range(2, parts + 1): ops.fix(i, *(int(d not in (1, push, turn)) for d in range(1, 7)))
ops.geomTransf("PDelta", 1, 0., 0., 1.); ops.beamIntegration("Lobatto", 1, sec, points)
for i in range(1, parts + 1): ops.element("forceBeamColumn", i, i, i + 1, 1, 1, "-iter", 30, 1e-10)
top = parts + 1
ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1); ops.load(top, -N, 0., 0., 0., 0., 0.)
ops.constraints("Plain"); ops.numberer("RCM"); ops.system("UmfPack"); ops.test("NormDispIncr", 1e-9, 60); ops.algorithm("Newton")
ops.integrator("LoadControl", .1); ops.analysis("Static", "-noWarnings"); assert ops.analyze(10) == 0
ops.loadConst("-time", 0.); ops.timeSeries("Linear", 2); ops.pattern("Plain", 2, 2); ops.load(top, *(float(d == push) for d in range(1, 7)))
now, out, step, t0, done = 0., [], 1e-4, time.perf_counter(), True
for drift in (.0025, .005, .01, .02):
    for target in (drift, -drift, 0.):
        sign = 1 if target > now else -1
        ops.integrator("DisplacementControl", top, push, sign * step * L)
        for _ in range(round(abs(target - now) / step)):
            if ops.analyze(1):
                ops.algorithm("KrylovNewton"); bad = ops.analyze(1); ops.algorithm("Newton")
                if bad: done = False; break
            now += sign * step; out.append((now, ops.getTime()))
        if not done: break
        now = target
    if not done: break
peak = {d: max((abs(v) for x, v in out if abs(abs(x) - d) < 1.5 * step), default=0.) for d in (.0025, .005, .01, .02)}
energy = sum((out[i][0] - out[i-1][0]) * L * (out[i][1] + out[i-1][1]) / 2 for i in range(1, len(out)))
print(json.dumps(dict(member=kind, points=points, parts=parts, fibres=" ".join(sys.argv[5:7]), finished=done, reached=round(now, 4), seconds=round(time.perf_counter() - t0, 1), **{f"V_{100*k:g}%": round(v, 1) for k, v in peak.items()}, energy_kNm=round(energy, 1))))
