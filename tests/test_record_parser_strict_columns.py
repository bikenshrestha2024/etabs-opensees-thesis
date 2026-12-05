"""Exercise the shared motion reader using temporary input files, not native analysis."""
import hashlib
import tempfile
import random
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

    def test_pinned_digest_validates_the_exact_parsed_bytes(self):
        original = b'\xef\xbb\xbfTime Step: .005 s\r\nTime(sec) Acc(g)\r\n0 0\r\n.005 .2\r\n'
        expected = hashlib.sha256(original).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'record.txt'
            path.write_bytes(original)
            self.assertEqual(_read_peer_text_record(path, expected_sha256=expected),
                             ([0., .2], .005, 'g'))
            path.write_bytes(original.replace(b'.2\r\n', b'.3\r\n'))
            self.assertEqual(_read_peer_text_record(path), ([0., .3], .005, 'g'))
            with self.assertRaisesRegex(ValueError, 'waveform SHA256.*expected'):
                _read_peer_text_record(path, expected_sha256=expected)

    def test_time_increment_screen_matches_original(self):
        # Exercise the production reader with both declared and inferred dt.
        rng = random.Random(1928)
        for i in range(200):
            dt = rng.choice([.00001, .001, .005, .01, .02])
            times = [j*dt for j in range(rng.randrange(3, 100))]
            if i % 3:
                j = rng.randrange(2, len(times))
                times[j] += rng.choice([-1., 1.]) * max(1e-8, dt*1e-5) * rng.choice([.5, 1., 2.])
            declared = i % 2 == 0
            effective_dt = dt if declared else times[1]-times[0]
            failing = next((j+1 for j in range(1, len(times))
                            if abs((times[j]-times[j-1])-effective_dt) >
                            max(1e-8, effective_dt*1e-5)), None)
            samples = [0.] + [rng.uniform(-1, 1) for _ in times[1:]]
            body = "".join(f"{t!r} {a!r}\n" for t, a in zip(times, samples))
            header = (f"Time Step: {dt!r} s\n" if declared else "") + "Time(sec) Acc(g)\n"
            with self.subTest(case=i, declared=declared, failing=failing):
                if failing is not None:
                    with self.assertRaisesRegex(ValueError, rf"Irregular time increment near sample {failing} in "):
                        self.parse(body, header=header)
                else:
                    self.assertEqual(self.parse(body, header=header),
                                     (samples, effective_dt, "g"))

    def test_overflow_dt_still_rejected_after_spacing_screen(self):
        with self.assertRaisesRegex(ValueError, "Invalid time interval or acceleration data"):
            self.parse("0 0\n.005 .2\n", header="Time Step: 1e999 s\nTime(sec) Acc(g)\n")
