"""Offline monitor startup checks using a fake VI, application and clock."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import start_monitor as monitor


ROOT = Path(__file__).resolve().parents[1]
MAIN = str(ROOT / "project" / "CVD_Control.vi")
SNAPSHOT = str(ROOT / "runtime" / "mfc-feedback.tsv")


class FakePanel:
    """LabVIEW stand-in. No COM object, process lookup or driver is used."""

    def __init__(self):
        self.Path = MAIN
        self.FPWinTitle = "CVD Control | Version 2.0"
        self.FPWinOpen = False
        self.ExecState = 1
        self.values = {
            "MFC feedback snapshot": SNAPSHOT,
            "Log file": str(ROOT / "logs" / "cvd.csv"),
            "Allow hardware writes": False,
            "Connect hardware before Run": False,
            "Hardware writes attempted": 0,
            "Log data": False,
            "Synchronize zones": False,
        }
        self.after_run = {}
        self.frozen = set()
        self.GetControlValue = Mock(side_effect=lambda key: self.values.get(key, False))
        self.SetControlValue = Mock(side_effect=self.values.__setitem__)
        self.Run = Mock(side_effect=self.start)
        self.Abort = Mock(side_effect=AssertionError("Never abort a VI in a startup check."))

    def start(self, wait_for_return):
        self.start_values = self.values.copy()
        self.ExecState = 2
        self.values.update({"Transport mode": "HARDWARE", "MFC feedback healthy": True})
        for side in ("Left", "Right"):
            self.values[side + " OPC healthy"] = True
            self.values[side + " temperature C"] = 20.125
            self.values["PV freshness ms " + side] = 125.0
            self.values["PV sample tick " + side] = 1000
        self.values.update(self.after_run)

    def advance(self):
        for side in ("Left", "Right"):
            if side not in self.frozen and self.ExecState == 2:
                self.values["PV sample tick " + side] += 100


class StartupMonitorTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.clock = Mock(monotonic=lambda: self.now, sleep=Mock(side_effect=self.sleep))
        guard = patch.object(monitor, "time", self.clock)
        guard.start()
        self.addCleanup(guard.stop)
        self.reset_panel()

    def reset_panel(self):
        self.panel = FakePanel()
        self.app = Mock(ApplicationDirectory=r"C:\Program Files (x86)\National Instruments\LabVIEW 2026")
        self.app.GetVIReference.return_value = self.panel

    def sleep(self, seconds):
        self.assertGreater(seconds, 0)
        self.now += seconds
        self.assertLess(self.now, 120, "Startup polling must have a deadline.")
        self.panel.advance()

    def start(self):
        return monitor.start_panel(self.app, ROOT, timeout=1.5)

    def assert_untouched(self):
        self.panel.SetControlValue.assert_not_called()
        self.panel.Run.assert_not_called()
        self.panel.Abort.assert_not_called()

    def test_stopped_vi_starts_read_only_and_waits_for_both_ticks(self):
        self.panel.values.update({"Allow hardware writes": True, "Log data": True,
                                  "Synchronize zones": True, "MFC feedback snapshot": "old.tsv"})
        result = self.start()
        self.assertIsInstance(result, str)
        self.assertTrue(result.strip())
        self.app.GetVIReference.assert_called_once_with(MAIN, "", 0)
        self.panel.Run.assert_called_once_with(True)
        self.assertTrue(self.panel.start_values["Connect hardware before Run"])
        self.assertFalse(self.panel.start_values["Allow hardware writes"])
        self.assertEqual(self.panel.start_values["MFC feedback snapshot"], SNAPSHOT)
        self.assertFalse(self.panel.start_values["Log data"])
        self.assertFalse(self.panel.start_values["Synchronize zones"])
        self.assertTrue(self.panel.FPWinOpen)
        self.assertTrue(all(call.args[0] not in monitor.COMMANDS
                            for call in self.panel.SetControlValue.call_args_list))
        self.assertGreater(self.clock.sleep.call_count, 0)
        self.panel.Abort.assert_not_called()

    def test_running_or_paused_duplicate_is_left_alone(self):
        for state in (2, 3):
            with self.subTest(state=state):
                self.reset_panel()
                self.panel.ExecState = state
                self.panel.values["Allow hardware writes"] = True
                self.assertIsInstance(self.start(), str)
                self.assert_untouched()
                self.assertFalse(self.panel.FPWinOpen)

    def test_pending_requests_and_latched_commands_block_start(self):
        for key in ("Worker busy", "Pending commands", *monitor.COMMANDS):
            with self.subTest(key=key):
                self.reset_panel()
                self.panel.values[key] = True
                with self.assertRaises(RuntimeError):
                    self.start()
                self.assert_untouched()

    def test_reject_if_disarming_cannot_be_verified(self):
        def reject_disarm(key, value):
            self.panel.values[key] = True if key == "Allow hardware writes" else value

        self.panel.SetControlValue.side_effect = reject_disarm
        with self.assertRaises(RuntimeError):
            self.start()
        self.panel.Run.assert_not_called()

    def test_recheck_commands_before_running(self):
        def pending(key, value):
            self.panel.values[key] = value
            self.panel.values["Send valve"] = True

        self.panel.SetControlValue.side_effect = pending
        with self.assertRaises(RuntimeError):
            self.start()
        self.panel.Run.assert_not_called()

    def test_if_vi_stops_mid_startup_never_restart_it(self):
        self.clock.sleep.side_effect = lambda _: setattr(self.panel, "ExecState", 1)
        with self.assertRaises(RuntimeError):
            self.start()
        self.panel.Run.assert_called_once_with(True)
        self.panel.Abort.assert_not_called()

    def test_broken_or_wrong_copy_is_never_run(self):
        for key, value in (("ExecState", 0), ("Path", str(ROOT / "other" / "CVD_Control.vi")),
                           ("FPWinTitle", "CVD Control | Version 1.2")):
            with self.subTest(key=key):
                self.reset_panel()
                setattr(self.panel, key, value)
                with self.assertRaises(RuntimeError):
                    self.start()
                self.assert_untouched()

    def test_wrong_labview_instance_is_rejected(self):
        self.app.ApplicationDirectory = r"C:\Program Files\National Instruments\LabVIEW 2025"
        with self.assertRaises(RuntimeError):
            self.start()
        self.app.GetVIReference.assert_not_called()
        self.assert_untouched()

    def test_one_frozen_zone_times_out_even_if_temperatures_look_valid(self):
        for side in ("Left", "Right"):
            with self.subTest(side=side):
                self.reset_panel()
                self.panel.frozen.add(side)
                before = self.now
                with self.assertRaises(RuntimeError):
                    self.start()
                self.assertGreaterEqual(self.now - before, 1.5)
                self.assertLess(self.now - before, 2.5)
                self.panel.Run.assert_called_once_with(True)
                self.panel.Abort.assert_not_called()

    def test_failed_readback_does_not_report_success_or_retry_run(self):
        for key, value in (
            ("Transport mode", "OFFLINE / MOCK"), ("MFC feedback healthy", False),
            ("Left OPC healthy", False), ("Right OPC healthy", False),
            ("Left temperature C", float("nan")), ("Right temperature C", float("inf")),
            ("PV freshness ms Left", 5001), ("PV freshness ms Right", float("nan")),
            ("Allow hardware writes", True), ("Hardware writes attempted", 1),
        ):
            with self.subTest(key=key, value=value):
                self.reset_panel()
                self.panel.after_run[key] = value
                with self.assertRaises(RuntimeError):
                    self.start()
                self.panel.Run.assert_called_once_with(True)
                self.panel.Abort.assert_not_called()


if __name__ == "__main__":
    unittest.main()
