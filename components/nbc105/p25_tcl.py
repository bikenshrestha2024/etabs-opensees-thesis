"""P25 standalone native Tcl counterpart of the audited explicit-beam Python build.
[REF docs/source/components/nbc105/p25_tcl.py.md]
"""

import argparse
import ast
import json
import re
from pathlib import Path

from components.nbc105 import p25
from components.nbc105.p25 import require

LAYOUTS = tuple(f"M{i}" for i in range(7))


def _domain(source, spec):
    """Translate both stiffness profiles. Reject incomplete or duplicate joins."""
    seen_walls, seen_mass = set(), set()
    walls, mass = spec["wall_nodes"], spec["dm"]
    plates = {i + p25.OFFSET for i in walls}
    thickness = spec.get("sensitivity_m", p25.T)
    te, ef = p25.skins(thickness)
    modulus = "2e8" if spec.get("stiffness_factor", 1.0) == 1.0 else "1e8"
    section = f"    section ElasticMembranePlateSection {p25.SECTION} {modulus} 0.3 {thickness} 0.0"
    extra = [
        f"        load {n} 0.0 0.0 {-w} 0.0 0.0 0.0"
        for n, w in spec["delta_kN"].items()
    ]
    lines = [
        "# P25 embedded plate | 25 mm | paired concrete skins | linear research case"
    ]
    if "sensitivity_m" in spec:
        lines[0] = (
            f"# Research sensitivity {1000 * thickness:g} mm, plate E = {modulus} kN/m2"
        )
    profiles = patterns = sections = 0
    for line in source.splitlines():
        if line.startswith("proc _structure_"):
            profiles += 1
        elif line.startswith("    section ElasticMembranePlateSection "):
            cmd, kind, tag, E, nu, t, rho = line.split()
            require(int(tag) != p25.SECTION, "plate section collision")
            if tag == "500000":
                require((nu, t, rho) == ("0.2", "0.6", "0.0"), "unexpected R90 wall")
                sections += 1
                lines.append(f"    {cmd} {kind} {tag} {float(E) * ef} 0.2 {te} 0.0")
                line = section
        elif line.startswith("    element "):
            _, kind, tag, *args = line.split()
            tag = int(tag)
            require(tag not in plates, "plate element collision")
            # 200 temporary wall faces are removed and re-issued with split
            # edges. Match the four final, ordered nodes as well as the ID.
            if (
                kind == "ShellMITC4"
                and args[-1] == "500000"
                and tag in walls
                and list(map(int, args[:-1])) == walls[tag]
            ):
                require((profiles, tag) not in seen_walls, "duplicate plate")
                seen_walls.add((profiles, tag))
                lines.append(line)
                line = f"    element ShellMITC4 {tag + p25.OFFSET} {' '.join(args[:-1])} {p25.SECTION}"
        elif line.startswith("    mass "):
            _, tag, *dofs = line.split()
            node = int(tag)
            if node in mass:
                require(
                    (profiles, node) not in seen_mass and len(dofs) == 6, "invalid mass"
                )
                seen_mass.add((profiles, node))
                h, v = mass[node]
                dofs[:3] = [str(float(a) + b) for a, b in zip(dofs[:3], (h, h, v))]
                line = f"    mass {node} {' '.join(dofs)}"
        elif line == "    pattern Plain 700005 700005 {":
            require(
                lines[-1].startswith("    timeSeries Linear 700005")
                or lines[-1].strip() == "# Self Weight",
                "wrong self weight series",
            )
            patterns += 1
            lines.append(line)
            lines.extend(extra)
            continue
        elif line.startswith(("set fullWeight ", "set preloadWeight ", "set weights ")):
            _, key, values = line.split(maxsplit=2)
            base = map(float, values.strip("{}").split())
            # Retain full vertical D also at the base. Only the horizontal
            # seismic ledger excludes constrained base masses.
            delta = (
                spec["story_added_kN"] if key == "weights" else [spec["full_added_kN"]]
            )
            line = (
                "set "
                + key
                + " {"
                + " ".join(str(a + b) for a, b in zip(base, delta, strict=True))
                + "}"
            )
        lines.append(line)
    require(
        profiles == patterns == sections == 2,
        "incomplete stiffness or gravity profiles",
    )
    require(seen_walls == {(p, n) for p in (1, 2) for n in walls}, "missing final wall")
    require(seen_mass == {(p, n) for p in (1, 2) for n in mass}, "missing mass node")
    return "\n".join(lines) + "\n"


