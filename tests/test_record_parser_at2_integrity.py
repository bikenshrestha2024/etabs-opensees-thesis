"""Shared AT2 input integrity; temporary files are software tests, not native evidence."""
import tempfile
import unittest
from pathlib import Path
from components.inputs.records import _read_peer_text_record, _read_inputs


class AT2IntegrityTests(unittest.TestCase):
    def parse(self, body, npts=3, preamble='PEER acceleration in units of g\n'):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'example.AT2'
            path.write_text(preamble + f'NPTS={npts}, DT=.005 SEC\n' + body, encoding='utf8')
            return _read_peer_text_record(path)

    def test_declared_count_must_match(self):
        for body in ('0 .1\n', '0 .1 -.1 0\n'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.parse(body)

    def test_malformed_ordinates_cannot_be_salvaged(self):
        for body in ('0 .1oops -.1\n', '0 nan .1 -.1\n', '0 .1 -.1\ncomment\n'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.parse(body)

    def test_numeric_preamble_excluded(self):
        self.assertEqual(self.parse('0 .1 -.1\n', preamble='PEER 1940 3 1\n'),
                         ([0., .1, -.1], .005, 'g'))

    def test_valid_samples_preserve_order(self):
        self.assertEqual(self.parse('0 1e-1\n-1e-1\n'), ([0., .1, -.1], .005, 'g'))

    def test_nonzero_first_sample_rejected(self):
        with self.assertRaisesRegex(ValueError, 'start at zero'):
            self.parse('.1 .2 -.1\n')

    def test_fortran_exponent_and_explicit_end_marker(self):
        self.assertEqual(self.parse('0 1D-1 -1d-1\n*** End Data ***\n'),
                         ([0., .1, -.1], .005, 'g'))
        with self.assertRaises(ValueError):
            self.parse('0 .1 -.1\n*** End Data ***\n0\n')


class StoryGeometryIntegrityTests(unittest.TestCase):
    def test_shared_history_input_rejects_ambiguous_and_nonfinite_geometry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            motions = []
            for index in range(3):
                path = root / f"record{index}.AT2"
                path.write_text(f"PEER fixture {index}\nNPTS=3, DT=.005 SEC\n0 .1 -.1\n",
                                encoding="utf-8")
                motions.append(str(path))
            stories = root / "stories.csv"
            model = root / "model.py"
            config = dict(motion_mode="X_ONLY_SCREENING", peer_x_paths=motions,
                          story_nodes_csv=str(stories), model_script=str(model))
            header = "story_number,story_name,master_node_tag,elevation_m\n"
            cases = (
                ("1,S1,101,3.8\n2,S1,102,7.6\n", 0., "Story names"),
                ("1,S1,101,3.8\n1,S2,102,7.6\n", 0., "Story numbers"),
                ("1,S1,101,nan\n", 0., "Story elevations must be finite"),
                ("1,S1,101,inf\n", 0., "Story elevations must be finite"),
                ("1,S1,101,3.8\n", float("nan"), "Model base elevation"),
                ("1,S1,101,1e308\n", -1e308, "Story elevations must increase"),
            )
            for rows, base, message in cases:
                with self.subTest(rows=rows, base=base):
                    stories.write_text(header + rows, encoding="utf-8")
                    before = stories.read_bytes()
                    with self.assertRaisesRegex(ValueError, message):
                        _read_inputs(dict(config, base_elevation_m=base))
                    self.assertEqual(stories.read_bytes(), before)
            stories.write_text(header + "2,S2,102,7.6\n1,S1,101,3.8\n",
                               encoding="utf-8")
            parsed_motions, parsed_stories = _read_inputs(config)
            self.assertEqual(len(parsed_motions), 3)
            self.assertEqual([s["story_name"] for s in parsed_stories], ["S1", "S2"])
            self.assertEqual([s["height"] for s in parsed_stories], [3.8, 3.8])
            (root / "OpenSees_Complete_Model_Data_V118.json").write_text(
                '{"base_z_m": "inf"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Model base elevation"):
                _read_inputs(config)


if __name__ == '__main__':
    unittest.main()
