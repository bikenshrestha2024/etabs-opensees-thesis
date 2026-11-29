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
        dt=.005
        fvd=[dict(step=i,time_s=i*dt,x=0.,y=0.) for i in range(2401)]
        with patch.object(study, 'native', return_value=fvd):
            self.assertIs(study.checked_native({'model':'FVD','dt_s':dt}, [0.]), fvd)

    def test_fvd_incomplete_or_inconsistent_grid_is_rejected(self):
        from components.validation.visual_materials import _check_damper_response_grid
        dt=.005
        valid=[dict(step=i,time_s=i*dt,x=0.,y=0.) for i in range(2401)]
        invalid=[valid[:1],valid[:-1],valid+[dict(valid[-1])],
                 [*valid[:10],dict(valid[10],time_s=valid[9]['time_s']),*valid[11:]],
                 [*valid[:-1],dict(valid[-1],time_s=11.999)],
                 [*valid[:10],dict(valid[10],step=9),*valid[11:]],
                 [dict(step=0,x=0.,y=0.),*valid[1:]]]
        for i,rows in enumerate(invalid):
            with self.subTest(i=i), patch.object(study,'native',return_value=rows):
                with self.assertRaisesRegex(ValueError,'Native FVD response'):
                    study.checked_native({'model':'FVD','dt_s':dt},[0.])
                with self.assertRaisesRegex(ValueError,'Native FVD response'):
                    _check_damper_response_grid(rows,dt,12.)

    def test_analytic_and_nonlinear_response_grids(self):
        from components.validation.visual_materials import _check_damper_response_grid
        for dt,duration,count in ((.005,12.,2400),(.002,12.,6000),(.001,4.,4000)):
            with self.subTest(dt=dt,duration=duration):
                # Accumulated floating-point time, as opposed to exact multiplication.
                time=0.
                rows=[]
                for i in range(count+1):
                    rows.append(dict(step=i,time_s=time))
                    time+=dt
                _check_damper_response_grid(rows,dt,duration)

