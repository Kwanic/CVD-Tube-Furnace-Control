"""Offline contract and control tests. All drivers, commands and prompts are fakes."""
import ctypes as C
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mfc_feedback_acquire as feedback
import usb6008_config as cfg
import valve_command as valve


def fixture():
    # Arbitrary test-only units and spans. No hardware or file defaults.
    return {
        "device_serial_number": 112233,
        "pressure": {
            "enabled": True, "model": "test sensor", "channel": "Dev1/ai1",
            "wiring_and_calibration_verified": True,
            "voltage_low_V": 1, "voltage_high_V": 3,
            "pressure_at_low": -2, "pressure_at_high": 8,
            "unit": "uTest", "reference": "gauge",
        },
        "valve": {
            "enabled": True, "model": "test actuator", "channel": "Dev1/ao0",
            "voltage_input_and_wiring_verified": True, "startup_and_signal_loss_verified": True,
            "command_min_V": 0.5, "command_max_V": 3.5,
        },
    }


class Driver:
    """DAQmx call recorder with in-memory return buffers and no NI imports."""
    def __init__(self, *, serial=112233, simulated=0, write_code=0):
        def assign(ref, value):
            ref._obj.value = value
            return 0

        def read_pair(task, count, timeout, layout, values, size, read, reserved):
            assert count == 1 and size == 2
            values[0], values[1] = 0.125, 2.0
            return assign(read, 1)

        self.DAQmxCreateTask = Mock(side_effect=lambda name, ref: assign(ref, 1234))
        self.DAQmxClearTask = Mock(return_value=0)
        self.DAQmxGetDevProductType = Mock(side_effect=lambda device, buf, n: setattr(buf, "value", b"USB-6008") or 0)
        self.DAQmxGetDevSerialNum = Mock(side_effect=lambda device, ref: assign(ref, serial))
        self.DAQmxGetDevIsSimulated = Mock(side_effect=lambda device, ref: assign(ref, simulated))
        self.DAQmxGetExtendedErrorInfo = Mock(return_value=0)
        self.DAQmxCreateAIVoltageChan = Mock(return_value=0)
        self.DAQmxCreateAOVoltageChan = Mock(return_value=0)
        self.DAQmxReadAnalogScalarF64 = Mock(side_effect=lambda task, timeout, ref, reserved: assign(ref, 0.125))
        self.DAQmxReadAnalogF64 = Mock(side_effect=read_pair)
        self.DAQmxWriteAnalogScalarF64 = Mock(return_value=write_code)


