"""Write a building run as one plain OpenSeesPy script that needs no other file of this project.

[REF docs/source/components/model/direct_script.py.md]

The commands are recorded while the run sends them to OpenSees, so nodes, mesh, elements, sections, supports,
dampers and loads are the ones that were analysed. Every number is written with all its digits.
"""
from __future__ import annotations

from collections import Counter
import functools
import numbers
from pathlib import Path
import sys

NAME = "Direct_OpenSeesPy_Model.py"
DOCUMENTATION = "https://openseespydoc.readthedocs.io/en/latest/"
# Commands that change the model or its state. Commands that only read results are left out.
COMMANDS = (
    "wipe", "wipeAnalysis", "model", "node", "fix", "mass", "rigidDiaphragm", "rigidLink", "equalDOF", "uniaxialMaterial", "nDMaterial",
    "section", "patch", "layer", "fiber", "beamIntegration", "geomTransf", "element", "block2D", "block3D", "remove", "timeSeries",
    "pattern", "load", "eleLoad", "sp", "groundMotion", "imposedMotion", "region", "rayleigh", "setElementRayleighDampingFactors",
    "constraints", "numberer", "system", "test", "algorithm", "integrator", "analysis", "analyze", "loadConst", "setTime", "reset",
    "setNodeDisp", "setNodeVel", "setNodeAccel", "parameter", "addToParameter", "updateParameter", "setParameter", "domainChange")
TAIL = '''
# ---------------------------------------------------------------------------------------------------------------------
# Earthquake. Run "python THIS_FILE.py 1.5" for the first 1.5 s, or "python THIS_FILE.py 0" for the model and gravity only.
DT, END, TOLERANCE = {dt!r}, {end!r}, {tolerance!r}
METHODS = {methods!r}
LAST_METHODS = {last!r}
FLOORS = {floors!r}
SUPPORTS = {supports!r}


def advance(dt, depth=0):
    """Take one step. A step that does not converge is halved, at most five times."""
    start = ops.getTime()
    for method, iterations in LAST_METHODS if depth == 5 else METHODS:
        ops.test("NormDispIncr", TOLERANCE, iterations, 0)
        ops.algorithm(*method)
        if ops.analyze(1, dt) == 0:
            return
    if depth == 5:
        raise SystemExit(f"No convergence at {{start:.4f}} s")
    advance(dt / 2, depth + 1)
    advance(dt / 2, depth + 1)


seconds = float(sys.argv[1]) if len(sys.argv) > 1 else END
ops.reactions()
print(f"{{len(ops.getNodeTags())}} nodes, {{len(ops.getEleTags())}} elements, "
      f"vertical reaction {{sum(ops.nodeReaction(n, 3) for n in SUPPORTS):.1f}} kN", flush=True)
rest = {{n: [ops.nodeDisp(n, d) for d in (1, 2, 6)] for n in FLOORS.values()}}      # position after gravity
if seconds > 0:
    with open(__file__[:-3] + "_floors.csv", "w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["time_s"] + [f"{{name}} {{d}}" for name in FLOORS for d in ("ux_m", "uy_m", "rz_rad")])
        while ops.getTime() < min(seconds, END) - 1e-10:
            advance(min(DT, END - ops.getTime()))
            out.writerow([ops.getTime()] + [ops.nodeDisp(n, d) - r for n in FLOORS.values() for d, r in zip((1, 2, 6), rest[n])])
            stream.flush()
    print(f"Finished at {{ops.getTime():.3f}} s", flush=True)
'''


def _plain(name, value):
    """A value as Python writes it. Numbers of NumPy become ordinary numbers with the same digits."""
    if value is None or isinstance(value, (str, bool)):
        return repr(value)
    if isinstance(value, numbers.Integral):
        return repr(int(value))
    if isinstance(value, numbers.Real):
        return repr(float(value))
    if isinstance(value, (list, tuple)):
        inside = ", ".join(_plain(name, v) for v in value)
        return f"[{inside}]" if isinstance(value, list) else f"({inside}{',' if len(value) == 1 else ''})"
    raise ValueError(f"The OpenSees command {name} has an argument that a script cannot hold: {type(value).__name__}")


