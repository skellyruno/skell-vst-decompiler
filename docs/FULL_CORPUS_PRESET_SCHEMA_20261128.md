# Full recovered corpus and preset-schema census — 2026-11-28

Parent 55209ce925b16dbb97424f0832dafbaa7869f48e; eight exact-commit CI workflows completed successfully. This batch extends all-target read-only research. No vendor execution, code or implementation reconstruction, protection bypass, production DSP changes, or new commercial behavior-completion tier. Prior reports preserved.

## Recovery
Reused cached verified four-part VMR archive and Nov26 Quick4 kit (13/13 manifest checks). Recovered 13 non-VMR x64 corpus binaries and the two legacy inputs (Evo x86 and Flangus x64 legacy format) through owner Library listings. Each of the 13 exact SHA-256 and raw exception directory counts matches historical census. Both legacy SHA-256 values match; Flangus ZIP and DLL verified, 11,871 raw exception records. WaveShell exact SHA matches historical container; not an IR1 processor fingerprint. 44/44 x64 corpus plus two legacy binaries available, 47th planning target IR1 not individually identified. No private source binaries uploaded.

## Serialized preset schema
Verified source archive part hashes and combined SHA before/after each pass. Parsed all 531 EPF XML documents: 391 standalone module presets, 140 rack documents. 139 rack documents use SlotPresets, one uses SlotStates. 606 nonempty embedded module preset packages match descriptor IDs, 512 empty slots, two nonempty state records in the distinct SlotStates format excluded from the preset parameter census. Preserve distinction rather than silently treating state as preset. 30/31 modules have one consistent observed typed schema each, 217 module-specific float64 field identities (same label in different module counts separately), zero type conflicts; Classic Instruments absent from this preset corpus. These are serialized field identifiers/types, not verified host public control IDs, ranges, automation or DSP. No parameter values, preset payloads, private preset names or detailed vendor fields in Git. Aggregate counts and schema hashes only. Original reader uses size limits, rejects DTD/entity declarations, NUL encodings, duplicate or missing identities, wrong state schema and mismatched fingerprints. Ten local focused regression tests passed. Initial strict eight-slot preset-only assumption failed on SlotStates; separated the distinct legacy state container, reran complete audit. Exact output bytes reproduced on second full run.

## Recovered external module survey
Reused prior bounded ordinary .text sampling tool. Exact binary fingerprints checked before/after. Four stratified plus four raw marker-count selected complete bounded extents per accepted module; old-window overlap possible. Auto-Key did not satisfy strict ordinary .text mapping guard: zero windows, metadata only, no alternate section/protection analysis. Remaining 12 x64 modules each eight regions: 96 windows, 144,714 bytes, GNU/LLVM agreement 31,297 sites / 143,749 inferred bytes, 9,299 selected FP sites, 86 mnemonic/span disagreements, 103 one-decoder-only sites. 54 arithmetic-heavy regions, six cross-module identical instruction-shape flags; 48 unflagged, not evidence of unique DSP or runtime reachability. Exact rerun output. Trackspacer read-only scope, recreation exclusion retained. Raw operand data and disassembly not exported. Evo and Flangus receive metadata identity recovery only; no new legacy code analysis.

## Next evidence gates across families
Compressor/gate: qualified public control readback plus fixed-level sweeps and attack/release/hold captures. EQ/color: per-control level-matched sweep and harmonic measurements. Clipping: reference ceiling, frequency/alias and latency measurements. Stereo/modulation: separate L/R inputs, width/phase and time-varying trajectories. Pitch/key: calibrated notes and glides plus licensed host and real vocal holds. Rack/suite: documented processor identity, public controls and isolated stage captures. IR1: supported licensed host identity, impulse response and tail captures. No commercial reference audio captured in this session; no claim of completed behavior mappings.

## Reproduce
From benchmarks/vmr_corpus:
```sh
python -m unittest -v test_family_audit
python family_audit.py MANIFEST.json PART001 PART002 PART003 PART004 --binary-root PRIVATE_BINARIES --plan external_plan.tsv --output NEW.json
python external_scopes.py PRIVATE_BINARIES external_plan.tsv NEW_SCOPES.json
```
Reports: reports/family_audit_summary.json and reports/external_scope_summary.json. Six source/report Git blobs matched exact local snapshots; optional local field-name output never committed. Parent CI all eight pass; new CI pending. No new UI edits, VST3 or release work.