class OfflineTests(unittest.TestCase):
    def setUp(self):
        dll_guard = patch.object(C, "WinDLL", create=True, side_effect=AssertionError("No drivers in tests"))
        self.no_dll = dll_guard.start()
        self.addCleanup(dll_guard.stop)
        self.addCleanup(self.no_dll.assert_not_called)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.path = self.work / "synthetic.json"
        self.data = fixture()
        self.save()
        self.pressure = cfg.pressure_settings(self.path)
        self.valve = cfg.valve_settings(self.path)

    def save(self):
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def test_project_template_and_missing_file_disabled(self):
        for path in (self.work / "missing", cfg.SETTINGS.with_name("usb6008.example.json")):
            for reader in (cfg.pressure_settings, cfg.valve_settings):
                with self.assertRaises(cfg.NotConfigured):
                    reader(path)

    def test_reject_bad_config(self):
        for section, field, bad in (
            ("pressure", "channel", "Dev1/ai0"), ("pressure", "channel", "Dev1/ai4"),
            ("pressure", "voltage_low_V", 3), ("pressure", "voltage_high_V", 12),
            ("pressure", "reference", "absolute"), ("pressure", "unit", "bad\tunit"),
            ("pressure", "wiring_and_calibration_verified", False),
            ("valve", "channel", "Dev1/ao1"), ("valve", "channel", "Dev2/ao0"),
            ("valve", "command_max_V", 6), ("valve", "command_min_V", float("nan")),
            ("valve", "voltage_input_and_wiring_verified", 1),
            ("valve", "startup_and_signal_loss_verified", False),
        ):
            self.data = fixture()
            self.data[section][field] = bad
            self.save()
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                (cfg.valve_settings if section == "valve" else cfg.pressure_settings)(self.path)

    def test_pressure_endpoint_and_row_contract(self):
        self.assertEqual([self.pressure.convert(v) for v in (1, 2, 3)], [-2, 3, 8])
        self.assertEqual(feedback.pressure_row(self.pressure, 2, 0, 13, 100), "3\t100\t0\t13\tuTest (gauge)")
        for volts in (float("nan"), float("inf"), 0.99, 3.01):
            self.assertEqual(feedback.pressure_row(self.pressure, volts, 0, 13, 100),
                             "nan\t100\t-600803\t13\tuTest (gauge)")
        self.assertEqual(feedback.pressure_row(None, None, cfg.DISABLED, 0, 100),
                         "nan\t100\t-600801\t0\tunconfigured")

    def test_mfc_only_preserves_scalar(self):
        drv = Driver()
        inp = feedback.InputReader(dll=drv)
        with patch.object(cfg, "pressure_settings", side_effect=cfg.NotConfigured("disabled")):
            self.assertEqual(feedback.open_channels(inp)[:2], (None, cfg.DISABLED))
        self.assertEqual(inp.read(), (0.125, 0, None))
        inp.close()
        self.assertEqual(drv.DAQmxCreateAIVoltageChan.call_args.args[1], b"Dev1/ai0")
        drv.DAQmxReadAnalogF64.assert_not_called()
        drv.DAQmxWriteAnalogScalarF64.assert_not_called()

    def test_shared_task_and_separate_snapshots(self):
        drv = Driver()
        reader = feedback.InputReader(drv)
        with patch.object(cfg, "pressure_settings", return_value=self.pressure), \
                patch.object(feedback, "DATA", self.work), patch.object(feedback, "InputReader", return_value=reader), \
                patch.object(sys, "argv", ["fixture.py", "--samples", "1"]), patch("builtins.print"):
            self.assertEqual(feedback.main(), 0)
        drv.DAQmxCreateTask.assert_called_once()
        self.assertEqual([c.args[1] for c in drv.DAQmxCreateAIVoltageChan.call_args_list],
                         [b"Dev1/ai0", b"Dev1/ai1"])
        drv.DAQmxReadAnalogF64.assert_called_once()
        drv.DAQmxClearTask.assert_called_once()
        drv.DAQmxWriteAnalogScalarF64.assert_not_called()
        mfc = (self.work / "mfc-feedback.tsv").read_bytes().split(b"\t")
        pressure = (self.work / "pressure-feedback.tsv").read_bytes().split(b"\t")
        self.assertEqual(mfc[0], b"0.125")
        self.assertEqual(len(mfc), 4)
        self.assertEqual(pressure[0], b"3")
        self.assertEqual(pressure[2:], [b"0", b"1", b"uTest (gauge)"])
        self.assertLess(abs(float(mfc[1]) - float(pressure[1])), 1.0)
        status = json.loads((self.work / "mfc-feedback-status.json").read_text())
        self.assertEqual(status["samples"][0]["flow_sccm"], 12.5)

    def test_fault_on_second_channel_restores_mfc(self):
        drv = Driver()
        drv.DAQmxCreateAIVoltageChan.side_effect = [0, -109, 0]
        reader = feedback.InputReader(drv)
        with patch.object(cfg, "pressure_settings", return_value=self.pressure):
            self.assertEqual(feedback.open_channels(reader)[:2], (None, -109))
        self.assertEqual(reader.read(), (0.125, 0, None))
        reader.close()
        self.assertEqual(drv.DAQmxClearTask.call_count, 2)
        drv.DAQmxWriteAnalogScalarF64.assert_not_called()

    def test_incomplete_scan_keeps_mfc_and_invalidates_pressure(self):
        drv = Driver()
        # No samples returned by the second-channel read, e.g. a driver issue.
        drv.DAQmxReadAnalogF64.side_effect = None
        drv.DAQmxReadAnalogF64.return_value = 0
        reader = feedback.InputReader(drv)
        with patch.object(cfg, "pressure_settings", return_value=self.pressure), \
                patch.object(feedback, "DATA", self.work), patch.object(feedback, "InputReader", return_value=reader), \
                patch.object(sys, "argv", ["fixture.py", "--samples", "1"]), patch("builtins.print"):
            self.assertEqual(feedback.main(), 0)
        self.assertEqual((self.work / "mfc-feedback.tsv").read_text().split("\t")[0], "0.125")
        pressure = (self.work / "pressure-feedback.tsv").read_text().split("\t")
        self.assertEqual((pressure[0], pressure[2]), ("nan", "-600802"))
        drv.DAQmxReadAnalogScalarF64.assert_called_once()
        self.assertEqual(drv.DAQmxClearTask.call_count, 2)
        drv.DAQmxWriteAnalogScalarF64.assert_not_called()

    def test_pressure_failure_does_not_suppress_mfc_snapshot(self):
        with patch.object(feedback, "DATA", self.work), \
                patch.object(feedback, "atomic_publish", side_effect=PermissionError("locked")):
            status = feedback.publish_pressure(self.pressure, 2.0, 0, 1, 100)
        self.assertIn("locked", status)
        feedback.publish(self.work / "mfc-feedback.tsv", 1.25, 0, 1)
        self.assertEqual((self.work / "mfc-feedback.tsv").read_text().split("\t")[0], "1.25")

    def test_valve_mock_and_invalid_never_load_settings(self):
        fail = Mock(side_effect=AssertionError("Unexpected live request"))
        options = dict(read_config=fail, ask=fail, send=fail)
        self.assertEqual(valve.request("2.5", "mock", **options)[0], 0)
        for text, mode in (("NaN", "armed"), ("6", "mock"), ("-1", "armed"), ("1", "invalid"), ("inf", "armed")):
            with self.assertRaises(ValueError):
                valve.request(text, mode, **options)
        fail.assert_not_called()

    def test_cancel_and_expiry(self):
        send = Mock()
        opts = dict(read_config=lambda: self.valve, send=send)
        self.assertEqual(valve.request("2", "armed", ask=lambda *_: False, **opts)[0], 2)
        with patch.object(valve.time, "monotonic", side_effect=[1, 22]):
            self.assertEqual(valve.request("2", "armed", ask=lambda *_: True, **opts)[0], 2)
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["fake"], 20)):
            self.assertFalse(valve.confirm(self.valve, 2))
        with self.assertRaises(ValueError):
            valve.request("4", "armed", ask=lambda *_: True, **opts)
        with self.assertRaises(ValueError):
            valve.request("2", "armed", read_config=Mock(side_effect=[self.valve, None]),
                          ask=lambda *_: True, send=send)
        send.assert_not_called()

    def test_valve_device_guard(self):
        for drv in (Driver(serial=4321), Driver(simulated=1)):
            with self.assertRaises(RuntimeError):
                valve.send_once(self.valve, 2, dll=drv)
            drv.DAQmxCreateTask.assert_not_called()
            drv.DAQmxWriteAnalogScalarF64.assert_not_called()

    def test_one_shot_and_no_retry(self):
        for code in (0, -109):
            drv = Driver(write_code=code)
            opts = dict(read_config=lambda: self.valve, ask=lambda *_: True,
                        send=lambda s, v: valve.send_once(s, v, dll=drv))
            if code:
                with self.assertRaises(RuntimeError):
                    valve.request("2", "armed", **opts)
            else:
                self.assertEqual(valve.request("2", "armed", **opts)[0], 0)
            self.assertEqual(drv.DAQmxCreateAOVoltageChan.call_args.args[1], b"Dev1/ao0")
            drv.DAQmxWriteAnalogScalarF64.assert_called_once()
            self.assertEqual(drv.DAQmxWriteAnalogScalarF64.call_args.args[3], 2.0)
            drv.DAQmxClearTask.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
