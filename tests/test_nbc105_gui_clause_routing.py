"""The existing NBC settings UI must expose the ten canonical rule modules."""
import inspect
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from components.nbc105.dispatch import available_operations
from components.ui import nbc105_settings_panel
from components.nbc105 import clause_01_scope_definitions as part1


class NBCClauseGUIRouting(unittest.TestCase):
    def test_reference_viewer_exposes_canonical_calculator(self):
        source=inspect.getsource(nbc105_settings_panel.launch)
        self.assertIn("open_clause_calculator",source)
        self.assertIn("available_operations",source)
        self.assertIn("run_operation",source)
        self.assertIn("available_annex_operations",source)
        self.assertIn("run_annex_operation",source)
        self.assertIn("NBC clauses 1–10",source)
        self.assertEqual(set(available_operations()),set(range(1,11)))

    def test_part1_entries_use_printed_pages_and_preserve_legacy_scope_review(self):
        entries = part1.DEFINITIONS
        self.assertEqual(len(entries), 42)
        self.assertEqual(len({entry.term for entry in entries}), len(entries))
        self.assertEqual({entry.page for entry in entries}, {1, 2, 3, 4, 5})
        self.assertEqual(part1.pdf_page_for_printed(1), 22)
        self.assertEqual(part1.pdf_page_for_printed(9), 30)
        self.assertEqual(part1.scope_check('RC')['status'], 'IN_SCOPE')
        self.assertEqual(part1.scope_check('RC', in_nepal=False)['status'], 'OUTSIDE_GEOGRAPHIC_SCOPE')
        self.assertEqual(part1.scope_check('RC', in_nepal=True, structural_control=True)['status'],
                         'SPECIALIST_LITERATURE')
        self.assertEqual(part1.notation('Aw').printed_symbol, 'A_w')
        self.assertEqual(part1.notation('Ig').printed_symbol, 'I_g')

    def test_both_studios_open_same_model_independent_part1_module(self):
        from components.ui import nbc105_part1, opensees_studio_native as native

        self.assertEqual(native._ANALYSIS_ACTIONS[nbc105_part1.ACTION], nbc105_part1.TITLE)
        for edition in ('openseespy', 'tcl'):
            notice = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {'PySide6.QtWidgets': notice}), patch.object(native.subprocess, 'Popen') as run:
                native._open_gui_stage(Mock(), None, None, nbc105_part1.ACTION, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ['-m', nbc105_part1.__name__])

if __name__=="__main__":
    unittest.main()
