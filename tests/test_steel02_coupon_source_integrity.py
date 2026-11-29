"""Source identity and numeric input checks for the actual bundled Steel02 coupon."""
import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'Calibration_Steel02' / 'data'
SPEC = importlib.util.spec_from_file_location(
    'steel02_coupon_calibration', SOURCE.parent / '01_CALIBRATE_STEEL02.py')
STUDY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STUDY)


class Steel02CouponSourceTests(unittest.TestCase):
    def test_bundled_actual_coupon(self):
        strain, stress, sources = STUDY.load_coupon(SOURCE)
        self.assertEqual((len(strain), len(stress)), (342, 342))
        self.assertTrue(np.isfinite(strain).all() and np.isfinite(stress).all())
        self.assertEqual(sources['stress.1.coords']['git_blob_sha'],
                         '40dab400a42d4d5c6788b88a185405d9c21b6fed')
        self.assertEqual(sources['calDataField.csv']['git_blob_sha'],
                         '3c81bc811345aa75e48a7c80c9253c3c86f33961')

    def test_crlf_checkout_does_not_change_numeric_history(self):
        expected = STUDY.load_coupon(SOURCE)
        with tempfile.TemporaryDirectory() as td:
            data = Path(td) / 'data'
            shutil.copytree(SOURCE, data)
            for name in expected[2]:
                path = data / name
                path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
            actual = STUDY.load_coupon(data)
            np.testing.assert_array_equal(actual[0], expected[0])
            np.testing.assert_array_equal(actual[1], expected[1])

    def test_modified_source_is_rejected_even_if_sample_count_preserved(self):
        for name in ('stress.1.coords', 'calDataField.csv', 'matTestAllParamsReadStrain.tcl'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                data = Path(td) / 'data'
                shutil.copytree(SOURCE, data)
                path = data / name
                if name.endswith('.tcl'):
                    path.write_bytes(path.read_bytes() + b'\n# changed\n')
                else:
                    tokens = path.read_text().replace(',', ' ').split()
                    tokens[0] = str(float(tokens[0]) + 1)
                    path.write_text('\n'.join(tokens) + '\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'fingerprint mismatch'):
                    STUDY.load_coupon(data)

    def test_nonfinite_history_rejected_even_with_matching_declared_digest(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td) / 'data'
            shutil.copytree(SOURCE, data)
            path = data / 'calDataField.csv'
            tokens = path.read_text().replace(',', ' ').split()
            tokens[0] = 'nan'
            raw = ('\n'.join(tokens) + '\n').encode()
            path.write_bytes(raw)
            provenance = data / 'provenance.json'
            sources = json.loads(provenance.read_text())
            sources[path.name]['git_blob_sha'] = hashlib.sha1(
                f'blob {len(raw)}\0'.encode('ascii') + raw).hexdigest()
            provenance.write_text(json.dumps(sources), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '342 finite'):
                STUDY.load_coupon(data)
