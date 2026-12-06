from types import SimpleNamespace
from unittest.mock import Mock, patch

from components.equivalent_static.calculation_and_gui import ESMGui


def field(value):
    var = Mock()
    var.get.return_value = value
    return var


def test_refresh_reads_both_periods_using_reviewed_areas_and_live_settings(tmp_path):
    ledger = tmp_path / 'story.csv'
    ledger.write_text('story\n', encoding='utf-8')
    settings = {'soil_type': 'C'}
    reference = {'settings': settings, 'story_weights_sha256': 'story-hash'}
    gui = SimpleNamespace(
        export_dir=tmp_path, state=field('ULS'), path=field(str(ledger)),
        awx=field('2.07317451524'), awy=field('2.20308033241'),
        period_factor=field('1.25'),
        support_case_var=field('PHYSICAL_32'), seismic_mass_policy=field('SOURCE_DISTRIBUTED'),
        rayleigh_tx=field(''), rayleigh_ty=field(''), _empirical_esm_settings=lambda: settings,
        project_input_audit={'values': {'awx': 0.58, 'awy': 0.72}, 'audit': [],
                             'notes': ['Saved ULS Rayleigh results are stale.', 'Wall opening review']},
    )

    def validated(folder, state, values, audit, notes, **checks):
        assert values == {'awx': '2.07317451524', 'awy': '2.20308033241'}
        assert checks == {'selected_ledger': ledger, 'expected_settings': settings,
                          'support_case': 'PHYSICAL_32', 'mass_policy': 'SOURCE_DISTRIBUTED'}
        assert (folder, state) == (tmp_path, 'ULS')
        values.update(rayleigh_tx=1.70312988755, rayleigh_ty=2.40099969585,
                      rayleigh_empirical_reference=reference)
        return True

    with patch('components.inputs.project_workbooks.read_verified_rayleigh', side_effect=validated):
        assert ESMGui._refresh_saved_rayleigh(gui)
    gui.rayleigh_tx.set.assert_called_once_with('1.70312988755')
    gui.rayleigh_ty.set.assert_called_once_with('2.40099969585')
    assert gui.project_input_audit['values']['rayleigh_empirical_reference'] is reference
    assert gui.project_input_audit['notes'] == ['Wall opening review']


def export_gui(ledger, x='', y=''):
    gui=ESMGui.__new__(ESMGui)
    gui.esm_module=field('OpenSees Direct Equivalent Static')
    gui.direction=field('Both X/Y')
    gui.rayleigh_tx=field(x)
    gui.rayleigh_ty=field(y)
    gui.use_workbook_periods=field(False)
    gui.awx=field('2.07317451524')
    gui.awy=field('2.20308033241')
    gui.path=field(str(ledger))
    gui.period_factor=field('1.25')
    gui._apply_reviewed_wall_policy=Mock()
    gui._refresh_saved_rayleigh=Mock(return_value=False)
    gui._run_rayleigh=Mock()
    gui._calculate_axis=Mock(return_value=True)
    gui._auto_bundle_seismic_review=Mock()
    gui._esm_export_selection=Mock(return_value=('Both X/Y',))
    gui.status=field('')
    gui.run_button=Mock()
    return gui


def test_export_rechecks_saved_periods_before_using_preliminary_solver(tmp_path):
    gui=export_gui(tmp_path/'story.csv')
    with patch('components.equivalent_static.calculation_and_gui.messagebox.showerror') as show_error:
        gui._calculate()
    show_error.assert_not_called()
    gui._refresh_saved_rayleigh.assert_called_once_with()
    gui._run_rayleigh.assert_called_once()
    gui._calculate_axis.assert_not_called()
    assert gui.last_runners == []


def test_stale_populated_pair_is_recomputed_before_either_axis_is_written(tmp_path):
    from hashlib import sha256

    ledger=tmp_path/'story.csv'
    ledger.write_bytes(b'assembled weights')
    gui=export_gui(ledger,'1.7031298840937932','2.400999713846615')
    seed={'soil_type':'B','r_mu':3.0,'omega_u':1.3,'omega_s':1.15}
    current={'soil_type':'C','r_mu':3.5,'omega_u':1.4,'omega_s':1.2}
    gui._empirical_esm_settings=Mock(return_value=current)
    proof={'story_weights_sha256':sha256(ledger.read_bytes()).hexdigest(), 'settings':seed,
           'X':{'rayleigh_period_s':float(gui.rayleigh_tx.get()),'Aw_m2':float(gui.awx.get())},
           'Y':{'rayleigh_period_s':float(gui.rayleigh_ty.get()),'Aw_m2':float(gui.awy.get())}}
    gui.project_input_audit={'values':{'rayleigh_empirical_reference':proof}}
    gui._calculate()
    gui._calculate_axis.assert_not_called()
    gui._run_rayleigh.assert_called_once()
    completion=gui._run_rayleigh.call_args.kwargs['after_verified']
    proof['settings']=current  # Verified completion publishes the newly matched seed.
    completion()
    assert gui._calculate_axis.call_count==2
    gui._auto_bundle_seismic_review.assert_called_once_with()
    gui._run_rayleigh.assert_called_once()


def test_verified_completion_with_changed_export_selection_does_not_write_cases(tmp_path):
    gui=export_gui(tmp_path/'story.csv')
    gui._calculate()
    completion=gui._run_rayleigh.call_args.kwargs['after_verified']
    gui._esm_export_selection.return_value=('X',)
    completion()
    gui._calculate_axis.assert_not_called()
    gui.status.set.assert_called_with('Rayleigh results saved. Export selections changed while it was running.')