class Script:
    """Record the commands that build and load one model. [REF docs/source/components/model/direct_script.py.md]"""

    def __init__(self, ops):
        self.ops, self.lines, self.counts, self.supports, self.speeds, self.original, self.problems = ops, [], Counter(), [], {}, {}, []

    def add(self, name, arguments):
        """Append one command. ``wipe`` starts again. [REF https://openseespydoc.readthedocs.io/en/latest/src/wipe.html]"""
        if name == "wipe":
            self.lines, self.counts, self.supports, self.speeds, self.problems = [], Counter(), [], {}, []
        if name == "system" and arguments[0] == "PythonSparse":
            # A solver object of this project. UmfPack solves the same equations and comes with OpenSeesPy.
            arguments = ("UmfPack",)
        if name == "fix" and len(arguments) > 3 and arguments[3]:
            self.supports.append(int(arguments[0]))
        if name == "setNodeVel":
            # The damping check moves the nodes and puts them back. Only a speed that stays belongs in the script.
            self.speeds[arguments[:2]] = arguments
            return
        self.lines.append(f"ops.{name}({', '.join(_plain(name, a) for a in arguments)})")
        self.counts[name] += 1

    def start(self):
        """Record from now on. [REF docs/source/components/model/direct_script.py.md]"""
        for name in COMMANDS:
            command = getattr(self.ops, name, None)
            if command is None or name in self.original:
                continue
            self.original[name] = command

            def recorded(*arguments, _name=name, _command=command, **options):
                result = _command(*arguments, **options)
                try:
                    self.add(_name, arguments)
                except ValueError as error:
                    self.problems.append(str(error))
                return result

            setattr(self.ops, name, functools.wraps(command)(recorded) if hasattr(command, "__name__") else recorded)
        return self

    def stop(self):
        """Give OpenSeesPy its own commands back. [REF docs/source/components/model/direct_script.py.md]"""
        for name, command in self.original.items():
            setattr(self.ops, name, command)
        self.original = {}

    def write(self, path, *, title, dt, end, tolerance, methods, floors, last=None):
        """Stop recording and save the script with a simple earthquake loop at its end.

        [REF docs/source/components/model/direct_script.py.md]
        """
        self.stop()
        if self.problems:
            raise ValueError(self.problems[0])
        counts = ", ".join(f"{n:,} {name}" for name, n in self.counts.most_common(8))
        head = (f'"""{title}\n\nPlain OpenSeesPy, units kN, m, s and tonne. It needs only the openseespy package.\n'
                f"Commands: {DOCUMENTATION}\nMost used: {counts}.\n"
                'Research model. It is not an approved design.\n"""\nimport csv\nimport sys\n\nimport openseespy.opensees as ops\n\n')
        path = Path(path)
        speeds = [f"ops.setNodeVel({', '.join(_plain('setNodeVel', a) for a in v)})" for v in self.speeds.values() if v[2]]
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(head)
            stream.writelines(line + "\n" for line in (*self.lines, *speeds))
            stream.write(TAIL.format(dt=float(dt), end=float(end), tolerance=float(tolerance), methods=tuple(methods),
                                     last=tuple(last or methods), floors=dict(floors), supports=self.supports))
        return path


_current = None


def begin():
    """Start a new recording for the run of this process. [REF docs/source/components/model/direct_script.py.md]"""
    global _current
    finish()
    import openseespy.opensees as ops

    _current = Script(ops).start()


def finish(path=None, **settings):
    """End the recording and, with a path, write the script. A file that cannot be written does not stop the run.

    [REF docs/source/components/model/direct_script.py.md]
    """
    global _current
    script, _current = _current, None
    if script is None:
        return None
    script.stop()
    if path is None:
        return None
    try:
        return script.write(path, **settings)
    except (OSError, ValueError) as error:
        print("[DIRECT SCRIPT ERROR]", repr(error), file=sys.stderr, flush=True)
        return None
