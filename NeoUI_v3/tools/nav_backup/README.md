# Navigation image backup (copy only)

Copies `/net/mmx/mnt/app/navigation/resources/app/sk/eu/images.cff` and `resourceConfig.xml` to the SD card and verifies both by SHA-1 and size. Logs paths, listings, `df`, `mount`, revision files and whether the car's `images.cff` matches the PC firmware extract (`7ddc1c0545b4077cb904c26b57302925ea10360e`). Nothing on the unit is written or deleted; only the SD card is remounted writable if needed. Firmware gate: `MHI2_ER_SKG13_P4526` / MU `1440`. It installs nothing.

Ready-to-copy folder: `neoui_build/car_packages/nav-backup/`.

## Copy to the SD card

`mod/command.sh` is the single "individual script" slot. Rename an existing one first and put it back afterwards. From `NeoUI_v3` in PowerShell, with your card's drive letter:

```powershell
$sd = 'E:'
if (Test-Path "$sd\mod\command.sh") { Rename-Item "$sd\mod\command.sh" 'command.sh.before-nav' }
New-Item -ItemType Directory -Force "$sd\mod\neoui\nav" | Out-Null
Copy-Item neoui_build\car_packages\nav-backup\mod\command.sh "$sd\mod\command.sh"
Copy-Item neoui_build\car_packages\nav-backup\mod\neoui\nav\backup.sh "$sd\mod\neoui\nav\backup.sh"
```

Eject safely, then run it from M.I.B.: Advanced Settings, Run individual script. Copying and hashing about 9 MB takes a while; wait for the `RESULT` line. Any `RESULT=FAILED <reason>` line means there is no new verified backup.

## Back on the PC

The log is `mod\neoui\nav\nav_backup.log`. Compare `Get-FileHash "$sd\mod\neoui\nav\images.cff" -Algorithm SHA1` with the `SOURCE=` line, keep a copy off the card, then restore the previous `command.sh`:

```powershell
Remove-Item "$sd\mod\command.sh"
if (Test-Path "$sd\mod\command.sh.before-nav") { Rename-Item "$sd\mod\command.sh.before-nav" 'command.sh' }
```

## Test

`python tools/nav_backup/test_nav_backup.py` runs the script with redirected paths and mocked utilities under bash (with ksh's predefined aliases) and dash. It has not run on the unit.
