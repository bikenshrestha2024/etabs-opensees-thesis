"""Material protocol input boundary regression; no native solver required.
[REF docs/source/components/validation/parameter_studies.py.md]
"""
import tempfile
import unittest
from pathlib import Path
from components.validation.parameter_studies import protocol

class MaterialProtocolTests(unittest.TestCase):
    def test_csv_rejects_empty_or_nonfinite_history(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / 'protocol.csv'
            for contents in ('x\n', 'x\nNaN\n', 'x\ninf\n', 'x\n-inf\n'):
                with self.subTest(contents=contents):
                    source.write_text(contents, encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'finite|empty'):
                        protocol({'protocol_csv': str(source)})

    def test_targets_reject_empty_or_nonfinite_history(self):
        for targets in ([], [float('nan')], [float('inf')], [float('-inf')]):
            with self.subTest(targets=targets):
                with self.assertRaisesRegex(ValueError, 'finite|empty'):
                    protocol({'targets': targets, 'samples_per_leg': 2})

    def test_preserves_csv_order_and_ramp(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / 'protocol.csv'
            source.write_text('x\n0\n0.002\n-0.001\n0\n', encoding='utf-8')
            self.assertEqual(protocol({'protocol_csv': str(source)}), [0, 0.002, -0.001, 0])
        self.assertEqual(protocol({'targets': [2., -2.], 'samples_per_leg': 2}), [0., 1., 2., 0., -2.])


    def test_rejects_fractional_boolean_and_nonfinite_sample_counts(self):
        for value in (True,1.5,0,-1,float('nan'),float('inf'),'2'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,'positive integer'):
                protocol({'targets':[.001],'samples_per_leg':value})

    def test_card_rejects_non_numeric_parameter_types(self):
        from components.validation.parameter_studies import card,check
        for value in (True,'355',float('nan'),float('inf')):
            data=card('Steel02')
            data['parameters']['Fy_MPa']=value
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'Finite numeric'):
                check(data)
        check(card('Steel02'))
