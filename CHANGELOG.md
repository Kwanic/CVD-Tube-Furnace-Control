# Changelog

## [v2.0](https://github.com/Kwanic/CVD-Tube-Furnace-Control/releases/tag/v2.0) · December 26, 2026

- Added a Windows launcher for NI MAX, iTools, read-only USB-6008 acquisition and the LabVIEW monitor. A fresh iTools session requests a scan. Existing sessions keep their scan settings.
- The launcher checks for advancing MFC and temperature readings. It leaves a running VI untouched. New monitor sessions start with hardware writes, recording and synchronization off.
- Updated the native VI, project metadata, screenshot and recipe metadata. The recipe format stays at schema 2.

- Consolidated the working checkout in `cvd-control-next`. Kept both zone alarm buttons, single-dialog recipe loading, the locked run preview and independent MFC, pressure and valve displays. The optional pressure and valve channels remain disabled by default.
- Merged automatic MIN/HOUR selection per zone, dwell precision checks, confirmation of the units before stage writes and distinct timeout and transaction errors. Readback values save as minutes.
- Expanded planning and recipe storage to 20 °C/min. Apply and Run continue to enforce 5 °C/min. Higher planning rates show a notice.
- Preserved the complete December 21 log and the December 9 recording. New sessions default to `logs/cvd-next.csv`.
- Ran 122 native checks and 44 Python tests offline. Checked the desktop entry in dry-run mode and five startup scenarios with mocked processes. The CLI completed mass compilation. Strict checks still report existing drawing issues in the main diagram and the two OPC workers. Live startup needs a supervised check.

## Local changes to 1.2 — December 21, 2026

### Follow-up for intermittent OPC quality 68

- The left and right recipe workers and the dwell tolerance check keep each field connected while waiting for an updated sample. They allow up to eight reads per field with a 200 ms pause between attempts. No write is repeated automatically.
- The progress display identifies the field and attempt. An unresolved quality 68 blocks verification. The message distinguishes a failed pre-read from a failed check after writing.
- All 37 offline checks passed. These covered 13 recipe cases per zone, nine dwell tolerance cases and two worker integration checks. Both workers recovered after five uncertain readings and blocked a sustained quality fault. All 1,172 wires in the three changed VIs passed inspection. The strict compile check still reported the same graphics warnings. Live hardware verification is pending.

### Apply and verification

- Both zones pre-read the 26 recipe fields, write changed values only and verify the full recipe. Dwell tolerance also skips matching values.
- Added limited read retries and a 10-second feedback check before applying dwell tolerance. The temperature and health checks now use the same poll. Failed writes are never retried automatically.
- Added per-field progress and zone-specific failure messages with requested and returned values for mismatches.
- Checked 41 simulated cases, including two zone integration tests. All 22 VIs reopened in an executable state. The four modified VIs had zero broken wires. The strict CLI log check still flags the same 5,443 distinct graphics warnings as the pre-change baseline. Live OPC behavior remains untested.

## 1.2 — December 12, 2026

- Added **Synchronize zones**, saved Off by default. Matching active recipes with synchronization Off receive an advisory; enabling it with different or invalid recipes turns it Off and explains why.
- Added checkpoint coordination inside the existing serialized worker. An early zone can HOLD while the other catches up. Automatic Resume requires coordinator ownership, a newer accepted acknowledgement and consistent requested pair/phase metadata; manual pauses are never automatically released.
- Compared active targets, rates, millisecond dwell durations, stage count, end action, minute units and holdback, ignoring unused rows, recipe names and the shared MFC request.
- Required fresh temperature, working SP, status, pair and phase. Manual temperature actions, edits, stale/unknown feedback and failed acknowledgements suspend coordination; explicit Start both rearms it after review.
- Unified warning-card layout and secondary buttons. Transient Dismiss/eight-second behavior and persistent physical Turn On confirmation are preserved. Corrected conditions cancel obsolete queued advice.
- Retained all 17 original subVIs, real OPC/DAQ implementations, hardware mappings and recipe schema 2. Synchronization does not change gas flow.
- Consolidated the workspace to one current `cvd-control` project; old releases remain in Git tags and dated history. Updated native identity, recipe application metadata, README and screenshots to 1.2.
- Recorded **85 offline reference tests**, **135 native helper checks** and **18 actual-panel OFFLINE checks** with synthetic 20 sccm feedback. Tests issued zero physical equipment commands; all **22 VIs** reopen runnable in a fresh process.
- CLI exited **0** with **zero ordinary compiler errors**. **7,132 historical graphics signatures remain**: 7,131 match the latest baseline and one lifecycle finding recurs from earlier records. Clean graphics validation remains **false**; no fully clean result is claimed.
- Actual A2.68 phase/HOLD behavior, acknowledgement latency and checkpoint accuracy remain for supervised device validation. Coordination follows program checkpoints within polling latency, not equal measured temperatures or simultaneous native dwell-clock starts.

## 1.1.2 — December 7, 2026

