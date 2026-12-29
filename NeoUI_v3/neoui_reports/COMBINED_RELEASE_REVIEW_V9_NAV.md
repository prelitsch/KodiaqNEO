# NeoUI v9 + navigation style, one-run INSTALL package v9-nav-c394c41fd54b-install

STATUS: ARMED INSTALL package (INSTALL_V9_NOW and INSTALL_NAV_NOW are included). One run of mod/command.sh from
M.I.B. writes to the car. PC-simulated only: neither v9 nor the permanent navigation install has run on the unit.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. Package: `C:\Users\aldin\Documents\Repos\Kodiaq Moding\NeoUI_v3\neoui_build\car_packages\v9-nav-c394c41fd54b-install` (233 files, 214894830 bytes).

## Owner approval

2026-12-28: "I approve the installation right now. Build a whole package so I can install it in one go, both v9 + Navigation styling update, ok?" and, after the shared-image side effects, "Yes, keep as built".

## What changes

1. Skin `/net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf`: 22100256 bytes SHA1 13290f1c342f73a78de0052d7fe083f72b4af1af (v8) becomes
   22090820 bytes SHA1 334dd819447a5a2378f02c3379531de36fff6222 SHA256 d851479c5d60d1cd69dc53bf9cf1988fc6780ccc4ae5d55f17cb44ec5f7b77d7 (v9).
   16 of 2345 images change (route panel 7, position window 9).
2. Navigation style folder `/net/mmx/mnt/app/navigation/resources/app/sk/eu`: the 201-file folder
   (version 10.0.1104) is renamed to `navigation/neoui_navstyle/eu.before` and a 208-file folder
   (the factory style ISO with the new images.cff, SHA1 dd1f6317cdc4ab40ac10a15117554a09e35340a7, version 10.0.1214) takes its place.
   This affects navigation under every skin.

The start animation is verified and never written. No other file on the unit is changed.

Shared images that change elsewhere too (static scan, can miss uses):

- 2298: Flat fill black -> graphite (22,22,24). Also logical 91 (flying window gradient, about 15 views), 243 (push-up window gradient, about 60 views: car, media, phone, navigation, sound), 403 (subspeller gradient, 10 views) and 2859 (firmware scaling test image).
- 1680: Logical 368 is the frame of every interactive split-screen window in Nmg, Nmn and Nwm, not only Position.
- 1151, 1150: Logical 309/310 are the title and close buttons of those split-screen windows. The pressed plate 1721 (logical 311) is unchanged, so pressing still shows the old v8 look.
- 1001: Also the drop-down arrow in setting lists (logical 1345, 1346, 1347; many car, sound, phone and navigation setup views).
- 1002: Logical 1336 is the general close icon: about 70 views (popups, media, phone, web, messages) get the round close button.
- 310, 311, 312, 313: Also the premium GPS icons (logical 2542-2545, view Ni); latitude and longitude also in view Nmihm.
- 1247, 1246, 1245, 135, 133, 136: View Nmn route options only.

## Order and behaviour

Skin check, navigation check (counting 22000 KiB for the skin), then only if both pass: skin install,
then navigation install only if the skin install succeeded. The checks write nothing on the unit (they write logs and
backups to the SD card). A part already in the wanted state is skipped, so a run can be repeated.

## Space

- Application partition: 167140 KiB free needed at the start (skin rule; the navigation rule is
  83185 KiB plus 22000 for the skin). Last seen free 201797 KiB BEFORE the v8 install left a backup of about
  21600 KiB, so about 180197 KiB is expected: a margin of only about 13057 KiB. If it is not enough, the skin
  check fails and nothing is written. Lasting use: about 21574 KiB (skin backup) plus 11272 KiB (navigation).
- Persist partition: 792 KiB (checked; not written).
- SD card: the package, 209859 KiB, plus at least 50488 KiB free after copying (live backups use about
  42436 KiB; a restore copies the v9 skin too, another 21574 KiB).

## Run

1. Full unit backup on another drive, external charger, car parked.
2. Copy to the card (commands in the hand-over), eject safely.
3. M.I.B. -> advanced_settings -> run_individual_script. Run once. Run time is unknown: the card files are hashed
   several times and the skin checks alone read about 200 MB twice. Do not press Back, remove the card or switch off.
4. The last line must be:

       NEOUI: FINAL SKIN=INSTALLED NAV=INSTALLED

   Before it, the skin part shows FINAL_STATE SKIN=v9 SPLASH=v8, END=INSTALL_COMPLETED, RUN_EXIT=0, and the navigation
   part shows NEOUI_NAV: RESULT=INSTALL_OK.
5. Delete mod/neoui/v9/INSTALL_V9_NOW and mod/neoui/navstyle/INSTALL_NAV_NOW on the PC, restart the unit and check the
   route options panel, Position window, popups and setting lists, the map (badges, icons, fonts, guidance and junction
   views), MENU, HOME, media, phone, car screens, speed limit sign and warning symbols.

Logs: mod/neoui/combined/combined.log, mod/neoui/v9/NeoUI_v9_result.txt, mod/neoui/navstyle/navstyle.log.

## If it does not end like that

- `SKIN=CHECK_FAILED` or `NAV=CHECK_FAILED`: nothing was written on the unit. Bring the logs back. If only navigation
  failed its check, v9 alone can be installed by deleting INSTALL_NAV_NOW and running again.
- `SKIN=FAILED(...) NAV=NOT_ATTEMPTED`: navigation untouched. Do not rerun; do not reboot after a CRITICAL line.
- `SKIN=INSTALLED NAV=FAILED(...)`: v9 stays installed. Read the NEOUI_NAV lines. The installer puts the previous folder
  back when it can (ROLLBACK_RESULT=previous folder in place and verified). After the cause is understood, running
  again with both markers skips the skin and installs navigation only.
- After a power loss: a leftover mod/neoui/v9/.run-lock must be deleted on the PC (copy the logs first). Leftover skin
  stage files on the unit stop every later skin run and no script removes them. A broken navigation swap is repaired
  with RESTORE_NAV.

## Restore

Delete both INSTALL markers first. Then create one or both empty files and run the same script once:

- `mod/neoui/v9/RESTORE_V8`: skin back to v8. Success: `SKIN=RESTORED`.
- `mod/neoui/navstyle/RESTORE_NAV`: previous navigation folder back (from eu.before, else from the SD backup in
  mod/neoui/navstyle/backup). Success: `NAV=RESTORED`.

With both, the line is `NEOUI: FINAL SKIN=RESTORED NAV=RESTORED`. An install marker together with any restore marker
stops the run. Keep this card: restore needs its live backups. Going further back than v8 uses the older packages'
folders, one at a time.

Installing again after RESTORE_NAV: nothing extra is needed; the kept folder has been moved back.

## Risks

- Whether the unit reads the app style folder instead of the map style ISO has never been seen on the car. The install
  can succeed and the map can look unchanged.
- Some icons and fonts may still come from the ISO.
- Folder rename with mv is untried on this unit. If it fails or power is lost between the two renames, navigation falls
  back to the factory ISO until RESTORE_NAV.
- The permanent navigation installer and this combined script have never run on the unit; no separate car precheck was
  run for v9 or for navigation. The navigation check expects exactly the folder the earlier probe showed and refuses
  anything else.
- No proven recovery if the screen or navigation fails to load or the unit does not boot; restore needs the M.I.B. menu.
- The v9 screens have never been seen on the car.
- Run time is unknown.
