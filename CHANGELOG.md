# Changelog

All notable changes to this project are documented here.
The project follows [Semantic Versioning](https://semver.org/).

## 1.31.1 - 2027-01-03

### Fixed

- Updated the stopping power guide note: stopping power is based on the actual hit damage, which already includes the weapon's own headshot/limb multipliers and armor plate/Polyhedron mitigation. The `×1.4` in the official example is the standard headshot multiplier; weapons with a custom headshot multiplier use their actual multiplier.

## 1.31.0 - 2027-01-03

### Added

- Expanded `/sz 效果` from 4 to **12** official negative effects, with data-driven Chinese guide cards from `effects.json`:
  - Infections: 辐射 `radiation`, 高温感染 `thermo-infection`, 生物感染 `bioinfection`, 精神辐射 `psy-emissions`, 霜冻 `frost` (sources, debuff ranges, 1–5 level protection thresholds, natural clearing and protection artifacts).
  - 停止效果 `stopping power` (hit-triggered slow, formula, stability/laceration mitigation and penalties), 醉酒 `intoxication`, 超重 `overload` (5 overload stages).
- Suppression card now clarifies that suppression only accumulates from near-miss bullets within 2.5 m or nearby explosions; direct hits trigger stopping power, which is reduced by armor/artifact Stability (stopping protection), not suppression.
- `/sz 效果` usage card dynamically reflects all recorded effects (12 rows, Chinese/English names) and the dynamic count.

## 1.30.1 - 2027-01-02

### Fixed

- Clarified the bleeding guide card to distinguish the two official stats:
  - 流血防护（Bleeding protection）reduces the bleeding points added by the formula `(1 - 流血防护 / 100)`, so 100% prevents bleeding accumulation and higher levels.
  - 流血抗性（Bleeding resistance）only reduces the damage over time of the bleeding effect; it does not reduce bleeding points or the regeneration/healing debuffs. At 100%, tick damage is 0 but existing debuffs remain.
- The official English card mixed these two terms in one bullet; the Chinese card now explains them separately without the apparent contradiction.

## 1.30.0 - 2027-01-02

### Added

- New `/sz 效果 <效果名>` / `/sz effect <effect>` command with aliases `effects`, `debuff`, `负面效果`, `状态效果`. Supported effects and English aliases:
  - 流血 / bleeding / bleed
  - 中毒 / poisoning / poison
  - 燃烧 / burning / burn
  - 压制 / suppression / suppress
- Four data-driven Chinese guide cards (`effects.json`) rendered by `render_effect_card`: official formulas, accumulation/decay rules, threshold tables, stat penalties and examples from the official Steam announcements. Alerts show the card in image mode and a structured text fallback in text mode.
- Missing effect names return the unified usage card, which dynamically lists every effect currently recorded in `effects.json` (Chinese name, English name and accepted aliases); unknown names list the supported effects.

## 1.29.1 - 2027-01-01

### Fixed

- Made the dated auction integration test use an explicit year (`26.6.11`) instead of relying on the current year, fixing the release workflow failure when the year rolled over to 2027.

## 1.29.0 - 2026-12-31

### Changed

- Artifact price watch (`/sz 关注`) now treats the configured quality and level as minimum bounds instead of exact matches. For example, `粉 +0` matches pink/red/gold-quality lots at level +0 or higher; both the quality and level filters are lower bounds and apply together.
- Alerts show the actual matched level and quality (for example `原子 +12｜传奇`), including in the alert card. The creation pre-check uses the same lower-bound matching and reports the matched tier/quality.
- Relative targets (`-N%`) now use the 3-day median for the matched lot's actual level and quality. Watch list/created labels display `及以上` for the minimum thresholds.
- Existing saved subscriptions automatically adopt the new lower-bound semantics.

## 1.28.1 - 2026-12-27

### Fixed

- `/sz 千里眼` now evaluates event status against noon UTC+8 boundaries instead of whole dates: a range such as 1st–3rd is upcoming before 12:00 on the 1st, active from 12:00 on the 1st until 12:00 on the 3rd, and past at/after 12:00 on the 3rd.
- Same-day events (`start == end`) are treated as 24-hour events starting at 12:00 on that day. Event view data now exposes `start_at`/`end_at`, and the text/card explain the 12:00 boundary rule.

## 1.28.0 - 2026-12-25

### Added

- New `/sz 超时设置 <秒数>` command (aliases: `设置超时`, `api_timeout`, `timeout`) to change the official API request timeout without opening WebUI:
  - Accepts 5–60 seconds, including `30`, `30s` and `30秒`; persists to `api_timeout` and takes effect on the next request.
  - Requires AstrBot admin / QQ group owner / QQ group admin, matching the other configuration commands.
  - Missing or invalid arguments return the unified usage card / clear validation error; `/sz 超时设置 查看` shows the current value.

## 1.27.0 - 2026-12-25

### Added

- New `api_timeout` setting under WebUI → API & region (default 10s, allowed 5–60s) for machines with high latency to the official eAPI. Increasing it (for example to 30s) lets slow-but-working responses complete instead of failing every time at 10s.

### Changed

- Timeout retries no longer repeat the same short timeout. If a request times out, the client retries once with an extended timeout (`2×timeout + 5s`, so default 10s → 25s) before raising `NetworkError`; a second timeout fails after that retry instead of wasting a third attempt. The connect timeout now scales with the configured timeout (default 3.5s, up to 15s).
- The diagnostic card reports the configured `api_timeout`; timeout errors now mention that administrators can raise it in WebUI if the problem persists.

## 1.26.2 - 2026-12-24

### Changed

- `/sz 暴风雪` now requires confirmation to prevent accidental `@全体成员` from users who expect a blizzard status query. A bare `/sz 暴风雪` only returns:
  `【暴风雪预警】这是手动提醒指令， 确认要向当前会话发送暴风雪提醒吗？请发送：/sz 暴风雪确认 （拥有群主/管理员时会 @全体成员；同群 120 秒冷却）`
- Explicit trigger forms skip the prompt and send the alert directly: `/sz 暴风雪确认`, `/sz 暴风雪提醒`, `/sz 暴风雪 提醒`, `/sz 暴风雪 确认`, `/sz 暴风雪 发送` (plus `触发` / `confirm` / `trigger`). The 120-second cooldown starts only after an actual send.

## 1.26.1 - 2026-12-23

### Fixed

- `/sz 暴风雪` now sends the exact concise alert text:
  `【暴风雪预警】 已触发暴风雪提醒：暴风雪可能临近或已经开始。（群成员手动触发，非官方自动检测，请以游戏内实际情况为准）`
- Removed the extra frost/shelter advice and the appended permission/private notes. The bot's own group role now only controls whether `@全体成员` is included; without permission the same text is sent as a plain message.

## 1.26.0 - 2026-12-23

### Added

- New `/sz 暴风雪` command (aliases: `暴风雪预警`, `暴风雪提醒`, `blizzard`, `snowstorm`) for a manual blizzard warning in the current session:
  - Sends a prepared alert saying the blizzard may be approaching or has already started, with frost/visibility/shelter advice and a note that it is manually triggered rather than officially detected.
  - On OneBot groups the plugin checks the bot account's own role with `get_group_member_info`; only when the bot is a group owner or admin does it send a real `@全体成员`. Ordinary member roles, failed role lookups, private chats and other platforms fall back to plain text and explain why no mention was sent.
  - A 120-second per-session cooldown prevents repeated `@all` spam.
- Checked the official STALZONE OpenAPI (`/openapi`): it currently exposes only `GET /{region}/emission` (currentStart/previousStart/previousEnd) and has no blizzard/snowstorm endpoint, so this command is intentionally manual and does not call the API. **This is a temporary feature; it may be changed or removed in a future release.**

## 1.25.1 - 2026-12-23

### Changed

- Reduced background memory and disk usage: update/item-DB backups keep the latest 2 copies (previously 3), stale downloaded zips in `item_db/` and `updates/` older than 1 hour are removed at startup, cached API payloads are no longer deep-copied on every cache hit/store, and the emission state file is only rewritten when its content actually changes.
- Background tasks now yield instead of queueing indefinitely: emission polling, arsenal refresh and price-watch use a bounded wait for the shared background API lock (2s) and API permits (5s), skipping the current round when busy. Periodic loops add 0–5s jitter and multi-group storm pushes pause 0.3s between targets.
- Official API health is tracked per endpoint (region + path) instead of globally: three consecutive failures open a 30s circuit, subsequent failures back off 60/120/240/300s, other endpoints remain usable, and one success resets that endpoint. Connection timeout is now 3.5s (total 10s) and `Retry-After` waits are capped at 30s.
- Periodic background-loop failures log concise single-line warnings instead of full tracebacks; the arsenal refresh task is also cancelled cleanly on plugin unload.

## 1.25.0 - 2026-12-22

### Added

- Arsenal background refresh is now configurable from WebUI → Maintenance & updates:
  - `arsenal_refresh_mode`: every N hours (`interval`, default), daily at a fixed hour (`daily`), or `off`.
  - `arsenal_refresh_hours`: dropdown 1/2/3/4/6/8/12/24 hours (default 3).
  - `arsenal_refresh_hour`: dropdown 00:00–23:00 UTC+8 (default 12:00).
- When `off`, `/sz 军械库` does not trigger background price refreshes and keeps the existing snapshot/manual prices. The arsenal card footer shows the active refresh schedule.

## 1.24.1 - 2026-12-19

### Fixed

- `LR-300` now resolves to a candidate list instead of silently selecting `zz2dn` (the event LR-300). Both `5ln40` (LR-300 SG) and `zz2dn` share the Chinese name `LR-300`, so the resolver treats the shared non-parenthesized name as ambiguous and shows candidates; `LR-300 SG`（或 `lr300sg`）still resolves directly to `5ln40`.
- Parenthesized variants such as `AK-308 (A)` no longer make base queries (`AK-308`) ambiguous; the base weapon still wins when the duplicate name is only a parenthesized variant.

## 1.24.0 - 2026-12-18

### Added

- `/sz 自动更新 [开启|关闭] [HH:MM]` shows or changes automatic update state. Default is now **off**; enabling without a time checks once at startup and then every 24 hours, while setting a time (e.g. `开启 04:30`) checks daily at that UTC+8 time. `时间 HH:MM` and `清除时间` are also supported, and `auto_update_time` can be edited in the WebUI.
- Alias/name operations (`/sz 起别名`, `/sz 改名`, `/sz 删除别名`) are now allowed for AstrBot admins, QQ group owners and QQ group admins (previously only AstrBot admins).

### Changed

- The old default-enabled auto-update migration is retired: existing installs that were auto-enabled by the v1 migration are turned off once (v2 marker); a later manual `/sz 自动更新 开启` is preserved across restarts.
- Help/usage text, config schema and README now describe the new auto-update command/time and the relaxed name-management permissions.

## 1.23.5 - 2026-12-12

### Fixed

- Completed the RU-side per-item mapping audit of all remaining supplemental items (196 targets). Found and added **115** more `auction_id` mappings, bringing the total to **188**. Covered ammo crates/pouches, junk/resources (cigarettes, animal parts, protoartifacts, tools), component packs/components, season passes, barter schematics #1–#4 and placeable structures.
- Remaining: 33 mixed-case IDs still have no active WIKI lots (24 empty, 7 HTTP 500, 2 HTTP 404); 44 short-ID entries are unverified; 4 short IDs were confirmed unchanged. These need re-checking when listings appear.
- The audit report is local-only at `dist/item-id-audit-2026-12-12.md`; it is not shipped in the plugin package.

## 1.23.4 - 2026-12-12

### Fixed

- Re-ran the event-box mapping audit on the **RU** auction, where activity is much higher. Found 16 more short IDs for boxes that had no EU listings (Anomalous Freeze Crate, Black Market Style Case, all remaining X-Mas Tree cases, Cursed Fire Crate, Frost Researcher Crate, Gladiator Loot, Past Blizzard Crate, Reaper's Legacy, Shattered Reflection, ZIVCAS/Crow/Blizzard style cases, etc.). Total explicit `auction_id` mappings is now 73.
- The short auction ID is region-independent; e.g. Huge Gift returns `j0gv7` on both RU and EU. The plugin still queries the region requested by the user/config; RU is only used for reverse-engineering mappings because it has more active lots.

## 1.23.3 - 2026-12-12

### Fixed

- Added 18 missing `auction_id` mappings for existing event boxes/cases (`other/boxes`), including Huge Gift (`AeEpXAZ4` → `j0gv7`), Black Present (`UYdYvayN` → `9d1p0`), Combat Set (`coh7j2hn` → `z3o52`), Sponsors Gift (`uac9k9lr` → `j0g17`) and X-Mas Tree Level 1/6/7 cases. These items were already in the item library but their handbook IDs returned `400 Invalid item id`, so `/sz 拍卖` fell back to “not supported”.
- The box mappings were found by scanning all existing `other/boxes` entries through the wiki auction lots endpoint; 18 had active lots and a short ID. Boxes with no active lots cannot be mapped until they are listed again.
- Total explicit `auction_id` mappings is now 57.

## 1.23.2 - 2026-12-12

### Fixed

- The Arsenal background price refresh now resolves the short `auction_id` from the item index when an arsenal row's handbook `catalog_id` differs from the auction ID. Previously seven auction-priced arsenal entries (PDA Spare Parts, Factory Tool Set, Rare Alloy Components, Graft of Glowing Skin, Medical Instruments, Pack of Weapon Components (Master), Solenoid) queried the handbook ID, received `400 Invalid item id`, and fell back to reference/seed prices. Interactive `/sz 拍卖`, `/sz 拍卖历史` and the LLM auction tools already used the mapping in 1.23.1.

## 1.23.1 - 2026-12-12

### Fixed

- Supplemental items whose handbook ID differs from the auction ID now work in `/sz 拍卖` and `/sz 拍卖历史`. Added 39 mappings, including armor/weapon component packs and loose components (e.g. `jRe3XTrk` → `1rlkq`, `uJj59xnV` → `3gq6k`, `nVcwpSEJ` → `p6qm5`) plus legacy resources such as Laptop (`jptUfEGC` → `771lj`), Filter (`GpdSXQyq` → `y4g93`) and Protoartifact (`rdt1m5ve` → `dm6l2`). The auction handlers call the official API with the short auction ID while keeping the display ID.
- Added the missing **Pack of Armor Components (Master)** (`jRe3XTrk`, 护甲零件包（大师）) to the supplemental index and Chinese overlay; `/sz 检查` keeps the new `auction_id` field when rebuilding the runtime index.
- When the runtime index is newer than the package (for example after `/sz 检查`), the plugin now appends missing bundled supplemental items and fills in `auction_id` on existing entries instead of leaving the user on an older catalog.
- Full Chinese item names containing parentheses (such as `护甲零件包（大师）`) now resolve directly instead of always opening the candidate list; genuinely duplicate names still require a choice.

## 1.23.0 - 2026-12-11

### Added

- `/sz 拍卖` and `/sz 拍卖历史` accept an optional trailing region token (`ru`/`eu`/`na`/`sea`/`nea`). The token is only consumed when the last word matches a region; otherwise the configured default region is used. Candidate continuation keeps the requested region.
- Auction usage cards, the help menu, README and LLM tools documents the new region parameter.

### Changed

- Item database updated to the official EXBO snapshot `4e878827` (2026-12-09): 2,415 official items + 268 supplements = 2,683 entries, including 9 new Christmas event items and their icons.
- Item stats/descriptions are rebuilt from the official `infoBlocks` instead of the old WIKI snapshot: 1,645 items now carry official stats, 578 existing items received real value changes, and 349 previously detail-less items gained stats. Artifact "additional properties" from the old snapshot are preserved. The new `tools/sync_item_details.py` keeps this reproducible.
- Item cards now state that attributes come from the official EXBO database; new stat labels are translated.

## 1.22.1 - 2026-12-07

### Changed

- The default `font_weight` is now `600` (semi-bold). Existing installs still on the old 400 default are migrated once via `font_weight_default_v1.marker`; explicitly choosing 400 after that is preserved.

## 1.22.0 - 2026-12-06

### Added

- Added `font_scale` (90/100/110/120%) and `font_weight` (300–700) configuration, plus a WebUI **Font rendering preview** plugin page with live sample cards. Saving or changing these settings deletes cached help/usage cards rendered with the old font, and the next render uses the new scale/weight. Variable fonts follow the selected weight; static fonts need a matching weight file.

## 1.21.0 - 2026-12-06

### Changed

- Season-pass overload input is now the total season pool, not a per-day count. Each active day can consume up to `min(daily_tasks, 15)` overloads, and the season consumes `min(total, daily_cap × active_days)`. The card shows total / daily cap / season usable, with the season XP and final level based on the consumed pool.

## 1.20.3 - 2026-12-06

### Fixed

- Variable CJK fonts (including AstrBot's `NotoSansSC-VF.ttf`) are now pinned to the Regular weight (400) via the font's variation axes. This prevents containers whose variable font defaults to Thin/Light from rendering overly thin cards. Static Regular fonts are preferred before variable fonts, and `font_path`/`STALZONE_FONT_PATH` still override detection.

## 1.20.2 - 2026-12-06

### Fixed

- CJK font auto-detection now includes AstrBot's `/usr/share/fonts/astrbot/NotoSansSC-VF.ttf`, recursively scans common font directories for Noto Sans SC/CJK, Source Han, WenQuanYi and Microsoft YaHei names, and caches the candidate list. Containers that previously fell back to text despite having the AstrBot font now render images.

## 1.20.1 - 2026-12-03

### Fixed

- Fixed the Arsenal background-refresh completion log: its format string had two placeholders but three arguments, which raised `TypeError` inside AstrBot's log handler after the snapshot had already been refreshed. Added a regression test that exercises a real logging handler.
- Automatic storm-alert failures caused by an unavailable OneBot API now log a connection/adapter hint instead of the misleading group-membership hint.

## 1.20.0 - 2026-12-02

### Added

- Added `/sz 千里眼` / `/sz roadmap` / `/sz 时间轴`: a three-column season roadmap card with color-coded event types, automatic `进行中` / `下一场` markers, and the current season range. The data lives in `roadmap.json`, so future seasons only need a data refresh.

### Changed

- Refreshed the Arsenal buy-list snapshot from Lunar (2026-12-02): 49 entries remain, 12 removed items (artifact fragments, food crates, laptop, filter, parts boxes) dropped, and daily limits/rotation/reputation/weight synced to the current Arsenal rotation.

## 1.19.0 - 2026-12-02

### Added

- Synced the 2026-12-02 official EXBO item database snapshot (commit `0f7a83752809`): 39 new items, now translated to Chinese. The index is 2,674 entries (2,406 official + 268 supplements).
- Removed the duplicate legacy PIONEER-3 supplemental entry; only the official `g69g` item remains.
- Updated Chinese item names from the new-season `zh.lang` (44 changed entries, including new-season weapons and styles).
- Added the full 2026-12-02 patch notes to balance history: armor movement/running-speed split, 10 mm ammunition rework, pistol/sniper/machine-gun changes, backpack, artifacts and anomalous modules.
- Added the 39 new official icons to the full icon pack, and the 9 new common-category icons to the bundled marketplace set (836 common / 2,660 full).

### Fixed

- A newer bundled item index now merges runtime-only official items discovered by `/sz 检查` instead of replacing the runtime index.
- Icons downloaded by `/sz 检查` now take precedence over bundled icons, so a package update cannot visually roll an official icon back.
- Custom names and aliases attached to the superseded `rz6ZNaDw` PIONEER-3 entry now migrate to the official `g69g` item.
- Balance-history extraction no longer skips the next item when two adjacent patch-note headers are queried together.

## 1.18.1 - 2026-12-02

### Fixed

- `/sz 检查` now stores the mutable item index in the plugin data directory instead of the plugin source directory. Updating the plugin package no longer overwrites locally discovered new items and rolls them back. Existing runtime data is recovered from `item_db_backups/` when possible, and a newer bundled index can still refresh an older runtime copy.

## 1.18.0 - 2026-12-02

### Added

- Added `/sz 图标` / `/sz 图像` / `/sz icon` / `/sz 图例`: same item lookup and quality/category filters as `/sz 物品`, but returns only the item icon image. Ambiguous names use the normal candidate card and `sz 候选 <n>` continues with the icon command.

## 1.17.1 - 2026-11-29

### Changed

- Artifact appraisal now calls the SC CORE archive only when the official quality/level sample has fewer than 10 rows. Sufficient samples skip the third-party request, and the card note states the official count and threshold; insufficient samples still merge and deduplicate the archive page.

## 1.17.0 - 2026-11-29

### Changed

- Artifact appraisal now merges the first quality-specific SC CORE archive page with the official 200-row history, deduplicating by sale time, price and amount. If the archive is unavailable or has no extra rows, the official sample is used and the card notes the result.

## 1.16.1 - 2026-11-29

### Fixed

- Auction price-watch alerts no longer overlap the target price and current buyout price. The buyout price now sits below the current auction price, keeping the target price at full size.

## 1.16.0 - 2026-11-29

### Added

- New **背景裁剪预览** plugin page: six representative card ratios with live drag/zoom crop previews, direct background upload, and a save action that writes `background_crops.json`. The renderer applies the nearest saved ratio to every card, including dynamic-height cards.

## 1.15.5 - 2026-11-28

### Changed

- The custom card background setting is now a WebUI upload button instead of a path text field. Only one background is kept: the newest upload is copied over a stable `background.<ext>` file and older uploads are removed. The legacy path key stays hidden as a fallback for existing configs.

## 1.15.4 - 2026-11-28

### Added

- 火龙探测器 (`gdj6`) now accepts **厄尔布鲁士探测器** as a built-in search alias, shown in `/sz 别名列表` and the item card's name-index panel.

## 1.15.3 - 2026-11-28

### Changed

- Price watch now prioritizes stability and low API load: the default polling interval is 180 seconds (three minutes) instead of 60, and installs still on the old 60/120/300-second defaults migrate once. The official auction API only exposes listings ten minutes after creation, so shorter polling cannot detect new listings much sooner.
- Watch creation, list, alert, help and usage cards now explain the official ten-minute auction API delay.

## 1.15.2 - 2026-11-28

### Changed

- The help card's **其他 / MORE** module now leads with `/sz 军械库`, `/sz 估价` and `/sz 候选`; name-management commands (起别名/改名/别名列表) moved to the second description line. The text help lists 军械库, 估价 and 候选 before the name-management commands as well.

## 1.15.1 - 2026-11-28

### Fixed

- `/sz 检查` no longer blocks the command while downloading and merging the official item database. It replies immediately that the check has started, runs the work in the background, and sends the final result separately. Concurrent checks are rejected with a message instead of starting a duplicate task, and the task is cancelled cleanly on plugin reload/shutdown.
- `/sz 别名列表` and the item card's **名称索引** section now include built-in community aliases (for example 钢刺球 → 钢刺猬 / 钢铁刺猬, 岩浆 → 熔岩), not just aliases added locally. The command shows built-in and custom aliases on separate lines.

## 1.15.0 - 2026-11-28

### Added

- Item cards now include a **Name Index / 名称索引** section with display name, English name, item ID, custom aliases and a custom-name marker.
- New admin commands: `/sz 起别名`, `/sz 改名` (or `/sz 重命名`), `/sz 别名列表`, `/sz 删除别名`.
- Aliases are additive, can contain spaces, and are globally uniqueness-checked. Renaming preserves the old display name as an alias unless it conflicts with another item.
- Ambiguous targets show the normal icon candidate card; `sz 候选 <n>` continues the pending alias/rename operation instead of starting a new query.
- Every successful update check now schedules one background official-item-index check per day. It checks the official commit first, skips unchanged downloads, and writes the name table without blocking queries or startup. If the name table is missing during a rename, the command runs the same internal check once and falls back to generating it from the local index if the network fails.
- `/sz 检查` now downloads the archive for the exact official commit instead of the mutable `main.zip`, avoiding stale proxy/CDN archives that reported a new commit but merged zero items. The result now reports new, field-updated and removed item counts, and explicitly says when a commit changed only docs/icons/CI.

### Changed

- Name management is limited to the AstrBot administrator because it changes global search results.
- Alias, rename and delete operations are serialized with item-database updates and use atomic writes plus `.bak` backups.
- The editable name table now uses a baseline file (`item_name_defaults.json`). On later official-index updates, entries still matching the previous author baseline adopt improved translations; non-empty values that differ are treated as user edits/renames and preserved. New items receive the new author translation automatically, while `item_aliases.json` and existing custom names stay intact. The first baseline migration cannot distinguish old generated values from custom edits, so it preserves all differing values safely.

## 1.14.34 - 2026-11-28

### Changed

- `auto_update` now defaults to on. The plugin checks GitHub Releases once after startup and again on the first poll after 04:00 UTC+8 each day, instead of every hour.
- Existing installations still carrying the old default `false` are migrated to `true` once. A marker file prevents a later explicit opt-out from being re-enabled on restart or later plugin updates.

## 1.14.33 - 2026-11-28

### Added

- Hedgehog artifacts now accept the common “刺猬” aliases: 刺球 → 刺猬, 钢刺球 → 钢刺猬 / 钢铁刺猬, 冰刺球 → 冰刺猬. The alias is generated from the English `Hedgehog` name and current Chinese name.
- The Magma artifact now accepts `岩浆` as an alias. Exact extra-alias matches on artifacts take priority over substring matches, so `岩浆` resolves to 熔岩(Magma), while `岩浆战士` still resolves to the Magma Warrior skin.

## 1.14.32 - 2026-11-28

### Fixed

- Corrected reversed Part #1 / Part #3 display icons for ACOG 2x40, DOTSAT, Lantac BMD and Lantac Dragon. The upstream icon files use the opposite red/blue assets from their Master/Stalker metadata.
- The correction only swaps icon URLs at display time; names, IDs, ranks, auction lookups and candidate selection are unchanged. VIKING Tactics is already correct upstream and remains untouched; numbered schematics are also unaffected.

## 1.14.31 - 2026-11-27

### Fixed

- Price-watch background requests now wait at most 5 seconds for foreground commands before proceeding with the remaining API permits. Previously an unexpectedly long or leaked foreground query could block watch polling for minutes.
- Watch slow paths now log lock wait, foreground wait, API time and total time, making future latency directly diagnosable.
- After the API call, watch now refreshes its check timestamp instead of using the tick-start timestamp. This keeps the remaining-time text and the two-minute near-expiry filter accurate after a long wait.
- The watch loop now schedules start-to-start, so a slow tick no longer adds its full duration on top of the polling interval.

## 1.14.30 - 2026-11-24

### Fixed

- Replaced the `√` character (U+221A, square root) with a vector checkmark for claimed reward tiers. Microsoft YaHei has no `✓`/`✔` glyph, so the fallback square-root symbol looked like a radical in QQ images.
- The range note now says “打勾” instead of showing `√`; text mode uses `✓`.

## 1.14.29 - 2026-11-24

### Changed

- Current-week reward display is now a cumulative chain to the right of each task range, e.g. `15档(3级) + 45档(5级)`, instead of a second line below the range.
- Already-claimed tiers are shown grey with a checkmark, e.g. `15档√ + 45档(5级)`. The final level only includes the unclaimed difference.
- A row already at 100 shows `15档√ + 45档√ + 100档√` and adds nothing. Ranges directly at the same claimed tier no longer show a separate “不再加” badge.
- When the current week has no remaining task days after today is done, the ranges collapse to one row such as `本周已完成 20 个及以上：15档√`.

## 1.14.28 - 2026-11-24

### Added

- Season-pass forecasts align with the real weekly reset (Wednesday 12:00 UTC+8).
- The pass card is now organized hierarchically: one overloading block, two medium blocks for “today not enough / today enough”, and dynamic small ranges for the current week's completed task count.
- Small ranges are computed from the daily task target, remaining task days in the current week, and whether today's target is already done. Examples:
  - 2 days left, 40/day, today not done: `0–19` tasks → 45 tier, `20+` → 100 tier.
  - 2 days left, 40/day, today done: `40–59` → 45 tier, `60+` → 100 tier.
  - 3 days left, 40/day, today done: guaranteed 100 tier, one row only.
- Each small range shows the final predicted level directly. Weekly reward XP is no longer shown in these boxes, and users do not add weekly task counts manually.
- Ranges are split again at the 15 / 45 / 100 completed-task boundaries. A completed tier is treated as claimed immediately and already included in the current level; the range only adds the difference to the next unclaimed tier. For example, with 15 already claimed, completing 45 adds only 5 levels, not 8. A range already at 100 shows `不再加`.

### Changed

- “Today done” means the daily target has been completed, not merely that one task was done. The card states this in plain language.
- When the projected final tier equals the already-claimed tier, the row explicitly shows `不再加` and keeps the base level.

## 1.14.27 - 2026-11-12

### Changed

- Existing installations that still use the old default watch values (interval 120, 2 types / 8 total / 5 session / 5 batch) are migrated once to the new defaults (60, 3 / 12 / 8 / 8). Customized values are left untouched.

## 1.14.26 - 2026-11-12

### Changed

- WebUI config is now grouped into API & region, display & images, query behavior, AI queries, emission alerts, artifact price watch, and maintenance/update sections. Legacy flat keys remain readable so existing settings survive the schema change.
- Price-watch defaults expanded to a one-minute interval, 3 artifact types / 12 total subscriptions per user, 8 artifacts per session and 8 artifacts per tick.
- Background emission, arsenal and price-watch API requests now share a single background lock, yield to foreground commands before each call, and leave the remaining API permits for interactive queries. Lunar and SC CORE fallbacks now retry transient failures too.

## 1.14.25 - 2026-11-12

### Fixed

- `/sz 估价` now requires a quality. Omitting it returns the appraisal usage instead of silently mixing all qualities.
- Appraisal ambiguity now returns the same icon-based candidate card used by normal item queries, instead of a plain text candidate list (multiple candidates).

## 1.14.24 - 2026-11-12

### Fixed

- `/sz 估价` now accepts levels without surrounding spaces: `原子 金+15`, `原子 金＋0`, `原子+15 金`, `原子 ＋0 金` and the spaced forms all parse correctly. The not-found card now shows only the item name (for example `马莲`), not the quality/level suffix.

## 1.14.23 - 2026-11-12

### Fixed

- Corrected the Strong Behemoth’s Eye / 强化巨魔眼睛 reference price from 1,000 to 10,000.

## 1.14.22 - 2026-11-12

### Changed

- Arsenal fixed prices: Large Artifact Fragment 1,500; Filter 2,500; Protoartifact 4,000; Strong Behemoth’s Eye 1,000 (reference). Detector Components 2,400; Antiseptic 750; Lymph 1,200 (recycle). Recycle entries render as a green `回收` label; fixed entries bypass the auction refresh.

## 1.14.21 - 2026-11-11

### Fixed

- Item DB check now reports `当前物品库图标：完整` after a full package is installed even though the project full package intentionally omits a small number of official/history items (currently 15). It reports incomplete only when the icon set is materially short. The runtime command still updates only the local installation and never pushes to GitHub.

## 1.14.20 - 2026-11-11

### Changed

- The item DB update command now exports **every** item into `item_name_overrides.json`, not just untranslated slots. Existing Chinese names are pre-filled and can be edited directly; explicit user values/blanks are preserved. Each line still carries `// en: ... | key: ...` for recognition, so English-only items can remain blank.

## 1.14.19 - 2026-11-11

### Changed

- `item_name_overrides.json` is now a complete comment-friendly JSONC translation table. It exports every item, pre-fills existing Chinese names, and leaves untranslated/English-only items blank; each entry carries a trailing `// en: official English name | key: localization key` comment so items such as AK-308 can be recognized. Existing Chinese names can be edited directly. `ItemIndex` strips `//` and `/* */` comments before parsing; the update command preserves user edits and explicit blanks when regenerating.

## 1.14.18 - 2026-11-11

### Added

- Admin commands `/sz 检查`, `/sz 物品库检查` and `/sz 物品库更新` now check the full icon set first, install missing icons from the project full package, merge the official EXBO item database while preserving existing Chinese, and write blank translation slots to `item_name_overrides.json`. The generated JSONC adds a trailing `// en: ... | key: ...` comment per entry; the loader ignores comments. The in-memory index is reloaded after the update; the previous index/overlay is backed up (latest three kept).
- Ambiguous artifact names in `/sz 关注` now register a pending choice, so `/sz 候选 1` can continue the watch creation flow.

### Fixed

- Price-watch creation now serializes the final cap check and insert, so concurrent `/sz 关注` commands cannot exceed the per-user type/session limits; added a per-user total subscription cap (`price_watch_user_total`, default 8).
- Watch scheduling no longer cancels a subscription that was renewed while an alert/expiry message was in flight, and a single failing subscriber no longer aborts the rest of the tick.
- Huge or infinite price tokens are rejected with a friendly message instead of raising `OverflowError`.
- Each qualifying auction lot now gets its own alert instead of all lots being marked seen after the first card.
- Watch list is paginated by user (`/sz 关注列表 [页码]`, `/sz 关注 列表 [页码]`), and shows the actual regions of its subscriptions instead of always the current default region.
- Live WebUI changes to `hide_creator_watermark`, card background/opacity, `font_path` and `render_mode` now apply without reloading; text mode also covers help, storm alerts and watch alerts.
- Clear-watch action card no longer labels its count as a target price; text watch lists now show quality; malformed watch-related config values no longer crash list/create.

## 1.14.17 - 2026-11-11

### Fixed

- Watch action cards now use an action-specific top-right badge: cancel shows `已取消`, clear shows `已清空`, renew shows `已续期`, instead of the generic `已完成`.
- Watch list quality chip shifted 8px left and 4px down (header moved with it) to visually align with the artifact name/target row.

## 1.14.16 - 2026-11-11

### Changed

- Watch list canvas widened from 960 to 1000px so 9-digit targets (e.g. `≤ 123,456,789`) no longer crowd into the remaining-time column. Alert/created/action cards stay 960px; only the table gets the extra 40px.

## 1.14.15 - 2026-11-11

### Fixed

- Watch list headers and values now share the same x positions (`品质`/chip at 540, `目标价`/value at 610, `剩余` at 896).
- Long artifact names truncate the base name with `…` but always preserve the trailing `+等级`; the full `伊里奇 灯泡(Ilyich Lamp) +15` still fits.

## 1.14.14 - 2026-11-11

### Changed

- Watch list columns shifted right: the item column now has 420px, and the quality/target columns moved to 540/610px. Header labels and values now share the same x positions. The full `伊里奇 灯泡(Ilyich Lamp) +15` fits; longer names truncate the base name but always keep the `+等级` suffix.

## 1.14.13 - 2026-11-11

### Fixed

- Watch list remaining-time column now has 20px right padding inside the user block instead of sitting on the border.
- Watch list quality column now shows the quality name (`独特` / `传奇` / `特殊` / `稀有` / `罕见` / `常见`) instead of the color word (`红` / `金` / `蓝` / ...). The chip still uses the quality color for its border/text.

## 1.14.12 - 2026-11-11

### Changed

- Watch list layout rewritten as a clean table under each user block: one header row (`# / 物品 / 品质 / 目标价 / 剩余`), one line per subscription, fixed columns, no more scattered two-line rows.
- Target price uses white 30px, exactly the same size as the artifact name; relative thresholds use a compact `-20% ≈6,000` form so they fit without truncation.
- Kept the 960px canvas so QQ does not shrink the card into unreadable text.

### Tests

- Added action-view assertion; 302 tests and 21 visual signatures pass.

## 1.14.11 - 2026-11-11

### Changed

- Watch cards are now 960px wide (same order as the other cards) instead of 1200–1280px, and the list uses larger 30px labels. QQ scales wide images down to chat width, so the narrower canvas plus larger text keeps the card readable instead of looking squeezed.
- Watch list rows now show the artifact name and target on two lines: target price is white 30px (same size as the name), with remaining time on the first line.
- Added dedicated action cards for cancel, clear and renew instead of plain text; cancel shows the removed item/target, clear shows the count, renew shows the new remaining time.
- Removed the quality-word badge from the created card and vertically centered the artifact name against the icon. Watch titles use the regular CJK font instead of the bold display font, preventing the narrow `关` glyph.

### Tests

- Added the watch-action visual signature; 302 tests and 21 visual signatures pass.

## 1.14.10 - 2026-11-11

### Changed

- Watch-created card: removed the quality word (`红`) chip under the artifact name. The name itself keeps its quality color; only the extra text badge is gone.

## 1.14.9 - 2026-11-11

### Changed

- `/sz 关注` success replies now use a dedicated "关注已创建 / 关注已更新" card with icon, item name, target-price panel, expiry, buyout/auction rules and the current-auction notice, instead of a cramped text block.
- Watch list target-price text now uses white 28px (same size as the artifact name), with a wider column so `≤ 30,000,000` and relative thresholds fit.

### Tests

- Added the watch-created visual signature; 302 tests and 20 visual signatures pass.

## 1.14.8 - 2026-11-11

### Fixed

- Appraisal range bar: when the active buyout is below the historical low or above the high, its "当前 X" label no longer overlaps the min/max labels. Edge cases keep the current label inside the bar area (shifted inward), and the max label is right-aligned.

### Tests

- Added low/high out-of-range appraisal visual signatures; 302 tests and 19 visual signatures pass.

## 1.14.7 - 2026-11-11

### Added

- Price-watch thresholds and caps accept human-readable units case-insensitively: `3K` = 3,000, `3M` / `3kk` = 3,000,000, plus `3,000,000`, `3 000 000`, `3.5M` and `3,5M`. Cyrillic `к/кк/м` are accepted too.

### Tests

- Added unit/separator parser coverage; 302 tests and 17 visual signatures pass.

## 1.14.6 - 2026-11-11

### Added

- Creating a watch now checks the current market: if a buyout lot already matches the target, the command refuses to create a pointless subscription and tells the user the current buyout/price. If only the current auction price matches, the subscription is created with a notice that the next tick will send an auction alert and the task will stay active.

### Tests

- Added current-buyout rejection and current-auction notice tests; 301 tests and 17 visual signatures pass.

## 1.14.5 - 2026-11-11

### Changed

- Price watch now requires a quality: `/sz 关注 <神器> <品质> +等级 <目标价|-N%> [上限]`. Quality is no longer optional because the same artifact at the same level has very different prices across qualities; allowing an all-quality threshold made alerts ambiguous. Existing subscriptions created with an omitted quality remain readable and continue to poll by each lot's own quality.

## 1.14.4 - 2026-11-11

### Changed

- Alert card region is now a large rounded pill (24px text, 52px high), sized to the region text with even padding, vertically centered with the icon/name row and right-aligned with the hero panel edge.

## 1.14.3 - 2026-11-11

### Fixed

- Alert card: restored the quality color on the `神器 +等级` label. Only the extra quality word (`红`) was meant to be removed; the artifact name itself should stay quality-colored. The artifact icon moved back to the left of the name, the region is vertically centered on the far right, and the price/target stay the same size.

## 1.14.2 - 2026-11-11

### Changed

- Alert card: the artifact name is now normal white text, the quality word/dot was removed, and the matching artifact icon moved to the right side. Price and target stay the same size.
- Watch list: enlarged every in-block font (artifact name 28px, target/remaining 20px, nickname 28px) and increased row/block height so the content no longer looks tiny inside large panels.
- Regenerated the watch list and alert visual signatures.

## 1.14.1 - 2026-11-11

### Changed

- Watch list has a dedicated card: each user gets a separate rounded block, the caller's block is pinned first with an accent border and a small `你` badge after their nickname (the old "我的关注" heading is gone). Item labels use their quality color, with separate colors for targets, remaining time and labels.
- Price alerts have a dedicated alert card with a `买断提醒` / `竞拍提醒` badge and title, `STALZONE / PRICE ALERT` eyebrow, quality-colored `神器 +等级`, and distinct colors for price, target, remaining time and notes. The item icon is shown when available.
- Enlarged the artifact name/level text on both watch cards; the buyout price and target price now use the same font size instead of a large/small pair, with the remaining-time line moved below the target.
- Alert and watch-list text fallbacks now group by nickname and carry the `[你]` marker.
- Help card: the `战队` module was moved into `其他`; the freed slot now shows `价格关注 / PRICE WATCH`.
- Fixed `/sz 关注` usage-page parameter alignment for `目标价`.

### Tests

- Added the watch-list visual signature and updated the grouped-list text test; 299 tests and 17 visual signatures pass.

## 1.14.0 - 2026-11-11

### Added

- New artifact price watch: `/sz 关注 <神器> [品质] +等级 <目标价|-N%> [上限]`, plus `/sz 关注列表`, `/sz 取消关注 <序号>`, `/sz 关注 清空`, `/sz 关注 续期 <序号>`.
- Level is required. Each user watches at most 2 artifact types, each session at most 5; multiple users watching the same `(region, item)` share one API fetch per 2-minute tick. The scheduler polls at most 5 distinct artifacts per tick and rotates fairly when there are more.
- Buyout hits send an alert and then cancel that subscription on successful delivery; if delivery fails the subscription is kept for retry. Auction-only hits (buyout above target but current/starting bid at or below target) only alert and keep the subscription.
- Lot dedupe uses `(item, quality, level, amount, start price, buyout price, start time, end time)`; current bid changes do not re-alert the same lot, while a different low auction lot alerts again. Alerts are per subscription, so another watcher's history does not suppress yours.
- Watch list shows everyone in the current session with the caller's own entries pinned; normal users can only cancel their own, while admins/group owners/group admins can cancel anyone in the session. Group notifications mention the exact matched subscriber, never `@all`.
- Absolute thresholds, relative-to-3-day-median thresholds and an optional absolute cap. New relative watches validate that a median exists; unsupported/non-artifact items are rejected.
- New config options: `price_watch_enabled`, `price_watch_interval` (120s), `price_watch_per_user` (2), `price_watch_session_items` (5), `price_watch_batch` (5), `price_watch_group_restrict`, `price_watch_auction_alerts`, `price_watch_ttl_days` (7).
- Price alerts use the dark notice card with `PRICE WATCH` eyebrow, `DEAL`/`BID` watermark and a dedicated visual signature. Watch state persists in `price_watch.json`.

### Tests

- Added parser/statistics/view, cap, shared-query, buyout-cancel, auction-retain, dedupe, relative-threshold, expiry, permission, group-mention and current-price pre-check tests; 301 tests and 17 visual signatures pass.

## 1.13.3 - 2026-11-11

### Changed

- Renamed the appraisal metric "当前最低买断" to "当前在售最低买断" in the card, text fallback, verdict and README, so it is clearly distinguished from historical sale prices. The per-level verdict now reads "当前在售 +15 最低买断..." as well.
- Regenerated the Windows visual signature for the updated labels.

## 1.13.2 - 2026-11-11

### Fixed

- Appraisal card layout: the range bar's min/max labels no longer sit under the verdict pill; the verdict row moved down and the median label is clamped away from the "成交区间" heading when min == median.
- The verdict no longer says "明显高于中位价" for a mixed all-level comparison, which did not say which level it referred to. Without a level the card now shows "全等级概览" plus "指定 +等级 查看该等级的价格判断"; with a level it says "当前 +15 买断高于/低于中位价" and only then shows the percentage. The text fallback mirrors this.
- The "合理买价 / 捡漏线" line is only shown as a single recommendation when a level is selected; the all-level view labels its median as "全等级参考中位".

### Tests

- Updated appraisal view expectations, added a no-level verdict regression, and regenerated the Windows visual signature.

## 1.13.1 - 2026-11-11

### Fixed

- Fixed `NameError: _quality_color is not defined` when `/sz 估价` specified a quality (`/sz 估价 原子 金 +15`). `image_renderer` now has its own quality-color table, so appraisal cards render instead of falling back to text.
- Added a regression test that renders an appraisal view with a specific quality, covering the branch that previously raised.

## 1.13.0 - 2026-11-11

### Added

- New `/sz 估价 <神器> [品质] [+等级]` command (aliases: `估值`, `查价`, `appraise`, `appraisal`, `price`). It estimates artifact prices from official sale history and active buyouts.
- Appraisal shows min/max/median, P25/P75, current lowest buyout, active count and a price-range bar. Without a level it renders a `+0`–`+15` level table; with a level it also breaks the level down by quality.
- Sample window: last 7 days, falling back to 30 days when fewer than 5 sales exist; the card marks small samples and separates "fair buy" (`≤ median`) from "bargain" (`≤ P25`).
- Only artifacts are supported for now; non-artifact queries return a clear "not an artifact" message. Missing arguments show the standard usage card, and ambiguous/nonexistent names reuse the candidate flow.
- Added a dedicated appraisal card renderer, a visual-regression signature, README/help entries and tests for parsing, statistics, filtering, handler behavior and rendering.

### Tests

- 281 tests and 15 visual signatures pass.

## 1.12.2 - 2026-11-11

### Fixed

- Fixed the real cause of `/sz fb`/`/sz 风暴` showing the usage card: the AstrBot adapter appends a transport marker such as `[msg_id:01H...]` to every incoming message. That marker was parsed as the emission region (and polluted every other query argument). `parse_command` now strips trailing `[msg_id:...]` / `[MSG_ID=...]` markers before parsing, so item names, player names, clan names, auction arguments, pass numbers and region tokens stay clean.
- `/sz fb` and `/sz 风暴` no longer show the usage card for a non-region argument. The region is optional, so an unrecognized token now falls back to the configured default region and is logged instead of blocking the query.
- `_dispatch_sz` now falls back to `event.message_obj.message_str` when an adapter leaves `event.message_str` empty.
- Removed the remaining emission usage-card path; the storm query always runs.

### Tests

- Added parser coverage for `[msg_id:...]` markers on auction/player/item/storm commands; 274 tests and 14 visual signatures pass.

## 1.12.1 - 2026-11-11

### Fixed

- `/sz 风暴` no longer falls back to the usage card when the incoming argument repeats the subcommand (`/sz 风暴 风暴`), contains zero-width/invisible characters, or when the LLM tool passes a non-region value such as `风暴`. These now query the configured default region; genuine ASCII region typos still show the usage card.

### Tests

- Added emission normalization coverage for repeated subcommands, invisible characters and non-region LLM arguments; 274 tests and 14 visual signatures pass.

## 1.12.0 - 2026-11-11

### Changed

- Item identity moved to the official **EXBO item database** (`EXBO-Studio/stalzone-database`): 2,367 base items now take IDs, English/Russian names, quality colors, categories and icons from EXBO's auto-updated snapshot instead of the self-maintained wiki catalog. The existing 269 wiki-era entries that EXBO does not publish (old event skins, laptop, etc.) are kept as `supplemental`, so the total stays 2,636.
- Official data has no Chinese. Chinese names stay in the new community overlay `translations/zh_items.json`; untranslated new items fall back to English and can be filled in without touching the generator.
- Bundled common icons (828 in the marketplace package) and the full 2,621-icon pack now come from the official icon library. The existing category filters are preserved by mapping official paths (`supply/*`, `bullet`, `misc`, weapon-module subfolders) onto the plugin's `consumables/*`, `other/*` and `weapon_modules/*` groups.
- Added `tools/fetch_official_database.py` (pinned, concurrent snapshot download with gh-proxy fallback) and `tools/sync_official_items.py` (index regeneration, Chinese overlay, supplemental merge, bundled/full icon export). Workflow documented in `docs/official-item-database.md`.
- Index metadata now exposes `official_count`, `supplemental_count`, per-item `source`, `official_cat` and `official_icon`; existing `icon` URLs remain only as a network fallback because local icons are preferred.

### Tests

- Added official-index metadata and sync-tool regression tests (overlay merge, category mapping, supplemental preservation, icon overwrite boundaries); 273 tests, 14 visual signatures and 80% coverage pass.

## 1.11.11 - 2026-11-11

### Fixed

- Weapon Module and other items whose official auction history returns empty/400 now fall back to Lunar's public sale cache, labeled `Lunar 第三方成交缓存` in the card. The official item ID is sent directly (`1pyq`), so module history is visible again.
- Official history is still preferred; only when it has no price rows does the fallback run. The 20-second auction cache stores the fallback result too.

### Tests

- Added a module-history fallback regression; 270 tests and 14 visual signatures pass.

## 1.11.10 - 2026-11-06

### Changed

- Reverted the Lunar auction-history fallback per user preference: official median, then bundled reference price. The laptop is now a normal manual item (`manual_price=20000`, source `手动`), so the “回收价/NPC” label is gone.
- Arsenal image layout: removed the “凑 10K” column and added a “重量” column after unit price. Weight comes from the Lunar arsenal snapshot per item.

### Tests

- Updated reference/manual expectations and weight field coverage; 269 tests and 14 visual signatures pass.

## 1.11.9 - 2026-11-06

### Fixed

- Added a Lunar auction-history fallback for Arsenal items whose official history is empty/400/404. Lunar uses its own item keys, which is why its page has prices for filters, glowing-skin grafts, PDA parts, etc.; the plugin now reads that public history and labels it `Lunar` rather than pretending it is official.
- Merchant-priced junk (laptop) still checks the configured recycle price before the Lunar fallback; reference seed remains the last resort.
- Arsenal cache schema bumped to version 6 to invalidate v5 entries that lacked Lunar fallback data.

### Tests

- Added Lunar fallback coverage and updated merchant-priority assertions; 269 tests and 14 visual signatures pass.

## 1.11.8 - 2026-11-06

### Fixed

- Arsenal fallback price is now labeled `回收价` (merchant sell price), not `NPC`/`不可交易`. The laptop entry has a configured 20,000 merchant-sell price, so it no longer shows the wrong 3333 or a misleading unmarketable label.
- Price priority is manual → official weighted median → known merchant-sell price → bundled reference price. Only when none exists does the row show `无报价`.

### Tests

- 268 tests and 14 visual signatures pass.

## 1.11.7 - 2026-11-06

### Fixed

- Arsenal refresh now uses the official `catalog_id` before the Lunar-internal `lunar_id`. The laptop (`771lj` vs official `jptUfEGC`) previously fetched another item's history and showed an absurd 3333.
- Official 400/404 or insufficient samples are cached as unavailable, and the display falls back to the bundled reference price labeled `参考`. Manual prices still have the highest priority; items without any fallback show `不可交易`/`无数据` instead of a stale seed.
- Arsenal cache schema bumped to version 5 so the wrong 3333 value is discarded on upgrade.

### Tests

- Added catalog-ID preference, unmarketable fallback and reference-price-after-cache regressions; 268 tests and 14 visual signatures pass.

## 1.11.6 - 2026-11-01

### Fixed

- Bundled the three `7.62` candidate icons (`m0gv2`, `0rpqy`, `1r3j2`) that were previously fetched from the item CDN during tests. This removes the network flake that failed the v1.11.5 Release workflow twice.
- Includes the v1.11.5 artifact-group fix: each level keeps its lowest buyout; a cheaper auction-only listing is appended instead of hiding the buyout.

### Tests

- 266 tests and 14 visual signatures pass.

## 1.11.5 - 2026-11-01

### Fixed

- Artifact level aggregation no longer treats a missing buyout as a cheap buyout. Each level now keeps the lowest **buyout** row; if that level also has an auction-only row cheaper than that buyout, the auction row is appended with `买断 —` instead of hiding the buyout.
- Quantity aggregation already kept both rows; added a regression to lock the behavior for an auction-only lot plus a real buyout.

### Tests

- Added artifact buyout-priority and quantity buyout retention regressions; 266 tests and 14 visual signatures pass.

## 1.11.4 - 2026-11-01

### Fixed

- Self-update downloads now probe the direct GitHub URL and both gh-proxy mirrors with a short ranged read, then download through the fastest one. Previously a slow-but-not-failing direct stream never fell back to a proxy.
- The update start message now includes the package size (for example `完整包 38.8 MB`), and logs record the probe speed, source, downloaded size and elapsed time. This makes slow home connections distinguishable from the smaller light package used on a server.
- The probe uses at most 512 KiB / 4 seconds per candidate; normal fast servers only add a fraction of a second.

### Tests

- 264 tests and 14 visual signatures pass.

## 1.11.3 - 2026-11-01

### Changed

- Arsenal median is now weighted by `amount`: each history entry contributes its per-unit price with the stack size as weight. Example `1@110 + 5@120 + 1@125 + 1@130 + 1@135` now returns 120, not 125.
- Outlier trimming now removes 10% of *units* from each tail instead of 10% of lots, so a large stack is not discarded as a single outlier.
- Cache schema bumped to version 3, invalidating medians computed before the weighted algorithm. Arsenal cache cleanup also drops unknown/removed item keys and stale `.tmp` files.

### Tests

- Added weighted-median and cache-pruning regressions; 264 tests and 14 visual signatures pass.

## 1.11.2 - 2026-11-01

### Fixed

- Arsenal price cache now carries `version: 2`; caches written before the stacked-unit-price fix are rejected on load. This prevents a bot upgrading from v1.11.0 from serving the old wrong prices until the next 3-hour refresh.

### Tests

- 262 tests and 14 visual signatures pass.

## 1.11.1 - 2026-11-01

### Fixed

- Arsenal price refresh now converts each official sale's total lot price to a per-unit price (`price / amount`) before taking the 3-day median. Previously stackable items used the whole lot price as the unit price, making their 10K cost and ranking wrong.

### Tests

- Added a stacked-lot unit-price regression; 262 tests and 14 visual signatures pass.

## 1.11.0 - 2026-11-01

### Added

- `/sz 军械库` (also `arsenal`, `阿森纳`): a 61-item Arsenal buy-list image with daily limits, reputation per item, unit price, 10K reputation cost, days to reach 10K, price source, local icons and English/Chinese names.
- Background price refresh: official history is read 200 records at a time for the last 3 days, outliers are trimmed and the median is stored. The job runs when idle, yields to foreground commands, and atomically swaps the in-memory snapshot and `arsenal_prices.json` only after a complete pass. Refresh interval is about 3 hours.
- Manual prices for illiquid items live in `arsenal_items.json`; the first run shows a seeded snapshot plus manual prices while the official refresh is in progress.
- Daily limits support `无限制` and `不收`; the reset label is 12:00 UTC+8.

### Tests

- Added arsenal command/aliasing, median/outlier, image rendering, atomic snapshot refresh and foreground-yield coverage; 261 tests and 14 visual signatures pass.

## 1.10.3 - 2026-10-30

### Changed

- `/sz 拍卖历史` now distinguishes an omitted page from page 1: without a page it queries the latest 200 official records (quality filters that official result); with any page number (1/2/3...) it reads SC CORE's third-party archive page. This matches the intended semantics and avoids an explicit page 1 unexpectedly hitting the archive.
- The LLM `stalzone_auction_history` tool now treats page `0` (default) as the official latest-200 query and page `1+` as third-party archive pages.

### Tests

- Added official quality filtering and explicit page-1 archive coverage; 256 tests and 14 visual signatures pass.

## 1.10.2 - 2026-10-30

### Changed

- `/sz 拍卖历史` now follows the simpler rule: page 1 reads the latest 200 official records; page 2 and later read SC CORE's `before` cursor directly. The official offset/100-item retry detection was removed, because deployments may ignore offset and it produced repeated pages.
- Added optional quality to `/sz 拍卖历史 <物品> [页码] [品质]`; quality-filtered pages use SC CORE's `qlt` parameter and are labeled as third-party.
- Added `stalzone_auction_history` LLM tool for natural-language history paging.
- `sz 1` is now a shorthand for `sz 候选 1`.

### Tests

- Updated history page tests for page-1 official/page-2 SC CORE and quality filtering; 254 tests and 14 visual signatures pass.

## 1.10.1 - 2026-10-29

### Fixed

- `/sz 拍卖历史` no longer shows page 1 for every page when the deployment ignores the official `offset`. The plugin detects the repeated page signature, retries with 100-item offsets, then fills the requested page from SC CORE's `before` cursor; SC CORE pages are labeled as third-party and capped at 4,000 records for safety.
- An ignored offset with no SC CORE fallback now shows an explicit error card instead of silently presenting page 1 again.

### Tests

- Added an ignored-offset/SC CORE cursor regression; 253 tests and 14 visual signatures pass.

## 1.10.0 - 2026-10-29

### Added

- `/sz 拍卖历史 <物品> [页码]` browses official auction sale history newest-first, 200 records per page. The official endpoint limits `limit` to 200 per request but has an unbounded `offset` and returns `total`, so pages can keep going back until an empty page. The card shows page/page-size/total and a paging hint; candidates from ambiguous item names replay the same page.
- `/sz 拍卖历史` also reports an out-of-range page with the maximum available page instead of a generic empty result.
- A unique English weapon prefix now resolves directly (`KS-12` -> `KS-12 Komrad`), while parenthesized variants still require a candidate choice.

### Tests

- Added history paging/offset, out-of-range page and KS-12 prefix resolution coverage; 252 tests and 14 visual signatures pass.

## 1.9.0 - 2026-10-29

### Added

- `/sz 物品` accepts optional trailing quality and category filters in either order: `准镜 红`, `准镜 红 瞄具`, `准镜 瞄具`. Quality accepts 白/绿/蓝/粉/红/金 and English aliases; category accepts labels such as 武器/瞄具/弹匣/护甲/神器/消耗品, plus aliases like 瞄准镜/红点/全息/弹夹/皮肤.
- Filtering is applied during the single catalog scan before alias ranking, so adding filters does not trigger repeated full searches. Raw IDs also respect a contradictory filter; an empty filtered result shows a filter-specific notice instead of a generic "item not found" card.

### Tests

- Added parser, single-pass narrowing, out-of-range filter and missing-result coverage; 251 tests and 14 visual signatures pass.

## 1.8.1 - 2026-10-29

### Changed

- Storm subscriber notifications are grouped by session: when several users in the same group subscribed, the storm alert now sends one message mentioning all of them instead of one message per user. Private chats still receive one direct message. Failed grouped sends keep all affected subscriptions for retry.

### Tests

- Added a grouped-mention regression with two subscribers in the same group; 248 tests and 14 visual signatures pass.

## 1.8.0 - 2026-10-29

### Added

- `/sz 风暴订阅` (also `/sz 订阅风暴`) subscribes the current user in the current group or private chat to the next storm. Group success replies use a real @ mention; private chats reply directly.
- After the allow-list group image is sent, each subscriber is notified in the session where they subscribed: groups get an @ mention, private chats get a direct message. The notice includes the official start time and reminds the user that the next storm needs a new subscription.
- Subscriptions are one-shot, persist in `emission_auto_state.json` across reloads/restarts, and are only removed after a successful notice. Subscribe during an active storm waits for the next one. `/sz 风暴订阅 状态` and `/sz 风暴订阅 取消` are supported.
- Subscription polling works even when the group allow-list is empty; group image alerts remain disabled in that case. Official QQ bots are rejected because they cannot push unsolicited mentions.

### Tests

- Added subscription mention/private/persistence, one-shot notification, active-storm deferral and no-whitelist polling coverage; 247 tests and 14 visual signatures pass.

## 1.7.4 - 2026-10-29

### Fixed

- Chinese queries no longer resolve to a skin when the bare translated name is an exact skin name and a weapon base has a prefix. For example `蜜獾` now resolves to `AAC 蜜獾` (weapon) instead of the `Ratel` skin; the skin remains reachable via `Ratel` or its item ID. When several weapon bases match, the plugin shows candidates instead of picking one.

### Tests

- Added a Honey Badger/skin resolution regression; 242 tests and 14 visual signatures pass.

## 1.7.3 - 2026-10-29

### Added

- Six AstrBot LLM tools for natural-language queries: `stalzone_auction`, `stalzone_item`, `stalzone_player`, `stalzone_emission`, `stalzone_balance` and `stalzone_pass`. The model extracts parameters from chat and the plugin sends the normal image card directly, without returning the image to the model or producing a duplicate text answer.
- `llm_tools_enabled` config switch (default on) and documentation for enabling function calling in AstrBot. Tools can also be managed with AstrBot's `/tool` commands.

### Tests

- Added all-tool image routing, auction parameter composition and disabled-tool coverage; 241 tests and 14 visual signatures pass.

## 1.7.2 - 2026-10-29

### Changed

- Missing-argument help is now sent as a rendered command-guide card instead of plain text, so QQ's newline handling cannot break the layout. The card follows the shared STALZONE visual style: accent label, syntax box with colored `<required>` / `[optional]` placeholders, aligned parameter table, permission strip and a terminal-style example block.
- Usage cards are generated once per command and cached next to the help image; text output remains the fallback when rendering is disabled or Pillow/CJK fonts are unavailable. This also covers handlers that return their usage block for malformed arguments.

### Tests

- Added usage-card caching/routing and all-command rendering tests, plus a 14th Windows visual signature; 238 tests and 14 visual signatures pass.

## 1.7.1 - 2026-10-29

### Changed

- Commands that require arguments now return a detailed usage block when the argument is missing: purpose, parameter table and examples, with consistent formatting. This covers auction, item, player, balance, pass, clan, candidate, storm-alert whitelist, default region and auction display mode. `/sz emission` was added as an explicit alias in the storm usage text.

### Tests

- Added missing-argument usage coverage; 236 tests and 13 visual signatures pass.

## 1.7.0 - 2026-10-29

### Added

- `/sz 风暴提醒 白名单 <群号>` / `/sz 风暴提醒 黑名单 <群号>`: edit the same `emission_group_whitelist` used by the WebUI. The blacklist form only removes the group from the whitelist (it does not add it to the deny-list), so adding it back works; adding a whitelist group also clears an old blacklist entry.
- `/sz 区服切换 <ru/eu/na/sea/nea>` (or `/sz 默认区服`) and `/sz 拍卖显示模式 <0/1/聚合/全部>`: persist their changes to the plugin config; the auction-mode command accepts `0`/`聚合` for aggregate and `1`/`全部` for full rendering.
- These setting commands, `/sz diag` and `/sz 更新` now require AstrBot admin, QQ group owner or QQ group admin. `/sz 版本` remains unrestricted.
- `sz` replies now mark the event as handled and stop its propagation, preventing AstrBot from answering the same command again as plain text after the image/text reply.

### Tests

- Added whitelist/region/auction-mode, permission and event-stop coverage; 235 tests and 13 visual signatures pass.

## 1.6.8 - 2026-10-29

### Changed

- Manual self-update messages are reduced to avoid platform anti-spam limits: one start notice with the current/target version and package type, then one post-hot-reload completion or failure notice. Intermediate download/backup/unzip steps are no longer sent; errors still surface in the final reply.

### Tests

- Updated update-flow expectations; 231 tests and 13 visual signatures pass.

## 1.6.7 - 2026-10-29

### Added

- GitHub fallback proxy support for release API, item-index and package downloads: direct URLs are tried first, then `https://gh-proxy.com/`, then `https://v4.gh-proxy.org/`. This covers hosts that cannot reach GitHub directly or time out mid-download; proxy URLs use the `proxy/https://github.com/...` form.
- Downloaded archives are checked with `zipfile.is_zipfile` before backup/overwrite, so a proxy error page cannot replace the plugin.

### Tests

- Added proxy URL construction coverage; 231 tests and 13 visual signatures pass.

## 1.6.6 - 2026-10-29

### Added

- Weapon-module auction names now draw each of the three affixes in its own component quality color (white/green/blue/pink/red/gold), so a module with blue/white/green parts shows three colors while the row's overall quality still drives the quality filter and row color. Missing component quality falls back to the module's overall `qlt`.

### Tests

- Added per-component affix color coverage; 230 tests and 13 visual signatures pass.

## 1.6.5 - 2026-10-29

### Added

- Check-only version commands: `/sz 版本`, `/sz 检查版本`, `/sz 检查更新` (also `version`/`check`). They query the GitHub latest Release, compare it with the running version, and report either "up to date" or the newer version. They never download, back up or update anything, and have no administrator restriction.

### Tests

- Added parser aliases and a no-update version-check test; 229 tests and 13 visual signatures pass.

## 1.6.4 - 2026-10-29

### Changed

- Update backups are now capped at the latest three copies. Pruning runs at plugin startup and after each new backup, so repeated updates no longer accumulate dozens of 40 MB directories. The current backup is always retained for rollback.

### Tests

- Added backup-retention coverage; 228 tests and 13 visual signatures pass.

## 1.6.3 - 2026-10-29

### Changed

- Automatic updates are silent again: no group notices and no coupling to the emission allow-list; the hourly task only checks, updates and writes logs.
- Manual `/sz 更新` now sends a separate completion message to the initiating session after the hot reload finishes (or a failure message asking for a manual reload if the reload fails). The removed `update_notify_target` option is no longer used.
- Icon-completeness checks ignore the four catalog entries that have no icon in the official full package (`1rk6g`, `5lrg1`, `96jyz`, `3gp95`), so an installation already using the full package no longer downloads the full package on every update.

### Tests

- Updated the update-flow test to assert the post-reload notice targets the command event; 227 tests and 13 visual signatures pass.

## 1.6.2 - 2026-10-29

### Added

- Automatic updates now send a post-reload group notice: "STALZONE 插件已自动更新到 vX，热重载完成。" The new `update_notify_target` option accepts one or more group numbers/UMOs; when empty it reuses the emission allow-list groups, and if that is also empty the update only writes logs.
- If the post-update hot reload fails, the configured notification groups receive a failure notice asking for a manual reload.

### Tests

- Added explicit update-notification target coverage; 228 tests and 13 visual signatures pass.

## 1.6.1 - 2026-10-29

### Changed

- Auction rows for any item with multiple qualities (artifacts, module cores, weapon modules, and other quality-tiered items) no longer show the "最低单价/最低价" badge; quality color/grouping already conveys the cheap row. Single-quality items keep the existing badge.

### Tests

- Updated weapon-module coverage for badge suppression; 227 tests and 13 visual signatures pass.

## 1.6.0 - 2026-10-29

### Added

- Self-update commands: `/sz 插件更新`, `/sz 更新插件`, `/sz 更新`, `/sz update` (also `插件 更新`). The plugin queries the GitHub latest Release, compares `tag_name`, downloads the full or light zip, backs up the current plugin directory, applies the update asynchronously, and hot-reloads through AstrBot's plugin manager.
- The updater checks the release `item_index.json` against local `item_icons`: missing common item icons select `astrbot_plugin_stalzone_full.zip`; otherwise the light package is used. A light overlay keeps existing extra icons.
- Every step (version check, icon check, download, backup, unzip/overwrite, reload) is reported in the chat when triggered by a user. Download/backup/copy operations run off the event loop.
- New config `auto_update` (default false): an hourly background check updates automatically when a newer Release exists; the loop stays alive so the WebUI toggle needs no reload. New config `update_admin_only` (default true) restricts manual updates to administrators.
- On GitHub timeout/network/API errors the bot reports a friendly message and leaves the current version untouched. Failed overwrites restore the backup and report the backup path.

### Tests

- Added command aliases, latest-version/admin guard, package-selection, zip install/rollback and update-flow coverage; 227 tests and 13 visual signatures pass.

## 1.5.1 - 2026-10-29

### Added

- New WebUI option `auction_display_mode`: `aggregate` (default, same quantity/quality grouping and 30-row limits as before) or `full` (render every fetched active lot, skipping aggregation, quality grouping and head/tail truncation). The mode can be switched at any time and applies to the next auction query.
- Full mode fetches up to 200 lots, keeps buyout-descending order, shows the unit-price column for stackable items, and keeps the recent-trades limits unchanged.

### Performance

- Full-mode cards reuse the wallpaper/background and normalized-icon caches, keep `compress_level=1`, and cap the canvas at 12000px; a 200-row card renders in about 0.25s warm on the test machine.

### Tests

- Added full-display aggregation/truncation coverage and handler wiring; 222 tests and 13 visual signatures pass.

## 1.5.0 - 2026-10-29

### Added

- Synced the item database with the 2026-10-28 game update: 21 new official items, including Athame (`阿萨梅`), Modified Colt Walker (`改装版柯尔特沃克`), PTRD-M tranquilizer rounds, CR-380 Battery, 5.45 Extended Magazine and the autumn26 motifs/tokens/crates.
- Item names were regenerated from `zh_new.lang`; new items carry Chinese names, English/Russian names, categories, official icons and item details (descriptions, stats) from the official EXBO database.
- Added official icons for the new items to both the bundled icon set (828) and the full icon set (2,621).

### Balance history

- Added the 2026-10-28 Patch Notes to `/sz 调整`: AR/sniper/MG/SMG/pistol/shotgun/attachment/armor changes, event reward randomization, and the Detector Components sale-limit adjustment. Queries such as `/sz 调整 FN Scar-H` and `/sz 调整 SR-3M` now surface the 10-28 values.

### Tests

- Added new-item resolution/icon coverage and a 2026-10-28 balance regression; 220 tests and 13 visual signatures pass.

## 1.4.4 - 2026-10-28

### Fixed

- Automatic storm alerts no longer stop checking after the old 2–4h window. The plugin keeps a three-minute slow probe outside the window (and still polls every minute inside it), so a game update that shifts the storm cadence no longer leaves `last_check` frozen and misses every storm.
- Diag now shows the slow-probe state (`每 3 分钟预检` / `每 3 分钟探测`) so a stale check time is distinguishable from a stopped task.
- Successful probes with an empty payload now update `last_check_at` as well, instead of leaving an old timestamp.

### Tests

- Updated the outside-window test and added a regression that catches a storm after an old 4h+ window; 218 tests and 13 visual signatures pass.

## 1.4.3 - 2026-10-28

### Changed

- Help menu now documents affix filtering for weapon modules and quality filtering for module cores, in both the image cards and the plain-text fallback. The auction card shows `/sz 拍卖 <物品> [品质] [词条]` with the new examples.

## 1.4.2 - 2026-10-28

### Added

- `/sz 拍卖 模块核心 蓝` now applies the quality filter. Without a filter the recent list stays at three rows per quality; with a quality filter it shows up to ten rows of that quality, keeps the quality group header, drops the lowest-price badge, and labels the filter under the active table.

### Performance

- Wallpaper resize/brighten/blur results are cached per background and card size, and normalized item icons are cached per icon file; warm auction renders drop to roughly 0.04s from about 0.10s on the test machine.
- Module-core history fetches shrink to 30 rows (10 when a quality is selected) instead of 100; module lots fetch 200 only when a filter needs the extra coverage.

### Tests

- Added module-core quality-filter/history-limit coverage; 217 tests and 13 visual signatures pass.

## 1.4.1 - 2026-10-28

### Changed

- Module-core (`模块核心`, `9yow`) recent/history trades now show at most three rows per quality, grouped from gold to white, matching the artifact history layout. The date walk fetches extra rows so six quality groups can still be represented.
- The per-quality limit applies only to module cores; other stackable items keep the ten-row total list, and multi-quality non-stackables such as weapon modules are unchanged.

### Tests

- Added per-quality recent-limit coverage for module cores and its handler wiring; 216 tests and 13 visual signatures pass.

## 1.4.0 - 2026-10-28

### Added

- Weapon modules (`武器模块`, `1pyq`) are named by their three rolled affixes with Chinese translations, e.g. `瞬间 后退 猎人`. The order is add-on, deviation, concept; unknown ids fall back to their readable English key.
- Module auctions are sorted by buyout price from high to low, keep the existing 30-row head/tail limit, and are not treated as stackable quantity groups.
- `/sz 拍卖 武器模块` accepts a quality filter, a fuzzy affix filter, or both: `武器模块 粉`, `武器模块 抑制器`, `武器模块 粉 抑制器`. The affix filter matches Chinese, English and definition ids.
- The card shows the applied quality/affix filter under the active table; text output shows the same filter.

### Tests

- Added module parser, naming, quality/affix filtering and end-to-end handler coverage; 214 tests and 13 visual signatures pass.

## 1.3.15 - 2026-10-27

### Changed

- Recent trades for multi-quality stackables are grouped by quality as well (gold to white), with colored group headers and a "按品质分组，组内时间倒序" heading; the global ten-row cap still applies before grouping.
- The "最低单价" badge is no longer shown in these quality-grouped recent lists, since the per-quality groups already make the cheap rows obvious. Single-quality items keep the badge and the old flat list.
- Long quantity notes can use two lines instead of being clipped.

### Tests

- Extended module-core coverage for grouped recent trades and badge suppression; 210 tests and 13 visual signatures pass.

## 1.3.14 - 2026-10-27

### Changed

- Multi-quality stackable non-artifacts now group by quality from gold down to white, with a colored quality header per group; unit price is the sort order only inside each group. A cheap white listing can no longer push every other quality below it. Single-quality and non-stacked items keep the previous ordering.

### Tests

- Extended module-core coverage for quality grouping and header order; 210 tests and 13 visual signatures pass.

## 1.3.13 - 2026-10-27

### Added

- Quality-tiered non-artifacts such as module cores now color each auction row by its own `qlt` (white / green / blue / pink / red / gold), while rank-colored items keep their catalog rank color.
- Quantity aggregation now groups by amount **and** quality, so the same stack size listed at several qualities stays visible; each combination still keeps its lowest buyout, plus a cheaper auction row when one exists. Names and columns are unchanged; text output adds a short quality label when more than one quality is present.

### Tests

- Added module-core quality coverage; 210 tests and 13 visual signatures pass.

## 1.3.12 - 2026-10-27

### Fixed

- Short auction names are no longer clipped in the recent-trades table: the name column now budgets active and recent rows separately, including the recent list's 16px indent. A five-character artifact such as `伊里奇 灯泡` keeps its full name and `＋15`.
- Name-fit samples now use real catalog items instead of synthetic long labels, so the layout result matches what a group actually sees.

### Tests

- Added name-column budget coverage; 209 tests and 13 visual signatures pass.

## 1.3.11 - 2026-10-25

### Fixed

- Long auction names now truncate only the base name while keeping the trailing `＋level` visible; `伊里奇灯泡…` can no longer hide `＋15`.
- Stacked item names likewise keep `×amount` when the base name is shortened, in both the active table and recent trades.

### Tests

- Added suffix-preserving name-fit coverage; 208 tests and 13 visual signatures pass.

## 1.3.10 - 2026-10-25

### Fixed

- OneBot `unique_session` UMOs such as `aiocqhttp:GroupMessage:111222_333444` are now parsed to the group id `333444`, and proactive targets are normalized back to `platform:GroupMessage:group` instead of the sender-specific session.
- Automatic alerts again accept custom OneBot adapter IDs. Instead of requiring an `aiocqhttp`/`onebot` prefix, only clearly non-QQ platforms (Telegram, Discord, Slack, Matrix, Feishu/Lark, WeChat/WeCom, DingTalk and Mattermost) are rejected.

### Tests

- Added unique-session normalization and custom-adapter coverage; 207 tests and 13 visual signatures pass.

## 1.3.9 - 2026-10-25

### Changed

- Updated the help card's clan entry: it now shows the parenthesized-tag priority and arbitrary tag length instead of the old `4-letter tag` wording.
- Help/footer now says the background wallpaper is configurable.
- Updated the text help line for clan lookup to match the new tag behavior.

### Tests

- Regenerated the 13 visual signatures; 206 tests pass.

## 1.3.8 - 2026-10-25

### Changed

- Clan lookup now prioritizes the tag inside the clan name's parentheses, then an exact full name, then the official tag field, and finally partial matches. Tags are no longer restricted to four letters.
- Clan not-found messages now say `战队名称错误或战队资料未公开`, covering private clan profiles instead of implying a query bug.
- Clan directory reads are faster: the first page is fetched once, remaining pages (up to 600 clans) are fetched in parallel, and the directory is cached for five minutes.
- Clan descriptions now strip PDA colour codes like player bios and keep their line breaks.

### Tests

- Added arbitrary tag length, parenthesized-tag priority, directory cache, private-profile message and PDA-description coverage; 206 tests and 13 visual signatures pass.

## 1.3.7 - 2026-10-25

### Changed

- Temporary API failures now use more formal wording: `官方数据服务暂时未响应，请稍后重试；连续失败请等待约 30 秒。` Rate-limit, timeout and response-error messages were formalized too.
- API failures in image mode now render a dedicated dark `服务提示` card with a subtle `RETRY` watermark, amber accent, original query and retry guidance, instead of a generic text card.
- The bottom-left hint now reads `更多功能：/sz help 获取菜单`; its position, size, color and the creator-watermark switch are unchanged.

### Tests

- Added the error-card visual signature (13 total); 203 tests pass.

## 1.3.6 - 2026-10-25

### Changed

- Temporary API failures now use friendly, actionable messages instead of `官方 API 暂时不可用`: users are told to send the query again, and to wait about half a minute after repeated failures. Rate-limit and timeout messages were softened too.
- No extra retry sleep was added: the client already makes up to 3 attempts with non-blocking 0.5s/1.0s backoff (plus jitter); 429 honors `Retry-After` up to 2s, and the circuit opens for 30s after repeated failures.

### Tests

- Added user-facing error message coverage; 203 tests and 12 visual signatures pass.

## 1.3.5 - 2026-10-25

### Fixed

- Exact Chinese names shared by a weapon and another item (for example `逆变器` and `清道夫的AKS`) no longer silently resolve to the non-weapon entry; they now show candidates. A unique exact name such as `冰霜` still resolves directly.
- Automatic storm alerts now accept only known QQ-compatible OneBot adapters (`aiocqhttp`, `onebot`, `qq`, `napcat`, `llonebot`, `lagrange`, `cqhttp`, `go-cqhttp`) instead of every non-official platform, preventing a numeric QQ whitelist from being sent through Telegram or another adapter.

### Tests

- Audited all 352 weapon and 104 artifact names for wrong auto-resolution; added duplicate Chinese name and non-QQ platform coverage. 202 tests and 12 visual signatures pass.

## 1.3.4 - 2026-10-25

### Fixed

- A unique exact Chinese base name now wins before the mixed-category candidate check: `冰霜` resolves directly to the Frost artifact (`gyln`), while true duplicates such as `变压器` still show candidates. Weapon variants keep the existing base-weapon behavior (`x95`), and `mk47`/`mp7` still show candidates including skins.

### Tests

- Added exact-Chinese artifact vs duplicate-name coverage; 201 tests and 12 visual signatures pass.

## 1.3.3 - 2026-10-25

### Changed

- Short ambiguous weapon tokens now show candidates instead of silently choosing the base weapon. `mk47` lists MK47 Mutant, its parts and Melted MK47; `mp7` lists Melted MP7, HK MP7A2 and related matches.
- Same-category variants still auto-resolve when unambiguous (for example `x95` → IWI Tavor X95); explicit skin names still resolve directly.
- Fuzzy matching no longer uses raw item IDs, removing unrelated candidates such as Zombie Eye (`m2k7`) from an `mk47` search.

### Tests

- Updated resolver integration coverage to use a real catalog item; 200 tests and 12 visual signatures pass.

## 1.3.2 - 2026-10-25

### Fixed

- Short weapon tokens now resolve to the base weapon instead of a skin: `mk47` → `MK47 突变体`, `mp7` → `HK MP7A2`. When matches contain exactly one weapon, that weapon wins before suffix matching; explicit skin names such as `熔融 MK47` still resolve to the skin.
- Ambiguous two-character tokens such as `m4` now return candidates instead of an arbitrary suffix match.

### Tests

- Added MK47/MP7/skin/ambiguous-token resolver coverage; 200 tests and 12 visual signatures pass.

## 1.3.1 - 2026-10-25

### Fixed

- Artifact balance-history search now starts only at an exact item header. Short artifact names such as `Frost`/`冰霜` no longer match stat lines, `Frost Troopers`, `Frost Razor` or `frost consumables`; property-only labels are skipped and the weapon-only curated index is not used for artifacts.
- Expanded English balance-term translation: singular `Psy-emission`, Frost/thermal/bioinfection/bleeding/radiation resistance, instant healing, new-property phrases, nested values after arrows, and ASCII colons normalized to Chinese punctuation.

### Tests

- Added Frost false-positive and stat-translation coverage; 199 tests and 12 visual signatures pass.

## 1.3.0 - 2026-10-25

### Added

- Global card background configuration: `card_background` selects one of 16 bundled official wallpapers (or `default`), `card_background_custom` accepts a custom image path, and `card_panel_opacity` controls the shared card panel opacity from 0 to 1.
- The selected wallpaper is used by normal cards, the help card and the emission poster; the help and storm posters keep their own dark/red treatments.
- Help-image cache keys now include the selected background file and opacity.

### Tests

- Added background preset/custom-path/opacity and plugin-config application coverage; 197 tests and 12 visual signatures pass.

## 1.2.2 - 2026-10-25

### Fixed

- Automatic storm alerts no longer require the platform ID to start with `aiocqhttp`/`onebot`. Any non-official adapter (including custom OneBot IDs such as `qq`, `napcat` or `aiocqhttp_1`) is accepted again; only `qq_official`/`qq_official_webhook` are excluded.
- `_platform_prefix()` now reads the bare platform name stored in `emission_auto_state.json`, so numeric whitelists work after restart even when no target UMO has been cached yet.
- Added regression coverage for custom OneBot adapter IDs and state-only platform prefixes; 195 tests pass.

## 1.2.1 - 2026-10-25

### Fixed

- `metadata.yaml` declared only `aiocqhttp` in `support_platforms`, so the plugin page still showed OneBot v11 as the sole supported platform. Added `qq_official` and `qq_official_webhook` (and mirrored them in `platforms`).

### Tests

- 193 tests and 12 visual signatures pass.

## 1.2.0 - 2026-10-25

### Added

- QQ Official Bot support for both AstrBot adapters: WebSocket (`qq_official`) and Webhook (`qq_official_webhook`). AstrBot handles official image uploads; commands and image replies use the same dispatch path as OneBot.
- Group target parsing now recognizes official `GROUP-...` openids and combined `USER-..._GROUP-...` sessions, in addition to numeric OneBot group IDs.

### Changed

- Automatic storm alerts are explicitly OneBot-only. QQ Official groups are skipped from the allow-list, do not trigger API polling when no OneBot target remains, and show `无可用 OneBot 群` in diagnostics. This avoids relying on official bots' passive-reply window and cached `msg_id` for unsolicited alerts.
- Config hints and README now document the OneBot/official platform split.

### Tests

- Added official UMO parsing, mixed allow-list, official-only polling skip, and official command-path coverage; 193 tests and 12 visual signatures pass.

## 1.1.30 - 2026-10-24

### Changed

- Candidate-list icons now sit on a subtle neutral gradient frame and receive a gentle shadow-lift, contrast and rim-glow treatment. Dark weapons such as AK-74M and M4A1 are readable without brightening the whole card or shifting icon hues.
- Small candidate icons are normalized to the 76px inner frame, matching the top-right icon treatment.

### Tests

- Candidate visual case now uses real dark weapon icons; 188 tests and 12 visual signatures pass.

## 1.1.29 - 2026-10-24

### Fixed

- Artifact lots/history entries whose API payload omits `additional.qlt` now default to 常见（白） instead of showing `品质未标注`. Valid qlt 1–5 values are still preserved, and filtering by 白 includes these missing-quality records.

### Tests

- Added missing-quality artifact coverage; 188 tests and 12 visual signatures pass.

## 1.1.28 - 2026-10-24

### Fixed

- `api_client.py` now imports `logger` only from `astrbot.api` (matching `main.py`) and no longer uses the Python stdlib `logging` module. Tests and the manual demo smoke script provide a minimal AstrBot logger stub when run outside AstrBot.

### Tests

- 187 tests and 12 visual signatures pass.

## 1.1.27 - 2026-10-24

### Changed

- Top-right item icons now use one 124px frame, measured from Snake Eye: larger icons are downscaled, small 74×76 icons are upscaled with LANCZOS, and non-square artwork is centered without distortion.
- Applied to auction, quantity auction, empty auction and item/text cards; the empty-auction title keeps extra clearance for the larger frame.

### Tests

- Extended icon coverage to assert a 64px source fills the 124px frame; 187 tests and 12 visual signatures pass.

## 1.1.26 - 2026-10-24

### Performance

- Replaced the expensive PNG `optimize=True` encoder with `compress_level=1` for every rendered card. The image pixels are unchanged; only encoding is faster and files are slightly larger.
- Local benchmark (render only, Windows): 4-lot artifact card 0.46s → 0.08s; 100-lot artifact reduced to 17 displayed rows 0.69s → 0.10s; 100-lot artifact with all rows 1.39s → 0.25s; 100-quantity/200-row quantity card 2.27s → 0.51s. View construction stays under 1ms.

### Tests

- 187 tests and 12 visual signatures pass; visual pixels are unchanged.

## 1.1.25 - 2026-10-24

### Fixed

- The signature and the `更多功能` hint now stay inside the rounded card border; the signature clamp reserves the 12px border inset plus a small margin, and auction cards keep enough bottom space for the shared baseline.

### Tests

- Regenerated the 12 Windows visual signatures; 187 tests pass.

## 1.1.24 - 2026-10-24

### Changed

- Missing or zero start/buyout prices now render as `—` everywhere instead of `\`.
- The `更多功能：sz help 获取菜单` footer hint is larger (15px instead of 12px).
- Auction card heights now match their content, removing the extra empty strip below the signature while keeping a small bottom margin.

### Tests

- Added missing-price coverage; regenerated the 12 Windows visual signatures; 187 tests pass.

## 1.1.23 - 2026-10-24

### Changed

- Rolled the quantity-mode image layout back to the earlier single-column auction table: `名称 / 起拍 / 买断 / 单价 / 剩余时间`.
- Removed the two-column quantity table, its divider and the recent-trades centering experiments. Every aggregated quantity row is rendered in one column, however tall the card becomes.
- Quantity aggregation logic is unchanged: one lowest-buyout row per amount, plus a cheaper auction row when applicable. The item icon and recent-trades table remain.

### Tests

- Regenerated the 12 Windows visual signatures; 186 tests pass.

## 1.1.22 - 2026-10-24

### Changed

- Recent trades are left-aligned again; the section now uses its own larger 20px body / 17px headers and 32px rows, so it can grow downward independently of the two-column quantity table.
- Single-column quantity cards widen when needed to fit full recent-trade names instead of truncating them.

### Tests

- Regenerated the 12 Windows visual signatures; 187 tests pass.

## 1.1.21 - 2026-10-24

### Changed

- The two-column quantity divider now uses the same border color as the horizontal separators.
- Recent trades below a two-column quantity table are now an independent centered block with 19px names/prices and 16px headers/time, instead of stretching the small columns across the full card width.

### Tests

- Regenerated the 12 Windows visual signatures; 187 tests pass.

## 1.1.20 - 2026-10-24

### Fixed

- Restored the item thumbnail in the top-right corner of quantity-mode auction cards; the icon was previously bypassed when the renderer switched to the quantity table.
- Single-column quantity cards now size themselves to the content, so the unit price sits next to the name instead of leaving a large empty middle.
- Two-column quantity tables now draw a visible vertical divider between the columns.
- Kept the same 18px font for unit prices, totals and auction annotations; overlap is avoided with measured columns, not smaller text.

### Tests

- Added item-icon and two-column-divider render coverage; 187 tests and 12 visual signatures pass.

## 1.1.19 - 2026-10-24

### Fixed

- Quantity-table total prices now use the same 18px font as unit prices; overlap is handled by measured column widths and by dropping the remaining-time column in two-column mode instead of shrinking the total font.

### Tests

- Regenerated the 12 Windows visual signatures; 185 tests pass.

## 1.1.18 - 2026-10-24

### Fixed

- The two-column quantity table no longer overlaps unit price, total and `竞拍 · x` for long item names or 7-digit prices; column widths now follow the actual text, and two-column mode drops the remaining-time column.
- Quantity rows keep their `×N` suffix visible even when the item name is truncated.
- The `更多功能` hint now shares the signature baseline instead of dropping below the watermark.

### Tests

- Added the `auction_quantity_many` stress signature (12 visual signatures total); 185 tests pass.

## 1.1.17 - 2026-10-24

### Changed

- Non-stackable non-artifact auction rows (guns, equipment, detectors, etc.) no longer show a unit-price column; they show start and buyout prices only.
- The quantity table moves the unit-price column closer to the total, removing the wide empty middle.
- Restored the `名称 / 成交价 / 单价 / 时间` header for the recent-trades table in the quantity card.

### Tests

- Updated non-stackable table/header coverage; 185 tests and 11 visual signatures pass.

## 1.1.16 - 2026-10-24

### Changed

- The stackable quantity section is now titled `按数量汇总` with an explicit subtitle: each quantity shows the lowest buyout, adding an auction row when its price is lower.
- Auction rows show `竞拍 · 100,000` immediately after the unit price; the redundant `总价` wording and parentheses were removed.

### Tests

- Updated the quantity heading/annotation assertions; 185 tests and 11 visual signatures pass.

## 1.1.15 - 2026-10-24

### Changed

- Auction offer metadata moved from the item name to the price column: auction rows now show `单价 (竞拍·总价xx)`, while buyout rows remain unlabeled.
- Quantity table header uses `总价` for the buyout/auction total column.

### Tests

- Updated the quantity annotation assertion; 185 tests and 11 visual signatures pass.

## 1.1.14 - 2026-10-24

### Fixed

- Stackable quantity rows now use the item quality color instead of the neutral text color.
- Only auction offers get a `竞拍` label; buyout rows no longer repeat a redundant `买断` label in the image or text.
- Fixed the quantity table's bottom divider overlapping the final row by accounting for the section header offset in the card height.

### Tests

- Updated quantity-label assertions; 185 tests and 11 visual signatures pass.

## 1.1.13 - 2026-10-24

### Changed

- Per stack quantity, the card now shows the cheapest buyout offer and, when the cheapest auction/start price is lower than that buyout, an additional auction row (maximum two rows per quantity).
- If the lowest auction price is greater than or equal to the lowest buyout, the auction row is omitted.
- Both offer types are labeled `买断` / `竞拍` in the image and text, and all offers are sorted by unit price ascending.

### Tests

- Added auction-vs-buyout omission and duplicate-offer coverage; 185 tests and 11 visual signatures pass.

## 1.1.12 - 2026-10-24

### Changed

- Stackable non-artifact quantity rows are ordered by unit price ascending (cheapest first) after keeping one cheapest listing per actual amount. Amounts are only a tie-breaker.

### Tests

- Updated the quantity-order assertion; 184 tests and 11 visual signatures pass.

## 1.1.11 - 2026-10-24

### Added

- Stackable non-artifact auctions are now grouped by the actual stack amounts. Each distinct quantity shows only its cheapest-unit listing, computed with one O(n) dictionary pass over the returned lots (no 1..max loop). More than 30 distinct quantities use a compact two-column table.
- The auction card and text output show the number of distinct quantities and total listings.

### Tests

- Added quantity aggregation coverage and an `auction_quantity` visual signature; 184 tests and 11 visual signatures pass.

## 1.1.10 - 2026-10-24

### Changed

- Red and gold artifacts no longer count toward the 30-lot artifact limit and are always shown in full. The limit is evaluated only against other qualities.
- When artifact grouping is triggered, rows inside each quality section are sorted by price descending; red/gold sections show every listing, while other qualities keep one cheapest lot per +0/+N level.
- If 30 or fewer non-red/gold artifact lots exist, every artifact lot is shown without grouping, even when red/gold raises the total above 30.

### Tests

- Added red/gold exemption, full red/gold display and price-order coverage; 183 tests and 10 visual signatures pass.

## 1.1.9 - 2026-10-24

### Fixed

- Excluded the CI-only `full_icons/` staging directory from the marketplace package. The v1.1.8 release build copied the full icon source into the small zip, pushed it over 16 MiB and failed at the package-size check.
- Both release assets are now generated successfully: the marketplace zip (826 icons) and the GitHub full zip (2,600 icons).

### Tests

- No runtime changes; 181 tests and 10 visual signatures pass.

## 1.1.8 - 2026-10-24

### Added

- GitHub releases now publish two zips: the marketplace-safe `astrbot_plugin_stalzone.zip` with 826 common icons, and `astrbot_plugin_stalzone_full.zip` with all 2,600 icons for GitHub/source users.
- The full zip is built in CI from the current master code plus the `icons-full` branch's icon set, so GitHub users can install the complete version in one step without a separate icon pack.

### Tests

- Both zips are generated and size-checked; 181 tests and 10 visual signatures pass.

## 1.1.7 - 2026-10-24

### Fixed

- Added `tests/__init__.py` so the release workflow's `unittest discover -s tests` can import the test package reliably. The v1.1.6 release job stopped at test discovery; runtime code and the slimmed marketplace archive are unchanged.

### Tests

- `python -m unittest discover -s tests` now runs all 181 tests and 10 visual signatures.

## 1.1.6 - 2026-10-24

### Changed

- Slimmed the `master` tree to 826 common icons and moved the complete 2,600-icon set plus README preview images to the `icons-full` branch. This keeps GitHub source archives/plugin-market builds below 16 MiB while the runtime package still ships common icons.
- Added `.gitattributes` export-ignore rules for `.github`, `tests`, `tools` and development requirements.
- README preview images now load from the `icons-full` branch; full-icon installation instructions point to that branch.

### Tests

- No runtime behavior changes; 181 tests and 10 visual signatures pass.

## 1.1.5 - 2026-10-24

### Changed

- Removed the separate lowest-buyout and lowest-start badges/forced rows. Only the lowest unit-price row is marked and preserved for non-artifact stacks.
- Artifact quality/level sections remain as-is and intentionally carry no "lowest" badge; every displayed per-level row is already the lowest for that quality and level.

### Tests

- Removed the obsolete buyout/start special-row coverage; 181 tests and 10 visual signatures pass.

## 1.1.4 - 2026-10-24

### Fixed

- The auction display limit now applies only when more than 30 active lots exist; normal auctions show every listing.
- When the display is reduced, the global lowest-buyout and lowest-start lots are always included even if they fall outside the head/tail or quality/level selection. Non-artifact rows get explicit badges; artifact sections omit the badge because every displayed per-level row is already the lowest.

### Tests

- Added lowest-buyout/lowest-start retention coverage; 183 tests and 10 visual signatures pass.

## 1.1.3 - 2026-10-24

### Changed

- Artifact auctions are now grouped by quality first, then by +0/+N upgrade level. Each quality section shows one cheapest lot per level, with the lot count and level count in the section header.
- Artifact rows are ordered by level inside each quality section; +0 uses the base item name, +1 and above use `＋N`.
- Updated the auction preview and Windows visual baseline.

### Tests

- Adjusted the artifact grouping, quality-section and ordering assertions; 181 tests and 10 visual signatures pass.

## 1.1.2 - 2026-10-24

### Changed

- High-volume single-quality/non-artifact auction lists now show the first 15 rows, an ellipsis row with the omitted count, and the last 15 rows. The lowest unit-price row is kept in the tail.
- Artifact auctions still preserve the cheapest lot per +0/+N level.

### Tests

- Updated the high-volume auction assertions; 181 tests and 10 visual signatures pass.

## 1.1.1 - 2026-10-24

### Fixed

- High-volume artifact auctions now keep the cheapest lot for every upgrade level (+0/+N) before applying the 30-row display cap. This preserves each level instead of taking an arbitrary price slice; the card notes the total lot count and the number of levels shown. Non-artifact stacking still keeps the lowest unit-price row.
- A 100-lot artifact sample renders as roughly 700×993 instead of a multi-thousand-pixel card.

### Tests

- Added artifact per-level cap coverage; 181 tests and 10 visual signatures pass.

## 1.1.0 - 2026-10-24

### Added

- API health tracking with request totals, failures, last status/path/latency, average latency and the last error. Repeated 5xx/network failures open a 30-second circuit breaker so commands fail fast instead of hammering the official API.
- `/sz diag` now shows API health, circuit state, last response, automatic-alert status/window, whitelist recipient count and the latest broadcast result.
- Windows visual-regression snapshots for 10 main cards (profile, auction, candidate, notice, diag, pass, emission, automatic alert, item and help). Baselines can be regenerated with `tools/build_visual_baselines.py`.
- High-volume auction results are capped at the first 30 active lots with a total-count note (the cheapest/lowest-unit row is kept), preventing multi-thousand-pixel cards and extremely long text output.

### Changed

- API failure logs now include the request path, status and latency; retries are still limited to two with backoff.

### Tests

- Added circuit-breaker, diagnostics and visual-signature coverage; 181 tests and 10 visual signatures pass.

## 1.0.42 - 2026-10-24

### Changed

- Player-card labels now state both scopes explicitly: `子弹死亡（含团竞）` and `大世界 PvP 死亡（估算）`; the combat summary uses `PvP 死亡`.
- A player with no clan now shows a dash for the clan, rank and clan-level fields instead of `无 / API 未返回`. The text profile uses the same dash-only clan section.

### Tests

- Updated the HQ/profile assertions for the new labels and no-clan display; 177 tests pass.

## 1.0.41 - 2026-10-24

### Changed

- Icon delivery now matches the repository layout: the release package contains only the 826 common icons, while users download the complete `item_icons/` folder directly from GitHub and place it under `data/plugin_data/astrbot_plugin_stalzone/`.
- The release workflow no longer publishes the 35 MiB icon-pack asset; it uploads only the under-16-MiB plugin zip and `SHA256SUMS`. `tools/build_package.py` can still build an icon pack locally with `--with-icon-pack` when needed.

### Tests

- Packaging and extension-icon lookup coverage remains at 177 passing tests.

## 1.0.40 - 2026-10-24

### Changed

- Split the release package: it now includes 826 common icons and stays under the plugin marketplace's 16 MiB limit. The full 2,600-icon set is published as the separate `stalzone_icons_full.zip` release asset.
- Added support for reading user-installed icons from the plugin data directory at `data/plugin_data/astrbot_plugin_stalzone/item_icons/`, after bundled icons and before the CDN cache.
- Added `tools/build_package.py`, which builds the size-checked plugin zip, the full icon pack and SHA256SUMS. The release workflow now uploads all three assets.

### Tests

- Added an extension-icon-directory lookup regression; 177 tests pass.

## 1.0.39 - 2026-10-24

### Added

- Added the `hide_creator_watermark` switch (default off). When enabled, every generated image omits the bottom-right `Created By @Sakura_Akira` signature. The help-image cache key includes the setting, so toggling it does not reuse an image with the wrong watermark state.

### Tests

- Added watermark toggle, cache-key and signature-suppression coverage; 176 tests pass.

## 1.0.38 - 2026-10-24

### Changed

- An empty group allow-list now does nothing: no automatic sends and no emission API polling. The previous single-target fallback (configured target or latest group) has been removed; `emission_notify_target` is now only an optional platform-prefix seed for numeric allow-list entries.
- Sending now treats `send_message()` returning `False` as a delivery failure. Failures log the target with a hint to check the group number and bot membership; other groups continue and failed groups are retried while the storm is active.

### Tests

- Added empty-allow-list no-send/no-poll and false-return failure coverage; 173 tests pass.

## 1.0.37 - 2026-10-24

### Changed

- A non-empty group allow-list is now the recipient list: the alert is rendered once and sent to every allow-listed QQ group, with the deny-list taking priority. An empty allow-list keeps the previous single-target fallback.
- Delivery is tracked per group in `emission_auto_state.json`. If one group fails, the next check retries only that group and does not duplicate alerts in groups that already succeeded.

### Tests

- Added broadcast, render-once, per-group retry and fallback coverage; 171 tests pass.

## 1.0.36 - 2026-10-24

### Added

- Automatic emission alerts now accept only QQ group chats. Private sessions are never remembered or used as proactive targets.
- Added `emission_group_whitelist` and `emission_group_blacklist` list settings. Both support adding multiple group numbers in the WebUI; an empty allow-list permits every QQ group, and the deny-list always takes priority.

### Tests

- Added regression coverage for private-target rejection, allow/deny filtering and deny-list precedence; 169 tests pass.

## 1.0.35 - 2026-10-24

### Changed

- Moved the radiation trefoil watermark from the right edge to the card centre, enlarged it moderately and faded it behind the content on both emission cards.
- The automatic alert now uses the official `currentStart` as the displayed storm start, even when detection happens a minute later, and its elapsed line no longer says "检测时".
- Added the post-storm artifact notice above the "请尽快上线" prompt and a small spawn-location tip at the bottom of the automatic alert.
- Added a subtle, card-matched "更多功能：sz help 获取菜单" line in the bottom-left corner of every generated card except the help menu.

### Tests

- Added an actual-start-time regression; 166 tests pass.

## 1.0.34 - 2026-10-24

### Fixed

- Proactive alerts now use AstrBot's documented `MessageChain().file_image(...)` builder instead of passing raw components to the chain constructor. The temporary alert image is still removed after sending, and text fallback remains.

## 1.0.33 - 2026-10-24

### Added

- Automatic default-region emission alerts, enabled by default. The plugin probes once on startup, then polls the official emission endpoint at most once a minute only during the 2–4 hour window after the previous emission. Outside that window it does not poll every minute.
- A dedicated "风暴已开始" alert card: same doomsday emission style as `/sz 风暴`, but focused on the start time and immediate action instead of elapsed time.
- `emission_auto_notify` and `emission_notify_target` configuration keys. If no target is configured, the latest `/sz` session is remembered automatically.
- Persistent `emission_auto_state.json`: previous end time, active state, last alerted start and target survive plugin reloads and bot restarts; the same storm is never alerted twice.

### Fixed

- Consolidated the duplicated `terminate()` hook so shared HTTP cleanup runs and the background reminder task stops cleanly on unload.
- The automatic reminder handles API/window boundaries, a missing target and image-rendering failures without stopping the task.

### Tests

- Added alert view/renderer tests and window, deduplication, startup-probe and restart-persistence tests; 165 tests pass.

## 1.0.32 - 2026-10-23

### Fixed

- Auction queries now check the local item catalog first. A fabricated or unknown item gets the item-not-found card instead of an auction “unsupported” message.
- Only catalog items whose auction endpoints still return 400/404 produce the “暂不支持拍卖查询” auction card.

### Tests

- Added the missing-auction-item regression; 154 tests pass.

## 1.0.31 - 2026-10-23

### Changed

- Merged the separate PvP-details panel into the official statistics table, removing the duplicated section.
- Added PvP summary rows to that single table: total kills, battlefield kills/deaths, open-world kills, total/PvP deaths, anomaly deaths, total/PvP K/D, duel wins, win rate and battlefield record.
- Renamed the battlefield stats from “争锋/竞技场” to “团竞” throughout the player card.

## 1.0.30 - 2026-10-23

### Changed

- Removed the outer achievement container; each achievement is now a separate rounded 44px row with 10px spacing and 16px text, using the neutral dark panel palette.

## 1.0.29 - 2026-10-23

### Changed

- Unified the achievement list and PvP-detail panel with the dark slate palette used by the combat/stat panels; removed the brown/gold borders and gold achievement dots.

## 1.0.28 - 2026-10-23

### Changed

- Moved showcase achievements from the right column into the empty lower-left rail, with a larger framed list and gold accents.
- Achievement height is included in the card layout calculation so the source block cannot overlap; right-side statistics regain the freed space.

## 1.0.27 - 2026-10-23

### Changed

- Updated Open World PvP scoring to the current STALZONEHQ formula: subtract `kills-bf` from `kil`, subtract `deaths-bf` from the bullet/melee/explosion/bleeding deaths, and floor the result.
- Added full PvP breakdown to the player card/text: total kills/deaths, battlefield kills/deaths, anomaly deaths, total and PvP K/D, duel wins (personal/equal), win rate, and battlefield win/loss record.
- Restored the `kil` spelling in the official-stat label; only the PvP/duel fields use the new labels.

### Tests

- Added the user-provided HQ example (score 3,286) and field checks; 153 tests pass.

## 1.0.26 - 2026-10-23

### Fixed

- Reverted auction item IDs to the official catalog casing; no lowercase rewriting.
- Live API verification showed `rz6ZNaDw` (and its lowercase form) is rejected by the auction endpoints with `Invalid item id`, while a marketable item such as `gdj6` returns lots and history. The plugin now labels such items as “暂不支持拍卖查询”, not as “没有成交记录” or a generic parameter error.
- The unsupported state is carried into both the direct auction card and candidate replay; no misleading empty-history text is shown.

### Tests

- Updated mixed-case ID and unsupported-auction regressions; 152 tests pass.

## 1.0.25 - 2026-10-23

### Fixed

- Auction requests now normalize catalog item IDs to lowercase before calling the official auction endpoints. Mixed-case catalog IDs such as `rz6ZNaDw` (also searched as `rz6znadw`) are accepted by the market API instead of returning a false “参数无效”.
- Added a regression that verifies mixed-case inputs are sent to the auction API in lowercase.

### Tests

- 152 tests pass.

## 1.0.24 - 2026-10-23

### Fixed

- Auction queries for catalog items that are not marketable (for example the mixed-case `rz6ZNaDw` device, queried as `rz6znadw`) no longer surface the raw “参数无效” API error. When both official auction endpoints return 400/404, the plugin now renders an empty auction card explaining that the item may not be tradable.
- Candidate replay for such items now keeps the auction image rendering path instead of falling back to plain text.
- Unavailable auction results are not cached, so a later retry can still succeed if the API state changes.

### Tests

- Added direct and candidate-replay regressions for a non-marketable item; 151 tests pass.

## 1.0.23 - 2026-10-23

### Changed

- Removed the player online/offline inference entirely; the official API does not expose a reliable presence field, so the card no longer guesses from `lastLogin`.
- The region badge is now a single centered pill under the player name.

## 1.0.22 - 2026-10-23

### Fixed

- Removed the old 14-row statistics cap so all readable official stats are shown; “另有 3 项统计未展示” no longer appears.
- Fixed the `击杀（kil）` label to `击杀（kill）`.
- The card height and two-column split adapt to the full stats list.

## 1.0.21 - 2026-10-23

### Fixed

- Removed the redundant `UTC+8` suffix from the player-card “最后登录” value, preventing the enlarged label and timestamp from colliding.

## 1.0.20 - 2026-10-23

### Fixed

- Enlarged and brightened the gray labels for player metadata, combat metrics and official statistics, not just the white values. Adjusted the metadata column width so “最后登录” no longer overlaps its value.

## 1.0.19 - 2026-10-23

### Changed

- Enlarged player-card metadata labels/values (clan, rank, level, last login), combat metrics (kills/assists/deaths/KD) and official-stat labels/values for readability.
- Increased stat row spacing to match the larger type.

## 1.0.18 - 2026-10-23

### Changed

- Removed the redundant “估算值” caption under the player PvP score; the larger `PvP SCORE` label already identifies it.

## 1.0.17 - 2026-10-23

### Changed

- Moved the player-card faction emblem up slightly.
- Enlarged the `PvP SCORE` label from 13px to 18px, brightened it, and adjusted the panel height so the score and “估算值” do not collide.

## 1.0.16 - 2026-10-23

### Fixed

- Item and balance not-found cards now show `全服` instead of the configured region, matching their global catalogs; the N2 header uses a CJK-capable font so `全服` does not render as boxes.

## 1.0.15 - 2026-10-23

### Changed

- Replaced the not-found card with the selected N2 banner layout: a large query headline, dark 404 watermark, compact metadata, suggestion block and signature.
- Query names now shrink and wrap within a safe width; long names/notes expand the card height instead of crossing the frame or the watermark.
- Kept the card fully dark and consistent with the player/diagnostic cards.

### Tests

- Existing not-found rendering regressions pass; 151 tests total.

## 1.0.14 - 2026-10-23

### Fixed

- `玩家 <名字> NEA` and `战队 <名字> NEA` now consume the trailing region token; `NEA` was missing from the player whitelist, and the shared parser now treats region tokens case-insensitively. Names containing internal spaces are preserved; only one trailing region token is consumed.
- Help text, image help and README now list `NEA` for player/clan region selection and clarify the trailing-token rule.
- Rebuilt the not-found card with a wrapped query block and dynamic height, so long names, notes and metadata stay inside the frame. The card also links users to `/sz diag` or `/sz 状态`.

### Tests

- Added NEA player/clan region regressions; 151 tests pass.

## 1.0.13 - 2026-10-23

### Changed

- Renamed the season-pass note heading from “等级口径” to the clearer “预测说明”.

## 1.0.12 - 2026-10-23

### Changed

- The level-gain label (`+168 级` / `+158 级` / `+… 级`) now sits at the lower-right of its forecast level, in smaller, lighter type instead of a chip at the far edge of the card.
- The prediction-methodology note now sits in a centered panel in the empty right side of the hero, with larger body text; the “预测结果” heading is larger and no longer crowds the overload label.
- The current and forecast levels share one baseline; labels sit directly above their own `Lv` values, and both overload rows use the same 34/40 type scale.

## 1.0.11 - 2026-10-23

### Fixed

- Pass current/forecast levels now share one baseline; labels sit directly above their own `Lv` values instead of both being rendered above the forecast.
- Fixed the overload card's second row showing the overloaded prediction instead of the non-overloaded prediction.
- Reduced the forecast number from 82px to 40px (current 34px) and tightened the hero height, so the result stays prominent without leaving large gaps against the surrounding text. Both overload and non-overload rows use the same 34/40 sizes.

## 1.0.10 - 2026-10-23

### Changed

- Season-pass results now open with the forecast as a dedicated hero card: current level → predicted level, with the level gain in green and a colored delta chip.
- When no overload is used, no “不使用超载” wording appears anywhere. When overload is used, both overloading and non-overloading forecasts are shown.
- The explanatory note now sits directly under the forecast: the prediction comes only from daily/weekly task XP and excludes seasonal/periodic events, main quests and side quests.
- Supporting daily, weekly and season totals were moved below the result in a two-column layout.

### Tests

- Added a season-pass image regression; 150 tests pass.

## 1.0.9 - 2026-10-23

### Fixed

- Diagnostic health chips now use equal-width cells, so long font names or OS details cannot push the row past the card edge.
- Diagnostic footer text reserves space for the signature, preventing overlap on narrow labels.
- Profile achievement chips now contribute their wrapped row count to the card height, avoiding collisions with the footer for long achievement IDs.
- Diagnostics always report UTC+8 instead of the host process timezone.

## 1.0.8 - 2026-10-23

### Added

- `/sz 状态` is listed alongside `/sz diag` in text and image help; the alias resolves to the same command.
- Diagnostics now render as a full dashboard image: system/runtime, API and safety status, data assets, cache/queues, storage/render status, health checks and a conclusion panel. Text mode carries the same detailed sections as fallback.
- Diagnostics include Python implementation, OS/arch, uptime, PID, timezone, API base, retry/timeout/concurrency, Lunar/SC CORE flags, alias/balance/icon counts, cache hit rate, SC keys, cooldown scopes, help/icon/temp cache sizes, font and Pillow versions. Secrets and player data are excluded.

### Tests

- Added the `/sz 状态` parser case and a diagnostic image regression; 149 tests pass.

## 1.0.7 - 2026-10-23

### Fixed

- Section accent bars (简介, 战斗概览, 官方统计, 展示成就) now use the actual font glyph bounding box instead of a fixed vertical offset, so the gold bar aligns with each heading.

## 1.0.6 - 2026-10-23

### Changed

- Removed the gold rule from the identity rail entirely.
- Tightened the faction emblem, faction label, player name and presence chips into one upper cluster after measuring the real emblem's transparent bounds.
- Removed the duplicate PvP score block from the left rail; only the right combat summary remains.
- Replaced the right PvP block's gold fill and border with a dark neutral panel, keeping the score text as the only highlight.

## 1.0.5 - 2026-10-23

### Fixed

- Moved the faction emblem down inside the identity rail and replaced the full-height left gold stripe with a gold rule along the top edge of the rail.
- Increased the gap between the player name and the region/presence chips.
- Presence chips now switch between a green treatment for online and a gray treatment for offline; unknown remains neutral.
- Long player names automatically shrink down to 22px and only then ellipsize, preventing overflow outside the identity rail.

### Tests

- Added a long-name render regression and presence color/layout coverage; 148 tests pass.

## 1.0.4 - 2026-10-23

### Added

- Selected the tactical-dossier player card: faction emblem and identity rail on the left, bio, PvP summary, official stats and achievements on the right.
- The player name now has a dedicated region and presence row directly underneath. Presence shows 在线/离线; the official profile schema has no online flag, so the plugin uses an optional `online` field when present, explicit `status`, or infers from `lastLogin` with a 3-minute window.
- The card notes when presence was inferred from the last login, and text mode includes the same explanation.

### Changed

- Cleaned up the dossier rules and alignment: the left accent stops with the identity block, stats no longer use misaligned row rules, and the bio section has its own heading.
- The last-login value now keeps its UTC+8 label instead of being truncated.

### Tests

- Added presence-inference tests at the 3-minute boundary; 147 tests pass.

## 1.0.3 - 2026-10-23

### Fixed

- The not-found card no longer wraps the enlarged query in normal-sized brackets, which could collide with the query text.
- “未查到关于” and “的…信息” now use the same text color; only the query remains highlighted.
- All-uppercase query names are displayed in lowercase on the not-found card, while mixed-case user input is preserved. Successful queries continue to use the name returned by the API.
- Clan tag misses now show the lowercase tag instead of forcing uppercase.

### Tests

- Added casing coverage for not-found queries; 146 tests pass.

## 1.0.2 - 2026-10-23

### Added

- Bundled 2,600 item icons at 160×160, covering nearly the full 2,615-item catalog; candidates and item cards no longer depend on the CDN for common queries.
- Added a prominent player-name and region strip at the top of the profile body, with a larger name and a dedicated region badge.
- Added a query-specific “not found” card for player, item, auction, clan and balance queries. The card repeats the queried name/ID and explains how to fix the query.

### Changed

- Empty auction cards now read “未查到关于「物品」的成交记录” instead of a generic “没有找到…成交记录”.
- Missing icon slots show “暂无图标” instead of a bare question mark. Fifteen catalog IDs still return 404 from the official icon CDN and fall back to this placeholder.

### Tests

- Added coverage for missing-item/missing-player notice cards, the notice-card renderer, plugin routing and the offline icon library; 145 tests pass.

## 1.0.1 - 2026-10-23

### Fixed

- `7.62` ammunition/attachment candidates could show only question marks when their icons were not bundled and the CDN was slow or unavailable.
- Cached icon files are now validated by image signature; corrupt/HTML cache entries are discarded and refetched instead of rendering as `?`.
- Added 441 offline ammunition and attachment icons (1,031 bundled icons total), so common ammo/attachment candidate queries render without network access.

### Tests

- Added a regression test for `7.62` candidate icons and image-signature validation; 140 tests pass.

## 1.0.0 - 2026-10-23

First stable release. Public commands, configuration keys and data source labels are frozen for the 1.x series.

### Added

- Auction in-sale and sold-history cards with quality grouping, stacked items, unit prices and date pagination.
- Emission count-up card with region parameter and `fb` alias.
- Player profile cards with faction emblem, PDA formatting, PvP estimate and optional Lunar enrichment.
- Clan search/list, item encyclopedia with 2,615 bilingual entries, balance history and season-pass calculator.
- Two-column candidate cards with runtime item aliases (`item_aliases.json`).
- `/sz diag` diagnostics without credentials or player data.
- Short TTL cache for auction (20s) and emission (10s), bounded API concurrency and retry/backoff for 429/5xx/timeouts.
- GitHub Actions CI on Windows/Linux and Python 3.10/3.12, with coverage gate.
- English README, maintenance guide, issue/PR templates, security policy and MIT license.

### Changed

- Item Chinese names are explicitly sourced from the community-maintained `zh.lang` (unofficial; the game has no official Chinese localization).
- Help descriptions only describe what a command does, not how the card looks.
- Candidate lists show at most the 20 closest matches to keep responses fast.
- HTTP connections are reused and image rendering/base64 work runs outside the event loop.

### Fixed

- Auction signature could be clipped below the canvas on cards with no recent trades.
- All image cards now clamp the signature inside the canvas.
- Region override for player profiles is applied to the request, card, Lunar and HQ links.
- Cache and pending-choice storage are bounded; old help/icon/temp files are pruned.

### Notes

- Public API data is real-time and may change; Lunar and SC CORE data are third-party and are labeled in output.
- UserAuth endpoints (character list, friends, clan members) are intentionally not implemented.
- `zh.lang` is community-maintained and may lag behind new items; English fallback and manual overrides are supported.
