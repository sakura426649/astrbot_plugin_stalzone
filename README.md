<div align="center">

# STALZONE 数据查询

**把 STALZONE 的实时数据查询搬进 QQ 群。**

拍卖 · 风暴 · 玩家 · 战队 · 物品 · 候选卡 · 通行证计算

![AstrBot](https://img.shields.io/badge/AstrBot-plugin-5865F2?style=flat-square)
![Version](https://img.shields.io/badge/version-1.26.2-22c55e?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)
![Platform](https://img.shields.io/badge/platform-QQ%20%2F%20OneBot-F97316?style=flat-square)
![API](https://img.shields.io/badge/data-Official%20STALZONE%20API-0EA5E9?style=flat-square)
[![Stars](https://img.shields.io/github/stars/sakura426649/astrbot_plugin_stalzone?style=flat-square&color=F59E0B)](https://github.com/sakura426649/astrbot_plugin_stalzone)
[![Tests](https://github.com/sakura426649/astrbot_plugin_stalzone/actions/workflows/tests.yml/badge.svg)](https://github.com/sakura426649/astrbot_plugin_stalzone/actions/workflows/tests.yml)
![License](https://img.shields.io/badge/license-MIT-3B82F6?style=flat-square)

[English](README.en.md) · [GitHub](https://github.com/sakura426649/astrbot_plugin_stalzone)

<br>

<img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/help.png" alt="STALZONE 查询菜单" width="92%">

</div>

面向 AstrBot 的 STALZONE 公开数据查询插件。发送一条 `/sz`，直接得到排版好的图片卡片：拍卖在售与成交、距上次风暴时间、玩家档案、战队资料、物品详情和候选列表。

实时数据全部来自官方 API；凭证只保存在 AstrBot 配置中，不写入代码、不提交仓库、不需要玩家账号或 OAuth 登录。

## 目录

- [界面预览](#界面预览)
- [功能亮点](#功能亮点)
- [快速开始](#快速开始)
- [常用指令](#常用指令)
- [赛季千里眼](#赛季千里眼)
- [输出与卡片](#输出与卡片)
- [配置](#配置)
- [部署](#部署)
- [数据与缓存](#数据与缓存)
- [项目结构](#项目结构)
- [开发与测试](#开发与测试)
- [常见问题](#常见问题)
- [数据来源与致谢](#数据来源与致谢)
- [Roadmap](#roadmap)
- [贡献](#贡献)

## 界面预览

| 玩家档案 | 辐射风暴 |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/player.png" alt="玩家档案" width="100%"> | <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/emission.png" alt="辐射风暴" width="100%"> |
| **候选卡** | **拍卖行** |
| <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/candidates.png" alt="候选卡" width="100%"> | <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/auction.png" alt="拍卖行" width="100%"> |
| **物品详情** | **战队候选** |
| <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/item.png" alt="物品详情" width="100%"> | <img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/clan.png" alt="战队候选" width="100%"> |

> 图片在 QQ 缩略图和点开查看时颜色一致；所有卡片均为不透明 RGB PNG，不依赖外部图床。

**自动风暴提醒**（后台检测到爆发时主动发送，与手动查询的计时卡区分）：

<img src="https://raw.githubusercontent.com/sakura426649/astrbot_plugin_stalzone/icons-full/docs/images/emission_alert.png" alt="自动风暴提醒" width="82%">

## 功能亮点

| 模块 | 能力 |
| --- | --- |
| **拍卖行** | 当前在售、最近成交与按日期查询；神器只对非红/金品质应用 30 条限制，红/金全部显示，触发时按品质分组、其他品质每个 +0/+N 等级显示最低价且组内价格倒序；可堆叠非神器按实际数量聚合，每个数量显示最低买断价；若最低竞拍价更低则再并列一条（买断列显示「—」）；按旧版单列显示名称/起拍/买断/单价/剩余时间，全部渲染，不再分双列；非堆叠非神器不显示单价，只显示起拍/买断；超过 30 条显示前 15 条和后 15 条；武器模块按三个词条命名（如「瞬间 后退 猎人」），三个词条按各自品质着色；按买断价从高到低，并可用品质或词条模糊筛选；模块核心支持品质筛选（如「模块核心 蓝」），不筛选时最近成交每品质最多 3 条，筛选后该品质最多 10 条；`/sz 拍卖历史` 可按 200 条一页一直翻到更早的成交；`/sz 拍卖` 和 `/sz 拍卖历史` 都支持末尾区服参数（EU/RU/NA/SEA/NEA） |
| **军械库** | `/sz 军械库` / `arsenal` / `阿森纳` 发送收购清单图：49 项每日限量、10K 声望成本、拍卖/手动价、凑满天数；后台按配置的空闲时段刷新官方近 3 日成交中位数（每 N 小时/每天固定时间/关闭），每日 12:00（UTC+8）重置 |
| **赛季千里眼** | `/sz 千里眼` / `roadmap` / `时间轴` 发送赛季未来活动时间轴：12月/1月/2月三列日期、颜色分类，自动标记「进行中」与「下一场」，并显示当前日期/赛季周期；数据来自官方路线图，后续赛季只替换 `roadmap.json` |
| **辐射风暴** | 以「距离上次风暴」为主视觉的大字计时卡，同时展示当前风暴状态、上次开始/结束时间 |
| **自动风暴提醒** | 仅 OneBot 群可用；上一场结束后的 2–4 小时窗口内每分钟查询，其他时间每 3 分钟低频率探测，检测到新风暴后向白名单内每个 QQ 群发送「风暴已开始」警报图，黑名单优先；白名单为空时不发群图，但若存在风暴订阅仍会轮询并提醒订阅用户。QQ 官方机器人受被动回复限制，不参与自动提醒 |
| **暴风雪提醒** | `/sz 暴风雪` / `blizzard` 是手动提醒指令（不是状态查询）：直接发送只返回确认提示；`/sz 暴风雪确认`、`/sz 暴风雪提醒`、`/sz 暴风雪 提醒/确认/发送` 可直接触发；机器人自己是群主/管理员时 @全体成员，否则发送普通文本；同群 120 秒冷却防止刷屏。官方 API 目前只有 `/emission`（辐射风暴），没有暴风雪端点，因此不做自动检测。**临时功能，后续可能调整或移除** |
| **AI 函数调用** | 注册 7 个 LLM 工具（拍卖、拍卖历史、物品、玩家、风暴、调整、通行证），模型可从自然语言中自行提取参数并直接发送查询图片；需模型支持函数调用，可在配置中关闭 |
| **插件自更新** | `/sz 插件更新` / `/sz 更新` / `/sz update`：检查 GitHub Release，按本地图标缺失情况自动选择完整包或轻量包，异步下载、备份、覆盖并热重载；`/sz 自动更新 [开启|关闭] [HH:MM]` 可开启定时静默更新，默认关闭；设置时间后每天该时间（UTC+8）检查，未设置时间时启动后检查一次并每 24 小时检查一次 |
| **平台适配** | 查询指令与图片回复支持 OneBot（`aiocqhttp`）和 QQ 官方机器人（`qq_official` / `qq_official_webhook`）；自动风暴提醒目前只支持 OneBot |
| **玩家档案** | 战术档案卡、阵营徽记、战队/职位、PvP 估算分和完整统计；区服胶囊居中显示，不推断在线状态 |
| **战队** | 按名称、标签或 UUID 查询；优先匹配名称括号内的标签，标签长度不限、不区分大小写；支持战队列表 |
| **物品图鉴** | 2,684 件物品的中/英/俄/ID 索引（2,415 件来自 EXBO 官方物品库，269 件为官方库未收录的历史补充），2,316 件详情（其中 1,645 件含官方属性）；支持品质与类型筛选；物品卡显示“名称索引”面板，包含显示名、英文名、ID 和内置/自定义别名；`/sz 图标` 只返回一张物品图标 |
| **神器估价** | `/sz 估价` 按近期成交与当前买断估算神器价格：官方最近 200 条不足 10 条时再合并 SC CORE 同品质存档第一页；最低/最高/中位价、P25/P75、当前在售最低买断、等级 `+0～+15` 明细、品质拆分与合理买价；目前只支持神器，其他物品暂不提供 |
| **神器价格关注** | `/sz 关注` 按买断/竞拍价做低价提醒；买断命中提醒后自动取消，竞拍命中只提醒；支持绝对价、相对中位价和价格上限，关注列表自己的条目置顶。官方拍卖 API 只返回上架满 10 分钟的挂单，提醒会比游戏内晚约 10 分钟（再加最多一个轮询间隔） |
| **候选卡** | 模糊匹配最多展示前 20 个，两列卡片显示序号、品质色名称、ID/类别和物品图标；`sz 候选 <序号>` 直接重放原查询；起别名/改名命中多个物品时也走候选续接 |
| **名称管理** | `/sz 起别名`、`/sz 改名`、`/sz 别名列表`、`/sz 删除别名`：别名只增不替换，改名保留旧名为别名；全局冲突检查和原子写入；AstrBot 管理员、QQ 群主和 QQ 群管理员可修改 |
| **平衡调整** | 合并 172 份 2023–2026 官方补丁公告，并补充 2026-12-02 完整补丁（护甲、10mm 弹药、武器、神器与异常模块）；按物品列出全部改动 |
| **通行证计算** | 本地计算每日/每周经验、超载与剩余天数；超载参数为赛季总数，按每日上限 15 个扣除；按“是否使用超载 → 今天任务是否做够 → 本周累计任务数区间”分块展示最终等级；奖励链显示 `15档(3级) + 45档(5级)`，已领取档位置灰打✓且不再加成，不请求游戏 API |
| **字体渲染** | WebUI 配置页可调字号缩放（90/100/110/120%）与粗细（300–700）；插件页「字体渲染预览」实时预览示例卡，保存后清理旧字号帮助图/说明图缓存 |
| **指令说明** | 必须带参数的指令缺参时不再回一段易被 QQ 换行打乱的纯文本，而是发送同风格说明图：`<必填>` / `[可选]` 语法高亮、参数对齐表、权限条和可直接发送的示例；说明图按指令缓存 |
| **查无结果** | 玩家/物品/拍卖/战队/调整未命中时发送提示图，重复查询名与区服，并给出修改建议 |

### 平台适配

- **OneBot（`aiocqhttp`）**：全部功能，包括自动风暴提醒。
- **QQ 官方机器人 WebSocket（`qq_official`）** / **Webhook（`qq_official_webhook`）**：查询指令和图片回复正常；官方群标识是 `GROUP-...` openid，不是数字群号。
- 官方机器人以被动回复为主（群聊约 5 分钟 / 5 次），主动推送受平台权限和会话缓存限制，无法保证风暴这类不定时主动消息。因此自动风暴提醒只接受 OneBot 数字群号，官方群不会进入发送队列，也不会触发轮询。

## 快速开始

1. 安装本插件：
   - **GitHub 用户**：从 [最新 Release](https://github.com/sakura426649/astrbot_plugin_stalzone/releases/latest) 下载 [`astrbot_plugin_stalzone_full.zip`](https://github.com/sakura426649/astrbot_plugin_stalzone/releases/latest/download/astrbot_plugin_stalzone_full.zip)（含全部 2,670 个图标），直接导入插件页；
   - **插件市场用户**：使用市场内的小包 `astrbot_plugin_stalzone.zip`（16 MiB 内，840 个常用图标）。
2. 在 [STALZONE API 应用管理](https://eapi.stalzone.com/registration.html) 获取 `Client-Id` 与 `Client-Secret`。
3. 进入插件配置，填写凭证，并把 `region` 设为你的群所在区服（EU 群填 `eu`）。
4. 保存并重启/重载 AstrBot，在群里发送：

```text
/sz help
/sz 拍卖 原子
/sz 风暴 ru
/sz 玩家 Sakura_Akira eu
```

> [!IMPORTANT]
> **凭证安全**：`Client-Id` / `Client-Secret` 只填写在 AstrBot WebUI 配置中。不要发到群里、不要提交到 Git、不要写进截图。仓库和日志都不会保存 secret。
>
> **API 状态**：官方 API 仍处于 Beta，字段可能调整；插件对缺失字段做了容错，但生产环境需要已获批的应用凭证。

> [!TIP]
> `/sz` 的斜杠可以省略，但 `sz` 后必须加一个空格才会触发：`sz 拍卖 原子` 等价于 `/sz 拍卖 原子`。单独发 `sz` 不会触发。
>
> **自动风暴提醒**向群发送图片前需要填写群白名单；白名单为空时不会向群发图。用户仍可用 `/sz 风暴订阅` 单独订阅下一场风暴，订阅提醒不依赖白名单。填写白名单后，插件会向名单内每个群发送同一张警报图，黑名单优先。窗口、已成功发送的群与去重状态保存在插件数据目录，重启 Bot 不会丢失。

## 常用指令

| 指令 | 作用 | 示例 |
| --- | --- | --- |
| `/sz auction <物品> [品质] [词条] [日期] [数量] [区服]` | 在售 + 成交；支持品质、日期和数量筛选；武器模块支持词条模糊筛选；区服放最后，默认配置区服 | `/sz 拍卖 原子 粉 6.11 20 eu`；`/sz 拍卖 武器模块 粉 抑制器 eu` |
| `/sz 拍卖历史 <物品> [页码] [品质] [区服]` | 不带页码查官方最近 200 条；带页码查第三方存档；支持品质筛选；区服放最后 | `/sz 拍卖历史 原子 红 eu`；`/sz 拍卖历史 KS-12 2 eu` |
| `/sz 估价 <神器> <品质> [+等级]` | 神器成交/在售估价：最低/最高/中位价、P25/P75、当前在售最低买断、等级明细与合理买价 | `/sz 估价 原子 金`；`/sz 估价 原子 金 +15` |
| `/sz 关注 <神器> <品质> +等级 <目标价|-N%> [上限]` | 神器低价提醒；买断命中提醒后自动取消，竞拍命中只提醒；官方 API 延迟约 10 分钟 | `/sz 关注 原子 红 +15 8000`；`/sz 关注 原子 金 +15 -20%` |
| `/sz 关注列表 [页码]` / `/sz 取消关注 <序号>` | 查看当前会话所有关注（自己的置顶，每页最多 8 条关注）；取消自己的关注，管理员可取消本群其他人的 | `/sz 关注列表 2`；`/sz 取消关注 2` |
| `/sz 军械库` / `/sz arsenal` / `/sz 阿森纳` | 军械库收购清单图片；后台按配置间隔/每日时间刷新价格快照，可关闭 | `/sz 军械库` |
| `/sz 千里眼` / `/sz roadmap` / `/sz 时间轴` | 赛季未来活动时间轴；自动标记进行中/下一场 | `/sz 千里眼` |
| `/sz 版本` / `/sz 检查更新` / `/sz 检查版本` | 只检查 GitHub 最新版本，不执行更新，无管理员限制 | `/sz 版本` |
| `/sz 检查` / `/sz 物品库检查` / `/sz 物品库更新` | 先补齐项目 full 图标，再用 EXBO 官方库补全索引/图标；全部条目导出为可编辑 JSONC 汉化表（已有中文预填） | `/sz 物品库检查` |
| `/sz 风暴提醒 白名单/黑名单 <群号>` | 修改自动风暴提醒白名单，与 WebUI 配置共享 | `/sz 风暴提醒 白名单 123456789` |
| `/sz 区服切换 <ru/eu/na/sea/nea>` | 修改默认查询区服 | `/sz 区服切换 eu` |
| `/sz 拍卖显示模式 <0/1/聚合/全部>` | 切换拍卖聚合/全部显示 | `/sz 拍卖显示模式 1` |
| `/sz 插件更新` / `/sz 更新` / `/sz update` | 通过 GitHub Release 检查并自更新；管理员/群主/群管可用 | `/sz 插件更新` |
| `/sz 自动更新 [开启|关闭] [HH:MM]` | 查看/修改自动更新状态与每日检查时间；默认关闭，时间可选（UTC+8） | `/sz 自动更新 开启 04:30`；`/sz 自动更新 关闭` |
| `/sz emission [区服]` | 距上次风暴时间与当前状态 | `/sz 风暴 ru` |
| `/sz 风暴订阅 [取消/状态]` | 订阅下一场风暴（一次性；群聊 @、私聊直发） | `/sz 风暴订阅` |
| `/sz 暴风雪` / `/sz blizzard` | 先返回手动提醒确认提示；`/sz 暴风雪确认` 或 `/sz 暴风雪 提醒/确认/发送` 可直接触发 | `/sz 暴风雪确认` |
| `/sz player <角色名/UUID> [区服]` | 玩家公开资料、战队、PvP 估算分 | `/sz 玩家 Sakura_Akira eu` |
| `/sz item <中文名/英文名/ID> [品质] [类型]` | 物品属性、描述、类别和图标；含名称索引/别名 | `/sz 物品 准镜 红 瞄具` |
| `/sz 图标 / 图像 / icon / 图例 <中文名/英文名/ID> [品质] [类型]` | 与物品相同的解析/筛选逻辑，但只返回一张物品图标 | `/sz 图标 原子 红`；`/sz 图例 准镜 瞄具` |
| `/sz 起别名 <物品/ID> <别名>` | 添加可搜索别名；只增不替换（管理员/群主/群管） | `/sz 起别名 原子 小原子` |
| `/sz 改名 <物品/ID> <新名称>` | 修改显示名称，旧名保留为别名（管理员/群主/群管） | `/sz 改名 原子 玻尔原子` |
| `/sz 别名列表 <物品/ID>` | 查看显示名、英文名、ID、内置别名和自定义别名 | `/sz 别名列表 原子` |
| `/sz 删除别名 <物品/ID> <别名>` | 删除自定义别名（管理员/群主/群管） | `/sz 删除别名 原子 小原子` |
| `/sz 候选 <序号>` / `/sz <序号>` | 使用最近一次候选继续原查询；`sz 1` 是简写 | `/sz 1` |
| `/sz 调整 <装备>` | 官方平衡调整历史 | `/sz 调整 螺旋` |
| `/sz 通行证计算 <等级> <每日任务> [超载总数] <剩余天数> [每周天数]` | 通行证经验与等级预测；超载按总量扣除、每日上限 15；按今日完成状态/本周任务区间分块显示 | `/sz 通行证计算 15 15+90 20` |
| `/sz clan <名称/标签/UUID>` | 战队资料；优先匹配名称括号内的标签，标签长度不限 | `/sz 战队 RSHT` |
| `/sz clans [页码]` | 战队列表 | `/sz 战队列表 2` |
| `/sz operations [地图ID]` | 最近行动记录 | `/sz 行动 operation_bigcleanup` |
| `/sz regions` | 官方区服列表 | `/sz 区服` |
| `/sz diag` / `/sz 状态` | 运行环境、API 健康与熔断、自动提醒状态、数据资产、缓存、存储和渲染状态（不含凭证；需管理员/群主/群管理员） | `/sz 状态` |
| `/sz help` | 图片帮助菜单 | `/sz help` |

常用中文别名：`拍卖行`、`风暴`/`爆发`、`暴风雪`、`玩家`/`角色`、`物品`、`战队`、`行动`、`区服`、`估价`/`查价`。风暴查询还支持简写 `fb`，暴风雪也可用 `blizzard` / `snowstorm` / `暴风雪预警` / `暴风雪提醒`。

`/sz 风暴提醒 白名单/黑名单`、`/sz 区服切换`、`/sz 拍卖显示模式`、`/sz diag` 和 `/sz 更新` 仅 AstrBot 管理员、QQ 群主或 QQ 群管理员可用；白名单/区服/显示模式的修改会写回 WebUI 配置。

**日期与区服**

- 日期支持 `6.11`、`6/11`（当前年份）和 `25.6.11`、`25/6/11`；按 UTC+8 自然日计算。
- 区服参数支持 `EU`、`RU`、`NA`、`SEA`、`NEA`，不区分大小写；省略时使用插件配置的默认区服。玩家、战队和风暴命令会把末尾完整的区服缩写识别为区服参数，名字中间的空格会保留。
- 所有展示时间统一为 **UTC+8（北京时间）**。
- 物品名/ID 匹配忽略大小写，`ak-308`、`AK-308` 都能解析到同一物品。

## 输出与卡片

`render_mode` 控制输出方式：

| 模式 | 行为 |
| --- | --- |
| `auto`（默认） | 有 Pillow + 中文字体时发图片；否则自动回退文本卡片 |
| `text` | 始终发送卡片式纯文本，适合低配容器 |
| `image` | 强制图片；渲染失败时仍会回退文本，不影响指令可用性 |

`auction_display_mode` 控制拍卖在售列表：默认 `aggregate` 保持聚合与 30 条限制；切到 `full` 后跳过数量聚合、品质分组和前后 15 条截断，按买断价从高到低渲染所有查到的在售条目（接口单次最多返回 200 条，图片可能很长）；最近成交仍按原有上限显示。该开关可随时在 WebUI 切换，下一次拍卖查询生效。

图片卡片包括：帮助菜单、拍卖行、玩家档案、辐射风暴、物品详情、候选列表、战队资料和通行证预测。默认使用官方壁纸暗色背景，可在配置中切换 16 张内置官方壁纸、**上传**自定义背景图片，并调整卡片面板不透明度；所有卡片共享同一套背景设置。自定义背景一次只保留一张：再次上传会覆盖上一次的背景文件；保存后使用最新图，插件重载时会把上传目录整理为只剩一张。卡片使用品质色与语义色，署名位于右下角；可在配置中用 `hide_creator_watermark` 隐藏该署名。除帮助菜单外，左下角会附带一行与卡片风格一致的低调「更多功能：/sz help 获取菜单」提示。

### 背景裁剪预览

在 WebUI 的插件详情页打开 **背景裁剪预览**（AstrBot 插件页面功能）：

- 会列出竖长卡、方卡、标准卡、帮助菜单、关注/操作卡、宽卡/风暴六种代表性比例；
- 每个比例独立预览，可拖动平移、滚轮缩放，实时看到裁剪结果；
- 页面上可以直接上传新背景，或使用配置页上传的当前背景；
- 点「保存裁剪」后写入数据目录 `background_crops.json`，下一次出图生效；不会修改原图；
- 渲染器会按卡片实际宽高选择最接近的比例套用裁剪，动态高度的卡片也能受益。

页面使用 AstrBot 的独立插件视图能力；如果当前 AstrBot 版本没有插件页面入口，仍然可以用配置页上传背景和调整面板不透明度。

### 字体渲染预览

在 WebUI 的插件详情页打开 **字体渲染预览**：

- 可切换字号缩放（90%/100%/110%/120%）和字体粗细（300–700）；
- 每次切换会实时生成一张示例卡，使用当前背景和字体，方便在保存前检查长名称/数字是否换行或截断；
- 点「保存并清理缓存」后写入 `font_scale` / `font_weight` 配置，并删除数据目录 `help/`、`usage/` 下旧字号生成的帮助图和说明图；下一次出图使用新设置；
- 默认粗细为 **600 半粗**；从旧版本升级时只把旧的默认 400 迁移一次（marker `font_weight_default_v1.marker`），之后手动改回 400 会保留；
- 直接在配置页修改这两个选项也会在下次渲染时触发同样的缓存清理；
- 粗细只对可变字体（如 `NotoSansSC-VF.ttf`）生效；静态字体请把 `font_path` 指向对应字重文件。

候选列表为两列卡片，每行最多两个物品；行数按候选数量增长，最多展示最接近的前 20 个。基础包内置 840 个常用图标（武器/弹药/护甲/神器/容器/设备/背包），其余图标可安装完整扩展包；未安装时仍会尝试从 CDN 懒加载并缓存，源站没有图片的条目显示「暂无图标」而不是问号。

## AI 函数调用（LLM 工具）

插件向 AstrBot 注册了 7 个函数调用工具，模型支持 Function Calling 时，可以直接在聊天里说“帮我看看原子拍卖行情”“查一下 AK-308 的调整”“通行证 15 级每天 15 点还剩 20 天”，由模型自行抽取参数并调用：

| 工具名 | 对应查询 |
| --- | --- |
| `stalzone_auction` | 拍卖行行情，支持品质、词条、日期、数量 |
| `stalzone_auction_history` | 拍卖成交历史翻页，支持页码与品质 |
| `stalzone_item` | 物品图鉴 |
| `stalzone_player` | 玩家资料，支持区服 |
| `stalzone_emission` | 辐射风暴状态，支持区服 |
| `stalzone_balance` | 官方平衡调整历史 |
| `stalzone_pass` | 通行证等级与经验预测 |

工具会直接发送与 `/sz` 相同的图片，不会把图片交给模型二次转述，因此不会出现“图片 + 重复文字”的双回复。首次使用前需要在 AstrBot 的模型服务中开启函数调用；模型不支持时会提示 `tool call is not supported`。弱模型可能漏参数或填错参数，精确查询仍建议直接用 `/sz`。

配置项 `llm_tools_enabled` 默认开启，可在 WebUI 关闭；也可以在 AstrBot 用 `/tool ls` 查看工具、用 `/tool off <工具名>` 单独关闭。工具与 `/sz` 共用查询缓存、区服和冷却配置。

## 拍卖历史翻页

官方拍卖历史接口 `/{region}/auction/{item}/history` 的 `limit` 单次最多返回 **200 条**。插件不再依赖官方 `offset`：第 1 页读取官方最近 200 条，第 2 页起直接按 SC CORE 的 `before` 游标读取旧成交。StalcraftDB 等网站能无限翻页，是因为它们使用自己的后端 `/api/items/{id}/auction-history?page=N`，并不是官方 offset。

- `/sz 拍卖历史 <物品> [页码] [品质] [区服]`：不带页码时查官方最近 200 条（品质筛选在官方结果上做），例如 `/sz 拍卖历史 原子 红 eu`。
- 带页码时读 SC CORE 第三方存档的对应页（1/2/3…），例如 `/sz 拍卖历史 KS-12 2`、`/sz 拍卖历史 原子 1 红`。
- 不带页码时品质筛选直接过滤官方最近 200 条；带页码时使用 SC CORE 的 `qlt` 参数按品质分页。
- 卡片会显示当前页、每页条数、总条数和 `翻页：/sz 拍卖历史 <物品> <页码>`；可以一直向后翻，直到官方返回该页没有记录。
- 带页码时从 SC CORE 自己的第 1 页开始按 `before` 游标走到目标页（卡片标注「SC CORE 第三方存档」，最多回翻 20 页/4,000 条保护），不再依赖官方 offset。
- 普通 `/sz 拍卖` 仍只展示最近成交，避免每次查询都拉取全部历史；带日期的查询会在内部逐页扫描，最多检查 4,000 条作为安全上限。
- 该功能只读取官方成交历史，不上传或缓存完整历史到第三方。

## 神器估价

`/sz 估价 <神器> <品质> [+等级]` 用官方成交历史、当前在售和 SC CORE 第三方存档给神器估价，目前**只支持神器**，武器/护甲/材料等暂不提供。**品质必填**，不写品质会直接拒绝；不写等级时只显示指定品质的 `+0～+15` 概览。

- 不填等级时显示 `+0～+15` 各等级的成交/在售概览；填 `+15`（也接受 `15`）只看该等级。
- 品质必填：`白/绿/蓝/粉/红/金` 或 `常见/罕见/特殊/稀有/独特/传奇`；避免全品质混合导致估价误导。
- 官方历史单次最多 200 条。只有官方该品质/等级样本不足 10 条时，才会再读取 SC CORE 该品质的第一页存档（对应 `/sz 拍卖历史 <神器> 品质 1`），按成交时间 + 价格 + 数量去重后合并；样本已足够时不调用第三方。存档没有额外数据时只按官方最近 200 条统计，卡片会注明来源。
- 价格统计使用最近 7 天成交；样本不足 5 笔时回退到最近 30 天，并标注「样本较少」。
- 卡片显示：中位价、最低成交、最高成交、P25/P75、当前在售最低买断、在售条数、合理买价与捡漏线。
- 成交区间条会标出最低/最高、中位数和当前在售最低买断的位置；当前买断低于中位价时用绿色提示。
- 等级明细每行显示成交数、最低/中位/最高成交和在售最低买断；指定等级时额外给出品质拆分。
- 数据来自官方 `/auction/{item}/history`、`/auction/{item}/lots` 与 SC CORE 存档（如有）；买断价可能已被抢购，估价仅供参考。

## 神器价格关注

`/sz 关注 <神器> <品质> +等级 <目标价|-N%> [上限]` 只针对神器，**品质和等级都必须写**（品质白/绿/蓝/粉/红/金，等级 `+0～+15`）。

- **官方延迟**：拍卖 API 只返回上架满 **10 分钟**的挂单，游戏内会先看到；即使插件轮询很快，提醒也会比游戏内晚约 10 分钟，并可能再加一个轮询周期（默认 3 分钟）。这是官方反倒卖限制，不是插件漏检。
- `8000`：买断单价 ≤ 8000 提醒；
- 支持价格缩写：`3K` = 3,000、`3M` / `3kk` = 3,000,000，大小写不限，也支持 `3,000,000` 和 `3 000 000`；`3.5M` 这类小数同样可用；
- `-20%`：低于同等级、同品质近 3 天中位数的 20% 提醒；
- `-20% 12000`：相对价，但绝对价不能超过 12000；
- 每位用户最多 3 种神器，所有关注任务合计最多 12 条（同一神器的不同品质/等级各算一条，可在配置中调整）；每个会话最多 8 种不同神器；同一神器重复发送是更新规则；
- 创建关注时使用当前默认区服并记录；之后切换默认区服不会迁移已有任务，关注列表会显示任务实际所在区服；
- 多个人关注同一神器时只查询一次，所有人共用同一份在售快照，但阈值、品质/等级和去重状态各自独立；
- 默认每 3 分钟轮询一次，每轮最多查询 8 种不同神器，超过时公平轮换，`关注列表` 会显示预计刷新间隔；因为官方有 10 分钟延迟，不再追求更短轮询，优先保证稳定和低 API 消耗；
- 买断命中：发送低价提醒，成功后自动取消该条关注；没买到需要重新关注；
- 竞拍命中：买断高于目标但当前竞拍价/起拍价达到目标时提醒，只提醒、不取消关注；
- 同一条挂单只提醒一次，不因当前竞拍价变化重复；不同挂单会分别提醒；
- 关注列表按当前会话显示所有人，自己的关注置顶；普通用户只能取消自己的，管理员/群主/群管可取消本群其他人的；列表按条目分页，每页最多 8 条关注，如 `/sz 关注列表 2`；
- 创建关注时会检查当前市场：如果当前买断价已经达到目标，直接提示当前买断价并拒绝创建（避免创建后立刻命中又取消）；如果只有当前竞拍价达到目标，则创建关注并提示下一轮会发竞拍提醒。
- 默认 7 天到期，到期提醒一次并自动取消；`/sz 关注 续期 <序号>` 可续期。

## 物品库检查/更新

`/sz 检查`、`/sz 物品库检查`、`/sz 物品库更新` 是同一个管理员指令：先按本地 `item_index.json` 检查 `item_icons/` 覆盖率，低于 90% 或缺失超过 24 个时下载项目最新 Release 的 `astrbot_plugin_stalzone_full.zip`，只提取其中的完整图标到插件数据目录；官方 commit 有变化时再下载 **该 commit 对应**的 EXBO `stalzone-database` 归档，避免代理/CDN 缓存的旧 `main.zip`；按官方 ID/英文/俄文/品质色/类别/图标补全索引；commit 未变化则只刷新未翻译占位。结果会分别显示新增、字段更新、移除/转补充的物品数量；commit 只改了图标、文档或 CI 时会明确提示“未涉及物品条目”。

指令会先立即回复「已开始检查物品库」并转入后台执行，下载和合并完成后单独发送结果，不会让指令一直卡在“正在下载核对”；同一时间只允许一个检查/更新任务，重复发送会提示任务正在进行。

- 现有 `item_index.json` 里的中文名和 `source: supplemental` 历史条目会保留；`/sz 检查` 现在把运行索引写在数据目录（`data/plugin_data/astrbot_plugin_stalzone/item_index.json`），插件包内的 `item_index.json` 只作为首次种子。之后更新插件不会覆盖已检查出的新物品；启动时若插件包索引生成日期更新，才会用新包替换运行索引，旧运行索引仍可从 `item_db_backups/` 恢复更早的数据；
- 所有条目（包括已有中文）都会导出到 `data/plugin_data/astrbot_plugin_stalzone/item_name_overrides.json`；已有中文自动预填，官方新增未翻译条目留空；
- 文件是带注释的 JSONC，每条后面附 `// en: 官方英文名 | key: 官方键值`；本身是英文、无需翻译的物品（如 AK-308）可直接留空；
- 使用者可以直接修改任意已有中文，不必等它变成未翻译状态；
- 用户只需在 `item_name_overrides.json` 里按 `{物品ID: 中文名}` 填写，重载插件后生效；插件读取时会自动忽略 `//` 注释；
- 更新前会备份到 `data/plugin_data/astrbot_plugin_stalzone/item_db_backups/`，只保留最近 2 份；
- 完整包本身会缺少少量官方/历史条目图标（当前约 15 个），检查结果显示「当前物品库图标：完整」并注明这些无图标条目，不再误报为缺图标；
- 指令只更新当前安装目录/数据目录，**不会也不需要 GitHub 写权限，不会自动 push 仓库**；要同步 GitHub 请由维护者用 git/CI 提交本地生成的文件；
- 官方库没有中文，中文仍由社区/使用者维护；此指令不会更新 `item_details.json` 的属性与描述。

### 玩家手动修改汉化

不需要源码或 `tools/`：

1. 管理员发送 `/sz 物品库更新`（`/sz 物品库检查` 也行），等它显示完成；
2. 打开 `data/plugin_data/astrbot_plugin_stalzone/item_name_overrides.json`；
3. 这是完整 JSONC 汉化表：已有中文已经预填，官方新增未翻译项为空白；每行后面有 `// en: 英文名 | key: 官方键值`；
4. 直接改任意 `"物品ID": "中文名"`，保存 UTF-8；本身是英文的物品（如 AK-308）保持空白即可；
5. 在 AstrBot WebUI 重载 STALZONE 插件，或重启 Bot，新的中文立即生效；
6. 以后再运行更新指令会保留你填过的值和空白，不会覆盖你的修改。

注意：`item_name_overrides.json` 是 JSONC，`//` 注释是给玩家看的，插件读取时会自动忽略；严格 JSON 校验器可能提示注释不合法，这是正常的。详细维护流程和手工核对方式见 [`docs/official-item-database.md`](docs/official-item-database.md)。

## 军械库收购清单

`/sz 军械库`（也支持 `arsenal`、`阿森纳`）发送一张收购清单图，数据来自插件的本地快照：

- 49 项物品的每日限量按固定数据展示；`无限制` 表示无每日上限，`不收` 表示当前不接收。
- 第 1 列按 10K 声望成本从低到高排序，同时显示单件声望、单价、凑满 10K 所需天数和价格来源。
- 拍卖价在后台空闲时刷新：每项读取官方最近 200 条成交，过滤最近 3 天并剔除极值后取中位数；不会在用户查询时逐项请求 API。WebUI「维护与更新」可选「每 N 小时更新」「每天固定时间更新（UTC+8，可选 00:00–23:00）」或「关闭」。
- 刷新期间先返回旧快照；整轮完成后一次性替换内存快照和 `arsenal_prices.json`，不会出现半新半旧的价格。
- 价格优先级：手动价/固定参考价/固定回收价 → 官方最近 3 天加权中位数 → 内置参考价。官方查不到或样本不足时显示「参考」；回收价显示绿色「回收」；军用无线电发射器、贵重珠宝、资源箱等特殊物品用 `manual_price` 手动维护。
- 当前固定项：原神器 4,000、强化巨魔眼睛 10,000（参考）；探测器组件 2,400、消毒液 750、淋巴 1,200（回收）。
- 每日限量、物品列表和固定价是该文件的静态快照；军械库轮换或限价调整后需要同步更新。

## 赛季千里眼

`/sz 千里眼`（也支持 `roadmap`、`时间轴`、`clairvoyance`）发送一张三列赛季活动时间轴：

- 按 12 月 / 1 月 / 2 月分列，显示所有限时活动、通行证加速、异常涌动、排位和剧情任务。
- 按类型着色：节日/限时（绿）、通行证（蓝）、异常涌动（金）、排位/熔毁（红）、剧情（粉）。
- 按北京时间自动标记「进行中」和「下一场」，已结束的活动自动变灰；顶部显示赛季周期、当前日期和进行中数量。
- 数据保存在插件根目录的 `roadmap.json`，不依赖图片识别。新赛季只需替换该文件，不需要改渲染代码；字段说明见 [`docs/maintenance.md`](docs/maintenance.md)。
- 数据来源：[官方冬季赛季路线图（Steam 公告）](https://store.steampowered.com/news/app/1818450/view/1850460853003340)；中文名参考游戏社区常用术语。

## 插件自更新

发送 `/sz 版本`、`/sz 检查版本` 或 `/sz 检查更新` 只查询 GitHub Release 并对比版本，不下载、不备份、不更新，也没有管理员限制。发送 `/sz 插件更新`、`/sz 更新插件`、`/sz 更新` 或 `/sz update` 才会执行自更新：

- 已是最新版：直接提示当前版本。
- 有新版本：先比较本地 `item_icons` 与新版 `item_index.json`；常用物品图标有缺失才下载 `astrbot_plugin_stalzone_full.zip`（完整包），否则下载 `astrbot_plugin_stalzone.zip`（轻量包）。轻量包覆盖不会删除本地已有的额外图标。
- 下载、备份、解压、覆盖均异步执行。为避免短时间消息过多触发风控，聊天里只在开始更新时提示一次“当前版本 → 新版本（完整/轻量包）”，热重载完成后提示“已更新到 vX，热重载完成”；中间步骤不逐条播报，只有连接超时、下载失败等错误才补发提示。
- 直连 GitHub 的 API、图标清单或安装包失败/超时/无法连接时，会自动改走 `https://gh-proxy.com/`，再失败再尝试 `https://v4.gh-proxy.org/`，无需手动切换。
- 覆盖前会把旧插件目录备份到插件数据目录的 `update_backups/<版本>-<时间>/`；只保留最近 2 份，启动时和每次新备份后自动清理更旧的，避免几十次更新累积几百 MB。覆盖失败会自动用备份回滚。GitHub API/下载超时会提示网络错误，并保留旧版本。启动时还会清理 `item_db/`、`updates/` 中超过 1 小时的残留下载压缩包。
- 手动更新固定需要 AstrBot 管理员、QQ 群主或群管理员权限。`auto_update` 默认关闭；可用 `/sz 自动更新 开启 [HH:MM]` / `关闭` 修改。开启后若设置时间（`auto_update_time`，HH:MM，UTC+8）则每天该时间检查一次；未设置时间则在启动时检查一次，之后每 24 小时检查一次。发现新版会走同一套备份/更新/热重载流程。自动更新本身保持静默，只写日志；手动 `/sz 更新` 会在热重载完成后向发起会话补发「已更新到 vX，热重载完成」提醒。更新检查后每天最多执行一次后台官方物品索引同步：先查官方 commit，未变化则只确保名称表存在；不阻塞查询和启动。

## 配置

在 AstrBot WebUI → 插件 → `STALZONE 数据查询` 中配置。配置页按 **API 与区服 / 显示与图片 / 查询行为 / AI 查询 / 风暴提醒 / 神器价格关注 / 维护与更新** 分组，展开对应标题即可：

| 配置项 | 默认 | 说明 |
| --- | --- | --- |
| `client_id` | 空 | STALZONE API 应用 Client-Id |
| `client_secret` | 空 | STALZONE API 应用 Client-Secret；UI 会掩码 |
| `region` | `ru` | `ru` / `eu` / `na` / `sea` / `nea`；EU 群建议 `eu` |
| `api_base` | 生产 | 默认 `https://eapi.stalzone.com`；可切 `https://dapi.stalzone.com` 演示环境 |
| `render_mode` | `auto` | `auto` / `text` / `image` |
| `auction_display_mode` | `aggregate` | `aggregate`（聚合显示，同数量同品质只留最低买断，沿用 30 条限制）或 `full`（全部显示，跳过聚合与截断，渲染所有查到的在售条目） |
| `llm_tools_enabled` | `true` | 允许大模型通过函数调用主动查询并发送图片；需在 AstrBot 模型服务中启用函数调用 |
| `auto_update` | `false` | 是否开启自动更新；默认关闭，可用 `/sz 自动更新 开启/关闭` 切换；有新版自动异步更新并热重载 |
| `auto_update_time` | 空 | 可选每日检查时间，`HH:MM`（UTC+8）；留空则开启后启动检查一次并每 24 小时检查一次 |
| `arsenal_refresh_mode` | `interval` | 军械库自动刷新方式：`interval` 每 N 小时 / `daily` 每天固定时间 / `off` 关闭 |
| `arsenal_refresh_hours` | `3` | 军械库刷新间隔可选框：1/2/3/4/6/8/12/24 小时；仅在 `interval` 模式生效 |
| `arsenal_refresh_hour` | `12` | 军械库每日刷新时间可选框：00:00–23:00（UTC+8）；仅在 `daily` 模式生效 |
| `font_path` | 空 | Linux 中文字体路径；留空自动查找 AstrBot 的 `/usr/share/fonts/astrbot/NotoSansSC-VF.ttf`、Noto CJK / 文泉驿 / 微软雅黑 |
| `font_scale` | `1.00` | 全局字号缩放：`0.90` 小 / `1.00` 标准 / `1.10` 大 / `1.20` 特大；建议先在「字体渲染预览」页查看 |
| `font_weight` | `600` | 字体粗细：`300`–`700`，默认 600 半粗；仅对可变字体生效，静态字体需换用对应字重文件 |
| `card_background` | `default` | 全局卡片背景；可选内置官方壁纸 `01 仓库小队` … `16 爆炸战场`，所有卡片共享 |
| `card_background_upload` | 空 | WebUI 上传自定义背景图；只保留最后上传的一张，再次上传覆盖旧文件；支持 jpg/png/webp，优先于预设 |
| `card_background_custom` | 空 | 旧版兼容：自定义背景图片路径（已隐藏，仅作旧配置回退）；有上传图时不再使用 |
| `card_panel_opacity` | `0.9` | 卡片面板不透明度 `0–1`；`0` 背景最透，`1` 面板完全不透明；所有普通卡片共享 |
| `hide_creator_watermark` | `false` | 隐藏右下角 `Created By @Sakura_Akira` 水印；默认关闭（显示水印），开启后所有图片都不再绘制 |
| `lunar_enrich` | `true` | 玩家资料追加 Lunar 第三方 K/D、KDA、战斗分；关闭后不请求第三方 |
| `sc_core_fallback` | `true` | 官方成交历史翻页失效时用 SC CORE 第三方存档补全旧成交；结果会标注来源 |
| `command_cooldown` | `1.0` | 同一群两次查询的最小间隔（秒）；`0` 为关闭 |
| `emission_auto_notify` | `true` | 自动风暴提醒开关；2–4 小时窗口内每分钟查询，其他时间每 3 分钟低频率探测 |
| `emission_notify_target` | 空 | 平台前缀种子（可选）；仅用于给纯群号白名单提供平台前缀，不会单独成为收件群 |
| `emission_group_whitelist` | 空 | QQ 群白名单；每项一个群号，可点“添加更多”继续添加。留空则完全不发送自动提醒；填写后向名单内每个群发送 |
| `emission_group_blacklist` | 空 | QQ 群黑名单；每项一个群号，可点“添加更多”继续添加。优先级高于白名单 |
| `price_watch_enabled` | `true` | 神器价格关注总开关；没有关注任务时不会轮询 |
| `price_watch_interval` | `180` | 价格关注轮询间隔（秒），默认每 3 分钟，范围 60–600；官方 API 延迟约 10 分钟，继续缩短间隔收益很小，只会增加 API 压力 |
| `price_watch_per_user` | `3` | 每位用户最多关注的神器种类数；同一神器重复发送是更新 |
| `price_watch_user_total` | `12` | 每位用户所有关注任务的总条数上限（同一神器的不同品质/等级各算一条），范围 1–100 |
| `price_watch_session_items` | `8` | 每个会话最多同时关注的不同神器数 |
| `price_watch_batch` | `8` | 每轮最多查询的不同神器数；超过按顺序公平轮换。升级时旧的轮询默认值 60/120/300 会一次性迁移到 180，其余旧默认值 2/8/5/5 迁移到 3/12/8/8；之后的自定义值保留 |
| `price_watch_group_restrict` | `false` | 开启后仅管理员/群主/群管可在群聊创建关注 |
| `price_watch_auction_alerts` | `true` | 竞拍价/起拍价达到目标时也提醒；关闭后只监控买断价 |
| `price_watch_ttl_days` | `7` | 关注有效期（天），到期提醒一次并自动取消 |

### 网络与后台任务

- 官方 STALZONE API 客户端默认 **3 次尝试**（2 次重试），连接超时 3.5 秒、总超时 10 秒；对超时、网络错误、429 和 5xx 做退避重试，`Retry-After` 最多等待 30 秒。熔断按接口路径（区服 + 端点）独立计数：同一端点连续失败 3 次后打开 30 秒熔断，后续失败按 60/120/240/300 秒递增退避；其他端点不受影响，成功一次即恢复。
- Lunar 第三方战报和 SC CORE 历史补全也各自最多重试 3 次；失败时按可选数据回退，不影响主查询。
- 风暴轮询、军械库后台刷新、价格关注共享同一个后台 API 锁：后台任务一次只发一个请求，并在每次请求前让路给前台用户查询；前台仍可使用其余 5 个并发许可，降低后台刷新期间用户查询失败/排队的情况。后台任务最多等待后台锁 2 秒、等待 API 许可 5 秒，超时直接跳过本轮而不是无限排队，避免一个慢接口拖住全部后台任务；各周期任务加入 0–5 秒随机抖动，多群推送之间间隔 0.3 秒。
- 价格关注默认每 3 分钟轮询，每轮最多 8 种不同神器；单用户最多 3 种/12 条、单会话最多 8 种。官方拍卖 API 有约 10 分钟延迟，因此不追求更短轮询；相较社区传闻的官方上限（20 次/秒、400 次/分钟，未确认）保持明显保守，不滥用 API。

### 自动风暴提醒

游戏通常不会在风暴结束后的 0–2 小时内再次爆发，2–4 小时内随机爆发；但游戏更新可能调整周期。插件默认开启 `emission_auto_notify`，采用“窗口内高频 + 窗口外低频”的策略：

- 启动时先探测一次官方风暴接口，恢复上次结束时间；进入「上次结束 + 2 小时」到「上次结束 + 4 小时」的窗口后每分钟查询一次；窗口外每 3 分钟低频率探测一次，避免游戏调整风暴周期后完全漏报。
- 检测到 `currentStart` 后立即向提醒目标发送自动警报图，图中突出「风暴已开始」和开始时间；同一场风暴对同一个群只提醒一次。
- 风暴进行中按分钟确认结束状态；结束后更新保存的结束时间，再进入下一轮 2–4 小时窗口。
- `emission_auto_state.json` 保存在 AstrBot 插件数据目录，记录上次结束时间、是否进行中、已提醒的开始时间、已成功发送的群和最近会话；重启后据此恢复，不会因重启丢失窗口或重复提醒。
- 发送目标只接受 QQ 群聊：私聊会话不会被记住，也不会收到自动警报。
- 白名单为空时不会向任何群发送自动警报；但如果有用户订阅了风暴，插件仍会为订阅用户轮询并发送一次性提醒。不会回退到最近群或 `emission_notify_target`。
- 白名单非空时只认白名单：名单里有几个群就发几个（黑名单排除）。警报图只渲染一次，然后依次发送到所有目标；某个群发送失败时只重试失败的群，不会给已成功的群重复发图。
- 黑名单优先级高于白名单，命中黑名单的群永不发送。两个列表都支持在 WebUI 点“添加更多”逐个添加群号；不在白名单内的会话不会被记住。
- 白名单里的纯群号会复用 `emission_notify_target` 或最近群会话的平台前缀；如果还没用过任何群聊指令，先在群里发一次 `/sz`，或直接填完整群聊 UMO。
- 插件无法预检机器人是否已经在某个群。群号填错或机器人未入群时，该群发送会失败并记录日志（会提示检查群号/是否入群），其他群继续发送；失败群在风暴持续期间会重试，但不会回退到别的群。

自动警报使用与 `/sz 风暴` 相同的末日风卡片，但主视觉是「风暴已开始」+ 大字实际开始时间，而不是检测时间或持续时长；图中同时提示「风暴结束后 30 分钟内将伴随神器爆发」，底部标注神器生成位置。图片渲染不可用时会退回文字提醒。

### 风暴订阅（一次性）

任何群成员或私聊用户都可以发送 `/sz 风暴订阅`，订阅**下一场**风暴：

- 订阅成功时，群聊会 @ 订阅者并提示「已成功订阅下一场风暴，届时会在当前会话提醒您」；私聊直接回复，不 @。
- 风暴到来时，先向白名单群发送警报图，再提醒订阅用户：同一个群会话有多人订阅时，合并成一条消息同时 @ 所有订阅者；私聊直接发消息。提示包含实际开始时间，并说明「下一场风暴需重新订阅」。
- 订阅是一次性的：成功提醒后自动删除；如果在风暴已经开始后才订阅，不会立刻收到当前风暴的提醒，而是等下一场。
- 订阅只对 OneBot 等支持主动推送的平台开放；QQ 官方机器人无法主动 @ 或私聊推送，会拒绝订阅。
- 订阅记录与已提醒状态保存在 `emission_auto_state.json`，插件重载或 Bot 重启后继续有效；发送失败的订阅会保留，在风暴持续期间重试。白名单为空时订阅仍可工作。
- `/sz 风暴订阅 状态` 查看当前会话的订阅，`/sz 风暴订阅 取消` 退订。订阅命令不需要管理员权限，但仍受 `emission_auto_notify` 总开关控制。

### 暴风雪提醒（手动）

官方 STALZONE API 目前只有 `GET /{region}/emission`（辐射风暴状态），没有暴风雪/暴风雪预警端点，所以 `/sz 暴风雪` 不做自动检测，而是由群成员手动触发预警：

- 为避免被误认为“查看暴风雪状态”的查询指令，直接发送 `/sz 暴风雪` 不会 @全体成员，只会回复确认提示：`【暴风雪预警】这是手动提醒指令， 确认要向当前会话发送暴风雪提醒吗？请发送：/sz 暴风雪确认 （拥有群主/管理员时会 @全体成员；同群 120 秒冷却）`。
- 明确表示要提醒时可跳过确认提示：发送 `/sz 暴风雪确认`、`/sz 暴风雪提醒`、`/sz 暴风雪 提醒`、`/sz 暴风雪 确认`、`/sz 暴风雪 发送` 都会直接触发；也支持 `触发` / `confirm` / `trigger` 等确认词。
- 发送确认后，机器人在当前群查询自己的群角色（OneBot `get_group_member_info`）；只有机器人自己是群主或管理员时才发送真正的 `@全体成员`。机器人是普通成员、角色查询失败、私聊或其他平台时，只发送普通提醒文本（不 @全体成员）。
- 同一会话（群）成功发送后冷却 120 秒，期间重复触发只回复剩余冷却秒数，避免刷屏和滥用 @全体。
- 提醒文案：`【暴风雪预警】 已触发暴风雪提醒：暴风雪可能临近或已经开始。（群成员手动触发，非官方自动检测，请以游戏内实际情况为准）`
- 任何群成员都可以触发，不需要管理员权限；可在游戏内广播或地图出现暴风雪征兆时使用，也欢迎按实际体验调整文案。
- **临时功能提示**：暴风雪提醒是过渡性功能（官方 API 暂无暴风雪端点），指令名、文案、冷却时间、权限策略等后续可能根据游戏机制或实际使用情况调整、替换或移除。

### 自定义物品别名（无需重建索引）

在 AstrBot 插件数据目录（通常是 `data/plugin_data/astrbot_plugin_stalzone/`）新建 `item_aliases.json`：

```json
{
  "wg53": ["核弹", "Atom", "原子弹"],
  "vjr1n": ["AK74", "AK-74"]
}
```

键是物品 ID（用 `/sz 物品 原子` 可看到），值是别名数组。别名不区分大小写，空格和连字符会归一化；保存后在 WebUI 重载插件即可生效。别名只在本机生效，不会修改或重写 `item_index.json`。可参考 [`docs/item_aliases.example.json`](docs/item_aliases.example.json)。

也可以直接用管理员/群主/群管命令维护，不需要手改 JSON：`/sz 起别名 <物品/ID> <别名>` 追加别名，`/sz 别名列表 <物品/ID>` 查看，`/sz 删除别名 <物品/ID> <别名>` 删除；`/sz 改名 <物品/ID> <新名称>` 修改显示名并把旧名保留为别名。`/sz 别名列表` 会同时列出插件内置的社区别名（如 钢刺球 → 钢刺猬/钢铁刺猬、岩浆 → 熔岩、火龙探测器 → 厄尔布鲁士探测器）和本地自定义别名。显示名写入 `item_name_overrides.json`，别名写入 `item_aliases.json`，两者都会在官方索引更新时保留。

名称表还会在数据目录生成 `item_name_defaults.json` 作为同步基线：新版本里作者修正了某个默认译名时，未被用户改过的条目会自动跟进；用户改过/重命名过的条目、以及所有别名不会被覆盖。新物品加入后，更新插件即可显示新译名，运行 `/sz 检查` 会把它们补进名称表。首次建立基线的用户，旧表中与当前默认值不同的条目会被当作自定义保留。

平衡公告、新物品/神器和新图标的维护流程见 [`docs/maintenance.md`](docs/maintenance.md)。

**认证方式**：使用 `Client-Id` + `Client-Secret` 请求头，不需要 OAuth 用户授权。角色列表、好友列表、战队成员列表属于 UserAuth 端点，本插件不提供。

> [!WARNING]
> 如果使用演示环境 `dapi.stalzone.com`，角色资料和行动记录可能没有数据；这是演示数据不完整，不是插件解析失败。正式使用请切换到生产环境并填写已获批凭证。

## 部署

### 安装插件

推荐在插件市场或 [最新 Release](https://github.com/sakura426649/astrbot_plugin_stalzone/releases/latest) 导入 `astrbot_plugin_stalzone.zip`；发布包已控制在 16 MiB 内。开发时可克隆仓库：

```bash
# 在 AstrBot 的 data/plugins 目录下
git clone git@github.com:sakura426649/astrbot_plugin_stalzone.git
cd astrbot_plugin_stalzone
pip install -r requirements.txt
```

### 图标扩展（可选）

如果是从 GitHub 安装，直接下载 [`astrbot_plugin_stalzone_full.zip`](https://github.com/sakura426649/astrbot_plugin_stalzone/releases/latest/download/astrbot_plugin_stalzone_full.zip) 即可，已经包含全部 2,670 个图标。

插件市场的小包只内置 **840 个常用物品图标**，避免超过市场的 16 MiB 限制。使用小包又想要完整图标时，可以从独立的 [`icons-full` 分支](https://github.com/sakura426649/astrbot_plugin_stalzone/tree/icons-full/item_icons) 下载：

1. 打开 [`item_icons/` 文件夹](https://github.com/sakura426649/astrbot_plugin_stalzone/tree/icons-full/item_icons)，或直接下载 [icons-full 分支 ZIP](https://github.com/sakura426649/astrbot_plugin_stalzone/archive/refs/heads/icons-full.zip)；
2. 解压后只取 `astrbot_plugin_stalzone-icons-full/item_icons/`；
3. 把整个 `item_icons/` 放到 AstrBot 插件数据目录：

```text
data/plugin_data/astrbot_plugin_stalzone/item_icons/<物品ID>.png
```

4. 在 WebUI 重载插件。

Windows 下同样放在 `AstrBot/data/plugin_data/astrbot_plugin_stalzone/item_icons/`。未安装完整图标时，缺失图标会尝试 CDN 懒加载；若仍无图会显示「暂无图标」。

`icons-full` 分支包含完整图标和预览图；市场包按分类打包 840 个常用图标，保证能从源码归档正常构建。

插件**不内置中文字体**（会明显增大安装包；市场小包需控制在 16 MiB 内，包内只带 Playfair Display Italic 署名体）。AstrBot 官方镜像通常已带 `/usr/share/fonts/astrbot/NotoSansSC-VF.ttf`，插件会自动扫描该目录及 Noto CJK、文泉驿等常见路径；也可以把字体放到任意位置后在配置 `font_path` 填写绝对路径，或设置环境变量 `STALZONE_FONT_PATH`。可变字体（如 `NotoSansSC-VF.ttf`）会自动固定到 **Regular 400**，避免默认 Thin/Light 字重导致文字过细；如果字体文件本身是静态 Thin，请改用 Regular 文件。

Linux 容器如果缺少中文字体，安装 Noto CJK：

```bash
apt-get update && apt-get install -y fonts-noto-cjk
```

然后在 AstrBot WebUI 重载插件，填写配置。首次发 `/sz help` 会生成帮助图并缓存。

### Docker

假设容器名为 `astrbot`，数据目录挂载到 `/AstrBot/data`：

```bash
docker cp astrbot_plugin_stalzone astrbot:/AstrBot/data/plugins/
docker exec -it astrbot pip install -r /AstrBot/data/plugins/astrbot_plugin_stalzone/requirements.txt
docker restart astrbot
```

如果 WebUI 已显示插件但启动报 `ModuleNotFoundError: httpx`，按上面的 `docker exec` 命令在容器内手动安装依赖。

### 国内网络

如果 pip 指向阿里云内网镜像导致找不到新版 `httpx`，改用公网镜像：

```bash
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
# 或
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## 数据与缓存

- **实时数据**：拍卖、风暴、玩家、战队、行动记录、区服全部来自官方 API，不写入知识库。
- **静态数据**：物品索引、物品详情、常用图标和 2023–2026 平衡公告、2026-12-02 完整补丁随插件打包；完整 2,670 图标保留在 GitHub 仓库 `item_icons/`，可按需手动安装，离线可查。
- **第三方数据**：Lunar 用于玩家资料 K/D/KDA 补充，并在官方拍卖历史为空/400 时提供成交缓存兜底（卡面标注「Lunar 第三方成交缓存」）；SC CORE 只用于官方历史翻页失效时的旧成交补全；两者都会在输出中标注来源。
- **性能**：物品搜索使用别名缓存和模糊匹配预筛；搜索、图片渲染和 base64 编码在线程池执行；官方 API 复用同一个 `httpx.AsyncClient` 连接池。
- **API 缓存、重试与并发**：普通拍卖在售/成交缓存 20 秒，风暴状态缓存 10 秒；429/5xx/超时最多重试 2 次并指数退避；同一时刻最多 6 个查询进入 API 处理；同一群默认 1 秒查询冷却。带日期的历史查询不缓存，保证翻页结果准确。
- **缓存上限**：候选按群/会话保存 10 分钟，最多 200 个会话；SC CORE 物品键最多 4096 条；物品图标超过 30 天清理；临时卡片图超过 24 小时清理；帮助图只保留当前版本/区服/环境的一份。
- **更新不会覆盖的本地数据**：运行时 `item_index.json`、`item_name_overrides.json`、`item_aliases.json`、`price_watch.json`、`emission_auto_state.json`、`background_crops.json`、上传背景、下载图标、`item_db_backups/` 和 `update_backups/` 都在插件数据目录；插件包内的 `item_details.json`、`balance_history.json`、`translations/zh_items.json`、`arsenal_items.json`、`assets/` 属于作者维护数据，升级会覆盖，请勿直接修改。

> 实时价格和排行榜会随时变化，历史查询结果可能受官方 API 可查范围限制；以游戏内实际数据为准。

## 项目结构

```text
astrbot_plugin_stalzone/
├── main.py                  # AstrBot 入口：指令解析、API 编排、回复发送
├── api_client.py            # httpx.AsyncClient 封装、认证、超时与错误分类
├── formatters.py            # 文本与共享视图模型
├── image_renderer.py        # Pillow 卡片渲染
├── command_parser.py        # /sz 指令与别名解析
├── item_index.py            # 中/英/俄物品名 → item_id
├── item_index.json          # 2,684 件物品索引（2,415 官方 + 269 补充）
├── item_details.json        # 2,316 件物品属性/描述（1,645 件含官方属性）
├── item_icons/              # 864 个图标文件（按分类打包 840 个）
├── translations/zh_items.json  # 官方物品库的中文名 overlay
├── roadmap.json             # 赛季活动时间轴数据（/sz 千里眼）
├── balance_history.py       # 官方平衡公告索引
├── season_pass.py           # 通行证计算
├── pda_format.py            # PDA §颜色/渐变解析
├── lunar_client.py          # Lunar 第三方战报（可选）
├── sc_core_client.py        # SC CORE 第三方历史补全（可选）
├── assets/                  # 壁纸、署名字体、阵营徽记
├── docs/                    # 文档（预览图在 icons-full 分支）
├── tools/build_package.py   # 16 MiB 插件包构建（可选图标扩展包）
├── tools/sync_official_items.py  # 官方物品库 → item_index.json
├── tools/fetch_official_database.py  # 下载官方物品/图标快照
├── tests/                   # 单元测试与集成测试
├── _conf_schema.json
├── metadata.yaml
└── requirements.txt
```

## 开发与测试

测试不需要真实 API 凭证，使用 mock HTTP 与 AstrBot stub；Windows 下会额外跑 22 张主要卡片的视觉快照（Linux 自动跳过）：

```bash
python -m unittest discover -s tests -v
```

当前测试覆盖 API 客户端、熔断与诊断、格式化、物品索引、官方数据库同步、神器估价、PDA 富文本、图片渲染与视觉快照、候选卡、区服参数、缓存与主流程，共 **328 个测试**；GitHub Actions 在 Windows / Linux、Python 3.10 / 3.12 上自动跑测试，并执行覆盖率门槛（当前 80%，门槛 75%）。官方物品库的更新流程见 [`docs/official-item-database.md`](docs/official-item-database.md)。

演示服冒烟测试（需要演示应用凭证）：

```powershell
$env:SZ_CID="你的演示 Client-Id"
$env:SZ_SECRET="你的演示 Client-Secret"
python tests/demo_smoke.py
```

开发约定：

- 只使用 `httpx` / `aiohttp` 等异步 HTTP 客户端，不使用 `requests`。
- 图片渲染、搜索和编码等 CPU 操作放入线程池，避免阻塞 AstrBot 事件循环。
- 凭证只从配置读取，不写死、不打印、不提交。
- 修改图片布局后同时更新 `tests/snapshots/`；README 预览图从 `icons-full` 分支读取。

默认分支为 **master**，Pull Request 也请提交到 `master`。

## 常见问题

| 现象 | 排查 |
| --- | --- |
| 提示“未配置 Client-Id / Client-Secret” | WebUI 插件配置未填，或保存后未重载插件 |
| 401 / 403 | 应用未获批、凭证错误，或用演示凭证访问生产 |
| 演示有数据、生产为空 | 检查 `region`；再确认物品/角色是否属于该区服 |
| 400 | 物品 ID 无效、物品不可交易、角色名格式不对 |
| 404 | 角色名/物品 ID 不存在；演示服部分资料本身没有数据 |
| 429 | 官方 API 频率限制；稍后重试，不要连续刷 |
| 图片没有发送 | 确认 Pillow 已安装、存在中文字体；可先设 `render_mode=text` 验证 |
| Linux 中文变方框 | 插件会自动扫描 `/usr/share/fonts/astrbot/NotoSansSC-VF.ttf`、Noto CJK 和文泉驿；仍找不到时在 `font_path` 指定字体文件，或安装 `fonts-noto-cjk` |
| `sz ...` 不触发 | `sz` 后必须有空格；也可以直接用 `/sz ...` |
| HQ PvP 分对不上 | HQ 页面显示的是其自身缓存分；插件只按实时官方统计计算并标注公式 |
| 历史成交查不到 | 官方只保留有限历史；插件会标注 SC CORE 存档起点，不能保证更早数据 |

## 数据来源与致谢

| 来源 | 用途 |
| --- | --- |
| [STALZONE 官方 API](https://eapi.stalzone.com/reference) | 拍卖、风暴、玩家、战队、行动记录、区服 |
| [EXBO 官方物品库](https://github.com/EXBO-Studio/stalzone-database) | 物品 ID、英文/俄文名、品质色、类别、官方图标 |
| [STALZONE WIKI](https://stalzone.wiki/) | 物品属性与详情补充 |
| 社区汉化 `zh.lang` | 物品中文名（玩家社区维护，非官方；官方不支持中文） |
| [StalzoneHQ](https://stalzonehq.com/) | 阵营图标与开放世界 PvP 公式参考 |
| [Lunar Zone](https://lunar-zone.com/) | 可选的第三方战队战报 K/D/KDA |
| [SC CORE](https://sccore.ru/) | 可选的第三方成交历史补全 |
| [AstrBot](https://github.com/AstrBotDevs/AstrBot) | 插件运行框架 |

物品 ID、英文/俄文名、品质色、类别、图标和属性/描述来自 [EXBO 官方物品库](https://github.com/EXBO-Studio/stalzone-database)，随游戏版本更新（当前快照 2026-12-09）。中文名来自玩家社区维护的 `zh.lang` 汉化文件与人工校对（**非官方**；游戏官方不支持中文，翻译可能滞后于新物品）；源码默认表在 `translations/zh_items.json`，玩家可在数据目录 `item_name_overrides.json` 中直接覆盖。平衡历史来自官方 Steam 公告。Playfair Display Italic 字体按 SIL Open Font License 1.1 随包分发，许可证见 `assets/PlayfairDisplay-OFL.txt`。

> 本项目是非官方工具，与 EXBO / STALZONE 没有隶属关系。游戏名称、图标和数据的版权归各自权利人所有；第三方数据仅作补充并在输出中标注。

## Roadmap

| 方向 | 说明 | 状态 |
| --- | --- | --- |
| 拍卖短 TTL 缓存 | 降低重复查询的 API 压力与 429 风险 | 计划中 |
| 更多卡片主题 | 为不同群提供可切换的视觉样式 | 计划中 |
| 配装分享/导入 | 把候选与物品组合成可分享的配装卡 | 讨论中 |
| 可观测性 | 更细的请求耗时、缓存命中和失败日志 | 持续 |

## 贡献

欢迎提交 Issue 和 Pull Request。

- **Bug**：附上插件版本、AstrBot 版本、区服、复现指令和脱敏日志。
- **功能建议**：说明使用场景、期望输出和与现有指令的关系。
- **PR**：目标分支为 `master`；提交前运行 `python -m unittest discover -s tests`，并同步更新 README / 预览图。
- **安全**：不要在 Issue、PR、截图或日志中暴露 `Client-Id` / `Client-Secret`。

如果这个插件对你有帮助，欢迎点一个 Star。
