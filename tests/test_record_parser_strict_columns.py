"""Exercise the shared motion reader using temporary input files, not native analysis."""
import tempfile
import unittest
from pathlib import Path
from components.inputs.records import _read_peer_text_record


class RecordParserTests(unittest.TestCase):
    def parse(self, body, header='Time Step: .005 s\nTime(sec) Acc(g)\n', suffix='.txt'):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/('record'+suffix)
            path.write_text(header+body,encoding='utf8')
            return _read_peer_text_record(path)

    def test_malformed_two_column_samples_rejected(self):
        for row in ('0.005 0.2oops', '0.005 nan 0.2', '0.005 0.2 99', 'comment', '0.005'):
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    self.parse('0 0\n'+row+'\n0.005 0.2\n' if row in ('comment','0.005') else '0 0\n'+row+'\n')

    def test_numeric_header_not_included_and_scientific_dt(self):
        self.assertEqual(self.parse('0 0\n.005 .2\n',header='Record 2020 7\nTime Step: 5e-3 s\nTime(sec) Acc(g)\n'),([0.,.2],.005,'g'))

    def test_valid_two_columns_and_at2(self):
        self.assertEqual(self.parse('0 0\n.005 -2e-1\n'),([0.,-.2],.005,'g'))
        self.assertEqual(self.parse('0 0.1 -0.1\n',header='PEER acceleration in units of g\nNPTS=3, DT=.005\n',suffix='.AT2'),([0.,.1,-.1],.005,'g'))
