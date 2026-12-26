# NeoUI v3 car-run review package v3-9d7b6601a7d1-ed28674487ba

STATUS: PC-VALIDATED REVIEW PACKAGE. Installation is compiled locked (`RELEASE_APPROVED=0`, `SKIN3_CONFIRMED=0`). Default run is PRECHECK with SD logging. A marker alone cannot enable a write. No install/restore marker is supplied. Review this report and resolve the selected-skin observation before a separately authorized release is generated. Do not edit gate constants or hashes to bypass the lock.

Firmware: MHI2_ER_SKG13_P4526 / MU1440 only. Target: /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf. This is a versioned replacement of M.I.B.-derived skin3; it adds no independent selectable skin. No skin0/1/2, selector, viewhandler, ambience map, road colors, map engine or safety icons are changed.

Expected v2 predecessor: 32861680 bytes; SHA1 28e26e2603497571663a93b303e930a2d4787f50; SHA256 cfe0aabb1e67e2ea06a07ea365fc24f69e3901e0508a02e87ab8525b92dac103.
Candidate: 32797052 bytes; SHA1 2787801d63ae74483b3d005a673a10e1c723e5b1; SHA256 9d7b6601a7d1614b453a4b8428efeeff2daef9684471ff33f54fecb56d1cee09.

All 94 v2 changes (including 74 MENU/foundation changes), 106 protected MENU/foundation records and every unmapped record are preserved byte-for-byte. The visual build decodes and verifies all 2,345 records. Independent reconstruction to exact v2 bytes passed on PC. Exact mapped IDs/states/dimensions/alpha/evidence and pixel/record hashes are in review/visual_build_manifest.json; the gallery review/previews/index.html is decoded-resource comparison, not vehicle rendering proof.

The same precheck function is mandatory for PRECHECK, INSTALL and RESTORE. It verifies firmware/MU, source/payload/recovery identities, numeric permissions/owner, all four skin3 metadata hashes, current-state stability, raw df/mount output and capacity. Device checks use SHA1 plus exact bytes (field-tested utility); SHA256 is additionally checked when available. SHA256 is mandatory on PC. Missing date is not bypassed by a guessed timestamp: precheck runs in the same invocation immediately before a write.

Space guard: 198613 KiB app free required (v2 copy + payload staging + rollback staging + 100 MiB reserve); screenshot free 326097 KiB is historical only. Fresh app and SD capacity is measured every run. SD requires a full live backup plus 8 MiB log reserve. Existing backup bytes are checked and never silently overwritten. Actual numeric mode/uid/gid are read, saved on SD, applied to staging and verified; 777 is not assumed.

SD log setup performs write/readback and sync, with the previously observed SD-only remount if read-only. It aborts before application access on log initialization failure. Every child stdout/stderr line is saved in mod/neoui/v3/sessions/session_N.log; completed sessions are appended to mod/neoui/v3/NeoUI_v3_result.txt. Read the numbered session first after interruption; aggregate append may not yet have happened. If the SD is full/removed or power fails, logging cannot be guaranteed.

Writable path: independently verified live v2 SD backup + saved attributes; app RW remount; verified on-device v2 backup; adjacent verified staging; final predecessor recheck; same-filesystem rename; sync/final hash+attributes; RO remount. Failures are distinguished as pre-write abort, staged-but-not-replaced, verified new bytes with RO failure, rollback verified, or critical rollback failure. Backups are always preserved. A temporary file left by a failed step is removed only while the target is verified unchanged; otherwise it is preserved for diagnosis. Default precheck never remounts/writes the application. Stale stages, conflicting markers, unknown hashes or failed dependencies stop the run. A per-package SD lock prevents overlapping runs and blocks after an interrupted lock.

Simulation: 20 test methods, 64 engine invocations using synthetic files and mocked QNX utilities. Successful install/restore, strict no-app-write precheck, missing dependencies/payload, wrong firmware/MU/hash/metadata, capacity, stale files/markers/backups, copy/staging/attributes/rename/hash/sync/remount failures, rollback failures and signal interruption are covered. Shell syntax is checked with Git for Windows Bash. These are PC tests, not QNX hardware tests; command status, ownership and mount behavior are modeled. The new package is not vehicle-tested.

Remaining approval gates: selected skin3 has not been observed; user must inspect this release report and explicitly authorize installation. QNX atomic rename, remount behavior and power-loss durability are not guaranteed by simulation. A corrupted MCF or interrupted filesystem write may prevent GUI/GEM loading, making script rollback unavailable. This package cannot honestly be described as absolutely fail-safe.


Archive: `neoui_build\car_packages\v3-9d7b6601a7d1-ed28674487ba.zip`

ZIP SHA256: `56d91c3f7e3609e147e7df6960663afcfcb1c68726515869821bc2c20b0fdae7`
