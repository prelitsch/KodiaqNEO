# NeoUI v4 car-run review package v4-a0b183fa7720-02baf4066bfd

STATUS: PC-VALIDATED REVIEW PACKAGE. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0): a marker alone cannot write. A run is PRECHECK only.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. Replaces only /net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf.
Expected predecessor (v3): 32600052 bytes, SHA1 98e856d0193cc31985d10eee8f5c619a177607f0, SHA256 a29276762ef1eb23939f82a9fe62c15e24e9b885a555daf63f16cac2ffbd2db1.
Candidate (v4): 27312984 bytes, SHA1 2ae3321d2b7a832e36e6911276378098e010b86a, SHA256 a0b183fa77203a49c36821200e1787b7e20601b416a98457003a8f8cb94c5781.

Changed records: 1028 of 2345 (stripes removed 8, glow replaced 5, floating glass 50, source icons 95, phone icons 114, settings icons 94, media icons 130, nav icons 99, climate icons 53, mirror tv icons 54, car icons 116, animation icons 115, slider icons 53, status icons 39, wizard icons 7). Sizes are unchanged and the build restores to exact v3 bytes on PC. Before/after sheets are in review/previews; they are PC renderings, not vehicle screenshots.
Application free space required: 192745 KiB, measured again on every run. The v2 backup left on the unit by the v3 install is not touched.
Simulation: 25 test methods on PC with mocked QNX tools. Restore and rollback have never run on this vehicle.

To install, review this package and approve this exact candidate; a new package is then generated. Do not edit gate constants or hashes.


Archive: `neoui_build\car_packages\v4-a0b183fa7720-02baf4066bfd.zip`

ZIP SHA256: `42677b66b1dbd9687bff7a67b96eb5130690d9829a25519c21f60655fe56d578`
