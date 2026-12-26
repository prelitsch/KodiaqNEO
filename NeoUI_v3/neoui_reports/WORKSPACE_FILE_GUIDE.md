# NeoUI workspace file guide

The working set for the next car visit is the current **locked precheck** package. The editable graphics pipeline and the recovery references stay in their existing locations so a later build can be reproduced.

| Role | Files to keep | Why |
|---|---|---|
| Next car visit | `NeoUI_v3/neoui_build/car_packages/v3-a29276762ef1-45e9fee56406-install.zip` and its extracted folder | ZIP matched the release report SHA-256. The folder contains the run instructions, package files and preview gallery. |
| Edit and build | `NeoUI_v3/build.ps1`, `tools/`, `resources/masters/`, `resource-map.json`, `changesets/` and `release-policy.json` | Source, editable graphics, mapped resource IDs and build/release rules. The master PNGs are local inputs and are excluded from Git. |
| Required build references | `NeoUI_v3/neoui_workspace/asset_dump/`, `NeoUI_v3/neoui_build/NeoUI_v3_MEDIA_BT_skin3.mcf`, and `NeoUI_v3/neoui_build/NeoUI_v3_v2_based_candidate.mcf` | The current visual builder verifies these exact inputs. The two named MCFs look like generic outputs but are also used as references. |
| Current build and package | `NeoUI_v3/neoui_build/visual_builds/latest.json`, the build folder named in that pointer, `car_packages/latest_review.json`, and `car_run_test_report.json` under the build directory | Current build bytes, previews, recovery data, package pointer and simulation evidence. |
| Recovery and provenance | `skin3_before_NeoUI.mcf`, `v2/backups/skin3_NeoUI_v1_before_v2.mcf`, the v2 references, `Kodiaq Backup/`, and the original SD snapshot | Distinct historical states and recovery evidence. Keep their labels and original paths. |
| Package rebuild | `app50_extract/` and `M.I.B._More-Incredible-Bash-3.6.0.zip` at repository root | The packager reads source metadata from the extracted tree and can read `skin3/info.txt` from the M.I.B. archive. |
| Research and preserved originals | `reference_screens/`, `source_archives/`, `NeoUI_v3/neoui_previews/`, `NeoUI_v3/neoui_workspace/refs/`, `Kodiaq Moding.zip`, the factory firmware ZIP and earlier install kits | Retain the upstream inputs and past research. The large source and backup archives remain at their original paths. |

## What was set aside

Five generated v1 restore MCFs matched the retained v1 reference. One superseded visual build (`v3-0da4f438c26418423015`) had the same candidate and restored predecessor as the current visual build. All six archived outputs were permanently deleted, removing 228,599,682 bytes (about 218 MiB). The original paths and checksums remain recorded in `NeoUI_v3/neoui_workspace/cleanup_archive/superseded-build-outputs/move-inventory.json`.

Two older visual build folders (`v3-4ac5702db999506d06f9` and `v3-79f0fc624f4bfa29f788`) could not be inventoried due to Windows permissions. Their contents are outside the measured totals and were left in place. Earlier staged graphics and the stdout-only precheck fallback were retained. The currently documented historical v2 restore output was also retained.

The biggest identifiable disk users are the preserved `Kodiaq Moding.zip` and factory firmware ZIP (about 5.38 GiB combined), followed by the extracted firmware tree (about 706 MiB). Those account for most of the space. The present cleanup simplifies the active build folder while preserving the sources and history needed for the project.