def _values(source, key):
    rows = re.findall(r"^set " + key + r" \{([^{}]+)\}$", source, re.MULTILINE)
    require(len(rows) == 1, f"missing or repeated {key}")
    return list(map(float, rows[0].split()))


def _paired(py, script, spec):
    """Read data only. Neither generated script is executed by the exporter."""
    for key, value in (("P25_MASS", spec["dm"]), ("P25_WEIGHT", spec["delta_kN"])):
        rows = re.findall("^" + key + r"=(.+)$", py, re.MULTILINE)
        require(
            len(rows) == 1 and ast.literal_eval(rows[0]) == value,
            key + " differs from Python",
        )
    # The Python preload is summed from the loads at runtime. In Tcl it
    # must agree with the separate explicit equilibrium check target.
    data = ast.literal_eval(py.split("\nINPUT = ", 1)[1].split("\n#", 1)[0].strip())
    for key, expected in (
        ("fullWeight", [data["fullWeight"] + spec["full_added_kN"]]),
        ("preloadWeight", [data["preloadWeight"] + spec["full_added_kN"]]),
        ("liveWeight", [data["liveWeight"]]),
        ("areas", data["aw"]),
        (
            "weights",
            [
                a + b
                for a, b in zip(data["weights"], spec["story_added_kN"], strict=True)
            ],
        ),
    ):
        require(_values(script, key) == expected, "Python / Tcl mismatch " + key)


# Binary doubles are in the same native order as portable_linear.tcl.
# Every static sample has an explicit tag/width index, including reactions
# recorded elsewhere by the portable runner. Modal displacements need their
# own multiplier, independent of the base shear scale used for forces.
_RECORDERS = r"""
proc p25Nodes {nodes sign} {
    set u {}
    foreach n $nodes {
        set row [nodeDisp $n]
        if {[llength $row]!=6} {error "Expected 6 DOF at $n"}
        foreach x $row {lappend u [expr {$sign*$x}]}
    }
    return $u
}
proc p25Capture {path} {
    set nodes [lsort -integer [getNodeTags]]
    set index [open ${path}_nodes.csv w]
    puts $index "node"
    puts $index [join $nodes \n]
    close $index
    set index [open ${path}_elements.csv w]
    puts $index "element,components"
    set data [open ${path}_domain.bin wb]
    puts -nonewline $data [binary format d* [p25Nodes $nodes 1.]]
    foreach tag [lsort -integer [getEleTags]] {
        set force [eleForce $tag]
        if {![llength $force]} {error "Missing force at $tag"}
        puts $index "$tag,[llength $force]"
        puts -nonewline $data [binary format d* $force]
    }
    close $index
    close $data
}
"""


