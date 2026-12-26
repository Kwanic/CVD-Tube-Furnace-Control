"""Read-only launcher checks for NI MAX metadata or the local MFC publisher."""
import argparse
import ctypes as C
import json
import math
import sys
import time
from pathlib import Path


TOOLS = Path(__file__).resolve().parent
RUNTIME = TOOLS.parent / "runtime"
NI_EPOCH = 2082844800
MAX_AGE = 5.0
TIMEOUT = 8.0


class CheckFailed(Exception):
    """A short operator-facing diagnostic, without file contents or device IDs."""


def expected_serial():
    try:
        text = (TOOLS / "usb6008.local.json").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None
    try:
        config = json.loads(text)
        if not isinstance(config, dict):
            raise ValueError
        serial = config.get("device_serial_number")
        if serial is not None and (type(serial) is not int or not 0 < serial <= 0xFFFFFFFF):
            raise ValueError
        return serial
    except (ValueError, RecursionError) as exc:
        raise CheckFailed("Check the USB-6008 local configuration and serial number.") from exc


def check_metadata():
    """Identify the configured device. Only live feedback can confirm sampling."""
    serial = expected_serial()
    try:
        # LOAD_LIBRARY_SEARCH_SYSTEM32. Do not load a DLL in the working directory.
        driver = C.WinDLL("nicaiu.dll", winmode=0x800)
    except (OSError, AttributeError) as exc:
        raise CheckFailed("NI-DAQmx is unavailable. Check the Windows driver installation.") from exc

    def query(name, signature, *args):
        # NIDAQmx.h declares __stdcall, int32 status and 32-bit bool32/uInt32.
        try:
            fn = getattr(driver, name)
            fn.argtypes, fn.restype = signature, C.c_int32
            code = fn(*args)
        except (OSError, AttributeError) as exc:
            raise CheckFailed("Cannot read device metadata. Check NI-DAQmx.") from exc
        if code:
            raise CheckFailed(f"NI-DAQmx returned {code} for {name}. Check Dev1 in NI MAX.")

    names = C.create_string_buffer(16384)
    query("DAQmxGetSysDevNames", [C.c_char_p, C.c_uint32], names, len(names))
    if b"Dev1" not in (part.strip() for part in names.value.split(b",")):
        raise CheckFailed("Dev1 is missing. Check the device name in NI MAX.")

    model = C.create_string_buffer(256)
    query("DAQmxGetDevProductType", [C.c_char_p, C.c_char_p, C.c_uint32],
          b"Dev1", model, len(model))
    if model.value != b"USB-6008":
        raise CheckFailed("Dev1 is not a USB-6008. Check NI MAX.")
    signature = [C.c_char_p, C.POINTER(C.c_uint32)]
    simulated = C.c_uint32(1)
    query("DAQmxGetDevIsSimulated", signature, b"Dev1", C.byref(simulated))
    if simulated.value:
        raise CheckFailed("Dev1 is simulated. Check NI MAX.")
    if serial is not None:
        actual = C.c_uint32()
        query("DAQmxGetDevSerialNum", signature, b"Dev1", C.byref(actual))
        if actual.value != serial:
            raise CheckFailed("Dev1 serial number differs from the local configuration.")
    return "NI MAX identifies Dev1 as a non-simulated USB-6008."


def read_sample(pid):
    """Cross-check the latest JSON row against the TSV consumed by LabVIEW."""
    status = json.loads((RUNTIME / "mfc-feedback-status.json").read_text(encoding="utf-8-sig"))
    if not isinstance(status, dict) or "error" in status or status.get("daqmx_code", 0) != 0:
        raise CheckFailed("The MFC publisher reported an error.")
    observed = status.get("pid")
    if type(observed) is not int or not 0 < observed <= 0xFFFFFFFF or (pid is not None and pid != observed):
        raise CheckFailed("The MFC publisher PID does not match.")
    if (status.get("model") != "USB-6008" or status.get("channel") != "Dev1/ai0"
            or status.get("configuration") != "Differential AI0/AI4" or status.get("read_only") is not True):
        raise CheckFailed("Expected a read-only USB-6008 publisher on Dev1/ai0 differential AI0/AI4.")
    rows = status.get("samples")
    if not isinstance(rows, list) or not rows or not isinstance(rows[-1], dict):
        raise CheckFailed("Waiting for MFC samples.")
    row = rows[-1]
    code, sequence = row.get("daqmx_code"), row.get("sequence")
    if type(code) is not int or code != 0 or type(sequence) is not int or sequence < 1:
        raise CheckFailed("The latest MFC sample has invalid status or sequence.")
    stamp, volts, flow = row.get("unix_time"), row.get("voltage_V"), row.get("flow_sccm")
    if not all(type(value) in (int, float) and math.isfinite(value) for value in (stamp, volts, flow)):
        raise CheckFailed("The latest MFC sample is incomplete or invalid.")

    line = (RUNTIME / "mfc-feedback.tsv").read_text(encoding="ascii").rstrip("\r\n")
    voltage, ni_stamp, tsv_code, seq = line.split("\t")
    tsv_stamp = float(ni_stamp) - NI_EPOCH
    if (int(seq) != sequence or int(tsv_code) != code or float(voltage) != volts
            or not math.isclose(flow, volts * 100, abs_tol=1e-9)):
        raise CheckFailed("Waiting for matching MFC samples in the status and feedback files.")
    now = time.time()
    if not all(0 <= now - value <= MAX_AGE for value in (stamp, tsv_stamp)):
        raise CheckFailed("MFC timestamps are stale or ahead of the PC clock.")
    return observed, sequence, stamp, tsv_stamp


def check_feedback(pid=None):
    """No DAQ calls. Allow for startup and the publisher's two separate file writes."""
    deadline = time.monotonic() + TIMEOUT
    last = None
    problem = "No valid MFC samples yet."
    while time.monotonic() < deadline:
        try:
            sample = read_sample(pid)
        except CheckFailed as exc:
            problem = str(exc)
        except (OSError, ValueError, OverflowError, RecursionError):
            problem = "MFC feedback files are missing, unreadable or incomplete."
        else:
            if last and last[0] == sample[0] and all(a < b for a, b in zip(last[1:], sample[1:])):
                return "MFC feedback is updating on Dev1/ai0 (AI0/AI4)."
            last = sample
            problem = "MFC feedback did not advance."
        time.sleep(max(0, min(0.15, deadline - time.monotonic())))
    raise CheckFailed(problem)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feedback", action="store_true", help="Check local publisher files only.")
    parser.add_argument("--pid", type=int, help="Expected publisher process ID for --feedback.")
    args = parser.parse_args(argv)
    if args.pid is not None and (not args.feedback or not 0 < args.pid <= 0xFFFFFFFF):
        parser.error("--pid requires --feedback and a positive Windows process ID")
    try:
        print(check_feedback(args.pid) if args.feedback else check_metadata())
    except CheckFailed as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, UnicodeError):
        print("Cannot read the USB-6008 local configuration.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
