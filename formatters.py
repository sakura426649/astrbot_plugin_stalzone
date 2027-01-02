"""Plain-text formatters for QQ group replies.

The layout is deliberately "card-like" but still plain text: a title, a
subtitle, section headings and short rows.  It renders well in QQ on both
desktop and mobile, and the same text can be fed to the optional Pillow
image renderer without parsing Markdown.
"""

from __future__ import annotations

import re
from datetime import date as date_cls
from datetime import datetime, time as time_cls, timedelta, timezone
from typing import Any

MAX_LINES = 5
SEP = "━━━━━━━━━━━━━━━━━━"
QUALITY_NAMES = {
    0: ("常见", "白"),
    1: ("罕见", "绿"),
    2: ("特殊", "蓝"),
    3: ("稀有", "粉"),
    4: ("独特", "红"),
    5: ("传奇", "金"),
}
QUALITY_ALIASES = {
    "常见": 0, "白": 0, "白色": 0, "common": 0, "white": 0,
    "罕见": 1, "绿": 1, "绿色": 1, "uncommon": 1, "green": 1,
    "特殊": 2, "蓝": 2, "蓝色": 2, "special": 2, "blue": 2,
    "稀有": 3, "粉": 3, "粉色": 3, "rare": 3, "pink": 3,
    "独特": 4, "红": 4, "红色": 4, "unique": 4, "red": 4,
    "传奇": 5, "金": 5, "金色": 5, "legendary": 5, "gold": 5,
}
CST = timezone(timedelta(hours=8))
UTC_NOTE = "时间为 UTC+8（北京时间）"

STAT_LABELS = {
    "level": "等级",
    "character_level": "角色等级",
    "playtime": "游戏时长",
    "kil": "击杀（kil）",
    "ast": "助攻",
    "dea": "总死亡",
    "bul-dea": "子弹死亡（含团竞）",
    "exp-dea": "爆炸死亡",
    "ble-to-dea": "流血死亡",
    "mel-dea": "近战死亡",
    "melee-dea": "近战死亡",
    "npc-kil": "NPC 击杀",
    "mut-kil": "变异体击杀",
    "kills-ops": "行动击杀",
    "kills-bf": "团竞击杀",
    "pres-kills": "Preset 击杀",
    "deaths-bf": "团竞死亡",
    "pres-deaths": "Preset 死亡",
    "won-bf": "团竞胜场",
    "lost-bf": "团竞败场",
    "completed-ops": "完成行动",
    "exp-kil": "爆炸击杀",
    "total_kills": "总击杀",
    "total_deaths": "总死亡",
    "total_assists": "总助攻",
    "total_score": "战斗分",
    "combat_score": "战斗分",
    "battle_score": "战斗分",
    "score": "战斗分",
    "rating": "评分",
    "kda": "KDA",
    "assists": "助攻",
    "winrate": "胜率",
    "matches_count": "场次",
    "matches": "场次",
    "completed-ops": "完成行动",
    "played_time": "游戏时长",
    "play_time": "游戏时长",
    "kills": "击杀",
    "deaths": "死亡",
    "kd": "K/D",
    "kdr": "K/D",
    "wins": "胜场",
    "losses": "败场",
    "matches": "场次",
    "completed-ops": "完成行动",
    "achievements": "成就",
    "reputation": "声望",
}

ALLIANCE_LABELS = {
    "duty": "纪律",
    "freedom": "自由",
    "covenant": "契约",
    "frontier": "边境",
    "mercenary": "佣兵",
    "mercenaries": "佣兵",
    "merc": "佣兵",
    "mercs": "佣兵",
    "rise": "崛起",
    "stalkers": "潜行者",
    "stalker": "潜行者",
    "loners": "潜行者",
    "bandits": "强盗",
    "bandit": "强盗",
}

STATUS_LABELS = {
    "online": "在线",
    "offline": "离线",
    "in_game": "游戏中",
}

ITEM_STAT_CN = {
    "Vitality": "生命",
    "Health": "生命",
    "Stamina": "耐力",
    "Stamina recovery": "耐力恢复",
    "Stamina regeneration": "耐力再生",
    "Health regeneration": "生命恢复",
    "Healing effectiveness": "治疗效率",
    "Periodic healing": "周期性治疗",
    "Radiation": "辐射",
    "Radiation protection": "辐射防护",
    "Temperature": "温度",
    "Thermal protection": "高温防护",
    "Biological infection": "生物感染",
    "Bioinfection protection": "生物感染防护",
    "Psyonics": "精神辐射",
    "Psy-emissions": "精神辐射",
    "Psy-emission protection": "精神辐射防护",
    "Psy-Emission protection": "精神辐射防护",
    "Bleeding": "流血",
    "Bleeding protection": "流血防护",
    "Frost": "寒冷",
    "Frost Protection": "防寒",
    "Burning": "燃烧",
    "Bullet resistance": "子弹防护",
    "Explosion protection": "爆炸防护",
    "Laceration protection": "撕裂防护",
    "Electricity resistance": "电抗性",
    "Resistance to electricity": "电抗性",
    "Fire resistance": "火抗性",
    "Resistance to fire": "火抗性",
    "Chemical resistance": "化学抗性",
    "Resistance to chemicals": "化学抗性",
    "Reaction to laceration": "撕裂反应",
    "Reaction to burns": "燃烧反应",
    "Reaction to electricity": "电反应",
    "Reaction to chemical burns": "化学灼烧反应",
    "Ergonomics": "人体工学",
    "Attack Speed": "攻击速度",
    "Penetration": "穿透",
    "Chance for a deep wound": "深度伤口概率",
    "Maximum damage": "最高伤害",
    "Magazine size": "弹匣容量",
    "Magazine size:": "弹匣容量",
    "Full reload": "完整换弹",
    "Reloading one round": "单发装填",
    "Additional magazine size": "附加弹匣容量",
    "Weapon reach": "武器攻击距离",
    "Damage modifier on mutants": "对变异体伤害",
    "Limb damage modifier": "四肢伤害倍率",
    "Damage to structures": "对建筑伤害",
    "Explosion damage": "爆炸伤害",
    "Frost damage": "寒冷伤害",
    "Laceration damage": "撕裂伤害",
    "Chemical damage": "化学伤害",
    "Electric damage": "电伤害",
    "Fire damage": "火焰伤害",
    "Absolute damage": "绝对伤害",
    "Damage at center": "中心伤害",
    "Damage range": "伤害范围",
    "Earnings from events": "活动收益",
    "Condition": "状态",
    "Inner protection": "内部防护",
    "Effectiveness": "效率",
    "Capacity": "容量",
    "Number of projectiles": "弹丸数量",
    "Duration": "持续时间",
    "Usage time": "使用时间",
    "Fuse time": "引信时间",
    "Time until detonation": "引爆时间",
    "Time until activation": "激活时间",
    "Max. blindness duration": "最大致盲时间",
    "Scanning angle": "扫描角度",
    "Passive range": "被动范围",
    "Active range": "主动范围",
    "Charge": "充能",
    "Movement speed": "移动速度",
    "Running speed": "奔跑速度",
    "Carry weight": "负重",
    "Recoil": "后坐力",
    "Sway": "晃动",
    "Stability": "稳定性",
    "Stabilization": "稳定化",
    "Stopping protection": "稳定性",
    "Aim speed": "瞄准速度",
    "Draw speed": "拔枪速度",
    "Recoil buildup": "后坐力增长",
    "Damage absorption": "伤害吸收",
    "Poison": "中毒",
    "Speed": "速度",
    "Damage": "伤害",
    "Rate of fire": "射速",
    "Magazine capacity": "弹匣容量",
    "Maximum distance": "最大射程",
    "Weight": "重量",
    "Durability": "耐久",
    "Max. durability": "最大耐久",
    "Spread": "散布",
    "Hip-fire spread": "腰射散布",
    "Vertical recoil": "垂直后坐力",
    "Horizontal recoil": "水平后坐力",
    "Reload": "换弹时间",
    "Tactical reload": "战术换弹时间",
    "Tactical Reload": "战术换弹时间",
    "Draw time": "拔枪时间",
    "Aiming time": "瞄准时间",
    "Aiming Movement Speed": "瞄准时移动速度",
    "Weapon ergonomics": "人体工学",
    "Ammo type": "弹药类型",
    "Type": "槽位",
    "Size": "尺寸",
    "Class": "类别",
    "Rank": "等级",
    "Armor-penetration": "穿甲",
    "Stopping power": "停止作用",
    "Plate penetration": "护甲板穿透",
    "Plate durability damage": "护甲板耐久伤害",
    "Additional stats": "附加属性",
    "Triggers when": "触发条件",
    "Reduces damage by": "减伤",
    "Charge required to activate": "激活所需充能",
    "Base selling price": "基础售价",
    "Effect priority": "效果优先级",
    "Purpose": "用途",
    "Common": "研究进度",
    "Freshness": "新鲜度",
    "Max. charge": "最大充能",
    "Uses remaining": "剩余使用次数",
    "Magnification": "倍率",
    "Minimum damage": "最低伤害",
    "Range": "范围",
    "Energy": "电量",
    "Instant healing": "即时治疗",
    "Psy-emission resistance": "精神辐射抗性",
    "Radiation resistance": "辐射抗性",
    "Target": "目标",
    "Effect duration": "效果持续时间",
    "Thermal resistance": "高温抗性",
    "Bioinfection resistance": "生物感染抗性",
    "Maximum weight": "最大重量",
    "Reliability": "可靠性",
    "Remaining time of existence": "剩余存在时间",
    "Durability loss on failure": "失败耐久损失",
    "Bleeding resistance": "流血抗性",
    "Scan range": "扫描范围",
    "Energy consumption": "电量消耗",
    "Priority": "优先级",
    "Weapon Ergonomics": "人体工学",
    "Distance": "距离",
    "Frost resistance": "寒冷抗性",
    "Bleeding Protection": "流血防护",
    "Fall damage reduction": "坠落伤害减免",
    "Full Charge Time": "满充时间",
    "Periodic damage": "周期性伤害",
}

ARTEFACT_STAT_CN = {
    "Reload": "充能时间",
}

BALANCE_STAT_CN = {
    key.casefold(): value for key, value in ITEM_STAT_CN.items()
}
BALANCE_STAT_CN.update(
    {
        "speed": "移动速度",
        "additional speed": "附加移动速度",
        "bonus speed": "额外移动速度",
        "bonus properties": "额外属性",
        "additional properties": "附加属性",
        "main properties": "主属性",
        "new property added": "新增属性",
        "psy-emission": "精神辐射",
        "psy-emissions": "精神辐射",
        "psy-emission resistance": "精神辐射抗性",
        "psy-emissions resistance": "精神辐射抗性",
        "frost resistance": "寒冷抗性",
        "thermal resistance": "高温抗性",
        "bioinfection resistance": "生物感染抗性",
        "biological infection resistance": "生物感染抗性",
        "bleeding resistance": "流血抗性",
        "radiation resistance": "辐射抗性",
        "instant healing": "即时治疗",
        "type": "类型",
        "weak": "弱",
        "standard": "标准",
        "minimum damage": "最低伤害",
        "maximum damage": "最高伤害",
        "headshot damage": "爆头伤害",
        "limb damage": "四肢伤害",
        "minimum damage distance": "最小伤害距离",
        "maximum damage distance": "最大伤害距离",
        "speed during aiming": "瞄准时移动速度",
        "recoil increase": "后坐力增长",
        "first shot recoil multiplier": "首发后坐力倍率",
        "stamina to base stats": "基础耐力",
        "bleed": "流血",
        "extra property": "额外属性",
        "additional property": "附加属性",
    }
)
BALANCE_PREFIX_CN = {
    "added": "新增",
    "removed": "移除",
    "increased": "提高",
    "reduced": "降低",
    "changed": "调整",
}
BALANCE_VALUE_CN = {
    "Weak": "弱",
    "Standard": "标准",
    "Strong": "强",
    "High": "高",
    "Medium": "中",
    "Low": "低",
}
BALANCE_PHRASE_CN = {
    "replaced with": "替换为",
    "new property added": "新增属性",
    "additional properties": "附加属性",
    "bonus properties": "额外属性",
    "main properties": "主属性",
}


def _balance_values(text: str) -> str:
    value = text
    for source, target in BALANCE_VALUE_CN.items():
        value = re.sub(
            r"(?<![A-Za-z])" + re.escape(source) + r"(?![A-Za-z])",
            target,
            value,
        )
    return value


def _balance_fragments(text: str) -> str:
    """Translate known stat/phrase fragments inside mixed values."""
    value = _balance_values(text)
    translations = {**BALANCE_STAT_CN, **BALANCE_PHRASE_CN}
    for source in sorted(translations, key=len, reverse=True):
        value = re.sub(
            r"(?<![A-Za-z])" + re.escape(source) + r"(?![A-Za-z])",
            translations[source],
            value,
            flags=re.IGNORECASE,
        )
    return value.replace(": ", "：").replace(":", "：")


def _balance_change_text(text: str) -> str:
    """Translate the label of an official English balance line.

    Numbers, arrows and unknown labels stay verbatim so the card still matches
    the official patch note.
    """
    value = str(text or "").strip().strip("|").strip()
    if not value:
        return value
    bare = value.rstrip(":：").strip()
    direct = BALANCE_STAT_CN.get(bare.casefold())
    if direct:
        if bare.casefold() in {"bonus properties", "additional properties", "main properties"}:
            return f"{direct}："
        return _balance_fragments(direct)

    label_match = re.match(
        r"^(?P<label>[A-Za-z][A-Za-z .'’()/+-]*?)\s*[:：]\s*(?P<value>.+)$",
        value,
    )
    if label_match:
        label = label_match.group("label").strip()
        prefix = ""
        folded = label.casefold()
        for source, target in BALANCE_PREFIX_CN.items():
            if folded.startswith(source + " "):
                prefix = target
                label = label[len(source) + 1 :].strip()
                break
        translated = BALANCE_STAT_CN.get(label.casefold())
        if translated:
            rest = _balance_fragments(label_match.group("value").strip())
            return f"{prefix}{translated}：{rest}"

    for source in sorted(BALANCE_STAT_CN, key=len, reverse=True):
        match = re.match(
            r"^" + re.escape(source) + r"\s+(.+)$", value, re.IGNORECASE
        )
        if match:
            return _balance_fragments(
                f"{BALANCE_STAT_CN[source]} {match.group(1)}"
            )
    return _balance_fragments(value)


def _balance_dedupe_key(text: str) -> str:
    return re.sub(r"[\s:：,，;；。]", "", str(text or ""))


def _clean_patch_title(title: str) -> str:
    value = re.sub(
        r"\s*\[?\d{1,4}[./-]\d{1,2}[./-]\d{2,4}\]?\s*$", "", str(title or "")
    ).strip()
    return value or str(title or "").strip()


def _item_stat_label(label: str, category: str = "") -> str:
    if category.startswith("artefact"):
        value = ARTEFACT_STAT_CN.get(label)
        if value:
            return value
    return ITEM_STAT_CN.get(label, label)


def _safe_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("_", "")
        if cleaned.lstrip("-").isdigit():
            return int(cleaned)
    return None


def _money(value: Any) -> str:
    number = _safe_int(value)
    return "未知" if number is None else f"{number:,} 卢布"


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_auction_time(value: Any) -> datetime | None:
    """Public UTC timestamp parser used by the dated-history paginator."""
    return _parse_dt(value)


def _fmt_dt(value: Any, *, with_year: bool = False) -> str:
    dt = _parse_dt(value)
    if dt is None:
        return "未知"
    fmt = "%Y-%m-%d %H:%M" if with_year else "%m-%d %H:%M"
    return f"{dt.astimezone(CST).strftime(fmt)} UTC+8"


def _remaining(value: Any, now: datetime | None = None) -> str:
    dt = _parse_dt(value)
    if dt is None:
        return "剩余时间未知"
    now = now or datetime.now(timezone.utc)
    seconds = (dt - now).total_seconds()
    if seconds <= 0:
        return "已结束"
    if seconds >= 86400:
        return f"剩 {int(seconds // 86400)} 天"
    if seconds >= 3600:
        return f"剩 {int(seconds // 3600)} 小时"
    return f"剩 {max(1, int(seconds // 60))} 分钟"


def _quality_of(lot: dict[str, Any]) -> int | None:
    additional = lot.get("additional")
    if not isinstance(additional, dict):
        return None
    for key in ("qlt", "quality", "itemQuality", "item_quality"):
        value = additional.get(key)
        number = _safe_int(value)
        if number is not None and 0 <= number <= 5:
            return number
        if isinstance(value, str) and value.strip().lower() in QUALITY_ALIASES:
            return QUALITY_ALIASES[value.strip().lower()]
    return None


def _effective_quality(entry: dict[str, Any], non_artifact: bool) -> int | None:
    """Treat missing artifact quality as the in-game default white (qlt 0)."""
    if non_artifact:
        return None
    quality = _quality_of(entry)
    return 0 if quality is None else quality


def auction_quality_of(entry: dict[str, Any]) -> int | None:
    """Artifact quality for pagination; missing qlt counts as white (0)."""
    quality = _quality_of(entry)
    return 0 if quality is None else quality


def _level_of(lot: dict[str, Any]) -> int:
    additional = lot.get("additional")
    if not isinstance(additional, dict):
        return 0
    for key in ("ptn", "level", "upgradeLevel", "upgrade_level", "itemLevel"):
        number = _safe_int(additional.get(key))
        if number is not None and number > 0:
            return number
    return 0


def quality_label(quality: int | None) -> str:
    if quality is None:
        return "品质未标注"
    name, color = QUALITY_NAMES.get(quality, (f"品质{quality}", ""))
    return f"{name}（{color}）" if color else name


def parse_quality_query(argument: str) -> tuple[str, int | None]:
    """Split a trailing quality word from an item query.

    ``/sz 市场 原子 粉`` -> ("原子", 3)
    ``/sz 市场 原子 稀有`` -> ("原子", 3)
    """
    text = str(argument or "").strip()
    if not text:
        return text, None
    parts = text.rsplit(maxsplit=1)
    if len(parts) == 2:
        candidate = parts[1].strip().lower()
        if candidate in QUALITY_ALIASES and parts[0].strip():
            return parts[0].strip(), QUALITY_ALIASES[candidate]
    return text, None


AUCTION_DATE_RE = re.compile(r"^(?:(\d{2}|\d{4})[./])?(\d{1,2})[./](\d{1,2})$")


def parse_auction_date(token: str, *, now: datetime | None = None) -> date_cls | None:
    """Parse ``6.11`` / ``25.6.11`` / ``2025/6/11`` as a calendar date.

    A missing year means the current UTC+8 year.  Invalid calendar days
    simply do not match, so item names containing numbers are left alone.
    """
    match = AUCTION_DATE_RE.match(str(token or "").strip())
    if not match:
        return None
    year_text, month_text, day_text = match.groups()
    local_year = (now or datetime.now(timezone.utc)).astimezone(CST).year
    if year_text is None:
        year = local_year
    else:
        year = int(year_text)
        if len(year_text) == 2:
            year += 2000
    try:
        return date_cls(year, int(month_text), int(day_text))
    except ValueError:
        return None


def auction_day_cutoff(day: date_cls) -> datetime:
    """Return the inclusive end of ``day`` in UTC+8."""
    return datetime.combine(day, time_cls.max, tzinfo=CST)


MODULE_ITEM_ID = "1pyq"
MODULE_CORE_ITEM_ID = "9yow"

