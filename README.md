# CVD Tube Furnace Control

**Version 1.2 · LabVIEW 2026 · Created by Zhikuan Zhang · December 2026**

A two-zone furnace control panel with independent recipes, optional program synchronization, verified readback, measured gas-flow monitoring and named recipe storage.

![Version 1.2 control panel](assets/front-panel.png)

*Offline interface test: temperatures are unavailable (NaN), and measured flow comes from a synthetic 20 sccm fixture. No equipment was connected or started by this test.*

## Location and project

The furnace is in the **NanoLab cleanroom (Nanofabrication Laboratory), Room 1003, Electrical and Computer Engineering Building (ECEB), University of Illinois Urbana-Champaign**. Address: **306 N. Wright St., Urbana, IL 61801**. References: [official ECE laboratory directory](https://ece.illinois.edu/academics/instructional-labs), [ECE Building information](https://ece.illinois.edu/about/buildings/ecebuilding).

There is one active application checkout. In the laboratory workspace, open:

```text
C:\Users\Tube Furnace\Desktop\MoS2\cvd-control\project\CVD_Control.lvproj
```

Open `CVD_Control.vi` from that project. Future updates modify this same checkout; previous releases remain in Git tags and the [dated version history](VERSION_HISTORY.txt).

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
2. Load a named recipe or edit both zones. Use **+ Stage** / **− Last stage** as needed. Unused trailing targets are normalized to the last active target; their ramp and dwell values are zeroed.
3. To switch from offline inspection to supervised hardware use, Close UI first. With the VI stopped, select Connect before Run, then run the VI for read-only monitoring. Follow the approved physical startup sequence and compare fresh panel temperatures with the physical controllers before arming writes.
4. **Apply & check** each zone. Wait for the relevant bars below the readings to say **Ready to run**. Loading alone does not apply settings or start equipment. On failure, review the bottom operation message before retrying.
5. For matching recipes, optionally enable **Synchronize zones**, then use **Start both**. Use independent controls when separate timing is intended.
6. The first temperature Start requires confirmation that the physical **Turn On** step was completed in the approved sequence. Software cannot sense the switch position. Cancel sends no Start.
7. Apply shared gas-flow requests separately with **Apply flow**.

![First-start confirmation](assets/start-confirmation.png)

*This confirmation remains until Confirm or Cancel. The test used Cancel and issued no equipment command.*

Recipes are stored under **`C:\CVD_Recipes`** as `.cvdrecipe.json`. Saving an existing name retains its previous file in `history/`. The file schema remains **version 2**; application metadata is **1.2**. Recipes do not store write arming, hardware addresses or synchronization session/ownership state.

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
| Ramp | **0–5 °C/min**. Zero creates an immediate setpoint step and warns. |
| Dwell | **0–5999 minutes**. Zero skips the timed dwell. |
| Holdback / dwell tolerance | **0 = Off**, or **1–3000 °C**. This is the supported range, not a recommended tolerance. |
| MFC request | **0–500 sccm**. Positive requests below 10 sccm warn that they are outside the rated control range and may command valve off. |
| Stage count | Whole number **1–8** per zone. |
| End action | **DWEL**, **SP2** or **RES**. OFF and CHN are not operator choices. |

Invalid numeric edits restore the previous value and conservatively require Apply & check again. Input, synchronization and temperature notices share a consistent card geometry, text palette and secondary-button style. Transient cards hide after eight seconds or Dismiss; corrected conditions cancel obsolete queued advice. Physical Turn On confirmation remains until Confirm/Cancel. Recipe edits/loading cancel an unconfirmed Start.

During an active programmer state, fresh actual temperature **more than 20 °C above the current working setpoint** produces an advisory once per excursion. At SP 30 °C, exactly 50 °C does not warn; above 50 °C does. The reference follows programmed ramps. Stale/invalid data do not produce a temperature-deviation notice. **This advisory does not stop heating or gas flow.**

A falling setpoint does not provide active refrigeration; natural cooling can be slower than the requested ramp. The local quick start limits ramps to 5 °C/min. The TFM family manual's stated 3 PSI tube warning does not define the pressure reference; the installation's 0.5 PSI relief setting is operator-reported and needs a verified record. Neither value is a recommended operating setpoint. Pressure monitoring and relief are physical equipment, not software interlocks. Tube ratings, purge conditions and safe unload temperature require verified laboratory records.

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

Requirements: Windows, **LabVIEW 2026 32-bit**, NI-DAQmx for the configured USB-6008, Eurotherm iTools with `Eurotherm.ModbusServer.1`, and Python 3. Scripts use the standard library; validation used Python 3.14. Input acquisition requires Python able to load the installed `nicaiu.dll` with matching bitness.

Launchers try `CVD_PYTHON`, an adjacent `labview-automation/runtime/python/python.exe`, `py -3`, then `python.exe` on PATH. For an explicit interpreter:

```powershell
$env:CVD_PYTHON = 'C:\Path\To\Python\python.exe'
```

Launch LabVIEW from that session, or set the Windows user variable and restart LabVIEW. On another PC, select its checkout's snapshot and CSV paths; saved workstation paths are not portable configuration.

## Input monitoring, logging and shutdown

The independent publisher acquires measured flow without writing analog outputs. Start it only after confirming that another reader is not using the channel:

```powershell
.\Start-MFC-Feedback.ps1
```

Select its `runtime/mfc-feedback.tsv`. Green input-fresh means recent successful acquisition, not calibration verification. Missing, failed or stale input is unavailable. Request shutdown with `Stop-MFC-Feedback.ps1`; **Close UI** does not stop this separate publisher. Do not start a second publisher for a channel already in use.

Choose an experiment name and CSV destination, then enable **Record CSV**. Existing columns include timestamps, session elapsed time, temperatures and **commanded** flow/voltage. The measured-flow chart is separate; measured flow and chamber pressure are not substituted into those CSV columns.

Pause holds a programmer; End/Reset returns it to normal control. Cancel pending clears queued requests; an executing operation may finish. These controls and Close UI do not isolate heater power or gas. A zero MFC request is not leak-tight isolation. Follow the approved physical shutdown procedure.

## Validation and remaining checks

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
project/                    LabVIEW project and 22 application VIs
assets/                     Reviewed interface screenshots
runtime/                    Local snapshots (not committed)
logs/                       Local experiment records (not committed)
tools/recipe_store.py        Named JSON recipe storage
tools/Run-Recipe-Store.cmd   Python launcher used by the native adapter
tools/mfc_feedback_acquire.py
                            Independent read-only input publisher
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

[Browse v1.2](https://github.com/Kwanic/CVD-Tube-Furnace-Control/tree/v1.2). Requested releases update this same checkout, native identity, recipe application metadata, README, screenshots and changelog, then receive a new Git tag. Old project folders are not needed to retain release history.

Created by **Zhikuan Zhang**, December 2026. **Dane Sievers** assembled the furnace's gas and vacuum plumbing.
