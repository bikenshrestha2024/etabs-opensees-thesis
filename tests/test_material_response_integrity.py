"""Material study publication boundary; controlled native responses, not solver evidence."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.validation import parameter_studies as study

class MaterialResponseIntegrityTests(unittest.TestCase):
    def test_invalid_native_rows_are_not_published(self):
        valid = [dict(step=0, x=0., y=0., tangent=1.),
                 dict(step=1, x=.001, y=1., tangent=1.)]
        for rows in ([], valid[:1],
                     [dict(valid[0], x=float('nan')), valid[1]],
                     [valid[0], dict(valid[1], y=float('inf'))],
                     [dict(valid[0], tangent=float('-inf')), valid[1]]):
            with self.subTest(rows=rows), tempfile.TemporaryDirectory() as td:
                data = study.card('Steel02')
                data.update(targets=[.001], samples_per_leg=1)
                with patch.object(study, 'native', return_value=rows), \
                     patch('components.validation.visual_materials.write') as write:
                    with self.assertRaisesRegex(ValueError, 'Native response'):
                        study.run(data, td)
                    write.assert_not_called()
                self.assertFalse((Path(td)/'report.json').exists())

    def test_empty_measured_history_is_rejected_before_native(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td)/'measured.csv'
            source.write_text('x,y\n', encoding='utf-8')
            data = study.card('Steel02')
            data.update(citation='test source', specimen_id='test specimen',
                        measured_csv=str(source))
            with patch.object(study, 'native', return_value=[]) as native, \
                 patch('components.validation.visual_materials.write') as write:
                with self.assertRaisesRegex(ValueError, 'Measured history'):
                    study.run(data, td)
                native.assert_not_called()
                write.assert_not_called()

    def test_valid_ordered_rows_and_fvd_distinct_protocol(self):
        rows = [dict(step=0, x=0., y=0.), dict(step=1, x=.001, y=1.)]
        with patch.object(study, 'native', return_value=rows):
            self.assertIs(study.checked_native({'model':'Steel02'}, [0., .001]), rows)
            self.assertIs(study.checked_native({'model':'FVD'}, [0.]), rows)
