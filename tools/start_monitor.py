"""Open the installed CVD VI as a read-only monitor on explicit operator request."""
import argparse
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TITLE = "CVD Control | Version 2.0"
COMMANDS = (
    "Start both programs", "End both programs", "Pause both programs",
    "Start program", "Hold program", "Reset program",
    "Start right program", "Hold right program", "Reset right program",
    "Write all left value", "Apply right recipe", "Apply MFC flow", "Send valve",
    "Acknowledge Left", "Acknowledge Right", "Confirm physical Turn On",
    "Load recipe", "Save recipe", "Read recipe", "Read right recipe",
    "Close application", "Abort pending commands",
)


def check_idle(vi):
    if vi.ExecState != 1:
        raise RuntimeError("VI state changed. Start cancelled.")
    for name in ("Worker busy", "Pending commands", *COMMANDS):
        if vi.GetControlValue(name):
            raise RuntimeError(f"Review '{name}' on the stopped panel before relaunching.")


def wait_for_monitor(vi, timeout):
    deadline = time.monotonic() + timeout
    first = {}
    good = set()
    while time.monotonic() < deadline:
        if vi.ExecState not in (2, 3):
            raise RuntimeError("Panel stopped. Check the LabVIEW error list.")
        read = vi.GetControlValue
        if read("Allow hardware writes") or read("Hardware writes attempted"):
            raise RuntimeError("Read-only state could not be confirmed. Check the panel locally.")
        if read("Transport mode") != "HARDWARE":
            first.clear()
            good.clear()
        else:
            for side in ("Left", "Right"):
                tick = read("PV sample tick " + side)
                age = read("PV freshness ms " + side)
                if (not read(side + " OPC healthy") or not math.isfinite(read(side + " temperature C"))
                        or not 0 <= age <= 5000 or not tick):
                    first.pop(side, None)
                    good.discard(side)
                elif tick > first.setdefault(side, tick):
                    good.add(side)
            if len(good) == 2 and read("MFC feedback healthy"):
                return "Read-only panel running. Both OPC temperatures and MFC feedback are fresh."
        time.sleep(0.4)
    missing = [s + " OPC" for s in ("Left", "Right") if s not in good]
    if not vi.GetControlValue("MFC feedback healthy"):
        missing.append("MFC input")
    raise RuntimeError("Panel opened. No confirmed fresh data for " + ", ".join(missing)
                       + ". Check iTools, NI MAX and the feedback file before use.")


def start_panel(app, root, timeout=18.0):
    if Path(app.ApplicationDirectory).name.lower() != "labview 2026":
        raise RuntimeError("This ActiveX server is not LabVIEW 2026. Check the registered version.")
    target = (root / "project" / "CVD_Control.vi").resolve(strict=True)
    vi = app.GetVIReference(str(target), "", 0)
    if Path(vi.Path).resolve() != target or vi.FPWinTitle != TITLE:
        raise RuntimeError("Another VI or version is loaded. Check CVD_Control.vi before continuing.")
    if vi.ExecState in (2, 3):
        return "Panel already running or reserved. Existing session unchanged. Check its connection status."
    if vi.ExecState != 1:
        raise RuntimeError("VI is not runnable. Review the LabVIEW error list.")
    if hasattr(vi, "_FlagAsMethod"):
        vi._FlagAsMethod("GetControlValue", "SetControlValue", "Run")
    check_idle(vi)
    feedback = (root / "runtime" / "mfc-feedback.tsv").resolve()
    settings = {
        "Allow hardware writes": False, "Log data": False,
        "Synchronize zones": False, "Shutdown requested": False,
        "Display view": 1, "MFC feedback snapshot": str(feedback),
        "Connect hardware before Run": True,
    }
    for key, value in settings.items():
        if vi.ExecState != 1:
            raise RuntimeError("Panel started externally. Startup stopped.")
        vi.SetControlValue(key, value)
    vi.FPWinOpen = True
    for key, value in settings.items():
        got = vi.GetControlValue(key)
        if key == "MFC feedback snapshot":
            got, value = Path(got).resolve(), feedback
        if got != value:
            raise RuntimeError(f"Unable to confirm '{key}'. VI not started.")
    check_idle(vi)
    vi.Run(True)
    return wait_for_monitor(vi, timeout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    # The portable interpreter keeps the pywin32 extension folders off sys.path.
    site = Path(sys.executable).resolve().parent / "Lib" / "site-packages"
    for name in ("win32", "win32/lib", "pywin32_system32"):
        if (site / name).is_dir():
            sys.path.append(str(site / name))
    try:
        import win32com.client
        if not (ROOT / "project" / "CVD_Control.vi").is_file():
            raise RuntimeError("Missing project/CVD_Control.vi.")
        if args.dry_run:
            print("VI and Python ActiveX support found. No LabVIEW connection requested.")
        else:
            print(start_panel(win32com.client.Dispatch("LabVIEW.Application"), ROOT))
    except ImportError:
        print("Install pywin32 for the selected Python interpreter.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"LabVIEW check failed. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
