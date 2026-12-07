# CVD Tube Furnace Control

**Version 1.1 · LabVIEW 2026 · Created by Zhikuan Zhang · December 2026**

A two-zone tube furnace control panel with independent temperature recipes, verified parameter readback, measured gas-flow monitoring and named recipe storage.

![CVD tube furnace control panel, version 1.1](assets/front-panel.png)

*Panel captured during read-only monitoring. Heating, gas-flow and programmer writes were disarmed.*

## Facility location

The furnace is located in the **NanoLab cleanroom (Nanofabrication Laboratory), Room 1003, Electrical and Computer Engineering Building (ECEB)** at the **University of Illinois Urbana-Champaign**.

**Address:** 306 N. Wright St., Urbana, IL 61801.

Room and address references: [official ECE laboratory directory](https://ece.illinois.edu/academics/instructional-labs) and [ECE Building information](https://ece.illinois.edu/about/buildings/ecebuilding).

## Features

- Independent left and right recipes, each with up to eight ramp/dwell stages.
- Individual and paired Start, Pause and End controls.
- Actual temperature, working setpoint, measured heating/cooling rate and history charts.
- MFC flow requests in sccm and a separate measured-flow display.
- Named Save/Load recipes with previous-file history.
- Input limits, brief explanatory warnings and a separate physical Turn On confirmation.
- Serialized hardware commands, fresh-data checks, readback verification and CSV recording.

Version 1.1 keeps the existing window size and gives the MFC controls a shorter, clearer section. See [CHANGELOG.md](CHANGELOG.md) for the release changes.

## Project layout

```text
project/                    LabVIEW project and application VIs
tools/recipe_store.py       Recipe validation and JSON storage
tools/Run-Recipe-Store.cmd  Python launcher used by the native recipe adapter
tools/mfc_feedback_acquire.py
                            Read-only NI-DAQmx analog-input publisher
assets/front-panel.png     Control panel screenshot
Start-MFC-Feedback.ps1      Start the independent input publisher
Stop-MFC-Feedback.ps1       Request input-publisher shutdown
Validate-Project.ps1        Separate-process LabVIEW CLI compile check
```

```mermaid
flowchart LR
    UI[Front panel] -->|Request snapshot| Worker[Serialized command worker]
    Worker --> Backends[Retained OPC and DAQ output VIs]
    Inputs[Read-only OPC and MFC input snapshot] --> Monitor[Monitoring and analysis]
    Monitor --> UI
    Monitor --> CSV[CSV recording]
```

The real communication modules are retained. Offline operation uses the application's mock command branches; it does not substitute simulated code for the real backends.

## Requirements

- Windows with **LabVIEW 2026, 32-bit**.
- NI-DAQmx support for the configured USB-6008.
- Eurotherm iTools and the configured `Eurotherm.ModbusServer.1` OPC server.
- Python 3 for recipe storage and the independent MFC feedback publisher. These scripts use only the standard library; validation used Python 3.14.
- For MFC input acquisition, Python must be able to load the installed NI-DAQmx `nicaiu.dll` with matching bitness.

LabVIEW, NI drivers, iTools and Python are installed separately. Development tools and their bundled runtimes are not required to open the application project.

### Python selection

The supplied launchers try these locations in order:

1. The executable path in the `CVD_PYTHON` environment variable.
2. The existing adjacent `labview-automation/runtime/python/python.exe`, if present.
3. The Windows `py -3` launcher.
4. `python.exe` on `PATH`.

For an explicit interpreter, set the environment variable before opening LabVIEW or starting the publisher:

```powershell
$env:CVD_PYTHON = 'C:\Path\To\Python\python.exe'
```

That assignment affects the current PowerShell session and its child processes. Launch LabVIEW from that session, or set `CVD_PYTHON` as a Windows user environment variable and restart LabVIEW.

On a different workstation, select this checkout's `runtime/mfc-feedback.tsv` and a suitable CSV destination in the panel. Saved workstation paths are not automatically valid on another PC.

## Hardware configuration

These mappings describe the existing installation. Confirm them against NI MAX, iTools and the physical wiring before enabling writes on another computer.

| Function | Configured interface |
|---|---|
| Left Eurotherm zone | `COM4.ID001-3204` |
| Right Eurotherm zone | `COM4.ID002-3204` |
| OPC server | `opc://localhost/Eurotherm.ModbusServer.1/` |
| MFC setpoint output | `Dev1/ao1`, 0–5 V |
| MFC measured-flow input | `Dev1/ai0`, differential AI0/AI4 |
| Configured MFC scaling | 0–5 V corresponds to 0–500 sccm: **100 sccm/V** |

The scaling reflects the configured 500 sccm MFC. Gas calibration and actual flow accuracy require independent verification. Software does not infer chamber pressure from MFC flow.

## Open and review offline

1. Open `project/CVD_Control.lvproj`, then `CVD_Control.vi`.
2. With the VI stopped, leave **Connect before Run** and **Arm hardware writes** off.
3. Run the VI with LabVIEW's Run arrow. Confirm the transport shows **OFFLINE / MOCK**.
4. Review recipe editing, Save/Load, warning messages and paired command handling.

Offline controller temperatures remain unavailable rather than displaying an invented temperature. The independent MFC input publisher can still supply live, read-only input feedback when it is running and its snapshot file is selected. Do not start a second publisher for a channel already in use.

## Recipe workflow

**Load → Edit → Apply & check → Run**

1. Enter a recipe name and choose **Save recipe**, or select a saved file and choose **Load recipe**.
2. Review both zones' target temperatures, ramp rates, dwell times, end actions and dwell tolerances.
3. Use **+ Stage** and **− Last stage** to change the stage count. Unused trailing targets are normalized to the last active target; their ramp and dwell values are zeroed.
4. During supervised hardware use, connect for read-only monitoring and compare fresh panel temperatures with the physical controllers. Confirm approved process limits before arming writes.
5. Use **Apply & check** for each zone. One queued transaction checks the temperature recipe and then writes/checks its captured dwell tolerance. Wait until the gray bar below each zone's temperature readings says **Ready to run**. If it remains unverified, read the operation message at the bottom of the panel; do not repeatedly press Start. Loading a file alone does not apply parameters or start equipment.
6. Select an individual Run or **Start both**. The first Start requires a separate confirmation that the furnace's physical **Turn On** step was completed in the approved equipment startup sequence. Software cannot sense the switch position.
7. Apply gas-flow requests separately with **Apply flow**.

Recipes are stored under **`C:\CVD_Recipes`** as `.cvdrecipe.json` files. Saving an existing name retains the previous file in `history/`. The file schema remains version 2 and stores recipe values, not write arming, channel addresses or runtime state.

Paired commands are sent sequentially. They do not provide simultaneous hardware triggering. RampEv/DwellEv are controller event-output flags, not stage-enable controls, and are not used to terminate a recipe.

## Entry limits and warnings

| Setting | Application behavior |
|---|---|
| Target temperature | Finite value; hardware Apply/Start also require fresh controller setpoint limits and a target within those bounds. |
| Ramp rate | **0–5 °C/min**. Zero is an immediate setpoint step and produces a warning. |
| Dwell | **0–5999 minutes**. Zero skips the timed dwell. |
| Dwell tolerance / holdback | **0 = Off**, or **1–3000 °C**. This is the parameter range, not a recommended process tolerance. |
| MFC request | **0–500 sccm**. A positive value below 10 sccm warns that it is below the rated control range and may command valve off. |
| Stage count | Whole number from **1 to 8** per zone. |
| End action | **DWEL**, **SP2** or **RES**. OFF and CHN are not supported operator choices. |

Invalid numeric edits restore the previous value. Their warning card can be dismissed immediately or hides after eight seconds. Acquisition, Pause and End remain responsive. A rejected recipe edit conservatively requires another Apply & check.

The physical Turn On reminder remains until Confirm or Cancel; it never times out or acknowledges itself. Recipe edits and loading cancel an unconfirmed Start. Apply and Start also validate complete snapshots so an invalid value cannot bypass checks merely by being loaded from a file.

A falling setpoint does not provide active refrigeration. Natural cooling can be slower than the requested cooling ramp. Controller setpoint bounds do not establish the installed furnace or tube's approved temperature rating.

## MFC feedback

Start the independent read-only publisher only after confirming that no other task is using the input channel:

```powershell
.\Start-MFC-Feedback.ps1
```

Select its `runtime/mfc-feedback.tsv` snapshot in the panel. A green input-fresh indicator means a successful recent acquisition; it does not validate gas calibration. Missing, failed or stale input produces an unavailable measurement rather than a retained old value.

Request publisher shutdown with:

```powershell
.\Stop-MFC-Feedback.ps1
```

This releases the input task and does not change analog outputs. **Close UI** stops the LabVIEW application, not the independent publisher.

## Recording and shutdown

Choose an experiment name and CSV destination, then enable **Record CSV**. The existing CSV includes timestamps, session elapsed time, temperatures and **commanded** gas flow/voltage. The visible measured-flow chart is separate; measured flow and chamber pressure are not substituted into those existing CSV columns.

Pause holds the temperature programmer. End/Reset returns it to normal control. **Cancel pending** clears queued requests; an operation already in progress may finish. These controls and Close UI do not isolate heater power or gas, and a zero MFC request is not leak-tight isolation. Follow the laboratory's approved physical shutdown procedure.

## Validation status

The version 1.1 input-warning functionality passed:

| Check | Result |
|---|---|
| Pure numeric validation | 77 cases / 287 assertions |
| Complete recipe validation | 60 cases / 220 assertions |
| Actual panel and queue using mocks | 19 checks |
| First-Start reminder regression | 15 checks |
| Save/Load, stage editing, paired commands and views | 20 checks |
| Recipe Save/Load through the relative-path launcher | 14 checks |
| Actual hardware-mode Apply branch in an isolated copy with mocked OPC/DAQ boundaries | **87 checks passed**: 76 transaction checks and 11 disarm/readiness followup checks |
| Native compiler | No reported compile errors |
| Separate-process LabVIEW CLI check | Compilation completes; strict fresh-path graphics validation reports `BDHP {graphics} (0x80)` warnings. The same warning class exists in the pre-fix backup. |

Automated application tests used mocked command paths and issued no physical heating, gas-flow or programmer commands. This is a compilable application for **supervised hardware validation**, not a certification of furnace safety or process performance. There is no software pressure interlock because no pressure sensor is configured in this project.

The 87 Apply checks exercised the actual hardware-mode control flow in an isolated Main copy with native mocked communication boundaries. They verified both visible **Ready to run** bars, repeated Apply, independent zone tolerances, failed write/readback handling, mid-transaction disarming and recovery. All 17 original subVIs remain unchanged; the production communication implementations are retained.

**Known limitation:** fresh-load drawing-heap validation remains unresolved, including after a separate-instance save. Native compilation and the mock tests pass, but a completely clean first-load CLI result is not claimed. Keep equipment validation supervised.

![Both Ready to run bars during an isolated mock communication test](assets/apply-verification-mock.png)

*Mock test only: the displayed 20 °C values are test inputs. No equipment was connected or started by this test.*

To repeat the compile-only check with LabVIEW and its CLI installed:

```powershell
.\Validate-Project.ps1
```

The script opens a separate compile-only LabVIEW process, leaves other LabVIEW sessions alone, and does not run the application or contact equipment.

## Releases

`VERSION` records the application version. [CHANGELOG.md](CHANGELOG.md) records each release. Future requested releases update the native version text, recipe application metadata, README, screenshot and changelog before validation and publication.

Created by **Zhikuan Zhang**, December 2026.
