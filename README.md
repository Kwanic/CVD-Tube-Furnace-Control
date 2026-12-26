# CVD Tube Furnace Control

**v2.0 · LabVIEW 2026 · Zhikuan Zhang · December 26, 2026**

A LabVIEW panel for two Eurotherm 3204 temperature controllers and a shared nitrogen mass flow controller. Each zone has its own recipe and readback. Matching recipes can use coordinated checkpoints.

[Download v2.0](https://github.com/Kwanic/CVD-Tube-Furnace-Control/releases/download/v2.0/CVD-Control-v2.0.zip) · [Changes](CHANGELOG.md) · [Validation history](VERSION_HISTORY.txt) · [USB-6008 configuration](USB-6008.md)

![CVD Control v2.0 offline panel showing both recipes, flow, pressure and valve controls](assets/front-panel.png)

*Offline screenshot, December 26. Missing readings appear as NaN or unavailable.*

## Start on the lab PC

Double-click **Start CVD Control.cmd** on the desktop or in the extracted project. Leave the window open until the checks finish. The launcher opens the monitoring software. It never applies a recipe, starts a temperature program, changes gas flow, moves the valve or acknowledges alarms.

| Step | What the launcher checks |
|---|---|
| NI MAX | Opens or restores the application. The existing DAQmx configuration must identify a physical USB-6008 as Dev1. The script does not reset or rename devices. |
| Eurotherm iTools | A fresh launch uses `/Scan /NoSplash` with existing settings. Other configured ports may be scanned. An existing session keeps its current scan state. Both COM4.ID001-3204 and COM4.ID002-3204 should appear. |
| MFC input | Starts or reuses one Next publisher for Dev1/ai0 differential AI0/AI4. Two successive samples must match the publisher and its snapshot. A reader from another directory blocks duplicate acquisition. |
| LabVIEW | Opens the exact [CVD_Control.vi](project/CVD_Control.vi) and starts a stopped v2.0 panel in Live history. Connect is on. Hardware writes, recording and synchronization are off. The launcher checks both temperature streams for fresh updates and checks MFC feedback. An existing running or reserved VI is left unchanged. |

If discovery is incomplete, review **Device → Enable Background Scan** in iTools and the Dev1 entry in MAX. Check each temperature against its physical controller before relying on the readings. The console stays open on failure. A failed check may leave a read-only monitor or publisher running. **Close UI** exits the panel. Use `Stop-MFC-Feedback.ps1` separately to end the input publisher. Neither action isolates equipment.

Use `.\Start-CVD.ps1 -DryRun` in PowerShell to check installation without connecting. For offline use, open [CVD_Control.lvproj](project/CVD_Control.lvproj) manually and select **CVD_Control.vi**. Check that **Connect before Run** and **Arm hardware writes** are both off before pressing LabVIEW Run.

**Ramp limits.** Both zones accept 0–20 °C/min for editing, preview and recipe storage. Apply and Run enforce the furnace quick start limit of 5 °C/min. Zero requests an immediate setpoint step. The separate temperature deviation warning remains at 20 °C above the working setpoint.

**Experiment files.** The lab checkout retains past recordings under its local logs folder. New recordings default to `logs/cvd-next.csv`. Check the destination before recording. Downloads exclude local calibration, saved recipes and experiment logs.

## Panel features

| Control | What to expect |
|---|---|
| MFC | The left half retains the requested and measured flow in sccm, Apply flow, freshness and the input file. The reader publishes `runtime/mfc-feedback.tsv` under the project root. |
| Measured pressure | The right half reads `runtime/pressure-feedback.tsv`. A valid sample includes units and the pressure reference. A missing, invalid or stale reading displays **Unavailable / stale**. This is a display only. No pressure interlock or closed-loop pressure control has been added. |
| Valve command (V) | **Send valve** queues only the voltage entered for this separate output. In mock mode it reports the request without device access. Live operation requires a verified local configuration, hardware permission and separate confirmation. A voltage command cannot establish valve position. |
| Ack left alarms / Ack right alarms | Choose one zone. In hardware mode, review its status and power flag. The helper permits one acknowledgement only for a pending flag alone (4096), RESET, zero demand and valid readings. An active fault, other status bits or a changed state block the write. Confirmation covers all alarms on that controller and may clear its power failure flag. The helper reads back the result once. It never resets the temperature program or retries a write. |
| Load recipe | With both programs reset, select a `.cvdrecipe.json` in `C:\CVD_Recipes` and click **Open**. The editor loads both zones in one step. Cancelling or failing validation leaves the current recipe intact. Applying settings, starting a run and applying gas flow remain separate actions. |
| Heat, Cool and Hold | Each zone compares stage 1 with its own measured starting temperature. Later stages compare adjacent targets. An overshoot cannot flip the labels during a run. |
| Planned profile | The preview follows the current temperature until the first observed RUN or HOLD. The software then stores that zone's starting temperature and recipe. Pause, resume and END keep the plan. RESET restores live preview. If no valid initial reading arrives within 3.5 seconds of the first active observation, the plan stays unavailable for that run. |

**Both optional USB-6008 channels are disabled by default.** See [channel review and commissioning requirements](USB-6008.md). Device identity, valve signal and fail state, pressure range, reference and calibration remain unverified. The two auxiliary commands capture the requested action and permission on click and check permission again at dispatch. Once an external confirmation is open, choose **No** to cancel it. A later panel disarm or Cancel pending cannot recall an in-flight request. The confirmation expires after 20 seconds. Do not rely on the software to isolate equipment.

## Offline verification on December 26

- Both zones accepted 20 °C/min in all 16 stopped editor fields. The preview calculated 1 minute for 20 to 40 °C at 20 °C/min, and 2 minutes at 10 °C/min.
- 122 native helper checks passed, including rejection of above-limit Apply packets, both dwell resolutions and invalid mixed precision. The two OPC backends are byte-identical to the December 22 fixes. No hardware commands were issued during testing.
- 44 Python tests passed across recipes, USB-6008 simulation, device checks and mock LabVIEW startup. Five additional mocked launcher scenarios covered startup, reuse, another reader, stale data and a missing device. The v2.0 main VI ran and closed offline with zero attempted writes. Live startup still needs a supervised check.
- All 24 VIs passed LabVIEW CLI mass compilation without ordinary compile errors. Strict graphics validation still flags 7,227 distinct drawing issues. The previous Next panel accounts for 5,379 and the two imported OPC backends account for 1,848. No new signatures appeared. Live timing, write verification and optional hardware still require supervised checks.

## Earlier offline verification on December 21

- The actual copied main VI ran with mock transport. Both alarm buttons selected the expected zone. A 1.375 V mock request passed and 5.1 V was rejected. A synthetic pressure reading appeared with units and disappeared when its file was removed. The hardware branch stayed inactive and attempted hardware writes remained zero.
- The Windows file picker loaded the example 18-38-18 recipe into both zones. Cancel preserved the existing recipe and left the error indicator clear. Both programmers stayed reset.
- Native checks covered 16 profile and label scenarios and 32 paired controller status cases. Python tests covered 12 USB-6008 cases and 9 recipe cases.
- LabVIEW CLI mass compilation succeeded with zero ordinary compiler errors on a byte-identical staging copy of all 24 VIs. **Strict graphics validation still fails.** The copied main diagram has 5,379 distinct graphics diagnostics. All were present among the original's 5,443 diagnostics in the same test. No new signatures appeared. This offline result does not validate physical hardware.

## Location and project

The furnace is in the **NanoLab cleanroom (Nanofabrication Laboratory), Room 1003, Electrical and Computer Engineering Building (ECEB), University of Illinois Urbana-Champaign**. Address: **306 N. Wright St., Urbana, IL 61801**. References: [official ECE laboratory directory](https://ece.illinois.edu/academics/instructional-labs), [ECE Building information](https://ece.illinois.edu/about/buildings/ecebuilding).

## Features

- Independent left/right recipes, each with up to eight ramp/dwell stages.
- Optional checkpoint synchronization for matching temperature recipes.
- Independent Run/Resume, Pause and Reset, plus paired Start/Resume, Pause and End.
- Actual temperature, working setpoint, measured heating/cooling rate and history charts.
- Requested and measured MFC flow in sccm, with separate Apply flow control.
- Named Save/Load recipes, planned profiles, input limits and verified parameter readback.
- Consistent warning cards and a separate physical Turn On confirmation.
- Serialized hardware commands, fresh-data checks, operation activity and CSV recording.

The real Eurotherm OPC and MFC/DAQ implementations are retained. Offline operation uses the existing mock command branches; it does not replace those implementations.

## Optional zone synchronization

**Synchronize zones is Off by default.** Enabling it alone never starts or resumes equipment.

| Recipe and switch | Behavior |
|---|---|
| Matching active recipes, switch Off | An advisory recommends enabling synchronization; independent operation remains available. |
| Different or invalid active recipes, switch On | The switch turns Off and explains the mismatch. |
| Matching recipes, switch On, successful Start both | Coordination begins after fresh RUN acknowledgements from both controllers. |
| Manual Pause/Run/Reset, edits or invalid feedback | Coordination suspends. Review both states and use explicit Start both to rearm it. |

Matching compares active stage count, targets, ramp rates, dwell durations after millisecond conversion, end action, minute units and dwell tolerance. It tolerates representation noise and ignores recipe names, the shared MFC request and unused rows.

The algorithm runs in the **existing serialized worker**. It checks fresh PV, working setpoint, programmer status, ramp/dwell pair and phase. An early zone can HOLD at a checkpoint while its partner catches up. Automatic Resume requires a HOLD requested by the coordinator, a newer valid acknowledgement, and consistent requested pair/phase metadata. Manual pauses are never automatically released.

Dwell readiness uses the configured holdback band; zero disables that PV-band test. Disabling synchronization leaves an already held program held. Use its Resume button after reviewing the state. Gas flow is unchanged.

This aligns program checkpoints within polling and queue latency. It does **not** make measured temperatures identical, provide simultaneous triggering, or reset native dwell countdowns to a common origin.

![Synchronization recipe warning](assets/synchronization-warning.png)

*The mismatch advisory uses the same card format as input and temperature notices. This is an offline test with synthetic flow feedback.*

## Recipe workflow

**Load → Edit → Apply & check → Run**

1. With the VI stopped, review the connection selection. Saved defaults leave **Connect before Run**, **Arm hardware writes** and **Synchronize zones** off. Run with LabVIEW's arrow to inspect **OFFLINE / MOCK** operation.
2. Click **Load recipe**, select the file and click **Open**, or edit both zones. Use **+ Stage** / **− Last stage** as needed. Unused trailing targets are normalized to the last active target; their ramp and dwell values are zeroed.
3. To switch from offline inspection to supervised hardware use, Close UI first. With the VI stopped, select Connect before Run, then run the VI for read-only monitoring. Follow the approved physical startup sequence and compare fresh panel temperatures with the physical controllers before arming writes.
4. **Apply & check** each zone. Wait for the relevant bars below the readings to say **Ready to run**. Loading alone does not apply settings or start equipment. On failure, review the bottom operation message before retrying.
5. For matching recipes, optionally enable **Synchronize zones**, then use **Start both**. Use independent controls when separate timing is intended.
6. The first temperature Start requires confirmation that the physical **Turn On** step was completed in the approved sequence. Software cannot sense the switch position. Cancel sends no Start.
7. Apply shared gas-flow requests separately with **Apply flow**.

### What happens during Apply & check

Press the button once for the selected zone. The activity message shows the current field and its position in the 26-field check. The counter includes unchanged fields.

1. The worker reads all 26 recipe settings before writing. A failed pre-read stops the operation.
2. It writes only changed settings. It confirms the selected DwellUnits by OPC readback before writing any stage values, then checks all 26 settings again after the writes. A timeout and an OPC transaction error have separate messages. Each field keeps one read connection open for up to eight attempts. After an uncertain sample or a verification mismatch, the worker waits 200 ms before requesting the next update. A failed or timed-out write stops the operation without an automatic resend.
3. After the settings match, the worker waits up to 10 seconds for two advancing temperature samples and successful status polls. This limit applies to the feedback wait alone. The controller must remain in RESET with the correct ramp units and writes armed.
4. The worker checks dwell tolerance separately. It skips a matching value and uses the same bounded read policy before and after a change.

**OPC quality 68** means the server supplied a last usable value whose current validity is uncertain. If it persists, check the named tag in iTools and confirm that the connection has recovered before trying again. A pre-read failure leaves that zone's recipe untouched. The worker requires quality 192 and a successful read to verify a value. [OPC DA quality codes](https://help.softwaretoolbox.com/faq/414)

If the check fails, read the bottom operation message. It identifies the zone and the failed check. A mismatch includes the requested and returned values. A failed write can leave some fields changed. Check the device settings before another Apply. **Ready to run** does not start either zone or change gas flow.

![First-start confirmation](assets/start-confirmation.png)

*This confirmation remains until Confirm or Cancel. The test used Cancel and issued no equipment command.*

Recipes are stored under **`C:\CVD_Recipes`** as `.cvdrecipe.json`. Saving an existing name retains its previous file in `history/`. The file schema remains **version 2**. Application metadata is **2.0**. Recipes do not store write arming, hardware addresses or synchronization session/ownership state.

### Pause and feedback

- **Pause left/right** sends HOLD to the selected programmer. Wait for its fresh **PAUSED (HOLD)** readback; Run then changes to **Resume**.
- Resume uses the existing RUN command and retained dwell progress. It does not reload the recipe or restart the dwell. HOLD extends wall-clock experiment duration.
- Paired Resume appears only when both zones have fresh HOLD readbacks. A manual temperature action suspends synchronization; explicit Start both rearms it after review.
- The pair number identifies a ramp/dwell **pair**, not its current phase. Synchronization reads phase separately.
- The rotating activity display describes software work, not heater power or cooling time.
- Commands are serialized. An in-flight operation may finish before a later Pause, End or Cancel request. Follow operation messages and fresh readbacks.

RampEv/DwellEv are event-output flags, not stage-enable switches or recipe terminators.

## Limits and warning cards

| Setting | Application behavior |
|---|---|
| Target | Finite; hardware Apply/Start also require fresh controller setpoint bounds. Those bounds do not certify the tube rating. |
| Ramp | **0–20 °C/min** for editing and preview. **0–5 °C/min** for Apply and Run. Zero creates an immediate setpoint step and warns. |
| Dwell | **0–5999 minutes**. Zero skips the timed dwell. |
| Holdback / dwell tolerance | **0 = Off**, or **1–3000 °C**. This is the supported range, not a recommended tolerance. |
| MFC request | **0–500 sccm**. Positive requests below 10 sccm warn that they are outside the rated control range and may command valve off. |
| Stage count | Whole number **1–8** per zone. |
| End action | **DWEL**, **SP2** or **RES**. OFF and CHN are not operator choices. |

**Dwell resolution** applies separately to each zone. If any active stage exceeds 60 minutes, the controller uses HOUR (HH:MM) for that zone. Every active dwell in that zone must then be a whole number of minutes. Otherwise it uses MIN (MM:SS) with whole-second precision. For a 3-hour 20-minute dwell, enter **200** on the panel. The controller displays **03:20**.

Invalid numeric edits restore the previous value and conservatively require Apply & check again. Input, synchronization and temperature notices share a consistent card geometry, text palette and secondary-button style. Transient cards hide after eight seconds or Dismiss; corrected conditions cancel obsolete queued advice. Physical Turn On confirmation remains until Confirm/Cancel. Recipe edits/loading cancel an unconfirmed Start.

During an active programmer state, fresh actual temperature **more than 20 °C above the current working setpoint** produces an advisory once per excursion. At SP 30 °C, exactly 50 °C does not warn; above 50 °C does. The reference follows programmed ramps. Stale/invalid data do not produce a temperature-deviation notice. **This advisory does not stop heating or gas flow.**

A falling setpoint does not provide active refrigeration; natural cooling can be slower than the requested ramp. The local quick start limits furnace ramps to 5 °C/min. The TFM family manual's stated 3 PSI tube warning does not define the pressure reference; the installation's 0.5 PSI relief setting is operator-reported and needs a verified record. Neither value is a recommended operating setpoint. Pressure monitoring and relief are physical equipment, not software interlocks. Tube ratings, purge conditions and safe unload temperature require verified laboratory records.

## Hardware and requirements

| Function | Existing configuration |
|---|---|
| Left zone | `COM4.ID001-3204` |
| Right zone | `COM4.ID002-3204` |
| OPC server | `opc://localhost/Eurotherm.ModbusServer.1/` |
| MFC setpoint output | `Dev1/ao1`, 0–5 V |
| Measured-flow input | `Dev1/ai0`, differential AI0/AI4 |
| Configured scaling | 0–5 V = 0–500 sccm; **100 sccm/V** |

Confirm these mappings against NI MAX, iTools and wiring before hardware use on another PC. Gas calibration and flow accuracy need independent verification; flow does not establish chamber pressure.

The workstation needs Windows, **LabVIEW 2026 32-bit**, NI-DAQmx for the configured USB-6008, Eurotherm iTools with `Eurotherm.ModbusServer.1`, and Python 3 with **pywin32** for LabVIEW ActiveX. Validation used Python 3.14. Python must be able to load the installed `nicaiu.dll` with matching bitness. Install the applications, Python and drivers separately.

Use `CVD_PYTHON` or the adjacent `labview-automation/runtime/python/python.exe` for a consistent interpreter. For an explicit interpreter:

```powershell
$env:CVD_PYTHON = 'C:\Path\To\Python\python.exe'
```

Launch LabVIEW from that session, or set the Windows user variable and restart LabVIEW. On another PC, select its checkout's snapshot and CSV paths; saved workstation paths are not portable configuration.

## Input monitoring, logging and shutdown

The desktop launcher handles read-only flow acquisition automatically. For manual startup, first verify that no other reader is using the channel.

```powershell
.\Start-MFC-Feedback.ps1
```

Select its `runtime/mfc-feedback.tsv`. Green input-fresh means recent successful acquisition, not calibration verification. Missing, failed or stale input is unavailable. Request shutdown with `Stop-MFC-Feedback.ps1`; **Close UI** does not stop this separate publisher. Do not start a second publisher for a channel already in use.

Choose an experiment name and CSV destination, then enable **Record CSV**. Existing columns include timestamps, session elapsed time, temperatures and **commanded** flow/voltage. The measured-flow chart is separate; measured flow and chamber pressure are not substituted into those CSV columns.

Pause holds a programmer; End/Reset returns it to normal control. Cancel pending clears queued requests; an executing operation may finish. These controls and Close UI do not isolate heater power or gas. A zero MFC request is not leak-tight isolation. Follow the approved physical shutdown procedure.

## Historical validation of the v1.2 base

Version 1.2 includes synchronization changes validated on December 11, 2026. Automated tests used OFFLINE transport and synthetic/mocked feedback, with **zero physical equipment commands**.

| Check | Result |
|---|---|
| Offline recipe, policy, runtime and checkpoint tests | **85 passed** |
| Native helper parity and request/acknowledgement checks | **135 passed** |
| Actual panel/events with OFFLINE transport and synthetic 20 sccm input | **18 passed** |
| Saved VIs reopened in a fresh process | **22 runnable VIs**, native state **1** |
| Original subVIs | All **17 unchanged** byte-for-byte |
| LabVIEW CLI | Exit **0**, **0 ordinary compiler errors** |
| Graphics validation | **7,132 historical signatures remain; clean graphics validation is false** |
| Physical synchronization / furnace performance | Pending locally supervised validation |

Of the graphics signatures, 7,131 match the latest baseline. The remaining lifecycle Flat Sequence finding also occurs in earlier records; no previously unseen signature was found in that comparison. This is a functional compile with unresolved drawing-heap findings, **not** a fully clean diagram-integrity result.

The A2.68 phase interpretation (mask 1 ramp, mask 2 dwell) was inferred from vendor MessageCentre metadata. Unknown/combined phase values suspend coordination. Confirm actual phase/HOLD behavior, acknowledgement timing and checkpoint alignment during supervised device validation. Software checks do not certify furnace safety or process performance.

Earlier evidence belongs to its dated release: 1.1.2 recorded 66 mocked UI checks, 14 reminder/input checks and 11 pure state cases. [CHANGELOG.md](CHANGELOG.md) and [VERSION_HISTORY.txt](VERSION_HISTORY.txt) retain that history; these counts are not added to the current results.

For a separate-process compile-only check:

```powershell
.\Validate-Project.ps1
```

The checker does not run the application or contact equipment. Its strict result can fail on documented graphics findings even when functional compilation succeeds.

## Project layout and releases

```text
project/                    LabVIEW project and 24 application VIs
assets/                     Reviewed interface screenshots
runtime/                    Local snapshots (not committed)
logs/                       Local experiment records (not committed)
tools/recipe_store.py        Named JSON recipe storage and Windows file picker
tools/alarm_ack.vbs          One-zone alarm review and acknowledgement
tools/valve_command.py       Guarded voltage request and mock transport
tools/usb6008_config.py      Optional channel validation and device checks
tools/Run-Recipe-Store.cmd   Python launcher used by the native adapter
tools/mfc_feedback_acquire.py
                            Independent read-only input publisher
Start CVD Control.cmd        Desktop or project entry point
Start-CVD.ps1                Coordinate discovery and read-only startup
tools/Start-iTools.ps1       Request scan and inspect the device list
tools/check_startup_device.py  Check device identity and fresh samples
tools/start_monitor.py       Open the exact VI and check fresh data
Start-MFC-Feedback.ps1       Start the input publisher
Stop-MFC-Feedback.ps1        Request input-publisher shutdown
Validate-Project.ps1         Separate-process CLI compile check
```

```mermaid
flowchart LR
    UI[Front panel] -->|Captured requests| Worker[Serialized worker and optional checkpoint coordinator]
    Inputs[Read-only OPC and input snapshot] --> Feedback[Fresh status, pair, phase, temperature and SP]
    Feedback --> UI
    Feedback --> Worker
    Worker --> Backends[Retained OPC and DAQ output VIs]
    Feedback --> CSV[CSV recording]
```

[Browse v2.0](https://github.com/Kwanic/CVD-Tube-Furnace-Control/tree/v2.0) · [Compare v1.2 and v2.0](https://github.com/Kwanic/CVD-Tube-Furnace-Control/compare/v1.2...v2.0)

Created by **Zhikuan Zhang**, December 2026. **Dane Sievers** assembled the furnace's gas and vacuum plumbing.
