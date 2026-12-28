# Start-animation backup (copy only)

Copies `/mnt/persist/var/splash.canim` (MMX side, read as `/net/mmx/mnt/persist/var/splash.canim`) to the SD card and verifies it by SHA-1 and size. Also copies `StartupImageConfig.txt` and logs the factory `splashscreen` folder listing. Nothing on the unit is written or deleted; only the SD card is remounted writable if needed. Firmware gate: `MHI2_ER_SKG13_P4526` / MU `1440`.

Ready-to-copy folder: `neoui_build/car_packages/splash-backup/`.

## Copy to the SD card

The SD card's `mod/command.sh` is the single "individual script" slot. If one is there (for example the NeoUI v5 installer), rename it first and put it back afterwards. Leave `mod/neoui/v5` as it is. From `NeoUI_v3` in PowerShell, with your card's drive letter:

```powershell
$sd = 'E:'
if (Test-Path "$sd\mod\command.sh") { Rename-Item "$sd\mod\command.sh" 'command.sh.before-splash' }
New-Item -ItemType Directory -Force "$sd\mod\neoui\splash" | Out-Null
Copy-Item neoui_build\car_packages\splash-backup\mod\command.sh "$sd\mod\command.sh"
Copy-Item neoui_build\car_packages\splash-backup\mod\neoui\splash\backup.sh "$sd\mod\neoui\splash\backup.sh"
```

Eject safely, then run it from M.I.B.: Advanced Settings, Run individual script.

## Expected console lines

```
SPLASH_BACKUP: FIRMWARE=MHI2_ER_SKG13_P4526 MU=1440
SPLASH_BACKUP: LISTING_BEGIN ...
SPLASH_BACKUP: SOURCE=/net/mmx/mnt/persist/var/splash.canim SHA1=<40 hex> BYTES=<n>
SPLASH_BACKUP: BACKUP=/net/mmx/fs/sda0/mod/neoui/splash/splash.canim SHA1=<same> BYTES=<same> VERIFIED
SPLASH_BACKUP: SOURCE=.../StartupImageConfig.txt ...
SPLASH_BACKUP: BACKUP=.../StartupImageConfig.txt ... VERIFIED
SPLASH_BACKUP: RESULT=OK splash backup verified: /net/mmx/fs/sda0/mod/neoui/splash/splash.canim
```

Any `RESULT=FAILED <reason>` line means there is no new verified backup to rely on. A `WARNING=taken from plain path` result (file `splash_plainpath.canim`) is not confirmed to be the MMX file. M.I.B. prints its own "individual scripts found & done!" line either way, so read the `RESULT` line.

## Back on the PC

The log is `mod\neoui\splash\splash_backup.log` (appended on every run). Compare `Get-FileHash "$sd\mod\neoui\splash\splash.canim" -Algorithm SHA1` with the `SOURCE=` line, keep a copy off the card, then restore the previous `command.sh`:

```powershell
Remove-Item "$sd\mod\command.sh"
if (Test-Path "$sd\mod\command.sh.before-splash") { Rename-Item "$sd\mod\command.sh.before-splash" 'command.sh' }
```

A different file never replaces an earlier backup; it is saved as `splash_2.canim`, `splash_3.canim` and so on.

## Test

`python tools/splash_backup/test_splash_backup.py` runs the script with redirected paths and mocked utilities under bash (with ksh's predefined aliases) and dash. It has not run on the unit.
