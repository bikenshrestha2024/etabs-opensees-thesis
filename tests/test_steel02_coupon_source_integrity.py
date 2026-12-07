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


    def test_native_fit_prefix_matches_legacy_full_history(self):
        """Actual bundled coupon; independently retain full-history objective."""
        from unittest.mock import patch
        strain, stress, _ = STUDY.load_coupon(SOURCE)
        native = STUDY.predict
        history_lengths = []
        def legacy(parameters, requested):
            history_lengths.append(len(strain))
            return native(parameters, strain)[:len(requested)]
        with patch.object(STUDY, 'predict', side_effect=legacy):
            old = STUDY.fit_coupon(strain, stress)
        lengths = []
        def observed(parameters, requested):
            lengths.append(len(requested))
            return native(parameters, requested)
        with patch.object(STUDY, 'predict', side_effect=observed):
            new = STUDY.fit_coupon(strain, stress)
        self.assertEqual(set(lengths[:-1]), {256})
        self.assertEqual(lengths[-1], 342)
        self.assertEqual(len(lengths), len(history_lengths))
        np.testing.assert_array_equal(old[0], new[0])
        np.testing.assert_array_equal(old[1], new[1])
        self.assertEqual(old[2].nfev, new[2].nfev)
        self.assertEqual(new[3], 256)

    def test_unsuccessful_optimizer_cannot_be_selected(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        strain, stress, _ = STUDY.load_coupon(SOURCE)
        valid=SimpleNamespace(success=True,cost=2.,x=np.ones(7),nfev=2,message='ok')
        failed=SimpleNamespace(success=False,cost=1.,x=np.ones(7),nfev=3,message='failed')
        with patch.object(STUDY,'least_squares',side_effect=[failed,valid]), patch.object(STUDY,'predict',return_value=np.zeros(342)):
            result=STUDY.fit_coupon(strain,stress)
            self.assertIs(result[2],valid)
            self.assertFalse(result[4][0]['eligible'])
        with patch.object(STUDY,'least_squares',return_value=failed):
            with self.assertRaisesRegex(RuntimeError,'No successful'):
                STUDY.fit_coupon(strain,stress)

    def test_output_reservation_preserves_old_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'run'
            out.mkdir()
            (out/'Calibration_Run.log').write_text('existing log')
            self.assertEqual(STUDY.reserve_output(out),out)
            with self.assertRaises(FileExistsError):
                STUDY.reserve_output(out)
            old=Path(td)/'old';old.mkdir()
            report=old/'Steel02_Calibrated_Coupon.json';report.write_text('old evidence')
            with self.assertRaises(FileExistsError):
                STUDY.reserve_output(old)
            self.assertEqual(report.read_text(),'old evidence')

    def test_metrics_reject_invalid_histories(self):
        for a,b in (([],[]),([1,2],[1]),([float('nan')],[1]),([[1]],[[1]])):
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                STUDY.metrics(a,b)



def test_completion_report_hashes_every_calibration_artifact(tmp_path):
    run = tmp_path / 'completed'
    report = STUDY.run(run)
    saved = json.loads((run / 'Steel02_Calibrated_Coupon.json').read_bytes())
    expected = {
        'Steel02_Comparison.csv', 'Steel02_Experimental_Fit.png', 'protocol.csv',
        'Steel02_Application_Card.json', 'Native_Curve_Export/cyclic.csv',
        'Native_Curve_Export/cyclic.png', 'Native_Curve_Export/Material_Curve_V151.xlsx',
        'Native_Curve_Export/card.json',
    }
    assert saved == report
    assert saved['artifact_sha256'] == {
        name: hashlib.sha256((run / name).read_bytes()).hexdigest() for name in expected
    }
    assert saved['schema'] == 'steel02_calibration_result_v1'
    assert saved['training_samples'] == 256
    assert saved['withheld_samples'] == 86


def test_bundled_and_older_results_remain_readable():
    from components.validation.steel_calibration_results import read_calibration_results

    report, strain, measured, predicted = read_calibration_results(SOURCE.parent / 'results')
    assert 'artifact_sha256' not in report
    assert len(strain) == len(measured) == len(predicted) == 342


def test_workbench_rejects_modified_or_missing_published_artifacts(tmp_path):
    import csv
    from components.validation.steel_calibration_results import (
        ARTIFACT_NAMES, COMPARISON_NAME, REPORT_NAME,
        calibration_artifact_hashes, read_calibration_results,
    )

    run = tmp_path / 'copied'
    shutil.copytree(SOURCE.parent / 'results', run)
    # The genuine historical run did not ship the workbook in Git.
    (run / 'Native_Curve_Export/Material_Curve_V151.xlsx').touch()
    report_file = run / REPORT_NAME
    report = json.loads(report_file.read_bytes())
    report['artifact_sha256'] = calibration_artifact_hashes(run)
    report_file.write_text(json.dumps(report), encoding='utf-8')
    assert read_calibration_results(run)[0] == report

    comparison = run / COMPARISON_NAME
    original_csv = comparison.read_bytes()
    with comparison.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.reader(stream))
    rows[1][4] = str(float(rows[1][4]) + 1)
    rows[1][3] = str(float(rows[1][3]) + 1)
    with comparison.open('w', encoding='utf-8-sig', newline='') as stream:
        csv.writer(stream).writerows(rows)
    np.testing.assert_equal(len(rows), 343)
    import pytest
    with pytest.raises(ValueError, match='SHA-256 mismatch: Steel02_Comparison.csv'):
        read_calibration_results(run)
    comparison.write_bytes(original_csv)

    (run / 'Native_Curve_Export/cyclic.csv').unlink()
    with pytest.raises(FileNotFoundError, match='Native_Curve_Export/cyclic.csv'):
        read_calibration_results(run)

    assert set(report['artifact_sha256']) == set(ARTIFACT_NAMES)
    report['artifact_sha256'].pop('Native_Curve_Export/cyclic.csv')
    report_file.write_text(json.dumps(report), encoding='utf-8')
    with pytest.raises(ValueError, match='Incomplete calibration artifact hash map'):
        read_calibration_results(run)

    # A missing integrity field must not send a versioned run down the legacy path.
    report['schema'] = 'steel02_calibration_result_v1'
    report.pop('artifact_sha256')
    report_file.write_text(json.dumps(report), encoding='utf-8')
    with pytest.raises(ValueError, match='Incomplete calibration artifact hash map'):
        read_calibration_results(run)

