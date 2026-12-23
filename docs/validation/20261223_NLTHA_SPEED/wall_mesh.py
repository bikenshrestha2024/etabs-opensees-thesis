"""Cycle one 2 m wall pier over three storeys with coarser and finer meshes. Run from the repository root:

python docs/validation/20261223_NLTHA_SPEED/wall_mesh.py building
"""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import openseespy.opensees as ops  # noqa: E402
from components.nonlinear_time_history.material_source_sets import peer_single_source  # noqa: E402
from components.nonlinear_time_history.wall_boundary_mapping import peer_boundary_materials  # noqa: E402
from components.nonlinear_time_history.runner_and_gui import KRYLOV_METHODS  # noqa: E402
from components.validation.parameter_studies import CM, MPF  # noqa: E402

STOREYS, HEIGHT, THICK, AXIAL = 3, 3.8, 0.6, 4000.0          # axial stress in kPa
END, WEB = 0.4, 1.2                                          # confined end zone and one web panel, m
BUILDING = [1.5, 2.3]                                        # wall rows per storey in the M0-M6 models
MESHES = dict(coarse=([3.8], 1), building=(BUILDING, 1), half_height=([.75, .75, 1.15, 1.15], 1),
              quarter_height=([.375] * 4 + [.575] * 4, 1), half_width=(BUILDING, 2), half_both=([.75, .75, 1.15, 1.15], 2))
name, edge = sys.argv[1], peer_boundary_materials()
STRIPS = int(sys.argv[2]) if len(sys.argv) > 2 else 5         # vertical strips in each panel
rows, split = MESHES[name]
source = peer_single_source()
patch = json.loads(Path("Material_Catalog/PEER_Web_ESFI_Patch.json").read_text(encoding="utf-8-sig"))["parameters"]
scale = lambda values, keys, big: [values[k] * (1000 if k in big else 1) for k in keys]
ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
law = source["fsam"]
for base, steel, concrete, rx, ry in ((10, source["wall_steel"], source["wall_concrete"], patch["rho_x"], patch["rho_y"]),
                                      (20, edge["steel_vertical"], edge["concrete"], edge["rho_x"], edge["rho_y"])):
    ops.uniaxialMaterial("SteelMPF", base + 1, *scale(steel, MPF, ("fyp", "fyn", "E0")))
    ops.uniaxialMaterial("ConcreteCM", base + 2, *scale(concrete, CM, ("fpcc", "Ec", "ft")))
    ops.nDMaterial("FSAM", base + 3, 0.0, base + 1, base + 1, base + 2, rx, ry, law["nu"], law["alpha"])
panels = [(END / split, 23)] * split + [(WEB / split, 13)] * (2 * split) + [(END / split, 23)] * split
xs = [0.0]
for w, _ in panels: xs.append(xs[-1] + w)
length, zs = xs[-1], [0.0]
for _ in range(STOREYS):
    for h in rows: zs.append(zs[-1] + h)
tag = lambda i, k: 1 + i + k * len(xs)
for k, z in enumerate(zs):
    for i, x in enumerate(xs):
        ops.node(tag(i, k), x, 0.0, z); ops.fix(tag(i, k), *([1] * 6 if k == 0 else [0, 1, 0, 1, 0, 1]))
n = 0
for k in range(len(zs) - 1):
    for i, (w, m) in enumerate(panels):
        n += 1
        ops.element("E_SFI_MVLEM_3D", n, tag(i, k), tag(i + 1, k), tag(i + 1, k + 1), tag(i, k + 1), STRIPS, "-thick", *[THICK] * STRIPS,
                    "-width", *[w / STRIPS] * STRIPS, "-mat", *[m] * STRIPS, "-Density", 0.0)
levels = [k for k, z in enumerate(zs) if k and abs(z / HEIGHT - round(z / HEIGHT)) < 1e-9]
for k in levels:                                              # each floor moves as one in X
    for i in range(1, len(xs)): ops.equalDOF(tag(0, k), tag(i, k), 1)
top = levels[-1]
ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
for i, (w, _) in enumerate(panels):
    for j in (i, i + 1): ops.load(tag(j, top), 0, 0, -AXIAL * THICK * w / 2, 0, 0, 0)
ops.constraints("Transformation"); ops.numberer("RCM"); ops.system("UmfPack"); ops.test("NormDispIncr", 1e-7, 60)
ops.algorithm("KrylovNewton"); ops.integrator("LoadControl", 0.1); ops.analysis("Static", "-noWarnings")
assert ops.analyze(10) == 0
ops.loadConst("-time", 0.0); ops.timeSeries("Linear", 2); ops.pattern("Plain", 2, 2)
for j, k in enumerate(levels, 1): ops.load(tag(0, k), float(j), 0, 0, 0, 0, 0)
unit, H = sum(range(1, STOREYS + 1)), STOREYS * HEIGHT
now, done, out, t0, step = 0.0, True, [], time.perf_counter(), 1e-4
for drift in (0.0025, 0.005, 0.01):
    for target in (drift, -drift, 0.0):
        sign = 1 if target > now else -1
        for _ in range(round(abs(target - now) / step)):
            for factor in (1, 4, 16):
                ops.integrator("DisplacementControl", tag(0, top), 1, sign * step * H / factor); ok = True
                for _s in range(factor):
                    for algorithm, limit in KRYLOV_METHODS.values():
                        ops.test("NormDispIncr", 1e-7, limit); ops.algorithm(*algorithm)
                        if ops.analyze(1) == 0: break
                    else: ok = False; break
                if ok or _s: break
            if not ok: done = False; break
            now += sign * step; out.append((now, ops.getTime() * unit))
        if not done: break
        now = target
    if not done: break
peak = {d: max((abs(v) for x, v in out if abs(abs(x) - d) < 1.5 * step), default=float("nan")) for d in (0.0025, 0.005, 0.01)}
energy = sum((out[i][0] - out[i - 1][0]) * H * (out[i][1] + out[i - 1][1]) / 2 for i in range(1, len(out)))
print(json.dumps(dict(mesh=name, strips=STRIPS, elements=n, finished=done, reached=round(now, 4), seconds=round(time.perf_counter() - t0, 1),
                      shear_025=peak[0.0025], shear_05=peak[0.005], shear_1=peak[0.01], energy_kNm=energy)))
