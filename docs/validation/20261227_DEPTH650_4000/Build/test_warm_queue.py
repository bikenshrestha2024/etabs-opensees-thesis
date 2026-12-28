"""Offline tests for the one-time Depth650 dispatcher change. No analyses start."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

import warm_queue as warm


class Admission(TestCase):
    def setUp(self):
        self.jobs = [dict(name=f"M{i % 7}", root=Path("."), model_sha256=str(i),
                          plan={"level": "NONLINEAR_RC", "reinforcement": "DESIGNED"},
                          process=SimpleNamespace(pid=100 + i, returncode=None)) for i in range(10)]
        self.q = warm.WarmDispatch(self.jobs[:7])
        self.q.active = self.jobs[3:7]
        self.q.finished = self.jobs[:3]
        for job in self.q.finished:
            job["process"].returncode = 0
        self.q.started = 7
        self.q.add(self.jobs[7:], 4)
        self.control = dict(batch=warm.BATCH, workers=5)
        self.enterContext(patch.object(warm.study, "read", return_value=self.control))
        self.real_cached = warm.all_cached
        self.cached = self.enterContext(patch.object(warm, "all_cached", return_value=True))
        self.base = self.enterContext(patch.object(warm.Dispatch, "_room", return_value=True))
        self.real_remaining = warm.remaining
        self.free = self.enterContext(patch.object(warm, "remaining", return_value=(4, 5)))
        self.folder = self.enterContext(patch.object(warm, "FOLDER"))
        (self.folder / "STOP").exists.return_value = False
        self.now = self.enterContext(patch.object(warm.time, "monotonic", return_value=1000))
        self.progress = self.enterContext(patch.object(warm, "live_time", side_effect=lambda j: self.now.return_value / 1000))

    def try_start(self, seconds=5):
        self.now.return_value += seconds
        return self.q._room(self.q.waiting[0])

    def observe(self, seconds):
        for _ in range(seconds // 5):
            self.assertFalse(self.try_start())

    def test_cap_and_incomplete_setup(self):
        self.control.update(workers=4)
        self.observe(130)
        self.control.update(workers=5)
        self.q.started = 6
        self.observe(130)
        self.q.started = 7
        self.cached.return_value = False
        self.observe(130)
        self.assertEqual(self.q.workers, 4)
        self.cached.return_value = True
        self.observe(120)
        self.assertTrue(self.try_start())
        self.assertEqual(self.q.workers, 5)

    def test_six_needs_explicit_opt_in_and_five_stable_workers(self):
        self.control.update(workers=6)
        self.observe(120)
        self.assertTrue(self.try_start())
        self.assertEqual(self.q.workers, 5)
        self.q.active.append(self.q.waiting.pop(0))
        self.observe(330)
        self.control.update(allow_six=True)
        self.observe(300)
        self.assertTrue(self.try_start())
        self.assertEqual(self.q.workers, 6)
        self.control.update(workers=3)
        self.assertFalse(self.try_start())
        self.assertEqual(self.q.workers, 3)
        self.assertEqual(len(self.q.active), 5)

    def test_low_physical_or_commit_resets_and_no_catch_up_after_sleep(self):
        for value in [(2.49, 20), (10, 2.99), None]:
            self.observe(115)
            self.free.return_value = value
            self.assertFalse(self.try_start())
            self.free.return_value = (4, 5)
        self.assertFalse(self.try_start(600))
        self.observe(115)
        self.assertTrue(self.try_start())

    def test_failure_or_pause_blocks_growth(self):
        self.q.finished[0]["process"].returncode = 1
        self.observe(130)
        self.q.finished[0]["process"].returncode = 0
        self.progress.side_effect = ValueError("paused")
        self.observe(130)
        self.progress.side_effect = lambda j: 0.5
        self.observe(130)

    def test_original_dispatch_checks_and_invalid_control(self):
        self.base.return_value = False
        self.observe(130)
        self.assertTrue(self.base.called)
        self.base.return_value = True
        self.control.update(batch="another")
        self.observe(130)
        self.control.update(batch=warm.BATCH, workers=True)
        self.observe(130)
        self.control.update(workers=7)
        self.observe(130)

    def test_invalidated_cache_or_changed_workers_during_sampling(self):
        self.observe(120)
        self.cached.return_value = False
        self.assertFalse(self.try_start())
        self.cached.return_value = True
        self.observe(120)
        self.q.active[0]["process"].pid += 10
        self.assertFalse(self.try_start())

    def test_ordinary_refill_still_obeys_original_guard(self):
        self.q.active.pop()
        self.base.return_value = False
        self.assertFalse(self.try_start())
        self.base.return_value = True
        self.assertTrue(self.try_start())
        self.assertEqual(self.q.workers, 4)

    def test_reserve_includes_growth(self):
        process = Mock()
        process.memory_info.return_value.rss = 2 * warm.GIB
        process.memory_info.return_value.private = 2.75 * warm.GIB
        with patch.object(warm.psutil, "Process", return_value=process), \
             patch.object(warm.psutil, "virtual_memory", return_value=SimpleNamespace(available=7 * warm.GIB)), \
             patch.object(warm, "commit_free", return_value=8 * warm.GIB):
            self.assertEqual(self.real_remaining(self.jobs[7], self.q.active), (2.5, 4))

    def test_stop_during_warm_checks(self):
        self.observe(120)
        (self.folder / "STOP").exists.return_value = True
        self.assertFalse(self.try_start())

    def test_missing_reordered_or_incomplete_caches(self):
        with patch.object(warm.study.runner, "coupling_demand_saved", return_value=True), \
             patch.object(warm.depth650_cache, "ready", side_effect=lambda j: j["name"] != "M6"):
            self.assertFalse(self.real_cached(self.jobs[:6]))
            self.assertFalse(self.real_cached(self.jobs[1:8]))
            self.assertFalse(self.real_cached(self.jobs[:7]))


class Handoff(TestCase):
    def setUp(self):
        self.folder = self.enterContext(patch.object(warm, "FOLDER"))
        (self.folder / "STOP").exists.return_value = False

    def test_confirm_refuses_concurrent_dispatch_changes_or_exit(self):
        old = Mock()
        queue = Mock()
        proc = Mock()
        queue.active = [{"process": proc}]
        state = dict(status="RUNNING", jobs=["M0"], workers=4)
        with patch.object(warm.study, "read", return_value=state) as read, \
             patch.object(warm, "manifest"), patch.object(warm.gui, "job_command", return_value=["expected"]):
            old.is_running.return_value = True
            with self.assertRaises(ValueError):
                warm.confirm(old, queue, state)
            old.is_running.return_value = False
            read.return_value = dict(state, jobs=["M0", "M1"])
            with self.assertRaises(ValueError):
                warm.confirm(old, queue, state)
            read.return_value = state
            proc.poll.return_value = 0
            with self.assertRaises(ValueError):
                warm.confirm(old, queue, state)
            proc.poll.return_value = None
            proc.process.cmdline.return_value = ["changed"]
            with self.assertRaises(ValueError):
                warm.confirm(old, queue, state)
            proc.process.cmdline.return_value = ["expected"]
            warm.confirm(old, queue, state)
            (self.folder / "STOP").exists.return_value = True
            with self.assertRaises(ValueError):
                warm.confirm(old, queue, state)

    def test_after_windows_only_when_studio_finishes(self):
        old = Mock()
        queue = Mock(active=[])
        with patch.object(warm, "prepare", return_value=(queue, {})), \
             patch.object(warm.psutil, "Process", return_value=old), \
             patch.object(warm, "exclusive"), patch.object(warm, "atomic_json"), \
             patch.object(warm, "confirm"), patch("after_windows.evaluate") as evaluate, \
             patch.object(warm.gui, "_drive_queue", side_effect=[("STOPPED", None), ("FINISHED", None)]) as drive:
            warm.standby(33416, True)
            evaluate.assert_not_called()
            warm.standby(33416, True)
            evaluate.assert_called_once_with(warm.BATCH)
            drive.assert_called_with(warm.FOLDER, queue, 4, 5., adopted=True)
            old.terminate.assert_not_called()

    def test_default_is_read_only(self):
        old = Mock()
        queue = Mock(active=[])
        with patch.object(warm, "prepare", return_value=(queue, {})), \
             patch.object(warm.psutil, "Process", return_value=old), \
             patch.object(warm, "exclusive") as exclusive, \
             patch.object(warm.gui, "_drive_queue") as drive:
            warm.standby(33416, False)
            exclusive.assert_not_called()
            old.wait.assert_not_called()
            drive.assert_not_called()

    def test_timeout_never_starts_or_stops_anything(self):
        old = Mock()
        old.wait.side_effect = warm.psutil.TimeoutExpired(240)
        queue = Mock(active=[])
        with patch.object(warm, "prepare", return_value=(queue, {})), \
             patch.object(warm.psutil, "Process", return_value=old), \
             patch.object(warm, "exclusive"), patch.object(warm, "atomic_json"), \
             patch.object(warm.gui, "_drive_queue") as drive:
            warm.standby(33416, True)
            old.wait.assert_called_once()
            old.terminate.assert_not_called()
            drive.assert_not_called()
            queue.stop.assert_not_called()


if __name__ == "__main__":
    main()
