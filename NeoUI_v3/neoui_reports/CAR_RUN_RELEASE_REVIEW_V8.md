# NeoUI v8 INSTALL package v8-664016f984e5-splash-ef26c2931cc1-install

STATUS: INSTALL-CAPABLE for exactly this skin and this start animation, on the owner's recorded approval of 2026-12-28. No marker is supplied: without INSTALL_V8_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One install run writes two files.

Skin: /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf
- expected predecessor (v7): 22100940 bytes, SHA1 b2ce9a695ebed7e7c1fa8578a73dfdc525f6d57f, SHA256 07ad7718ea25289daf1e80d32e54501bde193451fac3e648a90d75a399d3c199
- candidate (v8): 22100256 bytes, SHA1 13290f1c342f73a78de0052d7fe083f72b4af1af, SHA256 664016f984e5a6636c94b6cb6a071bb8522af5cd0ee542a38eea0f1205689d6b

Start animation: /net/mmx/mnt/persist/var/splash.canim
- expected predecessor (v7): 145804 bytes, SHA1 e57bc0cf47449f66220c68945ad76148454d4548, SHA256 feff6046c06034d35ae66b111be9e3d1131c76c65c390cf10bdaf550e3e3d535
- candidate (v8): 142868 bytes, SHA1 4834fa384be0e2b1ff09931a3a437deae60f2075, SHA256 3812a5d6ff866d5436ed6db7ef6ecd7815a444f3bff0b47116498b2ea9aa8bc5

The navigation images file is not written and not read; it stays as v6 left it.

Skin records changed: 23 of 2345 (1 list buttons 2, 2 dock highlights 7, 3 popups and arrows 13, 4 scrollbar thumb 1). Image sizes are unchanged and the skin restores to the exact v7 bytes on PC. review/previews holds PC renderings, not vehicle screenshots.

Application free space required: 167149 KiB (last seen free: 249803 KiB, before the v6 and v7 installs left their backups), measured again on every run. SD free space required: 29775 KiB. Persist free space required: 795 KiB. Backups left on the unit by earlier installs are not touched.
Simulation: 38 test methods, 231 engine runs on PC with mocked QNX tools.

## How one run behaves

- This is the engine of the v7 release, which installed a skin and a start animation on the car, with new names, versions, checksums and one more reference check.
- Every run checks both files first. A precheck writes nothing on the unit; it saves the v7 start animation and its owner/mode to mod/neoui/v8/backups on the SD card.
- Install order: SD backups, new start animation staged and verified beside its target (persist is remounted writable only if it is read-only), application remounted writable, skin backed up on the unit, staged, renamed, verified, application remounted read-only, then the start animation renamed and verified.
- A failure before the skin rename changes neither file. A failure during the skin rename rolls the skin back. A failure at the start animation puts the v7 animation back but keeps the new, verified skin: the log ends FINAL_STATE SKIN=v8 SPLASH=v7. RESTORE_V7 then returns the skin.
- INSTALL requires both exact predecessors. RESTORE_V7 restores whichever of the two is changed.
- RESTORE_V7 does nothing at all if either file is unrecognised or missing, or a needed SD backup or saved owner/mode is missing or wrong.

Changed skin image IDs:

- 1 list buttons (2): 1131, 1134
- 2 dock highlights (7): 1135, 1712-1716, 1719
- 3 popups and arrows (13): 183, 185, 187, 190, 192, 968, 971, 1113, 1371-1372, 1374-1375, 1888
- 4 scrollbar thumb (1): 83

Approval: "Approve and build"
Recorded precheck evidence: "No v8 precheck run in the car. The owner answered 'Approve and build' to the question whether to build the v8 install package without a separate precheck. The install run performs its own full precheck. Compared on the PC: installer_core.sh, run.sh and command.sh differ from the v7 scripts that installed on the car only in names, versions, hashes, sizes, marker names, predecessor states and one added reference check."


Archive: `neoui_build\car_packages\v8-664016f984e5-splash-ef26c2931cc1-install.zip`

ZIP SHA256: `42b96035ce5ed43b4a420e28c0566e71c5ad1677fca8c7db7d41398dfd9fc75b`
