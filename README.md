# CVD Tube Furnace Control

**Version 1.1.2 · LabVIEW 2026 · Created by Zhikuan Zhang · December 2026**

**Release 1.1.2 — December 7, 2026. Validated with mocked hardware; the real OPC and DAQ implementations are retained.**

A two-zone tube furnace control panel with independent temperature recipes, verified parameter readback, measured gas-flow monitoring and named recipe storage.

![CVD tube furnace control panel](assets/front-panel.png)

*Version 1.1.2 native panel in an isolated mock test. Displayed temperatures, flow and programmer states are test inputs; no equipment was connected or started.*

## Facility location

The furnace is located in the **NanoLab cleanroom (Nanofabrication Laboratory), Room 1003, Electrical and Computer Engineering Building (ECEB)** at the **University of Illinois Urbana-Champaign**.

**Address:** 306 N. Wright St., Urbana, IL 61801.

Room and address references: [official ECE laboratory directory](https://ece.illinois.edu/academics/instructional-labs) and [ECE Building information](https://ece.illinois.edu/about/buildings/ecebuilding).

## Features

- Independent left and right recipes, each with up to eight ramp/dwell stages.
- Independent Run/Resume, Pause and Reset controls, with paired Start/Resume, Pause and End actions.
- Per-zone state and ramp/dwell-pair feedback, plus an animated message naming the operation being processed.
- Actual temperature, working setpoint, measured heating/cooling rate and history charts.
- MFC flow requests in sccm and a separate measured-flow display.
- Named Save/Load recipes with previous-file history.
- Input limits, brief explanatory warnings and a separate physical Turn On confirmation.
- An eight-second modeless advisory when fresh actual temperature exceeds a zone's current working setpoint by more than 20 °C.
- Serialized hardware commands, fresh-data checks, readback verification and CSV recording.

Version 1.1.2 builds on the compact version 1.1 panel without changing its window size. It makes held programs and ongoing software operations clearer while preserving the real communication backends. See [CHANGELOG.md](CHANGELOG.md) for the dated release history.

## Project layout

```text
project/                    LabVIEW project and application VIs
tools/recipe_store.py       Recipe validation and JSON storage
tools/Run-Recipe-Store.cmd  Python launcher used by the native recipe adapter
tools/mfc_feedback_acquire.py
                            Read-only NI-DAQmx analog-input publisher
assets/                    Control panel and isolated-test screenshots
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

Each launch starts offline and with hardware writes disarmed. The local working project remains at `04_HOLDBACK_UPDATE_v1.0/cvd-control/project/CVD_Control.lvproj`; this repository is the release copy.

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

### Pause and resume

- **Pause left/right** sends HOLD to the selected zone; the other zone continues independently. Wait for the selected zone's polled state to show **PAUSED (HOLD)**; its Run button then says **Resume left/right**.
- **Resume** uses the existing controller RUN command and continues the held program with its retained dwell progress. It does not reload the recipe or restart the dwell from its beginning. Time spent in HOLD extends the wall-clock experiment duration.
- **Resume both** appears only when both zones have fresh, healthy HOLD readbacks. Otherwise the paired button says **Start both**; use the individual Resume button when only one zone is held.
- The displayed pair is the controller's ramp/dwell **pair**, not a separate ramp-versus-dwell segment counter. Each zone progresses independently.
- A rotating activity symbol and adjacent message identify the worker's current operation, such as applying/checking a recipe, reading controller settings, saving/loading a recipe, or sending a Start/Resume request. They indicate software activity, not heater power, process completion or a cooling ETA.
- Pause and End remain visible during software activity. Commands are serialized; a pending or already executing operation may finish before another request takes effect. Follow the operation message and fresh controller readbacks rather than assuming a click has reached the controller. Busy-worker Pause/End acceptance was not established by the 66-check UI run.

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

During RUN, HOLD or END, an eight-second modeless warning card appears when a zone's fresh actual temperature is **more than 20 °C above the controller's current working setpoint**. The reference follows the programmed heating and cooling ramps. With a 30 °C working setpoint, exactly 50 °C does not warn; temperatures above 50 °C do. The card displays actual temperature, working setpoint and difference, combines both zones when needed, and appears once per excursion. It can be dismissed or hides after eight seconds. Internal warning flags remain hidden; the operator-facing notice is this card. **This warning does not stop heating or gas flow.** Invalid or stale measurements do not trigger a temperature-deviation notice; communication health must be checked separately.

A falling setpoint does not provide active refrigeration. Natural cooling can be slower than the requested cooling ramp. Controller setpoint bounds do not establish the installed furnace or tube's approved temperature rating.

### Physical operating limits

The supplied local furnace quick start limits ramps to **5 °C/min**; the application follows that rule. Higher-rate examples in the generic TFM family manual do not approve them for this installation.

The TFM family manual (Rev. F, May 24, 2024, p.17) warns that heating sealed gas can raise pressure and that pressure above its stated **3 PSI** limit can crack the tube. That page does not define the pressure reference. The installation's **0.5 PSI** relief setting is operator-reported and requires its own inspection and rating record; neither number is a recommended operating setpoint. The pressure gauges and relief are physical equipment, not software interlocks.

The exact installed tube dimensions, temperature-dependent pressure/vacuum ratings, approved purge conditions and safe unload temperature still require the laboratory's verified equipment records. Controller ranges and a completed software recipe do not establish those limits.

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

### Version 1.1.2 release checks

The application passed **66 native UI checks**, **14 OFFLINE reminder/input checks** and **11 pure state/freshness cases**. The final saved artifact was compiled in a fresh copy after startup-default cleanup, then copied byte-for-byte into the same stopped working project. Automated tests used mocked boundaries and sent no equipment commands.

| Check | Result |
|---|---|
| Native compilation of the recovered application | Runnable compile state **1** |
| Pure program-state/freshness decision logic | **11 cases passed** |
| Native panel, events and queue with mocked boundaries | **66 checks passed** |
| Independent and paired Pause/Resume routing | Passed; no recipe backend calls or changes to the 16 dwell fields; tested session-clock origins retained |
| Confirmed HOLD captions | Passed for left, right and both; unhealthy/stale HOLD and unknown state 4 suppress Resume |
| Operation-specific activity display | Passed for controller reads, Apply, mocked Save/Load and controlled file failure; an idle worker does not keep spinning during RUN |
| Current +20 °C advisory checks | Passed: strict 50/51 °C boundary at SP 30 °C, combined card, SP 32 °C recovery and rearming |
| First-Start reminder and entry-limit followup | **14 checks passed**: left/right/both confirmation gates, cancellation, paired mock Start, session reset, clean Close, ramp 6 rejection and ramp 0 STEP explanation |
| Warning-card dismissal/expiry | Earlier regressions below; not repeated in the current 80 UI checks |
| Pause/End request acceptance while worker busy | Not established by this UI run; use operation messages and polled readbacks |
| Recovered fresh-copy LabVIEW CLI compile | Exit **0**; **0 ordinary compiler errors** |
| Graphics comparison against the prior baseline | **7,131 inherited signatures**, **0 additional signatures**; clean graphics validation remains false |
| Screenshot inspection | Passed for mock HOLD/Resume, activity ring, warning and all eight recipe rows |
| Final saved artifact CLI check | Exit **0**, no ordinary compiler errors; **7,131 inherited graphics signatures, 0 additional** |
| Working project | Validated Main reloaded while stopped; offline and writes disarmed. All **17 existing subVIs unchanged** |
| Release identity | Annotated tag **`v1.1.2`**; previous tags and history retained |
| Physical furnace, gas and process validation | Not performed by automated tests |

### Editor recovery and compile limits

After an internal editor failure during development, the candidate was restored from the unchanged source and regenerated using bounded scripting coordinates. Auto Grow was disabled with the class-appropriate **AutoSize To Fit Contents?** property before adding objects, preserving the existing frame geometry. The recovered application returned to native runnable state **1**.

The subsequent compile-only check ran in a fresh copy and separate LabVIEW process without running the application. CLI exit **0** and zero ordinary compiler errors are supported by the report. It still reported **7,131 inherited `BDHP {graphics} (0x80)` signatures**, with zero additional signatures relative to the comparison baseline. This is a completed functional compile check with unresolved graphics findings; **a fully clean CLI result is not claimed**. The final saved artifact was checked again after startup-default cleanup with the same result: CLI exit 0, zero ordinary errors and zero additional graphics signatures.

The 66-check UI run issued **zero hardware calls**, **zero recipe-filesystem calls** and **zero production-control writes**. Pinned source and staged VI hashes remained unchanged. Save/Load checks exercised the real event/queue handling against a pure file-adapter mock; earlier disk-storage checks are listed separately below.

### Earlier regression evidence

The following results were recorded before final version 1.1.2 validation. They are historical evidence and are separate from the current release checks above:

| Check | Result |
|---|---|
| Pure numeric validation | 77 cases / 287 assertions |
| Complete recipe validation | 60 cases / 220 assertions |
| Actual panel and queue using mocks | 19 checks |
| First-Start reminder regression | 15 checks |
| Save/Load, stage editing, paired commands and views | 20 checks |
| Recipe Save/Load through the relative-path launcher | 14 checks |
| Actual hardware-mode Apply branch in an isolated copy with mocked OPC/DAQ boundaries | **87 checks passed**: 76 transaction checks and 11 disarm/readiness followup checks |
| Earlier development working-setpoint warning logic | **23 tests passed** |
| Temperature-warning display in the actual panel with mocked OPC/DAQ/feedback boundaries | **10 checks passed**: threshold, display, expiry, rearming, combined notices and Start-reminder deferral |
| Working-setpoint tracking and programmer-state warning gates in the mocked panel | **9 checks passed**, including changing the reference without changing actual temperature |
| Prior native compiler check | No reported compile errors |
| Separate-process LabVIEW CLI check | Compilation completes; strict fresh-path graphics validation reports `BDHP {graphics} (0x80)` warnings. The same warning class exists in the pre-fix backup. |

Automated application tests used mocked command paths and issued no physical heating, gas-flow or programmer commands. This is a compilable application for **supervised hardware validation**, not a certification of furnace safety or process performance. There is no software pressure interlock because no pressure sensor is configured in this project.

The 87 Apply checks exercised the actual hardware-mode control flow in an isolated Main copy with native mocked communication boundaries. They verified both visible **Ready to run** bars, repeated Apply, independent zone tolerances, failed write/readback handling, mid-transaction disarming and recovery. All 17 original subVIs remain unchanged; the production communication implementations are retained.

**Known limitation:** fresh-load drawing-heap findings remain unresolved after the recovery. The recovered version 1.1.2 compile introduced no additional graphics signatures, but the inherited findings still prevent a clean graphics-validation pass. Final artifact compilation is recorded above; supervised equipment verification remains required.

![Both Ready to run bars during an isolated mock communication test](assets/apply-verification-mock.png)

*Mock test only: the displayed 20 °C values are test inputs. No equipment was connected or started by this test.*

### Version 1.1.2 panel views

All captures below are from the audited mock project. They show test inputs and do not document physical equipment operation.

![Independent Pause and Resume feedback](assets/pause-resume-mock.png)

*Fresh HOLD readbacks change Run to Resume. Each zone retains its own timing.*

![Operation-specific loading indicator](assets/operation-busy-mock.png)

*The rotating ring names the active software request; it is idle while a controller simply remains in RUN or HOLD.*

![Working-setpoint temperature warning](assets/temperature-warning-mock.png)

*Advisory test: 51 °C actual versus 30 °C working SP. This notice does not stop heating.*

The [eight-stage view](assets/eight-stages-mock.png) confirms that all recipe rows remain available. The stopped working copy saves the operator's two-stage recipe with monitoring unavailable and writes disarmed until the supervised connection workflow is followed.

To repeat the compile-only check with LabVIEW and its CLI installed:

```powershell
.\Validate-Project.ps1
```

The script opens a separate compile-only LabVIEW process, leaves other LabVIEW sessions alone, and does not run the application or contact equipment.

## Releases

`VERSION` records the application version. [CHANGELOG.md](CHANGELOG.md) records each release by date and distinguishes pending changes from completed validation. The [checkable version history](VERSION_HISTORY.txt) is included here and beside the local working project. [Browse version 1.1.2](https://github.com/Kwanic/CVD-Tube-Furnace-Control/tree/v1.1.2). Future requested releases update the native version text, recipe application metadata, README, screenshot and changelog before validation and publication.

Created by **Zhikuan Zhang**, December 2026.
