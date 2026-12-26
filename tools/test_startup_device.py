"""Startup contract tests. No NI driver, real runtime files, sleeps or hardware."""
import ctypes as C
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_startup_device as startup


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.clock = 0.0
        self.tick = 0
        self.files = {}
        self.names = b"Dev10, Dev1, Dev2"
        self.model = b"USB-6008"
        self.simulated = 0
        self.serial = 654321
        self.calls = []

        def mock_read(path, **kwargs):
            if path.name not in self.files:
                raise FileNotFoundError
            return self.files[path.name]

        def activate(target, name, **kwargs):
            guard = patch.object(target, name, **kwargs)
            mock = guard.start()
            self.addCleanup(guard.stop)
            return mock

        self.loader = activate(C, "WinDLL", create=True, side_effect=AssertionError("No real driver"))
        activate(Path, "read_text", new=mock_read)
        activate(startup, "time", new=Mock(
            time=lambda: 1700000000 + self.clock,
            monotonic=lambda: self.clock, sleep=self.advance,
        ))

    def driver(self):
        # Only the four metadata operations are available on this mock.
        class Driver:
            pass

        fake = Driver()
        for attr, value in (
            ("DAQmxGetSysDevNames", "names"), ("DAQmxGetDevProductType", "model"),
            ("DAQmxGetDevIsSimulated", "simulated"), ("DAQmxGetDevSerialNum", "serial"),
        ):
            def get(*args, attr=attr, value=value):
                self.calls.append(attr)
                if value != "names":
                    self.assertEqual(args[0], b"Dev1")
                    args = args[1:]
                if value in ("names", "model"):
                    self.assertEqual(len(args[0]), args[1])
                    args[0].value = getattr(self, value)
                else:
                    args[0]._obj.value = getattr(self, value)
                return 0

            setattr(fake, attr, Mock(side_effect=get))
        self.loader.side_effect = None
        self.loader.return_value = fake
        return fake

    def invoke(self, *args, status=0):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(startup.main(args), status)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertNotIn("654321", out.getvalue())
        if "--feedback" in args:
            self.loader.assert_not_called()
        return out.getvalue()

    def test_metadata_only(self):
        self.driver()
        self.invoke()
        self.loader.assert_called_once_with("nicaiu.dll", winmode=0x800)
        self.assertEqual(self.calls, ["DAQmxGetSysDevNames", "DAQmxGetDevProductType",
                                      "DAQmxGetDevIsSimulated"])

    def test_missing_or_simulated_or_wrong_model(self):
        self.driver()
        for attr, value in (("names", b"Dev10, Dev2"), ("model", b"USB-6008X"), ("simulated", 1)):
            with self.subTest(attr=attr), patch.object(self, attr, value):
                self.invoke(status=1)

    def test_serial_match_and_mismatch(self):
        self.driver()
        self.files["usb6008.local.json"] = json.dumps({"device_serial_number": self.serial})
        self.invoke()
        self.assertIn("DAQmxGetDevSerialNum", self.calls)
        self.serial += 1
        self.invoke(status=1)

    def test_no_daq_calls_with_bad_local_config(self):
        for invalid in ("{", "[]", '{"device_serial_number":true}', '{"device_serial_number":0}'):
            self.files["usb6008.local.json"] = invalid
            self.invoke(status=1)
        self.loader.assert_not_called()

    def test_missing_driver_and_metadata_error(self):
        self.loader.side_effect = OSError("654321")
        self.invoke(status=1)
        fake = self.driver()
        fake.DAQmxGetDevProductType.side_effect = lambda *_: -123
        self.assertIn("-123", self.invoke(status=1))

    def advance(self, duration):
        self.clock += duration
        self.tick += 1
        if hasattr(self, "on_tick"):
            self.on_tick()

    def publish(self, *, pid=4242, age=0.1, seq=None, fields=None, row=None, tsv=None):
        stamp = startup.time.time() - age
        n = self.tick + 1 if seq is None else seq
        latest = {"voltage_V": 1.5, "flow_sccm": 150.0, "sequence": n, "unix_time": stamp,
                  "daqmx_code": 0, **(row or {})}
        status = {"pid": pid, "channel": "Dev1/ai0", "model": "USB-6008", "read_only": True,
                  "configuration": "Differential AI0/AI4", "samples": [latest], **(fields or {})}
        self.files["mfc-feedback-status.json"] = json.dumps(status)
        self.files["mfc-feedback.tsv"] = tsv or f"1.5\t{stamp + startup.NI_EPOCH:.17g}\t0\t{n}\n"

    def test_feedback_starts_late_and_advances_with_stable_voltage(self):
        self.files["mfc-feedback-status.json"] = "{"
        self.on_tick = self.publish
        self.invoke("--feedback", "--pid", "4242")
        self.assertEqual(self.tick, 2)

    def test_stalled_or_missing_feedback_expires(self):
        for source in ("missing", "static", "frozen sequence", "changing process"):
            self.files.clear()
            self.on_tick = lambda: None
            if source == "static":
                self.publish()
            elif source == "frozen sequence":
                self.on_tick = lambda: self.publish(seq=1)
            elif source == "changing process":
                self.on_tick = lambda: self.publish(pid=4242 + self.tick)
            before = self.clock
            with self.subTest(source=source):
                self.invoke("--feedback", status=1)
                self.assertAlmostEqual(self.clock - before, 8)

    def test_fixed_timestamps_cannot_pass(self):
        fixed = startup.time.time()
        self.on_tick = lambda: self.publish(row={"unix_time": fixed})
        self.invoke("--feedback", status=1)
        fixed = startup.time.time() + startup.NI_EPOCH
        self.on_tick = lambda: self.publish(tsv=f"1.5\t{fixed}\t0\t{self.tick+1}")
        self.invoke("--feedback", status=1)

    def test_reject_bad_identity_status_and_measurements(self):
        for change in (
            {"pid": 7}, {"pid": True}, {"age": 6}, {"age": -1},
            {"fields": {"model": "USB-6009"}}, {"fields": {"channel": "Dev2/ai0"}},
            {"fields": {"read_only": False}}, {"fields": {"configuration": "RSE"}},
            {"fields": {"error": "654321"}}, {"fields": {"samples": []}},
            {"row": {"sequence": 0}}, {"row": {"daqmx_code": -1}},
            {"row": {"flow_sccm": float("nan")}}, {"row": {"voltage_V": 1.6}},
            {"row": {"unix_time": float("inf")}}, {"tsv": "malformed"},
        ):
            with self.subTest(change=change):
                self.publish(**change)
                with self.assertRaises((startup.CheckFailed, ValueError)):
                    startup.read_sample(4242)

    def test_reject_stale_or_mismatched_tsv(self):
        now = startup.time.time() + startup.NI_EPOCH
        for tsv in (f"1.5\t{now-7}\t0\t1", f"1.5\t{now}\t-1\t1",
                    f"1.5\t{now}\t0\t2", f"NaN\t{now}\t0\t1"):
            with self.subTest(tsv=tsv):
                self.publish(tsv=tsv)
                with self.assertRaises(startup.CheckFailed):
                    startup.read_sample(4242)


if __name__ == "__main__":
    unittest.main()
