"""Shared AT2 input integrity; temporary files are software tests, not native evidence."""
import tempfile
import unittest
from pathlib import Path
from components.inputs.records import _read_peer_text_record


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


if __name__ == '__main__':
    unittest.main()
