"""Fast local admission checks. Synthetic data only, no OpenSees import or analysis."""
import json
from pathlib import Path
import tempfile
import unittest

import worker48 as subject


class Safety(unittest.TestCase):
    def test_distinct_studies(self):
        for name in ('nonlinear_run.py','proxy47.py','nonlinear_demand.py','run_trials.py',
                     'm5_batch.py','continuation.py','other.py','runner.py','worker48.py'):
            with self.subTest(name=name):
                self.assertTrue(subject.collision(['python.exe',name]))
        self.assertTrue(subject.collision(['python.exe','C:/Work/OutriggerBeams/T1/Engine/unknown.py']))
        self.assertTrue(subject.collision(['python.exe','-m','components.model.headless_stage_runs']))
        self.assertFalse(subject.collision(['pythonw.exe','results_archive.py','watch']))

    def test_resources(self):
        job={'plan':dict(duration_s=12.5,dt_s=.0025)}
        sample=dict(workers=[],elastic={},C36=[],disk=25,ram=8,commit=7)
        subject.headroom(job,sample)
        for key,low in [('workers',[35760]),('elastic',{'123':[456]}),('C36',[2456]),('disk',18.5),
                        ('ram',5),('commit',6)]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                subject.headroom(job,{**sample,key:low})

    def test_existing_reservation(self):
        with tempfile.TemporaryDirectory(dir=subject.HERE) as tmp:
            f=Path(tmp).resolve()
            with self.assertRaises(ValueError):
                subject.prior_done(f)
            p=f/'run'
            p.mkdir()
            data=p/'Completed.json'
            data.write_bytes(b'{}')
            target=f/'Finished.json'
            meta=dict(run='run',completed_sha256=subject.sha(data),gate=dict(status='TRUNCATED_DIAGNOSTIC',
                full_record_completed=False,time_monotonic=True,accepted_channels_finite=True,accepted_states=100))
            target.write_text(json.dumps(meta))
            subject.prior_done(f)
            data.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                subject.prior_done(f)

    def test_no_proxy_from_partial_evidence(self):
        for label in 'AB':
            if label in subject.REVIEWED:
                self.assertEqual(subject.sha(subject.PROXY/label/'Verified.json'),subject.REVIEWED[label])
            else:
                with self.assertRaises(KeyError):
                    subject.REVIEWED[label]

    def test_native_guard_identity(self):
        self.assertEqual(subject.sha(subject.AD/'pair47.py'),subject.PAIR_PIN)
        for label in 'AB':
            path=subject.AD/('Preflight'+label+'.json')
            self.assertEqual(subject.sha(path),subject.PREFLIGHT[label])
            receipt=json.loads(path.read_bytes())
            self.assertFalse(receipt['enable'])
            self.assertEqual(len(receipt['handoff']),19)


if __name__=='__main__':
    unittest.main()
