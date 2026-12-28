# NeoUI v7 INSTALL package v7-07ad7718ea25-splash-7084448f7b79-install

STATUS: INSTALL-CAPABLE for exactly this skin and this start animation, on the owner's recorded approval of 2026-12-28. No marker is supplied: without INSTALL_V7_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One install run writes two files.

Skin: /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf
- expected predecessor (v6): 22773028 bytes, SHA1 2b15839ea2501818629979416e2e9336ddeec189, SHA256 fe277db275aa14fdca3380b4136365e93dfbef7d0a7728786a7ec8dad1ed3981
- candidate (v7): 22100940 bytes, SHA1 b2ce9a695ebed7e7c1fa8578a73dfdc525f6d57f, SHA256 07ad7718ea25289daf1e80d32e54501bde193451fac3e648a90d75a399d3c199

Start animation: /net/mmx/mnt/persist/var/splash.canim
- expected predecessor (B2): 64013 bytes, SHA1 9d28bba1067dc0728c46186c76d68cf2bc7b8bae, SHA256 b479e688db39466d97319175130ab287fbeaf878f3f444c2d4b8fc82b66fc7ce
- candidate (v7): 145804 bytes, SHA1 e57bc0cf47449f66220c68945ad76148454d4548, SHA256 feff6046c06034d35ae66b111be9e3d1131c76c65c390cf10bdaf550e3e3d535

The navigation images file is not written and not read; it stays as v6 left it.

Skin records changed: 428 of 2345 (backgrounds 10, chrome 51, switches and radios 7, menu icons 32, dog placeholders 5, highlight states 35, neutral accent 288). Image sizes are unchanged and the skin restores to the exact v6 bytes on PC. review/previews holds PC renderings, not vehicle screenshots.

Application free space required: 168463 KiB (last seen free: 249803 KiB, before the v6 install left its backups), measured again on every run. SD free space required: 30432 KiB. Persist free space required: 718 KiB. Backups left on the unit by earlier installs are not touched.
Simulation: 38 test methods, 227 engine runs on PC with mocked QNX tools.

## How one run behaves

- This is the engine of the v5 release, which installed a skin and a start animation on the car, with new names, versions and checksums.
- Every run checks both files first. A precheck writes nothing on the unit; it saves the B2 start animation and its owner/mode to mod/neoui/v7/backups on the SD card.
- Install order: SD backups, new start animation staged and verified beside its target (persist is remounted writable only if it is read-only), application remounted writable, skin backed up on the unit, staged, renamed, verified, application remounted read-only, then the start animation renamed and verified.
- A failure before the skin rename changes neither file. A failure during the skin rename rolls the skin back. A failure at the start animation puts the B2 animation back but keeps the new, verified skin: the log ends FINAL_STATE SKIN=v7 SPLASH=b2. RESTORE_V6 then returns the skin.
- INSTALL requires both exact predecessors. RESTORE_V6 restores whichever of the two is changed.
- RESTORE_V6 does nothing at all if either file is unrecognised or missing, or a needed SD backup or saved owner/mode is missing or wrong.

Changed skin image IDs:

- backgrounds (10): 2328-2333, 2335-2336, 2340-2341
- chrome (51): 909-916, 1109-1111, 1131-1134, 1152-1155, 1371-1376, 1389-1391, 1515, 1556-1559, 1569, 1712-1716, 1719, 1785-1786, 1788, 1805-1807, 2092, 2094-2095, 2126-2127
- switches and radios (7): 498-499, 598-600, 1547-1548
- menu icons (32): 1808-1829, 1832-1841
- dog placeholders (5): 1723, 1754, 1758, 1919, 2134
- highlight states (35): 173, 893-894, 899, 920-921, 963, 1118, 1125, 1128, 1135, 1540, 1560-1562, 1565-1566, 1709, 1721, 1800, 1802-1803, 1830, 1929-1930, 1932-1933, 1935-1936, 1938-1939, 1961, 2076, 2323-2324
- neutral accent (288): 29, 35, 39, 42-45, 48, 50-59, 65, 69-70, 73-74, 117-128, 132, 169, 177, 342-343, 346, 351-352, 357-358, 363, 381-386, 404, 428-429, 464, 500-524, 529-540, 542, 783-784, 787, 793, 822, 917-918, 978, 994, 999, 1037, 1039, 1067, 1069, 1071, 1073, 1075, 1077, 1080-1096, 1098, 1117, 1157, 1159, 1258-1281, 1283-1295, 1328-1348, 1392, 1409, 1412-1413, 1415, 1516-1518, 1520, 1545, 1551, 1553, 1582, 1584-1609, 1611, 1635, 1638, 1641, 1644, 1647, 1650, 1656, 1659, 1661, 1663, 1665, 1667, 1738, 1843-1881, 1941, 1956, 1963, 2088, 2184

Approval: "Create v7 images and make an installer build, without precheck. We already know everyhing worked last time. If you change only images and all scripts were ok, I approve the install build!"
Recorded precheck evidence: "No v7 precheck run in the car; the owner waived the separate run. The install run performs its own full precheck. Condition checked on the PC: installer_core.sh, run.sh and command.sh differ from the v5 scripts that installed skin and start animation on the car only in names, versions, hashes, marker names, predecessor states and two added reference checks."


Archive: `neoui_build\car_packages\v7-07ad7718ea25-splash-7084448f7b79-install.zip`

ZIP SHA256: `346d819ea3a0bccfb8ec69a5886b9fa292bcd98bd1a8ebc7aca29fcce2fc874d`