- Clarified each zone's independent Pause/Resume workflow. A healthy, fresh HOLD readback changes its existing Run button to Resume; both-zone Resume is shown only when both programmers report HOLD. Resume retains the controller's dwell progress without reloading the recipe; the zones remain independent.
- Added compact per-zone program-state and ramp/dwell-pair feedback without obscuring the eight-stage recipe grid.
- Added an animated activity indicator and operation-specific messages for the serialized write/read/file worker. Software activity is distinct from heating, HOLD and passive cooldown.
- Kept Pause and End visible during software activity. Existing queued commands, guards and status writes are retained; a pending or in-flight operation may still finish. Acceptance of Pause/End requests during an already busy worker is not claimed by the current UI tests.
- Added a dated, checkable local version history. Kept the local working project path and offline/disarmed startup defaults.
- Recovered from an internal editor failure by restoring the unchanged source, using bounded scripting placement, and disabling Auto Grow with the correct Structure/FlatSequence property before adding objects.
- Recovered native compilation reports runnable state **1**. The fresh-copy CLI check returned exit **0**, zero ordinary compiler errors, **7,131 inherited graphics signatures** and **zero additional graphics signatures**. The existing graphics findings remain unresolved; a fully clean CLI result is not claimed.
- Passed **11 pure program-state/freshness cases** and **66 native UI checks** with mocked communication and filesystem boundaries. The UI run checked independent/paired Pause/Resume routing, HOLD captions, stale/unhealthy/unknown-state handling, operation messages and selected temperature-warning cases.
- Passed **14 additional OFFLINE reminder/input checks**: separate first-Start confirmation, Cancel, exact paired mock Start, once-per-session acknowledgement, restart reset, clean Close, ramp 6 rejection and ramp 0 STEP warning. No VI files were saved by those tests.
- The UI checks retained all 16 dwell fields and tested clock origins, without recipe reapply calls. They issued zero hardware calls, zero recipe-filesystem calls and zero production-control writes; pinned source and staged hashes remained unchanged.
- Visually reviewed the activity ring, paused feedback, eight-stage recipe view and warning captures. The final saved artifact passed the functional CLI check after startup-default cleanup: exit 0, no ordinary compiler errors, and zero additional graphics signatures. The same working project was updated while stopped and reloaded offline/disarmed; all 17 original subVIs are unchanged.

The following temperature-warning changes were developed on December 7 and are assigned to version 1.1.2; they were not a separately published version 1.1 release:

- Added independent +20 °C temperature-deviation warnings referenced to each controller's current working setpoint.
- Required fresh actual-temperature and working-setpoint data; suppressed notices while the programmer is reset.
- Integrated per-zone +20 °C warning logic into the VI. An eight-second modeless, dismissible advisory card shows actual temperature, working setpoint and difference; cards appear once per excursion and combine zones when needed. Internal warning flags remain hidden.
- Deferred temperature notices while the physical Turn On confirmation or another warning card is visible.
- Kept the warning advisory: it does not stop heating, reset a programmer or change gas flow.
- Earlier development checks passed 23 warning-logic tests and 19 native panel checks, including working-setpoint tracking, programmer-state gates and card dismissal/expiry. The current 66-check run additionally verified the strict threshold, combined advisory, recovery and rearming; it did not repeat every earlier case.
- Retained the original communication subVIs, OPC tags and DAQ channel mappings, with recipe schema 2 unchanged. The recovered version 1.1.2 compile comparison found no additional graphics signatures; inherited drawing-heap findings remain unresolved.

## Version 1.1 maintenance — December 6, 2026

- Combined each zone's recipe and dwell-tolerance Apply into one captured queue transaction.
- Ordered verification invalidation before queue submission.
- Used the current backend's matching-readback result directly for the dwell-tolerance permission, removing the mutable UI flag from that handoff.
- Published overall verification only after both checks finish; retained pending edits on failure.
- Added specific dwell-tolerance permission messages while preserving write arming, Reset, controller-health and Start checks.
- Retained the existing OPC and DAQ communication implementations and channel mappings.
- Passed 87 native tests with mocked communication, including both readiness bars and failure/disarm recovery.
- Compacted block-diagram geometry and rerouted wires. First-load CLI drawing-heap warnings remain unresolved and also occur in the pre-fix backup; native functional compilation passes.

The original `v1.1` tag is retained. The December 6 maintenance fixes and December 7 changes are included in annotated tag `v1.1.2`.

## 1.1 — December 6, 2026

- Compacted the MFC section while retaining the existing window size.
- Kept Request, Apply flow and Measured sccm visible; hid unnecessary voltage and command readouts.
- Added an Entry Limits guide and dismissible eight-second input warnings.
- Rejected invalid numeric entries and restored their previous values.
- Added complete-recipe checks at Apply and Start, including fresh controller setpoint bounds.
- Warned when zero ramp creates a setpoint step or a positive MFC request is below the rated control range.
- Cancelled pending Start confirmations after recipe edits or loading.
- Rechecked recipes on confirmation so a rejected request cannot claim a successful Start.
- Retained the physical Turn On confirmation, independent zone control and serialized write worker.
- Prepared portable Python launchers for recipe storage and read-only MFC feedback.
- Resolved the recipe adapter's launcher relative to its VI, removing the workstation-specific executable command.
- Updated project documentation and the panel screenshot.
- Normalized saved block-diagram geometry and checked the release copy in a fresh LabVIEW process.

The recipe file schema remains version 2. Existing OPC tags, DAQ channel mappings and hardware communication implementations are retained.

## 1.0

- Established the two-zone control panel with independent recipes, paired programmer actions, named recipe storage, holdback controls, temperature-rate analysis, MFC feedback and CSV recording.
