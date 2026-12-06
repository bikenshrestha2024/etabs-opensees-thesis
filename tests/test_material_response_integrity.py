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



    def test_native_response_requires_ordered_complete_schema(self):
        valid=[dict(step=0,x=0.,y=0.),dict(step=1,x=.001,y=1.)]
        for rows in ([valid[1],valid[0]],
                     [valid[0],dict(step=1,x=.001)],
                     [valid[0],dict(step=True,x=.001,y=1.)],
                     [valid[0],dict(step=1,x=.001,y=True)],
                     [valid[0],dict(valid[1],tangent=1.)]):
            with self.subTest(rows=rows),patch.object(study,'native',return_value=rows):
                with self.assertRaisesRegex(ValueError,'Native response'):
                    study.checked_native({'model':'Steel02'},[0.,.001])

    def test_fit_uses_training_prefix_and_preserves_initial_provenance(self):
        import copy
        from types import SimpleNamespace
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'measured.csv'
            source.write_text('x,y\n0,0\n0.001,1\n0.002,2\n0.003,3\n0.004,4\n0.005,5\n',encoding='utf-8')
            data=study.card('Steel02')
            data.update(citation='synthetic source',specimen_id='synthetic specimen',
                        measured_csv=str(source),fit_bounds={'b':[.001,.05]},
                        train_fraction=.5,provenance={'b':{'source':'initial example','basis':'illustrative'}})
            original=copy.deepcopy(data)
            calls=[]
            def native(card,x):
                calls.append(list(x))
                return [dict(step=i,x=v,y=v*1000) for i,v in enumerate(x)]
            def optimize(fun,initial,**kwargs):
                self.assertEqual(list(fun(initial)),[0.,0.,0.])
                return SimpleNamespace(success=True,message='synthetic',nfev=1,x=[.02])
            with patch.object(study,'native',side_effect=native),patch('scipy.optimize.least_squares',side_effect=optimize):
                report=study.run(data,root/'study')
            self.assertEqual([len(x) for x in calls],[3,6])
            self.assertEqual(data,original)
            self.assertEqual(report['input']['provenance']['b']['basis'],'FITTED_SAME_SPECIMEN_TRAINING')
            self.assertEqual(report['optimizer']['original_provenance']['b']['source'],'initial example')
            self.assertFalse(report['project_transfer_approved'])
            book=load_workbook(root/'study'/'Parameter_Study.xlsx',read_only=True,data_only=False)
            try:
                rows=list(book['Response'].values)
                self.assertEqual(rows[0],('step','x','y','measured_y','residual','Stress kN/m2'))
                self.assertEqual(rows[-1][-1],'=C7*1000')
                self.assertEqual(len(rows),7)
            finally:
                book.close()

    def test_failed_optimizer_does_not_publish_success_report(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'measured.csv'
            source.write_text('x,y\n0,0\n.001,1\n.002,2\n.003,3\n.004,4\n.005,5\n',encoding='utf-8')
            data=study.card('Steel02')
            data.update(citation='synthetic',specimen_id='test',measured_csv=str(source),
                        fit_bounds={'b':[.001,.05]},train_fraction=.5)
            with patch('scipy.optimize.least_squares',return_value=SimpleNamespace(success=False,message='failed')),patch.object(study,'native') as native:
                with self.assertRaisesRegex(RuntimeError,'optimizer failed'):
                    study.run(data,root/'study')
                native.assert_not_called()
            self.assertFalse((root/'study'/'report.json').exists())


    def test_native_causal_training_prefix_matches_complete_history(self):
        # Native component coupons, not project calibration. All automatic
        # fitting models use this causal sequential driver.
        for model in ('Concrete01','Concrete02','ConcreteCM','Steel02','SteelMPF','BRB'):
            with self.subTest(model=model):
                data=study.card(model)
                x=study.protocol(data)
                cut=len(x)*3//4
                full=study.checked_native(data,x)
                prefix=study.checked_native(data,x[:cut])
                self.assertEqual(prefix,full[:cut])

