"""Native OpenSeesPy checks of the FVD and BRB constitutive laws used by the thesis wrappers.

Scope (SOURCE_CHECKED / NUMERICALLY_CONVERGED only; never ETABS_OPENSEES_MATCHED,
EXPERIMENT_VALIDATED or CODE_ACCEPTED):

* FVD: with the wrapper ``define_fvd_material`` + ``add_fvd_link`` and a constant
  force P on a lumped mass, the terminal velocity must satisfy P = Cd * v**alpha
  (Maxwell spring saturated). Units kN, m, s. [REF OpenSees ViscousDamper
  material; Akcelyan & Lignos formulation]
* ``convert_fvd_cd_mm_to_m``: Cd_m = Cd_mm * 1000**alpha is checked by evaluating
  the same physical force in both unit systems.
* BRB: ``define_brb_core_material`` + ``add_brb_corot_truss`` must give a first
  yield force Fy*A at strain Fy/E0 and a post-yield tangent b*E0 (Steel02).

The device parameters below are illustrative test values, not a project device,
datasheet or calibration. The tests are skipped when openseespy is unavailable.
"""
import math
import unittest

try:
    import openseespy.opensees as ops
except Exception:  # pragma: no cover - environment without a native binary
    ops = None

from components.sections.devices import (
    add_brb_corot_truss, add_fvd_link, convert_fvd_cd_mm_to_m,
    define_brb_core_material, define_fvd_material,
)


def _terminal_velocity(K, Cd, alpha, P, *, T=4.0, dt=5e-4, mass=1.0):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0)
    ops.node(2, 1, 0, 0)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.fix(2, 0, 1, 1, 1, 1, 1)
    ops.mass(2, mass, 1, 1, 1, 1, 1)
    define_fvd_material(ops, material_tag=1, K=K, Cd=Cd, alpha=alpha)
    add_fvd_link(ops, element_tag=1, i_node=1, j_node=2, material_tag=1)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, P, 0, 0, 0, 0, 0)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-12, 100)
    ops.algorithm("Newton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")
    for _ in range(int(T / dt)):
        if ops.analyze(1, dt) != 0:
            raise RuntimeError("native FVD analysis failed")
    return ops.nodeVel(2, 1), ops.eleResponse(1, "basicForce")[0]


def _brb_axial(Fy, E0, b, area, strains):
    """Impose axial strains (quasi-static) on a 1 m BRB and return forces."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 3)
    ops.node(1, 0, 0, 0)
    ops.node(2, 1, 0, 0)
    ops.fix(1, 1, 1, 1)
    ops.fix(2, 0, 1, 1)
    define_brb_core_material(ops, material_tag=1, Fy=Fy, E0=E0, b=b, R0=20.0,
                             cR1=0.925, cR2=0.15, a1=0.0, a2=1.0, a3=0.0, a4=1.0)
    add_brb_corot_truss(ops, element_tag=1, i_node=1, j_node=2,
                        core_area=area, material_tag=1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1.0, 0, 0)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-10, 50)
    ops.algorithm("Newton")
    forces = []
    reached = 0.0
    for target in strains:
        # 1 m long element: displacement (m) equals axial strain.
        ops.integrator("DisplacementControl", 2, 1, (target - reached) / 100.0)
        ops.analysis("Static")
        if ops.analyze(100) != 0:
            raise RuntimeError("native BRB analysis failed")
        reached = ops.nodeDisp(2, 1)
        forces.append(ops.eleResponse(1, "axialForce")[0])
    return forces


@unittest.skipIf(ops is None, "native OpenSeesPy not available")
class NativeDeviceLawTests(unittest.TestCase):
    def test_fvd_terminal_velocity_follows_cd_v_alpha(self):
        cases = [(1e5, 50.0, 0.4, 20.0), (1e5, 50.0, 1.0, 20.0),
                 (1e5, 200.0, 0.3, 80.0), (1e5, 30.0, 0.2, 25.0)]
        for K, Cd, alpha, P in cases:
            with self.subTest(alpha=alpha, Cd=Cd):
                velocity, force = _terminal_velocity(K, Cd, alpha, P)
                expected = (P / Cd) ** (1.0 / alpha)
                self.assertAlmostEqual(velocity / expected, 1.0, delta=1e-4)
                self.assertAlmostEqual(force / P, 1.0, delta=1e-6)

    def test_cd_unit_conversion_gives_same_physical_force(self):
        alpha = 0.35
        cd_mm = 0.8          # kN*(s/mm)^alpha
        cd_m = convert_fvd_cd_mm_to_m(cd_mm, alpha)
        v_m = 0.12           # m/s
        force_m = cd_m * v_m ** alpha
        force_mm = cd_mm * (1000.0 * v_m) ** alpha
        self.assertAlmostEqual(force_m / force_mm, 1.0, delta=1e-12)
        self.assertAlmostEqual(cd_m, cd_mm * 1000.0 ** alpha, delta=1e-12)

    def test_brb_steel02_yield_force_and_hardening_slope(self):
        Fy, E0, b, area = 350000.0, 2.0e8, 0.01, 0.003   # kN/m2, kN/m2, -, m2
        ey = Fy / E0
        # Elastic point, then two points well past yield (Steel02 transition is smooth).
        forces = _brb_axial(Fy, E0, b, area, [0.5 * ey, 6.0 * ey, 10.0 * ey])
        self.assertAlmostEqual(forces[0] / (0.5 * Fy * area), 1.0, delta=1e-6)
        slope = ((forces[2] - forces[1]) / area) / ((10.0 - 6.0) * ey)   # stress per unit strain
        # Post-yield tangent stress slope must equal b*E0 once the transition completes.
        self.assertAlmostEqual(slope / (b * E0), 1.0, delta=0.02)
        self.assertGreater(forces[1], 0.98 * Fy * area)
        self.assertLess(forces[1], 1.12 * Fy * area)


if __name__ == "__main__":
    unittest.main()
