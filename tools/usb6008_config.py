"""Optional USB-6008 channels. No device discovery, output or defaults on import."""
import ctypes as C
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

SETTINGS = Path(__file__).with_name("usb6008.local.json")
DEVICE = b"Dev1"
DIFF = 10106
VOLTS = 10348
DISABLED = -600801
CONFIG_ERROR = -600802
OUT_OF_RANGE = -600803
STOPPED = -600804


class NotConfigured(ValueError):
    pass


def _number(settings, field):
    value = settings.get(field)
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"Enter a finite number for {field}")
    return float(value)


def _section(name, path):
    if not path.is_file():
        raise NotConfigured(f"{name.capitalize()} disabled. No commissioned configuration.")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get(name), dict):
        raise ValueError(f"Missing {name} section")
    settings = data[name]
    if settings.get("enabled") is not True:
        raise NotConfigured(f"{name.capitalize()} disabled in local configuration.")
    serial = data.get("device_serial_number")
    if type(serial) is not int or not 0 < serial <= 0xFFFFFFFF:
        raise ValueError("Supply the USB-6008 serial number as a positive decimal integer")
    model = settings.get("model")
    if not isinstance(model, str) or not model.strip() or not model.isprintable() or len(model) > 70:
        raise ValueError(f"Specify the {name} model")
    return settings, serial, model


@dataclass(frozen=True)
class Pressure:
    serial: int
    model: str
    channel: str
    v0: float
    v1: float
    p0: float
    p1: float
    units: str

    def convert(self, volts):
        if not math.isfinite(volts) or not self.v0 <= volts <= self.v1:
            raise ValueError("Pressure signal outside the calibrated span")
        value = self.p0 + ((volts - self.v0) / (self.v1 - self.v0)) * (self.p1 - self.p0)
        if not math.isfinite(value):
            raise ValueError("Invalid pressure")
        return value


def pressure_settings(path=SETTINGS):
    s, serial, model = _section("pressure", path)
    if s.get("channel") not in ("Dev1/ai1", "Dev1/ai2", "Dev1/ai3"):
        raise ValueError("Specify a spare USB-6008 differential channel. AI0/AI4 belongs to the MFC.")
    if s.get("wiring_and_calibration_verified") is not True:
        raise ValueError("Verify pressure transducer wiring and calibration")
    v0, v1, p0, p1 = (_number(s, k) for k in
                      ("voltage_low_V", "voltage_high_V", "pressure_at_low", "pressure_at_high"))
    if not -10.0 <= v0 < v1 <= 10.0 or p0 == p1 or not math.isfinite(p1 - p0):
        raise ValueError("Invalid pressure endpoints for the configured +/-10 V differential acquisition")
    ref, unit = s.get("reference"), s.get("unit")
    if ref not in ("absolute", "gauge", "differential") or not isinstance(unit, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9./ -]{0,8}", unit):
        raise ValueError("Specify a short ASCII pressure unit and absolute, gauge or differential reference")
    if ref == "absolute" and min(p0, p1) < 0:
        raise ValueError("Absolute pressure cannot be negative")
    return Pressure(serial, model, s["channel"], v0, v1, p0, p1, f"{unit} ({ref})")


@dataclass(frozen=True)
class Valve:
    serial: int
    model: str
    channel: str
    minimum: float
    maximum: float

    def validate(self, volts):
        if not self.minimum <= volts <= self.maximum:
            raise ValueError(f"Command outside approved range {self.minimum:g} to {self.maximum:g} V")


def valve_settings(path=SETTINGS):
    s, serial, model = _section("valve", path)
    if s.get("channel") != "Dev1/ao0":
        raise ValueError("Only a verified Dev1/ao0 may be used. AO1 belongs to the MFC.")
    if s.get("voltage_input_and_wiring_verified") is not True or s.get("startup_and_signal_loss_verified") is not True:
        raise ValueError("Verify the valve input, wiring and behavior at startup and signal loss")
    lo, hi = _number(s, "command_min_V"), _number(s, "command_max_V")
    if not 0.0 <= lo < hi <= 5.0:
        raise ValueError("Approved command range must lie within 0 to 5 V")
    return Valve(serial, model, s["channel"], lo, hi)


def verify_device(dll, expected_serial):
    """Called only in a commissioned hardware path. Never reset a DAQ device."""
    model = C.create_string_buffer(256)
    simulated, serial = C.c_uint32(), C.c_uint32()
    for name, signature, args in (
        ("DAQmxGetDevProductType", [C.c_char_p, C.c_char_p, C.c_uint32], (DEVICE, model, len(model))),
        ("DAQmxGetDevIsSimulated", [C.c_char_p, C.POINTER(C.c_uint32)], (DEVICE, C.byref(simulated))),
        ("DAQmxGetDevSerialNum", [C.c_char_p, C.POINTER(C.c_uint32)], (DEVICE, C.byref(serial))),
    ):
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = signature, C.c_int32
        code = fn(*args)
        if code:
            raise RuntimeError(f"{name} failed with DAQmx code {code}")
    if model.value != b"USB-6008" or simulated.value or serial.value != expected_serial:
        raise RuntimeError("Dev1 does not match the commissioned physical USB-6008")
