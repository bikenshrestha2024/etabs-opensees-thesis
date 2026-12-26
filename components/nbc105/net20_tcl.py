"""Create standalone native Tcl models from the checked NET20 Python domains.
[REF docs/validation/NET20_TCL.md]
"""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

from components.model.linear_domain import _write_tcl
from components.nbc105 import net20_frames as frames
from components.nbc105.p25_boundary_run import native_exe
from components.nbc105.p28_linear import NAMES, require, save, sha256_file


class _Capture:
    """Capture constructor calls only. No analysis API is exposed."""
    def __init__(self):
        self.lines = []
        self.tags = set()
        self.nodes = {}
        self.masses = {}
        self.loads = []
        self.elements = {}
        self.sections = {}
        self.current_pattern = None

    def __getattr__(self, command):
        require(command in ("wipe", "model", "node", "mass", "fix", "rigidDiaphragm",
                             "geomTransf", "element", "remove", "section", "uniaxialMaterial",
                             "timeSeries", "pattern", "load"), "unexpected operation " + command)

        def capture(*args):
            if command == "node":
                self.nodes[args[0]] = args[1:4]
            elif command == "mass":
                require(args[0] not in self.masses, "repeated mass")
                self.masses[args[0]] = args[1:4]
            elif command == "pattern":
                self.current_pattern = args[1]
            elif command == "load":
                self.loads.append((self.current_pattern, args[0], *args[1:]))
            elif command == "section":
                self.sections[args[1]] = args
            elif command == "element":
                require(args[1] not in self.elements, "repeated element")
                self.elements[args[1]] = args
            elif command == "remove":
                require(args[0] == "element", "unexpected removal")
                del self.elements[args[1]]
            elif command == "geomTransf" and args[0] == "PDelta":
                self.tags.add(args[1])
            self.lines.append("ops." + command + "(" + ", ".join(map(repr, args)) + ")")
        return capture


def _capture(ns, key):
    capture = ns["ops"] = _Capture()
    ns[key]()
    return capture


def _loads(ns, name, expected):
    rec = _capture(ns, name)
    require(math.isclose(-math.fsum(r[4] for r in rec.loads), expected, abs_tol=1e-5),
            "load total differs")
    for node, vector in ns["EXTRA"].items():
        require(rec.loads.count((700005, node, *vector)) == 1, "load delta is not unique")
    return tuple(rec.lines)


def _structure(ns, name, trial, inputs):
    rec = _capture(ns, name)
    require(rec.tags == ns["PDELTA_TAGS"] and set(ns["EXTRA"]) <= set(rec.masses),
            "missing geometric stiffness or mass")
    require(all(math.isclose(m[0], m[1]) and (math.isclose(m[1], m[2])
                or (m[0] == 0 and rec.nodes[n][2] == 0)) for n, m in rec.masses.items()),
            "unexpected directional mass")
    require(math.isclose(9.81 * math.fsum(m[2] for m in rec.masses.values()),
                         inputs["preloadWeight"], abs_tol=.001), "vertical mass ledger")
    mass = math.fsum(m[0] for m in rec.masses.values())
    require(math.isclose(9.81 * mass, sum(inputs["weights"]), abs_tol=.001),
            f"seismic ledger {9.81 * mass} vs {sum(inputs['weights'])}")
    for tag, leg in trial["changes"].items():
        r = rec.elements[int(tag)]
        require(r[0] == "elasticBeamColumn" and list(r[2:4]) == leg["nodes"]
                and r[4] == leg["area"] and r[7] == leg["j"]
                and math.isclose(r[8], leg["iy"]) and math.isclose(r[9], leg["iz"]),
                "wrong CHS identity")
    groups = {key: {r[2:6] for r in rec.elements.values() if r[0] == "ShellMITC4"
                    and r[-1] == key} for key in (500060, 8001280)}
    card = trial["wall_trial"]
    factor = .7 if name == "_structure_sls" else .5
    require(groups[500060] == groups[8001280] and len(groups[500060]) == card["rc_panels"]
            and rec.sections[500060][4] == card["h_equiv_m"]
            and rec.sections[500060][2] == card["E_equiv_kPa"] * factor
            and rec.sections[8001280][4] == .028, "wall plate pairing")
    return tuple(rec.lines), len(rec.nodes), len(rec.elements)


