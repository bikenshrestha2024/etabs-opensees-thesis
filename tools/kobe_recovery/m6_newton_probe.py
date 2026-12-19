"""Check the native Newton flag by observing corrections on a yielded Steel01 spring."""

import math


def _history(op, *options):
    op.wipe()
    op.model("basic", "-ndm", 1, "-ndf", 1)
    op.node(1, 0.0)
    op.node(2, 0.0)
    op.fix(1, 1)
    op.uniaxialMaterial("Steel01", 1, 10.0, 100.0, 0.2)
    op.element("zeroLength", 1, 1, 2, "-mat", 1, "-dir", 1)
    op.timeSeries("Linear", 1)
    op.pattern("Plain", 1, 1)
    op.load(2, 20.0)
    op.constraints("Plain")
    op.numberer("Plain")
    op.system("BandGeneral")
    op.test("NormDispIncr", 1e-8, 48)
    op.algorithm("Newton", *options)
    op.integrator("LoadControl", 1.0)
    op.analysis("Static")
    for expected in (0.6, 1.6):
        if op.analyze(1) != 0 or not math.isclose(
            op.nodeDisp(2, 1), expected, abs_tol=1e-10
        ):
            raise ValueError("Native spring failed its load-displacement check")
    return list(op.testNorm()[: op.testIter()])


def verify_newton(op):
    """Use only in a fresh solver process, before gravity or model assembly."""
    if op.getNodeTags() or op.getEleTags():
        raise ValueError("Newton probe requires a fresh domain")
    try:
        plain = _history(op)
        # OpenSees 3.8 builds can silently ignore unknown arguments.
        flag = "-initialThenCurrent"
        revised = _history(op, flag)
        if revised == plain:
            flag = "-intialThenCurrent"
            revised = _history(op, flag)
        for observed, expected in [(plain, [1.0, 0.0]), (revised, [0.2, 0.8, 0.0])]:
            if len(observed) != len(expected) or any(
                not math.isclose(a, b, rel_tol=0.0, abs_tol=1e-9)
                for a, b in zip(observed, expected)
            ):
                raise ValueError(f"Unverified Newton tangent sequence: {observed}")
        return {
            "native": op.version(),
            "flag": flag,
            "ordinary": plain,
            "initial_then_current": revised,
        }
    finally:
        op.wipe()


if __name__ == "__main__":
    import openseespy.opensees as op

    print(verify_newton(op))
