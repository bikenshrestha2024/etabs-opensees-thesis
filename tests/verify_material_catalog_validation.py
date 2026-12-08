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


def test_peer_printed_curvature_conversion_and_concrete_source_value():
    import copy
    from components.validation import material_catalog as catalog
    from components.validation.parameter_studies import effective_study_card
    entries={e['id']:e for e in catalog.profiles()}
    raw=catalog.read_profile(entries['PEER_Web_SteelMPF'])
    original=copy.deepcopy(raw)
    effective=effective_study_card(raw)
    assert effective['parameters']['cR1']==.925
    assert effective['parameters']['cR2']==.0015
    assert effective_study_card(effective)==effective
    row=next(r for r in catalog.parameter_rows(raw) if r['parameter']=='cR1')
    assert row['value']==.925 and row['basis']=='SOURCE_CONVENTION_CONVERTED'
    assert raw==original
    assert '0.925, 0.0015' in catalog.commands(raw)
    for name in ('PEER_Web_ConcreteCM','PEER_Web_ESFI_Patch'):
        data=catalog.read_profile(entries[name])
        row=next(r for r in catalog.parameter_rows(data) if r['parameter']=='xcrp')
        assert row['value']==10000
        assert row['basis']=='PUBLISHED_SPECIMEN_PARAMETER'
        assert 'xcrp=10000' in row['locator']
        group=data['parameters'] if name=='PEER_Web_ConcreteCM' else data['wall_concrete']
        group['xcrp']=100000
        changed=next(r for r in catalog.parameter_rows(data) if r['parameter']=='xcrp')
        assert changed['basis']=='VALUE_DIFFERS_FROM_RECORDED_PROVENANCE'
    import pytest
    raw['parameters']['R0']=21.
    with pytest.raises(ValueError,match='source-convention review'):
        catalog.commands(raw)


def test_catalog_bundle_publishes_all_artifacts_and_source_only_manifest(tmp_path):
    import hashlib
    import csv
    from components.validation import material_catalog as catalog

    data = catalog.read_profile(next(e for e in catalog.profiles() if e['id'] == 'Official_Concrete01'))
    data['specimen_id'] += '\nSecond line of specimen notes'
    folder = tmp_path / 'bundle'
    assert catalog.export_bundle(data, folder) == folder
    manifest = json.loads((folder / 'BUNDLE_MANIFEST.json').read_bytes())
    assert manifest['profile_id'] == data['profile_id']
    assert manifest['status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    assert manifest['engineering_acceptance'] == 'NOT_VERIFIED'
    assert manifest['project_transfer_approved'] is False
    assert set(manifest['artifact_sha256']) == {
        'Selected_Card.json', 'Parameter_Provenance.csv', 'Native_Materials_kN_m.py', 'Basis.md',
    }
    for name, digest in manifest['artifact_sha256'].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    assert json.loads((folder / 'Selected_Card.json').read_bytes()) == data
    with (folder / 'Parameter_Provenance.csv').open(encoding='utf-8-sig', newline='') as stream:
        assert len(list(csv.DictReader(stream))) == len(catalog.parameter_rows(data))
    compile((folder / 'Native_Materials_kN_m.py').read_text(encoding='utf-8'), 'bundle', 'exec')


def test_catalog_export_does_not_publish_files_when_staging_fails(tmp_path, monkeypatch):
    import pytest
    from components.validation import material_catalog as catalog

    data = catalog.read_profile(next(e for e in catalog.profiles() if e['id'] == 'Official_Concrete01'))
    folder = tmp_path / 'bundle'
    write_text = Path.write_text

    def fail_on_basis(path, *args, **kwargs):
        if path.name in ('Basis.md', 'b.md'):
            raise OSError('fixture disk write failure')
        return write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'write_text', fail_on_basis)
    with pytest.raises(OSError, match='fixture disk write failure'):
        catalog.export_bundle(data, folder)
    assert not list(folder.iterdir())


def test_catalog_staging_keeps_long_output_paths_usable(tmp_path, monkeypatch):
    from components.validation import material_catalog as catalog

    root = tmp_path.resolve()
    folder = root / ('x' * (232 - len(str(root))))
    assert len(str(folder)) == 233
    original_open = Path.open

    def guarded_open(path, *args, **kwargs):
        if len(str(path)) >= 260:
            raise OSError('fixture Windows path limit')
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', guarded_open)
    data = catalog.read_profile(next(e for e in catalog.profiles() if e['id'] == 'Official_Concrete01'))
    catalog.export_bundle(data, folder)
    assert (folder / 'BUNDLE_MANIFEST.json').is_file()


def test_catalog_export_refuses_a_linked_output_parent(tmp_path):
    import pytest
    from components.validation import material_catalog as catalog

    real = tmp_path / 'real'
    real.mkdir()
    linked = tmp_path / 'linked'
    try:
        linked.symlink_to(real, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f'Cannot create a test symlink: {exc}')
    data = catalog.read_profile(next(e for e in catalog.profiles() if e['id'] == 'Official_Concrete01'))
    with pytest.raises(ValueError, match='linked'):
        catalog.export_bundle(data, linked / 'bundle')
    assert not list(real.iterdir())