_PROBE = r"""
set argv {}
foreach modelCase {gravity uls sls gravity} linearOnly {1 1 1 0} {
    set weight 0.
    source $target
    foreach pat {700001 700002 700003 700004 700005} {
        foreach {fx fy fz mx my mz} [getNodeLoadData $pat] {set weight [expr {$weight-$fz}]}
    }
    set seismic 0.
    foreach tag [getNodeTags] {
        set seismic [expr {$seismic+9.81*[nodeMass $tag 1]}]
    }
    puts "NET20 $modelCase $linearOnly [llength [getNodeTags]] [llength [getEleTags]] $weight $seismic"
}
exit 0
"""


def _probe(path, nodes, elements, devices, inputs):
    runner = path.with_name("Check.tcl")
    runner.write_text("set target " + path.name + "\n" + _PROBE, encoding="utf8")
    result = subprocess.run([str(native_exe()), str(runner)], cwd=runner.parent,
                            capture_output=True, text=True, errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    lines = [s.split() for s in log.splitlines() if s.startswith("NET20 ")]
    require(result.returncode == 0 and len(lines) == 4, log[-1200:])
    for row, state, linear in zip(lines, ("gravity", "uls", "sls", "gravity"), "1110", strict=True):
        weight = inputs["fullWeight" if state == "gravity" else "preloadWeight"]
        count = elements + (devices if linear == "0" else 0)
        require(row[1:5] == [state, linear, str(nodes), str(count)]
                and math.isclose(float(row[5]), weight, abs_tol=1e-4)
                and math.isclose(float(row[6]), sum(inputs["weights"]), abs_tol=.001),
                "native build differs " + str(row))


def export(root, study, name):
    """Materialize one checked Tcl build without overwriting. [REF docs/validation/NET20_TCL.md]"""
    out = study / "Tcl20"
    out.mkdir(exist_ok=True)
    target = out / (name + ".tcl")
    if target.exists():
        raise FileExistsError(target)
    text, report, sha = frames.domain(root, study, name)
    trial = json.loads((study / "Run" / name / "Trial.json").read_bytes())
    ns = {"__file__": name + ".py", "__name__": "_net20_export"}
    exec(compile(text, name + ".py", "exec"), ns)  # noqa: S102 - pinned by domain()
    inputs, info = report["inputs"], ns["MODEL"]
    require(ns["INPUT"] == inputs and info["model_sha256"] == sha and info["layout"] == name
            and info["section_mm"] == [406.4, 20.0] and len(info["supports"]) == 32, "trial mismatch")
    structures = {}
    counts = set()
    for key in ("_structure_gravity", "_structure_sls"):
        lines, nodes, elements = _structure(ns, key, trial, inputs)
        structures[lines] = key
        counts.add((nodes, elements))
    require(len(counts) == 1, "different domain dimensions")
    structures[_loads(ns, "_loads_gravity", inputs["fullWeight"])] = "_loads_gravity"
    structures[_loads(ns, "_loads_uls", inputs["preloadWeight"])] = "_loads_uls"
    builds = {"gravity": ("_structure_gravity", "_loads_gravity"),
              "uls": ("_structure_gravity", "_loads_uls"), "sls": ("_structure_sls", "_loads_uls")}
    devices = _capture(ns, "_dampers") if "_dampers" in ns else _Capture()
    links = len(devices.elements)
    require(len(structures) == 4 and links == len(info["dampers"]), "assembly mismatch")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        candidate = Path(tmp) / target.name
        _write_tcl(candidate, structures, builds, devices.lines, info, inputs)
        _probe(candidate, nodes, elements, links, inputs)
        with target.open("xb") as stream:
            stream.write(candidate.read_bytes())
    ns.clear()
    return dict(layout=name, trial=sha, python=hashlib.sha256(text.encode()).hexdigest(),
                tcl=sha256_file(target), nodes=nodes, linear_elements=elements,
                braces=len(trial["changes"]), dampers=links,
                gravity_kN=inputs["fullWeight"], preload_kN=inputs["preloadWeight"],
                seismic_kN=sum(inputs["weights"]), native="4 builds verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    data = []
    for key in NAMES:
        data.append(export(args.root.resolve(), args.study.resolve(), key))
        print(data[-1], flush=True)
        gc.collect()
    save(args.study / "Tcl20" / "Audit.csv", data)
