"""Source handoff tests using actual local bytes; not a native building run."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.inputs.project_output_layout import sha256_file

from components.nonlinear_time_history.source_model_handoff import (
    REQUIRED_SOURCE_FILES, OPTIONAL_SOURCE_FILES, source_sha256,
    source_file_fingerprints, stage_existing_model_sources,
)


class HandoffBindingTests(unittest.TestCase):
    def _engine_fixture(self, root):
        source, output = root / 'source', root / 'results'
        source.mkdir()
        initial = dict.fromkeys((*REQUIRED_SOURCE_FILES, *OPTIONAL_SOURCE_FILES), '{}')
        # This beam-only case has no device scenario. An empty JSON placeholder
        # is not an Excel workbook. Taylor handoff has its own byte-bound fixture.
        for name in ("Taylor_FVD_Input.xlsx", "Taylor_FVD_Review.json"):
            del initial[name]
        model_name = 'OpenSees_Complete_Model_Data_V118.json'
        initial['OpenSees_Complete_Model_Config_V118.json'] = json.dumps({
            'frame_section_mapping': {'fixture': 'RC_BEAM_600x800_FIBER'},
        })
        initial[model_name] = json.dumps({
            'frames': [{'category': 'BEAM', 'nodes': [3, 4],
                        'properties': {'section': 'fixture'}}],
            'nodes': {'1': [0, 0, 0], '2': [1, 0, 0],
                      '3': [1, 0, 1], '4': [0, 0, 1]},
            'shells': [{'category': 'SHEAR WALL', 'nodes': [1, 2, 3, 4],
                        'properties': {'property': 'fixture', 'thickness': .6}}],
        })
        for name, contents in initial.items():
            (source / name).write_text(contents, encoding='utf-8')
        motions = [root / 'A.txt', root / 'B.txt']
        for path, amplitude in zip(motions, (.1, -.1)):
            path.write_text('Time Series matched accelerogram\nTime Step: 0.005 s\n'
                            'Time(sec) Acc(g)\n0 0\n'
                            f'0.005 {amplitude}\n0.01 0\n', encoding='utf-8')
        return source, output, motions

    def test_engine_keeps_staged_optional_bytes_and_uses_staged_model_identity(self):
        from components.nonlinear_time_history.building_exploratory import run

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, output, motions = self._engine_fixture(root)
            model_name = 'OpenSees_Complete_Model_Data_V118.json'
            expected = source_file_fingerprints(source)

            def stage_then_change_original(*args, **kwargs):
                result = stage_existing_model_sources(*args, **kwargs)
                for name in (model_name, *OPTIONAL_SOURCE_FILES):
                    (source / name).write_text('{"changed": true}', encoding='utf-8')
                return result

            config = dict(model_folder=str(source), output_dir=str(output),
                          x_path=str(motions[0]), y_path=str(motions[1]),
                          expected_source_fingerprints=expected)
            with patch('components.nonlinear_time_history.source_model_handoff.stage_existing_model_sources',
                       side_effect=stage_then_change_original), patch(
                       'OpenSees_Complete_Export_V118.build_complete_model',
                       side_effect=RuntimeError('test stops at assembly boundary')):
                with self.assertRaisesRegex(RuntimeError, 'test stops at assembly boundary'):
                    run(config)
            staged = output / 'isolated_model'
            actual = {name: source_sha256(staged / name) for name in expected}
            assumptions = json.loads((output / 'ASSUMPTIONS_NOT_DESIGN.json').read_text(encoding='utf-8'))
            self.assertEqual((actual, assumptions['source_model_sha256']),
                             (expected, expected[model_name]))

    def test_run_notes_name_the_designed_sections_and_not_the_old_templates(self):
        """The notes of a run listed 600 x 800 mm beams in 35 MPa concrete although the designed beams were built."""
        from components.nonlinear_time_history.building_exploratory import run

        with tempfile.TemporaryDirectory() as td:
            source, output, motions = self._engine_fixture(Path(td))
            design = Path(td) / 'Reinforcement_Design.json'
            design.write_text('{}', encoding='utf-8')
            config = dict(model_folder=str(source), output_dir=str(output), x_path=str(motions[0]), y_path=str(motions[1]),
                          expected_source_fingerprints=source_file_fingerprints(source),
                          reinforcement_design=str(design), expected_reinforcement_sha256=source_sha256(design))
            with patch('OpenSees_Complete_Export_V118.build_complete_model', side_effect=RuntimeError('test stops at assembly boundary')):
                with self.assertRaisesRegex(RuntimeError, 'test stops at assembly boundary'):
                    run(config)
            notes = json.loads((output / 'ASSUMPTIONS_NOT_DESIGN.json').read_text(encoding='utf-8'))
            self.assertIn('Designed_Reinforcement_In_Model.json', notes['frame_materials'])
            self.assertTrue(str(notes['RC_template_inputs']).startswith('NOT USED'))

    def test_engine_rejects_waveform_changed_between_registry_and_parsing(self):
        from components.nonlinear_time_history.building_exploratory import run
        from components.nonlinear_time_history.direct_existing_model import make_research_nltha_config

        with tempfile.TemporaryDirectory() as td:
            source, output, (a, b) = self._engine_fixture(Path(td))
            config = make_research_nltha_config(model_folder=source, output_dir=output,
                                               x_path=a, y_path=b, event='Kobe', variant_id='M0')

            def verify_then_change(*args, **kwargs):
                pair = dict(event='Kobe', source_sha256_A=source_sha256(a),
                            source_sha256_B=source_sha256(b))
                b.write_bytes(b.read_bytes().replace(b'-0.1', b'-0.2'))
                return pair

            with patch('components.nonlinear_time_history.soil_c_nltha_suite.verify_runner_pair',
                       side_effect=verify_then_change), patch(
                       'OpenSees_Complete_Export_V118.build_complete_model') as assemble:
                with self.assertRaisesRegex(ValueError, 'waveform SHA256.*expected'):
                    run(config)
                assemble.assert_not_called()

    def test_stale_optional_rejected(self):
        for filename in OPTIONAL_SOURCE_FILES:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as td:
                root=Path(td);src=root/'source';dst=root/'stage';src.mkdir();dst.mkdir()
                for name in REQUIRED_SOURCE_FILES:(src/name).write_text(name)
                stale=dst/filename;stale.write_text('stale')
                with self.assertRaises(FileExistsError):stage_existing_model_sources(src,dst)
                self.assertEqual(list(dst.iterdir()),[stale]);self.assertEqual(stale.read_text(),'stale')

    def test_changed_bound_sources_rejected(self):
        for filename in (*REQUIRED_SOURCE_FILES, *OPTIONAL_SOURCE_FILES):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as td:
                root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
                for name in REQUIRED_SOURCE_FILES:(src/name).write_text(name)
                expected=source_file_fingerprints(src)
                (src/filename).write_text('changed')
                with self.assertRaises(ValueError):
                    stage_existing_model_sources(src,dst,expected_fingerprints=expected)
                self.assertFalse(dst.exists())

    def test_valid_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
            for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES):(src/name).write_text(name)
            expected={name:source_sha256(src/name) for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES)}
            self.assertEqual(source_file_fingerprints(src),expected)
            self.assertEqual(stage_existing_model_sources(src,dst),expected)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            (src/OPTIONAL_SOURCE_FILES[0]).unlink()
            with self.assertRaises(ValueError):
                stage_existing_model_sources(src,root/'new',expected_fingerprints=expected)
            self.assertFalse((root/'new').exists())


    def test_selected_destination_symlink_rejected(self):
        for name in (REQUIRED_SOURCE_FILES[0], OPTIONAL_SOURCE_FILES[0]):
            for existing in (True, False):
                with self.subTest(name=name, existing=existing), tempfile.TemporaryDirectory() as td:
                    root=Path(td);src=root/'source';dst=root/'stage';src.mkdir();dst.mkdir()
                    for filename in (*REQUIRED_SOURCE_FILES, name):
                        (src/filename).write_text(filename)
                    target=src/name if existing else root/'outside.json'
                    try:
                        (dst/name).symlink_to(target)
                    except (OSError, NotImplementedError) as exc:
                        self.skipTest(f'Symlink unavailable: {exc}')
                    before=list(dst.iterdir())
                    with self.assertRaisesRegex(FileExistsError, 'symlink'):
                        stage_existing_model_sources(src,dst,expected_fingerprints=source_file_fingerprints(src))
                    self.assertEqual(list(dst.iterdir()),before)
                    self.assertTrue((dst/name).is_symlink())
                    if not existing:self.assertFalse(target.exists())
                    self.assertEqual((src/name).read_text(),name)

    def test_regular_staging_still_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
            for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES):(src/name).write_text(name)
            expected=source_file_fingerprints(src)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            self.assertTrue(all((dst/name).is_file() and not (dst/name).is_symlink() for name in expected))

    def test_shared_digest_owner(self):
        self.assertIs(source_sha256, sha256_file)

    def test_digest_bytes_and_missing_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'source.bin'
            for data in (b'', b'\x00\xff\r\n', b'x' * 1048576 + b'\x00\xff'):
                with self.subTest(size=len(data)):
                    path.write_bytes(data)
                    self.assertEqual(source_sha256(path), hashlib.sha256(data).hexdigest())
                    self.assertEqual(source_sha256(str(path)), sha256_file(path))
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                source_sha256(path)

    def test_source_set_and_stage_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); src = root / 'source'; src.mkdir(); dst = root / 'stage'
            expected = {}
            for name in (*REQUIRED_SOURCE_FILES, *OPTIONAL_SOURCE_FILES):
                data = name.encode() + b'\x00\xff' * 524289
                (src / name).write_bytes(data)
                expected[name] = hashlib.sha256(data).hexdigest()
            self.assertEqual(source_file_fingerprints(src), expected)
            self.assertEqual(stage_existing_model_sources(src, dst, expected_fingerprints=expected), expected)
            self.assertEqual(stage_existing_model_sources(src, dst, expected_fingerprints=expected), expected)
            self.assertEqual({n: sha256_file(dst / n) for n in expected}, expected)


if __name__=='__main__':
    unittest.main()


def test_current_beam_override_requires_matching_geometry_and_no_template():
    import pytest
    from components.model.common_sections import CURRENT_STUDY
    from components.nonlinear_time_history.source_model_handoff import literature_section_inventory
    widths = {str(i):650 for i in range(750)}
    depths = dict.fromkeys(widths,1050)
    widths["288"], depths["288"] = 1100, 1150
    cfg = dict(member_scope={"study":CURRENT_STUDY}, beam_widths_mm=widths, beam_depths_mm=depths,
               frame_section_mapping={"Beam 600*800":"RC_BEAM_600x800_FIBER"},
               section_overrides={"Beam 600*800":{"assigned_section":"Beam 650*1050"}},
               frame_property_overrides={"288":dict(assigned_section="Beam 1100*1150",width_m=1.1,depth_m=1.15)})
    frames = [dict(category="BEAM", object=k, physical_width_m=w/1000, physical_depth_m=depths[k]/1000,
                   properties=dict(A=w*depths[k]/1e6, section=f"Beam {w}*{depths[k]}")) for k,w in widths.items()]
    section = literature_section_inventory({"frames":frames},cfg)["frame_sections"]["Beam 1100*1150"]
    assert section["research_template"] is None and section["member_count"] == 1
    frames[288]["physical_depth_m"] = 1.05
    with pytest.raises(ValueError, match="Stale member override"):
        literature_section_inventory({"frames":frames},cfg)
