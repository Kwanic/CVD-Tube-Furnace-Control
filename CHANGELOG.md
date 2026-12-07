# Changelog

## Version 1.1 maintenance — December 6, 2026

- Combined each zone's recipe and dwell-tolerance Apply into one captured queue transaction.
- Ordered verification invalidation before queue submission.
- Used the current backend's matching-readback result directly for the dwell-tolerance permission, removing the mutable UI flag from that handoff.
- Published overall verification only after both checks finish; retained pending edits on failure.
- Added specific dwell-tolerance permission messages while preserving write arming, Reset, controller-health and Start checks.
- Retained the existing OPC and DAQ communication implementations and channel mappings.
- Passed 87 native tests with mocked communication, including both readiness bars and failure/disarm recovery.
- Compacted block-diagram geometry and rerouted wires. First-load CLI drawing-heap warnings remain unresolved and also occur in the pre-fix backup; native functional compilation passes.

The original `v1.1` tag is retained. Maintenance fixes are available on `main`.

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
