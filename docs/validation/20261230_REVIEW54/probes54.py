"""Optional reader for future accepted states. Run directly for in-memory tests only.

[REF docs/source/docs/validation/20261230_REVIEW54/probes54.py.md]
"""
import csv
import io
import math
from dataclasses import dataclass
from numbers import Real


@dataclass(frozen=True)
class Wall:
    member: str
    storey: int
    plate: int
    rc: int
    panels: int


@dataclass(frozen=True)
class Fibre:
    member: str
    storey: int
    family: str
    tag: int
    section: int
    y_m: float
    z_m: float
    material: int


COMPONENTS = ("11", "22", "12", "23", "31", "axial")
HEADER = ("job", "step", "domain_s", "record_s", "member", "storey", "family", "element",
          "partner", "gp", "layer", "panel", "section", "y_m", "z_m", "material", "sign",
          *(prefix + c + suffix for c in COMPONENTS for prefix, suffix in
            (("stress_", "_kN_m2"), ("strain_", "_ratio"))))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x)


def response(ops, tag, args, width):
    key = (tag, *args)
    try:
        values = tuple(ops.eleResponse(*key))
    except Exception as exc:
        raise ValueError(f"Could not read {key}") from exc
    valid = len(values) == width if width else len(values) > 0 and len(values) % 6 == 0
    require(valid and all(map(number, values)), f"Invalid response for {key}, length {len(values)}")
    return values


class PairedProbes:
    """Use one instance per immutable domain, on its owner thread, with a new text stream."""

    def __init__(self, ops, stream, job, record_start_s, *, walls=(), fibres=()):
        self.ops, self.stream, self.job = ops, stream, job
        self.walls, self.fibres = tuple(walls), tuple(fibres)
        self.offset, self.last, self.next_step = record_start_s, -math.inf, 0
        require(isinstance(job, str) and job.strip() and number(record_start_s), "Invalid run identity or time")
        require(bool(self.walls or self.fibres), "No targets")
        require(stream.tell() == 0, "Use a fresh stream")
        taken, metadata = set(), {}
        for target in (*self.walls, *self.fibres):
            require(isinstance(target.member, str) and target.member.strip(), "Missing member")
            if isinstance(target, Wall):
                ids = (target.plate, target.rc, target.panels)
                require(target.plate != target.rc and not taken.intersection(ids[:2]), "Duplicate wall tag")
                taken.update(ids[:2])
            else:
                ids = (target.tag, target.section, target.material)
                require(target.family in ("beam", "column", "brace"), "Unknown fibre family")
                require(number(target.y_m) and number(target.z_m), "Invalid local coordinates")
                info = target.family, target.storey, target.member
                require(metadata.setdefault(target.tag, info) == info, "Conflicting member")
            require(all(type(x) is int and x > 0 for x in (*ids, target.storey)), "Invalid tag, count or index")
        require(taken.isdisjoint(metadata) and len(set(self.fibres)) == len(self.fibres), "Duplicate element/target")
        for wall in self.walls:
            nodes = tuple(ops.eleNodes(wall.plate))
            require(len(nodes) == len(set(nodes)) == 4 and nodes == tuple(ops.eleNodes(wall.rc)),
                    f"Different plate and RC nodes at {wall.member}")

    def _fibre(self, f, inventory):
        # The coordinate selector uses nearest distance. Require a unique actual material point.
        key = f.tag, f.section
        args = ("section", f.section, "fiber", f.y_m, f.z_m, f.material, "stressStrain")
        if self.next_step == 0:
            if key not in inventory:
                values = response(self.ops, f.tag, ("section", f.section, "fiberData2"), None)
                inventory[key] = [values[i:i+6] for i in range(0, len(values), 6)]
            hits = [v for v in inventory[key] if v[3] == f.material and
                    math.hypot(v[0]-f.y_m, v[1]-f.z_m) <= 1.e-10]
            require(len(hits) == 1 and hits[0][2] > 0, f"Missing or ambiguous fibre {f}")
        values = response(self.ops, f.tag, args, 2)
        if self.next_step == 0:
            require(values == hits[0][4:], f"Selected fibre response differs from inventory at {f}")
        return values

    def committed(self, step, time_s, *, return_code):
        """Call immediately after a successful single committed step. No analysis calls are made."""
        require(type(return_code) is int and return_code == 0, "Unsuccessful step")
        require(type(step) is int and step == self.next_step, "Missing or repeated step")
        require(number(time_s) and time_s > self.last and number(self.offset+time_s), "Invalid clock")
        require(self.ops.getTime() == time_s, "Domain clock differs before reading")
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        if step == 0:
            writer.writerow(HEADER)
        prefix = (self.job, step, time_s, self.offset+time_s)
        sign = "tension+,local shear"
        for w in self.walls:
            member = (*prefix, w.member, w.storey)
            for gp in range(1, 5):
                for layer in range(1, 4):
                    args = ("material", gp, "fiber", layer)
                    s, e = [response(self.ops, w.plate, (*args, q), 5) for q in ("stress", "strain")]
                    writer.writerow((*member, "plate", w.plate, w.rc, gp, layer, "", "", "", "", "", sign,
                                     *(v for pair in zip(s, e) for v in pair), "", ""))
            for panel in range(1, w.panels+1):
                s, e = [response(self.ops, w.rc, ("RCPanel", panel, q), 3)
                        for q in ("panel_stress", "panel_strain")]
                writer.writerow((*member, "RC", w.rc, w.plate, "", "", panel, "", "", "", "", sign,
                                 *(v for pair in zip(s, e) for v in pair), *("",)*6))
        inventory = {}
        for f in self.fibres:
            s, e = self._fibre(f, inventory)
            writer.writerow((*prefix, f.member, f.storey, f.family, f.tag, "", "", "", "", f.section,
                             f.y_m, f.z_m, f.material, "tension+", *("",)*10, s, e))
        require(self.ops.getTime() == time_s, "Domain clock changed during reading")
        block = buf.getvalue()
        if self.stream.write(block) != len(block):
            raise OSError("Short CSV write, quarantine this stream")
        self.stream.flush()
        self.last, self.next_step = time_s, step+1


