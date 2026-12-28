# Leftover graphics trace after v5

Read-only PC investigation of four car photos. No build, installer, package, SD or vehicle change.
Previews are in `neoui_previews/v5/leftover_trace/` (PC renderings, git-ignored).

## 1. Page arrows (trip and tyre screens)

- Source: `skin3/images.mcf` records 1650, 1651, 1652 (next) and 1647, 1648, 1649 (previous), 120x120.
  Symbols `ICONS_GENERAL_ITEM_NEXT/PREVIOUS_C_07/06/04`. 1648/1651 and 1649/1652 are the silver ones;
  1647/1650 are the coloured state.
- v5 state: changed against pre-NeoUI, identical to v4. The v3 vehicle/navigation pass only tinted them
  (ice edge, green to cyan) and kept the 3D triangle. The 86px variants 1518-1521 were redrawn as chevrons
  in `tools/settings_icons.py`; the 120px set was not.
- Confidence: high. Exact visual match with the photos, and `VEHICLE_NAV_RESOURCE_EVIDENCE.json` binds the
  `Cmc` image arrays 712/715 to these records.
- Restyle: redraw six records in the chevron style, same size. Low risk, normal skin3 release path.
  Shared: other paging screens use them too.
- Preview: `arrows_pre_vs_v5.png`.

## 2. Green Score leaf

- Source: `skin3/images.mcf` records 2096-2105, 311x391 (`GREENLINE_LEAF10..LEAF01`). 2096 is the full leaf.
  The small trip-screen leaf is 1555.
- v5 state: already restyled in v4 (`tools/car_icons.py`, `green_leaf`), unchanged in v5. That pass kept the
  outline, size and level colour on purpose and replaced only the stacked bands with edge, fill and veins.
- Confidence: high. The photo matches the restyled 2096 (flat fill), not the banded original.
- Restyle: redraw ten records. Low risk. Keep the ten levels clearly distinct, because brightness and size
  carry the score. Using ice instead of green would follow the v5 rule, but is a design decision.
- Preview: `green_score_leaf_pre_vs_v5.png`.

## 3. Map POI badges

- Source: not in any skin. `navigation/resources/app/sk/eu/images.cff` on the application partition,
  mapped by `resourceConfig.xml` beside it. SHA-1 of the firmware extract copy:
  `7ddc1c0545b4077cb904c26b57302925ea10360e`.
- Files: `poi\1\skoda\<category>-06.png` (58x58, 52 categories, including `Airport`, `Car_Parks`,
  `Gas_Station`, `Pharmacy`, `Medical_Servie`, `Education`, `Coffee_Shop`, `Hotels_and_Motels`), the stack
  edges `poi\1\skoda\POI_Stack\POI_Stack-06.png` (66x66), 38 brand badges, 39px copies under `poi\skoda\`,
  and `-HMI.png` list versions (52x52 / 39x39).
- v5 state: unchanged. The builds and installer only touch skin3 and the splash animation.
- Confidence: high that these are the pictures (bitmap match). Medium that the car loads this exact file:
  the device path `/net/mmx/mnt/app/navigation/...` and region `eu` are inferred; no on-car hash was read.
- Container: PNGs stored back to back; each index entry is name length, two constant words, size, offset,
  name. No per-entry checksum was seen. Header word 4 equals the image data size and word 8 the PNG count.
  No writer or round trip exists yet, and whether anything verifies the file at runtime is unknown.
- Restyle: possible in principle. Needs a repacker proven by byte-exact round trip, a new installer target
  with its own backup, hash gate and rollback, and a read-only on-car hash first. Higher risk than skin
  work: navigation-process resource, shared by every skin, and a bad file could break the map.
  `AGENTS.md` rules 5 and 6 require a separate release gate.
- Preview: `poi_badges_images_cff_eu_58px.png`.

## Recommendation

Fix arrows (and the leaf, if wanted) in the next skin3 revision. Treat POI badges as a separate project,
starting with an offline repacker and a read-only car check.
