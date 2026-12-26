# NeoUI v3 current state

## Stabilization pass, 2026-12-26

This section supersedes the package and test statements below. Fixed: `build.ps1` aborting when its output was redirected; the packager and installer test picking the WSL `bash` alias; the collector test's redirection parser and missing `cat` mock; the collector receipt when `info.txt` has no final newline; three tracing scripts not finding `lsd.jxe` under `Complete initial SD Card Data/`; installer handling of a second signal or failed sync during rollback, incomplete temporary files and misleading outcome lines. Installation gates are unchanged and locked.

Current car review package: `neoui_build/car_packages/v3-9d7b6601a7d1-ed28674487ba.zip`. The older `...-56e90de25aa3` package predates these fixes; do not use it.

Tests (PC only): visual 10, installer 20 (64 simulated runs), PNG fixtures, collector 27 cases plus 8 receipt checks, all passing.

Open: RESTORE still refuses a target that is neither the exact v3 nor handled by rollback (design decision, review before unlocking). The collector copies under `neoui_build/*_precheck_sd/` are historical and were not regenerated. `check_media_bt.py` and `check_vehicle_nav.py` must run after their builder and `verify_restore.py`. `Kodiaq Backup/` currently holds only logs; the full backup is under `Complete initial SD Card Data/`.

Normal `build.ps1` uses `tools/build_visual_revision.py`, the exact v2 pilot MCF and the locked 54-resource design catalog. The expanded skin3 collection adds 1,501 offline masters, including all 94 v2 records. Together there are 1,555 editable PNGs and a searchable gallery at `neoui_previews/SKIN3_ICON_MASTERS.html`. All 2,345 records were resolved through the firmware image table. The packager requires separate runtime and shared-use review for edits outside the original design set.

The latest normal build is `neoui_build/visual_builds/v3-f96773b34e378972eed9/`. Its candidate is 32,797,052 bytes, SHA-1 `2787801d63ae74483b3d005a673a10e1c723e5b1`, SHA-256 `9d7b6601a7d1614b453a4b8428efeeff2daef9684471ff33f54fecb56d1cee09`. It changed zero records against the prior candidate. All 94 v2 changes, including 74 MENU/foundation changes, and all 106 protected MENU/foundation records were preserved. The normal build verified deterministic packing and exact predecessor restoration.

For a mapped edit, save the local RGBA PNG with unchanged dimensions, alpha mask and transparent RGB bytes, then run `./NeoUI_v3/build.ps1 -Changed 'mapped.semantic.name'`. Declare all edited variants. The offline builder permits declared expanded edits and rejects undeclared edits, unexpected sources, corrupt PNGs or MCFs, and geometry or alpha changes. The car packager rejects changed records outside the original 54-resource design set pending review. `latest.json` points to the latest successful offline build.

See `VISUAL_EDIT_GUIDE.md` for commands, prerequisites, comparison with earlier versions and preview limitations; see `VISUAL_PIPELINE_VALIDATION.md` for the validation evidence. Existing original masters and historical source containers are preserved. Generated MCFs, derived PNGs, snapshots and previews remain local and ignored by Git.

The user-provided live screenshots identify skin3 as the v2 pilot by SHA-1/size and show collector exit 0 and stable bytes. The user confirms matching skin3 info.txt and working v2 startup/MENU after reboot. Selected skin remains unconfirmed, SHA-256 and UTC are unavailable on-device, and QNX mount/install/rollback validation still requires review. These installation gates are separate from a completed PC build. The installed-baseline/selected-skin policy gates remain null and release_ready remains false. The visual-build artifact contains no installer and `-Mode Release` refuses; the separate car-run review engine is described below.

The existing `v3-9d7b6601a7d1-56e90de25aa3.zip` is the locked SD precheck package. The ZIP checksum and payload match. Its report packages the previous visual manifest with 54 entries, while the latest manifest has 1,555. The packager source changed, so rebuild it with `-Mode CarPackage` for current review metadata. The saved ZIP remains suitable for the planned precheck. Its release approval and selected-skin gates are set to `0`.

`-Mode Test` passed all 10 tests and the normal build passed. `-Mode CarTest` initially failed because Windows selected its WSL Bash alias without an installed distribution. It passed all 17 tests and 52 simulated engine runs when retried with Git for Windows Bash first on PATH. See `HANDOFF.md` for both results and the local logs.

Historical `DesignRehearsal` and `IconRehearsal` modes remain explicit v1 design demonstrations. They are not the normal PNG-edit build path. Independent extra selectable skin support remains UNKNOWN; current candidate is a skin3 fallback, not a new slot. No SD or vehicle operations are performed by the visual revision pipeline.

## Fine line icons, 2026-12-26

The latest visual build now contains 35 redrawn nav and media records (see `VISUAL_CHANGELOG.md`). The current locked car review package is `v3-a29276762ef1-9f23d8aab687`, which contains them; older packages do not.

First precheck on the car (2026-12-26) stopped with `LOG_SETUP_FAILED=missing rmdir; application untouched`. The lock is now a file, `chown` is used only when ownership differs, and the installer tests run with only unit-known commands on PATH (23 pass). The fixed package has not yet run on the car.

Second precheck reached the launcher log (SD remount worked) and stopped with a ksh syntax error: `hash` is a predefined ksh alias. The function is now `file_sha1`, and the installer tests load the ksh default aliases (23 pass). Not yet run on the car.

Third run, 2026-12-26, package `v3-a29276762ef1-9f23d8aab687`: **precheck passed on the car** (`PRECHECK_OK APPLICATION_WRITES=0`, `RUN_EXIT=0`; evidence: user photos of the console). MHI2_ER_SKG13_P4526 / MU1440; installed skin3 matches the v2 pilot; mode 777, owner 0:0; app free 326097 KiB (198420 required); four metadata hashes matched. Selected skin is still not confirmed and both install gates remain 0.

Selected skin observation, 2026-12-26: user photo of MENU with Radio held shows a cyan pressed line. The original M.I.B. record is green and v2 is cyan, so the v2 skin3 is on screen. Both install gates are still 0, awaiting explicit install approval.

2026-12-26: owner approved the v3 install and accepted that recovery is not guaranteed if the screen fails to load (`changesets/install-approval.json`, candidate-specific). Install package `v3-a29276762ef1-45e9fee56406-install` built; 25 installer tests pass. Not yet run on the car.

## v3 on the car, 2026-12-26

Owner installed `v3-a29276762ef1-45e9fee56406-install`; photos after it show MENU loading, fine line icons on the navigation bar (red mute slash intact), and the new disabled transport icons, playlist, setup and Bluetooth card on the media screen. Not yet seen: the installer console result, enabled and pressed media states, HOME, list highlights, vehicle screens. RESTORE has never run on the car. The car should now hold candidate SHA-1 `98e856d0193cc31985d10eee8f5c619a177607f0` (confirm with the next precheck); the next release must use it as the expected predecessor instead of v2.

## v4 on the car, 2026-12-26

Owner approved and installed `v4-a0b183fa7720-03ceb2fb9a31-install` and reports that it works and all the new designs show. The installer console result was not reviewed here, and RESTORE has never run on the car. The car should now hold candidate SHA-1 `2ae3321d2b7a832e36e6911276378098e010b86a` (confirm with the next precheck); the next release must use it as the expected predecessor instead of v3. The owner wants further design improvements later.