def _recorders(script):
    """Inject only at unambiguous points of the verified native runtime."""

    def replace(old, new):
        nonlocal script
        require(script.count(old) == 1, "Tcl runtime differs at " + old)
        script = script.replace(old, new)

    def after(old, new):
        replace(old, old + "\n" + new)

    replace("proc cd95 ", _RECORDERS + "\nproc cd95 ")
    after(
        "save95 $out/${name}_supports.csv $::lastReactions",
        "        p25Capture $out/$name",
    )
    after(
        "save95 $out/ULS_gravity_supports.csv $::lastReactions",
        "        p25Capture $out/ULS_gravity",
    )
    replace(
        "save95 $out/gravity_supports.csv [gravity95 gravity]",
        "save95 $out/gravity_supports.csv [gravity95 gravity]; p25Capture $out/gravity",
    )
    after(
        "    set gravity [gravity95 $state]",
        r"""    p25Capture $out/${state}_preload
    set allNodes [lsort -integer [getNodeTags]]
    set horizontal 0.
    foreach n $allNodes {set horizontal [expr {$horizontal+9.81*[nodeMass $n 1]}]}
    if {abs($horizontal-[sum95 $::weights])>.01} {error "P25 seismic weight mismatch"}
    set nodeBin [open $out/${state}_nodal_modes.bin wb]""",
    )
    after(
        "puts -nonewline $bin [binary format d* $forces]",
        "        puts -nonewline $nodeBin [binary format d* [p25Nodes $allNodes $sign]]",
    )
    after("    close $bin", "    close $nodeBin")
    after(
        "end95 $out $state [llength $base]",
        r"""    foreach key [array names scales] {set scales($key) $amp}
    end95 $out $state [expr {6*[llength $allNodes]}] nodal displacements""",
    )
    replace(
        "proc end95 {out state count}",
        "proc end95 {out state count {field global} {target scaled_elements}}",
    )
    replace(
        "open $out/${state}_${key}_scaled_elements.bin wb",
        "open $out/${state}_${key}_$target.bin wb",
    )
    replace(
        "open $out/${state}_global_modes.bin rb",
        "open $out/${state}_${field}_modes.bin rb",
    )
    return script


def generate(case, out, *, check=False):
    """Build beside p25.generate's outputs. An existing Tcl file is never overwritten. [REF docs/source/components/nbc105/p25_tcl.py.md]"""
    name = case.root.name
    folder = Path(out) / name
    target = folder / f"{name}.tcl"
    template = p25.verified_script(case)
    require(template, "verified explicit-beam scripts required")
    saved = json.loads((folder / "Plate.json").read_text(encoding="utf8"))
    spec = (
        p25.plan(case, template)
        if "sensitivity_m" not in saved
        else p25.plan(
            case,
            template,
            thickness=saved.get("sensitivity_m", p25.T),
            participation=saved.get("stiffness_factor", 1.0),
        )
    )
    if "boundary_trial" in saved:
        from components.nbc105.p25_boundary_run import apply

        spec = apply(case, spec)
    require(
        saved == json.loads(json.dumps(spec)), "P25 plan changed since Python export"
    )
    source = template.with_suffix(".tcl").read_text(encoding="utf-8-sig")
    script = _recorders(_domain(source, spec))
    if "boundary_trial" in spec:
        script = "# " + spec["boundary_trial"] + "\n" + script
    _paired((folder / f"{name}.py").read_text(encoding="utf-8-sig"), script, spec)
    if check:
        require(target.read_text(encoding="utf8") == script, "stale " + str(target))
    else:
        with target.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(script)
    return target


def main(argv=None):
    """Command line of the Tcl export. [REF docs/source/components/nbc105/p25_tcl.py.md]"""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="original R90 M0–M6 parent")
    cli.add_argument(
        "out", type=Path, help="P25 run containing Plate.json and Python per layout"
    )
    cli.add_argument("layouts", nargs="*", metavar="M0..M6")
    cli.add_argument(
        "--check", action="store_true", help="recreate in memory and compare only"
    )
    args = cli.parse_args(argv)
    layouts = args.layouts or LAYOUTS
    require(
        set(layouts) <= set(LAYOUTS) and len(layouts) == len(set(layouts)),
        "choose unique M0 to M6 layouts",
    )
    for name in layouts:
        case = p25.load_case(args.root.resolve() / name)
        print(generate(case, args.out, check=args.check), flush=True)


if __name__ == "__main__":
    main()