def test_native_catalog_definitions_and_unit_equivalence(tmp_path):
    """Execute actual exported native definitions in isolated OpenSees domains.

    [REF docs/source/components/validation/material_catalog.py.md]
    A finite short coupon is a numerical smoke check, not experimental validation.
    FVD and FSAM exports are definition-only checks here.
    """
    import subprocess
    import sys
    from components.validation import material_catalog as catalog
    program = """
import json,math,runpy,sys
from pathlib import Path
import openseespy.opensees as ops
from components.validation.parameter_studies import checked_native
folder=Path(sys.argv[1])
data=json.loads((folder/'Selected_Card.json').read_text())
ops.wipe()
try:
    ops.model('basic','-ndm',3,'-ndf',6)
    runpy.run_path(str(folder/'Native_Materials_kN_m.py'))['define_materials'](ops)
    model=data['model']
    if model not in ('FVD','SFI_MVLEM_3D'):
        history=[0.,-0.0001,-0.0002,-0.00005,0.,0.0001,0.]
        ops.testUniaxialMaterial(960001)
        predicted=[]
        for strain in history:
            ops.setStrain(strain)
            predicted.append(float(ops.getStress()))
        assert all(math.isfinite(v) for v in predicted)
        if model=='BRB':
            length=data['parameters']['yielding_length_m']
            area=data['parameters']['core_area_m2']
            response=checked_native(data,[s*length for s in history])
            reference=[r['y']/area for r in response]
        else:
            response=checked_native(data,history)
            reference=[1000*r['y'] for r in response]
        assert len(predicted)==len(reference)
        assert all(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-7)
                   for a,b in zip(predicted,reference)), (predicted,reference)
    print('NATIVE_PROFILE_OK',data['profile_id'], 'definition-only' if model in ('FVD','SFI_MVLEM_3D') else 'short-coupon-equivalent')
finally:
    ops.wipe()
"""
    for entry in catalog.profiles():
        folder=tmp_path/entry['id']
        catalog.export_bundle(catalog.read_profile(entry),folder)
        result=subprocess.run([sys.executable,'-c',program,str(folder)],
                              cwd=ROOT,capture_output=True,text=True,timeout=60)
        assert result.returncode==0, (entry['id'],result.stdout,result.stderr)
        assert 'NATIVE_PROFILE_OK '+entry['id'] in result.stdout
        print(result.stdout.strip())


def test_indexed_catalog_command_benchmark():
    """Compare actual Git-pinned legacy and current command functions.

    [REF docs/source/components/validation/material_catalog.py.md]
    Includes current validation overhead; compares 17 real indexed cards,
    not native solver timing or disk export.
    """
    import copy
    import os
    import platform
    import statistics
    import subprocess
    import time
    import tracemalloc
    import pytest
    from components.validation import material_catalog as catalog
    if os.environ.get('RUN_CATALOG_BENCHMARK')!='1':
        pytest.skip('Opt-in catalog command benchmark')
    baseline='687b3c3dc547cdb048135d3259f1cb4de88b34b6'
    raw=subprocess.check_output(['git','show',baseline+':components/validation/material_catalog.py'],cwd=ROOT)
    ns={'__name__':'_catalog_baseline','__file__':catalog.__file__}
    exec(compile(raw,'baseline/material_catalog.py','exec'),ns)
    cards=[catalog.read_profile(e) for e in catalog.profiles()]
    original=copy.deepcopy(cards)
    expected=[ns['commands'](d) for d in cards]
    # The previously failing printed coefficient has one intentional command
    # difference. Independently prepare its converted legacy command oracle.
    revised=copy.deepcopy(cards)
    for d in revised:
        if d['profile_id']=='PEER_Web_SteelMPF':
            d['parameters']['cR1']=18.5/20.
    expected_revised=[ns['commands'](d) for d in revised]
    differences=[d['profile_id'] for d,a,b in zip(cards,expected,expected_revised) if a!=b]
    assert differences==['PEER_Web_SteelMPF']
    methods={'legacy_duplicate':(ns['commands'],2),
             'validated_duplicate':(catalog.commands,2),
             'validated_reuse':(catalog.commands,1)}
    def workload(label,repeat):
        method,calls=methods[label]
        for _ in range(repeat):
            for d,want in zip(cards,expected if label=='legacy_duplicate' else expected_revised):
                for _ in range(calls):
                    assert method(d)==want
    for label in methods:
        workload(label,1)
    times={label:[] for label in methods}
    names=list(methods)
    for i in range(9):
        for label in names[i%3:]+names[:i%3]:
            start=time.perf_counter()
            workload(label,200)
            times[label].append(time.perf_counter()-start)
    peaks={}
    for label in methods:
        tracemalloc.start()
        try:
            workload(label,40)
            peaks[label]=tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    assert cards==original
    medians={label:statistics.median(values) for label,values in times.items()}
    print('CATALOG_BENCHMARK='+json.dumps({
        'baseline':baseline,'candidate':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'profiles':len(cards),'repetitions':9,'card_operations_per_repetition':200*len(cards),
        'python':platform.python_version(),'platform':platform.platform(),
        'median_seconds':medians,'python_allocation_peak_bytes':peaks,
        'exact_command_equivalence_except_documented_conversion':True,
        'intentional_command_differences':differences,'input_unchanged':True,
        'native_engineering_verification':'NOT_VERIFIED'},sort_keys=True))


if __name__ == "__main__":
    unittest.main()
