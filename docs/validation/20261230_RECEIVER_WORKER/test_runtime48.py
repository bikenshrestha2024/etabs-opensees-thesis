"""Lightweight offline declaration tests. No solver, reservation or synthetic receipt."""
import json
import sys
import unittest

import runtime48 as runtime


class Drawing:
    def __init__(self):
        self.nodes = {}

    def uniaxialMaterial(self, *args):
        pass

    def element(self, kind, tag, i, j, *args):
        self.nodes[tag] = [i, j]

    def eleNodes(self, tag):
        return self.nodes[tag]


def declarations(label):
    path = runtime.HERE.parents[1] / "Study47/Header/Verified" / (label + "Hinges.json")
    specs = json.loads(path.read_bytes())["assignments"]
    commands = runtime._HingeCommands(Drawing())
    commands.uniaxialMaterial("Elastic", 1, 1e10)
    plan, labels = {}, {}
    for tag, (key, spec) in enumerate(specs.items(), 2):
        plan[key] = dict(zip(("left_bottom", "left_top", "right_bottom", "right_top", "mid_bottom", "mid_top"),
                             spec["end_nodes"] + spec["mid_nodes"], strict=True))
        plan[key].update(bay=spec["bay"], story="Story" + str(spec["storey"]), fy_mpa=550,
                         alpha_deg=spec["angle_deg"])
        labels[tag] = dict(source_object=key, category="LINTEL_SHEAR_HINGE", pinching="TESTED",
                           vn_kN=spec["nominal_kN"], vu_kN=spec["design_kN"])
        commands.uniaxialMaterial(spec["material"], tag, *spec["arguments"])
        commands.element("zeroLength", tag, tag * 2, tag * 2 + 1, "-mat", tag, 1, 1, 1, 1, 1,
                         "-dir", 3, 1, 2, 4, 5, 6)
    return commands, plan, labels, specs


class TestBoundary(unittest.TestCase):
    def test_all_hinge_commands(self):
        for label in "AB":
            commands, plan, labels, specs = declarations(label)
            self.assertEqual(set(commands.verify(plan, labels, specs)), set(specs))
            kind, args = commands.materials[2]
            commands.materials[2] = kind, (args[0] + .1, *args[1:])
            with self.assertRaisesRegex(ValueError, "material"):
                commands.verify(plan, labels, specs)

    def test_mismatched_hinge_and_direction(self):
        commands, plan, labels, specs = declarations("A")
        labels[3]["source_object"] = labels[2]["source_object"]
        with self.assertRaisesRegex(ValueError, "mapping"):
            commands.verify(plan, labels, specs)
        with self.assertRaisesRegex(ValueError, "directions"):
            commands.element("zeroLength", 105, 3, 4, "-mat", 2, 1, 1, 1, 1, 1, "-dir", 1, 3, 2, 4, 5, 6)

    def test_inspected_config_only_relocates_local_files(self):
        def setup(folder):
            return dict(requested_frame_cores={"BEAM": True, "COLUMN": True}, recovery_strategy="KRYLOV_ONLY",
                        column_core_model="Concrete04", column_core_confinement="LITERATURE_CONSISTENT",
                        beam_core_confinement="LITERATURE_CONSISTENT", coupling_beam_hinge_pinching="TESTED",
                        coupling_beam_hinge_stiffness_factor=20, gravity_system="UmfPack", nonlinear_walls=True,
                        limit_state="ULS", material_basis="PEER_2015_12_SINGLE_SOURCE",
                        steelmpf_transition="PEER_APPENDIX_EXACT", x_path="record-A", y_path="record-B",
                        output_dir=str(folder / "NONLINEAR_RC"), live_control_folder=str(folder / "Control"),
                        reinforcement_design=str(folder / "Reinforcement_Design.json"),
                        wall_boundary_manifest=str(folder / "Wall_Boundary_Zones.json"))

        first, second = [runtime.HERE / name / "test" for name in ("Inspection", "Runs")]
        a = runtime._configuration(setup(first), first)
        b = runtime._configuration(setup(second), second)
        self.assertEqual(a, b)
        self.assertNotEqual(a, runtime._configuration(dict(setup(second), x_path="record-B"), second))
        with self.assertRaisesRegex(ValueError, "local config"):
            runtime._configuration(setup(first), second)
        with self.assertRaisesRegex(ValueError, "controls"):
            runtime._configuration(dict(setup(second), recovery_strategy="KRYLOV_FIRST"), second)

    def test_local_edges(self):
        panels = {0:(7,8),1:(9,10),2:(11,12)}
        mapped = {1:{"regions":["BOUNDARY","WEB"]},2:{"regions":["WEB","BOUNDARY"]}}
        self.assertEqual(runtime._map_edges(panels,mapped),{0:[7,7],1:[10,9],2:[11,12]})
        with self.assertRaises(ValueError):
            runtime._map_edges(panels,{3:{"regions":["WEB"]}})

    def test_clock(self):
        plan = dict(dt_s=.0025, duration_s=.005, tolerance=1e-7)
        gate = dict(accepted_states=4, min_accepted_step_s=.00125, max_accepted_step_s=.0025)
        diag = dict(accepted_steps=3, last_accepted_time_s=.005, convergence_test="NormDispIncr",
                    accepted_test_tolerance=1e-7, final_relaxed_tolerance=None,
                    minimum_accepted_dt_s=.00125, convergence_tolerance=1e-7)
        runtime._check_clock(gate, diag, plan)
        for key, value in (("accepted_steps", 2), ("accepted_test_tolerance", 1.1e-7),
                           ("minimum_accepted_dt_s", .00025), ("last_accepted_time_s", .004),
                           ("relaxed_tolerance_steps", 1), ("final_relaxed_tolerance", 1e-6)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                runtime._check_clock(gate, {**diag, key:value}, plan)

    def test_no_solver_dependency(self):
        runtime._offline()
        self.assertFalse(any(k.startswith("openseespy") for k in sys.modules))


if __name__ == "__main__":
    unittest.main(verbosity=2)