# Identified weapon modules are named by three rolled components.  The API
# exposes them as ``additional.attributes`` with definition ids; these are the
# community English names plus concise Chinese labels.
MODULE_AFFIX_NAMES: dict[str, tuple[str, str]] = {
    "ergonomics_pre": ("Comfortable", "舒适"),
    "draw_time_pre": ("Instant", "瞬间"),
    "aiming_speed_modifier_pre": ("Focal", "聚焦"),
    "equipped_speed_modifier_pre": ("Mobile", "机动"),
    "aim_switch_time_pre": ("Vigilant", "警觉"),
    "recoil_pre": ("Vertical", "垂直"),
    "horizontal_recoil_pre": ("Horizontal", "水平"),
    "shoot_factor_decrement_pre": ("Stable", "稳固"),
    "wiggle_pre": ("Harmonious", "和谐"),
    "hip_spread_pre": ("Steady", "稳定"),
    "recoil_gain_pre": ("Smooth", "平滑"),
    "spread_pre": ("Summing", "叠加"),
    "ergonomics_suf": ("Discomfortable", "不适"),
    "draw_time_suf": ("Inert", "迟钝"),
    "aiming_speed_modifier_suf": ("Slow", "缓慢"),
    "equipped_speed_modifier_suf": ("Sluggish", "迟缓"),
    "aim_switch_time_suf": ("Shivering", "颤抖"),
    "recoil_suf": ("Receding", "后退"),
    "horizontal_recoil_suf": ("Shifting", "偏移"),
    "shoot_factor_decrement_suf": ("Unstable", "失稳"),
    "wiggle_suf": ("Shaky", "摇晃"),
    "hip_spread_suf": ("Unsteady", "不稳"),
    "recoil_gain_suf": ("Sharp", "尖锐"),
    "spread_suf": ("Denying", "否定"),
    "inside": ("Compressor", "压缩器"),
    "inside2": ("Decompressor", "减压器"),
    "equalizer_op": ("Headsman", "刽子手"),
    "surge": ("Breacher", "突破者"),
    "berserk": ("Aggressor", "侵略者"),
    "concentration": ("Blighter", "枯萎者"),
    "sadist": ("Hunter", "猎人"),
    "sledgehammer": ("Perforator", "穿孔器"),
    "marksman": ("Sniper", "狙击手"),
    "gyroscope": ("Regulator", "调节器"),
    "acceleration": ("Thermos", "保温瓶"),
    "finish": ("Finisher", "终结者"),
    "ergonomics_aff": ("Biostabilizer", "生物稳定器"),
    "draw_time_aff": ("Extractor", "提取器"),
    "aiming_speed_modifier_aff": ("Operator", "操作器"),
    "equipped_speed_modifier_aff": ("Slider", "滑行器"),
    "aim_switch_time_aff": ("Shooter", "射手"),
    "recoil_aff": ("Holder", "保持器"),
    "horizontal_recoil_aff": ("Fixator", "固定器"),
    "shoot_factor_decrement_aff": ("Suppressor", "抑制器"),
    "wiggle_aff": ("Variator", "变化器"),
    "hip_spread_aff": ("Projector", "投射器"),
    "recoil_gain_aff": ("Sedator", "镇静器"),
    "spread_aff": ("Controller", "控制器"),
    # Older aliases seen in archived auction payloads.
    "supressor": ("Compressor", "压缩器"),
    "decompressor": ("Decompressor", "减压器"),
    "executioner": ("Headsman", "刽子手"),
    "punch": ("Breacher", "突破者"),
    "aggressor": ("Aggressor", "侵略者"),
    "destroyer": ("Blighter", "枯萎者"),
    "thermos": ("Thermos", "保温瓶"),
    "first5_damage_bonus": ("Finisher", "终结者"),
    "last5_damage_bonus": ("Biostabilizer", "生物稳定器"),
    # Defensive aliases for payloads that carry the readable affix name.
    "hunter": ("Hunter", "猎人"),
    "steady": ("Steady", "稳定"),
    "suppressor": ("Suppressor", "抑制器"),
    "stabilizer": ("Stabilizer", "稳定器"),
    "compressor": ("Compressor", "压缩器"),
}


def _module_query_rest(argument: str) -> tuple[str, list[str]] | None:
    """Split a weapon-module query into its item and trailing filter tokens."""
    tokens = str(argument or "").split()
    lower = [token.lower() for token in tokens]
    patterns: tuple[tuple[tuple[str, ...], int], ...] = (
        (("武器", "模块"), 2),
        (("weapon", "module"), 2),
        (("武器模块",), 1),
        (("weaponmodule",), 1),
        ((MODULE_ITEM_ID,), 1),
    )
    for pattern, size in patterns:
        if tuple(lower[:size]) == pattern:
            return "武器模块", tokens[size:]
    return None


def _module_attributes(entry: dict[str, Any]) -> list[dict[str, Any]]:
    additional = entry.get("additional")
    values = (
        additional.get("attributes")
        if isinstance(additional, dict)
        else None
    )
    if not isinstance(values, list):
        values = entry.get("attributes")
    if not isinstance(values, list):
        return []
    return [value for value in values if isinstance(value, dict)]


def _module_attribute_rank(attribute: dict[str, Any]) -> int:
    key = str(attribute.get("definitionId") or "")
    value = attribute.get("type")
    if value == 1:
        return 1
    if value == 2:
        return 2
    if key.endswith("_suf"):
        return 1
    if key.endswith("_pre"):
        return 0
    return 2


def _module_affix_parts(
    entry: dict[str, Any],
) -> list[tuple[str, str, str, int | None]]:
    parts: list[tuple[str, str, str, int | None]] = []
    for attribute in sorted(_module_attributes(entry), key=_module_attribute_rank):
        key = str(attribute.get("definitionId") or "").strip()
        if not key:
            continue
        english, chinese = MODULE_AFFIX_NAMES.get(
            key, (key.replace("_", " ").title(), key.replace("_", " "))
        )
        parts.append((key, english, chinese, _safe_int(attribute.get("quality"))))
    return parts


MODULE_EN_TO_ZH = {
    english.lower(): chinese
    for english, chinese in MODULE_AFFIX_NAMES.values()
}


def _translate_module_name(value: Any) -> str:
    tokens = str(value or "").split()
    if not tokens:
        return ""
    translated = [
        MODULE_EN_TO_ZH.get(token.strip("«»\"'").lower()) for token in tokens
    ]
    if not any(translated):
        return ""
    return " ".join(
        chinese or token for token, chinese in zip(tokens, translated)
    )


def _module_payload_name(entry: dict[str, Any]) -> str:
    additional = entry.get("additional")
    if isinstance(additional, dict):
        for field in ("name", "title"):
            value = additional.get(field)
            if isinstance(value, str) and value.strip():
                return value
    value = entry.get("name")
    return value if isinstance(value, str) else ""


def _module_display_name(entry: dict[str, Any], fallback: str) -> str:
    names = [
        chinese
        for _, _, chinese, _quality in _module_affix_parts(entry)
        if chinese
    ]
    if names:
        return " ".join(names)
    translated = _translate_module_name(_module_payload_name(entry))
    return translated or fallback


def _module_name_segments(
    entry: dict[str, Any],
    overall_quality: int | None,
    item_color: str | None,
) -> list[dict[str, str]]:
    segments: list[dict[str, str]] = []
    for _key, _english, chinese, quality in _module_affix_parts(entry):
        if not chinese:
            continue
        effective = quality if quality is not None else overall_quality
        color = (
            _quality_color(effective)
            if effective is not None
            else (item_color or "#E7EDF5")
        )
        segments.append({"text": chinese, "color": color})
    return segments


def _module_search_text(entry: dict[str, Any]) -> str:
    values: list[str] = []
    for key, english, chinese, _quality in _module_affix_parts(entry):
        values.extend((key, english, chinese))
    payload_name = _module_payload_name(entry)
    if payload_name:
        values.extend((payload_name, _translate_module_name(payload_name)))
    additional = entry.get("additional")
    if isinstance(additional, dict):
        value = additional.get("description")
        if isinstance(value, str):
            values.append(value)
    return " ".join(values)


def _module_normalize(text: Any) -> str:
    value = str(text or "").lower().replace("ё", "е")
    return "".join(
        ch for ch in value if ch.isalnum() or "\u4e00" <= ch <= "\u9fff"
    )


def _module_matches(entry: dict[str, Any], terms: list[str]) -> bool:
    if not terms:
        return True
    haystack = _module_normalize(_module_search_text(entry))
    return all(
        _module_normalize(term) in haystack for term in terms if term
    )


def _parse_module_filters(
    item: str, tokens: list[str], now: datetime | None
) -> tuple[str, int | None, date_cls | None, int | None, str | None]:
    count: int | None = None
    day: date_cls | None = None
    remaining = list(tokens)

    if len(remaining) >= 3 and remaining[-1].isdigit():
        parsed = parse_auction_date(remaining[-2], now=now)
        if parsed is not None:
            count = int(remaining[-1])
            if not 1 <= count <= 200:
                raise ValueError("数量请填 1–200。")
            day = parsed
            remaining = remaining[:-2]
    if day is None and remaining:
        parsed = parse_auction_date(remaining[-1], now=now)
        if parsed is not None:
            day = parsed
            remaining = remaining[:-1]

    quality: int | None = None
    for index, token in enumerate(remaining):
        candidate = QUALITY_ALIASES.get(token.lower())
        if candidate is not None:
            quality = candidate
            del remaining[index]
            break
    if count is not None and quality is None:
        raise ValueError(
            "数量需要同时指定品质和时间，例如：/sz 拍卖 武器模块 粉 6.11 20"
        )
    affix = " ".join(remaining).strip() or None
    return item, quality, day, count, affix


def parse_auction_history_query(
    argument: str,
) -> tuple[str, int | None, int | None]:
    """Split ``item [page] [quality]``; absent page means official 200."""
    text = " ".join(str(argument or "").split())
    if not text:
        return "", None, None
    parts = text.split(" ")
    page: int | None = None
    quality: int | None = None
    consumed = 0
    for token in reversed(parts):
        if consumed >= 2 or len(parts) - consumed < 2:
            break
        lowered = token.lower()
        if lowered.isdigit() and page is None:
            page = int(lowered)
            consumed += 1
            continue
        tier = QUALITY_ALIASES.get(lowered)
        if tier is not None and quality is None:
            quality = tier
            consumed += 1
            continue
        break
    base = " ".join(parts[:-consumed]).strip() if consumed else text
    if not base:
        return text, None, None
    return base, page, quality

def parse_auction_query(
    argument: str, *, now: datetime | None = None
) -> tuple[str, int | None, date_cls | None, int | None, str | None]:
    """Split ``item [quality] [affix] [date] [count]`` from an argument.

    Every trailing part is optional except the item.  The affix filter only
    applies to weapon modules; other items keep the original four-part order.
    A count is only accepted together with both a quality and a date.
    """
    text = " ".join(str(argument or "").split())
    if not text:
        return "", None, None, None, None
    module = _module_query_rest(text)
    if module is not None:
        item, rest = module
        return _parse_module_filters(item, rest, now)
    parts = text.split(" ")

    if len(parts) >= 3 and parts[-1].isdigit():
        day = parse_auction_date(parts[-2], now=now)
        if day is not None:
            if len(parts) < 4 or parts[-3].lower() not in QUALITY_ALIASES:
                raise ValueError(
                    "数量需要同时指定品质和时间，例如：/sz 拍卖 原子 粉 6.11 20"
                )
            count = int(parts[-1])
            if not 1 <= count <= 200:
                raise ValueError("数量请填 1–200。")
            item = " ".join(parts[:-3]).strip()
            if not item:
                raise ValueError("请填写要查询的物品名或 ID。")
            return item, QUALITY_ALIASES[parts[-3].lower()], day, count, None

    if len(parts) >= 2:
        day = parse_auction_date(parts[-1], now=now)
        if day is not None:
            item_end = len(parts) - 1
            quality: int | None = None
            if len(parts) >= 3:
                candidate = QUALITY_ALIASES.get(parts[-2].lower())
                if candidate is not None:
                    quality = candidate
                    item_end = len(parts) - 2
            item = " ".join(parts[:item_end]).strip()
            if not item:
                raise ValueError("请填写要查询的物品名或 ID。")
            return item, quality, day, None, None

    if len(parts) >= 2:
        candidate = QUALITY_ALIASES.get(parts[-1].lower())
        if candidate is not None:
            item = " ".join(parts[:-1]).strip()
            if item:
                return item, candidate, None, None, None
    return text, None, None, None, None


def _lot_price(lot: dict[str, Any]) -> int:
    current = _safe_int(lot.get("currentPrice"))
    start = _safe_int(lot.get("startPrice"))
    buyout = _safe_int(lot.get("buyoutPrice"))
    if current and current > 0:
        return current
    if start and start > 0:
        return start
    return buyout or 0


def _unit_price(total: Any, amount: Any) -> int | None:
    total_int = _safe_int(total)
    amount_int = _safe_int(amount) or 0
    if total_int is None or amount_int <= 0:
        return None
    return int(total_int / amount_int)


def _additional_hint(lot: dict[str, Any]) -> str:
    additional = lot.get("additional")
    if not isinstance(additional, dict):
        return ""
    pieces: list[str] = []
    seen: set[str] = set()
    for key, label in (
        ("quality", "品质"),
        ("qlt", "品质"),
        ("level", "等级"),
        ("upgradeLevel", "强化"),
        ("durability", "耐久"),
    ):
        value = additional.get(key)
        if value in (None, "") or label in seen:
            continue
        seen.add(label)
        pieces.append(f"{label} {value}")
    return "｜" + "，".join(pieces) if pieces else ""


def _stat_value(value: Any) -> Any:
    if isinstance(value, dict):
        for key in ("value", "total", "amount", "integer", "decimal", "duration", "seconds"):
            if key in value and value[key] not in (None, ""):
                return value[key]
        for candidate in value.values():
            if isinstance(candidate, (str, int, float)) and not isinstance(candidate, bool):
                return candidate
        return None
    return value


def _format_stat(stat: dict[str, Any]) -> str | None:
    stat_id = str(stat.get("id") or "").strip()
    value = _stat_value(stat.get("value"))
    if not stat_id or value in (None, ""):
        return None
    label = STAT_LABELS.get(stat_id.lower(), stat_id)
    if str(stat.get("type") or "").upper() == "DURATION":
        value = _fmt_duration(value)
    elif isinstance(value, float):
        value = round(value, 2)
    return f"{label} {value}"


def _fmt_duration(seconds: Any) -> str:
    value = _safe_int(seconds)
    if value is None or value < 0:
        return "未知"
    minutes = value // 60
    if minutes < 60:
        return f"{minutes} 分钟"
    if minutes % 60 == 0:
        return f"{minutes // 60} 小时"
    return f"{minutes // 60} 小时 {minutes % 60} 分"


def _clan_description_lines(value: Any, limit: int = 300) -> list[str]:
    """Strip PDA colour codes from a clan description and compact it."""
    text = str(value or "").strip()
    if not text:
        return []
    try:
        from .pda_format import strip_pda_formatting
    except ImportError:
        from pda_format import strip_pda_formatting
    text = strip_pda_formatting(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    text = "\n".join(lines)
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text.splitlines()


def _clan_line(clan: dict[str, Any]) -> str:
    name = str(clan.get("name") or "未知战队")
    tag = clan.get("tag")
    label = f"{name} [{tag}]" if tag else name
    level = clan.get("level")
    members = clan.get("memberCount")
    alliance_raw = str(clan.get("alliance") or "未知")
    alliance = ALLIANCE_LABELS.get(alliance_raw.lower(), alliance_raw)
    parts = [label]
    if level is not None:
        parts.append(f"等级 {level}")
    if members is not None:
        parts.append(f"成员 {members}")
    parts.append(f"阵营 {alliance}")
    return "｜".join(parts)


def _truncate(text: str, limit: int = 3500) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 20].rstrip() + "\n……（结果过长已截断）"


def _card(
    title: str,
    subtitle: list[str],
    sections: list[tuple[str, list[str]]],
    footer: str = "",
    *,
    limit: int = 3500,
) -> str:
    lines = [SEP, title]
    lines.extend(subtitle)
    lines.append(SEP)
    for heading, rows in sections:
        lines.append("")
        lines.append(f"● {heading}")
        lines.extend(rows)
    if footer:
        lines.extend(["", SEP, footer])
    return _truncate("\n".join(lines), limit)


QUALITY_COLORS = {
    0: "#E7EDF5",
    1: "#53C353",
    2: "#4EA8FF",
    3: "#FF6FB5",
    4: "#FF5C5C",
    5: "#FFD166",
}


ITEM_RANK_COLORS = {
    "RANK_NEWBIE": "#53C353",
    "RANK_STALKER": "#4EA8FF",
    "RANK_VETERAN": "#FF6FB5",
    "RANK_MASTER": "#FF5C5C",
    "RANK_LEGEND": "#FFD166",
    "DEFAULT": "#E7EDF5",
    "QUEST_ITEM": "#FFB454",
    "EXCLUSIVE": "#FF5C5C",
}


def item_rank_color(color: Any) -> str:
    return ITEM_RANK_COLORS.get(str(color or "").strip().upper(), "#E7EDF5")


def _quality_color(quality: int | None) -> str:
    if quality is None:
        return "#93A6BA"
    return QUALITY_COLORS.get(quality, "#93A6BA")


def _auction_name_color(
    entry: dict[str, Any], non_artifact: bool, item_color: str | None
) -> str:
    """Name color for one auction row.

    Artifacts always follow their quality.  Non-artifacts normally keep the
    catalog rank color; quality-tiered stackables such as module cores use
    their per-lot ``qlt`` instead.  A rank-colored item keeps the rank color
    even if the payload also carries a quality field.
    """
    if not non_artifact:
        return _quality_color(_effective_quality(entry, False))
    rank_color = item_color or ITEM_RANK_COLORS["DEFAULT"]
    quality = _quality_of(entry)
    if quality is not None and rank_color.upper() == ITEM_RANK_COLORS["DEFAULT"]:
        return _quality_color(quality)
    return rank_color


def _remaining_text(value: Any, now: datetime | None = None) -> str:
    dt = _parse_dt(value)
    if dt is None:
        return "剩余未知"
    now = now or datetime.now(timezone.utc)
    seconds = int((dt - now).total_seconds())
    if seconds <= 0:
        return "已结束"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}天")
    if hours:
        parts.append(f"{hours}小时")
    if minutes or not parts:
        parts.append(f"{minutes}分钟")
    return "剩余" + "".join(parts)


def _cn_datetime(value: Any) -> str:
    dt = _parse_dt(value)
    if dt is None:
        return "未知"
    local = dt.astimezone(CST)
    return f"{local.year}/{local.month}/{local.day} {local.hour:02d}:{local.minute:02d}"


def _auction_short_name(item_label: str | None, item_id: str) -> str:
    return (item_label or item_id).split(" / ", 1)[0]


def _auction_level_name(short: str, lot: dict[str, Any]) -> str:
    level = _level_of(lot)
    return f"{short}＋{level}" if level > 0 else short


def _display_price(value: Any) -> str:
    number = _safe_int(value)
    return "—" if number is None or number <= 0 else f"{number:,}"


def _auction_badges(row: dict[str, Any]) -> list[str]:
    labels = [str(label) for label in (row.get("badges") or []) if label]
    if row.get("lowest"):
        fallback = str(row.get("lowest_label") or "最低单价")
        if fallback not in labels:
            labels.append(fallback)
    return labels


