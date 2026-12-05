import json
import unittest
from pathlib import Path

from components.validation.parameter_studies import SCHEMAS, card, check


ROOT = Path(__file__).resolve().parents[1]


class MaterialCatalogValidationTests(unittest.TestCase):
    def test_all_supported_material_cards_pass_input_validation(self):
        for model in SCHEMAS:
            with self.subTest(model=model):
                check(card(model))

    def test_active_fvd_card_stiffness_units_and_native_parameters(self):
        from components.validation.material_catalog import commands, parameter_rows
        from components.sections.devices import convert_fvd_cd_mm_to_m
        for name in ("Official_FVD", "M30_Fe500_FVD"):
            with self.subTest(name=name):
                data=json.loads((ROOT/"Material_Catalog"/(name+".json")).read_text(encoding="utf-8-sig"))
                rows={r["parameter"]:r for r in parameter_rows(data)}
                self.assertEqual(rows["K_kN_m"]["unit"], "kN/m")
                self.assertEqual(rows["Cd"]["unit"], "kN*(s/m)^alpha")
                self.assertEqual(rows["alpha"]["unit"], "dimensionless")
                self.assertEqual(data["parameters"]["K_kN_m"], 300000.)
                self.assertAlmostEqual(data["parameters"]["Cd"], convert_fvd_cd_mm_to_m(280.3, .3), places=10)
                self.assertEqual(data["parameters"]["alpha"], .3)
                self.assertFalse(data["project_transfer_approved"])
                self.assertIn("ViscousDamper", commands(data))
                self.assertIn("300000.0", commands(data))

    def test_invalid_material_inputs_are_rejected(self):
        cases = (
            ("Concrete01", "epsU", -0.001),
            ("Concrete02", "unloading_ratio", 1.1),
            ("ConcreteCM", "Ec", 0.0),
            ("Steel02", "R0", 0.0),
            ("SteelMPF", "cR1", 0.0),
            ("FVD", "alpha", 1.1),
            ("BRB", "core_area_m2", 0.0),
            ("SFI_MVLEM_3D", "fibers", 1),
        )
        for model, key, value in cases:
            data = card(model)
            data["parameters"][key] = value
            with self.subTest(model=model, key=key), self.assertRaises(ValueError):
                check(data)

    def test_esfi_patch_uses_documented_transition_and_peer_card_stays_exact(self):
        patch = json.loads(
            (ROOT / "Material_Catalog" / "PEER_Web_ESFI_Patch.json").read_text(
                encoding="utf-8-sig"
            )
        )
        peer = json.loads(
            (ROOT / "Material_Catalog" / "PEER_Web_SteelMPF.json").read_text(
                encoding="utf-8-sig"
            )
        )
        self.assertEqual(patch["wall_steel"]["cR1"], 0.925)
        self.assertEqual(patch["wall_steel"]["cR2"], 0.0015)
        self.assertEqual(peer["parameters"]["cR1"], 18.5)
        self.assertEqual(peer["parameters"]["cR2"], 0.0015)
        self.assertTrue(
            patch["provenance"]["steel_cR1"]["source"].startswith(
                "https://openseespydoc.readthedocs.io/"
            )
        )


    def test_all_indexed_profiles_and_command_exports(self):
        from components.validation.material_catalog import profiles,read_profile,commands,parameter_rows
        entries=profiles()
        self.assertEqual(len({e['id'] for e in entries}),len(entries))
        for entry in entries:
            with self.subTest(profile=entry['id']):
                data=read_profile(entry)
                check(data)
                self.assertFalse(data['project_transfer_approved'])
                self.assertTrue(parameter_rows(data))
                compile(commands(data),'native_materials','exec')

    def test_wall_provenance_uses_effective_values_and_transition_source(self):
        from components.validation.material_catalog import read_profile,profiles,parameter_rows,commands
        data=read_profile(next(e for e in profiles() if e['id']=='PEER_Web_ESFI_Patch'))
        data['parameters']['steel_Fy_MPa']=450.
        rows={(r['group'],r['parameter']):r for r in parameter_rows(data)}
        for key in ('fyp','fyn'):
            row=rows['wall_steel',key]
            self.assertEqual(row['value'],450.)
            self.assertEqual(row['basis'],'VALUE_DIFFERS_FROM_RECORDED_PROVENANCE')
        self.assertIn('OPENSEES-DOCUMENTED TRANSITION',rows['wall_steel','cR1']['basis'])
        self.assertIn('SteelMPF.html',rows['wall_steel','cR1']['source'])
        self.assertEqual(rows['fsam','nu']['value'],data['fsam']['nu'])
        self.assertNotEqual(rows['fsam','nu']['basis'],rows['parameters','nu']['basis'])
        self.assertIn('450000.0',commands(data))
        self.assertNotEqual(data['wall_steel']['fyp'],450.)

    def test_export_validates_before_creation_and_refuses_overwrite(self):
        import tempfile
        from components.validation.material_catalog import export_bundle,profiles,read_profile
        data=read_profile(next(e for e in profiles() if e['id']=='Official_Concrete01'))
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'bundle'
            broken=dict(data,parameters=dict(data['parameters'],fpc_MPa=True))
            with self.assertRaises(ValueError):
                export_bundle(broken,dest)
            self.assertFalse(dest.exists())
            export_bundle(data,dest)
            original=(dest/'Selected_Card.json').read_bytes()
            with self.assertRaises(FileExistsError):
                export_bundle(data,dest)
            self.assertEqual((dest/'Selected_Card.json').read_bytes(),original)
            compile((dest/'Native_Materials_kN_m.py').read_text(),'bundle','exec')

    def test_invalid_nested_wall_input_refused_by_command_export(self):
        from components.validation.material_catalog import commands
        data=card('SFI_MVLEM_3D')
        data['wall_concrete']['Ec']=float('nan')
        with self.assertRaises(ValueError):
            commands(data)
        data=card('SFI_MVLEM_3D')
        data['fsam']['nu']=True
        with self.assertRaises(ValueError):
            commands(data)


