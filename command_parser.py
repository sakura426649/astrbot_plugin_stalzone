"""Command parsing helpers kept separate from AstrBot for easy testing."""

from __future__ import annotations

import re

COMMAND_PREFIX_RE = re.compile(r"^[/!！.#]+\s*")
COMMAND_NAME_RE = re.compile(r"^(?:sz|stalzone)(?:@\S+)?(?:\s+|$)", re.IGNORECASE)
# Some AstrBot adapters/plugins append a message-id marker to every incoming
# message, e.g. `sz fb [msg_id:01H...]`.  It is transport metadata, not user
# input, and must not become an item name or an emission region.
MSG_ID_MARKER_RE = re.compile(
    r"\s*\[\s*msg[_-]?id\s*[:=]\s*[^\[\]]*\]\s*$", re.IGNORECASE
)
MSG_ID_MARKER_ANY_RE = re.compile(
    r"\s*\[\s*msg[_-]?id\s*[:=]\s*[^\[\]]*\]\s*", re.IGNORECASE
)


def strip_message_id_marker(text: str) -> str:
    """Remove a trailing transport message-id marker from user text."""
    value = MSG_ID_MARKER_RE.sub("", str(text or "")).strip()
    if MSG_ID_MARKER_ANY_RE.search(value):
        value = MSG_ID_MARKER_ANY_RE.sub(" ", value)
        value = " ".join(value.split())
    return value

ALIASES = {
    "help": "help",
    "帮助": "help",
    "?": "help",
    "auction": "auction",
    "ah": "auction",
    "market": "auction",
    "市场": "auction",
    "拍卖": "auction",
    "拍卖行": "auction",
    "交易": "auction",
    "交易场": "auction",
    "交易行": "auction",
    "拍卖历史": "auction_history",
    "历史成交": "auction_history",
    "成交历史": "auction_history",
    "history": "auction_history",
    "arsenal": "arsenal",
    "军械库": "arsenal",
    "阿森纳": "arsenal",
    "roadmap": "roadmap",
    "千里眼": "roadmap",
    "clairvoyance": "roadmap",
    "时间轴": "roadmap",
    "赛季活动": "roadmap",
    "effect": "effect",
    "effects": "effect",
    "debuff": "effect",
    "debuffs": "effect",
    "效果": "effect",
    "负面效果": "effect",
    "状态效果": "effect",
    "emission": "emission",
    "em": "emission",
    "fb": "emission",
    "风暴": "emission",
    "爆发": "emission",
    "辐射": "emission",
    "暴风雪": "blizzard",
    "暴风雪确认": "blizzard_confirm",
    "暴风雪提醒": "blizzard_confirm",
    "暴风雪预警": "blizzard_confirm",
    "blizzard": "blizzard",
    "snowstorm": "blizzard",
    "估价": "appraisal",
    "估值": "appraisal",
    "查价": "appraisal",
    "appraise": "appraisal",
    "appraisal": "appraisal",
    "price": "appraisal",
    "关注": "watch",
    "价格关注": "watch",
    "降价提醒": "watch",
    "watch": "watch",
    "关注列表": "watch_list",
    "watch_list": "watch_list",
    "取消关注": "watch_cancel",
    "watch_cancel": "watch_cancel",
    "player": "player",
    "profile": "player",
    "p": "player",
    "资料": "player",
    "角色": "player",
    "玩家": "player",
    "clan": "clan",
    "战队": "clan",
    "clans": "clans",
    "战队列表": "clans",
    "item": "item",
    "物品": "item",
    "icon": "icon",
    "item_icon": "icon",
    "图标": "icon",
    "图像": "icon",
    "图例": "icon",
    "起别名": "alias_add",
    "添加别名": "alias_add",
    "addalias": "alias_add",
    "alias": "alias_add",
    "alias_add": "alias_add",
    "改名": "item_rename",
    "重命名": "item_rename",
    "rename": "item_rename",
    "item_rename": "item_rename",
    "别名列表": "alias_list",
    "aliases": "alias_list",
    "alias_list": "alias_list",
    "删除别名": "alias_remove",
    "delalias": "alias_remove",
    "removealias": "alias_remove",
    "alias_remove": "alias_remove",
    "balance": "balance",
    "changes": "balance",
    "adjust": "balance",
    "调整": "balance",
    "调整历史": "balance",
    "改动": "balance",
    "平衡": "balance",
    "平衡历史": "balance",
    "pass": "pass",
    "seasonpass": "pass",
    "season_pass": "pass",
    "通行证": "pass",
    "赛季通行证": "pass",
    "通行证计算": "pass",
    "通行证计算器": "pass",
    "通行证等级计算": "pass",
    "通行证等级预测": "pass",
    "通行证预测": "pass",
    "regions": "regions",
    "region": "regions",
    "区服": "regions",
    "operations": "operations",
    "ops": "operations",
    "行动": "operations",
    "行动记录": "operations",
    "diag": "diag",
    "diagnostic": "diag",
    "诊断": "diag",
    "状态": "diag",
    "运行状态": "diag",
    "candidate": "candidate",
    "候选": "candidate",
    "update": "update",
    "upgrade": "update",
    "更新": "update",
    "升级": "update",
    "插件更新": "update",
    "更新插件": "update",
    "插件升级": "update",
    "自动更新": "auto_update",
    "auto_update": "auto_update",
    "autoupdate": "auto_update",
    "version": "check_version",
    "check": "check_version",
    "check_version": "check_version",
    "版本": "check_version",
    "检查版本": "check_version",
    "检查更新": "check_version",
    "检查": "item_db",
    "物品库": "item_db",
    "物品库检查": "item_db",
    "物品库更新": "item_db",
    "itemdb": "item_db",
    "item_db": "item_db",
    "checkdb": "item_db",
    "update_db": "item_db",
    "风暴订阅": "emission_subscribe",
    "订阅风暴": "emission_subscribe",
    "风暴提醒": "alert",
    "区服切换": "set_region",
    "默认区服": "set_region",
    "拍卖显示模式": "auction_mode",
    "显示模式": "auction_mode",
    "超时设置": "api_timeout",
    "设置超时": "api_timeout",
    "api_timeout": "api_timeout",
    "timeout": "api_timeout",
}


def parse_command(message: str | None) -> tuple[str, str]:
    """Return ``(subcommand, argument)`` from a raw QQ message.

    Handles both possible AstrBot behaviours: the message may include the
    command name (``/sz auction y1q9``) or only the arguments (``auction y1q9``).
    """
    text = (message or "").strip()
    text = strip_message_id_marker(text)
    text = COMMAND_PREFIX_RE.sub("", text)
    text = COMMAND_NAME_RE.sub("", text).strip()
    if not text:
        return "", ""
    parts = text.split(maxsplit=1)
    sub = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    return ALIASES.get(sub, sub), arg
