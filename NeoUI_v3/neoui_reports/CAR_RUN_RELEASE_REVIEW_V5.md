# NeoUI v5 car-run review package v5-a1b69290aa37-11b10ad13dcf

STATUS: PC-VALIDATED REVIEW PACKAGE ONLY. Nothing here has been run or seen on the vehicle. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0): a marker alone cannot write. A run is PRECHECK only.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. Replaces only /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf.
Expected predecessor (v4): 27312984 bytes, SHA1 2ae3321d2b7a832e36e6911276378098e010b86a, SHA256 a0b183fa77203a49c36821200e1787b7e20601b416a98457003a8f8cb94c5781.
Candidate (v5): 22763224 bytes, SHA1 2a48204e86b955e4ef3d0c6daf0b72b2c149dbb9, SHA256 a1b69290aa37c44ceeb7b0dcc078dd3f3871acfb4d27863e69cee75f29b23688.

Changed records: 731 of 2345 (cards 10, tiles 40, controls 52, silver 95, dials 59, pictures 72, leftovers 127, class b finish 144, safety 132). Image dimensions and record modes are unchanged and the build restores to exact v4 bytes on PC. review/previews holds before/after sheets of every changed record, read from the two MCF files, and composed HOME and popup views. They are PC renderings, not vehicle screenshots; where each record appears on screen has not been verified on the car for every record.

Safety graphics: this release restyles warning and status lamps, traffic warning signs including the speed limit sign, map pins and SOS graphics (group "safety"). Look at those sheets before approving; confirm on the car that each symbol and colour still reads as before.

Application free space required: 177976 KiB, measured again on every run. The v2 and v3 backups left on the unit by earlier installs are not touched.
Simulation: 25 test methods, 67 engine runs on PC with mocked QNX tools. Restore and rollback have never run on this vehicle.

Changed image IDs:

- cards (10): 1109-1111, 1135, 1772, 1782, 1785-1786, 2126-2127
- tiles (40): 173, 893-894, 899, 920-921, 963, 1540, 1560-1567, 1709, 1721, 1738, 1800-1804, 1830-1831, 1929-1940, 1960-1961
- controls (52): 187, 206, 909-916, 944, 968, 971, 1113-1114, 1116-1117, 1119-1124, 1126-1127, 1129-1130, 1152-1155, 1157-1160, 1371-1372, 1374-1376, 1389-1391, 1515, 1556-1558, 1569, 1927-1928, 1962, 2132
- silver (95): 453, 644-647, 659, 666-669, 672, 674, 676, 679, 687, 689, 693, 726, 728, 1003-1004, 1010-1011, 1163-1168, 1170, 1172-1173, 1248, 1318-1319, 1350-1369, 1381, 1494-1495, 1498, 1508, 1628-1634, 1890-1905, 1907-1910, 1912, 1916, 1996-2001
- dials (59): 900, 902, 1743, 1754, 1759, 1919, 2015, 2018-2030, 2032-2034, 2036-2047, 2080-2084, 2087-2088, 2134-2149, 2320
- pictures (72): 1681-1706, 1979-1988, 2150, 2161-2182, 2280-2283, 2289, 2309, 2312-2318
- leftovers (127): 29-34, 45-47, 61, 70, 74, 109, 177, 179-180, 401-403, 545-546, 850, 897-898, 905-907, 919, 974, 1062-1063, 1104, 1106-1108, 1138, 1146, 1150-1151, 1314-1317, 1387, 1393, 1420-1467, 1524-1525, 1533-1534, 1545, 1571, 1582-1584, 1888, 1920, 1941-1943, 1956, 2016-2017, 2031, 2035, 2049, 2089, 2106-2109, 2125, 2184, 2220, 2322-2324, 2327, 2343-2344
- class b finish (144): 23, 76-79, 129-130, 432-439, 548-589, 629, 732-733, 924-943, 983, 1171, 1174, 1176, 1208-1241, 1243, 1468-1489, 1671, 1741, 1990
- safety (132): 197-205, 207-302, 337, 393-400, 409, 451, 691, 797, 981, 1161-1162, 1175, 1183-1187, 1244, 1755, 1842, 1914, 2288

To install, review this package and approve this exact candidate; a new package is then generated. Do not edit gate constants or hashes.


Archive: `neoui_build\car_packages\v5-a1b69290aa37-11b10ad13dcf.zip`

ZIP SHA256: `4d36b51071f78e43e83d0c40964bca2f0c8f91b2611f07db0ed69e6112fe92e9`
