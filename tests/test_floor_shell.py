"""The floor element must follow a bending beam between two mesh points. [REF docs/source/tests/test_floor_shell.py.md]"""
import re
from pathlib import Path

import openseespy.opensees as ops
import pytest

from components.model import assembly
from components.shared.shell_actions import FLOOR_SHELL

E, WIDTH, DEPTH, SLAB, PITCH = 33541020., .48, 1., .14, 1.5


def _beam_with_slab(shell, pieces, bending):
    """Load of 1,000 kN in the middle of a fixed 6 m beam with a slab on both sides. Returns the share of the slab and the largest moment jump over the largest moment."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    across, along, size = 8 * pieces, 4 * pieces, PITCH / pieces
    def node(i, j):
        return 1000 * i + j + 1
    for i in range(across + 1):
        for j in range(along + 1):
            ops.node(node(i, j), (i - across // 2) * size, j * size, 0.)
            ops.fix(node(i, j), *([1] * 6 if j in (0, along) or i in (0, across) else [0, 0, 0, 0, 0, 1]))
    ops.geomTransf("Linear", 1, 0., 0., 1.)
    middle, root = across // 2, .25 ** .5                         # the slab section of the model: a quarter of the bending stiffness
    for j in range(along):
        ops.element("elasticBeamColumn", j + 1, node(middle, j), node(middle, j + 1), WIDTH * DEPTH, E, E / 2.4, .01, bending * WIDTH * DEPTH ** 3 / 12, .01, 1)
    ops.section("ElasticMembranePlateSection", 1, E / root, .2, SLAB * root, 0.)
    for i in range(across):
        for j in range(along):
            ops.element(shell, 10000 + across * j + i, node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1), 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(node(middle, along // 2), 0., 0., -1000., 0., 0., 0.)
    for name, *values in (("system", "UmfPack"), ("numberer", "RCM"), ("constraints", "Plain"), ("integrator", "LoadControl", 1.), ("algorithm", "Linear"), ("analysis", "Static")):
        getattr(ops, name)(*values)
    assert ops.analyze(1) == 0
    forces = [ops.eleResponse(j + 1, "localForce") for j in range(along)]
    ops.wipe()
    shear = abs(forces[along // 2 - 1][2]) + abs(forces[along // 2][2])
    jump = max(abs(a[10] + b[4]) for a, b in zip(forces, forces[1:]))
    return 1 - shear / 1000, jump / max(abs(f[k]) for f in forces for k in (4, 10))


@pytest.mark.parametrize("bending", (.35, .05))                   # a cracked beam and a beam that yields
def test_the_beam_keeps_its_load_on_the_mesh_of_the_model(bending):
    exact, _ = _beam_with_slab("ShellMITC4", 8, bending)
    share, jump = _beam_with_slab(FLOOR_SHELL, 1, bending)
    assert abs(share - exact) < .07 and jump < .01
    wrong, broken = _beam_with_slab("ShellMITC4", 1, bending)     # the element used until 26 December 2026
    assert wrong > exact + .3 and broken > .3


def test_every_floor_of_the_model_uses_this_element():
    source = Path(assembly.__file__).read_text(encoding="utf-8")
    assert re.search(r"shell_type = FLOOR_SHELL if e\['category'\] == 'FLOOR' else 'ShellMITC4'", source)


def _inner_beam(cells, shell):
    """Moment and shear at the column of an inner beam: 2 x 2 bays of 6 m, floor load 10.5 kN/m2, stiffness factors of the project."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    count, step, E = 2 * cells, 6. / cells, 33541020.
    node = lambda i, j: 1 + i * (count + 1) + j
    for i in range(count + 1):
        for j in range(count + 1):
            ops.node(node(i, j), step * i, step * j, 3.8)
    ops.geomTransf("Linear", 1, 0., 0., 1.)
    ops.geomTransf("Linear", 2, 1., 0., 0.)
    tag = 0
    for a in range(3):
        for b in range(3):
            tag += 1
            ops.node(90000 + tag, 6. * a, 6. * b, 0.)
            ops.fix(90000 + tag, *[1] * 6)
            ops.element("elasticBeamColumn", tag, 90000 + tag, node(a * cells, b * cells), 1.21, E, E / 2.4, .2, .7 * 1.1 ** 4 / 12, .7 * 1.1 ** 4 / 12, 2)
    first = None
    for a in range(3):
        for k in range(count):
            for ends in ((node(k, a * cells), node(k + 1, a * cells)), (node(a * cells, k), node(a * cells, k + 1))):
                tag += 1
                ops.element("elasticBeamColumn", tag, *ends, .55, E, E / 2.4, .0038, .35 * .55 ** 3 / 12, .35 * .55 / 12, 1)
                if ends == (node(cells, cells), node(cells + 1, cells)):
                    first = tag
    ops.section("ElasticMembranePlateSection", 1, E / .5, .2, .14 * .5, 0.)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    for i in range(count):
        for j in range(count):
            corners = [node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)]
            tag += 1
            ops.element(shell, tag, *corners, 1)
            for n in corners:
                ops.load(n, 0., 0., -10.5 * step ** 2 / 4, 0., 0., 0.)
    ops.constraints("Plain"), ops.numberer("RCM"), ops.system("UmfPack"), ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.), ops.analysis("Static", "-noWarnings")
    assert ops.analyze(1) == 0
    force = ops.eleResponse(first, "localForce")
    ops.wipe()
    return abs(force[4]), abs(force[2])


def test_the_floor_mesh_of_the_model_gives_the_beam_forces_of_a_fine_mesh():
    fine = _inner_beam(16, FLOOR_SHELL)
    now, before = (_inner_beam(4, shell) for shell in (FLOOR_SHELL, "ShellMITC4"))
    assert all(.92 < a / b < 1.05 for a, b in zip(now, fine))
    assert max(a / b for a, b in zip(before, fine)) < .8                    # the element used until 26 December 2026
