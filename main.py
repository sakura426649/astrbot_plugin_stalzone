"""AstrBot plugin entry point for STALZONE public-data queries.

Only command parsing, API orchestration and response delivery live here.
HTTP details are in ``api_client.py``, bilingual item resolution in
``item_index.py`` and plain-text rendering in ``formatters.py``.
"""

from __future__ import annotations

import asyncio
import base64
import json
from contextlib import asynccontextmanager
import hashlib
import mimetypes
import os
import platform
import random
import re
import shutil
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote
from pathlib import PurePosixPath

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
import httpx
from astrbot.api.star import Context, Star

try:
    from astrbot.api.message_components import (
        At as AstrAt,
        Image as AstrImage,
        Plain as AstrPlain,
    )
except ImportError:  # older/newer layout fallback
    AstrImage = None  # type: ignore[assignment]
    AstrAt = None  # type: ignore[assignment]
    AstrPlain = None  # type: ignore[assignment]
try:
    from astrbot.core.message.message_event_result import MessageChain
except ImportError:
    try:
        from astrbot.api.event import MessageChain
    except ImportError:
        MessageChain = None  # type: ignore[assignment]

try:  # Package import (normal AstrBot plugin loading).
    from .api_client import (
        DEFAULT_MAX_RETRIES,
        DEFAULT_RETRY_BASE_DELAY,
        DEFAULT_TIMEOUT_SECONDS,
        DEMO_BASE_URL,
        PRODUCTION_BASE_URL,
        VALID_REGIONS,
        ApiHealth,
        BadRequestError,
        NotFoundError,
        StalzoneAPIClient,
        StalzoneAPIError,
        build_http_timeout,
        normalize_base_url,
    )
    from .balance_history import BalanceHistory
    from .command_parser import parse_command
    from .effect_guide import (
        build_effect_usage,
        build_effect_view,
        effect_names_text,
        format_effect_text,
        resolve_effect,
    )
    from .season_pass import SeasonPassError, calculate, parse_arguments
    from .formatters import (
        CST,
        build_auction_view,
        build_clan_candidate_view,
        build_diag_view,
        build_emission_alert_view,
        build_emission_view,
        build_empty_auction_view,
        build_item_candidate_view,
        build_appraisal_view,
        build_profile_view,
        build_roadmap_view,
        build_season_pass_view,
        format_appraisal_text,
        format_arsenal_text,
        format_auction_text,
        format_balance_history,
        format_clan,
        format_clan_candidates,
        format_clans_list,
        format_diag,
        format_emission,
        format_help,
        quality_label,
        QUALITY_NAMES,
        format_item,
        format_item_candidates,
        format_operations,
        format_profile,
        format_regions,
        format_roadmap_text,
        format_season_pass,
        item_rank_color,
        auction_day_cutoff,
        auction_quality_of,
        MODULE_CORE_ITEM_ID,
        MODULE_ITEM_ID,
        parse_appraisal_query,
        parse_auction_history_query,
        parse_auction_query,
        parse_auction_time,
    )
    from .image_renderer import (
        background_crop_profiles,
        background_crops,
        card_background_path,
        card_background_stamp,
        find_cjk_font,
        font_scale,
        font_settings_signature,
        font_weight,
        render_appraisal_card,
        render_arsenal_card,
        render_auction_card,
        render_diag_card,
        faction_icon_path,
        render_candidate_card,
        render_emission_alert_card,
        render_effect_card,
        render_emission_card,
        render_help_card,
        render_notice_card,
        render_pass_card,
        render_profile_card,
        render_roadmap_card,
        render_text_card,
        render_usage_card,
        render_watch_alert_card,
        render_watch_action_card,
        render_watch_created_card,
        render_watch_list_card,
        set_background_crops,
        set_card_background,
        set_font_scale,
        set_font_weight,
        set_creator_watermark_hidden,
    )
    from .item_index import (
        ItemIndex,
        category_label,
        display_english,
        display_name,
        display_translation,
        strip_json_comments,
    )
    from .item_db_update import (
        OFFICIAL_ARCHIVE_URL,
        OFFICIAL_REPO,
        build_merged_index,
        extract_full_icons,
        extract_official_items,
        icon_coverage,
        build_translation_overrides,
        merge_translation_overrides,
        load_json,
        write_json_atomic,
        write_overrides_jsonc,
    )
    from .lunar_client import LunarProfileClient
    from .price_watch import (
        WATCH_API_DELAY_NOTE,
        WATCH_DEFAULT_TTL_DAYS,
        WATCH_MAX_TTL_DAYS,
        WATCH_MIN_REMAINING_MINUTES,
        WatchQueryError,
        build_watch_alert_view,
        format_watch_alert_text,
        format_watch_list,
        history_medians,
        parse_time,
        parse_watch_query,
        watch_lot_rows,
        watch_quality_color,
        watch_quality_min_label,
        watch_quality_short,
        watch_query_summary,
    )
    from .sc_core_client import ScCoreClient, ScCoreError
except ImportError:  # Direct execution / flat import fallback.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from api_client import (  # type: ignore[no-redef]
        DEFAULT_MAX_RETRIES,
        DEFAULT_RETRY_BASE_DELAY,
        DEFAULT_TIMEOUT_SECONDS,
        DEMO_BASE_URL,
        PRODUCTION_BASE_URL,
        VALID_REGIONS,
        ApiHealth,
        BadRequestError,
        NotFoundError,
        StalzoneAPIClient,
        StalzoneAPIError,
        build_http_timeout,
        normalize_base_url,
    )
    from balance_history import BalanceHistory  # type: ignore[no-redef]
    from command_parser import parse_command  # type: ignore[no-redef]
    from effect_guide import (  # type: ignore[no-redef]
        build_effect_usage,
        build_effect_view,
        effect_names_text,
        format_effect_text,
        resolve_effect,
    )
    from season_pass import SeasonPassError, calculate, parse_arguments  # type: ignore[no-redef]
    from formatters import (  # type: ignore[no-redef]
        CST,
        build_auction_view,
        build_clan_candidate_view,
        build_diag_view,
        build_emission_alert_view,
        build_emission_view,
        build_empty_auction_view,
        build_item_candidate_view,
        build_appraisal_view,
        build_profile_view,
        build_roadmap_view,
        build_season_pass_view,
        format_appraisal_text,
        format_arsenal_text,
        format_auction_text,
        format_balance_history,
        format_clan,
        format_clan_candidates,
        format_clans_list,
        format_diag,
        format_emission,
        format_help,
        quality_label,
        QUALITY_NAMES,
        format_item,
        format_item_candidates,
        format_operations,
        format_profile,
        format_regions,
        format_roadmap_text,
        format_season_pass,
        item_rank_color,
        auction_day_cutoff,
        auction_quality_of,
        MODULE_CORE_ITEM_ID,
        MODULE_ITEM_ID,
        parse_appraisal_query,
        parse_auction_history_query,
        parse_auction_query,
        parse_auction_time,
    )
    from image_renderer import (  # type: ignore[no-redef]
        background_crop_profiles,
        background_crops,
        card_background_path,
        card_background_stamp,
        faction_icon_path,
        find_cjk_font,
        font_scale,
        font_settings_signature,
        font_weight,
        render_appraisal_card,
        render_arsenal_card,
        render_auction_card,
        render_candidate_card,
        render_diag_card,
        render_emission_alert_card,
        render_effect_card,
        render_emission_card,
        render_help_card,
        render_notice_card,
        render_pass_card,
        render_profile_card,
        render_roadmap_card,
        render_text_card,
        render_usage_card,
        render_watch_alert_card,
        render_watch_action_card,
        render_watch_created_card,
        render_watch_list_card,
        set_background_crops,
        set_card_background,
        set_font_scale,
        set_font_weight,
        set_creator_watermark_hidden,
    )
    from item_index import (  # type: ignore[no-redef]
        ItemIndex,
        category_label,
        display_english,
        display_name,
        display_translation,
        strip_json_comments,
    )
    from item_db_update import (  # type: ignore[no-redef]
        OFFICIAL_ARCHIVE_URL,
        OFFICIAL_REPO,
        build_merged_index,
        extract_full_icons,
        extract_official_items,
        icon_coverage,
        build_translation_overrides,
        merge_translation_overrides,
        load_json,
        write_json_atomic,
        write_overrides_jsonc,
    )
    from lunar_client import LunarProfileClient  # type: ignore[no-redef]
    from price_watch import (  # type: ignore[no-redef]
        WATCH_API_DELAY_NOTE,
        WATCH_DEFAULT_TTL_DAYS,
        WATCH_MAX_TTL_DAYS,
        WATCH_MIN_REMAINING_MINUTES,
        WatchQueryError,
        build_watch_alert_view,
        format_watch_alert_text,
        format_watch_list,
        history_medians,
        parse_time,
        parse_watch_query,
        watch_lot_rows,
        watch_quality_color,
        watch_quality_min_label,
        watch_quality_short,
        watch_query_summary,
    )
    from sc_core_client import ScCoreClient, ScCoreError  # type: ignore[no-redef]


def _llm_tool_decorator(*args: Any, **kwargs: Any) -> Any:
    """Use AstrBot's llm_tool decorator when available; no-op otherwise."""
    decorator = getattr(filter, "llm_tool", None)
    if decorator is None:
        try:
            from astrbot.api.event.filter import llm_tool as imported

            decorator = imported
        except Exception:
            decorator = None
    if decorator is None:
        if len(args) == 1 and not kwargs and callable(args[0]):
            return args[0]
        return lambda func: func
    return decorator(*args, **kwargs)


UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
ITEM_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
PLUGIN_VERSION = "1.31.1"
ARSENAL_CACHE_VERSION = 7
PLUGIN_NAME = "astrbot_plugin_stalzone"
PLUGIN_REPO = "sakura426649/astrbot_plugin_stalzone"
UPDATE_ASSET_NAME = "astrbot_plugin_stalzone_full.zip"
UPDATE_LIGHT_ASSET_NAME = "astrbot_plugin_stalzone.zip"
# These catalog entries have no icon in the official full package either;
# counting them as "missing" would force a full download on every update.
ICONLESS_COMMON_IDS = frozenset({"1rk6g", "5lrg1", "96jyz", "3gp95"})
UPDATE_BACKUP_KEEP = 2
ITEM_DB_BACKUP_KEEP = 2
EMISSION_SEND_INTERVAL = 0.3
BLIZZARD_COOLDOWN_SECONDS = 120.0
BLIZZARD_ALERT_TEXT = (
    "【暴风雪预警】 已触发暴风雪提醒：暴风雪可能临近或已经开始。"
    "（群成员手动触发，非官方自动检测，请以游戏内实际情况为准）"
)
BLIZZARD_CONFIRM_WORDS = frozenset(
    {
        "确认",
        "触发",
        "发送",
        "提醒",
        "预警",
        "confirm",
        "yes",
        "y",
        "send",
        "trigger",
    }
)
BLIZZARD_CONFIRM_PROMPT = (
    "【暴风雪预警】这是手动提醒指令， 确认要向当前会话发送暴风雪提醒吗？"
    "请发送：/sz 暴风雪确认 （拥有群主/管理员时会 @全体成员；同群 120 秒冷却）"
)
ITEM_DB_FULL_RATIO = 0.90
ITEM_DB_ICON_COMPLETE_RATIO = 0.99
ITEM_DB_ICON_COMPLETE_GAPS = 24
# Config schema groups introduced in 1.14.27.  Flat aliases remain readable
# so existing installations keep their settings after the UI grouping change.
CONFIG_PATHS = {
    "client_id": ("api", "client_id"),
    "client_secret": ("api", "client_secret"),
    "region": ("api", "region"),
    "api_base": ("api", "api_base"),
    "api_timeout": ("api", "api_timeout"),
    "render_mode": ("display", "render_mode"),
    "font_path": ("display", "font_path"),
    "font_scale": ("display", "font_scale"),
    "font_weight": ("display", "font_weight"),
    "card_background": ("display", "card_background"),
    "card_background_upload": ("display", "card_background_upload"),
    "card_background_custom": ("display", "card_background_custom"),
    "card_panel_opacity": ("display", "card_panel_opacity"),
    "hide_creator_watermark": ("display", "hide_creator_watermark"),
    "auction_display_mode": ("query", "auction_display_mode"),
    "lunar_enrich": ("query", "lunar_enrich"),
    "sc_core_fallback": ("query", "sc_core_fallback"),
    "command_cooldown": ("query", "command_cooldown"),
    "llm_tools_enabled": ("llm", "llm_tools_enabled"),
    "emission_auto_notify": ("emission", "emission_auto_notify"),
    "emission_notify_target": ("emission", "emission_notify_target"),
    "emission_group_whitelist": ("emission", "emission_group_whitelist"),
    "emission_group_blacklist": ("emission", "emission_group_blacklist"),
    "price_watch_enabled": ("price_watch", "price_watch_enabled"),
    "price_watch_interval": ("price_watch", "price_watch_interval"),
    "price_watch_per_user": ("price_watch", "price_watch_per_user"),
    "price_watch_user_total": ("price_watch", "price_watch_user_total"),
    "price_watch_session_items": ("price_watch", "price_watch_session_items"),
    "price_watch_batch": ("price_watch", "price_watch_batch"),
    "price_watch_group_restrict": ("price_watch", "price_watch_group_restrict"),
    "price_watch_auction_alerts": ("price_watch", "price_watch_auction_alerts"),
    "price_watch_ttl_days": ("price_watch", "price_watch_ttl_days"),
    "auto_update": ("maintenance", "auto_update"),
    "auto_update_time": ("maintenance", "auto_update_time"),
    "arsenal_refresh_mode": ("maintenance", "arsenal_refresh_mode"),
    "arsenal_refresh_hours": ("maintenance", "arsenal_refresh_hours"),
    "arsenal_refresh_hour": ("maintenance", "arsenal_refresh_hour"),
}
CONFIG_DEFAULTS = {
    "client_id": "",
    "client_secret": "",
    "region": "ru",
    "api_base": "https://eapi.stalzone.com",
    "api_timeout": 10.0,
    "render_mode": "auto",
    "font_path": "",
    "font_scale": "1.00",
    "font_weight": "600",
    "card_background": "default",
    "card_background_upload": [],
    "card_background_custom": "",
    "card_panel_opacity": 0.90,
    "hide_creator_watermark": False,
    "auction_display_mode": "aggregate",
    "lunar_enrich": True,
    "sc_core_fallback": True,
    "command_cooldown": 1.0,
    "llm_tools_enabled": True,
    "emission_auto_notify": True,
    "emission_notify_target": "",
    "emission_group_whitelist": [],
    "emission_group_blacklist": [],
    "price_watch_enabled": True,
    "price_watch_interval": 180,
    "price_watch_per_user": 3,
    "price_watch_user_total": 12,
    "price_watch_session_items": 8,
    "price_watch_batch": 8,
    "price_watch_group_restrict": False,
    "price_watch_auction_alerts": True,
    "price_watch_ttl_days": 7,
    "auto_update": False,
    "auto_update_time": "",
    "arsenal_refresh_mode": "interval",
    "arsenal_refresh_hours": "3",
    "arsenal_refresh_hour": "12",
}
_MISSING = object()
CONFIG_OLD_DEFAULTS = {
    "price_watch_per_user": (2, 3),
    "price_watch_user_total": (8, 12),
    "price_watch_session_items": (5, 8),
    "price_watch_batch": (5, 8),
}

GITHUB_PROXY_PREFIXES = (
    "https://gh-proxy.com/",
    "https://v4.gh-proxy.org/",
)
UPDATE_COMMANDS = frozenset(
    {"update", "插件更新", "更新插件", "更新", "插件升级", "升级"}
)
SZ_BARE_RE = r"(?i)^\s*(?:sz|stalzone)(?:@\S+)?\s+"
# Some clients append zero-width joiners or repeat the subcommand after the
# command name (`/sz 风暴 风暴`).  Neither is a region, so normalize them away
# instead of sending the "usage" card for an otherwise valid `/sz 风暴`.
_INVISIBLE_CHARS_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_EMISSION_WORDS = frozenset({"风暴", "爆发", "辐射", "emission", "em", "fb"})


def _clean_region_argument(value: object) -> str:
    text = _INVISIBLE_CHARS_RE.sub("", str(value or "")).strip().lower()
    if text in _EMISSION_WORDS:
        return ""
    return text


GROUP_TARGET_RE = re.compile(r"(?i)(?:^|:)GroupMessage:([^:]+)(?::|$)")
GROUP_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")
OFFICIAL_PLATFORM_PREFIXES = ("qq_official",)
NON_QQ_PLATFORM_PREFIXES = (
    "telegram",
    "discord",
    "slack",
    "matrix",
    "feishu",
    "lark",
    "wechat",
    "wecom",
    "dingtalk",
    "mattermost",
)
CLAN_NAME_TAG_RE = re.compile(
    r"[\(（\[【]\s*([^()\[\]（）【】]{1,24})\s*[\)）\]】]"
)
CLAN_DIRECTORY_TTL = 300.0
CLAN_DIRECTORY_MAX = 600


def _split_region_suffix(value: str) -> tuple[str, str | None]:
    """Consume one trailing region token without breaking names with spaces."""
    text = str(value or "").strip()
    parts = text.rsplit(maxsplit=1)
    if len(parts) == 2 and parts[1].lower() in VALID_REGIONS:
        return parts[0].strip(), parts[1].lower()
    return text, None


def _auction_item_id(item: dict[str, Any]) -> str:
    """Use the auction/catalog mapping when an item's display ID differs.

    Some supplemental items (resource packs, barter goods) are published with
    a mixed-case handbook ID such as ``jRe3XTrk``, while the auction API uses a
    short ID such as ``1rlkq``.  The index stores that mapping explicitly.
    """
    return str(item.get("auction_id") or item.get("id") or "").strip()


def _clan_name_tag(name: Any) -> str:
    """Read the trailing bracketed tag from a clan display name."""
    matches = CLAN_NAME_TAG_RE.findall(str(name or ""))
    return matches[-1].strip().casefold() if matches else ""