def build_auction_view(
    item_id: str,
    lots_payload: dict[str, Any] | None,
    history_payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
    item_label: str | None = None,
    quality_filter: int | None = None,
    before: datetime | None = None,
    history_limit: int | None = None,
    non_artifact: bool = False,
    item_color: str | None = None,
    module_mode: bool = False,
    affix_filter: str | None = None,
    per_quality_recent: bool = False,
    full_display: bool = False,
    history_page: int | None = None,
    history_page_size: int | None = None,
    history_total: int | None = None,
    history_official: bool = False,
) -> dict[str, Any] | None:
    lots_payload = lots_payload if isinstance(lots_payload, dict) else {}
    history_payload = history_payload if isinstance(history_payload, dict) else {}
    raw_lots = lots_payload.get("lots")
    raw_history = history_payload.get("prices")
    lots = [x for x in raw_lots if isinstance(x, dict)] if isinstance(raw_lots, list) else []
    history = [x for x in raw_history if isinstance(x, dict)] if isinstance(raw_history, list) else []
    lots = [lot for lot in lots if _lot_price(lot) > 0]
    history = [entry for entry in history if (_safe_int(entry.get("price")) or 0) > 0]
    if module_mode:
        non_artifact = True
    if non_artifact and not module_mode and not per_quality_recent:
        quality_filter = None

    affix_terms = [
        term for term in str(affix_filter or "").split() if term
    ]
    if module_mode and affix_terms:
        lots = [lot for lot in lots if _module_matches(lot, affix_terms)]
        history = [
            entry for entry in history if _module_matches(entry, affix_terms)
        ]

    if quality_filter is not None:
        def _entry_quality(entry: dict[str, Any]) -> int | None:
            if module_mode or per_quality_recent:
                return _quality_of(entry)
            return _effective_quality(entry, non_artifact)

        lots = [
            lot for lot in lots if _entry_quality(lot) == quality_filter
        ]
        history = [
            entry
            for entry in history
            if _entry_quality(entry) == quality_filter
        ]

    if before is not None:
        lots = []
        dated: list[dict[str, Any]] = []
        for entry in history:
            timestamp = _parse_dt(entry.get("time"))
            if timestamp is not None and timestamp <= before:
                dated.append(entry)
        history = dated

    now = (now or datetime.now(timezone.utc)).astimezone(CST)
    short = _auction_short_name(item_label, item_id)
    title = f"{item_label}（{item_id}）" if item_label and item_label != item_id else item_id

    active: list[dict[str, Any]] = []
    for lot in lots:
        quality = (
            _quality_of(lot)
            if non_artifact
            else _effective_quality(lot, False)
        )
        buyout = _safe_int(lot.get("buyoutPrice"))
        start = _safe_int(lot.get("startPrice"))
        amount = _safe_int(lot.get("amount")) or 1
        effective_total = buyout if buyout and buyout > 0 else start
        unit_value = _unit_price(effective_total, amount)
        sort_price = (buyout or start or _lot_price(lot)) if not non_artifact else (buyout or start or 0)
        name = _auction_level_name(short, lot)
        if module_mode:
            name = _module_display_name(lot, name)
        if non_artifact and amount > 1:
            name = f"{name}×{amount}"
        name_parts = (
            _module_name_segments(lot, quality, item_color)
            if module_mode
            else []
        )
        active.append(
            {
                "name": name,
                "name_parts": name_parts,
                "level": _level_of(lot),
                "quality": quality,
                "color": _auction_name_color(lot, non_artifact, item_color),
                "start": _display_price(start),
                "buyout": _display_price(buyout),
                "start_value": start or 0,
                "buyout_value": buyout or 0,
                "unit_price": (
                    f"{unit_value:,}" if unit_value is not None else "—"
                ),
                "unit_value": unit_value or 0,
                "amount": amount,
                "remaining": _remaining_text(lot.get("endTime"), now),
                "sort_price": sort_price,
            }
        )
    active.sort(key=lambda row: row["sort_price"], reverse=True)
    if non_artifact and active:
        unit_values = [
            row["unit_value"] for row in active if row.get("unit_value", 0) > 0
        ]
        if unit_values:
            lowest_unit = min(unit_values)
            for row in active:
                if row.get("unit_value") == lowest_unit:
                    row["lowest"] = True
                    row["lowest_label"] = "最低单价"
                    break

    active_total = len(active)
    artifact_limited_count = sum(
        1 for row in active if row.get("quality") not in (4, 5)
    )
    active_truncated = active_total > MAX_AUCTION_ACTIVE_ROWS
    if not non_artifact:
        active_truncated = artifact_limited_count > MAX_AUCTION_ACTIVE_ROWS
    active_grouped = False
    active_note = ""
    quantity_mode = False
    quantity_count = 0
    quantity_quality_count = 0
    quantity_keys = {
        (int(row.get("amount") or 1), row.get("quality"))
        for row in active
    }
    distinct_amounts = {amount for amount, _ in quantity_keys}
    full_show_unit = bool(
        full_display
        and non_artifact
        and any(int(row.get("amount") or 1) > 1 for row in active)
    )
    if full_display:
        active_note = (
            f"全部显示：共 {active_total:,} 条在售，按买断价从高到低"
        )
        active_truncated = False
    elif non_artifact and not module_mode and len(quantity_keys) > 1:
        offers_by_key: dict[
            tuple[int, int | None], dict[str, dict[str, Any] | None]
        ] = {}
        for row in active:
            key = (int(row.get("amount") or 1), row.get("quality"))
            slot = offers_by_key.setdefault(
                key, {"buyout": None, "start": None}
            )
            buyout = int(row.get("buyout_value") or 0)
            start = int(row.get("start_value") or 0)
            if buyout > 0:
                current = slot["buyout"]
                if current is None or buyout < int(current.get("buyout_value") or 0):
                    slot["buyout"] = row
            if start > 0:
                current = slot["start"]
                if current is None or start < int(current.get("start_value") or 0):
                    slot["start"] = row

        quantity_rows: list[dict[str, Any]] = []
        for key in sorted(
            offers_by_key,
            key=lambda item: (item[0], -1 if item[1] is None else item[1]),
        ):
            amount, _quality = key
            slot = offers_by_key[key]
            buyout_row = slot["buyout"]
            start_row = slot["start"]
            if buyout_row is not None:
                row = dict(buyout_row)
                row["offer_kind"] = "buyout"
                row["offer_label"] = "买断"
                row["offer_unit_value"] = (
                    int(row.get("buyout_value") or 0) / amount
                )
                row["offer_total_display"] = _display_price(
                    int(row.get("buyout_value") or 0)
                )
                row.pop("lowest", None)
                row.pop("lowest_label", None)
                row.pop("badges", None)
                quantity_rows.append(row)
            if start_row is not None:
                start_value = int(start_row.get("start_value") or 0)
                buyout_value = (
                    int(buyout_row.get("buyout_value") or 0)
                    if buyout_row is not None
                    else 0
                )
                if buyout_row is None or start_value < buyout_value:
                    row = dict(start_row)
                    row["offer_kind"] = "auction"
                    row["offer_label"] = "竞拍"
                    row["offer_unit_value"] = start_value / amount
                    unit = _unit_price(start_value, amount)
                    row["unit_price"] = f"{unit:,}" if unit is not None else "—"
                    row["offer_total_display"] = f"竞拍 · {start_value:,}"
                    row["buyout"] = "—"
                    row.pop("lowest", None)
                    row.pop("lowest_label", None)
                    row.pop("badges", None)
                    quantity_rows.append(row)
        quantity_mode = True
        quantity_count = len(distinct_amounts)
        quantity_quality_count = len(
            {quality for _, quality in quantity_keys if quality is not None}
        )
        if quantity_quality_count > 1:
            # Quality first, then cheapest unit price inside each quality:
            # a cheap white listing must not push every other quality down.
            active = sorted(
                quantity_rows,
                key=lambda row: (
                    -(
                        -1
                        if row.get("quality") is None
                        else int(row["quality"])
                    ),
                    row.get("offer_unit_value", 0),
                    int(row.get("amount") or 1),
                    0 if row.get("offer_kind") == "auction" else 1,
                ),
            )
            amounts_by_quality: dict[int | None, set[int]] = {}
            for row in active:
                quality = row.get("quality")
                amounts_by_quality.setdefault(quality, set()).add(
                    int(row.get("amount") or 1)
                )
            grouped_rows: list[dict[str, Any]] = []
            current_quality: object = object()
            for row in active:
                quality = row.get("quality")
                if quality != current_quality:
                    current_quality = quality
                    label = (
                        quality_label(quality).split("（", 1)[0]
                        if quality is not None
                        else "品质未标注"
                    )
                    count = len(amounts_by_quality.get(quality, set()))
                    grouped_rows.append(
                        {
                            "quality_header": True,
                            "quality": quality,
                            "name": f"{label}｜{count} 种数量",
                            "color": _quality_color(quality),
                        }
                    )
                grouped_rows.append(row)
            active = grouped_rows
        else:
            active = sorted(
                quantity_rows,
                key=lambda row: (
                    row.get("offer_unit_value", 0),
                    int(row.get("amount") or 1),
                    0 if row.get("offer_kind") == "auction" else 1,
                ),
            )
        active_truncated = False
        if quantity_quality_count > 1:
            active_note = (
                f"按数量与品质聚合：{quantity_count} 种数量 / "
                f"{quantity_quality_count} 种品质 / {active_total:,} 条在售\n"
                "品质高→低；每种组合最低买断，竞拍更低并列"
            )
        else:
            active_note = (
                f"按数量聚合：{quantity_count} 种数量 / {active_total:,} 条在售；"
                "每种数量显示最低买断价，竞拍价更低时并列显示"
            )
    elif non_artifact:
        if active_truncated:
            head = active[:15]
            tail = active[-15:]
            lowest = next((row for row in active if row.get("lowest")), None)
            if lowest is not None and lowest not in head and lowest not in tail:
                tail[-1] = lowest
            omitted = max(0, active_total - len(head) - len(tail))
            active = [
                *head,
                {
                    "ellipsis": True,
                    "name": f"…… 中间省略 {omitted:,} 条 ……",
                },
                *tail,
            ]
            active_note = (
                f"在售共 {active_total:,} 条；显示前 15 条和后 15 条，"
                f"中间省略 {omitted:,} 条"
            )
    elif active and active_truncated:
        # Only non-red/gold artifact volume triggers grouping.  Red and gold
        # artifacts are rare and spread out in price, so every listing stays.
        by_quality_all: dict[int | None, list[dict[str, Any]]] = {}
        level_counts: dict[tuple[int | None, int], int] = {}
        for row in active:
            quality = row.get("quality")
            level = int(row.get("level") or 0)
            by_quality_all.setdefault(quality, []).append(row)
            level_counts[(quality, level)] = (
                level_counts.get((quality, level), 0) + 1
            )

        def quality_key(value: int | None) -> int:
            return -1 if value is None else value

        grouped: list[dict[str, Any]] = []
        for quality in sorted(by_quality_all, key=quality_key, reverse=True):
            all_rows = by_quality_all[quality]
            short_label = quality_label(quality).split("（", 1)[0]
            if quality in (4, 5):
                rows = sorted(
                    all_rows, key=lambda row: row["sort_price"], reverse=True
                )
                header = (
                    f"{short_label}｜{len(rows):,} 条在售｜全部显示"
                )
            else:
                level_slots: dict[int, dict[str, dict[str, Any] | None]] = {}

                def level_rank(row: dict[str, Any], buyout: bool) -> int:
                    value = int(
                        row.get("buyout_value" if buyout else "start_value") or 0
                    )
                    return value or int(row.get("sort_price") or 0)

                for row in all_rows:
                    level = int(row.get("level") or 0)
                    slot = level_slots.setdefault(
                        level, {"buyout": None, "auction": None}
                    )
                    buyout = int(row.get("buyout_value") or 0)
                    if buyout > 0:
                        current = slot["buyout"]
                        if current is None or level_rank(row, True) < level_rank(
                            current, True
                        ):
                            slot["buyout"] = row
                    else:
                        current = slot["auction"]
                        if current is None or level_rank(row, False) < level_rank(
                            current, False
                        ):
                            slot["auction"] = row

                selected: list[dict[str, Any]] = []
                for level, slot in level_slots.items():
                    buyout_row = slot["buyout"]
                    auction_row = slot["auction"]
                    buyout_value = (
                        int(buyout_row.get("buyout_value") or 0)
                        if buyout_row is not None
                        else 0
                    )
                    if buyout_row is not None:
                        selected.append(buyout_row)
                    if auction_row is not None:
                        start_value = int(auction_row.get("start_value") or 0)
                        if buyout_row is None or start_value < buyout_value:
                            row = dict(auction_row)
                            row["buyout"] = "—"
                            row["buyout_value"] = 0
                            row["offer_kind"] = "auction"
                            row["offer_label"] = "竞拍"
                            row.pop("lowest", None)
                            row.pop("lowest_label", None)
                            row.pop("badges", None)
                            selected.append(row)
                rows = sorted(
                    selected,
                    key=lambda row: row["sort_price"],
                    reverse=True,
                )
                for row in rows:
                    level = int(row.get("level") or 0)
                    row["level_count"] = level_counts.get((quality, level), 1)
                groups_count = len(level_slots)
                header = (
                    f"{short_label}｜{len(all_rows):,} 条在售"
                    f"｜{groups_count} 个等级"
                )
            grouped.append(
                {
                    "quality_header": True,
                    "quality": quality,
                    "name": header,
                    "color": _quality_color(quality),
                }
            )
            for row in rows:
                level = int(row.get("level") or 0)
                row["level_count"] = level_counts.get((quality, level), 1)
                grouped.append(row)
        active = grouped
        active_grouped = True
        active_note = (
            f"神器在售共 {active_total:,} 条；红/金品质全部显示，"
            "其他品质按 +等级优先最低买断，无买断竞拍更低时并列"
        )

    if (module_mode or per_quality_recent) and (
        quality_filter is not None or affix_terms
    ):
        filter_parts: list[str] = []
        if quality_filter is not None:
            filter_parts.append(
                "品质："
                + quality_label(quality_filter).split("（", 1)[0]
            )
        if affix_terms:
            filter_parts.append("词条：" + " ".join(affix_terms))
        filter_note = "筛选：" + "｜".join(filter_parts)
        active_note = (
            f"{active_note}\n{filter_note}" if active_note else filter_note
        )

    recent: dict[int | None, list[dict[str, Any]]] = {}
    for entry in history:
        group_quality = _effective_quality(entry, non_artifact)
        row_quality = (
            _quality_of(entry) if non_artifact else group_quality
        )
        price = _safe_int(entry.get("price"))
        amount = _safe_int(entry.get("amount")) or 1
        unit_value = _unit_price(price, amount)
        name = _auction_level_name(short, entry)
        if module_mode:
            name = _module_display_name(entry, name)
        if non_artifact and amount > 1:
            name = f"{name}×{amount}"
        name_parts = (
            _module_name_segments(entry, row_quality, item_color)
            if module_mode
            else []
        )
        recent.setdefault(group_quality, []).append(
            {
                "name": name,
                "name_parts": name_parts,
                "quality": row_quality,
                "color": _auction_name_color(entry, non_artifact, item_color),
                "price": f"{price:,}" if price is not None else "未知",
                "price_value": price or 0,
                "unit_price": (
                    f"{unit_value:,}" if unit_value is not None else "—"
                ),
                "unit_value": unit_value or 0,
                "amount": amount,
                "time": _cn_datetime(entry.get("time")),
                "ts": _parse_dt(entry.get("time")) or datetime.min.replace(tzinfo=timezone.utc),
            }
        )
    for rows in recent.values():
        rows.sort(key=lambda row: row.get("ts") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    per_quality_mode = bool(
        per_quality_recent
        and not module_mode
        and history_limit is None
        and quality_filter is None
    )
    quality_filtered_core = bool(
        per_quality_recent and not module_mode and quality_filter is not None
    )
    if history_limit is not None:
        limit = max(1, min(history_limit, 200))
    elif non_artifact:
        limit = 3 if per_quality_mode else 10
    elif before is not None:
        limit = 20 if quality_filter is not None else 5
    elif quality_filter is not None:
        limit = 10
    else:
        limit = 3
    total_limit = (
        None
        if (per_quality_mode or quality_filtered_core)
        else (limit if non_artifact else None)
    )
    recent_grouped_quality = False
    if non_artifact:
        rows = recent.get(None, [])
        if not per_quality_mode:
            rows = rows[:limit]
        recent_qualities = {
            row.get("quality") for row in rows if row.get("quality") is not None
        }
        recent_grouped_quality = (
            (
                len(recent_qualities) > 1
                or per_quality_mode
                or quality_filtered_core
            )
            and not module_mode
        )
        if per_quality_mode and not recent_grouped_quality:
            rows = rows[:limit]
        multi_quality_item = (
            (not non_artifact)
            or module_mode
            or per_quality_recent
            or len(recent_qualities) > 1
            or quantity_quality_count > 1
        )
        if rows and not recent_grouped_quality and not multi_quality_item:
            # A single-quality flat list can still use the badge; any
            # multi-quality item is self-explanatory by color/group.
            unit_values = [
                row.get("unit_value", 0) for row in rows if row.get("unit_value", 0) > 0
            ]
            if unit_values:
                lowest = min(unit_values)
                for row in rows:
                    if row.get("unit_value", 0) == lowest:
                        row["lowest"] = True
                        row["lowest_label"] = "最低单价"
                        break
        if recent_grouped_quality:
            groups = []
            for quality in sorted(
                {row.get("quality") for row in rows},
                key=lambda value: -1 if value is None else value,
                reverse=True,
            ):
                quality_rows = [
                    row for row in rows if row.get("quality") == quality
                ]
                groups.append(
                    {
                        "quality": quality,
                        "label": (
                            quality_label(quality)
                            if quality is not None
                            else "品质未标注"
                        ),
                        "color": _quality_color(quality),
                        "rows": (
                            quality_rows[:limit]
                            if per_quality_mode
                            else quality_rows
                        ),
                    }
                )
        else:
            groups = [
                {
                    "quality": None,
                    "label": "",
                    "color": item_color or "#E7EDF5",
                    "rows": rows,
                }
            ] if rows else []
    else:
        groups = []
        for quality in sorted(
            recent, key=lambda q: -1 if q is None else q, reverse=True
        ):
            groups.append(
                {
                    "quality": quality,
                    "label": quality_label(quality),
                    "color": _quality_color(quality),
                    "rows": recent[quality][:limit],
                }
            )

    if not active and not groups:
        return None

    before_label = None
    history_note = ""
    if before is not None:
        local_before = before.astimezone(CST)
        before_label = f"{local_before.year}/{local_before.month}/{local_before.day}"
        if non_artifact or quality_filter is not None:
            history_note = f"截至 {before_label}｜最多 {limit} 条"
        else:
            history_note = f"截至 {before_label}｜每品质最多 {limit} 条"

    source = str(history_payload.get("source") or "official")
    if source == "sc_core":
        data_note = "历史数据：SC CORE 第三方存档｜价格随时变化｜时间为 UTC+8"
    elif source == "official+sc_core":
        data_note = "历史数据：官方 API + SC CORE 第三方存档｜价格为卢布｜时间为 UTC+8"
    elif source == "lunar":
        data_note = "历史数据：Lunar 第三方成交缓存｜价格为卢布｜时间为 UTC+8"
    else:
        data_note = "数据来自官方 API｜价格随时变化｜时间为 UTC+8（北京时间）"

    return {
        "item_id": item_id,
        "item_label": item_label,
        "title": title,
        "short": short,
        "region": region.upper(),
        "now": now.strftime("%Y-%m-%d %H:%M"),
        "quality_filter": quality_filter,
        "quality_filter_label": quality_label(quality_filter) if quality_filter is not None else None,
        "active": active,
        "active_total": active_total,
        "active_truncated": active_truncated,
        "active_grouped": active_grouped,
        "quantity_mode": quantity_mode,
        "quantity_count": quantity_count,
        "quantity_quality_count": quantity_quality_count,
        "active_note": active_note,
        "recent_groups": groups,
        "recent_limit": limit,
        "recent_total_limit": total_limit,
        "recent_grouped_quality": recent_grouped_quality,
        "recent_per_quality": per_quality_mode,
        "non_artifact": non_artifact,
        "module_mode": module_mode,
        "affix_filter": affix_filter or "",
        "full_display": full_display,
        "full_show_unit": full_show_unit,
        "history_only": (
            before is not None
            or history_page is not None
            or history_official
        ),
        "before": before_label,
        "history_official": history_official,
        "history_page": history_page,
        "history_page_size": history_page_size,
        "history_total": history_total,
        "history_note": history_note,
        "history_source": source,
        "data_note": data_note,
    }


def build_empty_auction_view(
    item_id: str,
    item_label: str | None,
    region: str,
    *,
    now: datetime | None = None,
    quality_filter: int | None = None,
    before: datetime | None = None,
    note: str = "",
    unsupported: bool = False,
) -> dict[str, Any]:
    """Minimal view used to render a friendly empty auction card."""
    now = (now or datetime.now(timezone.utc)).astimezone(CST)
    short = _auction_short_name(item_label, item_id)
    title = f"{item_label}（{item_id}）" if item_label and item_label != item_id else item_id
    before_label = None
    if before is not None:
        local_before = before.astimezone(CST)
        before_label = f"{local_before.year}/{local_before.month}/{local_before.day}"
    return {
        "item_id": item_id,
        "item_label": item_label,
        "title": title,
        "short": short,
        "region": region.upper(),
        "now": now.strftime("%Y-%m-%d %H:%M"),
        "quality_filter": quality_filter,
        "quality_filter_label": quality_label(quality_filter) if quality_filter is not None else None,
        "active": [],
        "recent_groups": [],
        "recent_limit": 5,
        "recent_total_limit": None,
        "history_only": before is not None,
        "before": before_label,
        "history_note": "",
        "empty": True,
        "empty_name": short,
        "empty_color": _quality_color(quality_filter) if quality_filter is not None else "#E7EDF5",
        "empty_note": note,
        "unsupported": unsupported,
    }


def format_auction_text(view: dict[str, Any] | None) -> str:
    if not view:
        return "未找到相关数据，请检查物品 ID / 角色名是否正确。"
    lines = [
        SEP,
        "STALZONE · 拍卖行",
        f"{view['title']}｜{view['region']}",
        f"查询时间：{view['now']} UTC+8",
    ]
    if view.get("empty"):
        lines.append(SEP)
        lines.append("")
        if view.get("before"):
            lines.append(f"截至 {view['before']}")
        if view.get("unsupported"):
            lines.append("该物品暂不支持拍卖查询。")
        else:
            lines.append(
                f"未查到关于「{view.get('empty_name') or view.get('short')}」的成交记录。"
            )
        if view.get("empty_note"):
            lines.append(view["empty_note"])
        lines.extend([SEP, "数据来自官方 API｜价格为卢布｜时间为 UTC+8（北京时间）"])
        return "\n".join(lines)
    if view["quality_filter"] is not None:
        lines.append(f"仅看品质：{quality_label(view['quality_filter']).split('（', 1)[0]}")
    is_non_artifact = bool(view.get("non_artifact"))
    recent_qualities = {
        row.get("quality")
        for group in view.get("recent_groups") or []
        for row in group.get("rows") or []
        if row.get("quality") is not None
    }
    multi_quality = int(view.get("quantity_quality_count") or 0) > 1 or (
        is_non_artifact and len(recent_qualities) > 1
    )

    def _text_name(row: dict[str, Any]) -> str:
        name = str(row.get("name") or "")
        quality = row.get("quality")
        if multi_quality and is_non_artifact and quality is not None:
            short_label = QUALITY_NAMES.get(int(quality), ("", ""))[0]
            if short_label:
                name = f"{name}（{short_label}）"
        return name

    lines.append(SEP)
    if view.get("history_only"):
        if view.get("history_page"):
            history_heading = (
                f"历史成交 第 {view['history_page']} 页"
                f"（每页 {view.get('history_page_size') or 200} 条，"
                f"共 {view.get('history_total') or 0} 条"
                + (
                    f"，品质 {view['history_filter_label']}"
                    if view.get("history_filter_label")
                    else ""
                )
                + "，按时间倒序）"
            )
            lines.extend(
                [
                    "",
                    history_heading,
                    f"翻页：/sz 拍卖历史 {view.get('short') or view.get('item_id')} <页码>",
                ]
            )
        elif view.get("history_official"):
            filter_note = (
                f"，品质 {view['history_filter_label']}，"
                f"筛选后 {view.get('history_total') or 0} 条"
                if view.get("history_filter_label")
                else f"，共 {view.get('history_total') or 0} 条"
            )
            history_heading = (
                f"历史成交（官方最近 200 条{filter_note}，按时间倒序）"
            )
            lines.extend(["", history_heading])
        else:
            if (
                view.get("recent_total_limit") is not None
                or view["quality_filter"] is not None
            ):
                scope = "最多"
            else:
                scope = "每品质最多"
            if view.get("recent_per_quality"):
                history_heading = (
                    f"历史成交（截至 {view['before']}，每品质最多 "
                    f"{view['recent_limit']} 条，按时间倒序）"
                )
            elif view.get("recent_grouped_quality"):
                history_heading = (
                    f"历史成交（截至 {view['before']}，最多 "
                    f"{view['recent_limit']} 条，按品质分组，组内时间倒序）"
                )
            else:
                history_heading = (
                    f"历史成交（截至 {view['before']}，{scope} "
                    f"{view['recent_limit']} 条，按时间倒序）"
                )
            lines.extend(["", history_heading])
        if is_non_artifact:
            lines.append("  名称  成交价  单价  时间")
    else:
        if view.get("quantity_mode"):
            quality_scope = int(view.get("quantity_quality_count") or 0) > 1
            summary = "按数量与品质汇总" if quality_scope else "按数量汇总"
            count_text = f"{view['quantity_count']} 种数量"
            if quality_scope:
                count_text += f" / {view['quantity_quality_count']} 种品质"
            lines.extend([
                "",
                f"在售（{summary}｜{count_text} / {view['active_total']:,} 条在售）",
                (
                    "说明：每种数量与品质组合显示最低买断；竞拍价更低时并列显示"
                    if quality_scope
                    else "说明：每种数量显示最低买断；竞拍价更低时并列显示"
                ),
                "  名称  单价  总价  剩余时间",
            ])
            for row in view["active"]:
                if row.get("quality_header"):
                    lines.append(f"【{row['name']}】")
                    continue
                lines.append(
                    f"  {row['name']}  {row['unit_price']}  "
                    f"{row.get('offer_total_display') or row['buyout']}  "
                    f"{row['remaining']}"
                )
            if view.get("active_note"):
                lines.extend(str(view["active_note"]).split("\n"))
        else:
            active_heading = "在售（按买断价从高到低）"
            if view.get("active_grouped"):
                active_heading += (
                    f"｜共 {view['active_total']:,} 条，按品质分组显示每级最低买断/竞拍"
                )
            elif view.get("active_truncated"):
                active_heading += (
                    f"｜共 {view['active_total']:,} 条，显示前 15 条和后 15 条"
                )
            lines.extend(["", active_heading])
            if view["active"]:
                if is_non_artifact:
                    header = "  名称  起拍  买断"
                    if view.get("full_show_unit"):
                        header += "  单价"
                    lines.append(header + "  剩余时间")
                display_index = 0
                for row in view["active"]:
                    if row.get("quality_header"):
                        lines.append(f"【{row['name']}】")
                        continue
                    if row.get("ellipsis"):
                        lines.append(f"  {row['name']}")
                        continue
                    display_index += 1
                    badges = [] if is_non_artifact else _auction_badges(row)
                    marker = f" [{'/'.join(badges)}]" if badges else ""
                    if is_non_artifact:
                        unit = (
                            f"  {row['unit_price']}"
                            if view.get("full_show_unit")
                            else ""
                        )
                        lines.append(
                            f"{display_index}. {row['name']}{marker}  {row['start']}  {row['buyout']}{unit}  "
                            f"{row['remaining']}"
                        )
                    else:
                        lines.append(
                            f"{display_index}. {row['name']}{marker}  {row['start']}  {row['buyout']}  {row['remaining']}"
                        )
            else:
                lines.append("当前无在售")
            if view.get("active_note"):
                lines.extend(str(view["active_note"]).split("\n"))
        if view.get("history_page"):
            recent_heading = (
                f"历史成交 第 {view['history_page']} 页"
                f"（每页 {view.get('history_page_size') or 200} 条，"
                f"共 {view.get('history_total') or 0} 条，按时间倒序）"
            )
        elif view.get("recent_per_quality"):
            recent_heading = (
                f"最近成交（每品质最多 {view['recent_limit']} 条，按时间倒序）"
            )
        elif (
            view.get("recent_grouped_quality")
            and view.get("recent_total_limit") is None
        ):
            recent_heading = (
                f"最近成交（每品质最多 {view['recent_limit']} 条，按时间倒序）"
            )
        elif view.get("recent_grouped_quality"):
            recent_heading = (
                f"最近成交（最多 {view['recent_total_limit']} 条，"
                "按品质分组，组内时间倒序）"
            )
        elif view.get("recent_total_limit") is not None:
            recent_heading = (
                f"最近成交（最多 {view['recent_total_limit']} 条，按时间倒序）"
            )
        else:
            recent_heading = (
                f"最近成交（每品质最多 {view['recent_limit']} 条，按时间倒序）"
            )
        lines.extend(["", SEP, recent_heading])
        if view.get("history_page"):
            lines.append(
                f"翻页：/sz 拍卖历史 {view.get('short') or view.get('item_id')} <页码>"
            )
        if is_non_artifact:
            lines.append("  名称  成交价  单价  时间")
    if view["recent_groups"]:
        for group in view["recent_groups"]:
            label = str(group.get("label") or "").split("（", 1)[0]
            if label:
                lines.append(f"【{label}】")
            for row in group["rows"]:
                marker_text = row.get("lowest_label") or (
                    "最低单价" if is_non_artifact else "最低价"
                )
                marker = f" [{marker_text}]" if row.get("lowest") else ""
                if is_non_artifact:
                    row_name = row["name"] if label else _text_name(row)
                    lines.append(
                        f"  {row_name}{marker}  {row['price']}  "
                        f"{row['unit_price']}  {row['time']}"
                    )
                else:
                    amount = f" ×{row['amount']}" if row["amount"] > 1 else ""
                    lines.append(
                        f"  {row['name']}{marker}  {row['price']}{amount}  {row['time']}"
                    )
    else:
        lines.append("暂无成交记录")
    if view["quality_filter"] is None and not view.get("non_artifact"):
        lines.append("")
        lines.append("可按品质筛选：物品名 + 白/绿/蓝/粉/红/金（或 常见/罕见/特殊/稀有/独特/传奇）")
    lines.extend([
        SEP,
        view.get("data_note")
        or "数据来自官方 API｜价格随时变化｜时间为 UTC+8（北京时间）",
    ])
    return _truncate("\n".join(lines))


def parse_appraisal_query(
    argument: str,
) -> tuple[str, int | None, int | None]:
    """Split ``item [quality] [+level]`` for the artifact appraisal command.

    Level accepts ``+15``, ``＋15`` or a bare ``15``; quality accepts the same
    aliases as auction filters.  Both are optional and may appear in either
    order (``原子 金 +15`` / ``原子 +15 金``).
    """
    # Users often omit spaces around the level: 马莲 金＋0 / 马莲＋0 金.
    # Split sign+digits without touching item names without levels.
    raw = re.sub(
        r"([+＋])([0-9]{1,2})(?![0-9])",
        lambda match: f" {match.group(1)}{match.group(2)} ",
        str(argument or ""),
    )
    text = " ".join(raw.split())
    if not text:
        return "", None, None
    parts = text.split(" ")
    quality: int | None = None
    level: int | None = None
    for _ in range(2):
        if len(parts) < 2:
            break
        last = parts[-1]
        if level is None:
            match = re.fullmatch(r"[+＋](\d{1,2})", last)
            if match is not None:
                value = int(match.group(1))
                if 0 <= value <= 15:
                    level = value
                    parts.pop()
                    continue
        if quality is None:
            value = QUALITY_ALIASES.get(last.lower())
            if value is not None:
                quality = value
                parts.pop()
                continue
        if level is None and last.isdigit() and 0 <= int(last) <= 15:
            level = int(last)
            parts.pop()
            continue
        break
    return " ".join(parts).strip(), quality, level


APPRAISAL_MIN_SAMPLE = 5
APPRAISAL_WINDOWS = (7, 30)


def _appraisal_weighted_quantile(
    rows: list[dict[str, Any]], quantile: float
) -> int | None:
    ordered = sorted(rows, key=lambda row: int(row.get("price") or 0))
    total = sum(max(1, int(row.get("amount") or 1)) for row in ordered)
    if total <= 0:
        return None
    target = total * max(0.0, min(1.0, quantile))
    accumulated = 0
    for row in ordered:
        accumulated += max(1, int(row.get("amount") or 1))
        if accumulated >= target:
            return int(row.get("price") or 0)
    return int(ordered[-1].get("price") or 0) if ordered else None


def _appraisal_stats(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    prices = [int(row["price"]) for row in rows if int(row.get("price") or 0) > 0]
    if not prices:
        return None
    total_units = sum(max(1, int(row.get("amount") or 1)) for row in rows)
    weighted_total = sum(
        int(row["price"]) * max(1, int(row.get("amount") or 1))
        for row in rows
        if int(row.get("price") or 0) > 0
    )
    return {
        "count": len(prices),
        "units": total_units,
        "min": min(prices),
        "max": max(prices),
        "median": _appraisal_weighted_quantile(rows, 0.5),
        "p25": _appraisal_weighted_quantile(rows, 0.25),
        "p75": _appraisal_weighted_quantile(rows, 0.75),
        "avg": int(weighted_total / total_units) if total_units else None,
    }


def _appraisal_history_rows(
    payload: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    entries = payload.get("prices") if isinstance(payload, dict) else None
    rows: list[dict[str, Any]] = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        amount = max(1, _safe_int(entry.get("amount")) or 1)
        price = _unit_price(entry.get("price"), amount)
        if price is None or price <= 0:
            continue
        quality = _quality_of(entry)
        rows.append(
            {
                "price": int(price),
                "amount": amount,
                "quality": 0 if quality is None else quality,
                "level": _level_of(entry),
                "dt": _parse_dt(entry.get("time")),
            }
        )
    return rows


def _appraisal_lot_rows(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    entries = payload.get("lots") if isinstance(payload, dict) else None
    rows: list[dict[str, Any]] = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        amount = max(1, _safe_int(entry.get("amount")) or 1)
        buyout = _unit_price(entry.get("buyoutPrice"), amount)
        current = _unit_price(entry.get("currentPrice"), amount)
        if not current:
            current = _unit_price(entry.get("startPrice"), amount)
        if not buyout and not current:
            continue
        quality = _quality_of(entry)
        rows.append(
            {
                "buyout": int(buyout) if buyout and buyout > 0 else None,
                "current": int(current) if current and current > 0 else None,
                "amount": amount,
                "quality": 0 if quality is None else quality,
                "level": _level_of(entry),
                "end": _parse_dt(entry.get("endTime")),
            }
        )
    return rows


def _appraisal_sample(
    rows: list[dict[str, Any]], now: datetime
) -> tuple[list[dict[str, Any]], int | None]:
    timed = [row for row in rows if row.get("dt") is not None]
    recent: list[dict[str, Any]] = []
    for days in APPRAISAL_WINDOWS:
        cutoff = now - timedelta(days=days)
        subset = [row for row in timed if row["dt"] >= cutoff]
        if len(subset) >= APPRAISAL_MIN_SAMPLE:
            return subset, days
        if days == APPRAISAL_WINDOWS[-1] and subset:
            # Keep the 30-day window even when the sample is small; mixing in
            # year-old sales would make min/max misleading.
            recent = subset
    if recent:
        return recent, APPRAISAL_WINDOWS[-1]
    if timed:
        return timed, None
    return rows, None


def _appraisal_window_label(days: int | None, rows: list[dict[str, Any]]) -> str:
    if days is not None:
        return f"近 {days} 天"
    dates = [row["dt"] for row in rows if row.get("dt") is not None]
    if dates:
        span = max(1, (max(dates) - min(dates)).days + 1)
        return f"全部记录（约 {span} 天）"
    return "全部记录"


def _appraisal_active_summary(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    buyouts = [int(row["buyout"]) for row in rows if row.get("buyout")]
    currents = [int(row["current"]) for row in rows if row.get("current")]
    return {
        "count": len(rows),
        "lowest_buyout": min(buyouts) if buyouts else None,
        "lowest_current": min(currents) if currents else None,
    }


def _appraisal_level_rows(
    history: list[dict[str, Any]],
    lots: list[dict[str, Any]],
    now: datetime,
    *,
    level_filter: int | None,
) -> list[dict[str, Any]]:
    levels: set[int] = {0}
    levels.update(int(row.get("level") or 0) for row in history)
    levels.update(int(row.get("level") or 0) for row in lots)
    if level_filter is not None:
        levels = {level_filter}
    result: list[dict[str, Any]] = []
    for level in sorted(levels):
        level_history = [
            row for row in history if int(row.get("level") or 0) == level
        ]
        level_lots = [row for row in lots if int(row.get("level") or 0) == level]
        sample, days = _appraisal_sample(level_history, now)
        stats = _appraisal_stats(sample)
        active = _appraisal_active_summary(level_lots)
        if stats is None and active["count"] == 0:
            continue
        result.append(
            {
                "level": level,
                "label": f"+{level}",
                "stats": stats,
                "active": active,
                "window": _appraisal_window_label(days, sample),
            }
        )
    return result


def _appraisal_quality_rows(
    history: list[dict[str, Any]],
    lots: list[dict[str, Any]],
    now: datetime,
) -> list[dict[str, Any]]:
    qualities = {int(row.get("quality") or 0) for row in history}
    qualities.update(int(row.get("quality") or 0) for row in lots)
    result: list[dict[str, Any]] = []
    for quality in sorted(qualities, reverse=True):
        q_history = [
            row for row in history if int(row.get("quality") or 0) == quality
        ]
        q_lots = [row for row in lots if int(row.get("quality") or 0) == quality]
        sample, days = _appraisal_sample(q_history, now)
        stats = _appraisal_stats(sample)
        active = _appraisal_active_summary(q_lots)
        if stats is None and active["count"] == 0:
            continue
        result.append(
            {
                "quality": quality,
                "label": quality_label(quality),
                "color": _quality_color(quality),
                "stats": stats,
                "active": active,
                "window": _appraisal_window_label(days, sample),
            }
        )
    return result


def _appraisal_item_name(item: dict[str, Any]) -> str:
    zh = str(item.get("zh") or "").strip()
    en = str(item.get("en") or "").strip()
    if zh and en and en.lower() not in zh.lower():
        return f"{zh}（{en}）"
    return zh or en or str(item.get("id") or "")


def build_appraisal_view(
    item: dict[str, Any],
    history_payload: dict[str, Any] | None,
    lots_payload: dict[str, Any] | None,
    region: str,
    *,
    quality_filter: int | None = None,
    level_filter: int | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build a price-appraisal view for a single artifact.

    ``level_filter`` is the artifact enhancement level (+0..+15); quality and
    level both narrow history and active lots.  The returned view is shared by
    the text fallback and the Pillow card.
    """
    now = now or datetime.now(timezone.utc)
    history = _appraisal_history_rows(history_payload)
    lots = _appraisal_lot_rows(lots_payload)
    if quality_filter is not None:
        history = [
            row for row in history if int(row.get("quality") or 0) == quality_filter
        ]
        lots = [
            row for row in lots if int(row.get("quality") or 0) == quality_filter
        ]
    selected_history = history
    selected_lots = lots
    if level_filter is not None:
        selected_history = [
            row for row in history if int(row.get("level") or 0) == level_filter
        ]
        selected_lots = [
            row for row in lots if int(row.get("level") or 0) == level_filter
        ]

    sample, days = _appraisal_sample(selected_history, now)
    stats = _appraisal_stats(sample)
    active = _appraisal_active_summary(selected_lots)
    level_rows = _appraisal_level_rows(
        history,
        lots,
        now,
        level_filter=level_filter,
    )
    quality_rows = (
        _appraisal_quality_rows(selected_history, selected_lots, now)
        if level_filter is not None and quality_filter is None
        else []
    )

    median = stats.get("median") if stats else None
    lowest_buyout = active.get("lowest_buyout")
    delta_pct: float | None = None
    verdict_label = "样本不足"
    verdict_color = "#8FA2B8"
    verdict_hint = ""
    if stats is None and active["count"] == 0:
        verdict_label = "暂无数据"
        verdict_hint = "该神器/等级暂时没有成交和在售记录"
    elif stats is None:
        verdict_label = "暂无成交样本"
        verdict_hint = "只有当前在售，暂无历史成交可对比"
    elif lowest_buyout is None:
        verdict_label = "暂无买断在售"
        verdict_hint = "当前只有竞拍或没有在售，无法对比买断价"
    elif median and level_filter is None:
        # Mixing +0 and +15 into one median makes a "high/low" verdict
        # meaningless; show the overview and ask for a level instead.
        verdict_label = "全等级概览"
        verdict_hint = "指定 +等级 查看该等级的价格判断"
    elif median:
        delta_pct = (lowest_buyout - median) / median * 100
        if delta_pct <= -20:
            verdict_label = f"当前在售 +{level_filter} 最低买断明显低于中位价"
            verdict_color = "#54D6A1"
        elif delta_pct <= -8:
            verdict_label = f"当前在售 +{level_filter} 最低买断低于中位价"
            verdict_color = "#54D6A1"
        elif delta_pct <= 8:
            verdict_label = f"当前在售 +{level_filter} 最低买断接近中位价"
            verdict_color = "#4EA8FF"
        elif delta_pct <= 20:
            verdict_label = f"当前在售 +{level_filter} 最低买断高于中位价"
            verdict_color = "#FFB454"
        else:
            verdict_label = f"当前在售 +{level_filter} 最低买断明显高于中位价"
            verdict_color = "#FF7A5C"
    if stats is not None and stats.get("count", 0) < APPRAISAL_MIN_SAMPLE:
        verdict_label += "（样本较少）"

    scope: list[str] = []
    if quality_filter is not None:
        scope.append(quality_label(quality_filter))
    if level_filter is not None:
        scope.append(f"+{level_filter}")
    if not scope:
        scope.append("全部等级")
    if quality_filter is None:
        scope.append("全部品质")

    notes: list[str] = []
    if level_filter is None:
        notes.append("未指定等级：概览为全部等级混合统计，等级明细见下表。")
    if quality_filter is None:
        notes.append("未指定品质：成交价混合了所有品质，指定品质后更准确。")
    if stats is not None and stats.get("count", 0) < APPRAISAL_MIN_SAMPLE:
        notes.append(f"样本仅 {stats['count']} 笔，估价波动较大，仅供参考。")
    if lowest_buyout is not None and median and delta_pct is not None:
        notes.append(
            f"当前在售 +{level_filter} 最低买断比该等级中位价 {delta_pct:+.1f}%；"
            "买断价可能已被抢购，请以游戏内为准。"
        )
    elif lowest_buyout is not None and median:
        notes.append(
            "当前在售最低买断来自全部等级混合；指定 +等级 后可对比该等级中位价。"
        )
    if not notes:
        notes.append("估价基于近期成交与当前在售，价格随时变化。")

    return {
        "title": "STALZONE · 神器估价",
        "item_id": str(item.get("id") or ""),
        "name": _appraisal_item_name(item),
        "short_name": str(item.get("zh") or item.get("en") or item.get("id") or ""),
        "en": str(item.get("en") or ""),
        "quality": quality_filter,
        "quality_label": (
            quality_label(quality_filter) if quality_filter is not None else "全部品质"
        ),
        "level": level_filter,
        "level_label": f"+{level_filter}" if level_filter is not None else "全部等级",
        "scope": "｜".join(scope),
        "region": str(region or "EU").upper(),
        "generated_at": now.astimezone(CST).strftime("%Y-%m-%d %H:%M"),
        "sample_label": _appraisal_window_label(days, sample),
        "sample_count": stats.get("count") if stats else 0,
        "sample_units": stats.get("units") if stats else 0,
        "sample_from": (
            min((row["dt"] for row in sample if row.get("dt")), default=None)
        ),
        "sample_to": (
            max((row["dt"] for row in sample if row.get("dt")), default=None)
        ),
        "stats": stats,
        "active": active,
        "delta_pct": delta_pct,
        "verdict": {
            "label": verdict_label,
            "color": verdict_color,
            "hint": verdict_hint,
        },
        "buy_line": median,
        "steal_line": stats.get("p25") if stats else None,
        "sell_line": stats.get("p75") if stats else None,
        "levels": level_rows,
        "qualities": quality_rows,
        "notes": notes,
        "empty": stats is None and active["count"] == 0,
        "icon_url": str(item.get("icon") or ""),
        "item_color": str(item.get("color") or ""),
    }


def _appraisal_money(value: Any) -> str:
    number = _safe_int(value)
    return "—" if number is None else f"{number:,}"


def format_appraisal_text(view: dict[str, Any] | None) -> str:
    if not isinstance(view, dict):
        return "估价数据暂不可用，请稍后重试。"
    if view.get("empty"):
        return _card(
            "STALZONE · 神器估价",
            [
                f"{view.get('name')}｜{view.get('scope')}｜{view.get('region')}",
                "暂无成交和在售记录",
            ],
            [("说明", ["该神器/等级目前没有可用的成交或买断在售数据。"])],
            "官方 API + SC CORE 存档（如有）｜价格为卢布｜估价仅供参考",
        )
    stats = view.get("stats") or {}
    active = view.get("active") or {}
    subtitle = [
        f"{view.get('name')}｜{view.get('scope')}｜{view.get('region')}",
        f"{view.get('sample_label')} · {int(view.get('sample_count') or 0)} 笔成交",
    ]
    overview: list[str] = []
    if stats:
        overview.extend(
            [
                f"中位价：{_appraisal_money(stats.get('median'))}",
                f"最低成交：{_appraisal_money(stats.get('min'))}",
                f"最高成交：{_appraisal_money(stats.get('max'))}",
                f"P25：{_appraisal_money(stats.get('p25'))}｜"
                f"P75：{_appraisal_money(stats.get('p75'))}",
            ]
        )
    else:
        overview.append("暂无成交样本")
    if active.get("lowest_buyout") is not None:
        delta = view.get("delta_pct")
        delta_text = f"（{delta:+.1f}%）" if delta is not None else ""
        overview.append(
            f"当前在售最低买断：{_appraisal_money(active.get('lowest_buyout'))}{delta_text}"
        )
        overview.append(f"在售：{int(active.get('count') or 0)} 条")
    elif active.get("lowest_current") is not None:
        overview.append(
            f"当前最低竞拍：{_appraisal_money(active.get('lowest_current'))}"
            f"（买断暂无）"
        )
    else:
        overview.append("当前无在售买断")
    verdict = view.get("verdict") or {}
    verdict_line = str(verdict.get("label") or "—")
    if verdict.get("hint"):
        verdict_line += f"（{verdict.get('hint')}）"
    overview.append(f"判断：{verdict_line}")
    if stats:
        if view.get("level") is not None:
            overview.append(
                f"合理买价：≤ {_appraisal_money(view.get('buy_line'))}｜"
                f"捡漏线：≤ {_appraisal_money(view.get('steal_line'))}"
            )
        else:
            overview.append(
                f"全等级参考中位：{_appraisal_money(view.get('buy_line'))}｜"
                "指定 +等级 查看该等级合理买价"
            )

    sections: list[tuple[str, list[str]]] = [("价格概览", overview)]
    level_lines: list[str] = []
    for row in view.get("levels") or []:
        row_stats = row.get("stats") or {}
        row_active = row.get("active") or {}
        level_lines.append(
            f"{row.get('label')}  {int(row_stats.get('count') or 0)} 笔  "
            f"{_appraisal_money(row_stats.get('min'))} / "
            f"{_appraisal_money(row_stats.get('median'))} / "
            f"{_appraisal_money(row_stats.get('max'))}  "
            f"在售 {_appraisal_money(row_active.get('lowest_buyout'))}"
        )
    if level_lines:
        sections.append(("等级明细（最低 / 中位 / 最高）", level_lines))
    quality_lines: list[str] = []
    for row in view.get("qualities") or []:
        row_stats = row.get("stats") or {}
        row_active = row.get("active") or {}
        quality_lines.append(
            f"{row.get('label')}  {int(row_stats.get('count') or 0)} 笔  "
            f"{_appraisal_money(row_stats.get('median'))}  "
            f"在售 {_appraisal_money(row_active.get('lowest_buyout'))}"
        )
    if quality_lines:
        sections.append(("品质明细", quality_lines))
    notes = [str(note) for note in (view.get("notes") or []) if note]
    if notes:
        sections.append(("提示", notes))
    return _card(
        "STALZONE · 神器估价",
        subtitle,
        sections,
        "官方 API + SC CORE 存档（如有）｜价格为卢布｜估价仅供参考，不构成交易建议",
        limit=5000,
    )


def format_auction(
    item_id: str,
    lots_payload: dict[str, Any] | None,
    history_payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
    item_label: str | None = None,
    quality_filter: int | None = None,
    before: datetime | None = None,
    history_limit: int | None = None,
    non_artifact: bool = False,
) -> str:
    view = build_auction_view(
        item_id,
        lots_payload,
        history_payload,
        region,
        now=now,
        item_label=item_label,
        quality_filter=quality_filter,
        before=before,
        history_limit=history_limit,
        non_artifact=non_artifact,
    )
    if view is None and quality_filter is not None:
        return f"没有找到{quality_label(quality_filter)}的在售或成交记录。"
    return format_auction_text(view)


def format_elapsed_hms(seconds: Any) -> str:
    """Format a duration as ``Xh MMm SSs`` with two-digit minutes/seconds."""
    try:
        total = max(0, int(float(seconds)))
    except (TypeError, ValueError):
        total = 0
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}小时{minutes:02d}分{secs:02d}秒"


def build_emission_view(
    payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the shared text/image model for an emission query.

    The headline counts from the end of the last completed emission.  While an
    emission is in progress the useful number is its current duration, so the
    headline switches to "本次风暴已持续" and the previous storm stays visible
    as secondary information.
    """
    if not isinstance(payload, dict):
        return {}

    current = _parse_dt(payload.get("currentStart"))
    previous_start = _parse_dt(payload.get("previousStart"))
    previous_end = _parse_dt(payload.get("previousEnd"))
    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_utc = now_utc.astimezone(timezone.utc)
    now_cst = now_utc.astimezone(CST)

    active = current is not None
    if active:
        reference = current
        headline = "本次风暴已持续"
        state_key = "active"
        state_label = "风暴进行中"
        reference_line = f"本次风暴开始：{_fmt_dt(current, with_year=True)}"
    else:
        reference = previous_end or previous_start
        headline = "距离上次风暴"
        state_key = "idle" if reference else "unknown"
        state_label = "无辐射爆发" if reference else "暂无数据"
        if previous_end:
            reference_line = f"上次风暴结束：{_fmt_dt(previous_end, with_year=True)}"
        elif previous_start:
            reference_line = f"上次风暴开始：{_fmt_dt(previous_start, with_year=True)}"
        else:
            reference_line = "API 未返回上次风暴记录"

    elapsed_seconds = (
        max(0, int((now_utc - reference).total_seconds()))
        if reference is not None
        else None
    )
    elapsed_text = (
        format_elapsed_hms(elapsed_seconds)
        if elapsed_seconds is not None
        else "暂无数据"
    )

    details: list[str] = []
    if active:
        if previous_start or previous_end:
            details.append(f"上次风暴：{_fmt_dt(previous_start, with_year=True)} 开始")
            details.append(f"结束：{_fmt_dt(previous_end, with_year=True)}")
        else:
            details.append("API 未返回上次风暴记录")
    else:
        if previous_end and previous_start:
            details.append(f"上次开始：{_fmt_dt(previous_start, with_year=True)}")
        if not reference:
            details.append("API 未返回上次风暴记录")

    return {
        "region": str(region).upper(),
        "now": now_cst.strftime("%Y-%m-%d %H:%M:%S"),
        "state_key": state_key,
        "state_label": state_label,
        "headline": headline,
        "elapsed_seconds": elapsed_seconds,
        "elapsed_text": elapsed_text,
        "reference_line": reference_line,
        "details": details[:2],
        "footer": "官方 API 不提供下一次爆发时间｜" + UTC_NOTE,
    }


def build_emission_alert_view(
    payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the proactive emission-start alert shown by the background task."""
    if not isinstance(payload, dict):
        return {}
    current = parse_auction_time(payload.get("currentStart"))
    if current is None:
        return {}
    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_utc = now_utc.astimezone(timezone.utc)
    start = current.astimezone(CST)
    elapsed = max(0, int((now_utc - current).total_seconds()))
    if elapsed >= 3600:
        elapsed_text = format_elapsed_hms(elapsed)
    elif elapsed >= 60:
        elapsed_text = f"{elapsed // 60}分{elapsed % 60:02d}秒"
    else:
        elapsed_text = f"{elapsed}秒"
    return {
        "region": str(region).upper(),
        "headline": "风暴已开始",
        "start_time": start.strftime("%Y-%m-%d %H:%M:%S") + " UTC+8",
        "start_clock": start.strftime("%H:%M"),
        "start_date": start.strftime("%Y-%m-%d"),
        "elapsed_text": elapsed_text,
        "artifact_notice": "风暴结束后 30 分钟内将伴随神器爆发",
        "artifact_tip": "Tip：神器会在大世界的各处异常点中生成",
        "more_tip": "更多功能：sz help 获取菜单",
        "state_label": "风暴进行中",
        "footer": "自动检测 · 官方 API · UTC+8",
        "text": chr(10).join(
            [
                f"辐射风暴已开始｜{str(region).upper()}",
                f"实际开始：{start.strftime('%Y-%m-%d %H:%M:%S')} UTC+8",
                f"当前已持续：{elapsed_text}",
                "风暴结束后 30 分钟内将伴随神器爆发。",
                "请尽快上线。",
                "Tip：神器会在大世界的各处异常点中生成",
                "更多功能：sz help 获取菜单",
            ]
        ),
    }


def format_emission(
    payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
    view: dict[str, Any] | None = None,
) -> str:
    view = view if isinstance(view, dict) and view else build_emission_view(
        payload, region, now=now
    )
    if not view:
        return "未找到辐射爆发数据，请检查区服配置。"

    return _card(
        "STALZONE · 辐射爆发",
        [f"{view['region']}｜{view['now']} UTC+8"],
        [
            (view["headline"], [view["elapsed_text"], f"当前：{view['state_label']}"]),
            ("上次爆发", [view["reference_line"], *view["details"]]),
        ],
        view["footer"],
    )


MAX_AUCTION_ACTIVE_ROWS = 30

STAT_PRIORITY = [
    "level",
    "character_level",
    "kil",
    "ast",
    "dea",
    "bul-dea",
    "exp-dea",
    "ble-to-dea",
    "npc-kil",
    "mut-kil",
    "kills-ops",
    "kills-bf",
    "deaths-bf",
    "won-bf",
    "lost-bf",
    "pres-kills",
    "pres-deaths",
    "completed-ops",
    "playtime",
]


def _profile_stat_rows(stats: Any) -> list[str]:
    entries: list[tuple[int, int, str, str]] = []
    if isinstance(stats, list):
        for index, stat in enumerate(stats):
            if not isinstance(stat, dict):
                continue
            stat_id = str(stat.get("id") or "").strip()
            value = _stat_value(stat.get("value"))
            if not stat_id or value in (None, ""):
                continue
            key = stat_id.lower()
            if key not in STAT_LABELS:
                continue
            label = STAT_LABELS[key]
            if str(stat.get("type") or "").upper() == "DURATION":
                shown = _fmt_duration(value)
            elif isinstance(value, float):
                shown = round(value, 2)
            else:
                shown = value
            rank = STAT_PRIORITY.index(key) if key in STAT_PRIORITY else len(STAT_PRIORITY)
            if isinstance(shown, int) and abs(shown) >= 1000:
                shown = f"{shown:,}"
            entries.append((rank, index, label, str(shown)))

    entries.sort(key=lambda item: (item[0], item[1]))
    rows = [f"{label}：{shown}" for _, _, label, shown in entries]
    return rows or ["官方 API 未返回可读统计字段"]


HQ_PVP_DEATH_KEYS = (
    "bul-dea",
    "col-dea",
    "exp-dea",
    "ble-to-dea",
)


def calculate_hq_pvp_score(stats: Any) -> dict[str, Any] | None:
    """Apply the current StalzoneHQ Open World PvP formula.

    Kills exclude battlefield (团竞) kills; PvP deaths exclude battlefield
    deaths and use only bullet/melee/explosion/bleeding deaths.  The score is
    floored to an integer, matching the public HQ player page.
    """
    if not isinstance(stats, list):
        return None
    values = {
        str(stat.get("id", "")).lower(): _stat_value(stat.get("value"))
        for stat in stats
        if isinstance(stat, dict)
    }
    kills_total = _safe_int(values.get("kil", values.get("kills")))
    kills_bf = _safe_int(values.get("kills-bf")) or 0
    assists = _safe_int(values.get("ast", values.get("assists")))
    deaths_bf = _safe_int(values.get("deaths-bf")) or 0
    deaths_components = sum(
        _safe_int(values.get(key)) or 0
        for key in HQ_PVP_DEATH_KEYS
    )
    deaths_pvp = max(0, deaths_components - deaths_bf)
    if kills_total is None or assists is None or deaths_pvp <= 0:
        return None
    kills_pvp = max(0, kills_total - kills_bf)
    score = ((kills_pvp + assists * 0.5) / (deaths_pvp * 0.33)) * 1000

    deaths_total = _safe_int(values.get("dea")) or 0
    anomaly_deaths = _safe_int(values.get("ano-dea")) or 0
    wins_personal = _safe_int(values.get("won-fights-personal")) or 0
    wins_equal = _safe_int(values.get("won-fights-equal")) or 0
    wins = wins_personal + wins_equal
    fights_total = _safe_int(values.get("fights-part")) or 0
    losses = 0
    for key in ("lost-fights", "lost-fights-personal", "lost-fights-equal"):
        losses += _safe_int(values.get(key)) or 0
    if fights_total <= 0:
        fights_total = wins + losses
    if losses <= 0 and fights_total >= wins:
        losses = fights_total - wins
    if fights_total <= 0:
        fights_total = wins + losses
    win_rate = (wins * 100.0 / fights_total) if fights_total > 0 else None

    bf_wins = _safe_int(values.get("won-bf")) or 0
    bf_losses = _safe_int(values.get("lost-bf")) or 0
    bf_total = _safe_int(values.get("part-bf")) or (bf_wins + bf_losses)
    return {
        "score": int(score),
        "kills": kills_pvp,
        "kills_total": kills_total,
        "kills_bf": kills_bf,
        "assists": assists,
        "deaths": deaths_pvp,
        "deaths_total": deaths_total,
        "deaths_bf": deaths_bf,
        "anomaly_deaths": anomaly_deaths,
        "kd": kills_pvp / deaths_pvp,
        "kd_total": (kills_total / deaths_total) if deaths_total > 0 else None,
        "pvp_kd": kills_pvp / deaths_pvp,
        "wins": wins,
        "wins_personal": wins_personal,
        "wins_equal": wins_equal,
        "losses": losses,
        "fights_total": fights_total,
        "win_rate": win_rate,
        "bf_wins": bf_wins,
        "bf_losses": bf_losses,
        "bf_total": bf_total,
        "bf_kills": kills_bf,
        "bf_deaths": deaths_bf,
    }

def _hq_detail_lines(hq: dict[str, Any]) -> list[str]:
    def rate(value: Any) -> str:
        return f"{float(value):.1f}%" if value is not None else "—"

    kd_total = f"{hq['kd_total']:.2f}" if hq.get("kd_total") is not None else "—"
    return [
        (
            f"击杀总数：{hq['kills_total']:,}（团竞 {hq['kills_bf']:,}）"
            f"｜总死亡：{hq['deaths_total']:,}（含 PvE）"
        ),
        (
            f"异常死亡：{hq['anomaly_deaths']:,}"
            f"｜K/D：{kd_total}"
            f"｜PvP K/D：{hq['pvp_kd']:.2f}"
        ),
        (
            f"对决胜场：{hq['wins']:,}（个人 {hq['wins_personal']:,} / "
            f"平等 {hq['wins_equal']:,}）"
        ),
        (
            f"胜率：{rate(hq.get('win_rate'))}"
            f"（{hq['losses']:,} 负 / {hq['fights_total']:,} 场）"
        ),
        (
            f"团竞：胜 {hq['bf_wins']:,} / 负 {hq['bf_losses']:,}"
            f"｜击杀 {hq['bf_kills']:,} / 死亡 {hq['bf_deaths']:,}"
        ),
    ]


def _combined_profile_stat_rows(
    raw_rows: list[str], hq: dict[str, Any]
) -> list[str]:
    def num(value: Any, digits: int = 2) -> str:
        return f"{float(value):.{digits}f}" if value is not None else "—"

    def pct(value: Any) -> str:
        return f"{float(value):.1f}%" if value is not None else "—"

    rows = [
        f"击杀总数（kil）：{hq['kills_total']:,}",
        f"团竞：击杀 {hq['bf_kills']:,} / 死亡 {hq['bf_deaths']:,}",
        f"开放世界击杀：{hq['kills']:,}",
        f"助攻：{hq['assists']:,}",
        f"总死亡（含 PvE）：{hq['deaths_total']:,}",
        f"大世界 PvP 死亡（估算）：{hq['deaths']:,}",
        f"异常死亡：{hq['anomaly_deaths']:,}",
        f"K/D（总）：{num(hq.get('kd_total'))}",
        f"PvP K/D：{num(hq.get('pvp_kd'))}",
        f"对决胜场：{hq['wins']:,}（个人 {hq['wins_personal']:,} / 平等 {hq['wins_equal']:,}）",
        f"胜率：{pct(hq.get('win_rate'))}（{hq['losses']:,} 负 / {hq['fights_total']:,} 场）",
        f"团竞战绩：胜 {hq['bf_wins']:,} / 负 {hq['bf_losses']:,}",
    ]
    excluded = {
        "击杀（kil）",
        "助攻",
        "总死亡",
        "团竞击杀",
        "团竞死亡",
        "团竞胜场",
        "团竞败场",
    }
    for row in raw_rows:
        label = row.partition("：")[0]
        if label not in excluded:
            rows.append(row)
    return rows


def build_profile_view(
    payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
    lunar: dict[str, Any] | None = None,
    lunar_url: str | None = None,
    hq_url: str | None = None,
) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload.get("username"):
        return {}
    try:
        from .pda_format import strip_pda_formatting
    except ImportError:
        from pda_format import strip_pda_formatting

    now = (now or datetime.now(timezone.utc)).astimezone(CST)
    name = str(payload.get("username"))
    status_raw = str(payload.get("status") or "")
    status_key = status_raw.strip().casefold()
    status_presence = STATUS_LABELS.get(status_key)
    bio = "" if status_presence else status_raw.strip()
    bio_lines: list[str] = []
    if bio:
        plain_bio = strip_pda_formatting(bio)
        bio_lines = [line.rstrip() for line in plain_bio.splitlines()]
        while bio_lines and not bio_lines[0].strip():
            bio_lines.pop(0)
        while bio_lines and not bio_lines[-1].strip():
            bio_lines.pop()

    alliance_raw = str(payload.get("alliance") or "")
    alliance = ALLIANCE_LABELS.get(alliance_raw.lower(), alliance_raw or "未知")
    last_login = _fmt_dt(payload.get("lastLogin"), with_year=True)
    state = status_presence or ("公开资料" if bio else "未知")

    basics = [
        f"阵营：{alliance}",
        f"状态：{state}",
        f"最后登录：{last_login}",
    ]

    clan = payload.get("clan") if isinstance(payload.get("clan"), dict) else {}
    info = clan.get("info") if isinstance(clan.get("info"), dict) else {}
    member = clan.get("member") if isinstance(clan.get("member"), dict) else {}
    clan_rows: list[str] = []
    if info.get("name"):
        clan_name = str(info.get("name"))
        tag = info.get("tag")
        clan_label = f"{clan_name} [{tag}]" if tag else clan_name
        rank = member.get("rank") or "未知"
        clan_level = info.get("level")
        clan_rows.append(clan_label)
        clan_rows.append(f"职位：{rank}｜战队等级：{clan_level if clan_level is not None else '未知'}")
    else:
        clan_rows.append("—")

    hq = calculate_hq_pvp_score(payload.get("stats"))
    if hq:
        hq["detail_lines"] = _hq_detail_lines(hq)
    raw_stat_rows = _profile_stat_rows(payload.get("stats"))
    stat_rows = _combined_profile_stat_rows(raw_stat_rows, hq) if hq else raw_stat_rows

    lunar_rows: list[str] = []
    lunar_heading = "战队战报（Lunar 第三方）"
    player = lunar.get("player") if isinstance(lunar, dict) and isinstance(lunar.get("player"), dict) else {}
    if player:
        def num(key: str) -> str:
            value = player.get(key)
            if value is None:
                return "—"
            if isinstance(value, float):
                return f"{value:.2f}"
            number = _safe_int(value)
            return f"{number:,}" if number is not None else str(value)

        lunar_rows.append(
            f"K/D：{num('kd')}｜KDA：{num('kda')}｜战斗分：{num('total_score')}"
        )
        lunar_rows.append(
            f"场次：{num('matches_count')}｜击杀：{num('total_kills')}"
            f"｜死亡：{num('total_deaths')}｜助攻：{num('total_assists')}"
        )
        if player.get("clan_name"):
            tag = player.get("clan_tag")
            lunar_rows.append(
                f"战队：{player.get('clan_name')}" + (f" [{tag}]" if tag else "")
            )
        matches = lunar.get("matches")
        if isinstance(matches, list) and matches:
            recent = [m for m in matches if isinstance(m, dict)][:2]
            for match in recent:
                result = {"win": "胜", "loss": "负"}.get(
                    str(match.get("result")), match.get("result") or "—"
                )
                lunar_rows.append(
                    f"最近：{match.get('date', '—')} vs {match.get('opponent', '—')}"
                    f" {result}｜{match.get('kills', 0)}/{match.get('deaths', 0)}"
                    f"｜{match.get('score', 0)} 分"
                )
    elif lunar_url:
        lunar_heading = "更多战斗统计"
        lunar_rows.append("Lunar 未返回该玩家的战队战报（未收录或服务不可达）；可点击下方链接查看")

    displayed = payload.get("displayedAchievements")
    achievements = [str(x) for x in displayed[:5]] if isinstance(displayed, list) else []

    footer = "官方公开资料"
    if player:
        footer += " + Lunar 第三方战队战报"
    if lunar_url:
        footer += f"｜{lunar_url}"
    if hq_url:
        footer += f"｜HQ：{hq_url}"

    return {
        "name": name,
        "region": str(region).upper(),
        "alliance": alliance,
        "alliance_raw": alliance_raw,
        "state": state,
        "bio": bio,
        "bio_lines": bio_lines,
        "last_login": last_login,
        "clan_label": clan_rows[0] if info.get("name") else "—",
        "has_clan": bool(info.get("name")),
        "clan_rank": (member.get("rank") or "未知") if info.get("name") else "—",
        "clan_level": info.get("level") if info.get("name") else "—",
        "clan_rows": clan_rows,
        "hq": hq,
        "stat_rows": stat_rows,
        "lunar_rows": lunar_rows,
        "lunar_heading": lunar_heading,
        "lunar_url": lunar_url,
        "hq_url": hq_url,
        "achievements": achievements,
        "footer": footer,
        "now": now.strftime("%Y-%m-%d %H:%M"),
    }


def format_profile(
    payload: dict[str, Any] | None,
    region: str,
    *,
    now: datetime | None = None,
    lunar: dict[str, Any] | None = None,
    lunar_url: str | None = None,
    hq_url: str | None = None,
    view: dict[str, Any] | None = None,
) -> str:
    view = view if isinstance(view, dict) and view else build_profile_view(
        payload,
        region,
        now=now,
        lunar=lunar,
        lunar_url=lunar_url,
        hq_url=hq_url,
    )
    if not view:
        return "未找到相关数据，请检查物品 ID / 角色名是否正确。"

    basic_lines = [
        f"阵营：{view['alliance']}",
        f"状态：{view['state']}",
        f"最后登录：{view['last_login']}",
    ]
    sections: list[tuple[str, list[str]]] = [
        ("基本信息", basic_lines),
    ]
    if view.get("bio_lines"):
        sections.append(("简介", list(view["bio_lines"])))
    sections.append(("战队", list(view["clan_rows"])))

    hq = view.get("hq")
    if hq:
        sections.append(
            (
                "开放世界 PvP（StalzoneHQ 公式）",
                [
                    f"PvP Score：{hq['score']:,}",
                    f"开放世界击杀：{hq['kills']:,}｜助攻：{hq['assists']:,}｜大世界 PvP 死亡（估算）：{hq['deaths']:,}",
                    "公式：((开放世界击杀 + 助攻×0.5) ÷ (大世界 PvP 死亡估算×0.33)) × 1000，向下取整",
                    "注：HQ 页面显示的是其缓存分，可能与此实时统计值不同",
                ],
            )
        )
    sections.append(("官方统计", list(view["stat_rows"])))

    if view.get("lunar_rows"):
        sections.append((view["lunar_heading"], list(view["lunar_rows"])))
    if view.get("achievements"):
        sections.append(("展示成就", ["、".join(view["achievements"])]))

    return _card(
        "STALZONE · 角色资料",
        [f"{view['name']}｜{view['region']}", f"查询时间：{view['now']} UTC+8"],
        sections,
        view["footer"],
    )

def format_item(item: dict[str, Any], details: dict[str, Any] | None = None) -> str:
    details = details if isinstance(details, dict) else {}
    zh = str(item.get("zh") or "").strip()
    en = str(item.get("en") or "").strip()
    ru = str(item.get("ru") or "").strip()
    name = item.get("display") or zh or en or str(item.get("id") or "未知物品")
    rank = str(details.get("rank") or "").strip()
    category = str(item.get("cat") or "")
    name_aliases = [
        str(value).strip()
        for value in (item.get("name_aliases") or [])
        if str(value).strip()
    ]
    name_rows = [
        f"显示名称：{zh or en or name}"
        + ("（自定义）" if item.get("name_custom") else ""),
        f"英文名：{en or '—'}",
        f"物品 ID：{item.get('id', '未知')}",
    ]
    if name_aliases:
        shown = "、".join(name_aliases[:8])
        if len(name_aliases) > 8:
            shown += f" 等 {len(name_aliases)} 个"
        name_rows.append(f"别名：{shown}")
    identity = [
        f"类别：{item.get('cat_label') or item.get('cat') or '未知'}",
    ]
    if rank:
        identity.append(f"等级：{rank}")

    stats = details.get("stats")
    stat_rows: list[str] = []
    if isinstance(stats, list):
        normalized: list[tuple[str, str]] = []
        for stat in stats:
            if not isinstance(stat, dict):
                continue
            label = str(stat.get("label") or "").strip().rstrip(":")
            value = str(stat.get("value") or "").strip()
            if label and value:
                normalized.append((_item_stat_label(label, category), value))

        if category.startswith("artefact") and normalized:
            seen: set[str] = set()
            boundary: int | None = None
            for index, (label, _value) in enumerate(normalized):
                if label in seen:
                    boundary = index
                    break
                seen.add(label)
            base_rows: list[dict[str, Any]] = []
            additional_only: list[dict[str, Any]] = []
            for index, (label, value) in enumerate(normalized):
                is_additional = boundary is not None and index >= boundary
                if not is_additional:
                    base_rows.append({"label": label, "value": value, "extras": []})
                    continue
                base = next((row for row in base_rows if row["label"] == label), None)
                if base is not None:
                    if value not in base["extras"]:
                        base["extras"].append(value)
                    continue
                extra = next(
                    (row for row in additional_only if row["label"] == label), None
                )
                if extra is None:
                    additional_only.append(
                        {"label": label, "values": [value]}
                    )
                elif value not in extra["values"]:
                    extra["values"].append(value)
            for row in base_rows:
                if row["extras"]:
                    extras = "；".join(row["extras"])
                    stat_rows.append(
                        f"{row['label']}：{row['value']}（附加：{extras}）"
                    )
                else:
                    stat_rows.append(f"{row['label']}：{row['value']}")
            for row in additional_only:
                stat_rows.append(
                    f"{row['label']}（附加）：{'；'.join(row['values'])}"
                )
        else:
            seen_labels: dict[str, int] = {}
            for label, value in normalized:
                count = seen_labels.get(label, 0)
                seen_labels[label] = count + 1
                shown_label = label + (f"（附加{count if count > 1 else ''}）" if count else "")
                stat_rows.append(f"{shown_label}：{value}")
    falloff = [str(x) for x in details.get("falloff", []) if x] if isinstance(details.get("falloff"), list) else []
    if falloff:
        stat_rows.extend(f"距离衰减：{x}" for x in falloff[:2])

    sections = [
        ("名称索引", name_rows),
        ("标识", identity),
        ("属性", stat_rows or ["官方物品库未提供该物品的属性"]),
    ]
    description = str(details.get("description_zh") or details.get("description") or "").strip()
    if description:
        description = " ".join(description.split())
        sections.append(("描述", [description[:900]]))
    return _card(
        "STALZONE · 物品",
        [name],
        sections,
        f"查实时价格：/sz auction {item.get('id', '')}｜"
        + (
            "图标与属性来自 EXBO 官方物品库 / 历史补充"
            if str(item.get("source") or "") == "supplemental"
            else "图标与属性来自 EXBO 官方物品库"
        )
        + "｜中文名来自社区汉化（非官方）",
    )


def build_item_candidate_view(
    query: str, items: list[dict[str, Any]]
) -> dict[str, Any]:
    """Build the two-column candidate card model shared by the image renderer."""
    entries: list[dict[str, Any]] = []
    for index, item in enumerate(items, 1):
        display = str(
            item.get("display")
            or item.get("zh")
            or item.get("en")
            or item.get("id")
            or "未知物品"
        ).strip()
        title, _, subtitle = display.partition(" / ")
        category = str(item.get("cat_label") or item.get("cat") or "").strip()
        meta = f"ID {item.get('id') or '—'}"
        if category:
            meta += f"｜{category}"
        entries.append(
            {
                "index": index,
                "title": title or display,
                "subtitle": subtitle.strip(),
                "meta": meta,
                "color": item_rank_color(item.get("color") or item.get("rank")),
                "icon_url": str(item.get("icon") or ""),
            }
        )
    return {
        "title": "STALZONE · 物品候选",
        "query": query,
        "count": len(entries),
        "entries": entries,
        "subtitle": f"没有精确匹配「{query}」，共 {len(entries)} 个候选",
        "hint": "回复 sz 候选 <序号> 直接按当前指令查询",
        "footer": "候选按相关性排序｜名称/ID 匹配忽略大小写",
    }


def build_clan_candidate_view(
    query: str, clans: list[dict[str, Any]]
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for index, clan in enumerate(clans, 1):
        name = str(clan.get("name") or "未命名战队")
        tag = str(clan.get("tag") or "").strip()
        title = f"{name} [{tag}]" if tag else name
        level = clan.get("level")
        members = clan.get("memberCount")
        subtitle_parts = []
        if level is not None:
            subtitle_parts.append(f"等级 {level}")
        if members is not None:
            subtitle_parts.append(f"成员 {members}")
        alliance_raw = str(clan.get("alliance") or "")
        alliance = ALLIANCE_LABELS.get(alliance_raw.lower(), alliance_raw or "未知")
        entries.append(
            {
                "index": index,
                "title": title,
                "subtitle": "｜".join(subtitle_parts),
                "meta": f"阵营 {alliance}｜ID {clan.get('id') or '—'}",
                "color": "#ffb454",
                "faction": alliance_raw,
            }
        )
    return {
        "title": "STALZONE · 战队候选",
        "query": query,
        "count": len(entries),
        "entries": entries,
        "subtitle": f"找到 {len(entries)} 个战队，请选择更精确的名称/标签",
        "hint": "回复 sz 候选 <序号> 直接查看该战队",
        "footer": "标签匹配不区分大小写｜也可用完整名称、标签或 UUID",
    }


def format_item_candidates(query: str, items: list[dict[str, Any]]) -> str:
    if not items:
        return "未找到相关数据，请检查物品 ID / 物品名是否正确。"
    if len(items) == 1:
        return format_item(items[0])
    rows = []
    for index, item in enumerate(items, 1):
        name = item.get("display") or item.get("zh") or item.get("en") or str(item.get("id"))
        rows.append(f"{index}. {name}")
        rows.append(f"   ID {item.get('id')}｜{item.get('cat_label') or item.get('cat')}")
    return _card(
        "STALZONE · 物品候选",
        [
            f"没有精确匹配「{query}」，物品库里你可能想找：",
            "回复 sz 候选 <序号> 可直接按当前指令查询",
        ],
        [("候选", rows)],
        "例如当前想选第 1 个：sz 候选 1｜也可补充名称或 ID",
        limit=12000,
    )


def build_season_pass_view(result: Any) -> dict[str, Any]:
    """Build dynamic current-week task ranges grouped by overload and today state."""
    level = int(getattr(result, "level", 0))
    has_overload = int(getattr(result, "effective_overloads", 0)) > 0
    final_without = int(getattr(result, "final_level_without_overload", level))
    final_with = int(getattr(result, "final_level_with_overload", final_without))
    calendar_aligned = bool(getattr(result, "calendar_aligned", False))
    current_week_days = int(getattr(result, "current_week_days", 0))
    active_days = int(getattr(result, "active_days", 0))
    weekly_days = int(getattr(result, "weekly_days", 7))
    daily_tasks = int(getattr(result, "daily_tasks", 0))
    daily_overload_cap = min(daily_tasks, 15) if daily_tasks > 0 else 0
    days_left = (
        int(getattr(result, "current_week_active_days", 0))
        if calendar_aligned
        else weekly_days
    )

    today_counted = calendar_aligned and days_left > 0
    today_base_xp = int(result.daily_base_xp) if today_counted else 0
    today_overload_xp = int(result.daily_overload_xp) if today_counted else 0
    base_today_done_without = level + max(
        0, int(result.season_base_xp) - today_base_xp
    ) // 1000
    base_today_done_with = level + max(
        0,
        int(result.season_base_xp)
        + int(result.season_overload_xp)
        - today_base_xp
        - today_overload_xp,
    ) // 1000

    def range_label(start: int, end: int | None) -> str:
        if end is None:
            return f"本周已完成 {start} 个及以上"
        if start == end:
            return f"本周已完成 {start} 个"
        return f"本周已完成 {start}–{end} 个"

    def week_ranges(
        min_done: int,
        future_tasks: int,
        base_final: int,
    ) -> list[dict[str, Any]]:
        def reward_xp(tasks: int) -> int:
            if tasks >= 100:
                return 20_000
            if tasks >= 45:
                return 8_000
            if tasks >= 15:
                return 3_000
            return 0

        def tier_of(xp: int) -> int:
            if xp >= 20_000:
                return 100
            if xp >= 8_000:
                return 45
            if xp >= 3_000:
                return 15
            return 0

        def reward_chain(
            current_tier: int,
            final_tier: int,
        ) -> tuple[list[dict[str, Any]], str]:
            components: list[dict[str, Any]] = []
            parts: list[str] = []
            previous_levels = 0
            for tier, total_levels in ((15, 3), (45, 8), (100, 20)):
                step = total_levels - previous_levels
                previous_levels = total_levels
                if tier <= current_tier:
                    components.append(
                        {"tier": tier, "levels": 0, "claimed": True}
                    )
                    parts.append(f"{tier}档✓")
                elif tier <= final_tier:
                    components.append(
                        {"tier": tier, "levels": step, "claimed": False}
                    )
                    parts.append(f"{tier}档({step}级)")
            return components, " + ".join(parts) if parts else "未达 15 档"

        def row(start: int, end: int | None) -> dict[str, Any]:
            current_xp = reward_xp(start)
            final_xp = reward_xp(min(100, start + future_tasks))
            increment = max(0, final_xp - current_xp)
            current_tier = tier_of(current_xp)
            final_tier = tier_of(final_xp)
            components, reward_text = reward_chain(current_tier, final_tier)
            return {
                "range": range_label(start, end),
                "tier": final_tier,
                "current_tier": current_tier,
                "levels": increment // 1000,
                "final": base_final + increment // 1000,
                "components": components,
                "reward_text": reward_text,
            }

        points = {min_done}
        for threshold in (15, 45, 100):
            if threshold > min_done:
                points.add(threshold)
            boundary = threshold - future_tasks
            if boundary > min_done:
                points.add(boundary)
        points.add(100)
        ordered = sorted(point for point in points if point >= min_done)
        rows: list[dict[str, Any]] = []
        for index, start in enumerate(ordered):
            if start >= 100:
                rows.append(row(start, None))
                break
            end = ordered[index + 1] - 1 if index + 1 < len(ordered) else None
            if end is not None and end >= 100:
                end = 99
            rows.append(row(start, end))
        if rows and all(int(item["levels"]) == 0 for item in rows):
            final_xp = reward_xp(min(100, min_done + future_tasks))
            current_tier = tier_of(reward_xp(min_done))
            final_tier = tier_of(final_xp)
            components, reward_text = reward_chain(
                current_tier, final_tier
            )
            return [
                {
                    "range": range_label(min_done, None),
                    "tier": final_tier,
                    "current_tier": current_tier,
                    "levels": 0,
                    "final": base_final,
                    "components": components,
                    "reward_text": reward_text,
                }
            ]
        return rows

    def today_block(today_done: bool, base_final: int) -> dict[str, Any]:
        future_days = max(0, days_left - (1 if today_done else 0))
        future_tasks = future_days * daily_tasks
        min_done = daily_tasks if today_done else 0
        return {
            "label": (
                "今天任务已经做够" if today_done else "今天任务尚未做够"
            ),
            "note": (
                f"今天已完成 {daily_tasks} 个及以上"
                if today_done
                else f"今天还可完成 {daily_tasks} 个"
            ),
            "done": today_done,
            "rows": week_ranges(min_done, future_tasks, base_final),
        }

    blocks: list[dict[str, Any]] = []
    if has_overload:
        blocks.append(
            {
                "label": "使用超载",
                "accent": "green",
                "today_blocks": [
                    today_block(False, final_with),
                    today_block(True, base_today_done_with),
                ],
            }
        )
        blocks.append(
            {
                "label": "不使用超载",
                "accent": "cyan",
                "today_blocks": [
                    today_block(False, final_without),
                    today_block(True, base_today_done_without),
                ],
            }
        )
    else:
        blocks.append(
            {
                "label": "预测等级",
                "accent": "green",
                "today_blocks": [
                    today_block(False, final_without),
                    today_block(True, base_today_done_without),
                ],
            }
        )

    daily_extra = (
        f" + 超载 {int(result.daily_overload_xp):,}" if has_overload else ""
    )
    weekly_extra = (
        f" + 超载 {int(result.weekly_overload_xp):,}" if has_overload else ""
    )
    detail_lines = [
        f"每日合计：{int(result.daily_total_xp):,} XP"
        f"（任务 {int(result.daily_base_xp):,}{daily_extra}）",
        f"每周任务数：{int(result.weekly_tasks):,} 个"
        f"｜奖励 {int(result.weekly_reward_xp):,} XP"
        f"｜合计 {int(result.weekly_total_xp):,} XP",
        f"{'赛季基础经验（含超载）' if has_overload else '赛季基础经验'}："
        f"{int(result.season_total_xp):,} XP（不含本周奖励）",
        f"实际完成：{active_days} 天"
        + (f"｜本周剩余：{current_week_days} 天" if calendar_aligned else ""),
    ]
    if has_overload:
        detail_lines.insert(
            3,
            f"超载：总量 {int(result.overloads)} 个"
            f"｜每日上限 {daily_overload_cap} 个"
            f"｜赛季可用 {int(result.effective_overloads)} 个",
        )
    detail_cards = [
        {
            "label": "每日合计",
            "value": f"{int(result.daily_total_xp):,} XP",
            "sub": f"任务 {int(result.daily_base_xp):,}{daily_extra}",
        },
        {
            "label": "每周合计",
            "value": f"{int(result.weekly_total_xp):,} XP",
            "sub": f"任务 {int(result.daily_base_xp) * weekly_days:,}"
            f" + 奖励 {int(result.weekly_reward_xp):,}{weekly_extra}",
        },
        {
            "label": "赛季基础经验",
            "value": f"{int(result.season_total_xp):,} XP",
            "sub": (
                f"不含本周奖励 · 实际完成 {active_days} 天"
                + (
                    f" · 超载 {int(result.effective_overloads)}/"
                    f"{int(result.overloads)}"
                    if has_overload
                    else ""
                )
            ),
        },
    ]

    input_chips = [
        ("当前等级", f"Lv {level}"),
        ("每日任务", f"{daily_tasks} 个"),
        ("剩余天数", f"{int(result.remaining_days)} 天"),
        ("每周计划", f"{weekly_days} 天"),
    ]
    if calendar_aligned:
        input_chips.append(("本周剩余", f"{current_week_days} 天"))
    if has_overload:
        input_chips.insert(
            2,
            (
                "超载",
                f"总量 {int(result.overloads)}｜赛季可用 "
                f"{int(result.effective_overloads)}",
            ),
        )

    footer = "每日 12:00 / 每周三 12:00 UTC+8 重置｜等级按 1000 经验/级向下取整"
    if has_overload:
        footer += "｜超载按总量扣除，每日最多 15 个"
    range_note = (
        "“今天任务已经做够”指达到每日目标 "
        f"{daily_tasks} 个；已完成档位会置灰并打勾，"
        "最终等级只加未打勾档位的奖励差额。"
    )
    return {
        "level": level,
        "final_level": final_with if has_overload else final_without,
        "final_without": final_without,
        "final_with": final_with,
        "base_final_without": final_without,
        "base_final_with": final_with,
        "today_done_without": base_today_done_without,
        "today_done_with": base_today_done_with,
        "has_overload": has_overload,
        "effective_overloads": int(result.effective_overloads),
        "overloads": int(result.overloads),
        "days_left": days_left,
        "forecast_badge": "已完成档位视为已领取",
        "blocks": blocks,
        "range_note": range_note,
        "detail_lines": detail_lines,
        "detail_cards": detail_cards,
        "input_chips": input_chips,
        "footer": footer,
    }


def format_season_pass(result: Any, *, view: dict[str, Any] | None = None) -> str:
    view = view if isinstance(view, dict) and view else build_season_pass_view(result)
    level = int(view.get("level") or 0)
    lines = [f"当前 Lv {level}｜本周剩余 {int(view.get('days_left') or 0)} 天"]
    for block in view.get("blocks") or []:
        lines.append(f"{block.get('label') or ''}：")
        for today in block.get("today_blocks") or []:
            lines.append(
                f"  {today.get('label') or ''}（{today.get('note') or ''}）"
            )
            for row in today.get("rows") or []:
                reward_text = str(
                    row.get("reward_text") or "未达 15 档"
                )
                lines.append(
                    f"    {row.get('range') or ''}：{reward_text}"
                    f" → Lv {int(row['final'])}"
                )
    inputs = "｜".join(f"{key} {value}" for key, value in view.get("input_chips") or [])
    return _truncate(
        _card(
            "STALZONE · 通行证计算",
            lines,
            [
                ("输入参数", [inputs]),
                ("本周奖励规则", [str(view.get("range_note") or "")]),
                ("计算明细", [str(item) for item in view.get("detail_lines") or []]),
            ],
            str(view.get("footer") or ""),
        )
    )


def format_balance_history(
    label: str,
    result: dict[str, Any] | None,
) -> str:
    result = result if isinstance(result, dict) else {}
    rows = result.get("rows") or []
    patches = result.get("patches") or []
    footer = "数据源：官方 Steam Patch Notes / 公告 + EXBO 官方物品库数值差异｜箭头为旧→新"
    if not rows and not patches:
        return _card(
            "STALZONE · 平衡调整",
            [f"{label}｜EU / 全球服"],
            [("查询结果", ["没有找到该物品的平衡调整记录。", "已检索 2023-2026 官方 Patch Notes。"])],
            footer,
        )
    sections: list[tuple[str, list[str]]] = []
    if rows:
        row_lines: list[str] = []
        for row in rows:
            row_lines.append(f"{row.get('label')}：{row.get('changes')}")
        sections.append(("长期调整索引（中文整理）", row_lines))
    if patches:
        patch_lines: list[str] = []
        for patch in patches:
            title = _clean_patch_title(str(patch.get("title") or ""))
            patch_lines.append(f"◆ {patch.get('date')}｜{title}")
            seen: set[str] = set()
            changes = [
                part
                for raw in patch.get("changes", [])
                for part in re.split(r"[；。]", str(raw))
                if part.strip()
            ]
            for raw in changes:
                change = _balance_change_text(raw)
                key = _balance_dedupe_key(change)
                if not key or key in seen:
                    continue
                seen.add(key)
                patch_lines.append(f"  {change}")
        sections.append(("官方补丁逐条记录（新→旧）", patch_lines))
    return _card(
        "STALZONE · 平衡调整",
        [f"{label}｜EU / 全球服"],
        sections,
        footer,
        limit=16000,
    )


def format_clan(clan: dict[str, Any], region: str) -> str:
    if not isinstance(clan, dict) or not clan.get("id"):
        return "未找到相关数据，请检查战队名/标签/ID 是否正确。"
    name = str(clan.get("name") or "未知战队")
    tag = clan.get("tag")
    label = f"{name} [{tag}]" if tag else name
    alliance_raw = str(clan.get("alliance") or "")
    alliance = ALLIANCE_LABELS.get(alliance_raw.lower(), alliance_raw or "未知")
    overview = [
        f"等级：{clan.get('level', '未知')}｜积分：{clan.get('levelPoints', '未知')}",
        f"阵营：{alliance}｜成员：{clan.get('memberCount', '未知')}",
        f"队长：{clan.get('leader') or '未知'}",
        f"成立：{_fmt_dt(clan.get('registrationTime'), with_year=True)}",
    ]
    sections = [("概况", overview)]
    description_lines = _clan_description_lines(clan.get("description"))
    if description_lines:
        sections.append(("简介", description_lines))
    sections.append(("标识", [f"ID：{clan.get('id')}"]))
    return _card(
        "STALZONE · 战队",
        [f"{label}｜{region.upper()}"],
        sections,
        "成员列表需要 User token，本插件不提供｜数据来自官方 API",
    )


def format_clan_candidates(query: str, clans: list[dict[str, Any]]) -> str:
    if not clans:
        return "未找到相关数据，请检查战队名/标签/ID 是否正确。"
    if len(clans) == 1:
        return _clan_line(clans[0])
    rows = []
    for index, clan in enumerate(clans, 1):
        rows.append(f"{index}. {_clan_line(clan)}")
        rows.append(f"   ID {clan.get('id')}")
    return _card(
        "STALZONE · 战队候选",
        [
            f"找到 {len(clans)} 个战队，请用更精确的名称/标签或 ID",
            "回复 sz 候选 <序号> 可直接查看该战队",
        ],
        [("候选", rows)],
        "例如：sz 候选 1｜也可用完整名称、标签或 UUID",
        limit=12000,
    )


def format_clans_list(payload: dict[str, Any] | None, page: int) -> str:
    payload = payload if isinstance(payload, dict) else {}
    raw = payload.get("data")
    clans = [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []
    total = _safe_int(payload.get("totalClans"))
    if not clans:
        return "未找到相关数据，请检查页码或区服。"
    rows = []
    for index, clan in enumerate(clans, 1):
        rows.append(f"{(page - 1) * 10 + index}. {_clan_line(clan)}")
    return _card(
        "STALZONE · 战队列表",
        [f"第 {page} 页" + (f"｜共 {total} 个" if total is not None else "")],
        [("战队", rows)],
        "查看详情：/sz clan <战队名/标签/ID>",
    )


def format_regions(regions: list[dict[str, Any]] | None) -> str:
    if not regions:
        return "未找到区服数据。"
    rows = []
    for region in regions:
        if isinstance(region, dict):
            rows.append(f"{region.get('id', '?')} — {region.get('name', '')}")
    return _card(
        "STALZONE · 区服列表",
        ["插件当前区服以配置 region 为准"],
        [("官方区服", rows)],
        "数据来自官方 API",
    )


def _diag_bytes(value: Any) -> str:
    try:
        size = float(value or 0)
    except (TypeError, ValueError):
        size = 0.0
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return "0 B"


def _diag_uptime(value: Any) -> str:
    try:
        seconds = max(0, int(float(value or 0)))
    except (TypeError, ValueError):
        seconds = 0
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    if days:
        return f"{days}天 {hours:02d}小时 {minutes:02d}分"
    return f"{hours:02d}小时 {minutes:02d}分 {secs:02d}秒"


def build_diag_view(
    info: dict[str, Any] | None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the detailed diagnostic model shared by text and image output."""
    info = info if isinstance(info, dict) else {}
    cache_entries = int(info.get("cache_entries") or 0)
    hits = int(info.get("cache_hits") or 0)
    misses = int(info.get("cache_misses") or 0)
    total = hits + misses
    hit_rate = f"{hits * 100 / total:.0f}%" if total else "无请求"
    stamp = (now or datetime.now(CST)).strftime("%Y-%m-%d %H:%M")
    version = str(info.get("version") or "?")
    system = str(info.get("system") or "?")
    release = str(info.get("release") or "")
    machine = str(info.get("machine") or "?")
    python = str(info.get("python") or "?")
    implementation = str(info.get("implementation") or "Python")
    region = str(info.get("region") or "?").upper()
    api_base = str(info.get("api_base") or "?")
    env = str(info.get("env") or "?")
    render_mode = str(info.get("render_mode") or "?")
    credentials = str(info.get("credentials") or "未配置")
    font = str(info.get("font") or "未找到")
    font_ready = bool(info.get("font_ready"))
    pillow = str(info.get("pillow") or "未安装")
    items = int(info.get("items") or 0)
    details = int(info.get("details") or 0)
    categories = int(info.get("categories") or 0)
    aliases = int(info.get("aliases") or 0)
    balance_patches = int(info.get("balance_patches") or 0)
    balance_weapons = int(info.get("balance_weapons") or 0)
    balance_generated = str(info.get("balance_generated") or "—")
    pending = int(info.get("pending") or 0)
    sc_keys = int(info.get("sc_keys") or 0)
    cooldown_scopes = int(info.get("cooldown_scopes") or 0)
    data_dir_ok = bool(info.get("data_dir_ok"))
    http = str(info.get("http") or "未建立")
    uptime = _diag_uptime(info.get("uptime_seconds"))
    api_requests = int(info.get("api_requests") or 0)
    api_failures = int(info.get("api_failures") or 0)
    api_last_status = info.get("api_last_status")
    api_last_latency = info.get("api_last_latency")
    api_avg_latency = info.get("api_avg_latency")
    api_last_path = str(info.get("api_last_path") or "—")
    api_last_error = str(info.get("api_last_error") or "—")
    api_circuit = int(info.get("api_circuit_seconds") or 0)
    auto_status = str(info.get("auto_status") or "—")
    auto_window = str(info.get("auto_window") or "—")
    auto_whitelist = int(info.get("auto_whitelist") or 0)
    auto_targets = int(info.get("auto_targets") or 0)
    auto_subscribers = int(info.get("auto_subscribers") or 0)
    auto_last_check = str(info.get("auto_last_check") or "—")
    auto_last_send = str(info.get("auto_last_send") or "—")
    auto_last_error = str(info.get("auto_last_error") or "—")

    def yes_no(value: Any) -> str:
        if value is True:
            return "开启"
        if value is False:
            return "关闭"
        return "—"

    runtime_rows = [
        ("Python", f"{python} · {implementation}"),
        ("操作系统", f"{system} {release}".strip()),
        ("架构", machine),
        ("运行时间", uptime),
        ("进程 PID", str(info.get("pid") or "—")),
        ("时区", str(info.get("timezone") or "UTC+8")),
        ("渲染模式", render_mode),
    ]
    api_rows = [
        ("区服", region),
        ("API 地址", api_base),
        ("环境", env),
        ("凭证", credentials),
        ("HTTP 连接池", http),
        ("并发 / 超时", f"{info.get('concurrency', 6)} / {info.get('timeout', 10)}s"),
        ("重试", f"{info.get('retries', 2)} 次 · {info.get('retry_base', 0.5)}s"),
        ("Lunar 补充", yes_no(info.get("lunar_enrich"))),
        ("SC CORE 兜底", yes_no(info.get("sc_core_fallback"))),
        ("群冷却", f"{info.get('cooldown', 1.0)}s"),
        ("请求 / 失败", f"{api_requests:,} / {api_failures:,}"),
        (
            "最近响应",
            f"{api_last_status if api_last_status is not None else '—'} · "
            f"{api_last_latency if api_last_latency is not None else '—'}ms"
            f"｜均 {api_avg_latency if api_avg_latency is not None else '—'}ms",
        ),
        ("最近接口", api_last_path),
        ("熔断", f"开启 · 剩余 {api_circuit}s" if api_circuit else "关闭"),
        ("最近错误", api_last_error),
    ]
    auto_rows = [
        ("状态", auto_status),
        ("收件群", f"白名单 {auto_whitelist} · 目标 {auto_targets}"),
        ("订阅用户", f"{auto_subscribers} 人 (一次性)"),
        ("检查窗口", auto_window),
        ("最近检查", auto_last_check),
        ("最近群发", auto_last_send),
        ("最近错误", auto_last_error),
    ]
    data_rows = [
        ("物品索引", f"{items:,} 件"),
        ("物品详情", f"{details:,} 件"),
        ("分类", f"{categories:,} 类"),
        ("别名", f"{aliases:,} 条"),
        ("平衡武器", f"{balance_weapons:,} 条"),
        ("平衡公告", f"{balance_patches:,} 份"),
        ("公告生成", balance_generated),
        ("离线图标", f"{int(info.get('item_icon_files') or 0):,} 个 · {_diag_bytes(info.get('item_icon_bytes'))}"),
        ("阵营图标", f"{int(info.get('faction_icons') or 0)} 个"),
    ]
    cache_rows = [
        ("API 缓存", f"{cache_entries:,} / {int(info.get('cache_limit') or 128):,} 条"),
        ("命中 / 未命中", f"{hits:,} / {misses:,}"),
        ("缓存命中率", hit_rate),
        ("待选会话", f"{pending:,} / {int(info.get('pending_limit') or 200):,} · TTL {int(info.get('pending_ttl') or 600)}s"),
        ("SC 物品键", f"{sc_keys:,} / {int(info.get('sc_limit') or 4096):,}"),
        ("冷却会话", f"{cooldown_scopes:,} / {int(info.get('cooldown_limit') or 500):,}"),
    ]
    storage_rows = [
        ("数据目录", "可写" if data_dir_ok else "不可写"),
        ("帮助图缓存", f"{int(info.get('help_files') or 0):,} 个 · {_diag_bytes(info.get('help_bytes'))}"),
        ("图标下载缓存", f"{int(info.get('icon_files') or 0):,} 个 · {_diag_bytes(info.get('icon_bytes'))}"),
        ("临时卡片", f"{int(info.get('temp_files') or 0):,} 个 · {_diag_bytes(info.get('temp_bytes'))}"),
        ("CJK 字体", font if font_ready else f"{font}（不可用）"),
        ("Pillow", pillow),
    ]

    health = [
        ("凭证", "ok" if credentials == "已配置" else "warn", credentials),
        ("物品索引", "ok" if items else "bad", f"{items:,} 件"),
        ("平衡库", "ok" if balance_patches or balance_weapons else "bad", f"{balance_patches:,} 份"),
        ("CJK 字体", "ok" if font_ready else "bad", font),
        ("Pillow", "ok" if pillow != "未安装" else "bad", pillow),
        ("数据目录", "ok" if data_dir_ok else "bad", "可写" if data_dir_ok else "不可写"),
        (
            "API",
            "bad" if api_circuit else (
                "warn" if api_last_error not in {"", "—"} else "ok"
            ),
            f"熔断 {api_circuit}s" if api_circuit else f"失败 {api_failures}",
        ),
    ]
    summary_lines = [
        f"核心数据：物品 {items:,} 件 / 详情 {details:,} 件 / 图标 {int(info.get('item_icon_files') or 0):,} 个",
        f"凭证：{credentials}｜HTTP 连接池：{http}",
        f"字体：{font if font_ready else '不可用'}｜Pillow：{pillow}",
        f"API：最近 {api_last_status if api_last_status is not None else '—'}"
        f" · 失败 {api_failures}｜自动提醒：{auto_status}（目标 {auto_targets} · 订阅 {auto_subscribers}）",
    ]
    if credentials != "已配置":
        summary_lines.append("配置 Client-Id / Client-Secret 后可执行实时查询。")
    critical_bad = any(
        state == "bad" for label, state, _ in health if label != "凭证"
    )
    if critical_bad:
        status, status_key = "需要检查", "bad"
    elif credentials != "已配置":
        status, status_key = "待配置凭证", "warn"
    else:
        status, status_key = "运行正常", "ok"

    groups = [
        {"title": "运行环境", "subtitle": "RUNTIME", "column": 0, "rows": runtime_rows},
        {"title": "API 与配置", "subtitle": "API & CONFIG", "column": 0, "rows": api_rows},
        {"title": "数据资产", "subtitle": "DATA", "column": 1, "rows": data_rows},
        {"title": "缓存与队列", "subtitle": "CACHE", "column": 1, "rows": cache_rows},
        {"title": "存储与渲染", "subtitle": "STORAGE", "column": 1, "rows": storage_rows},
        {"title": "自动提醒", "subtitle": "AUTOMATION", "column": 1, "rows": auto_rows},
    ]
    return {
        "version": version,
        "system": system,
        "release": release,
        "machine": machine,
        "python": python,
        "implementation": implementation,
        "region": region,
        "api_base": api_base,
        "env": env,
        "render_mode": render_mode,
        "credentials": credentials,
        "font": font,
        "font_ready": font_ready,
        "pillow": pillow,
        "items": items,
        "details": details,
        "categories": categories,
        "aliases": aliases,
        "balance_patches": balance_patches,
        "balance_weapons": balance_weapons,
        "pending": pending,
        "cache_entries": cache_entries,
        "cache_hits": hits,
        "cache_misses": misses,
        "hit_rate": hit_rate,
        "now": stamp,
        "status": status,
        "status_key": status_key,
        "health": health,
        "metrics": [
            {"label": "物品索引", "value": f"{items:,}", "unit": "件"},
            {"label": "物品详情", "value": f"{details:,}", "unit": "件"},
            {"label": "平衡公告", "value": f"{balance_patches:,}", "unit": "份"},
            {"label": "缓存命中率", "value": hit_rate, "unit": ""},
        ],
        "groups": groups,
        "uptime": uptime,
        "summary_lines": summary_lines,
        "footer_note": "凭证只显示配置状态，不读取或输出 Client-Secret；诊断不包含玩家账号或聊天内容。",
    }


def format_diag(
    info: dict[str, Any],
    *,
    view: dict[str, Any] | None = None,
) -> str:
    """Render a copyable fallback card with all diagnostic sections."""
    view = view if isinstance(view, dict) and view else build_diag_view(info)
    sections = [
        (
            str(group.get("title") or ""),
            [f"{key}：{value}" for key, value in group.get("rows") or []],
        )
        for group in view.get("groups") or []
    ]
    return _card(
        "STALZONE · 运行诊断",
        [
            f"插件 {view.get('version', '?')}｜{view.get('system', '?')}",
            f"状态：{view.get('status', '?')}｜{view.get('region', '?')}｜{view.get('now', '?')} UTC+8",
        ],
        sections,
        str(view.get("footer_note") or "诊断不包含凭证或玩家数据"),
    )


def format_operations(payload: dict[str, Any] | None, map_name: str | None = None) -> str:
    payload = payload if isinstance(payload, dict) else {}
    raw = payload.get("sessions")
    sessions = [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []
    total = _safe_int(payload.get("total"))
    if not sessions:
        return "未找到相关数据，请检查地图 ID 或区服。"
    rows = []
    for index, session in enumerate(sessions[:10], 1):
        participants = session.get("participants")
        count = len(participants) if isinstance(participants, list) else 0
        rows.append(
            f"{index}. {session.get('map', '未知地图')}｜难度 {session.get('difficulty', '?')}"
        )
        rows.append(
            f"   {_fmt_duration(session.get('sessionDurationSeconds'))}｜{count} 人"
            f"｜结束 {_fmt_dt(session.get('endTime'), with_year=True)}"
        )
    subtitle = map_name or "全部地图"
    if total is not None:
        subtitle += f"｜共 {total} 场"
    return _card(
        "STALZONE · 行动记录",
        [subtitle],
        [("最近场次", rows)],
        "数据来自官方 API",
    )


def format_arsenal_text(view: dict[str, Any] | None) -> str:
    if not view:
        return "军械库数据暂不可用，请稍后重试。"
    entries = [x for x in (view.get("entries") or []) if isinstance(x, dict)]
    ranked = [x for x in entries if x.get("ranked")]
    rows: list[str] = []
    for entry in ranked[:15]:
        try:
            weight = f"{float(entry.get('weight')):g}kg"
        except (TypeError, ValueError):
            weight = "—"
        rows.append(
            f"{entry.get('rank')}. {entry.get('name')}  "
            f"限量 {entry.get('limit_text')}/日  "
            f"10K {entry.get('total_price_text')} 卢布  "
            f"{weight}"
        )
    if len(ranked) > 15:
        rows.append(f"……其余 {len(ranked) - 15} 项请在图片中查看")
    if not rows:
        rows.append("拍卖价格正在更新；当前只显示手动价或无报价物品。")
    notes = [
        f"{view.get('reset_label') or '每日 12:00 重置'}；"
        f"无限制=无每日上限；不收=当前不接收；"
        f"参考/回收=固定价（回收为绿色）",
        f"价格快照：{view.get('generated_at') or '更新中'}；"
        f"后台空闲刷新，约 3 小时一次",
    ]
    return _card(
        "STALZONE · 军械库收购清单",
        [
            f"{str(view.get('region') or 'EU').upper()}｜共 {len(entries)} 项｜"
            f"{int(view.get('auction_count') or 0)} 拍卖价 / "
            f"{int(view.get('manual_count') or 0)} 手动价 / "
            f"{int(view.get('reference_count') or 0)} 参考 / "
            f"{int(view.get('recycle_count') or 0)} 回收"
        ],
        [("推荐（10K 成本从低到高）", rows), ("说明", notes)],
        "价格：近 3 日成交中位数并剔除极值｜手动价：策展设定｜时间为 UTC+8",
    )


ROADMAP_TONE_COLORS = {
    "default": "#E7EDF5",
    "green": "#54D6A1",
    "cyan": "#7FC4FF",
    "blue": "#4EA8FF",
    "gold": "#FFD166",
    "orange": "#FF9D5C",
    "crimson": "#FF5C5C",
    "purple": "#FF6FB5",
}


ROADMAP_TIME_NOTE = "活动起止：开始日 12:00 – 结束日 12:00（UTC+8）"


def _roadmap_event_window(
    start: date_cls, end: date_cls
) -> tuple[datetime, datetime]:
    """Return [start 12:00, end 12:00) in UTC+8.

    Roadmap dates mark noon boundaries: an event listed 1st–3rd starts at
    12:00 on the 1st and ends at 12:00 on the 3rd. Same-day entries are
    treated as a 24-hour event starting at noon so they can still be active.
    """
    start_dt = datetime.combine(start, time_cls(12, 0), tzinfo=CST)
    end_dt = datetime.combine(end, time_cls(12, 0), tzinfo=CST)
    if end_dt <= start_dt:
        end_dt = start_dt + timedelta(days=1)
    return start_dt, end_dt


def build_roadmap_view(
    payload: dict[str, Any] | None,
    *,
    today: date_cls | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Normalize roadmap.json and compute active/upcoming/past states."""
    if not isinstance(payload, dict):
        return {"months": [], "active_count": 0}
    if now is not None:
        current_dt = now.astimezone(CST) if now.tzinfo else now.replace(tzinfo=CST)
        current = current_dt.date()
    elif today is not None:
        current = today
        current_dt = datetime.combine(today, time_cls(12, 0), tzinfo=CST)
    else:
        current_dt = datetime.now(CST)
        current = current_dt.date()
    months: list[dict[str, Any]] = []
    events_flat: list[dict[str, Any]] = []
    for raw_month in payload.get("months") or []:
        if not isinstance(raw_month, dict):
            continue
        events: list[dict[str, Any]] = []
        for raw_event in raw_month.get("events") or []:
            if not isinstance(raw_event, dict):
                continue
            try:
                start = date_cls.fromisoformat(str(raw_event.get("start") or ""))
                end = date_cls.fromisoformat(str(raw_event.get("end") or ""))
            except ValueError:
                continue
            if end < start:
                start, end = end, start
            start_dt, end_dt = _roadmap_event_window(start, end)
            if current_dt < start_dt:
                status = "upcoming"
            elif current_dt >= end_dt:
                status = "past"
            else:
                status = "active"
            date_text = (
                start.strftime("%m.%d")
                if start == end
                else f"{start:%m.%d} – {end:%m.%d}"
            )
            event = {
                "title": str(raw_event.get("title") or "").strip(),
                "subtitle": str(raw_event.get("subtitle") or "").strip(),
                "en": str(raw_event.get("en") or "").strip(),
                "start": start.isoformat(),
                "end": end.isoformat(),
                "start_at": start_dt.isoformat(timespec="minutes"),
                "end_at": end_dt.isoformat(timespec="minutes"),
                "start_date": start,
                "end_date": end,
                "date_text": date_text,
                "tone": str(raw_event.get("tone") or "default"),
                "status": status,
                "badge": "",
            }
            if not event["title"]:
                continue
            events.append(event)
            events_flat.append(event)
        if events:
            months.append(
                {
                    "year": raw_month.get("year"),
                    "month": raw_month.get("month"),
                    "label": str(raw_month.get("label") or ""),
                    "en": str(raw_month.get("en") or ""),
                    "events": events,
                }
            )
    active = [event for event in events_flat if event["status"] == "active"]
    upcoming = [
        event for event in events_flat if event["status"] == "upcoming"
    ]
    upcoming.sort(key=lambda event: event["start_at"])
    next_event = upcoming[0] if upcoming else None
    if not active and next_event is not None:
        next_event["badge"] = "下一场"
    for event in active:
        event["badge"] = "进行中"
    period = payload.get("period") if isinstance(payload.get("period"), dict) else {}
    try:
        period_start = date_cls.fromisoformat(str(period.get("start") or ""))
        period_end = date_cls.fromisoformat(str(period.get("end") or ""))
        period_text = f"{period_start:%Y.%m.%d} — {period_end:%Y.%m.%d}"
    except ValueError:
        period_text = ""
    return {
        "season": str(payload.get("season") or "").strip(),
        "season_en": str(payload.get("season_en") or "").strip(),
        "title": str(payload.get("title") or "赛季活动时间表").strip(),
        "updated_at": str(payload.get("updated_at") or "").strip(),
        "source": str(payload.get("source") or "").strip(),
        "note": str(payload.get("note") or "时间表可能调整").strip(),
        "time_note": ROADMAP_TIME_NOTE,
        "period_text": period_text,
        "today": current,
        "today_text": current.strftime("%m.%d"),
        "active_count": len(active),
        "next": next_event,
        "next_text": (
            f"{next_event['start_date']:%m.%d} {next_event['title']}"
            if next_event is not None
            else "—"
        ),
        "months": months,
    }


def format_roadmap_text(view: dict[str, Any] | None) -> str:
    if not isinstance(view, dict) or not view.get("months"):
        return "千里眼数据未加载，请联系管理员检查 roadmap.json。"
    lines = [
        f"STALZONE · {view.get('title') or '赛季活动时间表'}",
        f"{view.get('season') or '凛冬之风'} · {view.get('period_text') or '—'}",
        f"今天 {view.get('today_text')} · 进行中 {int(view.get('active_count') or 0)} 项",
        str(view.get("time_note") or ROADMAP_TIME_NOTE),
    ]
    if view.get("next_text") and view.get("next_text") != "—":
        lines.append(f"下一场：{view['next_text']}")
    for month in view["months"]:
        lines.append("")
        lines.append(
            f"{month.get('label') or ''} / {month.get('year') or ''}"
        )
        for event in month.get("events") or []:
            badge = f"  [{event['badge']}]" if event.get("badge") else ""
            lines.append(
                f"  {event.get('date_text') or '—'}  "
                f"{event.get('title') or ''}{badge}"
            )
    lines.append("")
    lines.append(str(view.get("note") or "时间表可能调整"))
    return "\n".join(lines)


def format_help(region: str, *, demo: bool = False) -> str:
    env = "演示环境（假数据）" if demo else "生产环境"
    commands = [
        "/sz auction / 拍卖行 <物品> [品质] [词条] [日期] [数量] [区服] — 查看在售、成交与成交历史；区服放最后，默认配置区服",
        "/sz 拍卖历史 <物品> [页码] [品质] [区服] — 不带页码查官方最近 200 条；带页码查第三方存档；区服放最后",
        "/sz 军械库 / arsenal / 阿森纳 — 军械库收购清单、每日限量与 10K 声望成本",
        "/sz 千里眼 / roadmap / 时间轴 — 赛季未来活动时间轴（官方路线图中文版，标记进行中/下一场）",
        "/sz 效果 / effect <流血/中毒/燃烧/压制> — 查看官方负面效果中文说明图：计算公式、等级阈值与属性惩罚（支持英文名）",
        "/sz 估价 <神器> [品质] [+等级] — 神器成交/在售估价，最低/最高/中位价与等级明细",
        "/sz 关注 <神器> <品质> +等级 <目标价|-N%> — 神器低价提醒；品质/等级为最低下限（如 粉 +0 匹配粉/红/金且 +0 及以上），提醒显示实际等级品质；/sz 关注列表、/sz 取消关注",
        "/sz 候选 <序号> / sz <序号> — 使用最近一次候选继续查询；sz 1 是简写",
        "/sz emission / 风暴 [EU/RU/NA/SEA/NEA] — 查看上次风暴时间与当前状态，可指定区服",
        "/sz 风暴订阅 [取消|状态] — 订阅下一场风暴，到来时在当前群聊 @ 或在私聊提醒（一次性）",
        "/sz 暴风雪 / blizzard — 手动提醒；直接发送只返回确认提示，/sz 暴风雪确认 或 /sz 暴风雪 提醒/确认/发送 可直接触发（同群 120 秒冷却）",
        "/sz player / 玩家 <角色名/UUID> [EU/RU/NA/SEA/NEA] — 查看角色资料、战队与区服",
        "/sz item / 物品 <中文名/英文名/ID> [品质] [类型] — 查看物品属性、描述、名称索引和别名",
        "/sz 图标 / 图像 / icon / 图例 <中文名/英文名/ID> [品质] [类型] — 只返回一张物品图标",
        "/sz 起别名 <物品名/ID> <别名> — 为物品添加可搜索别名（管理员/群主/群管理员；只增不替换）",
        "/sz 改名 / 重命名 <物品名/ID> <新名称> — 修改显示名称，旧名自动保留为别名（管理员/群主/群管理员）",
        "/sz 别名列表 <物品名/ID> — 查看显示名称、英文名、ID、内置别名和自定义别名",
        "/sz 删除别名 <物品名/ID> <别名> — 删除一条自定义别名（管理员/群主/群管理员）",
        "/sz 调整 / 平衡 <武器/神器> — 查看 2023-2026 官方平衡调整记录",
        "/sz 通行证计算 <等级> <每日任务数>[+超载总数] <剩余天数> [每周天数] — 计算通行证经验与等级预测；超载总数按每日上限 15 扣除",
        "/sz clan / 战队 <战队名/标签/ID> [EU/RU/NA/SEA/NEA] — 查看战队资料；优先匹配名称括号内标签，长度不限",
        "/sz clans [页码] — 战队列表",
        "/sz operations [地图ID] — 最近行动记录",
        "/sz regions — 官方区服列表",
        "/sz 风暴提醒 白名单/黑名单 <QQ群号> — 修改自动风暴提醒白名单（管理员/群主/群管理员）",
        "/sz 区服切换 / 默认区服 <ru/eu/na/sea/nea> — 修改默认查询区服",
        "/sz 超时设置 <秒数> — 修改 API 请求超时（默认 10 秒，范围 5–60 秒；管理员/群主/群管）",
        "/sz 拍卖显示模式 <0/1/聚合/全部> — 切换聚合/全部渲染（管理员/群主/群管理员）",
        "/sz diag / 状态 — 查看运行环境、数据、缓存与存储状态（不包含凭证；需管理员/群主/群管理员）",
        "/sz 版本 / 检查更新 — 只检查 GitHub 最新版本，不执行更新（无需管理员）",
        "/sz 检查 / 物品库检查 / 物品库更新 — 检查 full 图标并用官方库补全索引/图标；中文占位写入覆盖文件（管理员）",
        "/sz 插件更新 / 更新 / update — 检查 GitHub Release 并自更新（管理员）",
        "/sz 自动更新 [开启|关闭] [HH:MM] — 查看或修改自动更新状态；默认关闭，可设置每天检查时间（管理员/群主/群管理员）",
        "/sz help — 显示本帮助",
    ]
    auction_tips = [
        "武器模块：/sz 拍卖 武器模块 粉；/sz 拍卖 武器模块 抑制器；/sz 拍卖 武器模块 粉 抑制器",
        "词条按中文/英文/ID 模糊匹配；模块名称显示为三个词条，如「瞬间 后退 猎人」",
        "模块核心：/sz 拍卖 模块核心 蓝；筛选后只显示该品质，历史成交最多 10 条",
        "日期与数量：/sz 拍卖 原子 粉 6.11 20（数量需同时有品质和日期）",
    ]
    return _card(
        "STALZONE · 查询帮助",
        [f"当前区服：{region.upper()}｜{env}"],
        [("指令", commands), ("拍卖筛选", auction_tips)],
        "斜杠可省略，但 sz 后需加空格｜时间均为 UTC+8｜玩家/战队/风暴可指定区服（如 sz 玩家 aaa ru）｜填日期只查该日及之前的成交｜拍卖数量需同时有品质和日期｜角色战报可含 Lunar 第三方补充｜需要 User token 的接口不提供",
    )