def test_actual_coupon_fit_benchmark():
    """Nine paired actual native fits; exact output equality, no speed threshold."""
    import os
    import pytest
    import time
    import statistics
    import platform
    from unittest.mock import patch
    if os.environ.get('RUN_STEEL02_BENCHMARK')!='1':
        pytest.skip('Opt-in native Steel02 fit benchmark')
    strain,stress,_=STUDY.load_coupon(SOURCE)
    native=STUDY.predict
    times={'legacy_full':[],'training_prefix':[]}
    counts={}
    for i in range(9):
        results={}
        for name in (('legacy_full','training_prefix') if i%2==0 else ('training_prefix','legacy_full')):
            steps=[]
            def evaluator(p,x):
                history=strain if name=='legacy_full' else x
                steps.append(len(history))
                return native(p,history)[:len(x)]
            start=time.perf_counter()
            with patch.object(STUDY,'predict',side_effect=evaluator):
                results[name]=STUDY.fit_coupon(strain,stress)
            times[name].append(time.perf_counter()-start)
            counts[name]=sum(steps)
        np.testing.assert_array_equal(results['legacy_full'][0],results['training_prefix'][0])
        np.testing.assert_array_equal(results['legacy_full'][1],results['training_prefix'][1])
    print('STEEL02_BENCHMARK='+json.dumps(dict(
        profiles=1,samples=342,training=256,repetitions=9,
        python=platform.python_version(),platform=platform.platform(),
        median_seconds={k:statistics.median(v) for k,v in times.items()},
        native_strain_steps=counts,exact_fit_equivalence=True,
        project_validation='NOT_VERIFIED'),sort_keys=True))
