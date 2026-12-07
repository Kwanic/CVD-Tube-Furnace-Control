# Changelog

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
