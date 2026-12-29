# NeoUI v9 INSTALL package v9-d851479c5d60-splash-e5988e306d4f-install

STATUS: INSTALL-CAPABLE for exactly this skin (start animation unchanged), on the owner's recorded approval of 2026-12-28. No marker is supplied: without INSTALL_V9_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One install run writes one file, the skin.

Skin: /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf
- expected predecessor (v8): 22100256 bytes, SHA1 13290f1c342f73a78de0052d7fe083f72b4af1af, SHA256 664016f984e5a6636c94b6cb6a071bb8522af5cd0ee542a38eea0f1205689d6b
- candidate (v9): 22090820 bytes, SHA1 334dd819447a5a2378f02c3379531de36fff6222, SHA256 d851479c5d60d1cd69dc53bf9cf1988fc6780ccc4ae5d55f17cb44ec5f7b77d7

Start animation: /net/mmx/mnt/persist/var/splash.canim (unchanged, stays v8; verified on every run, never written)
- required (v8): 142868 bytes, SHA1 4834fa384be0e2b1ff09931a3a437deae60f2075, SHA256 3812a5d6ff866d5436ed6db7ef6ecd7815a444f3bff0b47116498b2ea9aa8bc5

The navigation images file is not written and not read; this release does not change it.

Skin records changed: 16 of 2345 (route panel 7, position window 9). Image sizes are unchanged and the skin restores to the exact v8 bytes on PC. review/previews holds PC renderings, not vehicle screenshots.

Application free space required: 167140 KiB (last seen free: 201797 KiB, before the v8 install left one more backup of about 21600 KiB), measured again on every run. SD free space required: 29775 KiB. Persist free space required: 792 KiB. Backups left on the unit by earlier installs are not touched.
Simulation: 45 test methods, 266 engine runs on PC with mocked QNX tools.

## How one run behaves

- This is the engine of the v8 release, which ran on the car, with new names, versions, checksums, one more reference check and one added line that skips writing an unchanged start animation.
- Every run checks both files first. A precheck writes nothing on the unit; it saves the v8 start animation and its owner/mode to mod/neoui/v9/backups on the SD card.
- Install order: SD backups, application remounted writable, skin backed up on the unit, staged, renamed, verified, application remounted read-only. The log shows PLAN SKIN_CHANGE=1 SPLASH_CHANGE=0. The persist filesystem is not remounted or written.
- A failure before the skin rename changes nothing. A failure during the skin rename rolls the skin back.
- INSTALL requires the exact v8 skin and the exact v8 start animation. RESTORE_V8 returns the skin only.
- RESTORE_V8 does nothing if either file is unrecognised or missing, or a needed SD backup or saved owner/mode is missing or wrong.

Images shared with other screens (static scan, can miss uses):

- 2298: Flat fill black -> graphite (22,22,24). Also logical 91 (flying window gradient, about 15 views), 243 (push-up window gradient, about 60 views: car, media, phone, navigation, sound), 403 (subspeller gradient, 10 views) and 2859 (firmware scaling test image).
- 1680: Logical 368 is the frame of every interactive split-screen window in Nmg, Nmn and Nwm, not only Position.
- 1151, 1150: Logical 309/310 are the title and close buttons of those split-screen windows. The pressed plate 1721 (logical 311) is unchanged, so pressing still shows the old v8 look.
- 1001: Also the drop-down arrow in setting lists (logical 1345, 1346, 1347; many car, sound, phone and navigation setup views).
- 1002: Logical 1336 is the general close icon: about 70 views (popups, media, phone, web, messages) get the round close button.
- 310, 311, 312, 313: Also the premium GPS icons (logical 2542-2545, view Ni); latitude and longitude also in view Nmihm.
- 1247, 1246, 1245, 135, 133, 136: View Nmn route options only.

Changed skin image IDs:

- route panel (7): 133, 135-136, 1245-1247, 2298
- position window (9): 310-313, 1001-1002, 1150-1151, 1680

Approval: "I approve the installation right now. Build a whole package so I can install it in one go, both v9 + Navigation styling update, ok?"
Recorded precheck evidence: "No separate v9 precheck was run in the car. The install run performs its own full precheck before any write. After being told of the shared-image side effects the owner answered: 'Yes, keep as built'. Both quotes were relayed to the packaging agent by the coordinating chat session."


Archive: `neoui_build\car_packages\v9-d851479c5d60-splash-e5988e306d4f-install.zip`

ZIP SHA256: `6481476e75bdf55a0cec4f27757aadc0ec5f4b49894a3e04923a40b39ce362d9`