def _looks_like_image(data: bytes) -> bool:
    head = data[:16]
    if head.startswith(bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])):
        return True
    if head.startswith(bytes([0xFF, 0xD8, 0xFF])):
        return True
    if head.startswith((b"GIF87a", b"GIF89a")):
        return True
    if head.startswith(b"BM"):
        return True
    return len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def _is_image_file(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            return _looks_like_image(handle.read(16))
    except OSError:
        return False


IMAGE_COMMANDS = {
    "auction",
    "player",
    "clan",
    "item",
    "emission",
    "candidates",
    "candidate",
    "clans",
    "operations",
    "regions",
    "balance",
    "pass",
    "notice",
    "diag",
    "arsenal",
    "roadmap",
    "effect",
    "appraisal",
    "watch",
    "watch_list",
    "watch_cancel",
    "alias_add",
    "item_rename",
    "alias_list",
    "alias_remove",
}


@dataclass
class PluginReply:
    text: str
    icon_url: str | None = None
    auction_view: dict[str, Any] | None = None
    candidate_view: dict[str, Any] | None = None
    emission_view: dict[str, Any] | None = None
    item_meta: dict[str, Any] | None = None
    profile_view: dict[str, Any] | None = None
    notice_view: dict[str, Any] | None = None
    diag_view: dict[str, Any] | None = None
    arsenal_view: dict[str, Any] | None = None
    pass_view: dict[str, Any] | None = None
    appraisal_view: dict[str, Any] | None = None
    watch_list_view: dict[str, Any] | None = None
    watch_created_view: dict[str, Any] | None = None
    watch_action_view: dict[str, Any] | None = None
    roadmap_view: dict[str, Any] | None = None
    effect_view: dict[str, Any] | None = None
    faction: str | None = None
    sub: str | None = None


class PluginUpdateError(Exception):
    """Friendly, user-facing failure during the self-update flow."""


def _version_key(value: str) -> tuple[int, ...]:
    match = re.search(r"\d+(?:\.\d+)*", str(value or ""))
    if not match:
        return ()
    return tuple(int(part) for part in match.group(0).split("."))


async def _noop() -> None:
    """Placeholder for a cached appraisal request that should not run again."""
    return None


def _history_price_value(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value or "").strip().replace(",", "").replace(" ", "")
    if not text:
        return None
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return None


def _history_amount_value(value: Any) -> int:
    try:
        return max(1, int(value or 1))
    except (TypeError, ValueError):
        return 1


APPRAISAL_SC_MERGE_THRESHOLD = 10


def _history_entry_level(entry: dict[str, Any]) -> int:
    additional = entry.get("additional")
    if not isinstance(additional, dict):
        return 0
    for key in ("ptn", "level", "upgradeLevel", "upgrade_level", "itemLevel"):
        try:
            number = int(additional.get(key) or 0)
        except (TypeError, ValueError):
            continue
        if number > 0:
            return number
    return 0


def _appraisal_official_sample_count(
    payload: Any, quality: int | None, level: int | None
) -> int:
    if not isinstance(payload, dict):
        return 0
    entries = payload.get("prices")
    if not isinstance(entries, list):
        return 0
    count = 0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if quality is not None and auction_quality_of(entry) != quality:
            continue
        if level is not None and _history_entry_level(entry) != level:
            continue
        price = _history_price_value(entry.get("price"))
        if price is None or price <= 0:
            continue
        count += 1
    return count


def _merge_appraisal_history_entries(
    official: Any, extra: Any
) -> tuple[list[dict[str, Any]], int]:
    """Merge official and third-party history rows, dropping duplicates.

    The third-party archive is expected to overlap the official 200-row
    window, so the key is the normalized sale timestamp plus raw price and
    amount.  Official rows win; missing ``additional`` fields are filled from
    the third-party copy.
    """
    merged: list[dict[str, Any]] = []
    by_key: dict[tuple[Any, ...], dict[str, Any]] = {}
    extra_added = 0

    def add(entries: Any, from_extra: bool) -> None:
        nonlocal extra_added
        if not isinstance(entries, list):
            return
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            timestamp = parse_auction_time(entry.get("time"))
            price = _history_price_value(entry.get("price"))
            amount = _history_amount_value(entry.get("amount"))
            if timestamp is None or price is None:
                merged.append(dict(entry))
                if from_extra:
                    extra_added += 1
                continue
            key = (int(timestamp.timestamp()), price, amount)
            existing = by_key.get(key)
            if existing is not None:
                extra_additional = entry.get("additional")
                if isinstance(extra_additional, dict):
                    combined = dict(extra_additional)
                    existing_additional = existing.get("additional")
                    if isinstance(existing_additional, dict):
                        combined.update(existing_additional)
                    existing["additional"] = combined
                continue
            copy = dict(entry)
            by_key[key] = copy
            merged.append(copy)
            if from_extra:
                extra_added += 1

    add(official, False)
    add(extra, True)
    merged.sort(
        key=lambda entry: (
            parse_auction_time(entry.get("time"))
            or datetime.min.replace(tzinfo=timezone.utc)
        ),
        reverse=True,
    )
    return merged, extra_added


def _github_url_candidates(url: str) -> list[str]:
    """Direct GitHub URL first, then gh-proxy mirrors as fallbacks."""
    value = str(url or "").strip()
    if not value:
        return []
    if not value.startswith(
        (
            "https://github.com/",
            "https://api.github.com/",
            "https://raw.githubusercontent.com/",
        )
    ):
        return [value]
    return [value] + [
        prefix.rstrip("/") + "/" + value for prefix in GITHUB_PROXY_PREFIXES
    ]


def _load_jsonc(path: Path, default: Any) -> Any:
    """Load JSON with optional // / /* */ comments (translation overlay)."""
    try:
        return json.loads(
            strip_json_comments(path.read_text(encoding="utf-8"))
        )
    except (OSError, ValueError):
        return default


@dataclass
class PendingChoice:
    kind: str
    query: str
    candidates: list[dict[str, Any]]
    created: float
    quality: int | None = None
    before: Any = None
    count: int | None = None
    region: str | None = None
    affix: str | None = None
    level: int | None = None
    watch_mode: str | None = None
    watch_threshold: int | None = None
    watch_relative_pct: int | None = None
    watch_cap: int | None = None
    value: str | None = None

USAGE = {
    "auction": (
        "用法：/sz 拍卖 <物品> [品质] [词条] [日期] [数量] [区服]\n"
        "说明：查询物品的在售、最近成交与历史成交\n"
        "参数：\n"
        "  物品   必填，中文名 / 英文名 / 物品ID\n"
        "  品质   必填，白/绿/蓝/粉/红/金 或 常见/罕见/特殊/稀有/独特/传奇\n"
        "  词条   可选，仅武器模块，如 猎人/抑制器，支持模糊匹配\n"
        "  日期   可选，6.11、6/11、25.6.11、25/6/11\n"
        "  数量   可选，需同时有品质和日期，范围 1–200\n"
        "  区服   可选，放最后：EU/RU/NA/SEA/NEA；不写则用默认区服\n"
        "示例：\n"
        "  /sz 拍卖 原子\n"
        "  /sz 拍卖 原子 eu\n"
        "  /sz 拍卖 武器模块 粉 抑制器 eu"
    ),
    "auction_history": (
        "用法：/sz 拍卖历史 <物品> [页码] [品质] [区服]\n"
        "说明：不带页码时查官方最近 200 条；带页码时查 SC CORE 第三方存档\n"
        "参数：\n"
        "  物品   必填，中文名 / 英文名 / 物品ID\n"
        "  页码   可选，不填=官方最近 200 条；1/2/3=第三方存档页\n"
        "  品质   可选，白/绿/蓝/粉/红/金；官方与第三方都会筛选\n"
        "  区服   可选，放最后：EU/RU/NA/SEA/NEA；不写则用默认区服\n"
        "示例：\n"
        "  /sz 拍卖历史 KS-12\n"
        "  /sz 拍卖历史 原子 红 eu\n"
        "  /sz 拍卖历史 KS-12 2 eu\n"
        "  /sz 拍卖历史 原子 1 红 eu"
    ),
    "emission": (
        "用法：/sz emission / /sz 风暴 [EU/RU/NA/SEA/NEA]\n"
        "说明：查看上次风暴时间与当前状态\n"
        "参数：\n"
        "  区服   可选，默认使用配置区服\n"
        "示例：\n"
        "  /sz 风暴\n"
        "  /sz 风暴 ru"
    ),
    "appraisal": (
        "用法：/sz 估价 <神器名/ID> <品质> [+等级]\n"
        "说明：按近期成交和当前买断估算神器价格；品质必填，目前只支持神器\n"
        "参数：\n"
        "  神器   必填，中文名 / 英文名 / 神器ID\n"
        "  品质   必填，白/绿/蓝/粉/红/金 或 常见/罕见/特殊/稀有/独特/传奇\n"
        "  等级   可选，+0～+15；不填则显示指定品质的各等级概览\n"
        "示例：\n"
        "  /sz 估价 原子 金\n"
        "  /sz 估价 原子 金 +15\n"
        "  /sz 估价 原子 金+15\n"
        "  /sz 估价 原子+15 金\n"
        "  /sz 估价 寒冰 红"
    ),
    "watch": (
        "用法：/sz 关注 <神器> <品质> +等级 <目标价|-N%> [上限]\n"
        "说明：关注神器价格；品质和等级均为最低下限（如 粉 +0 会匹配粉/红/金且 +0 及以上），命中提醒会显示实际等级和品质；买断命中提醒后自动取消，竞拍命中只提醒\n"
        "提示：官方拍卖 API 只返回上架满 10 分钟的挂单；游戏内更早可见，提醒会相应延迟\n"
        "参数：\n"
        "  神器   必填，中文名 / 英文名 / 神器ID\n"
        "  品质   必填，最低品质：白/绿/蓝/粉/红/金\n"
        "  等级   必填，最低等级：+0～+15\n"
        "  目标价   必填，如 8000 / 3K / 3M / 3kk；或 -20% 表示低于同等级同品质近3天中位数20%\n"
        "  上限   可选，相对价模式下限制最高绝对价\n"
        "示例：\n"
        "  /sz 关注 原子 粉 +0 8000\n"
        "  /sz 关注 原子 红 +15 3M\n"
        "  /sz 关注 原子 金 +15 -20%\n"
        "  /sz 关注 原子 金 +15 -20% 12000\n"
        "  /sz 关注 列表 2\n"
        "  /sz 取消关注 2"
    ),
    "watch_list": (
        "用法：/sz 关注列表 [页码]\n"
        "说明：查看当前会话所有人的神器价格关注；自己的关注置顶；每页最多 8 条关注\n"
        "参数：\n"
        "  页码   可选，从 1 开始；不填为第 1 页\n"
        "示例：\n"
        "  /sz 关注列表\n"
        "  /sz 关注列表 2"
    ),
    "watch_cancel": (
        "用法：/sz 取消关注 <序号>\n"
        "说明：取消自己的关注；管理员/群主/群管可取消本群其他人的关注\n"
        "参数：\n"
        "  序号   必填，先用 /sz 关注列表 查看\n"
        "示例：\n"
        "  /sz 取消关注 2"
    ),
    "item": (
        "用法：/sz 物品 <中文名/英文名/物品ID> [品质] [类型]\n"
        "说明：查看物品属性、描述、类别和图标；品质/类型筛选可同时使用\n"
        "参数：\n"
        "  物品   必填，支持中文名、英文名或 ID\n"
        "  品质   必填，白/绿/蓝/粉/红/金 或 常见/罕见/特殊/稀有/独特/传奇\n"
        "  类型   可选，如 武器/瞄具/弹匣/护甲/神器/消耗品；筛选词顺序任意\n"
        "示例：\n"
        "  /sz 物品 寒冰\n"
        "  /sz 物品 准镜 红\n"
        "  /sz 物品 准镜 红 瞄具\n"
        "  /sz 物品 准镜 瞄具"
    ),
    "icon": (
        "用法：/sz 图标 <中文名/英文名/物品ID> [品质] [类型]\n"
        "说明：按物品名/ID 查询，只返回一张物品图标；支持与物品相同的品质/类型筛选\n"
        "参数：\n"
        "  物品   必填，支持中文名、英文名或 ID\n"
        "  品质   可选，白/绿/蓝/粉/红/金 或 常见/罕见/特殊/稀有/独特/传奇\n"
        "  类型   可选，如 武器/瞄具/弹匣/护甲/神器/消耗品；筛选词顺序任意\n"
        "示例：\n"
        "  /sz 图标 寒冰\n"
        "  /sz 图标 原子 红\n"
        "  /sz 图标 准镜 红 瞄具\n"
        "  /sz 图例 准镜 瞄具"
    ),
    "roadmap": (
        "用法：/sz 千里眼\n"
        "说明：查看当前赛季未来活动时间轴；自动标记进行中与下一场活动\n"
        "示例：\n"
        "  /sz 千里眼\n"
        "  /sz roadmap\n"
        "  /sz 时间轴"
    ),
    "alias_add": (
        "用法：/sz 起别名 <物品名/ID> <别名>\n"
        "说明：为物品添加可搜索别名；只追加不替换，可重复添加多个；AstrBot 管理员 / QQ 群主 / QQ 群管理员可用\n"
        "参数：\n"
        "  物品   必填，中文名 / 英文名 / 物品ID\n"
        "  别名   必填，最长 80 字符\n"
        "示例：\n"
        "  /sz 起别名 原子 小原子\n"
        "  /sz 起别名 wg53 原子核心"
    ),
    "item_rename": (
        "用法：/sz 改名 <物品名/ID> <新名称>\n"
        "说明：修改物品的显示名称；旧名称会自动保留为别名；AstrBot 管理员 / QQ 群主 / QQ 群管理员可用\n"
        "参数：\n"
        "  物品     必填，中文名 / 英文名 / 物品ID\n"
        "  新名称   必填，最长 80 字符\n"
        "示例：\n"
        "  /sz 改名 原子 玻尔原子\n"
        "  /sz 重命名 wg53 玻尔原子"
    ),
    "alias_list": (
        "用法：/sz 别名列表 <物品名/ID>\n"
        "说明：查看物品的显示名称、英文名、内置别名和自定义别名\n"
        "示例：\n"
        "  /sz 别名列表 原子"
    ),
    "alias_remove": (
        "用法：/sz 删除别名 <物品名/ID> <别名>\n"
        "说明：删除一条自定义别名；AstrBot 管理员 / QQ 群主 / QQ 群管理员可用\n"
        "示例：\n"
        "  /sz 删除别名 原子 小原子"
    ),
    "player": (
        "用法：/sz 玩家 <角色名/UUID> [区服]\n"
        "说明：查看角色公开资料、战队、PvP 估算分和统计\n"
        "参数：\n"
        "  角色名   必填，角色名或 UUID\n"
        "  区服     可选，EU/RU/NA/SEA/NEA\n"
        "示例：\n"
        "  /sz 玩家 Sakura_Akira eu"
    ),
    "clan": (
        "用法：/sz 战队 <战队名/标签/ID> [区服]\n"
        "说明：查看战队资料；优先匹配名称括号内的标签，标签长度不限\n"
        "参数：\n"
        "  战队   必填，名称、标签或 ID\n"
        "  区服   可选，EU/RU/NA/SEA/NEA\n"
        "示例：\n"
        "  /sz 战队 Clan\n"
        "  /sz 战队 战队名 eu"
    ),
    "clans": "用法：/sz 战队列表 [页码]\n说明：查看战队目录；页码可选。",
    "operations": "用法：/sz 行动 [地图ID]\n说明：查看最近行动记录；地图 ID 可选。",
    "diag": (
        "用法：/sz diag 或 /sz 状态\n"
        "说明：查看运行环境、API 健康、自动提醒、数据资产、缓存、存储和渲染状态（不含凭证）\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员"
    ),
    "balance": (
        "用法：/sz 调整 <武器/神器/装备名或ID>\n"
        "说明：查看官方 Patch Notes 中的平衡调整记录\n"
        "参数：\n"
        "  装备   必填，武器、神器、配件或装备名称/ID\n"
        "示例：\n"
        "  /sz 调整 AK-308\n"
        "  /sz 调整 多面体"
    ),
    "pass": (
        "用法：/sz 通行证计算 <当前等级> <每日任务>[+超载总数] <剩余天数> [每周天数=7]\n"
        "说明：计算通行证经验与等级预测\n"
        "参数：\n"
        "  当前等级   必填，整数\n"
        "  每日任务   必填，每日任务数；+N 表示赛季超载总数（不是每日超载数）\n"
        "  剩余天数   必填，整数\n"
        "  每周天数   可选，默认 7\n"
        "示例：\n"
        "  /sz 通行证计算 15 15+90 20 7\n"
        "  /sz 通行证计算 15 15 90 20"
    ),
    "candidate": (
        "用法：/sz 候选 <序号> 或 /sz <序号>\n"
        "说明：使用最近一次候选继续原查询，候选有效期 10 分钟；sz 1 是简写\n"
        "参数：\n"
        "  序号   必填，从 1 开始的候选编号\n"
        "示例：\n"
        "  /sz 1\n"
        "  /sz 候选 1"
    ),
    "item_db": (
        "用法：/sz 检查 / 物品库检查 / 物品库更新\n"
        "说明：先检查项目完整图标，不足时下载 full 包；再用 EXBO 官方物品库补全索引与图标。保留现有中文，全部条目导出到 item_name_overrides.json（现有中文预填，未翻译留空），每行附 en/key 注释。\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 物品库检查"
    ),
    "alert": (
        "用法：/sz 风暴提醒 白名单 <QQ群号> 或 /sz 风暴提醒 黑名单 <QQ群号>\n"
        "说明：修改自动风暴提醒白名单，与 WebUI 配置同步\n"
        "参数：\n"
        "  白名单   把群加入白名单，并清除该群旧的黑名单记录\n"
        "  黑名单   把群从白名单移除，不会加入黑名单；之后可再次加白\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 风暴提醒 白名单 123456789\n"
        "  /sz 风暴提醒 黑名单 123456789"
    ),
    "set_region": (
        "用法：/sz 区服切换 <ru/eu/na/sea/nea>\n"
        "别名：/sz 默认区服 <区服>\n"
        "说明：修改默认查询区服，修改后立即生效\n"
        "参数：\n"
        "  区服   必填，ru / eu / na / sea / nea\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 区服切换 eu"
    ),
    "auction_mode": (
        "用法：/sz 拍卖显示模式 <0/1/聚合/全部>\n"
        "说明：切换拍卖在售列表的渲染方式\n"
        "参数：\n"
        "  0 / 聚合   聚合显示，同数量同品质保留最低买断，并沿用 30 条限制\n"
        "  1 / 全部   全部显示，跳过聚合与截断，渲染所有查到的在售条目\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 拍卖显示模式 0\n"
        "  /sz 拍卖显示模式 全部"
    ),
    "auto_update": (
        "用法：/sz 自动更新 [开启|关闭] [HH:MM]\n"
        "说明：查看或修改自动更新状态；默认关闭，开启后静默检查并更新插件\n"
        "参数：\n"
        "  开启   可选，开启自动更新；可在后面附时间，如 开启 04:30\n"
        "  关闭   可选，关闭自动更新\n"
        "  时间   可选，单独设置每天检查时间（UTC+8），如 时间 04:30\n"
        "  清除时间 可选，清除定时；未设置时启动后检查一次，之后每 24 小时一次\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 自动更新\n"
        "  /sz 自动更新 开启\n"
        "  /sz 自动更新 开启 04:30\n"
        "  /sz 自动更新 关闭"
    ),
    "api_timeout": (
        "用法：/sz 超时设置 <秒数>\n"
        "别名：/sz api_timeout <秒数>\n"
        "说明：修改官方 API 单次请求超时（秒），默认 10，范围 5–60；慢网络可设为 30\n"
        "参数：\n"
        "  秒数   必填，5–60 秒；支持 30 / 30s / 30秒\n"
        "权限：AstrBot 管理员 / QQ 群主 / QQ 群管理员\n"
        "示例：\n"
        "  /sz 超时设置 30\n"
        "  /sz 超时设置 20"
    ),
    "effect": (
        "用法：/sz 效果 <效果名> 或 /sz effect <effect>\n"
        "说明：查看官方负面效果的中文说明、计算公式、等级阈值与属性惩罚\n"
        "参数：\n"
        "  效果名   必填：流血 / bleeding、中毒 / poisoning、燃烧 / burning、压制 / suppression\n"
        "示例：\n"
        "  /sz 效果 流血\n"
        "  /sz effect poisoning\n"
        "  /sz 效果 燃烧\n"
        "  /sz effect suppression"
    ),
}

USAGE_META = {
    "auction": ("拍卖查询", "AUCTION", "#FFB454"),
    "auction_history": ("拍卖历史", "HISTORY", "#FFB454"),
    "emission": ("辐射风暴", "EMISSION", "#54D6A1"),
    "appraisal": ("神器估价", "APPRAISAL", "#FFD166"),
    "watch": ("神器价格关注", "PRICE WATCH", "#54D6A1"),
    "watch_list": ("关注列表", "WATCH LIST", "#54D6A1"),
    "watch_cancel": ("取消关注", "WATCH CANCEL", "#FF7A5C"),
    "item": ("物品图鉴", "ITEM", "#FFD166"),
    "icon": ("物品图标", "ICON", "#FFD166"),
    "roadmap": ("赛季千里眼", "ROADMAP", "#7FC4FF"),
    "player": ("玩家资料", "PLAYER", "#4EA8FF"),
    "clan": ("战队查询", "CLAN", "#FF6FB5"),
    "balance": ("调整历史", "BALANCE", "#FF9D5C"),
    "pass": ("通行证计算", "PASS", "#B69CFF"),
    "candidate": ("继续候选", "CANDIDATE", "#8FA2B8"),
    "alert": ("风暴提醒设置", "ALERT", "#FF7A5C"),
    "set_region": ("默认区服设置", "REGION", "#54D6A1"),
    "auction_mode": ("拍卖显示模式", "DISPLAY MODE", "#FFB454"),
    "auto_update": ("自动更新设置", "AUTO UPDATE", "#54D6A1"),
    "api_timeout": ("API 超时设置", "API TIMEOUT", "#54D6A1"),
    "effect": ("负面效果说明", "EFFECT GUIDE", "#FF6B6B"),
}


class BackgroundBusy(Exception):
    """Raised when a background task should skip a busy API slot."""


class StalzonePlugin(Star):
    """STALZONE auction / emission / profile / clan / item query plugin."""

    def __init__(self, context: Context, config):
        super().__init__(context)
        self.config = config
        self._migrate_config_groups()
        self._upgrade_config_defaults()
        self._help_lock: asyncio.Lock | None = None
        self._help_cache_dir: Path | None = None
        self._usage_lock: asyncio.Lock | None = None
        self._sc_item_keys: dict[tuple[str, str], str] = {}
        self._pending_choices: dict[str, PendingChoice] = {}
        self._http_client: httpx.AsyncClient | None = None
        self._http_base = ""
        self._http_timeout = 0.0
        self._icons_pruned_at = 0.0
        self._api_cache: dict[str, tuple[float, Any]] = {}
        self._clan_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._api_cache_hits = 0
        self._api_cache_misses = 0
        self._api_semaphore: asyncio.Semaphore | None = None
        self._background_api_lock = asyncio.Lock()
        self._api_health = ApiHealth()
        self._last_command_at: dict[str, float] = {}
        self._blizzard_cooldowns: dict[str, float] = {}
        self._started_at = time.monotonic()
        data_dir = self._cache_dir()
        self._migrate_auto_update_disabled(data_dir)
        self._migrate_price_watch_low_power(data_dir)
        self._migrate_font_weight_default(data_dir)
        runtime_index = self._ensure_runtime_item_index(data_dir)
        self.item_index = ItemIndex(
            runtime_index,
            overrides_path=data_dir / "item_name_overrides.json",
            aliases_path=data_dir / "item_aliases.json",
            details_path=Path(__file__).with_name("item_details.json"),
        )
        self.balance_history = BalanceHistory()
        self._auto_state_path = data_dir / "emission_auto_state.json"
        self._auto_state = self._load_auto_state()
        self._auto_state_saved_json: str | None = None
        self._auto_task: asyncio.Task | None = None
        self._item_db_sync_path = data_dir / "item_db_sync_state.json"
        self._item_db_sync_state = self._load_item_db_sync_state()
        self._item_db_sync_task: asyncio.Task | None = None
        self._arsenal_items_path = Path(__file__).with_name("arsenal_items.json")
        self._roadmap_path = Path(__file__).with_name("roadmap.json")
        self._effects_path = Path(__file__).with_name("effects.json")
        self._font_settings_marker = data_dir / "font_render_settings.txt"
        self._font_render_signature = ""
        self._font_preview_apis_registered = False
        self._arsenal_static = self._load_arsenal_static()
        self._arsenal_cache_path = data_dir / "arsenal_prices.json"
        self._arsenal_prices: dict[str, dict[str, Any]] = {}
        self._arsenal_generated_at = ""
        self._arsenal_cache_region = ""
        self._arsenal_task: asyncio.Task | None = None
        self._arsenal_lock: asyncio.Lock | None = None
        self._query_depth = 0
        self._pass_now: datetime | None = None
        self._load_arsenal_cache()
        self._prune_arsenal_cache()
        self._update_lock = asyncio.Lock()
        self._item_db_lock = asyncio.Lock()
        self._item_db_task: asyncio.Task | None = None
        self._reload_task: asyncio.Task | None = None
        self._update_auto_task: asyncio.Task | None = None
        self._watch_path = data_dir / "price_watch.json"
        self._watch_state = self._load_watch_state()
        self._watch_task: asyncio.Task | None = None
        self._watch_lock = asyncio.Lock()
        self._watch_median_cache: dict[tuple[str, str, int], tuple[float, dict[int | None, int]]] = {}
        set_creator_watermark_hidden(self._hide_creator_watermark())
        self._background_crops_path = data_dir / "background_crops.json"
        self._background_preview_apis_registered = False
        self._migrate_background_custom_to_upload(data_dir)
        self._normalize_background_upload(data_dir)
        self._load_background_crops()
        self._apply_font_settings()
        self._apply_card_background()

    def _load_background_crops(self) -> None:
        path = getattr(self, "_background_crops_path", None)
        if path is None:
            return
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except FileNotFoundError:
            set_background_crops({})
            return
        except Exception:
            logger.warning(
                "STALZONE background crop file is invalid; using center crop",
                exc_info=True,
            )
            set_background_crops({})
            return
        crops = payload.get("profiles") if isinstance(payload, dict) else payload
        set_background_crops(crops)

    def _save_background_crops(self, crops: Any) -> dict[str, dict[str, float]]:
        sanitized = set_background_crops(crops)
        payload = {
            "version": 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "profiles": sanitized,
        }
        path = Path(self._background_crops_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
        return sanitized

    def _background_preview_payload(self) -> dict[str, Any]:
        path = card_background_path()
        if not path.is_file():
            raise FileNotFoundError(str(path))
        if path.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("背景图片超过 20 MB，无法在预览页加载")
        mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return {
            "image": f"data:{mime};base64,{encoded}",
            "filename": path.name,
            "profiles": background_crop_profiles(),
            "crops": background_crops(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def _font_preview_options() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        scales = [
            ("0.90", "90% 小"),
            ("1.00", "100% 标准"),
            ("1.10", "110% 大"),
            ("1.20", "120% 特大"),
        ]
        weights = [
            ("300", "细 300"),
            ("400", "常规 400"),
            ("500", "中等 500"),
            ("600", "半粗 600"),
            ("700", "粗 700"),
        ]
        return (
            [{"value": value, "label": label} for value, label in scales],
            [{"value": value, "label": label} for value, label in weights],
        )

    def _font_preview_state_payload(self) -> dict[str, Any]:
        scale_options, weight_options = self._font_preview_options()
        configured = str(self._cfg("font_path", "") or "").strip()
        font = find_cjk_font(configured or None)
        return {
            "scale": f"{self._font_scale_setting():.2f}",
            "weight": str(self._font_weight_setting()),
            "scale_options": scale_options,
            "weight_options": weight_options,
            "font_path": configured,
            "font_ready": font is not None,
            "font_name": Path(font).name if font is not None else "未找到中文字体",
            "signature": self._font_cache_signature(),
        }

    def _font_preview_image_payload(
        self, scale: float, weight: int
    ) -> dict[str, Any]:
        sample = "\n".join(
            [
                "STALZONE · 字体渲染预览",
                "拍卖行 / 物品图鉴 / 通行证计算",
                "准镜 红 瞄具 · 神器 · 模块核心",
                "成交价 1,234,567 卢布 · 剩余 12 天",
                "今天任务已经做够 · 本周已完成 15–24 个",
            ]
        )
        self._sync_render_config()
        previous_scale = font_scale()
        previous_weight = font_weight()
        set_font_scale(scale)
        set_font_weight(weight)
        try:
            path = render_text_card(
                sample,
                font_path=str(self._cfg("font_path", "") or "").strip()
                or None,
            )
        finally:
            set_font_scale(previous_scale)
            set_font_weight(previous_weight)
        if path is None:
            raise RuntimeError("字体预览渲染失败，请检查 Pillow 和中文字体")
        try:
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        finally:
            path.unlink(missing_ok=True)
        return {
            "image": f"data:image/png;base64,{encoded}",
            "scale": f"{scale:.2f}",
            "weight": str(weight),
        }

    def _register_font_preview_apis(self) -> None:
        if self._font_preview_apis_registered:
            return
        register = getattr(self.context, "register_web_api", None)
        if not callable(register):
            return
        prefix = f"/{PLUGIN_NAME}/font-preview"
        try:
            register(
                prefix + "/state",
                self._font_preview_state,
                ["GET"],
                "Font rendering preview state",
            )
            register(
                prefix + "/preview",
                self._font_preview_preview,
                ["POST"],
                "Preview font scale and weight",
            )
            register(
                prefix + "/save",
                self._font_preview_save,
                ["POST"],
                "Save font scale and weight",
            )
            self._font_preview_apis_registered = True
        except Exception:
            logger.warning(
                "STALZONE font preview API registration failed",
                exc_info=True,
            )

    async def _font_preview_state(self):
        from astrbot.api.web import error_response, json_response

        try:
            return json_response(self._font_preview_state_payload())
        except Exception as exc:
            logger.warning("STALZONE font preview state failed", exc_info=True)
            return error_response(str(exc), status_code=400)

    @staticmethod
    def _font_preview_values(payload: Any) -> tuple[float, int]:
        data = payload if isinstance(payload, dict) else {}
        try:
            scale = float(data.get("scale", 1.0))
            weight = int(round(float(data.get("weight", 400))))
        except (TypeError, ValueError) as exc:
            raise ValueError("字号或粗细参数无效") from exc
        if not 0.80 <= scale <= 1.30:
            raise ValueError("字号缩放需在 0.80–1.30 之间")
        if not 100 <= weight <= 900:
            raise ValueError("字体粗细需在 100–900 之间")
        return scale, weight

    async def _font_preview_preview(self):
        from astrbot.api.web import error_response, json_response, request

        try:
            scale, weight = self._font_preview_values(
                await request.json(default={})
            )
            return json_response(
                await asyncio.to_thread(
                    self._font_preview_image_payload, scale, weight
                )
            )
        except Exception as exc:
            logger.warning("STALZONE font preview failed", exc_info=True)
            return error_response(str(exc), status_code=400)

    async def _font_preview_save(self):
        from astrbot.api.web import error_response, json_response, request

        try:
            scale, weight = self._font_preview_values(
                await request.json(default={})
            )
            self._set_cfg("font_scale", f"{scale:.2f}")
            self._set_cfg("font_weight", str(weight))
            self._persist_config()
            self._apply_font_settings()
            return json_response(
                {
                    "saved": True,
                    "scale": f"{scale:.2f}",
                    "weight": str(weight),
                    "cache_cleared": True,
                }
            )
        except Exception as exc:
            logger.warning("STALZONE font preview save failed", exc_info=True)
            return error_response(str(exc), status_code=400)

    def _register_background_preview_apis(self) -> None:
        if self._background_preview_apis_registered:
            return
        register = getattr(self.context, "register_web_api", None)
        if not callable(register):
            return
        prefix = f"/{PLUGIN_NAME}/background-preview"
        try:
            register(
                prefix + "/state",
                self._bg_preview_state,
                ["GET"],
                "Background crop preview state",
            )
            register(
                prefix + "/crops",
                self._bg_preview_save_crops,
                ["POST"],
                "Save background crop rectangles",
            )
            register(
                prefix + "/upload",
                self._bg_preview_upload,
                ["POST"],
                "Upload a background image",
            )
            self._background_preview_apis_registered = True
        except Exception:
            logger.warning(
                "STALZONE background preview API registration failed",
                exc_info=True,
            )

    async def _bg_preview_state(self):
        from astrbot.api.web import error_response, json_response

        try:
            return json_response(self._background_preview_payload())
        except Exception as exc:
            logger.warning(
                "STALZONE background preview state failed", exc_info=True
            )
            return error_response(str(exc), status_code=400)

    async def _bg_preview_save_crops(self):
        from astrbot.api.web import error_response, json_response, request

        try:
            payload = await request.json(default={})
            crops = (
                payload.get("profiles") if isinstance(payload, dict) else payload
            )
            sanitized = self._save_background_crops(crops)
            return json_response({"saved": True, "crops": sanitized})
        except Exception as exc:
            logger.warning(
                "STALZONE background crop save failed", exc_info=True
            )
            return error_response(str(exc), status_code=400)

    async def _bg_preview_upload(self):
        from astrbot.api.web import (
            PluginUploadFile,
            error_response,
            json_response,
            request,
        )

        try:
            files = await request.files()
            upload = files.get("file") if isinstance(files, dict) else None
            if not isinstance(upload, PluginUploadFile):
                return error_response("缺少背景图片", status_code=400)
            ext = Path(str(upload.filename or "")).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                return error_response(
                    "仅支持 jpg/jpeg/png/webp", status_code=400
                )
            data_dir = self._cache_dir().resolve(strict=False)
            upload_dir = (
                data_dir / "files" / "display" / "card_background_upload"
            ).resolve(strict=False)
            upload_dir.mkdir(parents=True, exist_ok=True)
            target = upload_dir / f"background{ext}"
            await upload.save(target, max_bytes=20 * 1024 * 1024)
            if target.stat().st_size > 20 * 1024 * 1024:
                target.unlink(missing_ok=True)
                return error_response(
                    "背景图片超过 20 MB", status_code=400
                )
            for path in upload_dir.iterdir():
                if path.is_file() and path.resolve(strict=False) != target:
                    path.unlink(missing_ok=True)
            rel = target.relative_to(data_dir).as_posix()
            self._set_cfg("card_background_upload", [rel])
            self._set_cfg("card_background_custom", "")
            self._persist_config()
            self._apply_card_background()
            return json_response({"saved": True})
        except Exception as exc:
            logger.warning(
                "STALZONE background preview upload failed", exc_info=True
            )
            return error_response(str(exc), status_code=400)

    def _background_upload_values(self) -> list[str]:
        raw = self._cfg("card_background_upload", [])
        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, list):
            return []
        return [str(value).strip() for value in raw if str(value).strip()]

    def _uploaded_background_path(self) -> Path | None:
        """Return the last valid uploaded background, newest upload wins."""
        data_dir = self._cache_dir().resolve(strict=False)
        upload_dir = (
            data_dir / "files" / "display" / "card_background_upload"
        ).resolve(strict=False)
        for value in reversed(self._background_upload_values()):
            rel = value.replace("\\", "/").lstrip("/")
            if not rel:
                continue
            target = (data_dir / rel).resolve(strict=False)
            try:
                target.relative_to(upload_dir)
            except ValueError:
                continue
            if target.is_file():
                return target
        return None

    def _migrate_background_custom_to_upload(self, data_dir: Path) -> None:
        """Move a legacy path-based background into the upload field once."""
        if self._background_upload_values():
            return
        legacy = str(self._cfg("card_background_custom", "") or "").strip()
        if not legacy:
            return
        candidate = Path(legacy).expanduser()
        if not candidate.is_absolute():
            candidate = Path(__file__).resolve().parent / candidate
        candidate = candidate.resolve(strict=False)
        if not candidate.is_file():
            return
        ext = candidate.suffix.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            return
        base = data_dir.resolve(strict=False)
        upload_dir = (
            base / "files" / "display" / "card_background_upload"
        ).resolve(strict=False)
        canonical = upload_dir / f"background{ext}"
        try:
            upload_dir.mkdir(parents=True, exist_ok=True)
            if candidate != canonical:
                shutil.copy2(candidate, canonical)
            for path in upload_dir.iterdir():
                if path.is_file() and path.resolve(strict=False) != canonical:
                    path.unlink(missing_ok=True)
            rel = canonical.relative_to(base).as_posix()
            self._set_cfg("card_background_upload", [rel])
            self._set_cfg("card_background_custom", "")
            self._persist_config()
            logger.info(
                "STALZONE legacy custom background migrated to upload field"
            )
        except Exception:
            logger.warning(
                "STALZONE legacy background migration failed",
                exc_info=True,
            )

    def _normalize_background_upload(self, data_dir: Path | None = None) -> None:
        """Keep exactly one uploaded background and overwrite it on re-upload.

        AstrBot's file field appends every upload to the config list.  Copy the
        newest file to a stable ``background.<ext>`` name, delete the older
        uploads and shrink the config to that one path.
        """
        base = (data_dir or self._cache_dir()).resolve(strict=False)
        values = self._background_upload_values()
        if not values:
            return
        upload_dir = (
            base / "files" / "display" / "card_background_upload"
        ).resolve(strict=False)
        chosen: Path | None = None
        for value in reversed(values):
            rel = value.replace("\\", "/").lstrip("/")
            if not rel:
                continue
            target = (base / rel).resolve(strict=False)
            try:
                target.relative_to(upload_dir)
            except ValueError:
                continue
            if target.is_file():
                chosen = target
                break
        if chosen is None:
            return
        ext = chosen.suffix.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            logger.warning(
                "STALZONE background upload has unsupported extension: %s",
                chosen.name,
            )
            return
        canonical = upload_dir / f"background{ext}"
        try:
            upload_dir.mkdir(parents=True, exist_ok=True)
            if chosen != canonical:
                shutil.copy2(chosen, canonical)
            for path in upload_dir.iterdir():
                if path.is_file() and path.resolve(strict=False) != canonical:
                    path.unlink(missing_ok=True)
            rel = canonical.relative_to(base).as_posix()
            if values != [rel]:
                self._set_cfg("card_background_upload", [rel])
                self._persist_config()
        except Exception:
            logger.warning(
                "STALZONE background upload normalization failed",
                exc_info=True,
            )

    def _item_index_stamp(self, path: Path) -> tuple[float, str]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0.0, ""
        if not isinstance(payload, dict) or not isinstance(
            payload.get("items"), list
        ):
            return 0.0, ""
        raw = str(payload.get("generated_at") or "").strip()
        if raw:
            try:
                parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                return parsed.timestamp(), raw
            except ValueError:
                pass
        try:
            return path.stat().st_mtime, raw
        except OSError:
            return 0.0, raw

    def _merge_bundled_item_index(self, runtime: Path, bundled: Path) -> bool:
        """Refresh a runtime index from the package without losing new items.

        ``/sz 检查`` may have discovered official items that are newer than
        the bundled snapshot.  When a later plugin build refreshes the
        runtime index, keep those runtime-only official entries instead of
        replacing the whole file.
        """
        runtime_payload = load_json(runtime, {})
        bundled_payload = load_json(bundled, {})
        if not isinstance(runtime_payload, dict) or not isinstance(
            bundled_payload, dict
        ):
            return False
        runtime_items = runtime_payload.get("items")
        bundled_items = bundled_payload.get("items")
        if not isinstance(runtime_items, list) or not isinstance(
            bundled_items, list
        ):
            return False
        bundled_ids = {
            str(item.get("id"))
            for item in bundled_items
            if isinstance(item, dict) and item.get("id")
        }
        extras = [
            item
            for item in runtime_items
            if isinstance(item, dict)
            and item.get("id")
            and str(item["id"]) not in bundled_ids
            and str(item.get("source") or "") == "official"
        ]
        merged = dict(bundled_payload)
        if extras:
            merged["items"] = list(bundled_items) + extras
            merged["count"] = len(merged["items"])
            official_count = sum(
                1
                for item in merged["items"]
                if isinstance(item, dict)
                and str(item.get("source") or "") == "official"
            )
            merged["official_count"] = official_count
            merged["supplemental_count"] = len(merged["items"]) - official_count
        try:
            write_json_atomic(runtime, merged)
        except OSError:
            logger.warning(
                "STALZONE bundled item index merge failed", exc_info=True
            )
            return False
        logger.info(
            "STALZONE bundled item index is newer; refreshed runtime index "
            "(kept %d runtime-only official item(s))",
            len(extras),
        )
        return True

    def _merge_missing_bundled_items(self, runtime: Path, bundled: Path) -> bool:
        """Add package-only items to a newer runtime index.

        ``/sz 检查`` can advance the runtime timestamp without knowing about
        supplemental items shipped later (for example an item whose handbook
        ID differs from its auction ID).  When the runtime copy is newer than
        the package, append missing bundled entries and copy the auction
        mapping onto matching entries instead of leaving the user on an older
        catalog.
        """
        runtime_payload = load_json(runtime, {})
        bundled_payload = load_json(bundled, {})
        if not isinstance(runtime_payload, dict) or not isinstance(
            bundled_payload, dict
        ):
            return False
        runtime_items = runtime_payload.get("items")
        bundled_items = bundled_payload.get("items")
        if not isinstance(runtime_items, list) or not isinstance(
            bundled_items, list
        ):
            return False
        runtime_by_id = {
            str(item.get("id")): item
            for item in runtime_items
            if isinstance(item, dict) and item.get("id")
        }
        added = patched = 0
        for bundled_item in bundled_items:
            if not isinstance(bundled_item, dict) or not bundled_item.get("id"):
                continue
            item_id = str(bundled_item["id"])
            target = runtime_by_id.get(item_id)
            if target is None:
                runtime_items.append(dict(bundled_item))
                runtime_by_id[item_id] = runtime_items[-1]
                added += 1
                continue
            for field in ("auction_id", "source", "key", "icon", "cat"):
                value = bundled_item.get(field)
                if not value:
                    continue
                if field == "auction_id" or not target.get(field):
                    if target.get(field) != value:
                        target[field] = value
                        patched += 1
        if not added and not patched:
            return False
        runtime_payload["count"] = len(runtime_items)
        official_count = sum(
            1
            for item in runtime_items
            if isinstance(item, dict) and str(item.get("source") or "") == "official"
        )
        runtime_payload["official_count"] = official_count
        runtime_payload["supplemental_count"] = len(runtime_items) - official_count
        try:
            write_json_atomic(runtime, runtime_payload)
        except OSError:
            logger.warning(
                "STALZONE bundled item index incremental merge failed",
                exc_info=True,
            )
            return False
        logger.info(
            "STALZONE runtime item index kept newer copy; merged %d bundled "
            "item(s) and patched %d field(s)",
            added,
            patched,
        )
        return True

    def _ensure_runtime_item_index(
        self,
        data_dir: Path,
        *,
        bundled_path: Path | None = None,
    ) -> Path:
        """Keep the mutable index in plugin data, not in the update package.

        The packaged ``item_index.json`` is replaced on every plugin update.
        Runtime changes from ``/sz 检查`` must live in the data directory so an
        update cannot silently roll new items back.  On first start, recover
        the newest valid item index from existing backups when it is newer
        than the bundled snapshot.
        """
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        runtime = data_dir / "item_index.json"
        bundled = Path(
            bundled_path or Path(__file__).with_name("item_index.json")
        )
        if runtime.is_file():
            bundled_stamp, _ = self._item_index_stamp(bundled)
            runtime_stamp, _ = self._item_index_stamp(runtime)
            if bundled_stamp > runtime_stamp:
                if not self._merge_bundled_item_index(runtime, bundled):
                    shutil.copy2(bundled, runtime)
                    logger.info(
                        "STALZONE bundled item index is newer; refreshed runtime index"
                    )
            else:
                self._merge_missing_bundled_items(runtime, bundled)
            return runtime
        candidates: list[Path] = []
        if bundled.is_file():
            candidates.append(bundled)
        backup_root = data_dir / "item_db_backups"
        try:
            backups = sorted(
                (
                    path / "item_index.json"
                    for path in backup_root.iterdir()
                    if path.is_dir()
                ),
                key=lambda path: self._item_index_stamp(path)[0],
                reverse=True,
            )
        except OSError:
            backups = []
        candidates.extend(path for path in backups if path.is_file())
        if not candidates:
            return runtime
        source = max(candidates, key=lambda path: self._item_index_stamp(path)[0])
        try:
            shutil.copy2(source, runtime)
            logger.info(
                "STALZONE runtime item index initialized from %s",
                source,
            )
        except OSError:
            logger.warning(
                "STALZONE runtime item index copy failed", exc_info=True
            )
        return runtime

    def _apply_card_background(self) -> Path:
        uploaded = self._uploaded_background_path()
        return set_card_background(
            self._cfg("card_background", "default"),
            uploaded or self._cfg("card_background_custom", ""),
            self._cfg("card_panel_opacity", 0.90),
        )

    def _sync_render_config(self) -> None:
        """Apply live WebUI changes before rendering a card.

        The renderer keeps the watermark/background in module globals for
        speed, so without this a change made while the plugin is running would
        only take effect after a reload.
        """
        set_creator_watermark_hidden(self._hide_creator_watermark())
        self._apply_font_settings()
        self._apply_card_background()

    # ------------------------------------------------------------------ config
    def _migrate_config_groups(self) -> None:
        """Move legacy flat config into grouped schema paths.

        AstrBot's grouped schema adds nested defaults; without this migration
        a pre-grouping flat value could be ignored or removed.  Plain dict
        configs (tests and legacy callers) keep their flat values untouched.
        """
        if type(self.config) is dict:
            return
        for key, path in CONFIG_PATHS.items():
            try:
                if key not in self.config:
                    continue
                flat = self.config.get(key)
                node: Any = self.config
                for part in path[:-1]:
                    child = node.get(part)
                    if not isinstance(child, dict):
                        child = {}
                        node[part] = child
                    node = child
                current = node.get(path[-1], _MISSING)
                default = CONFIG_DEFAULTS.get(key, _MISSING)
                if current is _MISSING or (
                    default is not _MISSING
                    and current == default
                    and flat != default
                ):
                    node[path[-1]] = flat
                self.config.pop(key, None)
            except Exception:
                logger.debug(
                    "STALZONE config migration failed for %s",
                    key,
                    exc_info=True,
                )

    def _upgrade_config_defaults(self) -> None:
        """Adopt new watch defaults only when the old default was unchanged."""
        for key, (old, new) in CONFIG_OLD_DEFAULTS.items():
            try:
                if self._cfg(key, old) == old:
                    self._set_cfg(key, new)
            except Exception:
                logger.debug(
                    "STALZONE config default upgrade failed for %s",
                    key,
                    exc_info=True,
                )

    def _migrate_auto_update_disabled(self, data_dir: Path) -> None:
        """Turn off the old default-enabled auto-update once.

        Installs that ran the v1 migration were opted in without an explicit
        choice.  A v2 marker keeps a later `/sz 自动更新 开启` from being
        undone on restart.
        """
        marker = data_dir / "auto_update_default_v2.marker"
        if marker.exists():
            return
        try:
            v1 = data_dir / "auto_update_default_v1.marker"
            if v1.exists() and self._cfg_bool("auto_update", False):
                self._set_cfg("auto_update", False)
                self._persist_config()
                logger.info(
                    "STALZONE auto-update default migrated to disabled; "
                    "use /sz 自动更新 开启 to opt in"
                )
        except Exception:
            logger.debug(
                "STALZONE auto-update disable migration failed",
                exc_info=True,
            )
        finally:
            try:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("1", encoding="utf-8")
            except OSError:
                logger.debug(
                    "STALZONE auto-update v2 marker could not be written"
                )

    def _migrate_font_weight_default(self, data_dir: Path) -> None:
        """Move the old 400 default to 600 once, without overriding later choices."""
        marker = data_dir / "font_weight_default_v1.marker"
        if marker.exists():
            return
        try:
            current = self._cfg("font_weight", 600)
            try:
                value = int(round(float(current)))
            except (TypeError, ValueError):
                value = 600
            if value == 400:
                self._set_cfg("font_weight", "600")
                self._persist_config()
                logger.info(
                    "STALZONE font weight default migrated from 400 to 600"
                )
        except Exception:
            logger.debug(
                "STALZONE font weight default migration failed",
                exc_info=True,
            )
        finally:
            try:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("1", encoding="utf-8")
            except OSError:
                logger.debug(
                    "STALZONE font weight migration marker could not be written"
                )

    def _migrate_price_watch_low_power(self, data_dir: Path) -> None:
        """Move old fast watch defaults to the low-power 3-minute cadence.

        The official auction API hides listings for their first ten minutes,
        so polling every minute only increases API load.  A v2 marker also
        covers the unreleased 300-second trial default; a later explicit value
        is never rewritten.
        """
        marker = data_dir / "price_watch_low_power_v2.marker"
        if marker.exists():
            return
        try:
            current = self._cfg("price_watch_interval", 180)
            try:
                value = int(current)
            except (TypeError, ValueError):
                value = 180
            if value in (60, 120, 300):
                self._set_cfg("price_watch_interval", 180)
                self._persist_config()
                logger.info(
                    "STALZONE price-watch interval migrated from %ss to 180s "
                    "(official auction API exposes listings after 10 minutes)",
                    value,
                )
        except Exception:
            logger.debug(
                "STALZONE price-watch interval migration failed",
                exc_info=True,
            )
        finally:
            try:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("1", encoding="utf-8")
            except OSError:
                logger.debug(
                    "STALZONE price-watch migration marker could not be written"
                )

    def _cfg(self, key: str, default: Any = "") -> Any:
        try:
            flat_found = key in self.config
            flat = self.config.get(key)
        except AttributeError:
            return default
        # Plain dict configs are the test/backward-compatible shape.  AstrBotConfig
        # exposes save_config(); grouped values are authoritative there.
        legacy_flat_first = type(self.config) is dict or not callable(
            getattr(self.config, "save_config", None)
        )
        if legacy_flat_first and flat_found:
            return flat
        path = CONFIG_PATHS.get(key)
        nested_found = False
        nested = None
        if path:
            try:
                node: Any = self.config
                for part in path:
                    if not isinstance(node, dict) or part not in node:
                        break
                    node = node[part]
                else:
                    nested_found = True
                    nested = node
            except Exception:
                nested_found = False
        if nested_found:
            if not flat_found:
                return nested
            schema_default = CONFIG_DEFAULTS.get(key, _MISSING)
            try:
                if (
                    schema_default is not _MISSING
                    and nested == schema_default
                    and flat != schema_default
                ):
                    # Old flat config wins until the user edits the grouped UI.
                    return flat
            except Exception:
                pass
            return nested
        if flat_found:
            return flat
        return default

    def _set_cfg(self, key: str, value: Any) -> None:
        """Write a config value to both the grouped path and legacy flat key."""
        try:
            path = CONFIG_PATHS.get(key)
            if path:
                node: Any = self.config
                for part in path[:-1]:
                    child = node.get(part)
                    if not isinstance(child, dict):
                        child = {}
                        node[part] = child
                    node = child
                node[path[-1]] = value
        except Exception:
            logger.debug("STALZONE grouped config write failed: %s", key, exc_info=True)
        try:
            # Plain dicts are the test/legacy shape; AstrBotConfig uses the
            # grouped path so stale flat aliases cannot override a later UI edit.
            if type(self.config) is dict:
                self.config[key] = value
        except Exception:
            logger.debug("STALZONE legacy config write failed: %s", key, exc_info=True)

    def _hide_creator_watermark(self) -> bool:
        value = self._cfg("hide_creator_watermark", False)
        if value is None:
            return False
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)

    def _region(self) -> str:
        return str(self._cfg("region", "ru") or "ru").strip().lower()

    def _api_base(self) -> str:
        configured = self._cfg("api_base", "")
        return str(configured or os.getenv("STALZONE_API_BASE") or PRODUCTION_BASE_URL).strip()

    def _api_timeout(self) -> float:
        try:
            value = float(self._cfg("api_timeout", DEFAULT_TIMEOUT_SECONDS))
        except (TypeError, ValueError):
            value = DEFAULT_TIMEOUT_SECONDS
        if value <= 0:
            value = DEFAULT_TIMEOUT_SECONDS
        return max(5.0, min(60.0, value))

    def _is_demo(self) -> bool:
        try:
            return normalize_base_url(self._api_base()).rstrip("/") == DEMO_BASE_URL
        except StalzoneAPIError:
            return False

    def _shared_http_client(self) -> httpx.AsyncClient:
        """Reuse one connection pool across commands instead of re-handshaking."""
        base = normalize_base_url(self._api_base())
        timeout = self._api_timeout()
        if (
            self._http_client is None
            or self._http_base != base
            or self._http_timeout != timeout
        ):
            previous = self._http_client
            self._http_client = httpx.AsyncClient(
                base_url=base,
                timeout=build_http_timeout(timeout),
                follow_redirects=True,
            )
            self._http_base = base
            self._http_timeout = timeout
            if previous is not None:
                try:
                    asyncio.get_running_loop().create_task(previous.aclose())
                except RuntimeError:
                    pass
        return self._http_client

    def _make_client(self, region: str | None = None) -> StalzoneAPIClient:
        return StalzoneAPIClient(
            client_id=str(self._cfg("client_id", "") or ""),
            client_secret=str(self._cfg("client_secret", "") or ""),
            region=region or self._region(),
            base_url=self._api_base(),
            client=self._shared_http_client(),
            timeout=self._api_timeout(),
            health=self._api_health,
        )

    def _render_mode(self) -> str:
        mode = str(self._cfg("render_mode", "auto") or "auto").strip().lower()
        return mode if mode in {"auto", "text", "image"} else "auto"

    def _api_gate(self) -> asyncio.Semaphore:
        if self._api_semaphore is None:
            self._api_semaphore = asyncio.Semaphore(6)
        return self._api_semaphore

    @staticmethod
    def _jitter(max_seconds: float = 5.0) -> float:
        """Small random delay so multiple bots do not wake up together."""
        return random.uniform(0.0, max(0.0, max_seconds))

    @asynccontextmanager
    async def _timed_lock(self, lock: Any, timeout: float):
        """Acquire a lock with a deadline; yield whether it was acquired."""
        acquired = False
        try:
            await asyncio.wait_for(lock.acquire(), timeout)
            acquired = True
        except asyncio.TimeoutError:
            pass
        try:
            yield acquired
        finally:
            if acquired:
                lock.release()

    def _background_slot(self, timeout: float = 2.0):
        """Try to take the background API lock; skip instead of queueing."""
        return self._timed_lock(self._background_api_lock, timeout)

    def _background_gate(self, timeout: float = 5.0):
        """Bounded wait for an API permit so background tasks cannot hang."""
        return self._timed_lock(self._api_gate(), timeout)

    # ---------------------------------------------------- automatic emission
    def _load_auto_state(self) -> dict[str, Any]:
        try:
            payload = json.loads(self._auto_state_path.read_text(encoding="utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_auto_state(self) -> None:
        try:
            text = json.dumps(self._auto_state, ensure_ascii=False, indent=2)
            if text == self._auto_state_saved_json:
                return
            self._auto_state_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._auto_state_path.with_suffix(".tmp")
            temp.write_text(text, encoding="utf-8")
            temp.replace(self._auto_state_path)
            self._auto_state_saved_json = text
        except OSError:
            logger.warning("STALZONE automatic emission state could not be saved")

    # ------------------------------------------------------- price watch state
    @staticmethod
    def _watch_key(
        session: str,
        user_id: str,
        item_id: str,
        quality: int | None,
        level: int,
    ) -> str:
        return (
            f"{session}|{user_id}|{item_id}|"
            f"{'any' if quality is None else quality}|{int(level)}"
        )

    def _watch_cap_error(
        self,
        subs: dict[str, dict[str, Any]],
        target: dict[str, Any],
        item_id: str,
        quality: int | None,
        level: int,
        region: str,
    ) -> tuple[str, str, dict[str, Any] | None]:
        """Return (error, key, existing) for the per-user/session caps."""
        key = self._watch_key(
            target["session"],
            target["user_id"],
            item_id,
            quality,
            level,
        )
        existing = subs.get(key)
        user_items = {
            str(sub.get("item_id") or "")
            for sub in subs.values()
            if str(sub.get("user_id") or "") == target["user_id"]
        }
        try:
            per_user = max(1, int(self._cfg("price_watch_per_user", 3) or 3))
        except (TypeError, ValueError):
            per_user = 2
        if existing is None and item_id not in user_items and len(user_items) >= per_user:
            return f"每位用户最多关注 {per_user} 种神器；请先取消一个再添加。", key, existing
        user_total = 0
        if existing is None:
            user_total = sum(
                1
                for sub in subs.values()
                if str(sub.get("user_id") or "") == target["user_id"]
            )
            try:
                total_limit = max(
                    1,
                    min(100, int(self._cfg("price_watch_user_total", 12) or 12)),
                )
            except (TypeError, ValueError):
                total_limit = 8
            if user_total >= total_limit:
                return (
                    f"每位用户最多同时保留 {total_limit} 条关注；"
                    "请先取消一条再添加。",
                    key,
                    existing,
                )
        session_items = {
            (str(sub.get("region") or ""), str(sub.get("item_id") or ""))
            for sub in subs.values()
            if str(sub.get("session") or "") == target["session"]
        }
        try:
            session_limit = max(1, int(self._cfg("price_watch_session_items", 8) or 8))
        except (TypeError, ValueError):
            session_limit = 5
        if (
            existing is None
            and (region, item_id) not in session_items
            and len(session_items) >= session_limit
        ):
            return (
                f"本会话最多同时关注 {session_limit} 种不同神器；"
                "请先取消一个再添加。",
                key,
                existing,
            )
        return "", key, existing

    def _load_watch_state(self) -> dict[str, Any]:
        try:
            payload = json.loads(self._watch_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            payload = {}
        subscriptions: dict[str, dict[str, Any]] = {}
        raw = payload.get("subscriptions") if isinstance(payload, dict) else None
        now = datetime.now(timezone.utc)
        for key, value in (raw.items() if isinstance(raw, dict) else []):
            if not isinstance(value, dict):
                continue
            session = str(value.get("session") or "").strip()
            user_id = str(value.get("user_id") or "").strip()
            item_id = str(value.get("item_id") or "").strip()
            if not session or not user_id or not item_id:
                continue
            try:
                level = int(value.get("level"))
            except (TypeError, ValueError):
                continue
            if not 0 <= level <= 15:
                continue
            quality_raw = value.get("quality")
            try:
                quality = (
                    None if quality_raw in (None, "", "any") else int(quality_raw)
                )
            except (TypeError, ValueError):
                quality = None
            mode = str(value.get("mode") or "absolute").lower()
            if mode not in {"absolute", "relative"}:
                mode = "absolute"
            expires = parse_time(value.get("expires_at"))
            if expires is not None and expires <= now:
                continue
            seen_raw = value.get("seen")
            seen: dict[str, str] = {}
            if isinstance(seen_raw, dict):
                for signature, stamp in list(seen_raw.items())[-100:]:
                    seen[str(signature)] = str(stamp)
            subscriptions[str(key)] = {
                "session": session,
                "user_id": user_id,
                "user_name": str(value.get("user_name") or user_id),
                "private": bool(value.get("private")),
                "platform": str(value.get("platform") or ""),
                "region": str(value.get("region") or self._region()).lower(),
                "item_id": item_id,
                "quality": quality,
                "level": level,
                "mode": mode,
                "threshold": value.get("threshold"),
                "relative_pct": value.get("relative_pct"),
                "cap": value.get("cap"),
                "created_at": str(value.get("created_at") or now.isoformat()),
                "expires_at": (
                    str(value.get("expires_at"))
                    if value.get("expires_at")
                    else (now + timedelta(days=WATCH_DEFAULT_TTL_DAYS)).isoformat()
                ),
                "last_checked": str(value.get("last_checked") or ""),
                "last_notified": str(value.get("last_notified") or ""),
                "last_median": value.get("last_median"),
                "seen": seen,
            }
        try:
            cursor = max(0, int(payload.get("cursor") or 0))
        except (TypeError, ValueError, AttributeError):
            cursor = 0
        return {"version": 1, "cursor": cursor, "subscriptions": subscriptions}

    def _save_watch_state(self) -> None:
        try:
            self._watch_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._watch_path.with_suffix(".tmp")
            temp.write_text(
                json.dumps(self._watch_state, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            temp.replace(self._watch_path)
        except OSError:
            logger.warning("STALZONE price-watch state could not be saved")

    def _watch_subs(self) -> dict[str, dict[str, Any]]:
        raw = self._watch_state.get("subscriptions")
        return raw if isinstance(raw, dict) else {}

    def _cfg_bool(self, key: str, default: bool = False) -> bool:
        value = self._cfg(key, default)
        if value is None:
            return default
        if isinstance(value, str):
            text = value.strip().lower()
            if not text:
                return default
            return text in {"1", "true", "yes", "on"}
        return bool(value)

    def _font_scale_setting(self) -> float:
        try:
            value = float(self._cfg("font_scale", 1.00))
        except (TypeError, ValueError):
            value = 1.00
        return max(0.80, min(1.30, value))

    def _font_weight_setting(self) -> int:
        try:
            value = int(round(float(self._cfg("font_weight", 600))))
        except (TypeError, ValueError):
            value = 400
        return max(100, min(900, value))

    def _font_cache_signature(self) -> str:
        configured = str(self._cfg("font_path", "") or "").strip()
        font = find_cjk_font(configured or None)
        resolved = str(font) if font is not None else ""
        return f"{configured}|{resolved}|{font_settings_signature()}"

    def _purge_text_render_cache(self) -> None:
        """Delete cached help/usage cards rendered with old font settings."""
        data_dir = self._cache_dir()
        removed = 0
        for folder in ("help", "usage"):
            try:
                for path in (data_dir / folder).glob("*.png"):
                    try:
                        path.unlink(missing_ok=True)
                        removed += 1
                    except OSError:
                        continue
            except OSError:
                continue
        if removed:
            logger.info(
                "STALZONE font settings changed; removed %d cached card image(s)",
                removed,
            )

    def _apply_font_settings(self) -> None:
        """Apply WebUI font scale/weight and invalidate old text caches once."""
        scale = set_font_scale(self._font_scale_setting())
        weight = set_font_weight(self._font_weight_setting())
        configured = str(self._cfg("font_path", "") or "").strip()
        font = find_cjk_font(configured or None)
        resolved = str(font) if font is not None else ""
        signature = f"{configured}|{resolved}|{scale:.2f}|{weight}"
        marker = getattr(self, "_font_settings_marker", None)
        previous = ""
        if marker is not None:
            try:
                previous = Path(marker).read_text(encoding="utf-8").strip()
            except OSError:
                previous = ""
        if previous != signature:
            self._purge_text_render_cache()
        self._font_render_signature = signature
        if marker is not None:
            try:
                Path(marker).parent.mkdir(parents=True, exist_ok=True)
                Path(marker).write_text(signature + chr(10), encoding="utf-8")
            except OSError:
                logger.debug(
                    "STALZONE font settings marker could not be saved",
                    exc_info=True,
                )

    def _watch_enabled(self) -> bool:
        value = self._cfg("price_watch_enabled", True)
        if value is None:
            return True
        if isinstance(value, str):
            text = value.strip().lower()
            return not text or text not in {"0", "false", "no", "off"}
        return bool(value)

    def _watch_ttl_days(self) -> int:
        try:
            value = int(
                self._cfg("price_watch_ttl_days", WATCH_DEFAULT_TTL_DAYS)
                or WATCH_DEFAULT_TTL_DAYS
            )
        except (TypeError, ValueError):
            value = WATCH_DEFAULT_TTL_DAYS
        return max(1, min(WATCH_MAX_TTL_DAYS, value))


    def _auto_notify_enabled(self) -> bool:
        value = self._cfg("emission_auto_notify", True)
        if value is None:
            return True
        if isinstance(value, str):
            text = value.strip().lower()
            return not text or text not in {"0", "false", "no", "off"}
        return bool(value)

    @staticmethod
    def _group_key(value: Any) -> str:
        """Extract a numeric OneBot group id or a QQ Official group openid."""
        text = str(value or "").strip()
        if not text:
            return ""
        match = GROUP_TARGET_RE.search(text)
        session = (match.group(1) if match else text).strip()
        upper = session.upper()
        index = upper.find("GROUP-")
        if index >= 0:
            key = session[index:]
        else:
            # aiocqhttp unique_session uses "{sender_id}_{group_id}".
            parts = session.split("_")
            if len(parts) > 1 and parts[-1].isdigit():
                key = parts[-1]
            elif "USER-" in upper:
                return ""
            else:
                key = session
        if key.isdigit() or key.upper().startswith("GROUP-"):
            return key if GROUP_KEY_RE.fullmatch(key) else ""
        return ""

    @staticmethod
    def _has_group_umo(value: Any) -> bool:
        return bool(GROUP_TARGET_RE.search(str(value or "").strip()))

    @staticmethod
    def _platform_from_target(value: Any) -> str:
        match = re.match(
            r"(?i)^([^:]+):(?:GroupMessage|FriendMessage|PrivateMessage):",
            str(value or "").strip(),
        )
        return match.group(1) if match else ""

    @staticmethod
    def _is_official_platform(platform: str) -> bool:
        return str(platform or "").strip().lower().startswith(
            OFFICIAL_PLATFORM_PREFIXES
        )

    @classmethod
    def _is_auto_supported_platform(cls, platform: str) -> bool:
        """QQ-compatible OneBot adapters can push; official and other bots cannot."""
        text = str(platform or "").strip().lower()
        if not text or cls._is_official_platform(text):
            return False
        # Custom OneBot adapter IDs are common; only reject clearly non-QQ
        # platforms.
        return not text.startswith(NON_QQ_PLATFORM_PREFIXES)

    @classmethod
    def _group_number(cls, value: Any) -> str:
        """Accept a group number/openid or a full group UMO."""
        return cls._group_key(value)

    def _group_values(self, key: str) -> list[str]:
        raw = self._cfg(key, [])
        if isinstance(raw, str):
            values: list[Any] = [part for part in re.split(r"[,，;；\s]+", raw) if part]
        elif isinstance(raw, (list, tuple, set)):
            values = list(raw)
        else:
            return []
        return [str(value).strip() for value in values if str(value).strip()]

    def _group_ids(self, key: str) -> set[str]:
        return {group for value in self._group_values(key) if (group := self._group_number(value))}

    def _platform_prefix(self) -> str:
        state_platform = str(self._auto_state.get("platform") or "").strip()
        if self._is_auto_supported_platform(state_platform):
            return state_platform
        for value in (
            self._cfg("emission_notify_target", ""),
            self._auto_state.get("target"),
        ):
            prefix = self._platform_from_target(value)
            if self._is_auto_supported_platform(prefix):
                return prefix
        for value in self._group_values("emission_group_whitelist"):
            prefix = self._platform_from_target(value)
            if self._is_auto_supported_platform(prefix):
                return prefix
        return ""

    def _notify_targets(self) -> list[str]:
        """Return allow-listed proactive groups; QQ Official is skipped."""
        blacklist = self._group_ids("emission_group_blacklist")
        whitelist = self._group_values("emission_group_whitelist")
        if not whitelist:
            return []
        prefix = self._platform_prefix()
        targets: list[str] = []
        seen: set[str] = set()
        for value in whitelist:
            group = self._group_number(value)
            if not group or group in blacklist or group in seen:
                continue
            explicit_platform = (
                self._platform_from_target(value)
                if self._has_group_umo(value)
                else ""
            )
            platform = explicit_platform or prefix
            if not self._is_auto_supported_platform(platform):
                continue
            if not group.isdigit():
                continue
            seen.add(group)
            # Normalize away aiocqhttp unique_session's "{sender}_{group}"
            # suffix so the proactive alert targets the group, not a member.
            targets.append(f"{platform}:GroupMessage:{group}")
        return targets

    def _auto_target_allowed(self, target: str) -> bool:
        group = self._group_key(target)
        if not group or not group.isdigit():
            return False
        if not self._is_auto_supported_platform(
            self._platform_from_target(target)
        ):
            return False
        if group in self._group_ids("emission_group_blacklist"):
            return False
        whitelist = self._group_ids("emission_group_whitelist")
        return not whitelist or group in whitelist

    def _remember_notify_target(self, event: AstrMessageEvent) -> None:
        target = str(getattr(event, "unified_msg_origin", "") or "").strip()
        if not target:
            return
        changed = False
        platform = self._platform_from_target(target)
        if platform and self._is_auto_supported_platform(platform):
            if self._auto_state.get("platform") != platform:
                self._auto_state["platform"] = platform
                changed = True
        if self._auto_target_allowed(target):
            if self._auto_state.get("target") != target:
                self._auto_state["target"] = target
                changed = True
        if changed:
            self._save_auto_state()

    def _emission_subscribers(self) -> dict[str, dict[str, Any]]:
        raw = self._auto_state.get("subscribers")
        if not isinstance(raw, dict):
            return {}
        subscribers: dict[str, dict[str, Any]] = {}
        for key, value in raw.items():
            if not isinstance(value, dict):
                continue
            session = str(value.get("session") or "").strip()
            user_id = str(value.get("user_id") or "").strip()
            if not session or not user_id:
                continue
            subscribers[str(key)] = {
                "session": session,
                "user_id": user_id,
                "name": str(value.get("name") or user_id),
                "private": bool(value.get("private")),
                "created_at": str(value.get("created_at") or ""),
            }
        return subscribers

    @staticmethod
    def _subscriber_key(session: str, user_id: str) -> str:
        return f"{session}|{user_id}"

    @staticmethod
    def _event_sender_id(event: Any) -> str:
        getter = getattr(event, "get_sender_id", None)
        if callable(getter):
            try:
                value = getter()
            except Exception:
                value = None
            if value not in (None, ""):
                return str(value)
        for attr in ("sender_id", "user_id"):
            value = getattr(event, attr, None)
            if value not in (None, ""):
                return str(value)
        raw = getattr(getattr(event, "message_obj", None), "raw_message", None)
        sender = getattr(raw, "sender", None)
        value = getattr(sender, "user_id", None)
        return str(value) if value not in (None, "") else ""

    @staticmethod
    def _event_sender_name(event: Any) -> str:
        getter = getattr(event, "get_sender_name", None)
        if callable(getter):
            try:
                value = getter()
            except Exception:
                value = None
            if value not in (None, ""):
                return str(value)
        raw = getattr(getattr(event, "message_obj", None), "raw_message", None)
        sender = getattr(raw, "sender", None)
        for attr in ("card", "nickname"):
            value = getattr(sender, attr, None)
            if value not in (None, ""):
                return str(value)
        return ""

    def _event_is_private(self, event: Any) -> bool:
        checker = getattr(event, "is_private_chat", None)
        if callable(checker):
            try:
                return bool(checker())
            except Exception:
                pass
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        if re.search(r"(?i):(?:FriendMessage|PrivateMessage):", session):
            return True
        return not self._has_group_umo(session)

    def _subscription_reply(self, event: Any, text: str) -> Any:
        """Reply with a real @ in groups and plain text in private chats."""
        private = self._event_is_private(event)
        name = self._event_sender_name(event)
        user_id = self._event_sender_id(event)
        if (
            not private
            and user_id
            and AstrAt is not None
            and AstrPlain is not None
            and callable(getattr(event, "chain_result", None))
        ):
            try:
                return event.chain_result(
                    [
                        AstrAt(name=name or user_id, qq=user_id),
                        AstrPlain(f"：{text}"),
                    ]
                )
            except Exception:
                logger.exception("STALZONE subscription mention failed")
        if private:
            return event.plain_result(text)
        return event.plain_result(
            f"@{name or user_id}：{text}" if (name or user_id) else text
        )

    def _subscriber_chain(
        self, entries: list[dict[str, Any]], text: str
    ) -> Any:
        if MessageChain is None:
            raise RuntimeError("MessageChain unavailable")
        if not entries:
            raise RuntimeError("no subscriber entries")
        chain = MessageChain()
        if not entries[0].get("private"):
            for entry in entries:
                name = str(entry.get("name") or entry.get("user_id") or "")
                user_id = str(entry.get("user_id") or "")
                try:
                    chain.at(name or user_id, user_id)
                except Exception:
                    chain.message(f"@{name or user_id} ")
            chain.message(f"：{text}")
        else:
            chain.message(text)
        return chain

    async def _notify_emission_subscribers(
        self, payload: dict[str, Any], start: Any = None
    ) -> int:
        """Notify one-shot subscribers; successful ones are removed."""
        subscribers = self._emission_subscribers()
        if not subscribers:
            return 0
        start_time = start
        if not isinstance(start_time, datetime):
            start_time = parse_auction_time(payload.get("currentStart"))
        start_label = ""
        if isinstance(start_time, datetime):
            try:
                start_label = start_time.astimezone(CST).strftime("%m-%d %H:%M")
            except Exception:
                start_label = ""
        sent = 0
        changed = False
        text = "您订阅的风暴已经开始"
        if start_label:
            text += f"（{start_label}）"
        text += "，下一场风暴需重新订阅。"
        batches: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        for key, entry in subscribers.items():
            created = parse_auction_time(entry.get("created_at"))
            if (
                isinstance(start_time, datetime)
                and created is not None
                and start_time <= created
            ):
                # Subscribed while this storm was already active; keep the
                # entry for the next storm instead of notifying immediately.
                continue
            target = str(entry.get("session") or "")
            platform = self._platform_from_target(target)
            if not self._is_auto_supported_platform(platform):
                logger.warning(
                    "STALZONE subscription target skipped on unsupported platform: %s",
                    target,
                )
                continue
            batches.setdefault(target, []).append((key, entry))
        for index, (target, items) in enumerate(batches.items()):
            if index:
                await asyncio.sleep(EMISSION_SEND_INTERVAL)
            try:
                chain = self._subscriber_chain(
                    [entry for _key, entry in items], text
                )
                result = await self.context.send_message(target, chain)
                if result is False:
                    raise RuntimeError("send_message returned False")
                for key, _entry in items:
                    subscribers.pop(key, None)
                changed = True
                sent += len(items)
            except Exception as exc:
                logger.warning(
                    "STALZONE subscription notification failed for %s: %s",
                    target,
                    exc,
                )
        if changed:
            self._auto_state["subscribers"] = subscribers
            self._save_auto_state()
        return sent

    @staticmethod
    def _event_group_id(event: Any) -> str:
        getter = getattr(event, "get_group_id", None)
        if callable(getter):
            try:
                value = getter()
            except Exception:
                value = None
            if value not in (None, ""):
                return str(value).strip()
        value = getattr(event, "group_id", None)
        if value not in (None, ""):
            text = str(value).strip()
            if text.isdigit():
                return text
        target = str(getattr(event, "unified_msg_origin", "") or "").strip()
        match = GROUP_TARGET_RE.search(target)
        if match:
            return StalzonePlugin._group_key(match.group(1))
        return ""

    @staticmethod
    def _event_self_id(event: Any) -> str:
        getter = getattr(event, "get_self_id", None)
        if callable(getter):
            try:
                value = getter()
            except Exception:
                value = None
            if value not in (None, ""):
                return str(value).strip()
        message_obj = getattr(event, "message_obj", None)
        value = getattr(message_obj, "self_id", None)
        return str(value).strip() if value not in (None, "") else ""

    async def _bot_can_mention_all(self, event: Any) -> bool:
        """Return True only when the bot account is a group owner/admin."""
        target = str(getattr(event, "unified_msg_origin", "") or "").strip()
        platform = self._platform_from_target(target)
        if not platform:
            getter = getattr(event, "get_platform_name", None)
            if callable(getter):
                try:
                    platform = str(getter() or "").strip()
                except Exception:
                    platform = ""
        if not self._is_auto_supported_platform(platform):
            return False
        group_id = self._event_group_id(event)
        self_id = self._event_self_id(event)
        if not (group_id.isdigit() and self_id.isdigit()):
            return False
        bot = getattr(event, "bot", None)
        call_action = getattr(bot, "call_action", None)
        if not callable(call_action):
            return False
        params: dict[str, Any] = {
            "group_id": int(group_id),
            "user_id": int(self_id),
            "no_cache": True,
        }
        message_obj = getattr(event, "message_obj", None)
        routing_self = getattr(message_obj, "self_id", None)
        if routing_self not in (None, ""):
            params["self_id"] = routing_self
        try:
            info = await asyncio.wait_for(
                call_action("get_group_member_info", **params),
                timeout=3.0,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("STALZONE blizzard role check failed: %s", exc)
            return False
        if not isinstance(info, dict):
            return False
        role = str(
            info.get("role") or info.get("member_role") or ""
        ).strip().lower()
        if role not in {"owner", "admin"}:
            return False
        returned_id = info.get("user_id")
        if returned_id not in (None, "") and str(returned_id) != self_id:
            return False
        return True

    async def _handle_blizzard(self, event: Any, argument: str = "") -> Any:
        action = str(argument or "").strip().lower()
        if action not in BLIZZARD_CONFIRM_WORDS:
            return event.plain_result(BLIZZARD_CONFIRM_PROMPT)
        scope = self._choice_scope(event)
        now = time.monotonic()
        last = self._blizzard_cooldowns.get(scope)
        if last is not None and now - last < BLIZZARD_COOLDOWN_SECONDS:
            remaining = max(
                1, int(BLIZZARD_COOLDOWN_SECONDS - (now - last)) + 1
            )
            return event.plain_result(
                f"暴风雪提醒刚刚已发送，请 {remaining} 秒后再试。"
            )
        if len(self._blizzard_cooldowns) > 500:
            cutoff = now - BLIZZARD_COOLDOWN_SECONDS
            for old_scope, stamped in list(self._blizzard_cooldowns.items()):
                if stamped < cutoff:
                    self._blizzard_cooldowns.pop(old_scope, None)
            if len(self._blizzard_cooldowns) > 500:
                self._blizzard_cooldowns.pop(
                    next(iter(self._blizzard_cooldowns)), None
                )
        group_id = self._event_group_id(event)
        can_at_all = (
            await self._bot_can_mention_all(event) if group_id else False
        )
        self._blizzard_cooldowns[scope] = now
        if (
            can_at_all
            and group_id
            and AstrAt is not None
            and AstrPlain is not None
            and callable(getattr(event, "chain_result", None))
        ):
            return event.chain_result(
                [AstrAt(qq="all"), AstrPlain(BLIZZARD_ALERT_TEXT)]
            )
        return event.plain_result(BLIZZARD_ALERT_TEXT)

    def _handle_emission_subscribe(self, event: Any, argument: str = "") -> Any:
        action = str(argument or "").strip().lower()
        if action in {"取消", "退订", "unsubscribe", "off"}:
            action = "cancel"
        elif action in {"状态", "status", "查询"}:
            action = "status"
        elif action:
            return event.plain_result("用法：/sz 风暴订阅 [取消|状态]")
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        if not session:
            return event.plain_result("无法识别当前会话，订阅失败。")
        platform = self._platform_from_target(session)
        if not self._is_auto_supported_platform(platform):
            return event.plain_result(
                "当前平台不支持主动推送，暂时无法订阅风暴。"
            )
        if not self._auto_notify_enabled():
            return event.plain_result(
                "自动风暴提醒已在配置中关闭，暂时无法订阅。"
            )
        if not (
            str(self._cfg("client_id", "") or "").strip()
            and str(self._cfg("client_secret", "") or "").strip()
        ):
            return event.plain_result("未配置 STALZONE API 凭证，无法订阅风暴。")
        user_id = self._event_sender_id(event)
        if not user_id:
            return event.plain_result("无法识别当前用户，订阅失败。")
        subscribers = self._emission_subscribers()
        key = self._subscriber_key(session, user_id)
        if action == "cancel":
            existed = subscribers.pop(key, None) is not None
            self._auto_state["subscribers"] = subscribers
            self._save_auto_state()
            return self._subscription_reply(
                event,
                "已取消风暴订阅。" if existed else "您当前没有风暴订阅。",
            )
        if action == "status":
            entry = subscribers.get(key)
            if entry is None:
                return self._subscription_reply(
                    event,
                    "当前会话尚未订阅风暴。发送 /sz 风暴订阅 可订阅下一场。",
                )
            created = parse_auction_time(entry.get("created_at"))
            stamp = (
                created.astimezone(CST).strftime("%m-%d %H:%M")
                if created is not None
                else "未知"
            )
            return self._subscription_reply(
                event,
                f"已订阅下一场风暴（订阅时间 {stamp}，UTC+8）。",
            )
        subscribers[key] = {
            "session": session,
            "user_id": user_id,
            "name": self._event_sender_name(event) or user_id,
            "private": self._event_is_private(event),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._auto_state["subscribers"] = subscribers
        self._save_auto_state()
        self._start_emission_auto()
        return self._subscription_reply(
            event,
            "已成功订阅下一场风暴，届时会在当前会话提醒您。",
        )

    def _auto_diag(self) -> dict[str, Any]:
        state = self._auto_state
        whitelist = self._group_values("emission_group_whitelist")
        enabled = self._auto_notify_enabled()
        subscribers = len(self._emission_subscribers())
        targets = self._notify_targets() if enabled and whitelist else []
        if not enabled:
            status = "关闭"
        elif not whitelist and not subscribers:
            status = "未配置白名单"
        elif subscribers and not targets:
            status = "仅订阅提醒"
        elif subscribers:
            status = "已启用（群发 + 订阅）"
        elif not targets:
            status = "无可用 OneBot 群"
        else:
            status = "已启用"
        previous_end = parse_auction_time(state.get("last_previous_end"))
        now = datetime.now(timezone.utc)
        if not enabled or (not targets and not subscribers):
            window = "不轮询"
        elif state.get("active"):
            window = "风暴进行中"
        elif previous_end is None:
            window = "等待探测（每 3 分钟）"
        else:
            elapsed = (now - previous_end).total_seconds()
            if elapsed < 2 * 3600:
                window = (
                    f"等待窗口（约 {int((2 * 3600 - elapsed) // 60)} 分钟后；"
                    "每 3 分钟预检）"
                )
            elif elapsed < 4 * 3600 + 90:
                window = "2–4 小时窗口内（每分钟）"
            else:
                window = "等待下一场风暴（每 3 分钟探测）"

        def stamp(value: Any) -> str:
            try:
                moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=timezone.utc)
                return moment.astimezone(CST).strftime("%m-%d %H:%M")
            except (TypeError, ValueError):
                return "—"

        sent = state.get("last_send_success")
        failed = state.get("last_send_failed")
        last_send = (
            f"成功 {int(sent or 0)} / 失败 {int(failed or 0)}"
            f" · {stamp(state.get('last_send_at'))}"
            if state.get("last_send_at")
            else "—"
        )
        return {
            "auto_status": status,
            "auto_window": window,
            "auto_whitelist": len(whitelist),
            "auto_targets": len(targets),
            "auto_subscribers": subscribers,
            "auto_last_check": stamp(state.get("last_check_at")),
            "auto_last_send": last_send,
            "auto_last_error": str(state.get("last_error") or "—")[:160],
        }

    async def _emission_auto_loop(self) -> None:
        force = True
        while True:
            try:
                if await self._emission_auto_tick(force=force):
                    force = False
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "STALZONE automatic emission check failed: %s", exc
                )
                self._auto_state["last_error"] = (
                    f"{type(exc).__name__}: {exc}"
                )[:240]
                self._auto_state["last_error_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
                self._auto_state["last_check_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
                self._save_auto_state()
            try:
                await asyncio.sleep(60 + self._jitter())
            except asyncio.CancelledError:
                raise

    async def _emission_auto_tick(self, *, force: bool = False) -> bool:
        """Poll the official emission API only in the 2–4h after-storm window."""
        if not self._notify_targets() and not self._emission_subscribers():
            return False
        state = self._auto_state
        now = datetime.now(timezone.utc)
        previous_end = parse_auction_time(state.get("last_previous_end"))
        active = bool(state.get("active"))
        if not force and not active:
            in_window = False
            if previous_end is not None:
                elapsed = (now - previous_end).total_seconds()
                # One grace minute catches a storm starting at the very end.
                in_window = 2 * 3600 <= elapsed < 4 * 3600 + 90
            if not in_window:
                last_probe = parse_auction_time(state.get("last_probe_at"))
                if (
                    last_probe is not None
                    and (now - last_probe).total_seconds()
                    < self.AUTO_SLOW_PROBE_SECONDS
                ):
                    return False
                state["last_probe_at"] = now.isoformat()
        async with self._background_slot() as acquired:
            if not acquired:
                logger.debug(
                    "STALZONE emission tick skipped: background API busy"
                )
                return False
            await self._wait_foreground_idle()
            async with self._background_gate() as gate_acquired:
                if not gate_acquired:
                    logger.debug(
                        "STALZONE emission tick skipped: API gate busy"
                    )
                    return False
                async with self._make_client() as client:
                    payload = await client.get_emission()
                    region = client.region
        if not isinstance(payload, dict):
            return False
        current_start = parse_auction_time(payload.get("currentStart"))
        payload_previous_end = parse_auction_time(payload.get("previousEnd"))
        state["last_check_at"] = now.isoformat()
        state["last_error"] = ""
        state["last_error_at"] = ""
        if (
            current_start is None
            and payload_previous_end is None
            and previous_end is None
        ):
            self._save_auto_state()
            return False
        if payload_previous_end is not None:
            state["last_previous_end"] = payload_previous_end.isoformat()
        state["region"] = region.lower()
        if current_start is None:
            if active:
                # If the API has not published the finished storm's end yet,
                # anchor the next window to this detection instead of an old
                # timestamp that would stall the 2–4h gate forever.
                if (
                    payload_previous_end is None
                    or previous_end is None
                    or payload_previous_end <= previous_end
                ):
                    state["last_previous_end"] = now.isoformat()
                state["active"] = False
            elif force:
                state["active"] = False
            self._save_auto_state()
            return True
        state["active"] = True
        start_key = current_start.isoformat()
        if start_key != str(state.get("last_notified_start", "")):
            state["last_notified_start"] = start_key
            state["notified_targets"] = []
        elif "notified_targets" not in state:
            legacy = str(state.get("target", "") or "").strip()
            state["notified_targets"] = (
                [legacy] if self._auto_target_allowed(legacy) else []
            )
        targets = self._notify_targets()
        raw_notified = state.get("notified_targets")
        already = (
            {str(target) for target in raw_notified}
            if isinstance(raw_notified, list)
            else set()
        )
        pending = [target for target in targets if target not in already]
        if pending:
            sent, failed = await self._send_emission_alert(payload, region, pending)
            state["last_send_at"] = now.isoformat()
            state["last_send_success"] = len(sent)
            state["last_send_failed"] = len(failed)
            if sent:
                state["notified_targets"] = list(
                    dict.fromkeys([*already, *sent])
                )
            if failed:
                logger.warning(
                    "STALZONE automatic emission alert failed for %d target(s)",
                    len(failed),
                )
        subscriber_sent = await self._notify_emission_subscribers(
            payload, current_start
        )
        if subscriber_sent:
            state["last_subscriber_send_at"] = now.isoformat()
            state["last_subscriber_send"] = subscriber_sent
            logger.info(
                "STALZONE emission subscription notified %d user(s) for %s",
                subscriber_sent,
                start_key,
            )
        self._save_auto_state()
        return True

    async def _send_emission_alert(
        self,
        payload: dict[str, Any],
        region: str,
        targets: list[str],
    ) -> tuple[list[str], list[str]]:
        """Render the alert once, then send it to every pending group."""
        targets = list(
            dict.fromkeys(str(target).strip() for target in targets if str(target).strip())
        )
        if not targets:
            return [], []
        if MessageChain is None:
            logger.warning("STALZONE automatic emission alert needs MessageChain support")
            return [], targets
        try:
            view = build_emission_alert_view(payload, region)
        except Exception as exc:
            logger.warning(
                "STALZONE automatic emission alert view failed: %s", exc
            )
            return [], targets
        text = str(view.get("text", "风暴已开始"))
        image_path: Path | None = None
        if self._render_mode() != "text":
            self._sync_render_config()
            try:
                image_path = await asyncio.to_thread(
                    render_emission_alert_card,
                    view,
                    font_path=str(self._cfg("font_path", "") or "") or None,
                )
            except Exception as exc:
                logger.warning(
                    "STALZONE automatic emission alert render failed: %s", exc
                )
        try:
            sent: list[str] = []
            failed: list[str] = []
            for index, target in enumerate(targets):
                if index:
                    await asyncio.sleep(EMISSION_SEND_INTERVAL)
                try:
                    if image_path is not None:
                        try:
                            chain = MessageChain().file_image(str(image_path))
                        except Exception:
                            chain = MessageChain().message(text)
                    else:
                        chain = MessageChain().message(text)
                    result = await self.context.send_message(target, chain)
                    if result is False:
                        raise RuntimeError("send_message returned False")
                    sent.append(target)
                except Exception as exc:
                    failed.append(target)
                    if exc.__class__.__name__ == "ApiNotAvailable":
                        logger.warning(
                            "STALZONE automatic emission alert could not reach %s: "
                            "%s; check the adapter/account connection",
                            target,
                            exc,
                        )
                    else:
                        logger.warning(
                            "STALZONE automatic emission alert failed for %s: %s; "
                            "check the group number and whether the bot is in that group",
                            target,
                            exc,
                        )
            return sent, failed
        finally:
            if image_path is not None:
                try:
                    image_path.unlink(missing_ok=True)
                except OSError:
                    pass

    async def initialize(self) -> None:
        self._register_background_preview_apis()
        self._register_font_preview_apis()
        set_creator_watermark_hidden(self._hide_creator_watermark())
        self._apply_card_background()
        try:
            await asyncio.to_thread(self._prune_update_backups, self._cache_dir())
            await asyncio.to_thread(self._prune_temp_archives, self._cache_dir())
        except Exception as exc:
            logger.warning("STALZONE update-backup cleanup failed: %s", exc)
        self._start_emission_auto()
        self._start_auto_update()
        self._start_arsenal_refresh()
        self._start_price_watch()

    def _start_emission_auto(self) -> None:
        if not self._auto_notify_enabled():
            return
        if not str(self._cfg("client_id", "") or "").strip():
            logger.warning("STALZONE automatic emission disabled: missing client_id")
            return
        if not str(self._cfg("client_secret", "") or "").strip():
            logger.warning("STALZONE automatic emission disabled: missing client_secret")
            return
        if not self._group_values("emission_group_whitelist") and not self._emission_subscribers():
            logger.warning(
                "STALZONE automatic emission has no group whitelist or "
                "subscribers; polling stays disabled"
            )
            return
        if not self._notify_targets() and not self._emission_subscribers():
            logger.warning(
                "STALZONE automatic emission has no usable OneBot target; "
                "QQ Official bots cannot send unsolicited alerts"
            )
            return
        if self._auto_task is not None and not self._auto_task.done():
            return
        self._auto_task = asyncio.create_task(self._emission_auto_loop())
        logger.info(
            "STALZONE automatic emission enabled for region %s (groups=%d, subscribers=%d)",
            self._region().upper(),
            len(self._notify_targets()),
            len(self._emission_subscribers()),
        )

    def _start_auto_update(self) -> None:
        # Keep the daily loop alive even while the option is off, so enabling
        # it in the WebUI or via /sz 自动更新 does not require a reload.
        if self._update_auto_task is not None and not self._update_auto_task.done():
            return
        self._update_auto_task = asyncio.create_task(self._update_auto_loop())
        if self._cfg_bool("auto_update", False):
            label = self._auto_update_time_label(
                self._cfg("auto_update_time", "")
            )
            schedule = (
                f"daily at {label} UTC+8"
                if label
                else "startup then every 24 hours"
            )
            logger.info(
                "STALZONE automatic plugin update enabled (%s)", schedule
            )

    @staticmethod
    def _arsenal_int(value: Any, default: int | None = None) -> int | None:
        try:
            return int(float(str(value).strip()))
        except (TypeError, ValueError):
            return default

    def _load_arsenal_static(self) -> list[dict[str, Any]]:
        try:
            payload = json.loads(
                self._arsenal_items_path.read_text(encoding="utf-8")
            )
            items = payload.get("items")
            return (
                [item for item in items if isinstance(item, dict)]
                if isinstance(items, list)
                else []
            )
        except (OSError, ValueError):
            logger.warning("STALZONE arsenal item data could not be loaded")
            return []

    def _arsenal_icon_path(self, item: dict[str, Any]) -> Path | None:
        icon = str(item.get("icon") or "").strip()
        if icon:
            path = Path(__file__).parent / icon
            if path.is_file():
                return path
        catalog_id = str(item.get("catalog_id") or "").strip()
        if catalog_id:
            for directory in self._item_db_icon_dirs():
                path = directory / f"{catalog_id}.png"
                if path.is_file():
                    return path
        return None

    def _load_arsenal_cache(self) -> None:
        try:
            payload = json.loads(
                self._arsenal_cache_path.read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            return
        if not isinstance(payload, dict):
            return
        if payload.get("version") != ARSENAL_CACHE_VERSION:
            try:
                self._arsenal_cache_path.unlink(missing_ok=True)
            except OSError:
                pass
            return
        region = str(payload.get("region") or "").lower()
        if region and region != self._region():
            return
        items = payload.get("items")
        if not isinstance(items, dict):
            return
        self._arsenal_prices = {
            str(key): value
            for key, value in items.items()
            if isinstance(value, dict)
        }
        self._arsenal_generated_at = str(payload.get("generated_at") or "")
        self._arsenal_cache_region = region

    def _prune_arsenal_cache(self) -> None:
        """Drop obsolete keys and abandoned temp files from the cache."""
        valid = {
            str(item.get("key") or item.get("lunar_id") or "")
            for item in self._arsenal_static
            if item.get("key") or item.get("lunar_id")
        }
        cleaned = {
            key: value
            for key, value in self._arsenal_prices.items()
            if key in valid
            and isinstance(value, dict)
            and (
                value.get("unavailable")
                or (self._arsenal_int(value.get("price")) or 0) > 0
            )
        }
        changed = cleaned != self._arsenal_prices
        self._arsenal_prices = cleaned
        temp = self._arsenal_cache_path.with_suffix(".tmp")
        try:
            if temp.is_file() and time.time() - temp.stat().st_mtime > 3600:
                temp.unlink(missing_ok=True)
        except OSError:
            pass
        if changed:
            self._save_arsenal_cache()

    def _arsenal_refresh_mode(self) -> str:
        mode = str(
            self._cfg("arsenal_refresh_mode", "interval") or "interval"
        ).strip().lower()
        return mode if mode in {"interval", "daily", "off"} else "interval"

    def _arsenal_refresh_hours(self) -> int:
        raw = str(self._cfg("arsenal_refresh_hours", "3") or "3").strip()
        match = re.match(r"\d+", raw)
        try:
            value = int(match.group()) if match else 3
        except (TypeError, ValueError):
            value = 3
        return max(1, min(24, value))

    def _arsenal_refresh_hour(self) -> int:
        raw = str(self._cfg("arsenal_refresh_hour", "12") or "12").strip()
        try:
            value = int(raw.split(":", 1)[0])
        except (TypeError, ValueError):
            value = 12
        return max(0, min(23, value))

    def _arsenal_refresh_label(self) -> str:
        mode = self._arsenal_refresh_mode()
        if mode == "off":
            return "自动刷新已关闭"
        if mode == "daily":
            return f"每天 {self._arsenal_refresh_hour():02d}:00 更新"
        return f"每 {self._arsenal_refresh_hours()} 小时更新"

    def _arsenal_cache_stale(self) -> bool:
        mode = self._arsenal_refresh_mode()
        if mode == "off":
            return False
        if self._arsenal_cache_region != self._region():
            return True
        generated = parse_auction_time(self._arsenal_generated_at)
        if generated is None:
            return True
        now = datetime.now(timezone.utc)
        if mode == "daily":
            now_cst = now.astimezone(CST)
            target = now_cst.replace(
                hour=self._arsenal_refresh_hour(),
                minute=0,
                second=0,
                microsecond=0,
            )
            generated_cst = generated.astimezone(CST)
            if now_cst < target:
                return (
                    now_cst - generated_cst
                ).total_seconds() > 86400
            return generated_cst < target
        return (
            now - generated
        ).total_seconds() > self._arsenal_refresh_hours() * 3600

    def _save_arsenal_cache(self) -> None:
        try:
            self._arsenal_cache_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._arsenal_cache_path.with_suffix(".tmp")
            temp.write_text(
                json.dumps(
                    {
                        "version": ARSENAL_CACHE_VERSION,
                        "region": self._arsenal_cache_region,
                        "generated_at": self._arsenal_generated_at,
                        "items": self._arsenal_prices,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            temp.replace(self._arsenal_cache_path)
        except OSError:
            logger.warning("STALZONE arsenal price cache could not be saved")

    def _query_begin(self) -> None:
        self._query_depth += 1

    def _query_end(self) -> None:
        if self._query_depth > 0:
            self._query_depth -= 1

    async def _wait_foreground_idle(self, max_wait: float = 5.0) -> float:
        # Background refresh yields to interactive commands, but a leaked or
        # unusually long foreground command must not block price-watch for
        # minutes.  The remaining API permits still leave room for
        # interactive queries if this bounded wait expires.
        started = time.monotonic()
        while (
            self._query_depth > 0
            and time.monotonic() - started < max_wait
        ):
            await asyncio.sleep(0.2)
        elapsed = time.monotonic() - started
        if self._query_depth > 0:
            logger.warning(
                "STALZONE background wait for foreground exceeded %.1fs "
                "(depth=%s); proceeding with remaining API permits",
                elapsed,
                self._query_depth,
            )
        await asyncio.sleep(0.1)
        return elapsed

    async def _wait_arsenal_idle(self) -> None:
        await self._wait_foreground_idle()

    def _arsenal_median(
        self, payload: dict[str, Any], now: datetime | None = None
    ) -> tuple[int | None, int, int]:
        now = now or datetime.now(timezone.utc)
        cutoff = now - timedelta(days=3)
        samples: list[list[float]] = []
        total_weight = 0
        raw = payload.get("prices") if isinstance(payload, dict) else None
        for entry in raw if isinstance(raw, list) else []:
            if not isinstance(entry, dict):
                continue
            price = self._arsenal_int(entry.get("price"))
            amount = self._arsenal_int(entry.get("amount")) or 1
            timestamp = parse_auction_time(entry.get("time"))
            if not price or price <= 0:
                continue
            if timestamp is not None and timestamp < cutoff:
                continue
            # History price is the whole lot; stackable items must be
            # normalized to a per-unit price before taking the median.
            unit = price / max(1, amount)
            samples.append([unit, max(1, amount)])
            total_weight += max(1, amount)
        deals = len(samples)
        if total_weight < 5:
            return None, deals, 0
        samples.sort(key=lambda sample: sample[0])
        trim = int(total_weight * 0.10)
        dropped = 0

        # Trim 10% of *units* from each tail, not 10% of lots, so a large
        # stack cannot be removed as if it were one outlier.
        def _trim_low(amount: int) -> int:
            consumed = 0
            index = 0
            while amount > 0 and index < len(samples):
                take = min(amount, int(samples[index][1]))
                samples[index][1] -= take
                amount -= take
                consumed += take
                if samples[index][1] <= 0:
                    samples.pop(index)
                else:
                    index += 1
            return consumed

        def _trim_high(amount: int) -> int:
            consumed = 0
            index = len(samples) - 1
            while amount > 0 and index >= 0:
                take = min(amount, int(samples[index][1]))
                samples[index][1] -= take
                amount -= take
                consumed += take
                if samples[index][1] <= 0:
                    samples.pop(index)
                index -= 1
            return consumed

        dropped += _trim_low(trim)
        dropped += _trim_high(trim)
        remaining_weight = sum(int(sample[1]) for sample in samples)
        if remaining_weight <= 0:
            return None, deals, dropped
        target = (remaining_weight + 1) / 2
        accumulated = 0.0
        median = samples[-1][0] if samples else None
        for unit, weight in samples:
            accumulated += int(weight)
            if accumulated >= target:
                median = unit
                break
        return (
            int(round(median)) if median is not None else None,
            deals,
            dropped,
        )

    async def _arsenal_fetch_history(self, client: Any, item_id: str) -> dict[str, Any]:
        # Keep at most one background refresh request in flight and yield to
        # foreground commands before consuming an API permit.
        async with self._background_slot() as acquired:
            if not acquired:
                raise BackgroundBusy("background API busy")
            await self._wait_foreground_idle()
            async with self._background_gate() as gate_acquired:
                if not gate_acquired:
                    raise BackgroundBusy("API gate busy")
                return await client.get_auction_history(
                    item_id, limit=200, offset=0
                )

    def _arsenal_auction_item_id(self, item: dict[str, Any]) -> str:
        """Return the auction ID for an arsenal row.

        Arsenal snapshots use the handbook ``catalog_id``.  Some catalog IDs
        (resources, component packs) are rejected by the auction API, while
        the item index carries the real short auction ID.
        """
        item_id = str(
            item.get("catalog_id") or item.get("lunar_id") or ""
        ).strip()
        if not item_id:
            return ""
        indexed = self.item_index.get(item_id) if self.item_index else None
        if indexed:
            mapped = str(indexed.get("auction_id") or "").strip()
            if mapped:
                return mapped
        return item_id

    async def _refresh_arsenal_snapshot(self) -> None:
        if not self._arsenal_static:
            return
        if self._arsenal_lock is None:
            self._arsenal_lock = asyncio.Lock()
        if self._arsenal_lock.locked():
            return
        async with self._arsenal_lock:
            region = self._region()
            previous = (
                dict(self._arsenal_prices)
                if self._arsenal_cache_region == region
                else {}
            )
            updated = dict(previous)
            updated_count = 0
            resolved_count = 0
            try:
                async with self._make_client() as client:
                    for item in self._arsenal_static:
                        if str(item.get("price_source") or "") != "auction":
                            continue
                        # catalog_id is the official handbook ID; some items
                        # need the shorter auction ID stored in the index.
                        item_id = self._arsenal_auction_item_id(item)
                        if not item_id or not item.get("accepted", True):
                            continue
                        try:
                            payload = await self._arsenal_fetch_history(
                                client, item_id
                            )
                        except asyncio.CancelledError:
                            raise
                        except BackgroundBusy:
                            logger.debug(
                                "STALZONE arsenal refresh skipped: background API busy"
                            )
                            return
                        except (BadRequestError, NotFoundError) as exc:
                            logger.info(
                                "STALZONE arsenal official item unavailable: %s (%s)",
                                item_id,
                                exc,
                            )
                            payload = None
                        except Exception as exc:
                            logger.warning(
                                "STALZONE arsenal official price failed for %s: %s",
                                item_id,
                                exc,
                            )
                            payload = None
                        price = None
                        deals = dropped = 0
                        if payload is not None:
                            price, deals, dropped = self._arsenal_median(payload)
                        key = str(item.get("key") or item_id)
                        if price is not None:
                            updated[key] = {
                                "price": price,
                                "deals": deals,
                                "dropped": dropped,
                                "source": "auction",
                            }
                            updated_count += 1
                            resolved_count += 1
                            continue
                        updated[key] = {
                            "unavailable": True,
                            "reason": "no_official_price",
                            "source": "auction",
                        }
                        resolved_count += 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("STALZONE arsenal price refresh failed: %s", exc)
            if not resolved_count and not previous:
                logger.warning(
                    "STALZONE arsenal refresh produced no prices; retrying next cycle"
                )
                return
            generated = datetime.now(timezone.utc)
            # Snapshot swap is intentionally a single assignment after the loop.
            self._arsenal_prices = updated
            self._arsenal_generated_at = generated.isoformat()
            self._arsenal_cache_region = region
            self._save_arsenal_cache()
            logger.info(
                "STALZONE arsenal snapshot updated: %d prices, %d resolved, "
                "%d auction items",
                updated_count,
                resolved_count,
                sum(
                    1
                    for item in self._arsenal_static
                    if item.get("price_source") == "auction"
                ),
            )

    async def _arsenal_loop(self) -> None:
        last_attempt = 0.0
        while True:
            try:
                self._load_arsenal_cache()
                self._prune_arsenal_cache()
                if (
                    self._arsenal_cache_stale()
                    and time.monotonic() - last_attempt >= 300
                ):
                    last_attempt = time.monotonic()
                    await self._refresh_arsenal_snapshot()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "STALZONE arsenal background refresh failed: %s", exc
                )
            await asyncio.sleep(60 + self._jitter())

    def _start_arsenal_refresh(self) -> None:
        if not self._arsenal_static:
            return
        if self._arsenal_task is not None and not self._arsenal_task.done():
            return
        self._arsenal_task = asyncio.create_task(self._arsenal_loop())
        logger.info("STALZONE arsenal background refresh started")

    @staticmethod
    def _arsenal_limit_text(raw: Any) -> str:
        text = str(raw or "").strip()
        if "не принимает" in text.lower():
            return "不收"
        if "лимита" in text.lower():
            return "无限制"
        return text or "—"

    def _arsenal_view(self) -> dict[str, Any] | None:
        if not self._arsenal_static:
            return None
        entries: list[dict[str, Any]] = []
        cache_ready = bool(self._arsenal_generated_at)
        for item in self._arsenal_static:
            key = str(item.get("key") or item.get("lunar_id") or "")
            rep = max(0, self._arsenal_int(item.get("reputation")) or 0)
            raw_limit = item.get("daily_limit")
            limit_text = self._arsenal_limit_text(raw_limit)
            accepted = bool(item.get("accepted", True)) and limit_text != "不收"
            unlimited = limit_text == "无限制"
            limit_value = self._arsenal_int(str(raw_limit).replace(",", "")) or 0
            source = str(item.get("price_source") or "auction")
            unit: int | None = None
            unavailable = False
            reference = False
            source_label = "拍卖"
            if accepted:
                if source == "manual":
                    unit = self._arsenal_int(item.get("manual_price"))
                    source_label = "手动"
                elif source in {"reference", "recycle"}:
                    unit = self._arsenal_int(item.get("manual_price"))
                    if unit is None:
                        unit = self._arsenal_int(item.get("seed_price"))
                    source_label = "回收" if source == "recycle" else "参考"
                else:
                    cached = self._arsenal_prices.get(key)
                    if isinstance(cached, dict):
                        if cached.get("unavailable"):
                            unavailable = True
                        else:
                            unit = self._arsenal_int(cached.get("price"))
                    if unit is None:
                        unit = self._arsenal_int(item.get("seed_price"))
                        reference = unit is not None
                        if reference:
                            source_label = "参考"
            per_ten_k = (
                (10000 + rep - 1) // rep if rep else None
            )
            total = unit * per_ten_k if unit and per_ten_k else None
            days: int | None = None
            if accepted and rep:
                if unlimited:
                    days = 1
                elif limit_value:
                    days = (10000 + rep * limit_value - 1) // (
                        rep * limit_value
                    )
            entries.append(
                {
                    "name": str(item.get("zh") or item.get("en") or key),
                    "en": str(item.get("en") or ""),
                    "icon_path": str(self._arsenal_icon_path(item) or ""),
                    "color": item_rank_color(item.get("color")),
                    "limit_text": limit_text,
                    "reputation": rep,
                    "unit_price": unit,
                    "weight": item.get("weight"),
                    "total_price": total,
                    "total_price_text": f"{total:,}" if total is not None else "—",
                    "days": days,
                    "source": (
                        source_label
                        if unit is not None
                        else ("无报价" if accepted else "—")
                    ),
                    "accepted": accepted,
                }
            )
        ranked = sorted(
            (entry for entry in entries if entry["accepted"] and entry["total_price"] is not None),
            key=lambda entry: entry["total_price"],
        )
        for index, entry in enumerate(ranked, 1):
            entry["rank"] = index
            entry["ranked"] = True
        unranked = [entry for entry in entries if not entry.get("ranked")]
        unranked.sort(
            key=lambda entry: (not entry["accepted"], entry["name"])
        )
        ordered = ranked + unranked
        generated = parse_auction_time(self._arsenal_generated_at)
        generated_label = (
            generated.astimezone(CST).strftime("%m-%d %H:%M")
            if generated is not None
            else "更新中"
        )
        refresh_label = self._arsenal_refresh_label()
        cache_note = (
            f"价格快照：{generated_label} UTC+8｜后台空闲刷新（{refresh_label}）"
            "｜官方无报价时使用内置参考价"
            if generated is not None
            else f"初始参考价 + 手动价；官方 3 日价格后台刷新（{refresh_label}），完成后整图切换"
        )
        return {
            "region": self._region().upper(),
            "generated_at": generated_label,
            "reset_label": "每日 12:00 重置",
            "entries": ordered,
            "auction_count": sum(
                1
                for item in self._arsenal_static
                if item.get("price_source") == "auction"
            ),
            "manual_count": sum(
                1
                for item in self._arsenal_static
                if item.get("price_source") == "manual"
            ),
            "reference_count": sum(
                1
                for item in self._arsenal_static
                if item.get("price_source") == "reference"
            ),
            "recycle_count": sum(
                1
                for item in self._arsenal_static
                if item.get("price_source") == "recycle"
            ),
            "data_note": (
                "拍卖价：近 3 日成交中位数并剔除极值｜手动/参考/回收：策展固定价｜"
                "无限制=无每日上限｜不收=当前不接收｜回收=绿色固定回收价"
            ),
            "cache_note": cache_note,
        }

    async def _handle_arsenal(self) -> PluginReply:
        view = self._arsenal_view()
        if view is None:
            return PluginReply(
                "军械库数据未加载，请联系管理员更新 arsenal_items.json。",
                sub="arsenal",
            )
        if self._arsenal_cache_stale():
            self._start_arsenal_refresh()
        return PluginReply(
            format_arsenal_text(view),
            arsenal_view=view,
            sub="arsenal",
        )

    async def _handle_roadmap(self) -> PluginReply:
        payload = load_json(self._roadmap_path, {})
        view = build_roadmap_view(payload)
        if not view.get("months"):
            return PluginReply(
                "千里眼数据未加载，请联系管理员检查 roadmap.json。",
                sub="roadmap",
            )
        return PluginReply(
            format_roadmap_text(view),
            roadmap_view=view,
            sub="roadmap",
        )

    async def _handle_effect(self, argument: str) -> PluginReply | str:
        payload = load_json(self._effects_path, {})
        _key, effect = resolve_effect(payload, argument)
        if not effect:
            names = effect_names_text(payload)
            message = f"未找到效果「{self._display_query(argument)}」。"
            if names:
                message += f"\n支持：{names}。"
            message += "\n用法：/sz 效果 <效果名> 或 /sz effect <effect>"
            return message
        view = build_effect_view(payload, effect)
        return PluginReply(
            format_effect_text(view),
            effect_view=view,
            sub="effect",
        )

    def _cache_get(self, key: str) -> Any:
        item = self._api_cache.get(key)
        if item is None:
            self._api_cache_misses += 1
            return None
        expires, value = item
        if time.monotonic() > expires:
            self._api_cache.pop(key, None)
            self._api_cache_misses += 1
            return None
        self._api_cache_hits += 1
        return value

    def _cache_set(self, key: str, value: Any, ttl: float) -> None:
        now = time.monotonic()
        if key not in self._api_cache and len(self._api_cache) >= 128:
            for old_key, (expires, _value) in list(self._api_cache.items()):
                if expires <= now:
                    self._api_cache.pop(old_key, None)
            if len(self._api_cache) >= 128:
                self._api_cache.pop(next(iter(self._api_cache)), None)
        self._api_cache[key] = (now + ttl, value)

    def _cache_stats(self) -> tuple[int, int, int]:
        return (
            len(self._api_cache),
            self._api_cache_hits,
            self._api_cache_misses,
        )

    def _cache_dir(self) -> Path:
        """Return the plugin data directory, falling back to temp in tests."""
        if self._help_cache_dir is not None:
            return self._help_cache_dir
        candidates: list[Path] = []
        try:
            from astrbot.api.star import StarTools

            getter = getattr(StarTools, "get_data_dir", None)
            if getter is not None:
                try:
                    base = getter("astrbot_plugin_stalzone")
                except TypeError:
                    base = getter()
                if base:
                    candidates.append(Path(base))
        except Exception:
            pass
        try:
            getter = getattr(self.context, "get_data_dir", None)
            if getter is not None:
                try:
                    base = getter("astrbot_plugin_stalzone")
                except TypeError:
                    base = getter()
                if base:
                    candidates.append(Path(base))
        except Exception:
            pass
        env_dir = os.getenv("ASTRBOT_DATA_DIR", "").strip()
        if env_dir:
            candidates.append(Path(env_dir))
        for base in candidates:
            path = base if base.name == "astrbot_plugin_stalzone" else base / "astrbot_plugin_stalzone"
            try:
                path.mkdir(parents=True, exist_ok=True)
                self._help_cache_dir = path
                return path
            except OSError:
                continue
        path = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone" / "data"
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self._help_cache_dir = path
        return path

    def _help_cache_path(self) -> Path:
        background_stamp = card_background_stamp()
        key = hashlib.sha1(
            "|".join(
                [
                    PLUGIN_VERSION,
                    self._region(),
                    str(self._is_demo()),
                    str(self._cfg("font_path", "") or ""),
                    str(self._hide_creator_watermark()),
                    background_stamp,
                    self._font_cache_signature(),
                ]
            ).encode("utf-8")
        ).hexdigest()[:10]
        env = "demo" if self._is_demo() else "prod"
        return self._cache_dir() / "help" / f"help_{self._region()}_{env}_{key}.png"

    async def _help_image(self) -> Path | None:
        self._sync_render_config()
        cache = self._help_cache_path()
        try:
            if cache.is_file() and cache.stat().st_size > 1024:
                return cache
        except OSError:
            pass
        if self._help_lock is None:
            self._help_lock = asyncio.Lock()
        async with self._help_lock:
            try:
                if cache.is_file() and cache.stat().st_size > 1024:
                    return cache
            except OSError:
                pass
            cache.parent.mkdir(parents=True, exist_ok=True)
            result = await asyncio.to_thread(
                render_help_card,
                region=self._region(),
                demo=self._is_demo(),
                version=PLUGIN_VERSION,
                font_path=str(self._cfg("font_path", "") or "").strip() or None,
                output=cache,
            )
            if result:
                # Version/region changes must not leave old help images behind.
                try:
                    for old in cache.parent.glob("help_*.png"):
                        if old != cache:
                            old.unlink(missing_ok=True)
                except OSError:
                    pass
            return result

    def _usage_cache_path(self, key: str, text: str | None = None) -> Path:
        parts = [
            PLUGIN_VERSION,
            key,
            str(self._cfg("font_path", "") or ""),
            str(self._hide_creator_watermark()),
            card_background_stamp(),
            self._font_cache_signature(),
        ]
        if text is not None:
            parts.append(hashlib.sha1(text.encode("utf-8")).hexdigest()[:10])
        digest = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:10]
        return self._cache_dir() / "usage" / f"usage_{key}_{digest}.png"

    async def _usage_image(
        self, key: str, text: str | None = None
    ) -> Path | None:
        if self._render_mode() == "text" or key not in USAGE:
            return None
        content = text if text is not None else USAGE[key]
        self._sync_render_config()
        try:
            cache = self._usage_cache_path(key, text)
        except Exception:
            logger.exception("STALZONE usage cache path failed")
            return None
        try:
            if cache.is_file() and cache.stat().st_size > 1024:
                return cache
        except OSError:
            pass
        if self._usage_lock is None:
            self._usage_lock = asyncio.Lock()
        async with self._usage_lock:
            try:
                if cache.is_file() and cache.stat().st_size > 1024:
                    return cache
            except OSError:
                pass
            title, code, accent = USAGE_META.get(
                key, ("指令说明", "COMMAND", "#FFB454")
            )
            try:
                cache.parent.mkdir(parents=True, exist_ok=True)
                result = await asyncio.to_thread(
                    render_usage_card,
                    content,
                    title=title,
                    code=code,
                    accent=accent,
                    font_path=str(self._cfg("font_path", "") or "").strip()
                    or None,
                    output=cache,
                )
            except Exception:
                logger.exception("STALZONE usage card render failed")
                return None
            if result:
                try:
                    for old in cache.parent.glob(f"usage_{key}_*.png"):
                        if old != cache:
                            old.unlink(missing_ok=True)
                except OSError:
                    pass
            return result

    async def _usage_reply(
        self, event: Any, key: str, text: str | None = None
    ) -> Any:
        """Return the command-guide image, falling back to the text block."""
        image = await self._usage_image(key, text)
        if image is not None:
            try:
                if AstrImage is not None and callable(
                    getattr(event, "chain_result", None)
                ):
                    encoded = await asyncio.to_thread(self._image_base64, image)
                    return event.chain_result([AstrImage.fromBase64(encoded)])
                if callable(getattr(event, "image_result", None)):
                    return event.image_result(str(image))
            except Exception:
                logger.exception("STALZONE usage image send failed; using text")
        return event.plain_result(text or USAGE[key])

    def _llm_enabled(self) -> bool:
        value = self._cfg("llm_tools_enabled", True)
        if value is None:
            return False
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)

    @staticmethod
    def _llm_int(value: Any, default: int = 0) -> int:
        try:
            return int(float(str(value).strip()))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _llm_date_token(value: Any) -> str:
        text = str(value or "").strip()
        match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
        if match:
            return f"{match.group(1)}.{int(match.group(2))}.{int(match.group(3))}"
        return text

    async def _llm_deliver(
        self,
        event: Any,
        result: Any,
        default_sub: str,
    ):
        """Render a handler result as the same image card used by /sz."""
        icon_url = None
        auction_view = None
        candidate_view = None
        emission_view = None
        item_meta = None
        profile_view = None
        notice_view = None
        diag_view = None
        pass_view = None
        arsenal_view = None
        faction = None
        sub = default_sub
        if isinstance(result, PluginReply):
            text = result.text
            sub = result.sub or default_sub
            icon_url = result.icon_url
            auction_view = result.auction_view
            candidate_view = result.candidate_view
            emission_view = result.emission_view
            item_meta = result.item_meta
            profile_view = result.profile_view
            notice_view = result.notice_view
            diag_view = result.diag_view
            pass_view = result.pass_view
            arsenal_view = result.arsenal_view
            faction = result.faction
        else:
            text = "" if result is None else str(result)
        if not text:
            return
        if sub in USAGE and text == USAGE[sub]:
            async for output in self._usage_reply(event, sub):
                yield output
            return
        image = await self._render_image(
            text,
            sub,
            icon_url,
            auction_view,
            candidate_view,
            emission_view,
            item_meta,
            profile_view,
            faction,
            notice_view,
            diag_view,
            pass_view,
            arsenal_view,
        )
        if image is not None:
            try:
                if AstrImage is not None and callable(
                    getattr(event, "chain_result", None)
                ):
                    encoded = await asyncio.to_thread(self._image_base64, image)
                    yield event.chain_result([AstrImage.fromBase64(encoded)])
                    return
                if callable(getattr(event, "image_result", None)):
                    yield event.image_result(str(image))
                    return
            except Exception:
                logger.exception(
                    "STALZONE LLM tool image send failed; using text"
                )
        yield event.plain_result(text)

    async def _llm_execute(
        self,
        event: Any,
        sub: str,
        coro: Any,
        query: str = "",
    ):
        """Run one query coroutine with the shared error and image path."""
        if not self._llm_enabled():
            closer = getattr(coro, "close", None)
            if callable(closer):
                closer()
            yield event.plain_result(
                "AI 查询工具已关闭（可在 STALZONE 配置中开启）。"
            )
            return
        self._query_begin()
        try:
            async with self._api_gate():
                result = await coro
        except StalzoneAPIError as exc:
            logger.warning(
                "STALZONE LLM query failed (%s): %s",
                exc.__class__.__name__,
                exc,
            )
            notice_view = {
                "error": True,
                "kind_label": "查询服务",
                "query": query or "AI 查询",
                "region": self._region().upper(),
                "now": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
                "note": exc.user_message,
                "headline": "这次查询没有完成",
                "hint": "请稍后重新查询；连续失败请等待约 30 秒。",
                "accent": "#FFB454",
                "footer": "STALZONE · 服务提示",
            }
            result = PluginReply(
                exc.user_message, notice_view=notice_view, sub="notice"
            )
        except Exception:
            logger.exception("STALZONE LLM tool query failed")
            result = "查询失败，请稍后再试。"
        finally:
            self._query_end()
        async for output in self._llm_deliver(event, result, sub):
            yield output

    @_llm_tool_decorator(name="stalzone_auction")
    async def llm_auction(
        self,
        event: AstrMessageEvent,
        item: str,
        quality: str = "",
        affix: str = "",
        date: str = "",
        quantity: int = 0,
        region: str = "",
    ):
        """查询 STALZONE 拍卖行的在售、最近成交和历史成交，并直接发送图片。

        当用户询问某物品的市场价、行情、在售数量、成交价或历史价格时调用。

        Args:
            item(string): 必填，物品的中文名、英文名或物品 ID
            quality(string): 可选，品质：白/绿/蓝/粉/红/金
            affix(string): 可选，仅武器模块的词条，如 猎人/抑制器
            date(string): 可选，日期，如 6.11 或 2026.10.28
            quantity(number): 可选，堆叠数量 1-200，必须同时有品质和日期
            region(string): 可选，区服 ru/eu/na/sea/nea，默认使用配置区服
        """
        pieces = [str(item or "").strip()]
        if str(quality or "").strip():
            pieces.append(str(quality).strip())
        if str(affix or "").strip():
            pieces.append(str(affix).strip())
        date_token = self._llm_date_token(date)
        if date_token:
            pieces.append(date_token)
        count = self._llm_int(quantity)
        if count > 0:
            pieces.append(str(count))
        region_token = _clean_region_argument(region)
        if region_token in VALID_REGIONS:
            pieces.append(region_token)
        query = " ".join(piece for piece in pieces if piece)
        async for output in self._llm_execute(
            event,
            "auction",
            self._handle_auction(query, event=event),
            query=query,
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_auction_history")
    async def llm_auction_history(
        self,
        event: AstrMessageEvent,
        item: str,
        page: int = 0,
        quality: str = "",
        region: str = "",
    ):
        """浏览 STALZONE 拍卖成交历史并直接发送图片。

        当用户明确要翻看历史成交、旧成交记录或“第几页”时调用。不传页码时只查
        官方最近 200 条；传 1/2/3 等页码时读取 SC CORE 第三方存档对应页。

        Args:
            item(string): 必填，物品的中文名、英文名或物品 ID
            page(number): 可选，0（默认）表示官方最近 200 条；1/2/3 表示第三方页码
            quality(string): 可选，品质：白/绿/蓝/粉/红/金
            region(string): 可选，区服 ru/eu/na/sea/nea，默认使用配置区服
        """
        name = str(item or "").strip()
        page_value = max(0, self._llm_int(page, 0))
        quality_text = str(quality or "").strip()
        pieces = [name]
        if page_value > 0:
            pieces.append(str(page_value))
        if quality_text:
            pieces.append(quality_text)
        region_token = _clean_region_argument(region)
        if region_token in VALID_REGIONS:
            pieces.append(region_token)
        query = " ".join(piece for piece in pieces if piece)
        async for output in self._llm_execute(
            event,
            "auction",
            self._handle_auction_history(query, event=event),
            query=query,
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_item")
    async def llm_item(self, event: AstrMessageEvent, item: str):
        """查询 STALZONE 物品图鉴，并直接发送物品详情图片。

        当用户询问物品属性、描述、类别、ID 或物品图标时调用。

        Args:
            item(string): 必填，物品的中文名、英文名或物品 ID
        """
        query = str(item or "").strip()
        async for output in self._llm_execute(
            event,
            "item",
            self._handle_item(query, event=event),
            query=query,
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_player")
    async def llm_player(
        self,
        event: AstrMessageEvent,
        player: str,
        region: str = "",
    ):
        """查询 STALZONE 玩家公开资料，并直接发送战术档案图片。

        当用户询问角色资料、战队、PvP 估算分或战斗统计时调用。

        Args:
            player(string): 必填，角色名或 UUID
            region(string): 可选，区服 ru/eu/na/sea/nea，默认使用配置区服
        """
        query = str(player or "").strip()
        region_token = str(region or "").strip().lower()
        if region_token:
            query = f"{query} {region_token}"
        async for output in self._llm_execute(
            event,
            "player",
            self._handle_profile(query),
            query=query,
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_emission")
    async def llm_emission(
        self,
        event: AstrMessageEvent,
        region: str = "",
    ):
        """查询 STALZONE 辐射风暴状态，并直接发送风暴计时图片。

        当用户询问上次风暴、下次风暴、风暴时间或当前风暴状态时调用。

        Args:
            region(string): 可选，区服 ru/eu/na/sea/nea，默认使用配置区服
        """
        token = _clean_region_argument(region)
        if token and token not in VALID_REGIONS:
            # A model may hallucinate a non-region value (for example pass the
            # Chinese word for "storm"); prefer the configured default region
            # over replying with the command usage card.
            logger.info("STALZONE LLM emission ignored region %r", token)
            token = ""
        async for output in self._llm_execute(
            event,
            "emission",
            self._handle_emission(token),
            query=token or "风暴",
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_balance")
    async def llm_balance(self, event: AstrMessageEvent, item: str):
        """查询 STALZONE 官方平衡调整历史，并直接发送调整记录图片。

        当用户询问武器、神器或装备的数值改动、加强削弱或补丁记录时调用。

        Args:
            item(string): 必填，武器、神器、配件或装备名称/ID
        """
        query = str(item or "").strip()
        async for output in self._llm_execute(
            event,
            "balance",
            self._handle_balance(query, event=event),
            query=query,
        ):
            yield output

    @_llm_tool_decorator(name="stalzone_pass")
    async def llm_pass(
        self,
        event: AstrMessageEvent,
        level: int,
        daily_exp: int,
        days: int,
        overload: int = 0,
        weekly_days: int = 7,
    ):
        """计算 STALZONE 通行证等级与经验，并直接发送预测图片。

        当用户询问通行证能否满级、还剩多少经验或需要多少天时调用。

        Args:
            level(number): 必填，当前通行证等级
            daily_exp(number): 必填，每日任务数（不含超载）
            days(number): 必填，剩余活动天数
            overload(number): 可选，赛季超载总数（个），默认 0
            weekly_days(number): 可选，每周可完成任务天数，默认 7
        """
        level_value = self._llm_int(level)
        daily_value = max(0, self._llm_int(daily_exp))
        days_value = max(1, self._llm_int(days, 1))
        overload_value = max(0, self._llm_int(overload))
        weekly_value = self._llm_int(weekly_days, 7)
        if weekly_value <= 0:
            weekly_value = 7
        if overload_value > 0 and weekly_value == 7:
            argument = (
                f"{level_value} {daily_value}+{overload_value} {days_value}"
            )
        elif overload_value > 0:
            argument = (
                f"{level_value} {daily_value} {overload_value} "
                f"{days_value} {weekly_value}"
            )
        elif weekly_value == 7:
            argument = f"{level_value} {daily_value} {days_value}"
        else:
            argument = (
                f"{level_value} {daily_value} {days_value} {weekly_value}"
            )
        async for output in self._llm_execute(
            event,
            "pass",
            self._handle_pass(argument),
            query="通行证计算",
        ):
            yield output

    def _prune_icon_cache(self) -> None:
        now = time.time()
        if now - self._icons_pruned_at < 86400:
            return
        self._icons_pruned_at = now
        cache_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone" / "icons"
        cutoff = now - 30 * 86400
        try:
            for old in cache_dir.glob("*.png"):
                try:
                    if old.stat().st_mtime < cutoff:
                        old.unlink(missing_ok=True)
                except OSError:
                    continue
        except OSError:
            pass

    def _local_icon_paths(self, item_id: str) -> tuple[Path, Path]:
        # Runtime icons downloaded by /sz 检查 live in the data directory and
        # must win over the older bundled copy; otherwise an official icon
        # update would appear to be rolled back by the plugin package.
        return (
            self._cache_dir() / "item_icons" / f"{item_id}.png",
            Path(__file__).with_name("item_icons") / f"{item_id}.png",
        )

    async def _fetch_icon(self, url: str | None) -> Path | None:
        if not url:
            return None
        await asyncio.to_thread(self._prune_icon_cache)
        item_id = url.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        for local in self._local_icon_paths(item_id):
            if local.is_file() and _is_image_file(local):
                return local
        cache_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone" / "icons"
        cached = cache_dir / f"{item_id}.png"
        if cached.is_file():
            if _is_image_file(cached):
                return cached
            try:
                cached.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0), follow_redirects=True) as client:
                response = await client.get(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; astrbot-plugin-stalzone/1.0.10)"},
                )
                if (
                    response.status_code != 200
                    or not response.content
                    or not _looks_like_image(response.content)
                ):
                    return None
                cache_dir.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(cached.write_bytes, response.content)
                return cached
        except Exception:
            return None

    async def _attach_candidate_icons(self, view: dict[str, Any]) -> None:
        """Resolve bundled/cached icons first, then batch-download the rest."""
        await asyncio.to_thread(self._prune_icon_cache)
        entries = [x for x in (view.get("entries") or []) if isinstance(x, dict)]
        cache_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone" / "icons"
        pending: list[tuple[dict[str, Any], str, str]] = []

        for entry in entries:
            url = str(entry.get("icon_url") or "").strip()
            if not url:
                continue
            item_id = url.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            cached = cache_dir / f"{item_id}.png"
            local_icon = next(
                (
                    local
                    for local in self._local_icon_paths(item_id)
                    if local.is_file() and _is_image_file(local)
                ),
                None,
            )
            if local_icon is not None:
                entry["icon_path"] = str(local_icon)
            elif cached.is_file() and _is_image_file(cached):
                entry["icon_path"] = str(cached)
            else:
                try:
                    cached.unlink(missing_ok=True)
                except OSError:
                    pass
                pending.append((entry, url, item_id))

        if not pending:
            return
        semaphore = asyncio.Semaphore(16)

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(5.0),
                follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (compatible; astrbot-plugin-stalzone/1.0.10)"},
            ) as client:
                async def fetch(entry: dict[str, Any], url: str, item_id: str) -> None:
                    async with semaphore:
                        try:
                            response = await client.get(url)
                            if (
                                response.status_code != 200
                                or not response.content
                                or not _looks_like_image(response.content)
                            ):
                                return
                            cache_dir.mkdir(parents=True, exist_ok=True)
                            path = cache_dir / f"{item_id}.png"
                            await asyncio.to_thread(path.write_bytes, response.content)
                            entry["icon_path"] = str(path)
                        except Exception:
                            return

                await asyncio.wait_for(
                    asyncio.gather(
                        *(fetch(entry, url, item_id) for entry, url, item_id in pending)
                    ),
                    timeout=10.0,
                )
        except (asyncio.TimeoutError, httpx.HTTPError):
            # Whatever finished stays attached; the rest render as placeholders.
            pass

    async def _render_image(
        self,
        text: str,
        sub: str,
        icon_url: str | None = None,
        auction_view: dict[str, Any] | None = None,
        candidate_view: dict[str, Any] | None = None,
        emission_view: dict[str, Any] | None = None,
        item_meta: dict[str, Any] | None = None,
        profile_view: dict[str, Any] | None = None,
        faction: str | None = None,
        notice_view: dict[str, Any] | None = None,
        diag_view: dict[str, Any] | None = None,
        pass_view: dict[str, Any] | None = None,
        arsenal_view: dict[str, Any] | None = None,
        appraisal_view: dict[str, Any] | None = None,
        watch_list_view: dict[str, Any] | None = None,
        watch_created_view: dict[str, Any] | None = None,
        watch_action_view: dict[str, Any] | None = None,
        roadmap_view: dict[str, Any] | None = None,
        effect_view: dict[str, Any] | None = None,
    ) -> Path | None:
        if sub == "icon":
            return await self._fetch_icon(icon_url)
        if self._render_mode() == "text" or sub not in IMAGE_COMMANDS:
            return None
        self._sync_render_config()
        try:
            icon_path = await self._fetch_icon(icon_url)
            if icon_path is None and faction:
                icon_path = faction_icon_path(faction)
            font_path = str(self._cfg("font_path", "") or "").strip() or None
            if sub == "effect" and effect_view:
                path = await asyncio.to_thread(
                    render_effect_card,
                    effect_view,
                    font_path=font_path,
                )
            elif sub == "roadmap" and roadmap_view:
                path = await asyncio.to_thread(
                    render_roadmap_card,
                    roadmap_view,
                    font_path=font_path,
                )
            elif sub == "arsenal" and arsenal_view:
                path = await asyncio.to_thread(
                    render_arsenal_card,
                    arsenal_view,
                    font_path=font_path,
                )
            elif sub == "appraisal" and appraisal_view:
                path = await asyncio.to_thread(
                    render_appraisal_card,
                    appraisal_view,
                    font_path=font_path,
                    icon_path=icon_path,
                )
            elif sub == "watch_list" and watch_list_view:
                path = await asyncio.to_thread(
                    render_watch_list_card,
                    watch_list_view,
                    font_path=font_path,
                )
            elif sub in {"watch", "watch_cancel"} and watch_action_view:
                path = await asyncio.to_thread(
                    render_watch_action_card,
                    watch_action_view,
                    font_path=font_path,
                    icon_path=icon_path,
                )
            elif sub == "watch" and watch_created_view:
                path = await asyncio.to_thread(
                    render_watch_created_card,
                    watch_created_view,
                    font_path=font_path,
                    icon_path=icon_path,
                )
            elif sub == "auction" and auction_view:
                path = await asyncio.to_thread(
                    render_auction_card,
                    auction_view,
                    font_path=font_path,
                    icon_path=icon_path,
                )
            elif sub == "candidates" and candidate_view:
                await self._attach_candidate_icons(candidate_view)
                path = await asyncio.to_thread(
                    render_candidate_card,
                    candidate_view,
                    font_path=font_path,
                )
            elif sub == "emission" and emission_view:
                path = await asyncio.to_thread(
                    render_emission_card,
                    emission_view,
                    font_path=font_path,
                )
            elif sub == "player" and profile_view:
                path = await asyncio.to_thread(
                    render_profile_card,
                    profile_view,
                    font_path=font_path,
                )
            elif sub == "notice" and notice_view:
                path = await asyncio.to_thread(
                    render_notice_card,
                    notice_view,
                    font_path=font_path,
                )
            elif sub == "diag" and diag_view:
                path = await asyncio.to_thread(
                    render_diag_card,
                    diag_view,
                    font_path=font_path,
                )
            elif sub == "pass" and pass_view:
                path = await asyncio.to_thread(
                    render_pass_card,
                    pass_view,
                    font_path=font_path,
                )
            else:
                path = await asyncio.to_thread(
                    render_text_card,
                    text,
                    font_path=font_path,
                    icon_path=icon_path,
                    item_meta=item_meta,
                )
        except Exception:
            logger.exception("STALZONE image render failed")
            return None
        if path is None and self._render_mode() == "image":
            logger.warning(
                "STALZONE image mode requested but Pillow/CJK font is unavailable; "
                "falling back to text"
            )
        return path

    @staticmethod
    def _image_base64(path: Path) -> str:
        return base64.b64encode(path.read_bytes()).decode("ascii")

    @staticmethod
    def _decorate(item: dict[str, Any]) -> dict[str, Any]:
        value = dict(item)
        value["cat_label"] = category_label(value.get("cat"))
        value["display"] = display_name(value)
        return value

    @staticmethod
    def _display_query(value: str) -> str:
        """Keep the user's casing unless the whole query was typed in caps."""
        text = str(value or "").strip() or "未知"
        if text.isupper():
            return text.lower()
        return text

    def _not_found(
        self,
        kind: str,
        query: str,
        *,
        region: str | None = None,
        note: str = "",
    ) -> PluginReply:
        """Build a query-specific empty result card instead of a generic error."""
        specs = {            "player": (
                "玩家",
                "请检查角色名拼写与区服；也可以提供 UUID。",
            ),
            "item": (
                "物品",
                "请检查物品名或 ID；可先用更短的关键词查看候选。",
            ),
            "auction": (
                "拍卖",
                "请检查物品名或 ID；也可以尝试其他区服。",
            ),
            "clan": (
                "战队",
                "战队名称错误或战队资料未公开；请检查战队名/标签，或稍后重试。",
            ),
            "balance": (
                "平衡调整",
                "该物品不存在，或没有可检索的官方平衡调整记录。",
            ),
        }
        label, default_note = specs.get(kind, ("数据", "请检查查询内容后重试。"))
        clean = self._display_query(query)
        region_label = str(region or self._region()).upper()
        now = datetime.now(CST).strftime("%Y-%m-%d %H:%M")
        detail = note.strip() or default_note
        headline = f"未查到关于「{clean}」的{label}信息"
        text = (
            f"{headline}\n"
            f"区服：{region_label}｜查询时间：{now} UTC+8\n"
            f"{detail}"
        )
        view = {
            "title": "STALZONE · 查询结果",
            "kind_label": label,
            "query": clean,
            "region": region_label,
            "now": now,
            "note": detail,
            "accent": "#FFB454",
        }
        return PluginReply(text, notice_view=view, sub="notice")

    def _resolve_item(self, query: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        if not self.item_index.ready:
            return None, []
        return self.item_index.resolve(query)

    # ------------------------------------------------------------- candidates
    CHOICE_TTL_SECONDS = 600
    MAX_PENDING_CHOICES = 200
    WATCH_LIST_ROWS_PER_PAGE = 8
    # Poll slowly even outside the usual 2–4h window; game updates have
    # shifted the storm cadence before, and a missed window meant no alert.
    AUTO_SLOW_PROBE_SECONDS = 180

    @staticmethod
    def _choice_scope(event: Any) -> str:
        """Return a group/session key so any member can answer ``sz 候选 1``."""
        for attr in ("unified_msg_origin", "session_id", "group_id", "chat_id"):
            value = getattr(event, attr, None)
            if value not in (None, ""):
                return str(value)
        for method_name in ("get_group_id", "get_session_id", "get_chat_id"):
            method = getattr(event, method_name, None)
            if callable(method):
                try:
                    value = method()
                except Exception:
                    continue
                if value not in (None, ""):
                    return str(value)
        return "default"

    def _remember_choice(
        self,
        event: Any,
        kind: str,
        query: str,
        candidates: list[dict[str, Any]],
        *,
        quality: int | None = None,
        before: Any = None,
        count: int | None = None,
        region: str | None = None,
        affix: str | None = None,
        level: int | None = None,
        watch_mode: str | None = None,
        watch_threshold: int | None = None,
        watch_relative_pct: int | None = None,
        watch_cap: int | None = None,
        value: str | None = None,
    ) -> None:
        if event is None or len(candidates) <= 1:
            return
        now = time.monotonic()
        for key, pending in list(self._pending_choices.items()):
            if now - pending.created > self.CHOICE_TTL_SECONDS:
                self._pending_choices.pop(key, None)
        scope = self._choice_scope(event)
        if scope not in self._pending_choices and len(self._pending_choices) >= self.MAX_PENDING_CHOICES:
            oldest = min(
                self._pending_choices.items(),
                key=lambda pair: pair[1].created,
                default=(None, None),
            )[0]
            if oldest is not None:
                self._pending_choices.pop(oldest, None)
        self._pending_choices[scope] = PendingChoice(
            kind=kind,
            query=query,
            candidates=[dict(candidate) for candidate in candidates],
            created=now,
            quality=quality,
            before=before,
            count=count,
            region=region,
            affix=affix,
            level=level,
            watch_mode=watch_mode,
            watch_threshold=watch_threshold,
            watch_relative_pct=watch_relative_pct,
            watch_cap=watch_cap,
            value=value,
        )

    @staticmethod
    def _with_render_sub(result: str | PluginReply, sub: str) -> str | PluginReply:
        if isinstance(result, PluginReply):
            result.sub = sub
        return result

    # --------------------------------------------------------- price watching
    def _watch_target(self, event: Any) -> tuple[dict[str, Any] | None, str]:
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        if not session:
            return None, "无法识别当前会话，关注失败。"
        platform = self._platform_from_target(session)
        if not self._is_auto_supported_platform(platform):
            return (
                None,
                "当前平台不支持主动推送价格提醒；请使用 OneBot 群聊或私聊。",
            )
        user_id = self._event_sender_id(event)
        if not user_id:
            return None, "无法识别当前用户，关注失败。"
        return {
            "session": session,
            "platform": platform,
            "user_id": user_id,
            "user_name": self._event_sender_name(event) or user_id,
            "private": self._event_is_private(event),
        }, ""

    def _watch_name(self, item_id: str) -> str:
        item = self.item_index.get(item_id)
        if not item:
            return item_id
        return str(item.get("zh") or item.get("en") or item_id)

    def _watch_target_text(self, sub: dict[str, Any]) -> str:
        if sub.get("mode") == "relative":
            target = f"低于中位 {int(sub.get('relative_pct') or 0)}%"
            median = sub.get("last_median")
            if median:
                resolved = int(median) * (100 - int(sub.get("relative_pct") or 0)) / 100
                if sub.get("cap"):
                    resolved = min(resolved, int(sub["cap"]))
                target += f"（≈{int(resolved):,}）"
            if sub.get("cap"):
                target += f"｜上限 {int(sub['cap']):,}"
        else:
            target = f"≤ {int(sub.get('threshold') or 0):,}"
        return target

    def _watch_target_short(self, sub: dict[str, Any]) -> str:
        if sub.get("mode") != "relative":
            return f"≤ {int(sub.get('threshold') or 0):,}"
        pct = int(sub.get("relative_pct") or 0)
        target = f"-{pct}%"
        median = sub.get("last_median")
        if median:
            resolved = int(median) * (100 - pct) / 100
            if sub.get("cap"):
                resolved = min(resolved, int(sub["cap"]))
            target += f" ≈{int(resolved):,}"
        return target

    @staticmethod
    def _watch_matched_label(match: dict[str, Any]) -> str:
        quality = match.get("quality")
        quality_text = watch_quality_short(
            int(quality) if quality is not None else None
        )
        return f"+{int(match.get('level') or 0)}｜{quality_text}"

    def _watch_target_label(self, sub: dict[str, Any]) -> str:
        quality = sub.get("quality")
        level = int(sub.get("level") or 0)
        parts = [self._watch_name(str(sub.get("item_id") or ""))]
        if quality is not None:
            parts.append(f"{quality_label(int(quality))}及以上")
        parts.append(f"+{level}及以上")
        parts.append(self._watch_target_text(sub))
        return "｜".join(parts)

    def _watch_remaining_label(self, sub: dict[str, Any]) -> str:
        expires = parse_time(sub.get("expires_at"))
        if expires is None:
            return "到期时间未知"
        seconds = (expires - datetime.now(timezone.utc)).total_seconds()
        if seconds <= 0:
            return "已到期"
        if seconds >= 86400:
            return f"剩 {max(1, int(seconds // 86400))} 天"
        if seconds >= 3600:
            return f"剩 {max(1, int(seconds // 3600))} 小时"
        return f"剩 {max(1, int(seconds // 60))} 分钟"

    def _watch_rows(self, event: Any) -> list[dict[str, Any]]:
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        user_id = self._event_sender_id(event)
        subs = [
            (key, dict(value))
            for key, value in self._watch_subs().items()
            if isinstance(value, dict)
            and str(value.get("session") or "") == session
        ]
        subs.sort(key=lambda pair: str(pair[1].get("created_at") or ""))
        subs.sort(key=lambda pair: 0 if pair[1].get("user_id") == user_id else 1)
        rows: list[dict[str, Any]] = []
        for index, (key, sub) in enumerate(subs, 1):
            own = str(sub.get("user_id") or "") == user_id
            line = f"{index}. " + self._watch_target_label(sub)
            if not own:
                line = f"{index}. {sub.get('user_name') or sub.get('user_id')}｜" + self._watch_target_label(sub)
            line += f"｜{self._watch_remaining_label(sub)}"
            rows.append(
                {
                    "index": index,
                    "key": key,
                    "own": own,
                    "line": line,
                    "sub": sub,
                }
            )
        return rows

    def _watch_list_view(self, event: Any, page: int = 1) -> dict[str, Any]:
        rows = self._watch_rows(event)
        own = [row for row in rows if row["own"]]
        others = [row for row in rows if not row["own"]]
        users_map: dict[str, dict[str, Any]] = {}
        for row in rows:
            sub = row["sub"]
            user_id = str(sub.get("user_id") or "")
            entry = users_map.setdefault(
                user_id,
                {
                    "user_id": user_id,
                    "user_name": str(sub.get("user_name") or user_id),
                    "own": bool(row["own"]),
                    "items": [],
                },
            )
            quality = sub.get("quality")
            level = int(sub.get("level") or 0)
            item_id = str(sub.get("item_id") or "")
            item_name = self._watch_name(item_id)
            entry["items"].append(
                {
                    "index": row["index"],
                    "item_id": item_id,
                    "item_name": item_name,
                    "item_label": f"{item_name} +{level}及以上",
                    "quality": quality,
                    "quality_short": watch_quality_min_label(
                        int(quality) if quality is not None else None
                    ),
                    "quality_color": watch_quality_color(
                        int(quality) if quality is not None else None
                    ),
                    "level": level,
                    "target": self._watch_target_text(sub),
                    "target_short": self._watch_target_short(sub),
                    "remaining": self._watch_remaining_label(sub),
                    "mode": str(sub.get("mode") or "absolute"),
                }
            )
        all_users = list(users_map.values())
        subs = list(self._watch_subs().values())
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        regions = sorted(
            {
                str(sub.get("region") or self._region()).upper()
                for sub in subs
                if str(sub.get("session") or "") == session
            }
        )
        all_rows = [
            (user, item)
            for user in all_users
            for item in (user.get("items") or [])
        ]
        total_users = len(all_users)
        total_items = len(all_rows)
        pages = max(
            1,
            (total_items + self.WATCH_LIST_ROWS_PER_PAGE - 1)
            // self.WATCH_LIST_ROWS_PER_PAGE,
        )
        try:
            page = max(1, int(page or 1))
        except (TypeError, ValueError):
            page = 1
        start = (page - 1) * self.WATCH_LIST_ROWS_PER_PAGE
        page_rows = all_rows[start : start + self.WATCH_LIST_ROWS_PER_PAGE]
        seen_users = {user.get("user_id") for user, _item in all_rows[:start]}
        page_users_map: dict[str, dict[str, Any]] = {}
        for user, item in page_rows:
            user_id = str(user.get("user_id") or "")
            entry = page_users_map.setdefault(
                user_id,
                {
                    "user_id": user_id,
                    "user_name": user.get("user_name"),
                    "own": bool(user.get("own")),
                    "continued": user_id in seen_users,
                    "total_items": len(user.get("items") or []),
                    "items": [],
                },
            )
            entry["items"].append(item)
        users = list(page_users_map.values())
        session_items = len(
            {
                (str(sub.get("region") or ""), str(sub.get("item_id") or ""))
                for sub in subs
                if str(sub.get("session") or "") == session
            }
        )
        global_items = len(
            {
                (str(sub.get("region") or ""), str(sub.get("item_id") or ""))
                for sub in subs
            }
        )
        interval = self._watch_interval()
        try:
            session_limit = max(
                1, int(self._cfg("price_watch_session_items", 8) or 8)
            )
        except (TypeError, ValueError):
            session_limit = 5
        try:
            # The scheduler hard-caps a tick at 10 items; don't advertise a
            # faster refresh than it can actually deliver.
            batch = max(1, min(10, int(self._cfg("price_watch_batch", 8) or 8)))
        except (TypeError, ValueError):
            batch = 5
        refresh_minutes = max(1, -(-global_items // batch)) * max(1, interval // 60)
        return {
            "region": "/".join(regions) if regions else self._region().upper(),
            "regions": regions,
            "own": own,
            "others": others,
            "users": users,
            "page": page,
            "pages": pages,
            "total_users": total_users,
            "total_items": total_items,
            "session_items": session_items,
            "session_limit": session_limit,
            "global_items": global_items,
            "refresh_minutes": refresh_minutes,
        }

    async def _handle_watch_list(
        self, event: Any, page: Any = 1
    ) -> PluginReply | str:
        raw_page = str(page or "").strip()
        if raw_page and not raw_page.isdigit():
            return "页码必须是正整数；用法：/sz 关注列表 [页码]"
        try:
            page_number = int(raw_page) if raw_page else 1
        except (TypeError, ValueError):
            page_number = 1
        if page_number < 1:
            return "页码从 1 开始；用法：/sz 关注列表 [页码]"
        if page_number > 10000:
            return "页码过大，请使用更小的页码。"
        # Covers the case where credentials were added after plugin startup
        # while subscriptions already existed on disk.
        if self._watch_subs():
            self._start_price_watch()
        view = self._watch_list_view(event, page_number)
        if page_number > int(view.get("pages") or 1):
            return (
                f"关注列表只有 {int(view.get('pages') or 1)} 页；"
                "请使用 /sz 关注列表 查看第一页。"
            )
        return PluginReply(
            format_watch_list(view),
            watch_list_view=view,
            sub="watch_list",
        )

    async def _handle_watch_clear(self, event: Any, argument: str = "") -> str:
        session = str(getattr(event, "unified_msg_origin", "") or "").strip()
        user_id = self._event_sender_id(event)
        clear_all = (
            str(argument or "").strip().lower() in {"全部", "all"}
            and self._event_is_admin(event)
        )
        removed = 0
        removed_regions: set[str] = set()
        for key, sub in list(self._watch_subs().items()):
            if str(sub.get("session") or "") != session:
                continue
            if clear_all or str(sub.get("user_id") or "") == user_id:
                self._watch_subs().pop(key, None)
                removed_regions.add(
                    str(sub.get("region") or self._region()).upper()
                )
                removed += 1
        if not removed:
            return "本会话没有可清空的关注。"
        self._save_watch_state()
        text = f"已清空 {removed} 条价格关注。"
        action_view = {
            "title": "已清空关注",
            "badge": "已清空",
            "accent": "#FFB454",
            "region": (
                "/".join(sorted(removed_regions))
                if removed_regions
                else self._region().upper()
            ),
            "headline": f"{removed} 条关注已清空",
            "target": f"{removed} 条",
            "expiry": "—",
            "detail": "仅清除了你自己的关注。"
            if not clear_all
            else "已清除本群全部价格关注。",
        }
        return PluginReply(
            text,
            watch_action_view=action_view,
            sub="watch",
        )

    async def _handle_watch_cancel(self, event: Any, argument: str) -> str:
        value = str(argument or "").strip()
        if not value:
            return USAGE["watch_cancel"]
        rows = self._watch_rows(event)
        if not rows:
            return "本会话还没有价格关注。"
        target = None
        if value.isdigit():
            index = int(value)
            target = next((row for row in rows if row["index"] == index), None)
        else:
            needle = value.lower()
            for row in rows:
                sub = row["sub"]
                if row["own"] and (
                    str(sub.get("item_id") or "").lower() == needle
                    or self._watch_name(str(sub.get("item_id") or "")).lower() == needle
                ):
                    target = row
                    break
        if target is None:
            return "没有找到对应的关注序号或神器；发送 /sz 关注列表 查看。"
        if not target["own"] and not self._event_is_admin(event):
            return "只能取消自己的关注；管理员/群主/群管可以取消本群其他关注。"
        sub = target["sub"]
        item_id = str(sub.get("item_id") or "")
        self._watch_subs().pop(str(target["key"]), None)
        self._save_watch_state()
        text = f"已取消关注 #{target['index']}：{self._watch_target_label(sub)}"
        item = self.item_index.get(item_id) or {}
        action_view = {
            "title": "已取消关注",
            "badge": "已取消",
            "accent": "#FF7A5C",
            "region": str(sub.get("region") or self._region()).upper(),
            "item_label": f"{self._watch_name(item_id)} +{int(sub.get('level') or 0)}及以上",
            "quality_color": watch_quality_color(
                int(sub["quality"]) if sub.get("quality") is not None else None
            ),
            "target": self._watch_target_text(sub),
            "expiry": self._watch_remaining_label(sub),
            "detail": "该条价格关注已移除。",
        }
        return PluginReply(
            text,
            icon_url=item.get("icon"),
            watch_action_view=action_view,
            sub="watch_cancel",
            item_meta=self._decorate(item) if item else None,
        )

    async def _handle_watch_renew(self, event: Any, argument: str) -> str:
        value = str(argument or "").strip()
        rows = self._watch_rows(event)
        target = None
        if value.isdigit():
            target = next((row for row in rows if row["index"] == int(value)), None)
        if target is None:
            return "用法：/sz 关注 续期 <序号>（先用 /sz 关注列表 查看序号）"
        if not target["own"] and not self._event_is_admin(event):
            return "只能续期自己的关注；管理员/群主/群管可以续期本群其他关注。"
        key = str(target["key"])
        sub = self._watch_subs().get(key)
        if not isinstance(sub, dict):
            return "该关注已不存在，请刷新关注列表。"
        ttl = self._watch_ttl_days()
        base = datetime.now(timezone.utc)
        current = parse_time(sub.get("expires_at"))
        if current is not None and current > base:
            base = current
        sub["expires_at"] = min(
            base + timedelta(days=ttl),
            datetime.now(timezone.utc) + timedelta(days=WATCH_MAX_TTL_DAYS),
        ).isoformat()
        self._save_watch_state()
        text = f"已续期 #{target['index']}：{self._watch_target_label(sub)}｜{self._watch_remaining_label(sub)}"
        item_id = str(sub.get("item_id") or "")
        item = self.item_index.get(item_id) or {}
        action_view = {
            "title": "已续期",
            "badge": "已续期",
            "accent": "#54D6A1",
            "region": str(sub.get("region") or self._region()).upper(),
            "item_label": f"{self._watch_name(item_id)} +{int(sub.get('level') or 0)}及以上",
            "quality_color": watch_quality_color(
                int(sub["quality"]) if sub.get("quality") is not None else None
            ),
            "target": self._watch_target_text(sub),
            "expiry": self._watch_remaining_label(sub),
            "detail": "关注任务已延长有效期。",
        }
        return PluginReply(
            text,
            icon_url=item.get("icon"),
            watch_action_view=action_view,
            sub="watch",
            item_meta=self._decorate(item) if item else None,
        )

    async def _handle_watch(self, event: Any, argument: str) -> str:
        text = str(argument or "").strip()
        if not text:
            return USAGE["watch"]
        lowered = text.lower()
        if lowered in {"列表", "list"} or lowered.startswith(("列表 ", "list ")):
            parts = text.split(None, 1)
            return await self._handle_watch_list(
                event, parts[1].strip() if len(parts) > 1 else 1
            )
        if lowered.startswith("清空"):
            return await self._handle_watch_clear(event, text[2:].strip())
        if lowered.startswith(("续期", "renew")):
            value = text[2:].strip() if lowered.startswith("续期") else text[5:].strip()
            return await self._handle_watch_renew(event, value)
        if not self._watch_enabled():
            return "价格关注已在配置中关闭。"
        if not (
            str(self._cfg("client_id", "") or "").strip()
            and str(self._cfg("client_secret", "") or "").strip()
        ):
            return "未配置 STALZONE API 凭证，无法创建价格关注。"
        target, error = self._watch_target(event)
        if target is None:
            return error
        if (
            not target["private"]
            and self._cfg_bool("price_watch_group_restrict", False)
            and not self._event_is_admin(event)
        ):
            return "本群价格关注仅管理员/群主/群管可设置。"
        try:
            query = parse_watch_query(text)
        except WatchQueryError as exc:
            return str(exc)

        item, matches = await asyncio.to_thread(self._resolve_item, query["item"])
        if item is None:
            if matches:
                candidates = [self._decorate(candidate) for candidate in matches]
                self._remember_choice(
                    event,
                    "watch",
                    query["item"],
                    candidates,
                    quality=query.get("quality"),
                    level=query.get("level"),
                    watch_mode=query.get("mode"),
                    watch_threshold=query.get("threshold"),
                    watch_relative_pct=query.get("relative_pct"),
                    watch_cap=query.get("cap"),
                )
                text = format_item_candidates(query["item"], candidates)
                if len(candidates) <= 1:
                    return text
                return PluginReply(
                    text,
                    candidate_view=build_item_candidate_view(query["item"], candidates),
                    sub="candidates",
                )
            return self._not_found(
                "item",
                query["item"],
                note="未找到该神器；价格关注目前只支持神器。",
            )
        if not str(item.get("cat") or "").startswith("artefact"):
            return f"{display_name(item)} 不是神器；价格关注目前只支持神器。"
        item_id = str(item["id"])
        level = int(query["level"])
        quality = query.get("quality")
        region = self._region()
        cap_error, key, existing = self._watch_cap_error(
            self._watch_subs(),
            target,
            item_id,
            int(quality) if quality is not None else None,
            level,
            region,
        )
        if cap_error:
            return cap_error
        auction_alerts = self._cfg_bool("price_watch_auction_alerts", True)
        now = datetime.now(timezone.utc)
        medians_by_level: dict[int, dict[int | None, int]] = {}
        async with self._make_client() as client:
            try:
                lots_payload = await client.get_auction_lots(item_id, limit=200)
            except (BadRequestError, NotFoundError):
                return "该神器暂不支持拍卖查询，无法创建价格关注。"
            except StalzoneAPIError as exc:
                logger.warning(
                    "STALZONE price-watch validation failed for %s: %s",
                    item_id,
                    exc,
                )
                return "暂时无法验证该神器的拍卖支持，请稍后再试。"
            rows = watch_lot_rows(lots_payload, item_id)
            if query["mode"] == "relative":
                try:
                    history = await client.get_auction_history(item_id, limit=200)
                except StalzoneAPIError:
                    history = {}
                cutoff = now - timedelta(days=3)
                needed_levels = {level}
                for row in rows:
                    if int(row.get("level") or 0) < level:
                        continue
                    if (
                        quality is not None
                        and int(row.get("quality") or 0) < int(quality)
                    ):
                        continue
                    needed_levels.add(int(row.get("level") or 0))
                for needed in needed_levels:
                    medians_by_level[needed] = history_medians(
                        history, needed, cutoff=cutoff, now=now
                    )
                base_medians = medians_by_level.get(level, {})
                median = (
                    base_medians.get(int(quality))
                    if quality is not None
                    else base_medians.get(None)
                ) or base_medians.get(None)
                if not median:
                    return "该神器/等级暂无近 3 天成交中位数，请改用绝对价。"
        probe = {
            "quality": quality,
            "level": level,
            "mode": query["mode"],
            "threshold": query.get("threshold"),
            "relative_pct": query.get("relative_pct"),
            "cap": query.get("cap"),
            "seen": {},
        }
        current_buyouts, current_auctions = self._watch_matches(
            probe,
            rows,
            medians_by_level,
            now,
        )
        if current_buyouts:
            best = current_buyouts[0]
            return (
                f"当前已有买断挂单 {int(best['price']):,} 卢布"
                f"（{self._watch_matched_label(best)}），"
                f"已达到/低于目标价 {int(best['target']):,}；{best['remaining']}。{chr(10)}"
                "无需创建关注；如果仍想等更低价格，请把目标价设在该挂单价以下。"
            )
        auction_note = ""
        if current_auctions:
            best = current_auctions[0]
            match_label = self._watch_matched_label(best)
            if auction_alerts:
                auction_note = (
                    f"{chr(10)}注意：当前竞拍价 {int(best['price']):,}"
                    f"（{match_label}）已达到目标价，"
                    "关注已创建，下一轮会发竞拍提醒（不会自动取消关注）。"
                )
            else:
                auction_note = (
                    f"{chr(10)}注意：当前竞拍价 {int(best['price']):,}"
                    f"（{match_label}）已达到目标价，"
                    "但竞拍提醒已在配置中关闭；当前只监控买断价。"
                )
        # Re-check caps and insert under a lock.  The API pre-check above
        # awaits, so two concurrent /sz 关注 commands could otherwise both
        # pass the cap check and exceed the per-user/session limits.
        async with self._watch_lock:
            subs = self._watch_subs()
            cap_error, key, existing = self._watch_cap_error(
                subs,
                target,
                item_id,
                int(quality) if quality is not None else None,
                level,
                region,
            )
            if cap_error:
                return cap_error
            ttl = self._watch_ttl_days()
            entry = {
                "session": target["session"],
                "user_id": target["user_id"],
                "user_name": target["user_name"],
                "private": target["private"],
                "platform": target["platform"],
                "region": region,
                "item_id": item_id,
                "quality": int(quality) if quality is not None else None,
                "level": level,
                "mode": query["mode"],
                "threshold": query.get("threshold"),
                "relative_pct": query.get("relative_pct"),
                "cap": query.get("cap"),
                "created_at": (
                    str(existing.get("created_at"))
                    if isinstance(existing, dict) and existing.get("created_at")
                    else now.isoformat()
                ),
                "expires_at": (now + timedelta(days=ttl)).isoformat(),
                "last_checked": "",
                "last_notified": "",
                "last_median": None,
                "seen": {},
            }
            subs[key] = entry
            self._save_watch_state()
        # If the plugin booted before credentials were entered in the WebUI,
        # no loop exists yet; the first successful watch starts it.
        self._start_price_watch()
        label = self._watch_target_label(entry)
        action = "已更新关注" if existing is not None else "已创建关注"
        expiry = parse_time(entry["expires_at"])
        expiry_text = (
            expiry.astimezone(CST).strftime("%m-%d %H:%M")
            if expiry is not None
            else "—"
        )
        text = (
            f"{action}：{label}{chr(10)}"
            f"有效期至 {expiry_text} UTC+8。{chr(10)}"
            f"{WATCH_API_DELAY_NOTE}{chr(10)}"
            + (
                "买断命中会提醒并自动取消；竞拍命中只提醒，不自动取消。"
                if auction_alerts
                else "买断命中会提醒并自动取消；竞拍提醒已在配置中关闭。"
            )
            + auction_note
        )
        created_view = {
            "updated": existing is not None,
            "item_label": f"{self._watch_name(item_id)} +{level}及以上",
            "quality_short": watch_quality_min_label(
                int(quality) if quality is not None else None
            ),
            "quality_color": watch_quality_color(
                int(quality) if quality is not None else None
            ),
            "region": region.upper(),
            "target": self._watch_target_text(entry),
            "expiry": expiry_text,
            "auction_note": auction_note.strip(),
            "auction_alerts": auction_alerts,
        }
        return PluginReply(
            text,
            icon_url=item.get("icon"),
            watch_created_view=created_view,
            sub="watch",
            item_meta=self._decorate(item),
        )

    def _watch_interval(self) -> int:
        try:
            value = int(self._cfg("price_watch_interval", 180) or 180)
        except (TypeError, ValueError):
            value = 180
        return max(60, min(600, value))

    def _watch_remaining_text(self, end: Any, now: datetime) -> str:
        stamp = parse_time(end)
        if stamp is None:
            return "剩余时间未知"
        seconds = (stamp - now).total_seconds()
        if seconds <= 0:
            return "已结束"
        if seconds >= 86400:
            return f"剩 {int(seconds // 86400)} 天"
        if seconds >= 3600:
            return f"剩 {int(seconds // 3600)} 小时"
        return f"剩 {max(1, int(seconds // 60))} 分钟"

    def _watch_matches(
        self,
        sub: dict[str, Any],
        rows: list[dict[str, Any]],
        medians_by_level: dict[int, dict[int | None, int]],
        now: datetime,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        quality_min = sub.get("quality")
        level_min = int(sub.get("level") or 0)
        mode = str(sub.get("mode") or "absolute")
        threshold = int(sub.get("threshold") or 0)
        relative_pct = int(sub.get("relative_pct") or 0)
        cap = sub.get("cap")
        min_end = now + timedelta(minutes=WATCH_MIN_REMAINING_MINUTES)
        buyouts: list[dict[str, Any]] = []
        auctions: list[dict[str, Any]] = []
        for row in rows:
            row_level = int(row.get("level") or 0)
            if row_level < level_min:
                continue
            row_quality = int(row.get("quality") or 0)
            if quality_min is not None and row_quality < int(quality_min):
                continue
            end = row.get("end_dt")
            if not isinstance(end, datetime):
                end = parse_time(row.get("end"))
            if end is None or end <= min_end:
                continue
            target = threshold
            if mode == "relative":
                level_medians = medians_by_level.get(row_level, {})
                if not isinstance(level_medians, dict):
                    level_medians = {}
                median = level_medians.get(row_quality)
                if median is None:
                    median = level_medians.get(None)
                if not median:
                    continue
                target = int(median * (100 - relative_pct) / 100)
            if cap:
                target = min(target, int(cap))
            if target <= 0:
                continue
            buyout = row.get("buyout")
            current = row.get("current")
            kind = ""
            price = None
            if buyout and int(buyout) <= target:
                kind = "buyout"
                price = int(buyout)
            elif current and int(current) <= target:
                kind = "auction"
                price = int(current)
            if not kind or price is None:
                continue
            signature = str(row.get("signature") or "")
            if not signature or signature in (sub.get("seen") or {}):
                continue
            match = dict(row)
            match.update(
                {
                    "kind": kind,
                    "price": price,
                    "target": target,
                    "remaining": self._watch_remaining_text(end, now),
                }
            )
            if kind == "buyout":
                buyouts.append(match)
            else:
                auctions.append(match)
        buyouts.sort(key=lambda row: int(row.get("price") or 0))
        auctions.sort(key=lambda row: int(row.get("price") or 0))
        return buyouts, auctions

    async def _watch_send_message(
        self,
        sub: dict[str, Any],
        text: str,
        image_path: Path | None = None,
    ) -> bool:
        if MessageChain is None or not callable(
            getattr(self.context, "send_message", None)
        ):
            return False
        target = str(sub.get("session") or "")
        if not target:
            return False
        try:
            chain = MessageChain()
            if not bool(sub.get("private")) and AstrAt is not None:
                name = str(sub.get("user_name") or sub.get("user_id") or "")
                user_id = str(sub.get("user_id") or "")
                try:
                    chain.at(name or user_id, user_id)
                    chain.message("：")
                except Exception:
                    chain.message(f"@{name or user_id}：")
            chain.message(text)
            if image_path is not None:
                try:
                    chain.file_image(str(image_path))
                except Exception:
                    pass
            result = await self.context.send_message(target, chain)
            return result is not False
        except Exception:
            logger.warning(
                "STALZONE price-watch notification failed for %s",
                target,
                exc_info=True,
            )
            return False

    async def _watch_send_alert(
        self,
        sub: dict[str, Any],
        item: dict[str, Any],
        match: dict[str, Any],
        *,
        extra: int,
        now: datetime,
    ) -> bool:
        alert = build_watch_alert_view(
            item,
            {"quality": sub.get("quality"), "level": sub.get("level")},
            match,
            region=str(sub.get("region") or self._region()),
            target=int(match.get("target") or 0),
            now=now.astimezone(CST),
            extra=extra,
        )
        text = format_watch_alert_text(alert)
        if self._render_mode() == "text":
            return await self._watch_send_message(sub, text, None)
        self._sync_render_config()
        image_path: Path | None = None
        try:
            try:
                icon_path = await self._fetch_icon(str(item.get("icon") or ""))
                image_path = await asyncio.to_thread(
                    render_watch_alert_card,
                    alert,
                    font_path=str(self._cfg("font_path", "") or "") or None,
                    icon_path=icon_path,
                )
            except Exception:
                logger.exception("STALZONE price-watch card render failed")
            return await self._watch_send_message(sub, text, image_path)
        finally:
            if image_path is not None:
                try:
                    image_path.unlink(missing_ok=True)
                except OSError:
                    pass

    async def _watch_medians(
        self,
        client: Any,
        region: str,
        item_id: str,
        levels: set[int],
        now: datetime,
    ) -> dict[int, dict[int | None, int]]:
        fresh: dict[int, dict[int | None, int]] = {}
        stale: list[int] = []
        for level in levels:
            cached = self._watch_median_cache.get((region, item_id, level))
            if cached is not None and time.monotonic() - cached[0] < 21600:
                fresh[level] = cached[1]
            else:
                stale.append(level)
        if not stale:
            return fresh
        try:
            history = await client.get_auction_history(item_id, limit=200)
        except Exception as exc:
            logger.warning(
                "STALZONE price-watch median fetch failed for %s: %s",
                item_id,
                exc,
            )
            return fresh
        cutoff = now - timedelta(days=3)
        for level in stale:
            medians = history_medians(history, level, cutoff=cutoff, now=now)
            self._watch_median_cache[(region, item_id, level)] = (
                time.monotonic(),
                medians,
            )
            fresh[level] = medians
        return fresh

    async def _watch_expire(self, subs: dict[str, dict[str, Any]], now: datetime) -> bool:
        changed = False
        for key, sub in list(subs.items()):
            expires = parse_time(sub.get("expires_at"))
            if expires is None or expires > now:
                continue
            await self._watch_send_message(
                sub,
                "神器价格关注已到期，未达到目标价，任务已自动取消。"
                "如仍需要，请重新发送 /sz 关注。",
            )
            # The send awaits; the user may have renewed or cancelled while it
            # was in flight. Only remove the entry we actually expired.
            if subs.get(key) is not sub:
                continue
            current_expiry = parse_time(sub.get("expires_at"))
            if current_expiry is not None and current_expiry > now:
                continue
            subs.pop(key, None)
            changed = True
        return changed

    async def _watch_tick(self, *, force: bool = False) -> bool:
        subs = self._watch_subs()
        if not subs or (not force and not self._watch_enabled()):
            return False
        now = datetime.now(timezone.utc)
        changed = await self._watch_expire(subs, now)
        if changed:
            self._save_watch_state()
        groups: dict[tuple[str, str], list[tuple[str, dict[str, Any]]]] = {}
        for key, sub in subs.items():
            region = str(sub.get("region") or self._region())
            item_id = str(sub.get("item_id") or "")
            if not item_id:
                continue
            groups.setdefault((region, item_id), []).append((key, sub))
        if not groups:
            return changed
        # Median entries for artefacts nobody watches any more are dead
        # weight; prune them as the watch set rotates.
        relative_min_levels: dict[tuple[str, str], set[int]] = {}
        for (region, item_id), group_subs in groups.items():
            for _key, sub in group_subs:
                if str(sub.get("mode") or "absolute") == "relative":
                    relative_min_levels.setdefault(
                        (region, item_id), set()
                    ).add(int(sub.get("level") or 0))
        for cache_key in list(self._watch_median_cache):
            region, item_id, cached_level = cache_key
            minimums = relative_min_levels.get((region, item_id))
            if not minimums or all(
                cached_level < value for value in minimums
            ):
                self._watch_median_cache.pop(cache_key, None)
        keys = sorted(groups)
        try:
            batch_size = max(1, min(10, int(self._cfg("price_watch_batch", 8) or 8)))
        except (TypeError, ValueError):
            batch_size = 5
        cursor = int(self._watch_state.get("cursor") or 0) % len(keys)
        selected = [
            keys[(cursor + offset) % len(keys)]
            for offset in range(min(batch_size, len(keys)))
        ]
        self._watch_state["cursor"] = (cursor + len(selected)) % len(keys)
        interval = self._watch_interval()
        logger.debug(
            "STALZONE price-watch tick groups=%s selected=%s batch=%s",
            len(keys),
            len(selected),
            batch_size,
        )
        for region, item_id in selected:
            group_subs = [
                (key, sub)
                for key, sub in groups[(region, item_id)]
                if self._watch_subs().get(key) is sub
            ]
            if not group_subs:
                continue
            queued_at = time.monotonic()
            lock_wait = 0.0
            foreground_wait = 0.0
            api_elapsed = 0.0
            try:
                lock_started = time.monotonic()
                async with self._background_slot() as acquired:
                    if not acquired:
                        logger.debug(
                            "STALZONE price-watch skipped busy slot: %s/%s",
                            region,
                            item_id,
                        )
                        continue
                    lock_wait = time.monotonic() - lock_started
                    foreground_wait = await self._wait_foreground_idle()
                    api_started = time.monotonic()
                    async with self._background_gate() as gate_acquired:
                        if not gate_acquired:
                            logger.debug(
                                "STALZONE price-watch skipped busy API gate: %s/%s",
                                region,
                                item_id,
                            )
                            continue
                        async with self._make_client(region=region) as client:
                            try:
                                lots_payload = await client.get_auction_lots(
                                    item_id, limit=200
                                )
                            except Exception as exc:
                                logger.warning(
                                    "STALZONE price-watch lots failed for %s: %s",
                                    item_id,
                                    exc,
                                )
                                continue
                            rows = watch_lot_rows(lots_payload, item_id)
                            relative_levels: set[int] = set()
                            for _key, sub in group_subs:
                                if sub.get("mode") != "relative":
                                    continue
                                min_level = int(sub.get("level") or 0)
                                min_quality = sub.get("quality")
                                relative_levels.add(min_level)
                                for row in rows:
                                    if int(row.get("level") or 0) < min_level:
                                        continue
                                    if (
                                        min_quality is not None
                                        and int(row.get("quality") or 0)
                                        < int(min_quality)
                                    ):
                                        continue
                                    relative_levels.add(
                                        int(row.get("level") or 0)
                                    )
                            medians_by_level: dict[
                                int, dict[int | None, int]
                            ] = {}
                            if relative_levels:
                                medians_by_level = await self._watch_medians(
                                    client, region, item_id, relative_levels, now
                                )
                    api_elapsed = time.monotonic() - api_started
                total_wait = time.monotonic() - queued_at
                if total_wait > max(30, interval * 2):
                    logger.warning(
                        "STALZONE price-watch slow item=%s lock_wait=%.1fs "
                        "foreground=%.1fs api=%.1fs total=%.1fs",
                        item_id,
                        lock_wait,
                        foreground_wait,
                        api_elapsed,
                        total_wait,
                    )
            except Exception as exc:
                logger.warning(
                    "STALZONE price-watch query failed for %s: %s",
                    item_id,
                    exc,
                )
                continue
            # Use a fresh timestamp: the API query and foreground wait may have
            # taken long enough that the tick-start timestamp would make
            # ``min_end`` and the alert's remaining-time text stale.
            checked_at = datetime.now(timezone.utc)
            item = self.item_index.get(item_id) or {"id": item_id}
            for key, sub in group_subs:
                # A command may have cancelled or replaced this subscription
                # while the API query was in flight.
                if self._watch_subs().get(key) is not sub:
                    continue
                try:
                    buyouts, auctions = self._watch_matches(
                        sub, rows, medians_by_level, checked_at
                    )
                    if not self._cfg_bool("price_watch_auction_alerts", True):
                        auctions = []
                    base_medians = medians_by_level.get(
                        int(sub.get("level") or 0), {}
                    )
                    median = base_medians.get(
                        int(sub["quality"])
                        if sub.get("quality") is not None
                        else None
                    ) or base_medians.get(None)
                    if median:
                        sub["last_median"] = int(median)
                    sub["last_checked"] = checked_at.isoformat()
                    if buyouts:
                        matches = buyouts
                        kind = "buyout"
                    elif auctions:
                        matches = auctions
                        kind = "auction"
                    else:
                        changed = True
                        continue
                    best = matches[0]
                    expiry_snapshot = str(sub.get("expires_at") or "")
                    # Re-check immediately before the send as well; the
                    # evaluation above can yield (median computation).
                    if self._watch_subs().get(key) is not sub:
                        continue
                    sent = await self._watch_send_alert(
                        sub,
                        item,
                        best,
                        extra=max(0, len(matches) - 1),
                        now=checked_at,
                    )
                    if not sent:
                        continue
                    current = self._watch_subs().get(key)
                    if current is not sub:
                        # Cancelled/replaced while rendering/sending. Do not
                        # write seen state into a detached record or pop the
                        # replacement.
                        continue
                    renewed = (
                        str(current.get("expires_at") or "") != expiry_snapshot
                    )
                    stamp = checked_at.isoformat()
                    # The card only shows the best lot.  Mark just that lot as
                    # seen; another qualifying auction lot should get its own
                    # alert on a later tick (the user asked for different low
                    # auction lots, not a single "N others" notice).
                    sub.setdefault("seen", {})[
                        str(best.get("signature") or "")
                    ] = stamp
                    sub["last_notified"] = stamp
                    if kind == "buyout" and not renewed:
                        subs.pop(key, None)
                    else:
                        seen = sub.get("seen") or {}
                        if len(seen) > 100:
                            sub["seen"] = dict(list(seen.items())[-100:])
                    changed = True
                except Exception as exc:
                    logger.warning(
                        "STALZONE price-watch evaluation failed for %s: %s",
                        item_id,
                        exc,
                    )
                    continue
        if changed:
            self._save_watch_state()
        return changed

    def _start_price_watch(self) -> None:
        if self._watch_task is not None and not self._watch_task.done():
            return
        if not str(self._cfg("client_id", "") or "").strip():
            return
        if not str(self._cfg("client_secret", "") or "").strip():
            return
        self._watch_task = asyncio.create_task(self._watch_loop())

    async def _watch_loop(self) -> None:
        await asyncio.sleep(20 + self._jitter())
        while True:
            started = time.monotonic()
            try:
                await self._watch_tick()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("STALZONE price-watch tick failed: %s", exc)
            elapsed = time.monotonic() - started
            await asyncio.sleep(
                max(1.0, self._watch_interval() - elapsed + self._jitter())
            )

    async def _handle_candidate(self, argument: str, event: Any) -> str | PluginReply:
        match = re.fullmatch(r"\s*#?(\d{1,2})\s*", str(argument or ""))
        if not match:
            return "用法：sz 候选 <序号>\n例如：sz 候选 1"
        scope = self._choice_scope(event)
        pending = self._pending_choices.get(scope)
        if pending is None or time.monotonic() - pending.created > self.CHOICE_TTL_SECONDS:
            self._pending_choices.pop(scope, None)
            return (
                "没有待选择的候选，或候选列表已过期。\n"
                "请先发送 /sz 物品 <名称>、/sz 拍卖 <名称> 等指令，"
                "再根据候选列表回复 sz 候选 <序号>。"
            )
        index = int(match.group(1))
        total = len(pending.candidates)
        if index < 1 or index > total:
            return f"序号超出范围，请在 1–{total} 中选择。"
        candidate = pending.candidates[index - 1]
        self._pending_choices.pop(scope, None)
        if pending.kind == "clan":
            return PluginReply(
                format_clan(candidate, pending.region or self._region()),
                faction=str(candidate.get("alliance") or ""),
                sub="clan",
            )
        selected = str(candidate.get("id") or "").strip()
        if not selected:
            return "该候选缺少物品 ID，无法自动查询。"
        if pending.kind == "watch":
            quality = pending.quality
            if quality is None:
                return "候选关注缺少品质，请重新发送 /sz 关注。"
            color = QUALITY_NAMES.get(int(quality), ("", ""))[1]
            level = int(pending.level or 0)
            if pending.watch_mode == "relative":
                target = f"-{int(pending.watch_relative_pct or 0)}%"
                if pending.watch_cap:
                    target += f" {int(pending.watch_cap)}"
            else:
                target = str(int(pending.watch_threshold or 0))
            result = await self._handle_watch(
                event, f"{selected} {color} +{level} {target}"
            )
            return self._with_render_sub(result, "watch")
        if pending.kind in {"alias_add", "alias_remove", "item_rename"}:
            if not self._event_is_name_admin(event):
                return "该名称管理操作仅 AstrBot 管理员、QQ 群主或群管理员可用。"
            if not pending.value:
                return "候选操作缺少要写入的别名/新名称，请重新发送指令。"
            async with self._item_db_lock:
                if pending.kind == "alias_add":
                    return self._apply_alias_add(selected, pending.value)
                if pending.kind == "alias_remove":
                    return self._apply_alias_remove(selected, pending.value)
                return self._apply_item_rename(selected, pending.value)
        if pending.kind == "item":
            result = await self._handle_item(selected, event=event)
            return self._with_render_sub(result, "item")
        if pending.kind == "icon":
            return await self._handle_icon(selected, event=event)
        if pending.kind == "balance":
            result = await self._handle_balance(selected, event=event)
            return self._with_render_sub(result, "balance")
        if pending.kind == "appraisal":
            result = await self._handle_appraisal(
                selected,
                event=event,
                quality_filter=pending.quality,
                level_filter=pending.level,
            )
            return self._with_render_sub(result, "appraisal")
        if pending.kind == "auction_history":
            result = await self._handle_auction_history(
                selected,
                event=event,
                page_override=int(pending.count or 1),
                region=pending.region,
            )
            return self._with_render_sub(result, "auction")
        if pending.kind == "auction":
            result = await self._handle_auction(
                selected,
                event=event,
                parsed=(
                    selected,
                    pending.quality,
                    pending.before,
                    pending.count,
                    pending.affix,
                ),
                region=pending.region,
            )
            return self._with_render_sub(result, "auction")
        return "候选类型无效，请重新发起查询。"

    # --------------------------------------------------------------- self update
    @staticmethod
    def _event_is_name_admin(event: Any) -> bool:
        """Alias/name operations allow bot admins and QQ group managers."""
        return StalzonePlugin._event_is_admin(event)

    @staticmethod
    def _event_is_admin(event: Any) -> bool:
        checker = getattr(event, "is_admin", None)
        if callable(checker):
            try:
                if bool(checker()):
                    return True
            except Exception:
                pass
        if str(getattr(event, "role", "") or "").lower() == "admin":
            return True
        message_obj = getattr(event, "message_obj", None)
        raw = getattr(message_obj, "raw_message", None)
        sender = (
            raw.get("sender")
            if isinstance(raw, dict)
            else getattr(raw, "sender", None)
        )
        role = (
            sender.get("role")
            if isinstance(sender, dict)
            else getattr(sender, "role", None)
        )
        if str(role or "").lower() in {"owner", "admin"}:
            return True
        sender_id = ""
        getter = getattr(event, "get_sender_id", None)
        if callable(getter):
            try:
                sender_id = str(getter())
            except Exception:
                sender_id = ""
        if not sender_id:
            sender_id = str(
                getattr(getattr(message_obj, "sender", None), "user_id", "") or ""
            )
        group = getattr(message_obj, "group", None)
        if group is not None and sender_id:
            owner = str(getattr(group, "group_owner", "") or "")
            admins = {
                str(value) for value in (getattr(group, "group_admins", None) or [])
            }
            if sender_id == owner or sender_id in admins:
                return True
        return False

    def _persist_config(self) -> bool:
        saver = getattr(self.config, "save_config", None)
        if not callable(saver):
            return False
        try:
            saver()
            return True
        except Exception:
            logger.exception("STALZONE config save failed")
            return False

    @staticmethod
    def _finish_sz_event(event: Any) -> None:
        # A yielded MessageEventResult is sent by the pipeline, but it does
        # not set the "sent" flag itself. Set it so the default LLM stage
        # does not answer the same command again as plain text.
        try:
            event._has_send_oper = True
        except Exception:
            pass
        stopper = getattr(event, "stop_event", None)
        if callable(stopper):
            try:
                stopper()
            except Exception:
                pass

    async def _fetch_latest_release(self) -> dict[str, Any]:
        url = f"https://api.github.com/repos/{PLUGIN_REPO}/releases/latest"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"astrbot-plugin-stalzone/{PLUGIN_VERSION}",
        }
        timed_out = False
        network_error = False
        last_status = 0
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                follow_redirects=True,
                headers=headers,
            ) as client:
                for candidate in _github_url_candidates(url):
                    try:
                        response = await client.get(candidate)
                    except httpx.TimeoutException:
                        timed_out = True
                        continue
                    except httpx.RequestError:
                        network_error = True
                        continue
                    if response.status_code != 200:
                        last_status = response.status_code
                        continue
                    try:
                        payload = response.json()
                    except ValueError:
                        continue
                    if isinstance(payload, dict):
                        if candidate != url:
                            logger.info(
                                "STALZONE GitHub API via proxy: %s",
                                candidate.split("/https://", 1)[0],
                            )
                        return payload
        except httpx.RequestError:
            network_error = True
        if timed_out:
            raise PluginUpdateError(
                "连接 GitHub 超时，直连与代理均失败，请检查服务器网络/代理后重试。"
            )
        if last_status:
            raise PluginUpdateError(
                f"GitHub API 返回 HTTP {last_status}，直连与代理均失败，"
                "可能触发限流，请稍后重试。"
            )
        if network_error:
            raise PluginUpdateError(
                "无法连接 GitHub（直连与代理均失败），请检查网络/代理后重试。"
            )
        raise PluginUpdateError("GitHub Release 返回格式异常。")

    async def _probe_download_speed(
        self, client: httpx.AsyncClient, url: str
    ) -> float:
        """Measure a short ranged read so slow direct routes lose to proxies."""
        started = time.monotonic()
        received = 0
        try:
            async with client.stream(
                "GET", url, headers={"Range": "bytes=0-1048575"}
            ) as response:
                if response.status_code not in (200, 206):
                    return 0.0
                async for chunk in response.aiter_bytes(65536):
                    if not chunk:
                        continue
                    received += len(chunk)
                    if (
                        received >= 1024 * 1024
                        or time.monotonic() - started >= 5.0
                    ):
                        break
        except Exception:
            return 0.0
        elapsed = max(0.05, time.monotonic() - started)
        return received / elapsed

    async def _download_update_asset(
        self, url: str, destination: Path, *, timeout: float = 180.0
    ) -> None:
        headers = {
            "Accept": "application/octet-stream",
            "User-Agent": f"astrbot-plugin-stalzone/{PLUGIN_VERSION}",
        }
        timed_out = False
        network_error = False
        last_status = 0
        candidates = _github_url_candidates(url)
        download_started = time.monotonic()
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout, connect=20.0),
            follow_redirects=True,
            headers=headers,
        ) as client:
            # A direct GitHub stream may be painfully slow without failing.
            # Probe each candidate briefly, then download via the fastest one.
            speeds: list[tuple[float, str]] = []
            for candidate in candidates:
                speed = await self._probe_download_speed(client, candidate)
                speeds.append((speed, candidate))
            speeds.sort(reverse=True)
            ordered = [candidate for _speed, candidate in speeds if _speed > 0]
            ordered.extend(
                candidate for candidate in candidates if candidate not in ordered
            )
            for candidate in ordered:
                destination.unlink(missing_ok=True)
                try:
                    async with client.stream("GET", candidate) as response:
                        if response.status_code != 200:
                            last_status = response.status_code
                            continue
                        with destination.open("wb") as handle:
                            async for chunk in response.aiter_bytes():
                                if chunk:
                                    handle.write(chunk)
                except httpx.TimeoutException:
                    timed_out = True
                    destination.unlink(missing_ok=True)
                    continue
                except httpx.RequestError:
                    network_error = True
                    destination.unlink(missing_ok=True)
                    continue
                except OSError as exc:
                    destination.unlink(missing_ok=True)
                    raise PluginUpdateError(
                        f"写入更新包失败：{exc}"
                    ) from exc
                if (
                    destination.is_file()
                    and destination.stat().st_size >= 1024
                    and zipfile.is_zipfile(destination)
                ):
                    if candidate != url:
                        logger.info(
                            "STALZONE update download via proxy: %s "
                            "(probe %.0f KB/s)",
                            candidate.split("/https://", 1)[0],
                            max((speed for speed, value in speeds if value == candidate), default=0) / 1024,
                        )
                    else:
                        logger.info(
                            "STALZONE update download direct (probe %.0f KB/s)",
                            max((speed for speed, value in speeds if value == candidate), default=0) / 1024,
                        )
                    logger.info(
                        "STALZONE update asset downloaded: %.1f MB in %.1fs",
                        destination.stat().st_size / 1048576,
                        time.monotonic() - download_started,
                    )
                    return
                destination.unlink(missing_ok=True)
        if timed_out:
            raise PluginUpdateError(
                "下载更新包超时，直连与代理均失败，请检查网络/代理后重试。"
            )
        if last_status:
            raise PluginUpdateError(
                f"下载更新包失败（HTTP {last_status}），直连与代理均失败，"
                "请稍后重试。"
            )
        if network_error:
            raise PluginUpdateError(
                "下载更新包时网络连接失败（直连与代理均失败），请检查网络/代理后重试。"
            )
        raise PluginUpdateError("下载的更新包为空或损坏，请稍后重试。")

    @staticmethod
    def _backup_plugin_dir(plugin_root: Path, backup_root: Path) -> None:
        if backup_root.exists():
            raise PluginUpdateError("备份目录已存在，请稍后重试。")
        backup_root.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(
                plugin_root,
                backup_root,
                ignore=shutil.ignore_patterns(
                    ".git", "__pycache__", ".pytest_cache", "dist"
                ),
            )
        except OSError as exc:
            raise PluginUpdateError(
                f"备份旧插件失败（{exc}），未修改任何文件。"
            ) from exc

    @staticmethod
    def _apply_update_zip(
        zip_path: Path,
        plugin_root: Path,
        backup_root: Path,
        expected_version: str,
    ) -> None:
        temp_dir = zip_path.with_name(zip_path.stem + "_extract")
        shutil.rmtree(temp_dir, ignore_errors=True)
        temp_dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path) as archive:
                bad = archive.testzip()
                if bad is not None:
                    raise PluginUpdateError(f"更新包损坏：{bad}")
                for info in archive.infolist():
                    name = info.filename.replace("\\", "/")
                    pure = PurePosixPath(name)
                    if pure.is_absolute() or ".." in pure.parts:
                        raise PluginUpdateError("更新包包含非法路径，已拒绝安装。")
                    if name != PLUGIN_NAME and not name.startswith(
                        PLUGIN_NAME + "/"
                    ):
                        raise PluginUpdateError("更新包目录结构不正确。")
                archive.extractall(temp_dir)
            new_root = temp_dir / PLUGIN_NAME
            if not (new_root / "main.py").is_file():
                raise PluginUpdateError("更新包缺少 main.py。")
            metadata_path = new_root / "metadata.yaml"
            if not metadata_path.is_file():
                raise PluginUpdateError("更新包缺少 metadata.yaml。")
            metadata = metadata_path.read_text(encoding="utf-8")
            version_match = re.search(
                r"^version:\s*([^\s]+)", metadata, re.MULTILINE
            )
            if version_match is None:
                raise PluginUpdateError("更新包没有版本号。")
            if _version_key(version_match.group(1)) != _version_key(
                expected_version
            ):
                raise PluginUpdateError(
                    "更新包版本与 Release 不一致，已拒绝安装。"
                )
            shutil.copytree(new_root, plugin_root, dirs_exist_ok=True)
            shutil.rmtree(plugin_root / "__pycache__", ignore_errors=True)
        except Exception as exc:
            try:
                shutil.copytree(backup_root, plugin_root, dirs_exist_ok=True)
                rollback = "已回滚旧版本"
            except Exception as rollback_exc:
                logger.exception(
                    "STALZONE self-update rollback failed: %s", rollback_exc
                )
                rollback = f"自动回滚失败，请手动恢复备份：{backup_root}"
            if isinstance(exc, PluginUpdateError):
                raise PluginUpdateError(f"{exc}；{rollback}") from exc
            raise PluginUpdateError(f"覆盖更新失败：{exc}；{rollback}") from exc
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @staticmethod
    def _prune_temp_archives(data_dir: Path) -> None:
        """Remove leftover official/update zip archives from old runs."""
        cutoff = time.time() - 3600
        for folder in (data_dir / "item_db", data_dir / "updates"):
            if not folder.is_dir():
                continue
            try:
                archives = list(folder.glob("*.zip"))
            except OSError:
                continue
            for path in archives:
                try:
                    if path.stat().st_mtime < cutoff:
                        path.unlink(missing_ok=True)
                except OSError:
                    continue

    @staticmethod
    def _prune_update_backups(data_dir: Path) -> None:
        root = data_dir / "update_backups"
        if not root.is_dir():
            return
        backups = [
            path for path in root.iterdir() if path.is_dir()
        ]
        if len(backups) <= UPDATE_BACKUP_KEEP:
            return
        backups.sort(
            key=lambda path: (path.stat().st_mtime_ns, path.name),
            reverse=True,
        )
        for old in backups[UPDATE_BACKUP_KEEP:]:
            shutil.rmtree(old, ignore_errors=True)

    def _schedule_plugin_reload(
        self,
        event: Any = None,
        notify_text: str = "",
    ) -> bool:
        manager = getattr(self.context, "_star_manager", None)
        if manager is None:
            return False

        async def _reload() -> None:
            await asyncio.sleep(1.2)
            ok = False
            error = ""
            try:
                result = await manager.reload(PLUGIN_NAME)
                ok = not (isinstance(result, tuple) and not result[0])
                if not ok:
                    error = str(result[1] if isinstance(result, tuple) else result)
                    logger.error("STALZONE self-update reload failed: %s", error)
            except Exception as exc:
                error = str(exc)
                logger.exception("STALZONE self-update reload failed")
            if event is None or MessageChain is None:
                return
            if ok:
                text = notify_text or "STALZONE 插件热重载完成。"
            else:
                text = (
                    f"STALZONE 插件更新已覆盖文件，但热重载失败：{error}。"
                    "请在 AstrBot 中手动重载插件。"
                )
            sender = getattr(event, "send", None)
            if callable(sender):
                try:
                    await sender(MessageChain().message(text))
                except Exception:
                    logger.warning("STALZONE self-update reload notice failed")

        self._reload_task = asyncio.create_task(_reload())
        return True

    async def _update_status(self, event: Any, text: str) -> None:
        logger.info("STALZONE self-update: %s", text)
        if event is None or MessageChain is None:
            return
        sender = getattr(event, "send", None)
        if not callable(sender):
            return
        try:
            await sender(MessageChain().message(text))
        except Exception:
            logger.debug("STALZONE self-update status message failed", exc_info=True)

    async def _fetch_release_item_index(
        self, tag: str
    ) -> dict[str, Any] | None:
        url = (
            f"https://raw.githubusercontent.com/{PLUGIN_REPO}/"
            f"{quote(tag, safe='')}/item_index.json"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"astrbot-plugin-stalzone/{PLUGIN_VERSION}",
        }
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(60.0, connect=15.0),
                follow_redirects=True,
                headers=headers,
            ) as client:
                for candidate in _github_url_candidates(url):
                    try:
                        response = await client.get(candidate)
                    except httpx.RequestError:
                        continue
                    if response.status_code != 200:
                        logger.warning(
                            "STALZONE update index HTTP %s",
                            response.status_code,
                        )
                        continue
                    try:
                        payload = response.json()
                    except ValueError:
                        continue
                    if isinstance(payload, dict):
                        return payload
        except Exception as exc:
            logger.warning("STALZONE update index unavailable: %s", exc)
        return None

    def _choose_update_asset(
        self, index_payload: dict[str, Any] | None
    ) -> tuple[bool, int, str]:
        if not isinstance(index_payload, dict):
            return True, 0, "无法读取新版图标清单，改用完整包"
        items = index_payload.get("items")
        if not isinstance(items, list):
            return True, 0, "新版图标清单格式异常，改用完整包"
        icon_dirs = self._item_db_icon_dirs()
        common_prefixes = (
            "weapon",
            "armor",
            "artefact",
            "bullet",
            "attachment",
            "containers",
            "backpacks",
            "device",
            "weapon_modules",
        )
        missing = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id") or "").strip()
            category = str(item.get("cat") or "")
            if (
                not item_id
                or item_id in ICONLESS_COMMON_IDS
                or not category.startswith(common_prefixes)
            ):
                continue
            if not any(
                (directory / f"{item_id}.png").is_file()
                for directory in icon_dirs
            ):
                missing += 1
        if missing:
            return (
                True,
                missing,
                f"检测到 {missing} 个常用物品图标缺失，使用完整包",
            )
        return False, 0, "本地常用物品图标完整，使用轻量包"

    @staticmethod
    def _parse_auto_update_time(value: Any) -> tuple[int, int] | None:
        text = str(value or "").strip()
        if not text:
            return None
        match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", text)
        if not match:
            return None
        return int(match.group(1)), int(match.group(2))

    @classmethod
    def _auto_update_time_label(cls, value: Any) -> str:
        parsed = cls._parse_auto_update_time(value)
        return f"{parsed[0]:02d}:{parsed[1]:02d}" if parsed else ""

    @staticmethod
    def _auto_update_due(
        now: datetime,
        last_check: datetime | None,
        time_text: str = "",
    ) -> bool:
        """Startup check once, then daily at the configured time or every 24h."""
        if last_check is None:
            return True
        parsed = StalzonePlugin._parse_auto_update_time(time_text)
        if parsed is None:
            return (now - last_check).total_seconds() >= 86400
        hour, minute = parsed
        target = now.replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )
        if now < target:
            return False
        if last_check >= target:
            return False
        # Avoid an immediate second check when startup happens just before target.
        return (now - last_check).total_seconds() >= 600

    async def _update_auto_loop(self) -> None:
        try:
            await asyncio.sleep(60 + self._jitter())
            last_check: datetime | None = None
            while True:
                if self._cfg_bool("auto_update", False):
                    now = datetime.now(CST)
                    if self._auto_update_due(
                        now,
                        last_check,
                        str(self._cfg("auto_update_time", "") or ""),
                    ):
                        try:
                            result = await self._run_self_update(None, auto=True)
                            logger.info("STALZONE automatic update: %s", result)
                        except asyncio.CancelledError:
                            raise
                        except Exception as exc:
                            logger.warning(
                                "STALZONE automatic update failed: %s", exc
                            )
                        last_check = now
                        self._schedule_item_db_sync()
                await asyncio.sleep(60 + self._jitter())
        except asyncio.CancelledError:
            raise

    def _load_item_db_sync_state(self) -> dict[str, Any]:
        try:
            payload = json.loads(
                self._item_db_sync_path.read_text(encoding="utf-8")
            )
            return payload if isinstance(payload, dict) else {}
        except (OSError, ValueError, AttributeError):
            return {}

    def _save_item_db_sync_state(self) -> None:
        try:
            self._item_db_sync_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._item_db_sync_path.with_suffix(".tmp")
            temp.write_text(
                json.dumps(
                    self._item_db_sync_state,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            temp.replace(self._item_db_sync_path)
        except OSError:
            logger.debug("STALZONE item-db sync state could not be saved")

    def _schedule_item_db_sync(self) -> None:
        """Run one background official-index check per day after update checks."""
        today = datetime.now(CST).strftime("%Y-%m-%d")
        if str(self._item_db_sync_state.get("last_sync_date") or "") == today:
            return
        if (
            self._item_db_sync_task is not None
            and not self._item_db_sync_task.done()
        ):
            return
        self._item_db_sync_task = asyncio.create_task(
            self._auto_item_db_sync()
        )

    async def _auto_item_db_sync(self) -> None:
        try:
            await asyncio.sleep(120 + self._jitter())
            if not self._cfg_bool("auto_update", False):
                return
            if self._item_db_lock.locked() or self._update_lock.locked():
                return
            async with self._item_db_lock:
                result = await self._run_item_db_update(None)
            logger.info("STALZONE item-db daily sync: %s", result)
            if "未完成" not in result and "失败" not in result:
                self._item_db_sync_state["last_sync_date"] = datetime.now(
                    CST
                ).strftime("%Y-%m-%d")
                self._save_item_db_sync_state()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("STALZONE item-db daily sync failed: %s", exc)
        finally:
            self._item_db_sync_task = None

    def _item_db_icon_dirs(self) -> list[Path]:
        # Runtime icons first: /sz 检查 may have newer official artwork than
        # the bundled common-icon set.
        return [
            self._cache_dir() / "item_icons",
            Path(__file__).resolve().parent / "item_icons",
        ]

    def _item_db_icon_status(self, coverage: dict[str, Any]) -> str:
        matched = int(coverage.get("matched") or 0)
        total = int(coverage.get("total") or 0)
        missing = len(coverage.get("missing") or [])
        ratio = float(coverage.get("ratio") or 0.0)
        complete = (
            total == 0
            or ratio >= ITEM_DB_ICON_COMPLETE_RATIO
            or missing <= ITEM_DB_ICON_COMPLETE_GAPS
        )
        if complete:
            return (
                f"当前物品库图标：完整（{matched}/{total}；"
                f"{missing} 个官方/历史条目无图标）"
            )
        return (
            f"当前物品库图标：不完整（{matched}/{total}；"
            f"仍缺 {missing} 个，可重新运行本指令）"
        )

    async def _install_item_db_full_icons(
        self, event: Any
    ) -> tuple[bool, str]:
        """Download the project's full package and extract only its icons."""
        try:
            release = await self._fetch_latest_release()
            assets = release.get("assets")
            by_name = {
                str(asset.get("name")): asset
                for asset in (assets if isinstance(assets, list) else [])
                if isinstance(asset, dict)
            }
            asset = by_name.get(UPDATE_ASSET_NAME)
            if not isinstance(asset, dict):
                return False, "最新 Release 没有完整包，跳过完整图标下载。"
            url = str(asset.get("browser_download_url") or "").strip()
            if not url:
                return False, "完整包没有下载地址，跳过。"
            temp_dir = self._cache_dir() / "item_db"
            temp_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(CST).strftime("%Y%m%d-%H%M%S")
            archive = temp_dir / f"project-full-{stamp}.zip"
            try:
                await self._download_update_asset(url, archive, timeout=600.0)
                count = await asyncio.to_thread(
                    extract_full_icons,
                    archive,
                    self._cache_dir() / "item_icons",
                )
            finally:
                archive.unlink(missing_ok=True)
            if count <= 0:
                return False, "完整包中没有可用图标，跳过。"
            return True, f"已从完整包补充 {count} 个图标。"
        except Exception as exc:
            logger.warning("STALZONE item-db full icon update failed: %s", exc)
            return False, f"完整包下载/解压失败：{type(exc).__name__}: {exc}"

    async def _fetch_official_commit(self) -> str:
        url = (
            "https://api.github.com/repos/EXBO-Studio/stalzone-database/"
            "commits/main"
        )
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"astrbot-plugin-stalzone/{PLUGIN_VERSION}",
        }
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                follow_redirects=True,
                headers=headers,
            ) as client:
                for candidate in _github_url_candidates(url):
                    try:
                        response = await client.get(candidate)
                    except httpx.RequestError:
                        continue
                    if response.status_code != 200:
                        continue
                    try:
                        payload = response.json()
                    except ValueError:
                        continue
                    if isinstance(payload, dict):
                        return str(payload.get("sha") or "").strip()
        except Exception as exc:
            logger.debug("STALZONE official commit lookup failed: %s", exc)
        return ""

    def _backup_item_db(
        self,
        data_dir: Path,
        index_path: Path,
        overrides: Path,
        baseline: Path | None = None,
    ) -> Path:
        stamp = datetime.now(CST).strftime("%Y%m%d-%H%M%S-%f")
        backup = data_dir / "item_db_backups" / stamp
        backup.mkdir(parents=True, exist_ok=True)
        for path in (index_path, overrides, baseline):
            if path is not None and path.is_file():
                shutil.copy2(path, backup / path.name)
        root = data_dir / "item_db_backups"
        backups = sorted(
            (path for path in root.iterdir() if path.is_dir()),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        for old in backups[ITEM_DB_BACKUP_KEEP:]:
            shutil.rmtree(old, ignore_errors=True)
        return backup

    async def _handle_item_db_check(self, event: Any) -> str:
        if not self._event_is_admin(event):
            return "物品库检查/更新仅 AstrBot 管理员、QQ 群主或群管理员可用。"
        if (
            self._item_db_task is not None
            and not self._item_db_task.done()
        ):
            return "已有物品库检查/更新正在进行，完成后会发送结果。"
        if self._item_db_lock.locked():
            return "已有物品库检查/更新正在进行，请稍后再试。"
        if self._update_lock.locked():
            return "插件更新正在进行，请等更新完成后再检查物品库。"
        self._item_db_task = asyncio.create_task(
            self._run_item_db_check_background(event)
        )
        return "已开始检查物品库，完成后会发送结果。"

    async def _run_item_db_check_background(self, event: Any) -> None:
        try:
            # Let the immediate acknowledgement reach the chat before any
            # progress message from the background check.
            await asyncio.sleep(0.5)
            async with self._item_db_lock:
                result = await self._run_item_db_update(event)
            await self._send_item_db_result(event, result)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("STALZONE item-db update failed")
            await self._send_item_db_result(
                event,
                "物品库检查/更新失败："
                f"{type(exc).__name__}: {exc}"
                + chr(10)
                + "旧索引已保留；可查看日志或稍后重试。",
            )
        finally:
            self._item_db_task = None

    async def _send_item_db_result(self, event: Any, result: str) -> None:
        logger.info("STALZONE item-db result: %s", result)
        if event is None or MessageChain is None:
            return
        sender = getattr(event, "send", None)
        if not callable(sender):
            return
        try:
            await sender(MessageChain().message(result))
        except Exception:
            logger.warning(
                "STALZONE item-db result message failed", exc_info=True
            )

    async def _run_item_db_update(self, event: Any) -> str:
        index_path = Path(self.item_index.path)
        overrides_path = Path(self.item_index.overrides_path)
        aliases_path = Path(self.item_index.aliases_path)
        baseline_path = (
            Path(self.item_index.overrides_path).with_name(
                "item_name_defaults.json"
            )
        )
        data_dir = self._cache_dir()
        data_dir.mkdir(parents=True, exist_ok=True)

        item_ids = {
            str(item.get("id") or "").strip()
            for item in self.item_index.items
            if isinstance(item, dict) and item.get("id")
        }
        coverage = icon_coverage(item_ids, self._item_db_icon_dirs())
        full_note = ""
        if (
            coverage["ratio"] < ITEM_DB_FULL_RATIO
            or len(coverage["missing"]) > 24
        ):
            await self._update_status(
                event,
                f"完整图标不足（{coverage['matched']}/{coverage['total']}），"
                "正在下载项目完整包…",
            )
            _ok, full_note = await self._install_item_db_full_icons(event)
            coverage = icon_coverage(item_ids, self._item_db_icon_dirs())
        else:
            full_note = "本地完整图标已齐全。"

        existing_payload = load_json(index_path, {})
        overlay_payload = _load_jsonc(overrides_path, {})
        if not isinstance(overlay_payload, dict):
            overlay_payload = {}
        baseline_payload = load_json(baseline_path, {})
        if isinstance(baseline_payload, dict) and isinstance(
            baseline_payload.get("defaults"), dict
        ):
            baseline_defaults = {
                str(key): str(value)
                for key, value in baseline_payload["defaults"].items()
            }
        elif isinstance(baseline_payload, dict):
            baseline_defaults = {
                str(key): str(value) for key, value in baseline_payload.items()
            }
        else:
            baseline_defaults = {}
        await self._update_status(event, "正在检查 EXBO 官方物品库版本…")
        official_commit = await self._fetch_official_commit()
        current_commit = (
            str(existing_payload.get("official_commit") or "")
            if isinstance(existing_payload, dict)
            else ""
        )
        if official_commit and current_commit and official_commit == current_commit:
            existing_items = (
                existing_payload.get("items")
                if isinstance(existing_payload.get("items"), list)
                else []
            )
            overrides, baseline_values, merge_stats = (
                merge_translation_overrides(
                    existing_items,
                    overlay_payload,
                    baseline_defaults,
                )
            )
            metadata = {
                str(item.get("id") or ""): {
                    "en": str(item.get("en") or ""),
                    "ru": str(item.get("ru") or ""),
                    "key": str(item.get("key") or ""),
                }
                for item in existing_items
                if isinstance(item, dict) and item.get("id")
            }
            await asyncio.to_thread(
                write_overrides_jsonc, overrides_path, overrides, metadata
            )
            await asyncio.to_thread(
                write_json_atomic,
                baseline_path,
                {
                    "generated_at": datetime.now(CST).isoformat(
                        timespec="seconds"
                    ),
                    "official_commit": official_commit,
                    "defaults": baseline_values,
                },
            )
            blank_count = sum(1 for value in overrides.values() if not value)
            coverage = icon_coverage(item_ids, self._item_db_icon_dirs())
            return chr(10).join(
                [
                    "STALZONE · 物品库检查完成",
                    f"官方库 commit 未变化（{official_commit[:12]}），无需重新下载。",
                    self._item_db_icon_status(coverage),
                    f"完整图标来源：{full_note}",
                    f"汉化文件：{len(overrides)} 条，已有中文已导出，空白 {blank_count} 条"
                    f"；{overrides_path}",
                    f"名称同步：作者修订 {merge_stats['updated']}｜"
                    f"保留自定义 {merge_stats['preserved']}｜"
                    f"新增物品 {merge_stats['new_items']}",
                    "编辑中文名后重载插件即可生效；英文本身即名称的物品可留空。",
                ]
            )

        await self._update_status(event, "官方库有更新，正在下载并核对…")
        temp_dir = data_dir / "item_db"
        temp_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(CST).strftime("%Y%m%d-%H%M%S")
        official_archive = temp_dir / f"official-{stamp}.zip"
        try:
            archive_url = (
                f"https://github.com/{OFFICIAL_REPO}/archive/"
                f"{official_commit}.zip"
                if official_commit
                else OFFICIAL_ARCHIVE_URL
            )
            await self._download_update_asset(
                archive_url, official_archive, timeout=600.0
            )
            official = await asyncio.to_thread(
                extract_official_items,
                official_archive,
                data_dir / "item_icons",
            )
        except Exception as exc:
            logger.warning("STALZONE item-db official download failed: %s", exc)
            return "\n".join(
                [
                    "物品库更新未完成：官方物品库下载/解压失败。",
                    f"原因：{type(exc).__name__}: {exc}",
                    f"完整图标：{full_note}",
                    "旧索引未修改，可稍后重试。",
                ]
            )
        finally:
            official_archive.unlink(missing_ok=True)
        if len(official["items"]) < 100:
            return (
                "物品库更新未完成：官方压缩包里没有足够的基础物品，"
                "可能是官方仓库目录结构变化。旧索引未修改。"
            )

        if not official_commit and isinstance(existing_payload, dict):
            official_commit = str(existing_payload.get("official_commit") or "")
        merged, stats = await asyncio.to_thread(
            build_merged_index,
            existing_payload,
            official["items"],
            overlay_payload,
            official_commit=official_commit,
        )

        # Export every item into one editable translation table.  Values
        # equal to the previous author baseline may follow a new translation;
        # differing non-empty values are user edits and are preserved.
        overrides, baseline_values, merge_stats = (
            merge_translation_overrides(
                merged.get("items", []),
                overlay_payload,
                baseline_defaults,
            )
        )
        blank_count = sum(1 for value in overrides.values() if not value)
        backup = self._backup_item_db(
            data_dir, index_path, overrides_path, baseline_path
        )
        # Write the placeholder overlay first: if it fails, the old index is
        # still intact.  Blank entries are ignored by ItemIndex until filled.
        metadata = {
            str(item.get("id") or ""): {
                "en": str(item.get("en") or ""),
                "ru": str(item.get("ru") or ""),
                "key": str(item.get("key") or ""),
            }
            for item in merged.get("items", [])
            if isinstance(item, dict) and item.get("id")
        }
        await asyncio.to_thread(
            write_overrides_jsonc, overrides_path, overrides, metadata
        )
        await asyncio.to_thread(
            write_json_atomic,
            baseline_path,
            {
                "generated_at": datetime.now(CST).isoformat(
                    timespec="seconds"
                ),
                "official_commit": official_commit,
                "defaults": baseline_values,
            },
        )
        await asyncio.to_thread(write_json_atomic, index_path, merged)

        reload_note = "物品索引已重新加载。"
        try:
            new_index = await asyncio.to_thread(
                ItemIndex,
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
                details_path=Path(__file__).with_name("item_details.json"),
            )
            self.item_index = new_index
            self._sc_item_keys.clear()
        except Exception:
            logger.exception("STALZONE item-db index reload failed")
            reload_note = "索引已写入，但重新加载失败；请重启/重载插件。"

        coverage = icon_coverage(
            {str(item.get("id") or "") for item in merged["items"]},
            self._item_db_icon_dirs(),
        )
        change_note = (
            f"物品变化：新增 {int(stats.get('new_items') or 0)}｜"
            f"字段更新 {int(stats.get('updated_items') or 0)}｜"
            f"移除/转补充 {int(stats.get('removed_items') or 0)}"
        )
        if not any(
            int(stats.get(key) or 0)
            for key in ("new_items", "updated_items", "removed_items")
        ):
            change_note = (
                "物品变化：本次提交未涉及物品条目（可能只是图标、文档或 CI 更新）"
            )
        details = [
            "STALZONE · 物品库检查/补全完成",
            self._item_db_icon_status(coverage),
            f"完整图标来源：{full_note}",
            f"官方 commit：{(current_commit or '初始')[:12]} → "
            f"{official_commit[:12]}",
            f"官方物品：{stats['official_count']} 项"
            f"｜历史补充：{stats['supplemental_count']} 项",
            change_note,
            f"汉化条目：{len(overrides)} 条，空白 {blank_count} 条",
            f"汉化文件：{overrides_path}",
            f"名称同步：作者修订 {merge_stats['updated']}｜"
            f"保留自定义 {merge_stats['preserved']}｜"
            f"新增物品 {merge_stats['new_items']}",
            "已有中文已导出；编辑任意条目后重载插件即可生效，英文本身即名称的物品可留空。",
            f"索引：{index_path}",
            f"备份：{backup}",
            reload_note,
        ]
        return "\n".join(details)

    async def _handle_version_check(self) -> str:
        try:
            release = await self._fetch_latest_release()
        except PluginUpdateError as exc:
            return f"检查更新失败：{exc}"
        latest_tag = str(release.get("tag_name") or "").strip()
        if not _version_key(latest_tag):
            return "GitHub Release 没有可识别的版本号。"
        if _version_key(latest_tag) <= _version_key(PLUGIN_VERSION):
            return f"当前已是最新版本：v{PLUGIN_VERSION}。"
        return (
            f"当前版本：v{PLUGIN_VERSION}；最新版本：{latest_tag}。"
            "可使用 /sz 更新 安装新版本。"
        )

    async def _handle_self_update(self, event: Any) -> str:
        return await self._run_self_update(event, auto=False)

    async def _run_self_update(self, event: Any, *, auto: bool = False) -> str:
        if not auto and not self._event_is_admin(event):
            return (
                "插件更新仅 AstrBot 管理员、QQ 群主或群管理员可用。"
            )
        if self._update_lock.locked():
            return "已有更新正在进行，请稍后再试。"
        if self._item_db_lock.locked():
            return "物品库检查/更新正在进行，请稍后再试。"
        async with self._update_lock:
            data_dir = self._cache_dir()
            updates_dir = data_dir / "updates"
            updates_dir.mkdir(parents=True, exist_ok=True)
            try:
                await self._update_status(event, "正在检查 GitHub 最新版本…")
                release = await self._fetch_latest_release()
                latest_tag = str(release.get("tag_name") or "").strip()
                latest_key = _version_key(latest_tag)
                current_key = _version_key(PLUGIN_VERSION)
                if not latest_key:
                    return "GitHub Release 没有可识别的版本号。"
                if latest_key <= current_key:
                    return f"当前已是最新版本：v{PLUGIN_VERSION}。"
                index_payload = await self._fetch_release_item_index(latest_tag)
                need_full, missing, reason = self._choose_update_asset(
                    index_payload
                )
                asset_name = (
                    UPDATE_ASSET_NAME if need_full else UPDATE_LIGHT_ASSET_NAME
                )
                assets = release.get("assets")
                by_name = {
                    str(asset.get("name")): asset
                    for asset in assets
                    if isinstance(asset, dict)
                } if isinstance(assets, list) else {}
                asset = by_name.get(asset_name)
                if asset is None:
                    fallback = (
                        UPDATE_LIGHT_ASSET_NAME
                        if need_full
                        else UPDATE_ASSET_NAME
                    )
                    asset = by_name.get(fallback)
                    if asset is not None:
                        asset_name = fallback
                        need_full = not need_full
                asset_url = (
                    str(asset.get("browser_download_url") or "")
                    if isinstance(asset, dict)
                    else ""
                )
                if not asset_url:
                    return (
                        f"发现新版本 {latest_tag}，但 Release 中没有 "
                        f"{UPDATE_ASSET_NAME} 或 {UPDATE_LIGHT_ASSET_NAME}，"
                        "请稍后重试或手动安装。"
                    )
                try:
                    asset_size = int(asset.get("size") or 0)
                except (TypeError, ValueError):
                    asset_size = 0
                package_label = "完整包" if need_full else "轻量包"
                if asset_size > 0:
                    package_label += f" {asset_size / 1048576:.1f} MB"
                await self._update_status(
                    event,
                    f"开始更新：v{PLUGIN_VERSION} → {latest_tag}"
                    f"（{package_label}），正在下载并安装…",
                )
                stamp = datetime.now(CST).strftime("%Y%m%d-%H%M%S")
                zip_path = updates_dir / f"update-{latest_tag}-{stamp}.zip"
                backup_root = (
                    data_dir / "update_backups" / f"{PLUGIN_VERSION}-{stamp}"
                )
                plugin_root = Path(__file__).resolve().parent
                await self._download_update_asset(asset_url, zip_path)
                await asyncio.to_thread(
                    self._backup_plugin_dir, plugin_root, backup_root
                )
                await asyncio.to_thread(self._prune_update_backups, data_dir)
                await asyncio.to_thread(
                    self._apply_update_zip,
                    zip_path,
                    plugin_root,
                    backup_root,
                    latest_tag,
                )
                zip_path.unlink(missing_ok=True)
                notify_text = (
                    f"STALZONE 插件已更新到 {latest_tag}，热重载完成。"
                    if not auto
                    else ""
                )
                scheduled = self._schedule_plugin_reload(
                    event=event,
                    notify_text=notify_text,
                )
                if auto:
                    return (
                        f"已更新到 {latest_tag}，正在热重载。"
                        if scheduled
                        else f"已更新到 {latest_tag}，请手动重载。"
                    )
                if scheduled:
                    # The post-reload message is the final confirmation.
                    return ""
                return (
                    f"更新已安装：v{PLUGIN_VERSION} → {latest_tag}"
                    f"（{package_label}），文件已覆盖。\n"
                    f"旧版本备份：{backup_root}\n"
                    "请在 AstrBot 中手动重载插件。"
                )
            except PluginUpdateError as exc:
                return f"更新未完成：{exc}"
            except Exception as exc:
                logger.exception("STALZONE self-update failed")
                return f"更新未完成：{type(exc).__name__}: {exc}"

    async def _handle_alert_setting(self, argument: str, event: Any) -> str:
        parts = str(argument or "").strip().split(maxsplit=1)
        if len(parts) < 2:
            return USAGE["alert"]
        action = parts[0].strip().lower()
        raw_groups = parts[1].strip()
        groups = []
        for token in re.split(r"[,，;；\s]+", raw_groups):
            group = self._group_number(token)
            if group and group.isdigit() and group not in groups:
                groups.append(group)
        if not groups:
            return USAGE["alert"]
        whitelist = self._group_values("emission_group_whitelist")
        existing = {self._group_number(value) for value in whitelist}
        if action in {"白名单", "whitelist", "add", "添加"}:
            for group in groups:
                if group not in existing:
                    whitelist.append(group)
                    existing.add(group)
            # Re-adding a whitelist entry must win over an old blacklist entry.
            blacklist = [
                value
                for value in self._group_values("emission_group_blacklist")
                if self._group_number(value) not in set(groups)
            ]
        elif action in {"黑名单", "blacklist", "remove", "删除", "移除"}:
            remove = set(groups)
            whitelist = [
                value
                for value in whitelist
                if self._group_number(value) not in remove
            ]
            blacklist = self._group_values("emission_group_blacklist")
        else:
            return USAGE["alert"]
        self._set_cfg("emission_group_whitelist", whitelist)
        self._set_cfg("emission_group_blacklist", blacklist)
        platform = str(
            getattr(getattr(event, "platform_meta", None), "id", "") or ""
        ).strip()
        if (
            platform
            and whitelist
            and not str(self._cfg("emission_notify_target", "") or "").strip()
        ):
            self._set_cfg(
                "emission_notify_target",
                f"{platform}:GroupMessage:{self._group_number(whitelist[0])}",
            )
        saved = self._persist_config()
        suffix = "" if saved else "（配置保存失败，重启后可能失效）"
        if action in {"白名单", "whitelist", "add", "添加"}:
            text = f"已加入风暴提醒白名单：{'、'.join(groups)}"
        else:
            text = f"已从风暴提醒白名单移除：{'、'.join(groups)}"
        text += f"。当前白名单 {len(whitelist)} 个群{suffix}"
        if not whitelist:
            text += "；白名单为空时不会轮询或发送风暴提醒"
        return text

    def _handle_set_region(self, argument: str) -> str:
        value = str(argument or "").strip().lower()
        if not value:
            return USAGE["set_region"]
        if value not in VALID_REGIONS:
            return "区服只能是 ru / eu / na / sea / nea。"
        self._set_cfg("region", value)
        saved = self._persist_config()
        suffix = "" if saved else "（配置保存失败，重启后可能失效）"
        return f"默认区服已切换为 {value.upper()}{suffix}。"

    def _handle_api_timeout(self, argument: str) -> str:
        raw = str(argument or "").strip()
        if not raw:
            return USAGE["api_timeout"]
        if raw.lower() in {"查看", "状态", "status"}:
            return (
                f"当前 API 请求超时为 {self._api_timeout():g} 秒"
                "（允许范围 5–60 秒）。"
            )
        match = re.fullmatch(
            r"(\d+(?:\.\d+)?)\s*(?:秒|s)?", raw, re.IGNORECASE
        )
        if match is None:
            return (
                "超时时间格式不正确，请填写 5–60 的数字（单位秒），"
                "例如 /sz 超时设置 30。"
            )
        value = float(match.group(1))
        if not 5.0 <= value <= 60.0:
            return (
                "API 请求超时范围是 5–60 秒，"
                "例如 /sz 超时设置 30。"
            )
        stored = round(value, 1)
        self._set_cfg("api_timeout", float(stored))
        saved = self._persist_config()
        suffix = "" if saved else "（配置保存失败，重启后可能失效）"
        return (
            f"API 请求超时已设置为 {stored:g} 秒{suffix}，"
            "下一次请求生效。"
        )

    def _auto_update_status_text(self) -> str:
        enabled = self._cfg_bool("auto_update", False)
        label = self._auto_update_time_label(
            self._cfg("auto_update_time", "")
        )
        state = "已开启" if enabled else "已关闭"
        schedule = (
            f"每天 {label}（UTC+8）"
            if label
            else "启动后检查一次，之后每 24 小时检查一次"
        )
        return f"自动更新：{state}" + chr(10) + f"定时：{schedule}"

    def _handle_auto_update(self, argument: str) -> str:
        raw = str(argument or "").strip()
        if not raw or raw.lower() in {"状态", "status"}:
            return self._auto_update_status_text()
        parts = raw.split(maxsplit=1)
        action = parts[0].strip().lower()
        rest = parts[1].strip() if len(parts) > 1 else ""
        enabled_actions = {"开启", "开", "打开", "on", "enable", "true", "1"}
        disabled_actions = {"关闭", "关", "关掉", "off", "disable", "false", "0"}
        time_actions = {"时间", "定时", "设置时间", "设置定时", "time"}
        clear_actions = {"清除时间", "清除定时", "清除", "默认时间", "clear", "reset"}
        if action in enabled_actions:
            if rest:
                parsed = self._parse_auto_update_time(rest)
                if parsed is None:
                    return "时间格式应为 HH:MM，例如 04:30。"
                self._set_cfg(
                    "auto_update_time", f"{parsed[0]:02d}:{parsed[1]:02d}"
                )
            self._set_cfg("auto_update", True)
            saved = self._persist_config()
            suffix = "" if saved else "（配置保存失败，重启后可能失效）"
            return f"自动更新已开启{suffix}。" + chr(10) + self._auto_update_status_text().splitlines()[1]
        if action in disabled_actions:
            self._set_cfg("auto_update", False)
            saved = self._persist_config()
            suffix = "" if saved else "（配置保存失败，重启后可能失效）"
            return f"自动更新已关闭{suffix}。"
        if action in time_actions or self._parse_auto_update_time(raw):
            value = rest if action in time_actions else raw
            parsed = self._parse_auto_update_time(value)
            if parsed is None:
                return "时间格式应为 HH:MM，例如 04:30。"
            self._set_cfg(
                "auto_update_time", f"{parsed[0]:02d}:{parsed[1]:02d}"
            )
            saved = self._persist_config()
            suffix = "" if saved else "（配置保存失败，重启后可能失效）"
            label = self._auto_update_time_label(
                self._cfg("auto_update_time", "")
            )
            enabled = self._cfg_bool("auto_update", False)
            return (
                f"自动更新定时已设置为每天 {label}（UTC+8）{suffix}。"
                + chr(10)
                + f"当前状态：{'已开启' if enabled else '已关闭'}"
            )
        if action in clear_actions:
            self._set_cfg("auto_update_time", "")
            saved = self._persist_config()
            suffix = "" if saved else "（配置保存失败，重启后可能失效）"
            enabled = self._cfg_bool("auto_update", False)
            return (
                f"已清除自动更新定时{suffix}；未设置时启用后会在启动时检查一次，"
                f"之后每 24 小时检查一次。"
                + chr(10)
                + f"当前状态：{'已开启' if enabled else '已关闭'}"
            )
        return USAGE["auto_update"]

    def _handle_auction_mode(self, argument: str) -> str:
        value = str(argument or "").strip().lower()
        modes = {
            "0": "aggregate",
            "聚合": "aggregate",
            "聚合显示": "aggregate",
            "aggregate": "aggregate",
            "1": "full",
            "全部": "full",
            "全部显示": "full",
            "full": "full",
        }
        if not value:
            return USAGE["auction_mode"]
        mode = modes.get(value)
        if mode is None:
            return "拍卖显示模式只能是 0/聚合 或 1/全部。"
        self._set_cfg("auction_display_mode", mode)
        saved = self._persist_config()
        suffix = "" if saved else "（配置保存失败，重启后可能失效）"
        label = "全部显示" if mode == "full" else "聚合显示"
        return f"拍卖显示模式已切换为：{label}{suffix}，下一次查询生效。"

    # --------------------------------------------------------------- commands
    @filter.command("sz")
    async def sz(self, event: AstrMessageEvent):
        """Slash form: /sz ..."""
        self._query_begin()
        try:
            async for result in self._dispatch_sz(event):
                yield result
        finally:
            self._query_end()
            self._finish_sz_event(event)

    @filter.regex(SZ_BARE_RE)
    async def sz_bare(self, event: AstrMessageEvent):
        """Prefixless form: sz ... / stalzone ..."""
        self._query_begin()
        try:
            async for result in self._dispatch_sz(event):
                yield result
        finally:
            self._query_end()
            self._finish_sz_event(event)

    async def _dispatch_sz(self, event: AstrMessageEvent):
        """查询 STALZONE 拍卖、辐射爆发、角色、战队与物品数据。"""
        if getattr(event, "_stalzone_sz_seen", False):
            return
        try:
            event._stalzone_sz_seen = True
        except Exception:
            pass
        raw_text = str(getattr(event, "message_str", "") or "")
        if not raw_text:
            # Some adapters/filters leave message_str empty; the raw message
            # object still carries the text.
            message_obj = getattr(event, "message_obj", None)
            raw_text = str(getattr(message_obj, "message_str", "") or "")
        sub, arg = parse_command(raw_text)
        if sub.isdigit():
            # Shortcut: ``sz 1`` is equivalent to ``sz 候选 1``.
            sub, arg = "candidate", sub
        if sub == "emission":
            logger.info(
                "STALZONE emission command raw=%r arg=%r", raw_text, arg
            )
        if sub == "check_version":
            yield event.plain_result(await self._handle_version_check())
            return
        if sub == "item_db":
            yield event.plain_result(await self._handle_item_db_check(event))
            return
        if sub == "emission_subscribe":
            yield self._handle_emission_subscribe(event, arg)
            return
        if sub in {"blizzard", "blizzard_confirm"}:
            yield await self._handle_blizzard(
                event, "确认" if sub == "blizzard_confirm" else arg
            )
            return
        privileged = self._event_is_admin(event)
        if sub in {"alias_add", "item_rename", "alias_remove"} and not self._event_is_name_admin(event):
            yield event.plain_result(
                "该名称管理操作仅 AstrBot 管理员、QQ 群主或群管理员可用。"
            )
            return
        if sub in {
            "alert",
            "set_region",
            "auction_mode",
            "auto_update",
            "api_timeout",
        }:
            if not privileged:
                yield event.plain_result(
                    "该指令仅 AstrBot 管理员、QQ 群主或群管理员可用。"
                )
                return
            if sub == "alert":
                result = await self._handle_alert_setting(arg, event)
            elif sub == "set_region":
                result = self._handle_set_region(arg)
            elif sub == "auto_update":
                result = self._handle_auto_update(arg)
            elif sub == "api_timeout":
                result = self._handle_api_timeout(arg)
            else:
                result = self._handle_auction_mode(arg)
            if result:
                if result == USAGE[sub]:
                    yield await self._usage_reply(event, sub)
                else:
                    yield event.plain_result(result)
            return
        if sub == "diag" and not privileged:
            yield event.plain_result(
                "该指令仅 AstrBot 管理员、QQ 群主或群管理员可用。"
            )
            return
        if sub in UPDATE_COMMANDS or (
            sub == "插件" and arg.strip().lower() in {"更新", "升级", "update"}
        ):
            result = await self._handle_self_update(event)
            if result:
                yield event.plain_result(result)
            return
        if sub:
            self._remember_notify_target(event)
        if sub and sub != "candidate":
            self._pending_choices.pop(self._choice_scope(event), None)
        if sub in {
            "auction",
            "auction_history",
            "emission",
            "appraisal",
            "player",
            "item",
            "icon",
            "clan",
            "clans",
            "operations",
            "regions",
            "balance",
            "pass",
            "arsenal",
            "roadmap",
            "effect",
            "watch",
            "watch_list",
            "watch_cancel",
            "alias_add",
            "alias_list",
            "alias_remove",
            "item_rename",
        }:
            try:
                cooldown = max(0.0, float(self._cfg("command_cooldown", 1.0) or 0))
            except (TypeError, ValueError):
                cooldown = 1.0
            now = time.monotonic()
            scope = self._choice_scope(event)
            last = self._last_command_at.get(scope, 0.0)
            if cooldown > 0 and last and now - last < cooldown:
                wait = cooldown - (now - last)
                yield event.plain_result(f"查询太频繁，请 {wait:.1f} 秒后再试。")
                return
            self._last_command_at[scope] = now
            if len(self._last_command_at) > 500:
                cutoff = now - 300
                for old_scope, stamped in list(self._last_command_at.items()):
                    if stamped < cutoff:
                        self._last_command_at.pop(old_scope, None)
                if len(self._last_command_at) > 500:
                    self._last_command_at.pop(next(iter(self._last_command_at)), None)
        if not sub or sub == "help":
            image = None
            if self._render_mode() != "text":
                try:
                    image = await self._help_image()
                except Exception:
                    logger.exception("STALZONE help image generation failed")
                    image = None
            if image is not None:
                try:
                    if AstrImage is not None:
                        encoded = await asyncio.to_thread(self._image_base64, image)
                        yield event.chain_result([AstrImage.fromBase64(encoded)])
                    else:
                        yield event.image_result(str(image))
                    return
                except Exception:
                    logger.exception(
                        "STALZONE help image send failed; falling back to text"
                    )
            yield event.plain_result(format_help(self._region(), demo=self._is_demo()))
            return

        if sub == "arsenal":
            coro = self._handle_arsenal()
        elif sub == "roadmap":
            coro = self._handle_roadmap()
        elif sub == "effect":
            if not arg:
                payload = load_json(self._effects_path, {})
                usage_text = build_effect_usage(payload) or USAGE["effect"]
                yield await self._usage_reply(event, "effect", usage_text)
                return
            coro = self._handle_effect(arg)
        elif sub == "auction":
            if not arg:
                yield await self._usage_reply(event, "auction")
                return
            coro = self._handle_auction(arg, event=event)
        elif sub == "auction_history":
            coro = self._handle_auction_history(arg, event=event)
        elif sub == "candidate":
            if not arg:
                yield await self._usage_reply(event, "candidate")
                return
            coro = self._handle_candidate(arg, event)
        elif sub == "emission":
            coro = self._handle_emission(arg)
        elif sub == "appraisal":
            if not arg:
                yield await self._usage_reply(event, "appraisal")
                return
            coro = self._handle_appraisal(arg, event=event)
        elif sub == "watch":
            if not arg:
                yield await self._usage_reply(event, "watch")
                return
            coro = self._handle_watch(event, arg)
        elif sub == "watch_list":
            coro = self._handle_watch_list(event, arg)
        elif sub == "watch_cancel":
            if not arg:
                yield await self._usage_reply(event, "watch_cancel")
                return
            coro = self._handle_watch_cancel(event, arg)
        elif sub == "player":
            if not arg:
                yield await self._usage_reply(event, "player")
                return
            coro = self._handle_profile(arg)
        elif sub == "item":
            if not arg:
                yield await self._usage_reply(event, "item")
                return
            coro = self._handle_item(arg, event=event)
        elif sub == "icon":
            if not arg:
                yield await self._usage_reply(event, "icon")
                return
            coro = self._handle_icon(arg, event=event)
        elif sub == "alias_add":
            if not arg:
                yield await self._usage_reply(event, "alias_add")
                return
            coro = self._handle_alias_add(event, arg)
        elif sub == "alias_remove":
            if not arg:
                yield await self._usage_reply(event, "alias_remove")
                return
            coro = self._handle_alias_remove(event, arg)
        elif sub == "item_rename":
            if not arg:
                yield await self._usage_reply(event, "item_rename")
                return
            coro = self._handle_item_rename(event, arg)
        elif sub == "alias_list":
            if not arg:
                yield await self._usage_reply(event, "alias_list")
                return
            coro = self._handle_alias_list(event, arg)
        elif sub == "balance":
            if not arg:
                yield await self._usage_reply(event, "balance")
                return
            coro = self._handle_balance(arg, event=event)
        elif sub == "pass":
            if not arg:
                yield await self._usage_reply(event, "pass")
                return
            coro = self._handle_pass(arg)
        elif sub == "clan":
            if not arg:
                yield await self._usage_reply(event, "clan")
                return
            coro = self._handle_clan(arg, event=event)
        elif sub == "clans":
            coro = self._handle_clans(arg)
        elif sub == "operations":
            coro = self._handle_operations(arg)
        elif sub == "regions":
            coro = self._handle_regions()
        elif sub == "diag":
            coro = self._handle_diag()
        else:
            yield event.plain_result(f"未知指令：{sub}\n使用 /sz help 查看可用指令。")
            return

        icon_url = None
        auction_view = None
        candidate_view = None
        emission_view = None
        item_meta = None
        profile_view = None
        notice_view = None
        diag_view = None
        pass_view = None
        arsenal_view = None
        appraisal_view = None
        watch_list_view = None
        watch_created_view = None
        watch_action_view = None
        roadmap_view = None
        effect_view = None
        faction = None
        render_sub = sub
        try:
            async with self._api_gate():
                result = await coro
            if isinstance(result, PluginReply):
                text = result.text
                icon_url = result.icon_url
                auction_view = result.auction_view
                candidate_view = result.candidate_view
                emission_view = result.emission_view
                item_meta = result.item_meta
                profile_view = result.profile_view
                notice_view = result.notice_view
                diag_view = result.diag_view
                pass_view = result.pass_view
                arsenal_view = result.arsenal_view
                appraisal_view = result.appraisal_view
                watch_list_view = result.watch_list_view
                watch_created_view = result.watch_created_view
                watch_action_view = result.watch_action_view
                roadmap_view = result.roadmap_view
                effect_view = result.effect_view
                faction = result.faction
                if result.sub:
                    render_sub = result.sub
            else:
                text = result
                icon_url = None
        except StalzoneAPIError as exc:
            # Technical detail goes to the log; QQ gets a safe service card.
            logger.warning("STALZONE query failed (%s): %s", exc.__class__.__name__, exc)
            text = exc.user_message
            notice_view = {
                "error": True,
                "kind_label": "查询服务",
                "query": self._display_query(arg or sub),
                "region": self._region().upper(),
                "now": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
                "note": exc.user_message,
                "headline": "这次查询没有完成",
                "hint": "请稍后重新发送查询；连续失败请等待约 30 秒。",
                "accent": "#FFB454",
                "footer": "STALZONE · 服务提示",
            }
            render_sub = "notice"
        except Exception:
            logger.exception("Unexpected STALZONE plugin error")
            text = "查询失败，请稍后再试。"

        if not text:
            return
        if render_sub in USAGE and text == USAGE[render_sub]:
            yield await self._usage_reply(event, render_sub)
            return
        image = await self._render_image(
            text,
            render_sub,
            icon_url,
            auction_view,
            candidate_view,
            emission_view,
            item_meta,
            profile_view,
            faction,
            notice_view,
            diag_view,
            pass_view,
            arsenal_view,
            appraisal_view,
            watch_list_view,
            watch_created_view,
            watch_action_view,
            roadmap_view,
            effect_view,
        )
        if image is not None:
            try:
                # Sending base64 avoids Docker/NapCat file-path sharing issues.
                if AstrImage is not None:
                    encoded = await asyncio.to_thread(self._image_base64, image)
                    yield event.chain_result([AstrImage.fromBase64(encoded)])
                else:
                    yield event.image_result(str(image))
                return
            except Exception:
                logger.exception("STALZONE image send failed; trying image_result")
                try:
                    yield event.image_result(str(image))
                    return
                except Exception:
                    logger.exception("STALZONE image_result failed; falling back to text")
        yield event.plain_result(text)

    # --------------------------------------------------------------- handlers
    async def _fetch_sc_core_history_page(
        self,
        item_id: str,
        region: str,
        page: int,
        quality: int | None = None,
    ) -> dict[str, Any] | None:
        """Walk SC CORE's own cursor to the requested 200-row page."""
        if not self._cfg("sc_core_fallback", True):
            return None
        if page < 1 or page > 20:
            return None
        region = str(region or "").lower()
        cache_key = (region, item_id)
        try:
            async with ScCoreClient(region) as client:
                item_key = self._sc_item_keys.get(cache_key)
                if not item_key:
                    item_key = await client.find_item_key(item_id)
                    if not item_key:
                        return None
                    self._sc_item_keys[cache_key] = item_key
                cursor: str | None = None
                total = 0
                selected: list[dict[str, Any]] = []
                for index in range(1, page + 1):
                    payload = await client.get_history(
                        item_key,
                        before=cursor,
                        limit=200,
                        quality=quality,
                    )
                    status = payload.get("history_status")
                    if isinstance(status, dict):
                        try:
                            total = int(status.get("event_count") or total)
                        except (TypeError, ValueError):
                            total = total
                    events = payload.get("events")
                    events = (
                        [event for event in events if isinstance(event, dict)]
                        if isinstance(events, list)
                        else []
                    )
                    if not events:
                        return None
                    page_entries: list[dict[str, Any]] = []
                    oldest: datetime | None = None
                    for event in events:
                        timestamp = parse_auction_time(event.get("event_time"))
                        if timestamp is None:
                            continue
                        if oldest is None or timestamp < oldest:
                            oldest = timestamp
                        page_entries.append(
                            {
                                "time": event.get("event_time"),
                                "price": event.get("price"),
                                "amount": event.get("amount"),
                                "additional": event.get("additional") or {},
                            }
                        )
                    if not page_entries:
                        return None
                    if index == page:
                        selected = page_entries
                        break
                    if oldest is None:
                        return None
                    next_cursor = oldest.strftime("%Y-%m-%dT%H:%M:%SZ")
                    if next_cursor == cursor:
                        return None
                    cursor = next_cursor
                if not selected:
                    return None
                selected.sort(
                    key=lambda entry: parse_auction_time(entry.get("time"))
                    or datetime.min.replace(tzinfo=timezone.utc),
                    reverse=True,
                )
                return {
                    "prices": selected,
                    "total": total or ((page - 1) * 200 + len(selected)),
                    "source": "sc_core",
                }
        except Exception as exc:
            logger.warning(
                "STALZONE SC CORE history page failed for %s: %s",
                item_id,
                exc,
            )
            return None

    async def _fetch_lunar_auction_history(
        self, item_id: str, region: str, limit: int = 200
    ) -> dict[str, Any] | None:
        """Public Lunar fallback for items whose official history is empty."""
        if not item_id:
            return None
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(10.0, connect=5.0),
                follow_redirects=True,
                headers={
                    "User-Agent": f"astrbot-plugin-stalzone/{PLUGIN_VERSION}",
                    "Accept": "application/json",
                },
            ) as client:
                response = None
                for attempt in range(3):
                    try:
                        response = await client.get(
                            "https://lunar-zone.com/web-api/auction/live/history",
                            params={
                                "item": item_id,
                                "region": region,
                                "limit": str(max(1, min(limit, 200))),
                            },
                        )
                    except (httpx.RequestError, asyncio.TimeoutError):
                        if attempt < 2:
                            await asyncio.sleep(0.4 * (attempt + 1))
                            continue
                        raise
                    if response.status_code == 200:
                        break
                    if (
                        response.status_code in {429, 500, 502, 503, 504}
                        and attempt < 2
                    ):
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue
                    return None
            if response is None or response.status_code != 200:
                return None
            payload = response.json()
            return payload if isinstance(payload, dict) else None
        except Exception as exc:
            logger.warning(
                "STALZONE Lunar auction history fallback failed for %s: %s",
                item_id,
                exc,
            )
            return None

    async def _handle_auction_history(
        self,
        argument: str,
        *,
        event: Any = None,
        page_override: int | None = None,
        region: str | None = None,
    ) -> str | PluginReply:
        item_query, region_suffix = _split_region_suffix(argument)
        region = region or region_suffix
        item_query, page, quality_filter = parse_auction_history_query(item_query)
        if page_override is not None:
            page = page_override
        if not item_query:
            return USAGE["auction_history"]
        if page is not None and page < 1:
            return "页码从 1 开始，例如：/sz 拍卖历史 KS-12 1"
        if page is not None and page > 10000:
            return "页码过大，请使用更小的页码。"

        item, matches = await asyncio.to_thread(self._resolve_item, item_query)
        if not item and matches:
            candidates = [self._decorate(candidate) for candidate in matches]
            self._remember_choice(
                event,
                "auction_history",
                item_query,
                candidates,
                count=page,
                region=region,
            )
            text = format_item_candidates(item_query, candidates)
            if len(candidates) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_item_candidate_view(item_query, candidates),
                sub="candidates",
            )
        if not item:
            return self._not_found(
                "auction",
                item_query,
                note=(
                    "没有找到该物品，无法浏览拍卖历史；"
                    "请检查物品名/ID，或先查看候选。"
                ),
            )

        item_id = str(item.get("id") or "")
        auction_item_id = _auction_item_id(item)
        label = display_name(item)
        non_artifact = not str(item.get("cat") or "").startswith("artefact")
        item_color = (
            item_rank_color(item.get("color"))
            if non_artifact
            else None
        )
        page_size = 200
        page_value = page or 1
        offset = (page_value - 1) * page_size
        payload: dict[str, Any] | None = None
        prices: list[dict[str, Any]] = []
        total = 0
        client = self._make_client(region) if region else self._make_client()
        async with client as client:
            region = client.region
            if page is None:
                raw = await client.get_auction_history(
                    auction_item_id, limit=page_size, offset=0
                )
                payload = raw if isinstance(raw, dict) else {}
                prices = (
                    [
                        entry
                        for entry in payload.get("prices", [])
                        if isinstance(entry, dict)
                    ]
                    if payload
                    else []
                )
                try:
                    total = int(payload.get("total") or 0)
                except (TypeError, ValueError):
                    total = 0
                if quality_filter is not None:
                    prices = [
                        entry
                        for entry in prices
                        if auction_quality_of(entry) == quality_filter
                    ]
                    total = len(prices)
                    payload = {
                        "prices": prices,
                        "total": total,
                        "source": "official",
                    }
            else:
                payload = await self._fetch_sc_core_history_page(
                    auction_item_id, region, page, quality_filter
                )
                if payload:
                    prices = list(payload.get("prices") or [])
                    try:
                        total = int(payload.get("total") or 0)
                    except (TypeError, ValueError):
                        total = 0
        if payload is None:
            note = (
                f"第 {page} 页需要读取 SC CORE 第三方存档，"
                "当前第三方存档不可用。不带页码时仍可查询官方最近 200 条。"
            )
            empty_view = build_empty_auction_view(
                item_id,
                label,
                region,
                note=note,
            )
            return PluginReply(
                format_auction_text(empty_view),
                icon_url=item.get("icon"),
                auction_view=empty_view,
                sub="auction",
            )
        if total <= 0:
            total = offset + len(prices)
        max_page = max(1, (total + page_size - 1) // page_size)
        if not prices:
            quality_short = (
                QUALITY_NAMES.get(quality_filter, ("", ""))[1]
                if quality_filter is not None
                else ""
            )
            if page is None:
                note = (
                    f"官方最近 200 条中没有符合品质「{quality_short}」的成交记录。"
                    if quality_filter is not None
                    else "该物品暂无成交记录。"
                )
            elif quality_filter is not None:
                note = (
                    f"第 {page} 页没有符合品质「{quality_short}」的成交记录。"
                )
            else:
                note = (
                    f"第 {page} 页没有更多成交记录；共 {total} 条，"
                    f"最多第 {max_page} 页。"
                    if total
                    else "该物品暂无成交记录。"
                )
            empty_view = build_empty_auction_view(
                item_id,
                label,
                region,
                note=note,
            )
            return PluginReply(
                format_auction_text(empty_view),
                icon_url=item.get("icon"),
                auction_view=empty_view,
                sub="auction",
            )

        view = build_auction_view(
            item_id,
            {},
            payload,
            region,
            item_label=label,
            history_limit=page_size,
            non_artifact=non_artifact,
            item_color=item_color,
            quality_filter=quality_filter,
            history_page=page,
            history_page_size=page_size,
            history_total=total,
            history_official=page is None,
        )
        if view is None:
            return "该页没有可显示的成交记录。"
        if quality_filter is not None:
            view["history_filter_label"] = QUALITY_NAMES.get(
                quality_filter, ("", "")
            )[1]
        return PluginReply(
            format_auction_text(view),
            icon_url=item.get("icon"),
            auction_view=view,
            sub="auction",
        )

    async def _handle_auction(
        self,
        item_query: str,
        *,
        event: Any = None,
        parsed: tuple[str, int | None, Any, int | None, str | None] | None = None,
        region: str | None = None,
    ) -> str | PluginReply:
        if parsed is None:
            item_query, region_suffix = _split_region_suffix(item_query)
            region = region or region_suffix
            try:
                (
                    item_query,
                    quality_filter,
                    before_date,
                    history_count,
                    affix_filter,
                ) = parse_auction_query(item_query)
            except ValueError as exc:
                return str(exc)
        else:
            (
                item_query,
                quality_filter,
                before_date,
                history_count,
                affix_filter,
            ) = parsed
        before = auction_day_cutoff(before_date) if before_date is not None else None
        item, matches = await asyncio.to_thread(self._resolve_item, item_query)
        icon_url = None
        non_artifact = False
        item_color = None
        module_mode = False
        per_quality_recent = False
        if item:
            item_id = item["id"]
            auction_item_id = _auction_item_id(item)
            label = display_name(item)
            icon_url = item.get("icon")
            item_color = item.get("color")
            non_artifact = not str(item.get("cat") or "").startswith("artefact")
            module_mode = item_id == MODULE_ITEM_ID
            per_quality_recent = item_id == MODULE_CORE_ITEM_ID
            if module_mode:
                non_artifact = True
        elif matches:
            candidates = [self._decorate(candidate) for candidate in matches]
            self._remember_choice(
                event,
                "auction",
                item_query,
                candidates,
                quality=quality_filter,
                before=before_date,
                count=history_count,
                affix=affix_filter,
                region=region,
            )
            text = format_item_candidates(item_query, candidates)
            if len(candidates) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_item_candidate_view(item_query, candidates),
                sub="candidates",
            )
        else:
            # The auction endpoint is not the source of truth for catalog
            # existence. If the item is absent from the local catalog, show
            # the item-not-found card instead of blaming the auction query.
            return self._not_found(
                "item",
                item_query,
                region="全服",
                note="物品库中不存在该物品，无法查询拍卖。请确认物品名或 ID。",
            )
        item_name_color = (
            item_rank_color(item_color) if non_artifact else None
        )
        if non_artifact and not module_mode and not per_quality_recent:
            quality_filter = None
        full_display = str(
            self._cfg("auction_display_mode", "aggregate")
        ).strip().lower() in {"full", "all", "全部显示", "全部渲染"}
        short_label = (label or item_id).split(" / ", 1)[0].strip()

        client = self._make_client(region) if region else self._make_client()
        async with client as client:
            errors: list[Exception] = []
            unavailable = False
            if before is not None:
                # A dated query is historical only; current lots would be noise.
                if history_count is not None:
                    fetch_limit = history_count
                elif per_quality_recent:
                    # Three rows per quality; keep enough headroom for six
                    # quality groups when walking back to the requested date.
                    fetch_limit = 10 if quality_filter is not None else 20
                elif non_artifact:
                    fetch_limit = 10
                elif quality_filter is not None:
                    fetch_limit = 20
                else:
                    fetch_limit = 5
                history_payload, page_errors = await self._fetch_dated_history(
                    client,
                    auction_item_id,
                    before=before,
                    quality_filter=quality_filter,
                    limit=fetch_limit,
                    non_artifact=non_artifact,
                )
                errors.extend(page_errors)
                official_prices = (
                    history_payload.get("prices")
                    if isinstance(history_payload.get("prices"), list)
                    else []
                )
                if (
                    self._cfg("sc_core_fallback", True)
                    and (history_payload.get("window_exhausted") or not official_prices)
                ):
                    sc_payload, sc_errors = await self._fetch_sc_core_history(
                        auction_item_id,
                        client.region,
                        before=before,
                        quality_filter=quality_filter,
                        limit=fetch_limit,
                        non_artifact=non_artifact,
                    )
                    if sc_payload and sc_payload.get("prices"):
                        merged = list(official_prices)
                        seen = {
                            (entry.get("time"), entry.get("price"), entry.get("amount"))
                            for entry in merged
                            if isinstance(entry, dict)
                        }
                        for entry in sc_payload["prices"]:
                            key = (
                                entry.get("time"),
                                entry.get("price"),
                                entry.get("amount"),
                            )
                            if key in seen:
                                continue
                            seen.add(key)
                            merged.append(entry)
                        history_payload = {
                            "total": len(merged),
                            "prices": merged,
                            "source": "official+sc_core" if official_prices else "sc_core",
                            "window_exhausted": sc_payload.get("window_exhausted", False),
                        }
                        errors = []
                    elif sc_payload and sc_payload.get("coverage_from"):
                        history_payload["sc_coverage_from"] = sc_payload["coverage_from"]
                        history_payload["sc_coverage_to"] = sc_payload.get("coverage_to")
                    elif sc_errors:
                        errors.extend(sc_errors)
                lots_payload: dict[str, Any] = {}
            else:
                cache_key = f"auction:{client.region}:{auction_item_id}"
                cached = self._cache_get(cache_key)
                if isinstance(cached, tuple) and len(cached) == 2:
                    lots_payload, history_payload = cached
                    errors = []
                else:
                    # Fetch concurrently; one failed side should not hide the other.
                    history_fetch_limit = 100
                    if per_quality_recent:
                        history_fetch_limit = (
                            10 if quality_filter is not None else 30
                        )
                    elif module_mode:
                        history_fetch_limit = 30
                    results = await asyncio.gather(
                        client.get_auction_lots(
                            auction_item_id,
                            limit=(
                                200
                                if (
                                    module_mode
                                    or full_display
                                    or (
                                        per_quality_recent
                                        and quality_filter is not None
                                    )
                                )
                                else 100
                            ),
                        ),
                        client.get_auction_history(
                            auction_item_id, limit=history_fetch_limit
                        ),
                        return_exceptions=True,
                    )
                    lots, history = results
                    errors = [value for value in results if isinstance(value, Exception)]
                    if len(errors) == 2:
                        if all(isinstance(error, (BadRequestError, NotFoundError)) for error in errors):
                            # Some catalog items (devices, quest items, etc.)
                            # are not marketable. Treat a consistent API 400 as
                            # an empty auction result rather than “参数无效”.
                            lots_payload, history_payload = {}, {}
                            errors = []
                            unavailable = True
                        else:
                            raise errors[0]
                    if errors:
                        logger.warning(
                            "STALZONE auction partial failure for %s: %s",
                            item_id,
                            errors[0],
                        )
                    lots_payload = lots if isinstance(lots, dict) else {}
                    history_payload = history if isinstance(history, dict) else {}
                    if not (
                        isinstance(history_payload.get("prices"), list)
                        and history_payload.get("prices")
                    ):
                        lunar_payload = await self._fetch_lunar_auction_history(
                            auction_item_id, client.region, limit=200
                        )
                        lunar_prices = (
                            lunar_payload.get("prices")
                            if isinstance(lunar_payload, dict)
                            else None
                        )
                        if isinstance(lunar_prices, list) and lunar_prices:
                            history_payload = {
                                "total": lunar_payload.get("total")
                                or len(lunar_prices),
                                "prices": lunar_prices,
                                "source": "lunar",
                            }
                            logger.info(
                                "STALZONE auction history via Lunar fallback: %s",
                                item_id,
                            )
                    if not errors and not unavailable:
                        self._cache_set(
                            cache_key,
                            (lots_payload, history_payload),
                            20.0,
                        )
            view = build_auction_view(
                item_id,
                lots_payload,
                history_payload,
                client.region,
                item_label=label,
                quality_filter=quality_filter,
                before=before,
                history_limit=history_count,
                non_artifact=non_artifact,
                item_color=item_name_color,
                module_mode=module_mode,
                affix_filter=affix_filter,
                per_quality_recent=per_quality_recent,
                full_display=full_display,
            )
            text = format_auction_text(view)
            empty_view = None
            if view is None:
                filtered = module_mode and (
                    quality_filter is not None or affix_filter
                )
                note = (
                    "该物品当前无法通过官方拍卖接口查询，可能不支持拍卖查询或不可交易。"
                    if unavailable
                    else (
                        "没有符合当前品质/词条筛选的在售或成交记录。"
                        if filtered
                        else ""
                    )
                )
                if before_date is not None:
                    text = (
                        f"截至 {before_date.year}/{before_date.month}/{before_date.day} "
                        f"未查到关于「{short_label}」的成交记录。"
                    )
                    if history_payload.get("window_exhausted"):
                        coverage = str(history_payload.get("sc_coverage_from") or "")
                        if history_payload.get("repeated_page"):
                            note = (
                                "官方成交历史接口只返回最近一页（约 200 条），无法继续翻页。"
                            )
                            if coverage:
                                note += (
                                    f" SC CORE 存档覆盖自 {coverage[:10]}，"
                                    "该日期之前没有可用数据。"
                                )
                        else:
                            note = (
                                f"已检查最近 {history_payload.get('scanned', 0)} 条成交，"
                                "仍未到达该日期；官方可查历史范围可能更短。"
                            )
                            if coverage:
                                note += f"；SC CORE 存档覆盖自 {coverage[:10]}"
                        text += "\n" + note
                else:
                    text = (
                        f"未查到关于「{short_label}」符合筛选条件的成交记录。"
                        if filtered
                        else f"未查到关于「{short_label}」的成交记录。"
                    )
                if unavailable:
                    note = "该物品当前无法通过官方拍卖接口查询，可能不支持拍卖查询或不可交易。"
                    text = f"「{short_label}」暂不支持拍卖查询（可能不可交易）。"
                empty_view = build_empty_auction_view(
                    item_id,
                    label,
                    client.region,
                    quality_filter=quality_filter,
                    before=before,
                    note=note,
                    unsupported=unavailable,
                )
            if errors:
                text += "\n（注：在售或成交的部分数据获取失败，以上为可用部分。）"
            return PluginReply(
                text,
                icon_url=icon_url,
                auction_view=view or empty_view,
            )

    async def _fetch_dated_history(
        self,
        client: StalzoneAPIClient,
        item_id: str,
        *,
        before: datetime,
        quality_filter: int | None,
        limit: int,
        non_artifact: bool = False,
    ) -> tuple[dict[str, Any], list[Exception]]:
        """Walk history in 200-entry pages until the date and count are met.

        The endpoint is newest-first.  Walking sequentially avoids relying on
        large offsets and stops as soon as enough records on/before the cutoff
        are collected, so recent dates usually need only one or two pages.
        """
        page_size = 200
        max_pages = 40
        max_records = 4000
        fallback_used = False
        errors: list[Exception] = []
        entries: list[dict[str, Any]] = []
        seen: set[tuple[Any, ...]] = set()
        matching = 0
        valid = 0
        scanned = 0
        target = max(1, min(limit, 200))
        offset = 0
        previous_signature: tuple[Any, ...] | None = None
        reached_cutoff = False
        repeated_page = False

        for _page in range(max_pages):
            try:
                payload = await client.get_auction_history(
                    item_id, limit=page_size, offset=offset
                )
            except Exception as exc:
                if page_size == 200 and not fallback_used:
                    fallback_used = True
                    page_size = 100
                    continue
                errors.append(exc)
                break
            prices = (
                [
                    entry
                    for entry in (payload.get("prices") or [])
                    if isinstance(entry, dict)
                ]
                if isinstance(payload, dict)
                else []
            )
            if not prices:
                break
            scanned += len(prices)
            signature = tuple(
                (entry.get("time"), entry.get("price"), entry.get("amount"))
                for entry in prices
            )
            if signature == previous_signature:
                if page_size == 200 and not fallback_used:
                    # A few deployments mishandle 200-item history pages;
                    # retry the same offset with a 100-item page.
                    fallback_used = True
                    page_size = 100
                    continue
                repeated_page = True
                logger.warning(
                    "STALZONE dated auction repeated page for %s at offset %s",
                    item_id,
                    offset,
                )
                break
            previous_signature = signature

            for entry in prices:
                timestamp = parse_auction_time(entry.get("time"))
                if timestamp is None:
                    continue
                if timestamp <= before:
                    reached_cutoff = True
                else:
                    continue
                key = (entry.get("time"), entry.get("price"), entry.get("amount"))
                if key in seen:
                    continue
                seen.add(key)
                entries.append(entry)
                valid += 1
                if (
                    quality_filter is None
                    or auction_quality_of(entry) == quality_filter
                ):
                    matching += 1

            if quality_filter is not None:
                if matching >= target:
                    break
            elif non_artifact:
                if valid >= target:
                    break
            elif valid >= 30:
                break
            if scanned >= max_records:
                break
            offset += len(prices)

        exhausted = bool(scanned) and not reached_cutoff
        if errors:
            logger.warning(
                "STALZONE dated auction page failure for %s: %s",
                item_id,
                errors[0],
            )
        return {
            "total": len(entries),
            "prices": entries,
            "scanned": scanned,
            "window_exhausted": exhausted,
            "repeated_page": repeated_page,
        }, errors

    async def _fetch_sc_core_history(
        self,
        item_id: str,
        region: str,
        *,
        before: datetime,
        quality_filter: int | None,
        limit: int,
        non_artifact: bool,
    ) -> tuple[dict[str, Any] | None, list[Exception]]:
        """Fill older sales from SC CORE when official pagination stalls."""
        if not self._cfg("sc_core_fallback", True):
            return None, []
        region = str(region or "").lower()
        cache_key = (region, item_id)
        target = max(1, min(limit, 200))
        entries: list[dict[str, Any]] = []
        seen: set[tuple[Any, ...]] = set()
        valid = 0
        matching = 0
        scanned = 0
        reached_cutoff = False
        cursor: str | None = None
        coverage_from: str | None = None
        coverage_to: str | None = None
        try:
            async with ScCoreClient(region) as client:
                item_key = self._sc_item_keys.get(cache_key)
                if not item_key:
                    item_key = await client.find_item_key(item_id)
                    if not item_key:
                        return None, []
                    self._sc_item_keys[cache_key] = item_key
                    if len(self._sc_item_keys) > 4096:
                        self._sc_item_keys.pop(next(iter(self._sc_item_keys)), None)
                for _page in range(20):
                    page = await client.get_history(
                        item_key,
                        before=cursor,
                        limit=200,
                        quality=quality_filter,
                    )
                    status = page.get("history_status")
                    if isinstance(status, dict):
                        coverage_from = coverage_from or status.get("first_event_ts")
                        coverage_to = coverage_to or status.get("last_event_ts")
                    events = page.get("events")
                    events = (
                        [event for event in events if isinstance(event, dict)]
                        if isinstance(events, list)
                        else []
                    )
                    if not events:
                        break
                    scanned += len(events)
                    page_oldest: datetime | None = None
                    for event in events:
                        timestamp = parse_auction_time(event.get("event_time"))
                        if timestamp is None:
                            continue
                        if page_oldest is None or timestamp < page_oldest:
                            page_oldest = timestamp
                        if timestamp > before:
                            continue
                        reached_cutoff = True
                        entry = {
                            "time": event.get("event_time"),
                            "price": event.get("price"),
                            "amount": event.get("amount"),
                            "additional": event.get("additional") or {},
                        }
                        key = (entry["time"], entry["price"], entry["amount"])
                        if key in seen:
                            continue
                        seen.add(key)
                        entries.append(entry)
                        valid += 1
                        matching += 1
                    if quality_filter is not None:
                        if matching >= target:
                            break
                    elif non_artifact:
                        if valid >= target:
                            break
                    elif valid >= 30:
                        break
                    if page_oldest is None or scanned >= 4000:
                        break
                    next_cursor = page_oldest.strftime("%Y-%m-%dT%H:%M:%SZ")
                    if next_cursor == cursor:
                        break
                    cursor = next_cursor
        except Exception as exc:
            logger.warning(
                "STALZONE SC CORE fallback failed for %s: %s",
                item_id,
                exc,
            )
            return None, [exc]
        if not entries and not coverage_from:
            return None, []
        return {
            "total": len(entries),
            "prices": entries,
            "scanned": scanned,
            "window_exhausted": not reached_cutoff,
            "source": "sc_core" if entries else "",
            "coverage_from": coverage_from,
            "coverage_to": coverage_to,
        }, []

    async def _handle_emission(self, argument: str = "") -> str | PluginReply:
        token = _clean_region_argument(argument)
        if token and token not in VALID_REGIONS:
            # The only optional argument is a region. Clients may echo the
            # subcommand and models may hallucinate a value, so a non-region
            # token must not block the query with the usage card; fall back
            # to the configured default region instead.
            logger.info("STALZONE emission ignored non-region argument %r", token)
            token = ""
        region = token or None
        client_factory = self._make_client
        client = client_factory(region=region) if region else client_factory()
        async with client as client:
            if region:
                client.region = region
            cache_key = f"emission:{client.region}"
            payload = self._cache_get(cache_key)
            if payload is None:
                payload = await client.get_emission()
                self._cache_set(cache_key, payload, 10.0)
            view = build_emission_view(payload, client.region)
            return PluginReply(
                format_emission(payload, client.region, view=view),
                emission_view=view,
                sub="emission",
            )

    async def _handle_appraisal(
        self,
        argument: str,
        *,
        event: Any = None,
        quality_filter: int | None = None,
        level_filter: int | None = None,
    ) -> str | PluginReply:
        query = str(argument or "").strip()
        if quality_filter is None and level_filter is None:
            query, quality_filter, level_filter = parse_appraisal_query(query)
        if not query:
            return USAGE["appraisal"]
        if quality_filter is None:
            return USAGE["appraisal"]
        item, matches = await asyncio.to_thread(self._resolve_item, query)
        if item is None:
            if matches:
                candidates = [
                    self._decorate(candidate) for candidate in matches
                ]
                self._remember_choice(
                    event,
                    "appraisal",
                    query,
                    candidates,
                    quality=quality_filter,
                    level=level_filter,
                )
                text = format_item_candidates(query, candidates)
                if len(candidates) <= 1:
                    return text
                return PluginReply(
                    text,
                    candidate_view=build_item_candidate_view(query, candidates),
                    sub="candidates",
                )
            return self._not_found(
                "item",
                query,
                note="未找到该神器；估价目前只支持神器，可先发送 /sz 物品 <名称> 查看候选。",
            )
        if not str(item.get("cat") or "").startswith("artefact"):
            return (
                f"{display_name(item)} 不是神器。\n"
                "估价目前只支持神器，其他物品暂不提供。"
            )

        item_id = str(item["id"])
        region = self._region()
        history_key = f"appraisal-history:{region}:{item_id}"
        lots_key = f"appraisal-lots:{region}:{item_id}"
        sc_key = f"appraisal-sc:{region}:{item_id}:{quality_filter}"
        history_payload = self._cache_get(history_key)
        lots_payload = self._cache_get(lots_key)
        sc_enabled = bool(self._cfg("sc_core_fallback", True)) and (
            quality_filter is not None
        )
        sc_payload = None
        history_error: Exception | None = None
        lots_error: Exception | None = None
        sc_error: Exception | None = None
        sc_attempted = False
        sc_skipped = False

        async with self._make_client() as client:
            async def fetch_history() -> dict[str, Any]:
                return await client.get_auction_history(item_id, limit=200)

            async def fetch_lots() -> dict[str, Any]:
                return await client.get_auction_lots(item_id, limit=200)

            results = await asyncio.gather(
                fetch_history() if history_payload is None else _noop(),
                fetch_lots() if lots_payload is None else _noop(),
                return_exceptions=True,
            )
        if history_payload is None:
            if isinstance(results[0], Exception):
                history_error = results[0]
            elif isinstance(results[0], dict):
                history_payload = results[0]
                self._cache_set(history_key, history_payload, 30.0)
        if lots_payload is None:
            if isinstance(results[1], Exception):
                lots_error = results[1]
            elif isinstance(results[1], dict):
                lots_payload = results[1]
                self._cache_set(lots_key, lots_payload, 20.0)

        official_sample_count = _appraisal_official_sample_count(
            history_payload, quality_filter, level_filter
        )
        sc_needed = (
            sc_enabled
            and official_sample_count < APPRAISAL_SC_MERGE_THRESHOLD
        )
        if sc_needed:
            sc_attempted = True
            sc_payload = self._cache_get(sc_key)
            if sc_payload is None:
                try:
                    sc_payload = await self._fetch_sc_core_history_page(
                        item_id, region, 1, quality_filter
                    )
                except Exception as exc:
                    sc_error = exc
                if isinstance(sc_payload, dict):
                    self._cache_set(sc_key, sc_payload, 60.0)
        elif sc_enabled:
            sc_skipped = True

        official_prices = (
            list(history_payload.get("prices") or [])
            if isinstance(history_payload, dict)
            else []
        )
        sc_prices = (
            list(sc_payload.get("prices") or [])
            if isinstance(sc_payload, dict)
            else []
        )
        merged_prices, extra_added = _merge_appraisal_history_entries(
            official_prices, sc_prices
        )
        if merged_prices:
            source = "official"
            if extra_added:
                source = "official+sc_core" if official_prices else "sc_core"
            history_payload = {
                **(history_payload if isinstance(history_payload, dict) else {}),
                "prices": merged_prices,
                "total": len(merged_prices),
                "source": source,
            }

        if history_error is not None:
            logger.warning(
                "STALZONE appraisal history failed for %s: %s",
                item_id,
                history_error,
            )
        if lots_error is not None:
            logger.warning(
                "STALZONE appraisal lots failed for %s: %s",
                item_id,
                lots_error,
            )
        if sc_error is not None:
            logger.warning(
                "STALZONE appraisal SC CORE history failed for %s: %s",
                item_id,
                sc_error,
            )
        if (
            history_error is not None
            and lots_error is not None
            and not merged_prices
        ):
            return PluginReply(
                "估价服务暂时不可用，请稍后重试。",
                notice_view={
                    "error": True,
                    "kind_label": "神器估价",
                    "query": query,
                    "region": region.upper(),
                    "now": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
                    "note": "官方拍卖成交和在售接口都没有返回数据。",
                    "headline": "这次估价没有完成",
                    "hint": "请稍后重新发送 /sz 估价；连续失败请等待约 30 秒。",
                    "accent": "#FFB454",
                    "footer": "STALZONE · 服务提示",
                },
                sub="notice",
            )

        view = await asyncio.to_thread(
            build_appraisal_view,
            item,
            history_payload,
            lots_payload,
            region,
            quality_filter=quality_filter,
            level_filter=level_filter,
        )
        notes = list(view.get("notes") or [])
        if sc_skipped:
            notes.insert(
                0,
                f"官方该品质/等级样本 {official_sample_count} 条，"
                f"已达合并阈值 {APPRAISAL_SC_MERGE_THRESHOLD}，"
                "未调用第三方存档。",
            )
        elif sc_attempted:
            if sc_error is not None:
                notes.insert(
                    0,
                    "第三方存档暂不可用，本次仅按官方最近 200 条统计。",
                )
            elif extra_added:
                notes.insert(
                    0,
                    f"已合并第三方存档 {extra_added} 条额外成交（与官方去重）。",
                )
            elif sc_prices:
                notes.insert(
                    0,
                    "第三方存档成交与官方记录重复，已去重。",
                )
            else:
                notes.insert(
                    0,
                    "第三方存档暂无额外成交，本次按官方最近 200 条统计。",
                )
        if history_error is not None:
            if merged_prices:
                notes.insert(
                    0,
                    "官方成交历史暂时不可用，本次使用第三方存档成交。",
                )
            else:
                notes.insert(0, "成交历史暂时不可用，本次只参考当前在售。")
        if lots_error is not None:
            notes.insert(0, "在售数据暂时不可用，本次只参考历史成交。")
        view["notes"] = notes
        return PluginReply(
            format_appraisal_text(view),
            icon_url=item.get("icon"),
            appraisal_view=view,
            sub="appraisal",
            item_meta=self._decorate(item),
        )

    async def _handle_profile(self, name_or_uuid: str) -> str:
        value, region = _split_region_suffix(name_or_uuid)
        if not value:
            return USAGE["player"]
        client_factory = self._make_client
        client = client_factory(region=region) if region else client_factory()
        async with client as client:
            target_region = region or client.region
            # Keep the rendered region, Lunar/HQ links and the request path on
            # the same value even if a cached client instance had another default.
            client.region = target_region
            logger.info(
                "STALZONE profile request: region=%s character=%r",
                target_region,
                value,
            )
            if UUID_RE.match(value):
                try:
                    payload = await client.get_profile_by_uuid(
                        value, region=target_region
                    )
                except NotFoundError:
                    return self._not_found(
                        "player",
                        value,
                        region=target_region,
                        note=(
                            "未找到该 UUID 对应的角色。请检查 UUID 与区服，"
                            "或改用角色名查询。"
                        ),
                    )
            else:
                try:
                    payload = await client.get_profile(value, region=target_region)
                except NotFoundError:
                    return self._not_found(
                        "player",
                        value,
                        region=target_region,
                        note=(
                            f"请检查角色名拼写，或确认该角色是否在 "
                            f"{target_region.upper()} 区服。"
                        ),
                    )

            player_name = str(payload.get("username") or value)
            lunar = None
            lunar_url = None
            if self._cfg("lunar_enrich", True):
                lunar_url = (
                    f"https://lunar-zone.com/players/"
                    f"{quote(client.region, safe='')}/{quote(player_name, safe='')}"
                )
                lunar = await LunarProfileClient().get_player_profile(
                    client.region, player_name
                )
            hq_url = (
                f"https://stalzonehq.com/characters/{quote(client.region.upper(), safe='')}/"
                f"{quote(player_name, safe='')}"
            )
            view = build_profile_view(
                payload,
                client.region,
                lunar=lunar,
                lunar_url=lunar_url,
                hq_url=hq_url,
            )
            if not view:
                return self._not_found(
                    "player",
                    value,
                    region=target_region,
                    note=(
                        "官方接口没有返回该角色的公开资料。"
                        "请检查角色名与区服后重试。"
                    ),
                )
            return PluginReply(
                format_profile(
                    payload,
                    client.region,
                    lunar=lunar,
                    lunar_url=lunar_url,
                    hq_url=hq_url,
                    view=view,
                ),
                profile_view=view,
                sub="player",
            )

    async def _handle_icon(
        self, query: str, *, event: Any = None
    ) -> str | PluginReply:
        if not self.item_index.ready:
            return "物品索引未加载，请联系管理员更新 item_index.json。"
        base_query, quality_filter, category_filter = (
            self.item_index.parse_filters(query)
        )
        item, matches = await asyncio.to_thread(
            self.item_index.resolve,
            base_query,
            quality=quality_filter,
            category=category_filter,
        )
        if item:
            icon_url = str(item.get("icon") or "").strip()
            fallback = (
                f"{display_name(item)} 图标加载失败，请稍后重试。"
                if icon_url
                else f"{display_name(item)} 暂无图标。"
            )
            return PluginReply(fallback, icon_url=icon_url, sub="icon")
        if matches:
            candidates = [self._decorate(candidate) for candidate in matches]
            self._remember_choice(event, "icon", query, candidates)
            text = format_item_candidates(query, candidates)
            if len(candidates) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_item_candidate_view(query, candidates),
                sub="candidates",
            )
        if quality_filter is not None or category_filter:
            filters = []
            if quality_filter is not None:
                short = QUALITY_NAMES.get(quality_filter, ("", ""))[1]
                filters.append(f"品质 {short}")
            if category_filter:
                filters.append(f"类型 {category_label(category_filter)}")
            return self._not_found(
                "item",
                query,
                region="全服",
                note=(
                    f"没有符合{'、'.join(filters)}筛选的物品；"
                    "可去掉筛选词后重试。"
                ),
            )
        return self._not_found("item", query, region="全服")

    async def _handle_item(
        self, query: str, *, event: Any = None
    ) -> str | PluginReply:
        if not self.item_index.ready:
            return "物品索引未加载，请联系管理员更新 item_index.json。"
        base_query, quality_filter, category_filter = (
            self.item_index.parse_filters(query)
        )
        item, matches = await asyncio.to_thread(
            self.item_index.resolve,
            base_query,
            quality=quality_filter,
            category=category_filter,
        )
        if item:
            details = self.item_index.get_details(item["id"])
            decorated = self._decorate(item)
            aliases = self.item_index.effective_aliases(str(item["id"]))
            decorated["name_aliases"] = aliases
            decorated["name_custom"] = self.item_index.has_custom_name(
                str(item["id"])
            )
            return PluginReply(
                format_item(decorated, details),
                icon_url=item.get("icon"),
                item_meta={
                    "en": display_english(item),
                    "zh": display_translation(item),
                    "color": str(item.get("color") or ""),
                    "rank": str(details.get("rank") or ""),
                    "cat": str(item.get("cat") or ""),
                },
            )
        if matches:
            candidates = [self._decorate(candidate) for candidate in matches]
            self._remember_choice(event, "item", query, candidates)
            text = format_item_candidates(query, candidates)
            if len(candidates) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_item_candidate_view(query, candidates),
                sub="candidates",
            )
        if quality_filter is not None or category_filter:
            filters = []
            if quality_filter is not None:
                short = QUALITY_NAMES.get(quality_filter, ("", ""))[1]
                filters.append(f"品质 {short}")
            if category_filter:
                filters.append(f"类型 {category_label(category_filter)}")
            return self._not_found(
                "item",
                query,
                region="全服",
                note=(
                    f"没有符合{'、'.join(filters)}筛选的物品；"
                    "可去掉筛选词后重试。"
                ),
            )
        return self._not_found("item", query, region="全服")

    async def _ensure_item_name_table(self, event: Any) -> tuple[bool, str]:
        """Ensure the editable display-name table exists before a rename."""
        path = Path(self.item_index.overrides_path)
        if path.is_file():
            return True, ""
        if self._update_lock.locked():
            return False, "插件更新正在进行，请等更新完成后再改名。"
        if self._item_db_lock.locked():
            return False, "物品库检查/更新正在进行，请稍后再试。"
        note = ""
        async with self._item_db_lock:
            try:
                result = await self._run_item_db_update(event)
                if not path.is_file():
                    note = result
            except Exception as exc:
                logger.exception("STALZONE name table generation failed")
                note = f"官方索引检查失败：{type(exc).__name__}: {exc}"
        if path.is_file():
            return True, note
        try:
            self.item_index.ensure_name_table()
            return True, note or "官方索引暂不可用，已使用本地索引生成名称表。"
        except Exception as exc:
            logger.exception("STALZONE local name table generation failed")
            return False, f"名称索引表生成失败：{type(exc).__name__}: {exc}"

    async def _split_name_action(
        self, argument: str
    ) -> tuple[str, str, dict[str, Any] | None, list[dict[str, Any]]]:
        text = str(argument or "").strip()
        if not text:
            return "", "", None, []
        if "|" in text:
            target, value = text.split("|", 1)
            target = target.strip()
            value = value.strip()
            item, matches = await asyncio.to_thread(
                self.item_index.resolve, target
            )
            return target, value, item, matches
        parts = text.split()
        if len(parts) < 2:
            item, matches = await asyncio.to_thread(
                self.item_index.resolve, text
            )
            return text, "", item, matches
        for split_at in range(len(parts) - 1, 0, -1):
            target = " ".join(parts[:split_at])
            value = " ".join(parts[split_at:])
            item, matches = await asyncio.to_thread(
                self.item_index.resolve, target
            )
            if item is not None or matches:
                return target, value, item, matches
        return " ".join(parts[:-1]), parts[-1], None, []

    def _name_action_candidates(
        self,
        event: Any,
        kind: str,
        target: str,
        candidates: list[dict[str, Any]],
        value: str,
    ) -> str | PluginReply:
        decorated = [self._decorate(candidate) for candidate in candidates]
        self._remember_choice(
            event, kind, target, decorated, value=value
        )
        text = format_item_candidates(target, decorated)
        if len(decorated) <= 1:
            return text
        return PluginReply(
            text,
            candidate_view=build_item_candidate_view(target, decorated),
            sub="candidates",
        )

    def _apply_alias_add(self, item_id: str, alias: str) -> str:
        try:
            value = self.item_index.add_alias(item_id, alias)
        except ValueError as exc:
            return f"起别名失败：{exc}"
        item = self.item_index.get(item_id) or {"id": item_id}
        aliases = self.item_index.custom_aliases(item_id)
        suffix = f"\n当前自定义别名：{'、'.join(aliases)}" if aliases else ""
        return (
            f"已为「{display_name(item)}」添加别名「{value}」。{suffix}"
        )

    def _apply_alias_remove(self, item_id: str, alias: str) -> str:
        try:
            value = self.item_index.remove_alias(item_id, alias)
        except ValueError as exc:
            return f"删除别名失败：{exc}"
        item = self.item_index.get(item_id) or {"id": item_id}
        return f"已从「{display_name(item)}」删除别名「{value}」。"

    def _apply_item_rename(
        self, item_id: str, new_name: str, *, note: str = ""
    ) -> str:
        try:
            old_name, preserved = self.item_index.rename(item_id, new_name)
        except ValueError as exc:
            return f"改名失败：{exc}"
        item = self.item_index.get(item_id) or {"id": item_id}
        renamed = old_name != str(item.get("zh") or "")
        if not renamed:
            return note or f"显示名称未变化：{display_name(item)}"
        lines = [
            f"显示名称已更新：「{old_name or item_id}」→「{display_name(item)}」",
            f"物品 ID：{item_id}",
        ]
        if preserved:
            lines.append("旧名称已自动保留为别名。")
        if note:
            lines.append(note)
        return "\n".join(lines)

    async def _handle_alias_add(self, event: Any, argument: str) -> str | PluginReply:
        target, value, item, matches = await self._split_name_action(argument)
        if not target or not value:
            return USAGE["alias_add"]
        if item is not None:
            async with self._item_db_lock:
                return self._apply_alias_add(str(item["id"]), value)
        if matches:
            return self._name_action_candidates(
                event, "alias_add", target, matches, value
            )
        return f"没有找到物品「{target}」，未添加别名。"

    async def _handle_alias_remove(
        self, event: Any, argument: str
    ) -> str | PluginReply:
        target, value, item, matches = await self._split_name_action(argument)
        if not target or not value:
            return USAGE["alias_remove"]
        if item is not None:
            async with self._item_db_lock:
                return self._apply_alias_remove(str(item["id"]), value)
        if matches:
            return self._name_action_candidates(
                event, "alias_remove", target, matches, value
            )
        return f"没有找到物品「{target}」，未删除别名。"

    async def _handle_item_rename(
        self, event: Any, argument: str
    ) -> str | PluginReply:
        target, value, item, matches = await self._split_name_action(argument)
        if not target or not value:
            return USAGE["item_rename"]
        if item is None and not matches:
            return f"没有找到物品「{target}」，未改名。"
        ok, note = await self._ensure_item_name_table(event)
        if not ok:
            return note
        if item is not None:
            async with self._item_db_lock:
                return self._apply_item_rename(
                    str(item["id"]), value, note=note
                )
        return self._name_action_candidates(
            event, "item_rename", target, matches, value
        )

    async def _handle_alias_list(self, event: Any, argument: str) -> str | PluginReply:
        target = str(argument or "").strip()
        if not target:
            return USAGE["alias_list"]
        item, matches = await asyncio.to_thread(
            self.item_index.resolve, target
        )
        if item is not None:
            item_id = str(item["id"])
            builtin = self.item_index.builtin_aliases(item_id)
            aliases = self.item_index.custom_aliases(item_id)
            lines = [
                "STALZONE · 名称索引",
                f"显示名称：{display_name(item)}",
                f"英文名：{display_english(item) or '—'}",
                f"物品 ID：{item.get('id') or '—'}",
                "内置别名：" + ("、".join(builtin) if builtin else "无"),
                "自定义别名：" + ("、".join(aliases) if aliases else "无"),
            ]
            if self.item_index.has_custom_name(item_id):
                lines.append("名称状态：自定义显示名称")
            return "\n".join(lines)
        if matches:
            decorated = [self._decorate(candidate) for candidate in matches]
            self._remember_choice(event, "item", target, decorated)
            text = format_item_candidates(target, decorated)
            if len(decorated) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_item_candidate_view(target, decorated),
                sub="candidates",
            )
        return f"没有找到物品「{target}」。"

    async def _handle_pass(self, argument: str) -> str | PluginReply:
        try:
            level, daily_tasks, overloads, remaining_days, weekly_days = (
                parse_arguments(argument)
            )
            result = calculate(
                level,
                daily_tasks,
                overloads,
                remaining_days,
                weekly_days,
                now=self._pass_now or datetime.now(CST),
            )
        except SeasonPassError as exc:
            return str(exc)
        view = build_season_pass_view(result)
        return PluginReply(
            format_season_pass(result, view=view),
            pass_view=view,
            sub="pass",
        )

    async def _handle_balance(
        self, query: str, *, event: Any = None
    ) -> str | PluginReply:
        if not self.balance_history.ready:
            return "平衡调整历史索引未加载，请联系管理员更新 balance_history.json。"
        item, matches = await asyncio.to_thread(self._resolve_item, query)
        if not item:
            if matches:
                candidates = [self._decorate(candidate) for candidate in matches]
                self._remember_choice(event, "balance", query, candidates)
                text = format_item_candidates(query, candidates)
                if len(candidates) <= 1:
                    return text
                return PluginReply(
                    text,
                    candidate_view=build_item_candidate_view(query, candidates),
                    sub="candidates",
                )
            return self._not_found(
                "balance",
                query,
                region="全服",
                note=(
                    "物品不存在，无法查询平衡调整。"
                    "请先确认物品名/ID，再使用 /sz 调整。"
                ),
            )
        names = [
            str(item.get("en") or ""),
            display_translation(item),
            str(item.get("ru") or ""),
            str(item.get("id") or ""),
        ]
        artifact = str(item.get("cat") or "").startswith("artefact")

        def search_and_format() -> str:
            result = self.balance_history.search(names, artifact=artifact)
            return format_balance_history(display_name(item), result)

        text = await asyncio.to_thread(search_and_format)
        return PluginReply(text, icon_url=item.get("icon"))

    async def _clan_directory(self, client: Any) -> list[dict[str, Any]]:
        """Fetch the bounded clan directory once, with parallel page reads."""
        region = str(getattr(client, "region", "") or "").lower()
        now = time.monotonic()
        cached = self._clan_cache.get(region)
        if cached is not None and now - cached[0] < CLAN_DIRECTORY_TTL:
            return list(cached[1])

        first = await client.list_clans(limit=200, offset=0)
        data = first.get("data") if isinstance(first, dict) else None
        page = [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []
        by_id: dict[str, dict[str, Any]] = {}
        for clan in page:
            clan_id = str(clan.get("id") or "")
            if clan_id:
                by_id[clan_id] = clan
        raw_total = first.get("totalClans") if isinstance(first, dict) else None
        total = raw_total if isinstance(raw_total, int) else None
        offsets: list[int] = []
        if len(page) >= 200 and (total is None or total > 200):
            limit = min(total or CLAN_DIRECTORY_MAX, CLAN_DIRECTORY_MAX)
            offsets = list(range(200, limit, 200))

        complete = True
        if offsets:
            pages = await asyncio.gather(
                *(
                    client.list_clans(limit=200, offset=offset)
                    for offset in offsets
                ),
                return_exceptions=True,
            )
            for result in pages:
                if isinstance(result, Exception):
                    complete = False
                    logger.warning(
                        "STALZONE clan directory page failed: %s",
                        type(result).__name__,
                    )
                    continue
                rows = result.get("data") if isinstance(result, dict) else None
                if not isinstance(rows, list):
                    complete = False
                    continue
                for clan in rows:
                    if not isinstance(clan, dict):
                        continue
                    clan_id = str(clan.get("id") or "")
                    if clan_id:
                        by_id[clan_id] = clan
        clans = list(by_id.values())
        if complete:
            self._clan_cache[region] = (time.monotonic(), clans)
        return clans

    async def _handle_clan(
        self, query: str, *, event: Any = None, region: str | None = None
    ) -> str | PluginReply:
        if region is None:
            value, region = _split_region_suffix(query)
        else:
            value = str(query or "").strip()
        client = self._make_client(region=region) if region else self._make_client()
        async with client as client:
            if region:
                client.region = region
            if UUID_RE.match(value):
                try:
                    clan = await client.get_clan(value)
                except NotFoundError:
                    return self._not_found(
                        "clan",
                        value,
                        region=client.region,
                        note="战队 UUID 不存在，或战队资料未公开。",
                    )
                return PluginReply(
                    format_clan(clan, client.region),
                    faction=str(clan.get("alliance") or ""),
                    sub="clan",
                )

            q = value.casefold().strip()
            q_tag = q.strip("[]# ").strip()
            paren_exact: list[dict[str, Any]] = []
            field_exact: list[dict[str, Any]] = []
            name_exact: list[dict[str, Any]] = []
            partial: list[dict[str, Any]] = []
            for clan in await self._clan_directory(client):
                name = str(clan.get("name") or "").strip()
                folded_name = name.casefold()
                if not folded_name:
                    continue
                tag = str(clan.get("tag") or "").strip()
                folded_tag = tag.casefold()
                name_tag = _clan_name_tag(name)
                label_shapes = {
                    f"{folded_name} [{folded_tag}]" if folded_tag else "",
                    f"{folded_name} ({folded_tag})" if folded_tag else "",
                    f"{folded_name} （{folded_tag}）" if folded_tag else "",
                    f"{folded_name} ({name_tag})" if name_tag else "",
                }
                if q_tag and q_tag == name_tag:
                    paren_exact.append(clan)
                elif q_tag and q_tag == folded_tag:
                    field_exact.append(clan)
                elif q == folded_name or q in label_shapes:
                    name_exact.append(clan)
                elif q in folded_name or (
                    q_tag
                    and (q_tag in folded_tag or q_tag in name_tag)
                ):
                    partial.append(clan)

            # Prefer the tag inside the clan name, then an exact full name,
            # then the official tag field, finally partial name/tag matches.
            matches = paren_exact or name_exact or field_exact or partial
            if not matches:
                return self._not_found(
                    "clan",
                    query,
                    region=client.region,
                    note=(
                        "战队名称错误或战队资料未公开。"
                        "请检查战队名/标签，或稍后重试。"
                    ),
                )
            if len(matches) == 1:
                clan = matches[0]
                return PluginReply(
                    format_clan(clan, client.region),
                    faction=str(clan.get("alliance") or ""),
                    sub="clan",
                )
            candidates = matches[:20]
            self._remember_choice(
                event, "clan", query, candidates, region=client.region
            )
            text = format_clan_candidates(query, candidates)
            if len(candidates) <= 1:
                return text
            return PluginReply(
                text,
                candidate_view=build_clan_candidate_view(query, candidates),
                sub="candidates",
            )

    async def _handle_clans(self, page_arg: str) -> str:
        try:
            page = int(page_arg) if page_arg.strip() else 1
        except ValueError:
            return USAGE["clans"]
        if page < 1:
            return USAGE["clans"]
        async with self._make_client() as client:
            payload = await client.list_clans(limit=10, offset=(page - 1) * 10)
            return format_clans_list(payload, page)

    async def _handle_regions(self) -> str:
        async with self._make_client() as client:
            return format_regions(await client.get_regions())

    @staticmethod
    def _dir_stats(directory: Path, pattern: str = "*") -> tuple[int, int]:
        files = 0
        total = 0
        try:
            for path in Path(directory).glob(pattern):
                if path.is_file():
                    files += 1
                    total += path.stat().st_size
        except OSError:
            pass
        return files, total

    async def _handle_diag(self) -> PluginReply:
        entries, hits, misses = self._cache_stats()
        credentials = bool(
            str(self._cfg("client_id", "") or "").strip()
            and str(self._cfg("client_secret", "") or "").strip()
        )
        data_dir = self._cache_dir()
        temp_root = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
        help_files, help_bytes = self._dir_stats(data_dir / "help", "*.png")
        icon_files, icon_bytes = self._dir_stats(temp_root / "icons", "*.png")
        temp_files, temp_bytes = self._dir_stats(temp_root, "sz_*.png")
        icon_dir = Path(__file__).with_name("item_icons")
        bundled_icon_files, bundled_icon_bytes = self._dir_stats(icon_dir, "*.png")
        extra_icon_files, extra_icon_bytes = self._dir_stats(
            data_dir / "item_icons", "*.png"
        )
        item_icon_files = bundled_icon_files + extra_icon_files
        item_icon_bytes = bundled_icon_bytes + extra_icon_bytes
        faction_dir = Path(__file__).with_name("assets") / "factions"
        faction_files, _faction_bytes = self._dir_stats(faction_dir, "*.png")
        configured_font = str(self._cfg("font_path", "") or "").strip()
        font_path = find_cjk_font(configured_font or None)
        font_ready = font_path is not None
        font_label = (
            Path(font_path).name if font_path is not None else "未找到"
        )
        try:
            import PIL

            pillow = str(getattr(PIL, "__version__", "已安装"))
        except Exception:
            pillow = "未安装"
        # All user-facing timestamps are rendered in UTC+8, regardless of
        # where the bot process happens to run.
        timezone_label = "UTC+8"
        categories = len(
            {str(item.get("cat") or "") for item in self.item_index.items}
        )
        aliases = sum(len(values) for values in self.item_index._alias_cache.values())
        api_health = self._api_health.snapshot()
        auto = self._auto_diag()
        info = {
            "version": PLUGIN_VERSION,
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine() or "—",
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "pid": os.getpid(),
            "uptime_seconds": time.monotonic() - self._started_at,
            "timezone": timezone_label,
            "region": self._region().upper(),
            "api_base": self._api_base(),
            "env": "演示环境" if self._is_demo() else "生产环境",
            "render_mode": self._render_mode(),
            "font": font_label,
            "font_ready": font_ready,
            "pillow": pillow,
            "credentials": "已配置" if credentials else "未配置",
            "http": "已建立" if self._http_client is not None else "未建立",
            "items": len(self.item_index.items),
            "details": len(self.item_index.details),
            "categories": categories,
            "aliases": aliases,
            "balance_patches": len(self.balance_history.historical_patches),
            "balance_weapons": len(self.balance_history.weapon_rows),
            "balance_generated": str(self.balance_history.generated_at or "—")[:10],
            "pending": len(self._pending_choices),
            "pending_limit": self.MAX_PENDING_CHOICES,
            "pending_ttl": self.CHOICE_TTL_SECONDS,
            "sc_keys": len(self._sc_item_keys),
            "sc_limit": 4096,
            "cooldown_scopes": len(self._last_command_at),
            "cooldown_limit": 500,
            "cooldown": self._cfg("command_cooldown", 1.0),
            "lunar_enrich": bool(self._cfg("lunar_enrich", True)),
            "sc_core_fallback": bool(self._cfg("sc_core_fallback", True)),
            "cache_entries": entries,
            "cache_limit": 128,
            "cache_hits": hits,
            "cache_misses": misses,
            "help_files": help_files,
            "help_bytes": help_bytes,
            "icon_files": icon_files,
            "icon_bytes": icon_bytes,
            "temp_files": temp_files,
            "temp_bytes": temp_bytes,
            "item_icon_files": item_icon_files,
            "item_icon_bytes": item_icon_bytes,
            "faction_icons": faction_files,
            "data_dir_ok": os.access(data_dir, os.W_OK),
            "concurrency": 6,
            "timeout": self._api_timeout(),
            "retries": DEFAULT_MAX_RETRIES,
            "retry_base": DEFAULT_RETRY_BASE_DELAY,
            "api_requests": api_health["total"],
            "api_successes": api_health["successes"],
            "api_failures": api_health["failures"],
            "api_last_path": api_health["last_path"],
            "api_last_status": api_health["last_status"],
            "api_last_latency": api_health["last_latency_ms"],
            "api_avg_latency": api_health["avg_latency_ms"],
            "api_last_error": api_health["last_error"],
            "api_last_error_at": api_health["last_error_at"],
            "api_last_ok_at": api_health["last_ok_at"],
            "api_circuit_seconds": api_health["circuit_seconds"],
            **auto,
        }
        view = build_diag_view(info)
        return PluginReply(
            format_diag(info, view=view),
            diag_view=view,
            sub="diag",
        )

    async def _handle_operations(self, map_arg: str) -> str:
        map_name = map_arg.strip() or None
        async with self._make_client() as client:
            payload = await client.get_operations(map_name=map_name, limit=10)
            return format_operations(payload, map_name)

    async def terminate(self):
        """Plugin unload hook: stop the reminder task and close shared HTTP."""
        task = self._auto_task
        self._auto_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE automatic emission task shutdown failed")
        self._save_auto_state()
        arsenal_task = self._arsenal_task
        self._arsenal_task = None
        if arsenal_task is not None and not arsenal_task.done():
            arsenal_task.cancel()
            try:
                await arsenal_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE arsenal task shutdown failed")
        item_db_task = self._item_db_task
        self._item_db_task = None
        if item_db_task is not None and not item_db_task.done():
            item_db_task.cancel()
            try:
                await item_db_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE item-db task shutdown failed")
        item_db_sync_task = self._item_db_sync_task
        self._item_db_sync_task = None
        if item_db_sync_task is not None and not item_db_sync_task.done():
            item_db_sync_task.cancel()
            try:
                await item_db_sync_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE item-db sync task shutdown failed")
        update_task = self._update_auto_task
        self._update_auto_task = None
        if update_task is not None and not update_task.done():
            update_task.cancel()
            try:
                await update_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE automatic update task shutdown failed")
        watch_task = self._watch_task
        self._watch_task = None
        if watch_task is not None and not watch_task.done():
            watch_task.cancel()
            try:
                await watch_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("STALZONE price-watch task shutdown failed")
        self._save_watch_state()
        if self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None
