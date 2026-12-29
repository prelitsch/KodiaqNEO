# NeoUI v3 current state

## Latest state, 2026-12-28

This section and the dated sections at the end supersede older statements below.

**On the car:** v7 skin and v7 start screen (owner reports a successful install), and the v6 navigation badge file.

| File | SHA-1 | Bytes |
|---|---|---|
| `skin3/images.mcf` (v7) | `b2ce9a695ebed7e7c1fa8578a73dfdc525f6d57f` | 22,100,940 |
| `/mnt/persist/var/splash.canim` (v7) | `e57bc0cf47449f66220c68945ad76148454d4548` | 145,804 |
| navigation `images.cff` (v6, style A) | `aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3` | 8,627,522 |

**Next:** confirm the v7 screens after a reboot. Then find out where navigation really gets its badges (see "Open: navigation badges").

**Open: navigation badges.** The v6 file was written and verified, but after a full reboot both the map and the Sonderziele list still show the old blue badges. Unconfirmed causes: another source (navdb `navigation_styles_SK_EU.iso`, a second copy) or a navigation cache. Agreed plan: a read-only script that finds every copy or source on the unit, only after v7 is confirmed.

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

## v5 with the changed start animation, 2026-12-27

The car splash backup ran successfully: `/mnt/persist/var/splash.canim` is 419130 bytes, SHA-1 `07c7f7cd41722baf98a5815770eeea143bf94393`, identical to the factory standard animation, mode 644, owner root.

The v5 car engine now also handles the B2 start animation (64013 bytes, SHA-256 `b479e688db39466d97319175130ab287fbeaf878f3f444c2d4b8fc82b66fc7ce`): precheck verifies and backs up the car's file, install stages it, replaces the skin, then renames the animation, and RESTORE_V4 returns whichever of the two is changed. The new package has `-splash-` in its name and is precheck only; see `CAR_RUN_RELEASE_REVIEW_V5.md`. The earlier v5 package without the animation is kept.

Not established: the changed animation has never run on any car, the program that plays it was not found, there is no tested recovery if the unit fails to boot, and it is unknown whether persist is writable as mounted, what `df` prints for it, or how much space it has. A future approval record must name `splash_sha256` as well as `candidate_sha256`.

## v5 on the car, 2026-12-27

Owner accepted the risk and installed `v5-a1b69290aa37-splash-92f2e0f3dd26-install`: `INSTALL_COMPLETED`, SKIN=v5 SPLASH=neoui. Photos show the new start screen playing after reboot. RESTORE has never run on the car. Media, phone and settings screens have not been checked since v5.

## v6 prepared, 2026-12-28

Car photos showed leftover old graphics: page arrows, green leaf and blue map badges (`LEFTOVER_TRACE.md`).

- Skin v6 changes 18 records against v5 (arrows, leaf B and its backdrop): 22,773,028 bytes, SHA-1 `2b15839ea2501818629979416e2e9336ddeec189` (`V6_BUILD.json`).
- Map badges live in the navigation `images.cff`, outside every skin, so the change applies to all skins. Style A (slate, rounded) changes 204 of 3347 entries: 8,627,522 bytes, SHA-1 `aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3`.
- The original navigation files were backed up from the car with `tools/nav_backup/` and match the firmware extract.
- Precheck package `v6-fe277db275aa-nav-618616a1077a` (see `CAR_RUN_RELEASE_REVIEW_V6.md`). All install gates are 0; `changesets/install-approval.json` still holds the v5 approval only.

The installer now replaces two files: skin and navigation images. It no longer handles the start screen. PC tests: 38 methods, 246 engine runs, all passing. One double fault (sync fails during rollback) can leave skin v6 with factory badges; restore recovers.

Not established: the two-file engine and the new badges have never run on the car, it is unknown whether navigation keeps `images.cff` open, and there is no tested recovery if the screen or navigation fails to load. Installing needs explicit approval covering both files.

Car files, the start screen artwork builds (`neoui_build/splash/`) and `neoui_workspace/` stay local and out of Git.

## v6 on the car, 2026-12-28

Precheck passed, the owner accepted the risk for both files, and `v6-fe277db275aa-nav-2b9dabf55c16-install` ran: `FINAL_STATE SKIN=v6 NAV=neoui`, `END=INSTALL_COMPLETED`, `RUN_EXIT=0` (console photo). The new skin showed after reboot (leaf icon). The map badges did not change.

## v7 on the car, 2026-12-28

**Look chosen by the owner:** Classic CarPlay style, softer horizon glow background that still follows the ambient colour, muted icons, switches, neutral graphite selection with lighter pressed and selected states, a dog photo on the start screen and on five no-picture images (1723, 1754, 1758, 1919, 2134).

**Build:** `tools/build_v7.py`, `V7_BUILD.json`. 428 of 2345 records differ from v6, with geometry unchanged and a byte-exact restore to v6. No safety or status symbol changed. The start screen keeps B2's program and image sizes. The dog photo is a local file (`NeoUI_v3/neoui_workspace/dog_source.png`), not in Git; the build needs it.

**Installer:** the v7 engine is the v5 engine (skin and start screen) with new names, hashes, markers and predecessors plus two more reference checks. It does not read or write the navigation file. PC tests: 38 tests, 227 engine runs, all passing.

**Install:** the owner waived a separate precheck visit and approved the build; `v7-07ad7718ea25-splash-7084448f7b79-install` ran and the owner reports success. No console photo or log was reviewed.

**Not established:** the v7 screens after reboot, RESTORE_V6 on the car, and recovery if the unit fails to start. No list selection highlight or settings card was made (no mapped bitmap), and navigation guidance arrows are still cyan. RESTORE_V6 returns the v6 skin and the B2 start screen.

## v8, navigation findings and the v9 package, 2026-12-28/29

**On the car:** v8 skin (SHA-1 `13290f1c342f73a78de0052d7fe083f72b4af1af`, 22,100,256 bytes) and v8 start screen (`4834fa384be0e2b1ff09931a3a437deae60f2075`). Installed and verified per console photo and log. The open items in the sections above about the v7 screens and the navigation badges are superseded.

**Navigation badges, cause found:** navigation uses the valid style folder with the highest version. The mounted map style ISO (10.0.1213) wins over the app partition folder (10.0.1104), so the v6 file was never read. A temporary SD card override with version 10.0.9999 showed the new badges on the car; it was then switched off.

**Built, not yet installed:** package `v9-nav-c394c41fd54b-install`. One run installs the v9 skin (route options and Position window restyle; several images are shared with other popups and windows) and then the permanent navigation style (folder version 10.0.1214 on the app partition, subtler group markers). See `COMBINED_RELEASE_REVIEW_V9_NAV.md`. PC tests with mocked unit tools: skin 45/45, navigation 17/17, combined 14/14. The SD card copy was verified on the PC (233 files).

**Not established:** v9 screens on the car, whether the unit reads the app partition style folder instead of the ISO, run time, RESTORE_V8 and RESTORE_NAV on the car, recovery if the unit fails to start.

**Space:** the unit has room for this release only by an estimate with about 13 MB margin; a later skin release needs the old on-unit backups dealt with first.