def self_check():
    """Synthetic responses with distinct signs, components and query routing."""
    class Fake:
        now, fault = 0., None

        def getTime(self):
            return self.now

        def eleNodes(self, tag):
            return (1, 2, 3, 4) if self.fault != "nodes" or tag == 11 else (1, 4, 3, 2)

        def eleResponse(self, tag, *args):
            if tag == 11 and args[0::2] in (("material", "fiber", "stress"), ("material", "fiber", "strain")):
                if self.fault == "empty":
                    return []
                if self.fault == "width":
                    return [0.]*6
                return [-args[1], args[3], 3, -4, 5] if args[-1] == "stress" else [.01, -.02, .03, -.04, .05]
            if tag == 12 and args[:1] == ("RCPanel",):
                if self.fault == "drift":
                    self.now += .001
                return [-20, 30, -40] if args[-1] == "panel_stress" else [.02, -.03, .04]
            if tag in (13, 14) and args == ("section", 3, "fiberData2"):
                return [.1, -.2, .003, 6 if self.fault == "tag" else 7, -11, -.1]
            if tag in (13, 14) and args == ("section", 3, "fiber", .1, -.2, 7, "stressStrain"):
                return [-11, math.nan if self.fault == "nan" else -.1]
            raise AssertionError((tag, args))

    def ensure_ok(test):
        if not test:
            raise AssertionError("Synthetic probe check failed")

    for fault in (None, "nodes", "empty", "width", "drift", "tag", "nan", "duplicate", "skip", "failed"):
        fake, stream = Fake(), io.StringIO()
        fake.fault = fault
        try:
            reader = PairedProbes(fake, stream, "fake", 2.125, walls=[Wall("W1", 1, 11, 12, 2)],
                                  fibres=[Fibre("B", 1, "beam", 13, 3, .1, -.2, 7),
                                          Fibre("T", 1, "brace", 14, 3, .1, -.2, 7)])
            reader.committed(0, 0., return_code=0)
            fake.now = .0025
            reader.committed({"duplicate": 0, "skip": 2}.get(fault, 1), fake.now,
                             return_code=-1 if fault == "failed" else 0)
        except ValueError:
            ensure_ok(fault is not None)
            expected = 17 if fault in ("duplicate", "skip", "failed") else 0
            ensure_ok(len(stream.getvalue().splitlines()) == expected)
            continue
        rows = list(csv.DictReader(io.StringIO(stream.getvalue())))
        ensure_ok(fault is None and len(rows) == 32 and all(set(r) == set(HEADER) for r in rows))
        ensure_ok(rows[11]["stress_11_kN_m2"] == "-4" and rows[11]["stress_22_kN_m2"] == "3")
        ensure_ok(rows[12]["strain_12_ratio"] == "0.04" and rows[-1]["stress_axial_kN_m2"] == "-11")
        ensure_ok(float(rows[-1]["record_s"]) == 2.1275)
    print("Synthetic paired probes verified. No solver or files used.")


if __name__ == "__main__":
    self_check()
