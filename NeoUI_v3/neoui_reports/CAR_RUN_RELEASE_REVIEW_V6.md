# NeoUI v6 + navigation images car-run review package v6-fe277db275aa-nav-618616a1077a

STATUS: PC-VALIDATED REVIEW PACKAGE ONLY. Nothing here has been run or seen on the vehicle. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0, NAV_APPROVED=0): a marker alone cannot write. A run is PRECHECK only.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One run writes two files.

Skin: /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf
- expected predecessor (v5): 22763224 bytes, SHA1 2a48204e86b955e4ef3d0c6daf0b72b2c149dbb9, SHA256 a1b69290aa37c44ceeb7b0dcc078dd3f3871acfb4d27863e69cee75f29b23688
- candidate (v6): 22773028 bytes, SHA1 2b15839ea2501818629979416e2e9336ddeec189, SHA256 fe277db275aa14fdca3380b4136365e93dfbef7d0a7728786a7ec8dad1ed3981

Navigation images (separate gate NAV_APPROVED): /net/mmx/mnt/app/navigation/resources/app/sk/eu/images.cff
- expected predecessor (original): 8630989 bytes, SHA1 7ddc1c0545b4077cb904c26b57302925ea10360e, SHA256 c0cd0d5e14bd008953661a65ad3fcffa23b81350730c0f51800b5886f9882d20
- candidate (rounded slate map badges, style A): 8627522 bytes, SHA1 aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3, SHA256 07df214b109297331040acb373d9200e67e06a8e98a5b9f641fef90f5d2361aa
- read only, must match for install: /net/mmx/mnt/app/navigation/resources/app/sk/eu/resourceConfig.xml, SHA1 86d6bb32c04043f96cc8d711e1b5c19b42817e32

The start animation is not written and not read; it stays as it is.

Skin records changed: 18 of 2345 (arrows 6, leaf option b 11, green score backdrop 1). Navigation entries changed: 204 of 3347 (category badges, cluster stacks and their map shadows). Image sizes are unchanged and both files restore to their exact predecessors on PC. The navigation file applies to all skins, not only skin3. review/previews holds PC renderings, not vehicle screenshots. The map badge alpha footprint differs from the original (rounded outline).

Application free space required: 194394 KiB (last seen free: 249803 KiB), measured again on every run. SD free space required: 38861 KiB. Backups left on the unit by earlier installs are not touched.
Simulation: 38 test methods, 246 engine runs on PC with mocked QNX tools.

## How one run behaves

- Both files are checked first. SD backups of both are made and verified before any application write; unit backups of both before any rename; both new files are staged and verified beside their targets; then the two same-filesystem renames run back to back.
- INSTALL is all or nothing: if the second file fails, the first is rolled back. Each file is reported separately (SKIN_..., NAV_... lines) and the log ends with FINAL_STATE SKIN=.. NAV=...
- INSTALL requires both exact predecessors. MIXED_STATE (only one updated) is resolved with RESTORE_V5.
- RESTORE_V5 restores each file as its own step. If the second fails, the first stays restored (it is the known good file) and the failed one is put back as it was before the run; run it again.
- RESTORE_V5 with a file it cannot trust (unrecognised, missing, or its SD backup or saved owner/mode missing or wrong; for the skin also changed metadata) leaves that file untouched, restores the other, prints RESTORE_SKIPPED=.. and ends END=RESTORE_PARTIAL with RUN_EXIT=2.
- Interrupted run (power loss): the temporary files it leaves on the unit stop later runs. RESTORE_V5 removes them, only beside a file it positively recognises, and returns both files to the predecessors. A leftover mod/neoui/v6/.run-lock on the SD card must be deleted on the PC after the logs have been copied.

Changed skin image IDs:

- arrows (6): 1647-1652
- leaf option b (11): 1555, 2096-2105
- green score backdrop (1): 2106

To install, review this package and approve this exact skin and this exact navigation file; a new package is then generated. Do not edit gate constants or hashes.


Archive: `neoui_build\car_packages\v6-fe277db275aa-nav-618616a1077a.zip`

ZIP SHA256: `a7aecf8b676dea9ab7f1c332b62148e28cfc1db19a2cba298f994eafbf980794`