class MaterialCatalogWorkerRecoveryTests(unittest.TestCase):
    def test_launch_and_log_errors_restore_run_controls(self):
        # Execute the real nested production callback with a controlled UI
        # boundary. Subprocess launch and log I/O are real, not mocked.
        import ast
        import inspect
        import subprocess
        import sys
        import tempfile
        import textwrap
        from types import SimpleNamespace
        from unittest.mock import Mock
        from components.validation import material_catalog

        tree = ast.parse(textwrap.dedent(inspect.getsource(material_catalog.launch)))
        run = next(node for node in tree.body[0].body
                   if isinstance(node, ast.FunctionDef) and node.name == "run")
        code = compile(ast.Module(body=[run], type_ignores=[]), "<catalog callback>", "exec")
        for scenario in ("launch", "log", "exit"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as td:
                out = Path(td)
                if scenario == "log":
                    (out / "run.log").mkdir()
                state = {"card": {"model": "Concrete01"}, "busy": False}
                button, status = Mock(), Mock()
                callbacks, errors = [], []

                def thread(target, daemon):
                    def start():
                        try:
                            target()
                        except Exception as exc:
                            errors.append(type(exc).__name__)
                    return SimpleNamespace(start=start)

                def child(args, **kwargs):
                    if scenario == "launch":
                        return subprocess.run(args, **kwargs)
                    return subprocess.run(
                        [sys.executable, "-c", "print('native test process'); raise SystemExit(2)"],
                        **kwargs)

                env = dict(state=state, export=lambda: out, json=json, runbutton=button,
                           status=status, subprocess=SimpleNamespace(run=child),
                           sys=SimpleNamespace(executable=str(out / "missing-python.exe")),
                           ROOT=out, win=SimpleNamespace(after=lambda ms, cb: callbacks.append(cb)),
                           folder=None, threading=SimpleNamespace(Thread=thread))
                exec(code, env)
                env["run"]()
                for callback in callbacks:
                    callback()
                self.assertFalse(state["busy"])
                self.assertEqual(button.configure.call_args.kwargs["state"], "normal")
                self.assertTrue(status.set.call_args.args[0].startswith("FAILED"))
                self.assertFalse(errors)
                if scenario == "exit":
                    self.assertIn("native test process", (out / "run.log").read_text())
                else:
                    self.assertIn("Correct the problem and rerun", status.set.call_args.args[0])
                    self.assertIn(str(out), status.set.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
