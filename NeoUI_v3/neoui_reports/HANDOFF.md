# NeoUI v3 handoff

Historical record of the Codex handoff. See `CURRENT_STATE.md` for the later stabilization pass and the current package.

The workspace has 1,555 local PNG masters. This round added 1,501 masters from existing art, including all 70 v2 MENU icon records and the other 24 records changed by v2. The original 54 PNG paths and build keys still work. The firmware table resolves all 2,345 `skin3` records, including 1,518 with icon symbols. The offline builder supports named edits, before/after previews and exact predecessor restoration. Car packaging requires separate runtime and shared-use review for edits outside the original 54-record set. No SD or vehicle access was performed. The installer and release gates remain locked.

The source mapping is reproducible with `build.ps1 -Mode IconMasters`. `neoui_workspace/skin3_catalog/records.csv` lists every MCF ID, build key, symbol and layer. `neoui_previews/SKIN3_ICON_MASTERS.html` links each master to its editable PNG. Both outputs are local and ignored. Examples from the new catalog:

| Build key | MCF ID | Where it appears according to firmware naming | Confidence and evidence |
|---|---:|---|---|
| `skin3.v2-menu.mcf-1809` | 1809 | MENU radio/tuner grid tile, normal | Exact binding: `GRID_MENU_TUNER_NORMAL`, logical 1590 primary |
| `skin3.v2-menu.mcf-1819` | 1819 | MENU phone grid tile, normal | Exact binding: `GRID_MENU_PHONE_NORMAL`, logical 1574 primary |
| `skin3.v2-menu.mcf-1820` | 1820 | MENU navigation grid tile, pressed | Exact binding: `GRID_MENU_NAVI_PRESSED`, logical 1572 primary |
| `skin3.v2-menu.mcf-1821` | 1821 | MENU navigation grid tile, normal | Exact binding: `GRID_MENU_NAVI_NORMAL`, logical 1571 primary |
| `skin3.v2-menu.mcf-1829` | 1829 | MENU media grid tile, normal | Exact binding: `GRID_MENU_MEDIA_NORMAL`, logical 1559 primary |
| `skin3.v2-menu.mcf-1850` | 1850 | MENU navigation grid glyph, C06 | Exact binding: `GRID_NAVIGATION_NAVIGATION_06`, logical 1573 primary |
| `skin3.audio.mcf-1034` | 1034 | BT source glyph shared by the audio bar, file browser and source pop-up | Exact shared binding: logical 738, 867 and 917 primary |
| `skin3.v2-shared.mcf-2092` | 2092 | Shared control-bar background/strip | Exact shared binding: logical 46, 47 and 50 secondary |

The bindings come from symbols in the verified `viewhandler.zip`, resolved through the verified `images.res` table and checked against v2 MCF records. The complete v2 delta is also documented in `neoui_v1_vs_v2_pilot_diff_RESOLVED.md`. Exact table bindings do not confirm which variant renders on this car. The 790 records outside the master set include 22 indexed images without a verified palette-edit workflow. Icons in other skins or map containers, renderer-drawn graphics, and live visibility or shared effects of individual variants still require evidence.

`-Mode Test` passed all 10 tests (exit 0). The normal build passed (exit 0) and published `neoui_build/visual_builds/v3-f96773b34e378972eed9/`. Candidate SHA-1 is `2787801d63ae74483b3d005a673a10e1c723e5b1`. Zero records changed against the previous build, all 94 v2 changes were preserved, and independent restoration reproduced the predecessor byte for byte.

`-Mode CarTest` initially exited 1 (17 tests, 16 failures and 19 errors across tests and subtests). Windows resolved `bash.exe` to its WSL alias, which reported that no Linux distribution was installed. The runner chooses the first Bash on PATH. With `C:\Program Files\Git\bin` prepended to PATH for the retry, all 17 tests passed with 52 simulated engine runs (exit 0). The retry required no code changes. Those simulations do not establish QNX hardware behavior. Full local logs are under `neoui_workspace/refs/handoff-validation-d38eaec2/`.

The existing locked car ZIP (`v3-9d7b6601a7d1-56e90de25aa3.zip`) passed its checksum check and its payload matches the latest candidate. The launcher, installer core and gate template match the ZIP's recorded sources. It remains suitable for the planned precheck. The review metadata and packager source digest predate this revision. Rebuild with `-Mode CarPackage` if a package reflecting the current build and test evidence is needed. This handoff did not repackage it.

Next, collect the planned on-car precheck session log and a photo of the already selected skin, then review the mount state and release evidence. Installation and hardware rollback remain unvalidated. Keep `RELEASE_APPROVED=0`, `SKIN3_CONFIRMED=0` and `release_ready=false` pending that review and explicit approval. Review runtime usage and shared aliases before packaging any future expanded icon edit. The generated masters, firmware metadata, exact local MCF inputs and archives are excluded from Git. Preserve them locally for reproducibility.
