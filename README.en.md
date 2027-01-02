<div align="center">

# STALZONE Data Query

**STALZONE data queries inside your QQ group.**

Auction · Emissions · Players · Clans · Items · Candidates · Season Pass

![AstrBot](https://img.shields.io/badge/AstrBot-plugin-5865F2?style=flat-square)
![Version](https://img.shields.io/badge/version-1.31.1-22c55e?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)
![Platform](https://img.shields.io/badge/platform-QQ%20%2F%20OneBot-F97316?style=flat-square)
![API](https://img.shields.io/badge/data-Official%20STALZONE%20API-0EA5E9?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-3B82F6?style=flat-square)

[中文 README](README.md) · [Repository](https://github.com/sakura426649/astrbot_plugin_stalzone)

<img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/help.png" alt="STALZONE help menu" width="92%">

</div>

An AstrBot plugin for public STALZONE data. Send one `/sz` command and get a formatted image card for auction listings, time since the last emission, player profiles, clans, items or candidates.

Real-time data comes from the official API. Credentials stay in AstrBot configuration and are never committed, logged or sent to the chat.

## Features

| Module | Capability |
| --- | --- |
| Auction | Active lots and sold history, quality groups, stackable lots summarized per quantity with the lowest buyout and any cheaper auction offer; long non-stackable lists keep the first and last 15 rows |
| Emission | Time since the last emission, current status and region selection |
| Auto emission alert | OneBot only; polls once a minute in the 2–4h window plus a slow three-minute probe outside it, sends one alert to every allow-listed group (deny-list wins), and also supports one-shot per-user storm subscriptions |
| Blizzard alert | `/sz 暴风雪` / `blizzard` is a manual alert command (not a status query): a bare call only returns a confirmation prompt; `/sz 暴风雪确认`, `/sz 暴风雪提醒`, `/sz 暴风雪 提醒/确认/发送` trigger directly; the bot @-mentions everyone only when its own account is a group owner/admin, otherwise it sends plain text; 120-second per-group cooldown. The official API currently has only `/emission` (radiation storm) and no blizzard endpoint, so detection is manual. **Temporary feature; may change or be removed later** |
| Platform support | Queries and image replies work on OneBot (`aiocqhttp`) and QQ Official Bot (`qq_official` / `qq_official_webhook`); automatic storm alerts are OneBot-only |
| Player | Tactical dossier, faction emblem, clan, PvP estimate and full stats; the region badge is centered and no online inference is made |
| Clan | Search by name, parenthesized tag, tag field or UUID; tags of any length, case-insensitive; clan list |
| Item | 2,684 entries (2,415 from the official EXBO database plus 269 legacy supplements), 2,316 detail records (1,645 with official stats), 840 bundled common icons plus an optional 2,670-icon extension pack; `/sz 图标` returns just the icon image |
| Artifact appraisal | `/sz 估价` estimates artifact prices from recent sales and active buyouts: if the official 200-row history has fewer than 10 matching quality/level samples, it merges the first page of the quality-specific SC CORE archive; min/max/median, P25/P75, current lowest active buyout, `+0`–`+15` level breakdown, quality split and a fair-buy line; artifacts only |
| Price watch | `/sz 关注` alerts on artifact buyouts/auctions; quality and level are minimum bounds (e.g. `粉 +0` matches pink/red/gold lots at +0 or higher) and alerts show the actual matched level/quality; a buyout hit alerts then cancels the task, an auction hit only alerts; absolute/relative thresholds and price caps; own entries pinned in the session list. The official API only exposes listings 10 minutes after creation, so alerts trail the in-game market by at least 10 minutes plus up to one polling interval |
| Candidates | Two-column cards with index, quality-colored name, ID/category and icon; top 20 only; alias/rename ambiguity continues through the same candidate flow |
| Name management | Alias add/list/remove and display-name rename; bot admins, QQ group owners and group admins may modify them; aliases are additive, old names are preserved as aliases, collisions are checked globally |
| Balance | 172 official patch notes from 2023–2026 plus the full 2026-12-02 patch (armor, 10 mm ammo, weapons, artifacts, modules), extracted per item |
| Season roadmap | `/sz 千里眼` / `roadmap` / `时间轴` sends a three-column season timeline (Dec/Jan/Feb) with color-coded event types, active/next markers, and the current date/season range; update `roadmap.json` for a new season |
| Effect guides | `/sz 效果` / `effect` sends Chinese guide cards for 12 effects: bleeding, poisoning, burning, suppression, radiation, thermo-infection, bioinfection, psy-emissions, frost, stopping power, intoxication and overload, including official formulas, threshold tables and penalties |
| Season Pass | Local XP/level prediction aligned to the Wednesday 12:00 reset; groups final levels by overload total (deducted up to 15/day), today’s task completion, and dynamic current-week ranges. Reward chains show `15 tier (3 levels) + 45 tier (5 levels)`; claimed tiers are greyed out with a checkmark and are not added again |
| Not found | A query-specific card repeats the name/ID and region, with a short correction hint |

### Platform support

- **OneBot (`aiocqhttp`)**: all features, including automatic storm alerts.
- **QQ Official Bot WebSocket (`qq_official`)** / **Webhook (`qq_official_webhook`)**: queries and image replies work; official group IDs are `GROUP-...` openids, not numeric group numbers.
- Official bots are primarily passive-reply based (about 5 minutes / 5 replies per group message), and proactive delivery depends on platform permissions and cached session state. Automatic storm alerts therefore accept OneBot numeric groups only; official groups are skipped and do not trigger polling.

## Season roadmap (clairvoyance)

`/sz 千里眼` (also `roadmap`, `时间轴`, `clairvoyance`) renders a three-column season timeline. Events are color-coded (festival/limited, season-pass boost, anomalous surge, ranked/meltdown, story), and the card automatically marks `进行中` / `下一场` while dimming past events. Event boundaries are **12:00 UTC+8**: a range such as 1st–3rd starts at 12:00 on the 1st and ends at 12:00 on the 3rd; same-day events last 24 hours from noon that day. The data lives in `roadmap.json`; a new season only needs a data refresh. Field reference: [`docs/maintenance.md`](docs/maintenance.md).

Source: the official winter season roadmap on Steam; Chinese names follow community usage.

## Negative effect guides

`/sz 效果` (also `effect`, `effects`, `debuff`, `负面效果`, `状态效果`) sends a Chinese guide card for the official negative effects: 流血 (`bleeding`), 中毒 (`poisoning`), 燃烧 (`burning`), 压制 (`suppression`), 辐射 (`radiation`), 高温感染 (`thermo-infection`), 生物感染 (`bioinfection`), 精神辐射 (`psy-emissions`), 霜冻 (`frost`), 停止效果 (`stopping power`), 醉酒 (`intoxication`) and 超重 (`overload`). Each card covers formulas, accumulation/decay rules, threshold tables, penalties and examples. Content lives in `effects.json`; missing arguments return the unified usage card, which dynamically lists every recorded queryable effect; unknown names list the supported effects.

The suppression card notes that it only accumulates on near-miss bullets/explosions; direct hits trigger stopping power, which is reduced by armor/artifact Stability (stopping protection), not suppression.

Sources: official Steam announcements — [bleeding](https://store.steampowered.com/news/app/1818450/view/759584383806996543?l=schinese), [poisoning / burning / suppression](https://store.steampowered.com/news/app/1818450/view/708910525152494678?l=schinese), [character characteristics / infections / intoxication / overload](https://store.steampowered.com/news/app/1818450/view/511859650391442574?l=schinese); stopping power: [official Reddit article](https://www.reddit.com/r/stalzone/wiki/2026/articles/stopping-power/).

## Quick start

1. Install the plugin in AstrBot:
   - **GitHub users** download [`astrbot_plugin_stalzone_full.zip`](https://github.com/sakura426649/astrbot_plugin_stalzone/releases/latest/download/astrbot_plugin_stalzone_full.zip) (all 2,670 icons) and import it;
   - **Marketplace users** use the small `astrbot_plugin_stalzone.zip` (under 16 MiB, 840 common icons).
2. Get a `Client-Id` and `Client-Secret` from the [STALZONE API application page](https://eapi.stalzone.com/registration.html).
3. Configure the credentials and set `region` to your server (`eu`, `ru`, `na` or `sea`).
4. Reload/restart AstrBot and try:

```text
/sz help
/sz auction Atom
/sz emission ru
/sz player Sakura_Akira eu
```

> [!IMPORTANT]
> The official API is in beta. Keep credentials in the WebUI configuration only. Never paste a secret into an issue, screenshot or group chat.

## Commands

| Command | Purpose |
| --- | --- |
| `/sz auction <item> [quality] [affix] [date] [count] [region]` | Active lots and sold history; weapon modules accept fuzzy affix filters; region is the last token and defaults to the configured region |
| `/sz 拍卖历史 <item> [page] [quality] [region]` | No page: latest 200 official records; with page: third-party archive; optional quality filter; region is last | `/sz 拍卖历史 原子 红 eu`；`/sz 拍卖历史 KS-12 2 eu` |
| `/sz 军械库` / `/sz arsenal` | Arsenal buy-list image with daily limits and 10K reputation cost; background refresh can be set to every N hours, daily at an hour, or off | `/sz 军械库` |
| `/sz 千里眼` / `/sz roadmap` | Season roadmap timeline with active/next markers | `/sz 千里眼` |
| `/sz 效果` / `/sz effect <effect>` | Chinese negative-effect guide card (12 effects, Chinese/English names) | `/sz 效果 辐射`；`/sz effect poisoning` |
| `/sz emission [region]` | Time since the last emission and current status |
| `/sz 超时设置 <seconds>` | Change the API request timeout (5–60s) and save it to `api_timeout`; admin/group owner/manager only |
| `/sz 风暴订阅 [cancel/status]` | One-shot subscription to the next storm (group mention, private DM) |
| `/sz 暴风雪` / `/sz blizzard` | Returns a confirmation prompt; `/sz 暴风雪确认` or `/sz 暴风雪 提醒/确认/发送` sends the warning directly |
| `/sz player <name/UUID> [region]` | Public profile, clan, PvP estimate and optional Lunar data |
| `/sz item <name/ID> [quality] [category]` | Item stats, description, category and icon, including the name-index aliases |
| `/sz 图标 / 图像 / icon / 图例 <name/ID> [quality] [category]` | Same lookup and filters as the item command, but returns only the item icon image |
| `/sz candidate <number>` | Replay the previous query with a candidate; also continues a pending alias/rename action |
| `/sz alias <item/ID> <alias>` | Add a searchable alias (bot admin / group owner / group admin; additive only) |
| `/sz rename <item/ID> <new name>` | Change display name and keep the old name as an alias (bot admin / group owner / group admin) |
| `/sz aliases <item/ID>` | Show display name, English name, ID and aliases |
| `/sz removealias <item/ID> <alias>` | Remove a custom alias (bot admin / group owner / group admin) |
| `/sz balance <item>` | Official balance-change history |
| `/sz pass <level> <daily> [overload total] <days>` | Season-pass level prediction grouped by overload total (deducted up to 15/day), today completion, and weekly task ranges |
| `/sz clan <name/tag/UUID>` | Clan profile; parenthesized tags take priority and any tag length works |
| `/sz clans [page]` | Clan list |
| `/sz operations [map]` | Recent operation sessions |
| `/sz regions` | Official region list |
| `/sz 检查` / `/sz 物品库检查` / `/sz 物品库更新` | Check full icons, then supplement the index/icons from the official EXBO database; keeps existing Chinese and writes blank translation slots (admin) |
| `/sz 自动更新 [开启|关闭] [HH:MM]` | Show or change automatic update state and optional daily check time (UTC+8); default off | `/sz 自动更新 开启 04:30`; `/sz 自动更新 关闭` |
| `/sz diag` / `/sz 状态` | Runtime, API health/circuit breaker, auto-alert status, data, cache, storage and render status (no secrets) |
| `/sz help` | Image help menu |

The leading slash is optional, but a space is required after `sz`: `sz auction Atom` works, plain `sz` does not. All displayed times use UTC+8.

## Configuration

The WebUI groups settings under **API & region / Display & images / Query behavior / AI queries / Emission alerts / Artifact price watch / Maintenance & updates**.

| Key | Default | Description |
| --- | --- | --- |
| `client_id` | empty | STALZONE API application Client-Id |
| `client_secret` | empty | STALZONE API application Client-Secret |
| `region` | `ru` | `ru` / `eu` / `na` / `sea` / `nea` |
| `api_base` | production | `https://eapi.stalzone.com`; use `https://dapi.stalzone.com` for the demo environment |
| `api_timeout` | `10` | API request timeout in seconds (5–60). On a slow network where eapi often needs ~20s, set it to `30`; the first timeout is retried once with `2×timeout + 5s` (default 10s → 25s); can also be changed with `/sz 超时设置 30` |
| `render_mode` | `auto` | `auto`, `text` or `image` |
| `auction_display_mode` | `aggregate` | `aggregate` (quantities grouped, 30-row limits) or `full` (render every fetched active lot, no aggregation/truncation) |
| `auto_update` | `false` | Enable automatic updates; default off, toggle with `/sz 自动更新 开启/关闭`; updates automatically when a newer version exists |
| `auto_update_time` | empty | Optional daily check time `HH:MM` (UTC+8); empty checks once at startup then every 24 hours |
| `arsenal_refresh_mode` | `interval` | Arsenal refresh mode: `interval` every N hours / `daily` at fixed time / `off` |
| `arsenal_refresh_hours` | `3` | Arsenal interval dropdown: 1/2/3/4/6/8/12/24 hours; interval mode only |
| `arsenal_refresh_hour` | `12` | Arsenal daily refresh hour dropdown: 00:00–23:00 (UTC+8); daily mode only |
| `font_path` | empty | Optional CJK font path for Linux; auto-detects AstrBot `/usr/share/fonts/astrbot/NotoSansSC-VF.ttf`, Noto CJK, WenQuanYi and Microsoft YaHei. Variable fonts are pinned to Regular 400 |
| `font_scale` | `1.00` | Global text scale: `0.90` small / `1.00` standard / `1.10` large / `1.20` extra large; preview first in the Font preview page |
| `font_weight` | `600` | Font weight `300`–`700`, default 600 semi-bold; applies to variable fonts only; static fonts need the matching weight file |
| `card_background` | `default` | Shared card wallpaper; choose one of the 16 bundled official wallpapers (`01`–`16`) |
| `card_background_upload` | empty | Upload a custom background in the WebUI; only the newest upload is kept and replaces the previous file; jpg/png/webp; takes priority over presets |
| `card_background_custom` | empty | Legacy custom background path (hidden fallback for old configs); ignored when an uploaded background exists |
| `card_panel_opacity` | `0.9` | Shared card panel opacity from `0` (wallpaper most visible) to `1` (fully opaque) |
| `hide_creator_watermark` | `false` | Hide the bottom-right `Created By @Sakura_Akira` signature on every generated image; off by default |
| `lunar_enrich` | `true` | Add Lunar third-party K/D and battle score |
| `sc_core_fallback` | `true` | Use SC CORE for older auction history when official pagination fails |
| `command_cooldown` | `1.0` | Minimum seconds between queries in the same group; `0` disables |
| `emission_auto_notify` | `true` | Automatic emission alert; polls once a minute in the 2–4h window and every three minutes outside it |
| `emission_notify_target` | empty | Optional platform-prefix seed for numeric allow-list entries; never an extra recipient |
| `emission_group_whitelist` | empty | QQ group allow-list; add one group number per entry. Empty sends nothing; every listed group gets the alert |
| `emission_group_blacklist` | empty | QQ group deny-list; add one group number per entry. Takes priority over the allow-list |
| `price_watch_enabled` | `true` | Artifact price-watch switch; no polling when there are no subscriptions |
| `price_watch_interval` | `180` | Poll interval in seconds, default every three minutes, 60–600. The official API hides listings for 10 minutes; shorter intervals only gain a little detection time at a much higher request cost |
| `price_watch_per_user` | `3` | Maximum distinct artifact types per user; re-sending the same item updates it |
| `price_watch_user_total` | `12` | Maximum total subscriptions per user (quality/level variants each count), 1–100 |
| `price_watch_session_items` | `8` | Maximum distinct artifacts per session |
| `price_watch_batch` | `8` | Distinct artifacts polled per tick; extra items rotate fairly. On upgrade, old interval defaults 60/120/300 migrate once to 180, and old defaults 2/8/5/5 migrate to 3/12/8/8; later custom values are kept |
| `price_watch_group_restrict` | `false` | When on, only admins/group owners/managers can create watches in groups |
| `price_watch_auction_alerts` | `true` | Also alert on auction/start price hits; off means buyout-only monitoring |
| `price_watch_ttl_days` | `7` | Watch lifetime in days; expiry notifies once and removes it |

### Background crop preview

Open **Background crop preview** from the plugin page in the AstrBot WebUI. It shows six representative card ratios (tall, square, standard, help, watch/action, wide/storm); each tile can be panned by dragging and zoomed with the wheel, and the cropped result updates live. You can upload a new background from the page or use the current one. **Save crops** writes `background_crops.json` to the plugin data directory without modifying the source image; the renderer applies the nearest ratio on the next render.

### Font rendering preview

The **Font rendering preview** plugin page lets you switch text scale (90%/100%/110%/120%) and weight (300–700) with a live sample card before saving. Saving writes `font_scale` / `font_weight`, deletes cached help/usage cards rendered with the old settings, and takes effect on the next render. Changing the same options in the normal config page also clears the old text caches. The default weight is 600 semi-bold; upgrading from the old 400 default migrates once, and a later manual 400 is preserved. Weight applies to variable fonts (such as `NotoSansSC-VF.ttf`); static fonts need the matching weight file.

### Network and background tasks

- The official STALZONE client makes up to 3 attempts (2 retries). The per-request timeout defaults to 10s (connect timeout scales with it, 3.5s by default) and can be changed to 5–60s with `api_timeout` under WebUI → API & region. A timeout is not retried with the same short limit: the first timeout retries once with `2×timeout + 5s` (default 10s → 25s) before reporting a timeout, so a slow network that needs ~20s per response can still succeed on the second attempt. Network errors, 429 and 5xx use backoff retries with `Retry-After` capped at 30s. Circuit breakers are per endpoint (region + path): three consecutive failures open a 30-second circuit, later failures back off 60/120/240/300s, other endpoints stay unaffected, and one success resets the endpoint.
- Optional Lunar and SC CORE enrichment clients also retry up to 3 times and fall back without affecting the primary query.
- Emission polling, arsenal refresh and price-watch share one background API lock: at most one background request is in flight, and it yields to foreground commands before each call; interactive queries still have the remaining five permits. Background tasks wait at most 2s for the background lock and 5s for an API permit, skipping the round instead of queueing behind a slow call; periodic loops add 0–5s jitter and multi-group pushes pause 0.3s between targets.
- Price watch defaults to a three-minute interval, at most 8 distinct artifacts per tick, 3 types / 12 subscriptions per user and 8 types per session. The official API already delays new listings by about 10 minutes, so shorter polling is avoided to keep background load stable and low.

### Automatic emission alerts

The game usually does not start a new emission in the first 2 hours after one ends; the next one is random within 2–4 hours, but game updates can shift that cadence. The plugin uses a fast window plus a slow fallback:

- On startup it probes the official emission endpoint once to restore the previous end time. It polls once a minute between `previousEnd + 2h` and `previousEnd + 4h`, and every three minutes outside that window so a changed cadence is still detected.
- A new `currentStart` triggers one "emission started" image for each recipient group. The same storm is never alerted twice to the same group.
- While the storm is active the plugin keeps confirming its end once a minute; the saved end time is then refreshed and the next 2–4h window begins.
- State is stored in `emission_auto_state.json` under the plugin data directory, including the previous end, active flag, last alerted start, successfully notified groups and latest session, so a restart neither loses the window nor repeats an alert.
- Only QQ group chats are accepted: private sessions are never remembered and never receive automatic alerts.
- An empty allow-list sends no group image. Storm subscriptions are independent: if any user subscribed with `/sz 风暴订阅`, polling continues for those subscribers. There is no fallback to the latest group or `emission_notify_target`.
- A non-empty allow-list defines the recipients: every listed group receives the alert, excluding deny-listed groups. The image is rendered once and sent to each group; per-group delivery is tracked, so only failed groups are retried.
- The deny-list always wins. Both lists support adding more group numbers in the WebUI; groups outside the allow-list are not remembered.
- Numeric allow-list entries reuse the platform prefix from the configured seed or a remembered group. If the plugin has never seen a group command, run `/sz` once in a group or use a full group UMO entry.
- AstrBot cannot pre-check group membership. A wrong group number or a bot that is not in the group fails at send time and is logged with a hint to check the number/membership; other groups still receive the alert. Failed groups are retried while the storm is active, never redirected to another group.

The automatic card shares the doomsday emission style but leads with "风暴已开始" and the official start time (not the detection time). It also shows the 30-minute artifact window and where artifacts spawn. If image rendering is unavailable it falls back to text.

## Data notes

- Item IDs, English/Russian names, quality colors, categories and icons come from the **official [EXBO item database](https://github.com/EXBO-Studio/stalzone-database)**, which updates with game releases. Item stats/descriptions are supplemented from the STALZONE Wiki.
- Item Chinese names come from the **community-maintained `zh.lang`** file, not an official localization. The game has no official Chinese support; translations may lag behind new items. They are maintained in `translations/zh_items.json` for source releases; players can override any name locally in `item_name_overrides.json`.
- Balance history comes from official Steam announcements and the official item-database stat diff.
- Lunar and SC CORE are third-party sources and are labeled in output.
- Local runtime data (`item_index.json`, `item_name_overrides.json`, `item_aliases.json`, price-watch/emission state, background crops/uploads, downloaded icons, `item_db_backups/` and `update_backups/`) lives in the plugin data directory and survives plugin updates. Files shipped in the package (`item_details.json`, `balance_history.json`, `translations/zh_items.json`, `arsenal_items.json`, `assets/`) are author-maintained and are replaced on update; do not edit them directly.
- PvP score is an estimate based on the public StalzoneHQ formula, not an official score.
- UserAuth-only endpoints (character list, friends, clan members) are intentionally not implemented.

See [docs/maintenance.md](docs/maintenance.md) for aliases, balance updates and new-item workflows.

## Arsenal buy list

`/sz 军械库` (also `arsenal`, `阿森纳`) sends a buy-list image for the current Arsenal. It uses 49 bundled item definitions and daily limits, English/Chinese names and local icons.

- Prices for auction-priced items are computed in the background from the latest 200 official sale records, limited to the last 3 days, with 10% outliers removed and a median taken.
- The refresh yields to foreground commands and follows the WebUI maintenance setting: every N hours, daily at a fixed UTC+8 hour, or off. A completed refresh swaps the whole in-memory snapshot and `arsenal_prices.json` at once, so half-updated prices are never shown.
- Fixed reference/recycle prices bypass the auction refresh; recycle entries are shown as a green `回收` label. Current fixed entries: Protoartifact 4,000; Strong Behemoth’s Eye 10,000 (reference); Detector Components 2,400; Antiseptic 750; Lymph 1,200 (recycle).
- Price priority: manual price → official weighted 3-day median → bundled reference price. Missing/insufficient official data is labeled `参考`; special items such as the military radio transmitter, jewelry and resource crates use a manually maintained `manual_price`.
- Daily limits, the item list and manual prices are a static snapshot; update them when the Arsenal rotation/limits change. Reset is shown as 12:00 UTC+8.

## AI function calling

The plugin registers seven LLM tools: `stalzone_auction`, `stalzone_auction_history`, `stalzone_item`, `stalzone_player`, `stalzone_emission`, `stalzone_balance` and `stalzone_pass`. When the configured model supports function calling, users can ask naturally ("show me the Atom auction market") and the model can fill the parameters and call the matching query. Results are sent as the same image cards as `/sz`; the tool sends the image directly instead of returning it to the model, avoiding a duplicated text answer. Enable function calling in the AstrBot provider first. Set `llm_tools_enabled` to `false` to disable all seven tools; AstrBot's `/tool ls` and `/tool off` commands also work.

### One-shot storm subscriptions

Any group member or private-chat user can send `/sz 风暴订阅` to subscribe to the next emission. On success the bot @-mentions the user in the group, or replies directly in private chat. When the storm starts, the plugin first sends the allow-list group image, then notifies subscribers in the session where they subscribed; multiple subscribers in the same group are combined into one message with all mentions, while private subscribers get a direct message. The notice includes the official start time and says the next storm requires a new subscription. Subscriptions are one-shot and are removed after a successful notice. Subscribing while a storm is already active waits for the next one. `/sz 风暴订阅 状态` shows the current subscription and `/sz 风暴订阅 取消` removes it. Records live in `emission_auto_state.json` and survive reloads/restarts; failed sends are retried while the storm is active. OneBot-compatible platforms only; official QQ bots cannot receive proactive mentions.

### Manual blizzard alert

The official STALZONE API currently exposes only `GET /{region}/emission` (radiation storm status) and has no blizzard/snowstorm endpoint, so `/sz 暴风雪` is a manual member-triggered warning rather than an automatic detector. To avoid confusion with a blizzard status query, a bare `/sz 暴风雪` does not send any alert or `@all`; it only replies with the confirmation prompt: `【暴风雪预警】这是手动提醒指令， 确认要向当前会话发送暴风雪提醒吗？请发送：/sz 暴风雪确认 （拥有群主/管理员时会 @全体成员；同群 120 秒冷却）`. Send `/sz 暴风雪确认`, `/sz 暴风雪提醒`, `/sz 暴风雪 提醒`, `/sz 暴风雪 确认` or `/sz 暴风雪 发送` to trigger directly; `触发` / `confirm` / `trigger` are also accepted. The bot checks its own group role through OneBot `get_group_member_info`: only a bot account that is the group owner or an admin sends a real `@all`; ordinary member roles, failed role lookups, private chats and other platforms fall back to the same plain text without a mention. A 120-second per-session cooldown prevents repeated alerts. The exact alert text is: `【暴风雪预警】 已触发暴风雪提醒：暴风雪可能临近或已经开始。（群成员手动触发，非官方自动检测，请以游戏内实际情况为准）`

**Temporary feature:** this is an interim feature because the official API has no blizzard endpoint; the command name, wording, cooldown and permission behavior may be adjusted, replaced or removed in a future release.

## Auction history paging

The official history endpoint returns at most **200 records per request**. The plugin no longer relies on the official `offset`: page 1 reads the latest 200 official records, and page 2+ reads older sales from SC CORE's `before` cursor. Sites such as StalcraftDB can scroll indefinitely because they use their own backend `/api/items/{id}/auction-history?page=N`, not the official offset.

- `/sz 拍卖历史 <item> [page] [quality]`: without a page, reads the latest 200 official records (quality is filtered on those); e.g. `/sz 拍卖历史 原子 红`.
- With a page, reads that page from SC CORE's third-party archive (1/2/3...), e.g. `/sz 拍卖历史 KS-12 2`.
- Without a page, quality filters the latest 200 official records; with a page, SC CORE's `qlt` parameter filters the archive pages.
- The card shows the page, page size and total, plus a `翻页：/sz 拍卖历史 <item> <page>` hint; keep increasing the page until the API returns an empty page.
- With a page, the plugin starts from SC CORE's own page 1 and walks its `before` cursor to the target page (labeled third-party, capped at 20 pages/4,000 records). It no longer relies on the official offset.
- Normal `/sz auction` still shows only recent sales to avoid pulling the entire history on every query. Date-filtered queries scan pages internally with a 4,000-record safety cap.
- Only official sale history is read; no complete history is uploaded to a third party.

## Artifact appraisal

`/sz 估价 <artifact> <quality> [+level]` estimates artifact prices from official sale history and active lots. Quality is required; omitting it is rejected. Only artifacts are supported for now; weapons, armor and materials are out of scope.

- Without a level it shows a `+0` to `+15` overview; `+15` (or `15`) narrows to that level.
- Quality accepts `白/绿/蓝/粉/红/金`; omitting it mixes all qualities and the card says so.
- Official history is capped at 200 rows. Only when that official quality/level sample has fewer than 10 rows does the plugin read the first page of the SC CORE quality-specific archive (the same source as `/sz 拍卖历史 <artifact> <quality> 1`) and merge it after deduplicating by sale time + price + amount. When the official sample is already sufficient, no third-party request is made. If the archive has no extra rows, it uses the official 200 only and the card states the source.
- Stats use the last 7 days of sales; if fewer than 5 samples exist it falls back to 30 days and marks the sample as small.
- The card shows median, min, max, P25/P75, current lowest active buyout, active count, a fair-buy line and a bargain line.
- The range bar marks min/max, median and the current buyout; a buyout below median is highlighted green.
- The level table lists sale count, min/median/max and the lowest active buyout per level; a selected level also gets a quality breakdown.
- Data comes from official `/history`, `/lots` and the SC CORE archive when available; buyouts can be sniped, so the estimate is advisory only.

## Artifact price watch

`/sz 关注 <artifact> <quality> +level <price|-N%> [cap]` watches artifact prices. Quality and level are **minimum bounds**, not exact values: for example `粉 +0` matches rare-or-better (pink/red/gold) lots at +0 or higher, and alerts show the actual matched level and quality (e.g. `+12｜传奇` when a +12 legendary lot triggers a `粉 +0` watch).

- **Official delay**: the auction API only exposes listings 10 minutes after they are created, while the game shows them earlier. Alerts therefore trail the in-game market by at least 10 minutes, plus up to one polling interval (three minutes by default); this is an official anti-flipping limit, not a missed check.
- `8000`: alert when the buyout unit price is at most 8,000;
- price abbreviations are accepted case-insensitively: `3K` = 3,000, `3M` / `3kk` = 3,000,000, plus `3,000,000`, `3 000 000` and `3.5M`;
- `-20%`: alert when it is 20% below the 3-day median for the matched lot's actual level and quality;
- `-20% 12000`: relative threshold with an absolute cap;
- level and quality are required;
- each user has at most 3 artifact types and 12 total subscriptions (quality/level variants each count; configurable), and each session at most 8 distinct artifacts; re-sending the same item updates the rule;
- a watch captures the default region when it is created; changing the default later does not migrate existing watches, and the list shows each watch's actual region;
- users watching the same artifact share one API fetch per cycle, while thresholds, quality/level and dedupe state stay per user;
- the scheduler runs every three minutes and polls at most 8 distinct artifacts, rotating fairly if there are more; because the official API is already 10 minutes behind, polling is deliberately not shortened;
- a buyout hit sends an alert and then cancels that subscription; if it was sniped, re-follow manually;
- an auction hit only sends an alert and keeps the subscription; the same lot is never alerted twice, but a different low auction lot will alert again;
- `/sz 关注列表 [page]` shows everyone in the current session with your own entries pinned, up to eight subscriptions per page (e.g. `/sz 关注列表 2`); normal users can only cancel their own, admins can cancel anyone in the session.

## Item database check/update

`/sz 检查`, `/sz 物品库检查` and `/sz 物品库更新` are the same admin command. It first checks `item_icons/` coverage against `item_index.json`; below 90% (or more than 24 icons missing) it downloads the project's latest full package and extracts only its complete icon set into the plugin data directory. When the official commit changes, it downloads the EXBO `stalzone-database` snapshot and supplements item IDs, English/Russian names, colors, categories and icons; an unchanged commit only refreshes blank translation slots.

- Existing Chinese names and `source: supplemental` entries are preserved. `/sz 检查` now writes the runtime index under the plugin data directory (`data/plugin_data/astrbot_plugin_stalzone/item_index.json`); the bundled `item_index.json` is only the initial seed. Later plugin updates no longer overwrite checked-in new items. At startup a newer bundled index date can refresh the runtime index, and older runtime data remains recoverable from `item_db_backups/`.
- Every item, including existing Chinese names, is exported to `data/plugin_data/astrbot_plugin_stalzone/item_name_overrides.json`; Chinese names are pre-filled and new untranslated items are blank.
- The file is JSONC with a trailing `// en: official English name | key: localization key` comment per entry; English-only items such as AK-308 can stay blank.
- Any existing Chinese name can be edited directly, even if it was already translated.
- Fill `{item_id: "Chinese name"}` in that file and reload the plugin; `//` comments are ignored by the loader.
- Backups are written to `data/plugin_data/astrbot_plugin_stalzone/item_db_backups/`; only the latest two are kept.
- The project full package intentionally omits a small number of official/history icons (currently 15); the check reports `当前物品库图标：完整` and names those gaps instead of treating them as missing.
- The command only updates the local installation/data directory. It never asks for or uses GitHub write access, and never pushes a repository; repository synchronization is a maintainer git/CI step.
- The official database has no Chinese; this command also does not update `item_details.json` stats/descriptions.

### Manual localization for players

No source checkout or `tools/` needed:

1. An admin sends `/sz 物品库更新` (or `/sz 物品库检查`) and waits for completion.
2. Open `data/plugin_data/astrbot_plugin_stalzone/item_name_overrides.json`.
3. It is a complete JSONC table: existing Chinese names are pre-filled and new untranslated entries are blank. Every line ends with `// en: English name | key: official key`.
4. Edit any `"item_id": "Chinese name"` value and save as UTF-8; English-only items such as AK-308 can stay blank.
5. Reload the STALZONE plugin in the AstrBot WebUI (or restart the bot); changes apply immediately.
6. Later update runs preserve your values and explicit blanks.

`item_name_overrides.json` is JSONC: the `//` comments are for humans and are ignored by the loader. Strict JSON validators may complain about the comments; that is expected. See [`docs/official-item-database.md`](docs/official-item-database.md) for the maintainer workflow and verification commands.

## Development

```bash
python -m unittest discover -s tests -v
coverage run --source=. --omit="tests/*" -m unittest discover -s tests
coverage report
```

Tests use AstrBot stubs and mock HTTP, so no real credentials are needed. Windows also runs 22 visual-signature checks for the main cards; Linux skips them. CI runs on Windows/Linux and Python 3.10/3.12.

The default branch is `master`; pull requests target `master`.

## License

MIT for the plugin code. Game assets, icons, wallpapers and third-party data remain the property of their respective owners. See [LICENSE](LICENSE).
