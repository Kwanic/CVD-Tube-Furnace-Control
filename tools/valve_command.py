"""Explicit, one-shot USB-6008 command for a commissioned voltage-input valve.

Never creates an output task in mock mode. Neither feedback publisher nor
application launch, shutdown or recipe operations invoke this module.
"""
import ctypes as C
import math
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import usb6008_config as cfg

CONFIRM_SECONDS = 20


def parse_volts(text):
    text = text.strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", text, flags=re.ASCII):
        raise ValueError("Enter a voltage in decimal format")
    volts = float(text)
    if not math.isfinite(volts) or not 0 <= volts <= 5:
        raise ValueError("Command outside the USB-6008 range of 0 to 5 V")
    return volts


def confirm(settings, volts):
    message = (
        f"Send {volts} V to {settings.model} on {settings.channel}?\n\n"
        f"Approved range   {settings.minimum} to {settings.maximum} V\n"
        f"USB-6008 serial   {settings.serial}\n\n"
        "Confirm the correct valve, equipment state and flow path. "
        "Output may persist after the software closes.\n\n"
        f"Choose No to cancel. The request expires in {CONFIRM_SECONDS} seconds."
    )
    # A separate UI-only process enforces a timeout without a background writer.
    # YESNO | ICONWARNING | DEFBUTTON2 (No) | SETFOREGROUND | TOPMOST.
    prompt = (
        "import ctypes as c,sys\n"
        "box=c.WinDLL('user32').MessageBoxW\n"
        "box.argtypes=[c.c_void_p,c.c_wchar_p,c.c_wchar_p,c.c_uint]\n"
        "box.restype=c.c_int\n"
        "print(box(None,sys.argv[1],'CVD Control | Confirm valve command',0x50134))"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", prompt, message],
            capture_output=True, timeout=CONFIRM_SECONDS, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return False
    return result.returncode == 0 and result.stdout.strip() == b"6"  # IDYES


def send_once(settings, volts, dll=None):
    """One scalar AO0 write. No automatic retries, reset, or shutdown write."""
    if settings.channel != "Dev1/ao0":
        raise ValueError("Unexpected valve channel")
    settings.validate(volts)
    if dll is None:
        dll = C.WinDLL("nicaiu.dll")
    cfg.verify_device(dll, settings.serial)
    task = C.c_void_p()
    signatures = {
        "DAQmxCreateTask": [C.c_char_p, C.POINTER(C.c_void_p)],
        "DAQmxCreateAOVoltageChan": [C.c_void_p, C.c_char_p, C.c_char_p, C.c_double, C.c_double, C.c_int32, C.c_char_p],
        "DAQmxWriteAnalogScalarF64": [C.c_void_p, C.c_uint32, C.c_double, C.c_double, C.POINTER(C.c_uint32)],
        "DAQmxClearTask": [C.c_void_p],
    }
    for name, args in signatures.items():
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = args, C.c_int32

    def require_ok(code, stage):
        if code:
            raise RuntimeError(f"DAQmx {stage} returned {code}. Check the device before any further action.")

    try:
        require_ok(dll.DAQmxCreateTask(b"CVD_optional_valve", C.byref(task)), "task creation")
        require_ok(dll.DAQmxCreateAOVoltageChan(
            task, b"Dev1/ao0", b"Valve_command", 0.0, 5.0, cfg.VOLTS, None
        ), "channel creation")
        require_ok(dll.DAQmxWriteAnalogScalarF64(task, 1, 1.0, volts, None), "write")
    finally:
        if task.value:
            require_ok(dll.DAQmxClearTask(task), "task cleanup")


def request(text, mode, *, read_config=cfg.valve_settings, ask=confirm, send=send_once):
    volts = parse_volts(text)
    if mode == "mock":
        return 0, f"MOCK valve request {volts} V. No equipment command."
    if mode != "armed":
        raise ValueError("Valve request requires mock or an explicitly armed panel")
    settings = read_config()
    settings.validate(volts)
    started = time.monotonic()
    if not ask(settings, volts) or time.monotonic() - started >= CONFIRM_SECONDS:
        return 2, "Valve request cancelled or expired. Nothing sent."
    if settings != read_config():
        raise ValueError("Valve configuration changed. Nothing sent.")
    send(settings, volts)
    return 0, f"Valve command sent to {settings.channel} at {volts} V. Position unverified."


def main(args):
    try:
        if len(args) != 2:
            raise ValueError("Expected a numeric voltage and one mode")
        code, message = request(*args)
    except Exception as exc:
        code, message = 1, "Valve request failed. " + str(exc)
    print(" ".join(message.splitlines()), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
