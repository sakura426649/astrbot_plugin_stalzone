"""Deterministic card views used by the Windows visual-regression snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from formatters import (
    build_appraisal_view,
    build_auction_view,
    build_diag_view,
    build_empty_auction_view,
    build_emission_alert_view,
    build_emission_view,
    build_item_candidate_view,
    build_profile_view,
    build_season_pass_view,
    format_item,
)
from image_renderer import (
    render_appraisal_card,
    render_auction_card,
    render_candidate_card,
    render_diag_card,
    render_emission_alert_card,
    render_emission_card,
    render_help_card,
    render_notice_card,
    render_pass_card,
    render_profile_card,
    render_text_card,
    render_usage_card,
    render_watch_action_card,
    render_watch_alert_card,
    render_watch_created_card,
    render_watch_list_card,
)

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
from price_watch import build_watch_alert_view
from season_pass import calculate

NOW = datetime(2026, 10, 24, 6, 0, tzinfo=timezone.utc)


def _profile() -> Path | None:
    payload = {
        "username": "Visual-Test",
        "status": "online",
        "alliance": "duty",
        "lastLogin": "2026-10-24T05:30:00Z",
        "displayedAchievements": ["dispenser", "env_hater", "signal-hunter"],
        "clan": {
            "info": {"name": "Visual Clan", "tag": "TEST", "level": 7},
            "member": {"name": "Visual-Test", "rank": "OFFICER"},
        },
        "stats": [
            {"id": "kil", "value": 12683},
            {"id": "kills-bf", "value": 1480},
            {"id": "ast", "value": 6009},
            {"id": "dea", "value": 14250},
            {"id": "bul-dea", "value": 10315},
            {"id": "col-dea", "value": 92},
            {"id": "exp-dea", "value": 1040},
            {"id": "ble-to-dea", "value": 77},
            {"id": "deaths-bf", "value": 1429},
            {"id": "ano-dea", "value": 152},
            {"id": "won-bf", "value": 56},
            {"id": "lost-bf", "value": 55},
            {"id": "part-bf", "value": 111},
            {"id": "won-fights-personal", "value": 11},
            {"id": "won-fights-equal", "value": 1},
            {"id": "fights-part", "value": 15},
        ],
    }
    view = build_profile_view(payload, "eu", now=NOW)
    return render_profile_card(view)


def _auction() -> Path | None:
    lots = {
        "total": 4,
        "lots": [
            {
                "amount": 1,
                "startPrice": 100000,
                "buyoutPrice": 250000,
                "endTime": "2026-10-25T06:00:00Z",
                "additional": {"qlt": 4},
            },
            {
                "amount": 2,
                "startPrice": 90000,
                "buyoutPrice": 220000,
                "endTime": "2026-10-25T05:00:00Z",
                "additional": {"qlt": 4},
            },
        ],
    }
    history = {
        "total": 3,
        "prices": [
            {
                "amount": 1,
                "price": 210000,
                "time": "2026-10-24T05:00:00Z",
                "additional": {"qlt": 4},
            },
            {
                "amount": 1,
                "price": 200000,
                "time": "2026-10-24T04:00:00Z",
                "additional": {"qlt": 4},
            },
        ],
    }
    view = build_auction_view(
        "wg53",
        lots,
        history,
        "eu",
        now=NOW,
        item_label="原子 / Atom",
        item_color="#FF6FB5",
    )
    return (
        render_auction_card(
            view,
            icon_path=PLUGIN_ROOT / "item_icons" / "wg53.png",
        )
        if view
        else None
    )


def _auction_quantity() -> Path | None:
    lots = []
    for amount in (1, 2, 5, 10, 20, 50):
        for offset in (0, 100):
            lots.append(
                {
                    "amount": amount,
                    "startPrice": amount * 1000 + offset,
                    "buyoutPrice": amount * 1200 + offset,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                }
            )
    view = build_auction_view(
        "d1p5",
        {"total": len(lots), "lots": lots},
        {
            "total": 3,
            "prices": [
                {
                    "amount": 10,
                    "price": 12_500,
                    "time": "2026-10-24T05:00:00Z",
                },
                {
                    "amount": 20,
                    "price": 24_000,
                    "time": "2026-10-24T04:00:00Z",
                },
                {
                    "amount": 50,
                    "price": 61_000,
                    "time": "2026-10-24T03:00:00Z",
                },
            ],
        },
        "ru",
        now=NOW,
        item_label="10mm 穿甲弹 / AP Round",
        non_artifact=True,
    )
    return (
        render_auction_card(
            view,
            icon_path=PLUGIN_ROOT / "item_icons" / "d1p5.png",
        )
        if view
        else None
    )


def _auction_quantity_many() -> Path | None:
    """Two-column stress case: long names, 7-digit prices, 100+ offer rows."""
    lots = []
    for amount in range(1, 32):
        lots.append(
            {
                "amount": amount,
                "startPrice": amount * 1_000_000 + 500,
                "buyoutPrice": amount * 1_234_567 + 500,
                "endTime": "2027-01-25T06:00:00Z",
                "additional": {},
            }
        )
        if amount % 2 == 0:
            lots.append(
                {
                    "amount": amount,
                    "startPrice": amount * 900_000,
                    "buyoutPrice": amount * 2_000_000,
                    "endTime": "2027-01-25T06:00:00Z",
                    "additional": {},
                }
            )
    view = build_auction_view(
        "d1p5",
        {"total": len(lots), "lots": lots},
        {
            "total": 6,
            "prices": [
                {
                    "amount": amount,
                    "price": amount * 1_200,
                    "time": f"2026-10-24T{5 - index:02d}:00:00Z",
                }
                for index, amount in enumerate((1, 2, 5, 10, 20, 31))
            ],
        },
        "ru",
        now=NOW,
        item_label="10mm 穿甲弹 / 10 mm Armor-Piercing Round",
        non_artifact=True,
    )
    return (
        render_auction_card(
            view,
            icon_path=PLUGIN_ROOT / "item_icons" / "d1p5.png",
        )
        if view
        else None
    )


def _candidate() -> Path | None:
    view = build_item_candidate_view(
        "步枪",
        [
            {"display": "AK-74M / AK-74M", "cat_label": "突击步枪", "color": "RANK_NEWBIE", "id": "vjr1n"},
            {"display": "M4A1 / M4A1", "cat_label": "突击步枪", "color": "RANK_STALKER", "id": "zz7y2"},
            {"display": "原子 / Atom", "cat_label": "神器", "color": "RANK_MASTER", "id": "wg53"},
            {"display": "9mm 穿甲弹 / 9 mm AP", "cat_label": "弹药", "color": "DEFAULT", "id": "1nr1"},
        ],
    )
    for entry, item_id in zip(
        view["entries"], ("vjr1n", "zz7y2", "wg53", "1nr1")
    ):
        entry["icon_path"] = str(
            PLUGIN_ROOT / "item_icons" / f"{item_id}.png"
        )
    return render_candidate_card(view)


def _notice() -> Path | None:
    view = build_empty_auction_view(
        "nonexistent",
        "测试物品",
        "eu",
        now=NOW,
        note="请检查物品名或稍后重试。",
    )
    return render_notice_card(view)


def _notice_error() -> Path | None:
    return render_notice_card(
        {
            "error": True,
            "kind_label": "查询服务",
            "query": "/sz 拍卖 冰霜",
            "region": "EU",
            "now": "2026-10-24 14:00",
            "note": "官方数据服务暂时未响应，请稍后重试；连续失败请等待约 30 秒。",
            "headline": "这次查询没有完成",
            "hint": "请稍后重新发送查询；连续失败请等待约 30 秒。",
            "accent": "#FFB454",
            "footer": "STALZONE · 服务提示",
        }
    )


def _diag() -> Path | None:
    info = {
        "version": "visual-test",
        "system": "Windows",
        "release": "11",
        "machine": "AMD64",
        "python": "3.12.0",
        "implementation": "CPython",
        "pid": 1234,
        "uptime_seconds": 3661,
        "timezone": "UTC+8",
        "region": "EU",
        "api_base": "https://eapi.stalzone.com",
        "env": "生产环境",
        "render_mode": "auto",
        "credentials": "已配置",
        "http": "已建立",
        "items": 2683,
        "details": 2315,
        "categories": 48,
        "aliases": 4,
        "balance_patches": 168,
        "balance_weapons": 400,
        "balance_generated": "2026-10-24",
        "pending": 1,
        "pending_limit": 200,
        "pending_ttl": 600,
        "sc_keys": 2,
        "sc_limit": 4096,
        "cooldown_scopes": 1,
        "cooldown_limit": 500,
        "cooldown": 1.0,
        "lunar_enrich": True,
        "sc_core_fallback": True,
        "cache_entries": 3,
        "cache_limit": 128,
        "cache_hits": 8,
        "cache_misses": 2,
        "help_files": 1,
        "help_bytes": 200000,
        "icon_files": 4,
        "icon_bytes": 50000,
        "temp_files": 2,
        "temp_bytes": 300000,
        "item_icon_files": 840,
        "item_icon_bytes": 9000000,
        "faction_icons": 6,
        "data_dir_ok": True,
        "concurrency": 6,
        "timeout": 10,
        "retries": 2,
        "retry_base": 0.5,
        "api_requests": 12,
        "api_successes": 10,
        "api_failures": 2,
        "api_last_path": "/eu/emission",
        "api_last_status": 503,
        "api_last_latency": 1200,
        "api_avg_latency": 640,
        "api_last_error": "HTTP 503: down",
        "api_circuit_seconds": 12,
        "auto_status": "已启用",
        "auto_window": "2–4 小时窗口内",
        "auto_whitelist": 2,
        "auto_targets": 2,
        "auto_last_check": "10-24 12:00",
        "auto_last_send": "成功 2 / 失败 0 · 10-24 12:00",
        "auto_last_error": "—",
        "font_ready": True,
        "font": "VisualCJK.ttc",
        "pillow": "10.0.0",
    }
    view = build_diag_view(info, now=datetime(2026, 10, 24, 12, 0, tzinfo=timezone.utc))
    return render_diag_card(view)


def _pass() -> Path | None:
    # Thursday 12:00 UTC+8: six days remain in the current week.
    view = build_season_pass_view(
        calculate(
            15,
            15,
            40,
            20,
            7,
            now=datetime(2026, 11, 26, 4, 0, tzinfo=timezone.utc),
        )
    )
    return render_pass_card(view)


def _emission_payload() -> dict[str, str]:
    return {
        "currentStart": "2026-10-24T05:59:00Z",
        "previousStart": "2026-10-24T03:00:00Z",
        "previousEnd": "2026-10-24T03:30:00Z",
    }


def _emission() -> Path | None:
    return render_emission_card(
        build_emission_view(_emission_payload(), "eu", now=NOW)
    )


def _alert() -> Path | None:
    return render_emission_alert_card(
        build_emission_alert_view(_emission_payload(), "eu", now=NOW)
    )


def _item() -> Path | None:
    item = {
        "id": "wg53",
        "zh": "原子",
        "en": "Atom",
        "cat": "artefact",
        "color": "RANK_MASTER",
        "name_aliases": ["小原子", "玻尔原子", "原子核心"],
        "name_custom": True,
    }
    text = format_item(item, {})
    return render_text_card(
        text,
        item_meta={
            "en": "Atom",
            "zh": "原子",
            "color": "RANK_MASTER",
            "rank": "Master",
            "id": "wg53",
        },
    )


def _appraisal() -> Path | None:
    item = {
        "id": "wg53",
        "zh": "原子",
        "en": "Atom",
        "cat": "artefact/electrophysical",
        "color": "RANK_MASTER",
    }
    lots = {
        "total": 4,
        "lots": [
            {
                "amount": 1,
                "currentPrice": 7800,
                "buyoutPrice": 7800,
                "endTime": "2026-10-24T12:00:00Z",
                "additional": {"qlt": 4, "ptn": 15},
            },
            {
                "amount": 1,
                "currentPrice": 6500,
                "buyoutPrice": 6500,
                "endTime": "2026-10-24T12:00:00Z",
                "additional": {"qlt": 4, "ptn": 10},
            },
            {
                "amount": 1,
                "currentPrice": 9800,
                "buyoutPrice": 0,
                "endTime": "2026-10-24T12:00:00Z",
                "additional": {"qlt": 5, "ptn": 15},
            },
        ],
    }
    history = {
        "total": 8,
        "prices": [
            {"amount": 1, "price": 7000, "time": "2026-10-23T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            {"amount": 1, "price": 8200, "time": "2026-10-22T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            {"amount": 1, "price": 12000, "time": "2026-10-21T08:00:00Z", "additional": {"qlt": 5, "ptn": 15}},
            {"amount": 1, "price": 4000, "time": "2026-10-20T08:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
            {"amount": 1, "price": 7500, "time": "2026-10-19T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            {"amount": 1, "price": 8000, "time": "2026-10-18T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
        ],
    }
    view = build_appraisal_view(item, history, lots, "eu", now=NOW)
    return render_appraisal_card(
        view, icon_path=PLUGIN_ROOT / "item_icons" / "wg53.png"
    )


def _appraisal_range(current: int) -> Path | None:
    item = {
        "id": "wg53",
        "zh": "原子",
        "en": "Atom",
        "cat": "artefact/electrophysical",
        "color": "RANK_MASTER",
    }
    lots = {
        "lots": [
            {
                "amount": 1,
                "currentPrice": current,
                "buyoutPrice": current,
                "endTime": "2026-10-24T12:00:00Z",
                "additional": {"qlt": 4, "ptn": 15},
            }
        ]
    }
    history = {
        "prices": [
            {"amount": 1, "price": 7000, "time": "2026-10-23T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            {"amount": 1, "price": 12000, "time": "2026-10-22T08:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
        ]
    }
    view = build_appraisal_view(
        item, history, lots, "eu", level_filter=15, now=NOW
    )
    return render_appraisal_card(
        view, icon_path=PLUGIN_ROOT / "item_icons" / "wg53.png"
    )


def _appraisal_low() -> Path | None:
    return _appraisal_range(5000)


def _appraisal_high() -> Path | None:
    return _appraisal_range(15000)


def _watch_list_long() -> Path | None:
    view = {
        "region": "EU",
        "session_items": 1,
        "session_limit": 5,
        "global_items": 1,
        "refresh_minutes": 3,
        "users": [
            {
                "user_name": "Sakura",
                "own": True,
                "items": [
                    {
                        "index": 1,
                        "item_label": "伊里奇 灯泡(Ilyich Lamp) +15",
                        "quality_short": "独特",
                        "quality_color": "#FF5C5C",
                        "target_short": "≤ 8,000",
                        "remaining": "剩 6 天",
                    }
                ],
            }
        ],
    }
    return render_watch_list_card(view)


def _watch_action() -> Path | None:
    view = {
        "title": "已取消关注",
        "badge": "已取消",
        "accent": "#FF7A5C",
        "region": "EU",
        "item_label": "原子 +15",
        "quality_color": "#FF5C5C",
        "target": "≤ 8,000",
        "expiry": "剩 6 天",
        "detail": "该条价格关注已移除。",
    }
    return render_watch_action_card(
        view, icon_path=PLUGIN_ROOT / "item_icons" / "wg53.png"
    )


def _watch_created() -> Path | None:
    view = {
        "updated": False,
        "item_label": "原子 +15",
        "quality_short": "独特",
        "quality_color": "#FF5C5C",
        "region": "EU",
        "target": "≤ 8,000",
        "expiry": "11-18 18:37",
        "auction_note": "",
    }
    return render_watch_created_card(
        view, icon_path=PLUGIN_ROOT / "item_icons" / "wg53.png"
    )


def _watch_alert() -> Path | None:
    item = {"id": "wg53", "zh": "原子", "en": "Atom"}
    match = {
        "kind": "buyout",
        "buyout": 7800,
        "current": 7500,
        "quality": 4,
        "level": 15,
        "amount": 1,
        "remaining": "剩 2 小时 13 分",
    }
    alert = build_watch_alert_view(
        item, {}, match, region="eu", target=8000, now=NOW
    )
    return render_watch_alert_card(alert)


def _watch_alert_auction() -> Path | None:
    item = {"id": "wg53", "zh": "原子", "en": "Atom"}
    match = {
        "kind": "auction",
        "buyout": 1500000,
        "current": 900000,
        "quality": 4,
        "level": 15,
        "amount": 1,
        "remaining": "剩 2 小时",
    }
    alert = build_watch_alert_view(
        item, {}, match, region="eu", target=1000000, now=NOW
    )
    return render_watch_alert_card(alert)


def _watch_list() -> Path | None:
    view = {
        "region": "EU",
        "session_items": 3,
        "session_limit": 5,
        "global_items": 4,
        "refresh_minutes": 3,
        "users": [
            {
                "user_id": "u1",
                "user_name": "Sakura",
                "own": True,
                "items": [
                    {
                        "index": 1,
                        "item_label": "原子 +15",
                        "quality_short": "独特",
                        "quality_color": "#FF5C5C",
                        "target": "≤ 8,000",
                        "remaining": "剩 6 天",
                    }
                ],
            },
            {
                "user_id": "u2",
                "user_name": "Bob",
                "own": False,
                "items": [
                    {
                        "index": 2,
                        "item_label": "寒冰 +10",
                        "quality_short": "传奇",
                        "quality_color": "#FFD166",
                        "target": "低于中位 20%（≈6,000）",
                        "target_short": "-20% ≈6,000",
                        "remaining": "剩 5 天",
                    },
                    {
                        "index": 3,
                        "item_label": "电水晶 +0",
                        "quality_short": "特殊",
                        "quality_color": "#4EA8FF",
                        "target": "≤ 3,500",
                        "remaining": "剩 4 天",
                    },
                ],
            },
        ],
    }
    return render_watch_list_card(view)


def _help() -> Path | None:
    return render_help_card(region="EU", version="visual-test")


def _usage() -> Path | None:
    text = (
        "用法：/sz 拍卖 <物品> [品质] [词条] [日期] [数量]\n"
        "说明：查询物品的在售、最近成交与历史成交\n"
        "参数：\n"
        "  物品   必填，中文名 / 英文名 / 物品ID\n"
        "  品质   可选，白/绿/蓝/粉/红/金\n"
        "  词条   可选，仅武器模块，如 猎人/抑制器\n"
        "  日期   可选，6.11、6/11、25.6.11、25/6/11\n"
        "  数量   可选，需同时有品质和日期，范围 1–200\n"
        "示例：\n"
        "  /sz 拍卖 原子\n"
        "  /sz 拍卖 原子 粉 6.11 20\n"
        "  /sz 拍卖 武器模块 粉 抑制器"
    )
    return render_usage_card(
        text,
        title="拍卖查询",
        code="AUCTION",
        accent="#FFB454",
    )


CASES: dict[str, Callable[[], Path | None]] = {
    "profile": _profile,
    "auction": _auction,
    "auction_quantity": _auction_quantity,
    "auction_quantity_many": _auction_quantity_many,
    "candidate": _candidate,
    "notice": _notice,
    "notice_error": _notice_error,
    "diag": _diag,
    "pass": _pass,
    "emission": _emission,
    "emission_alert": _alert,
    "appraisal": _appraisal,
    "appraisal_low": _appraisal_low,
    "appraisal_high": _appraisal_high,
    "watch_list_long": _watch_list_long,
    "watch_action": _watch_action,
    "watch_created": _watch_created,
    "watch_alert": _watch_alert,
    "watch_alert_auction": _watch_alert_auction,
    "watch_list": _watch_list,
    "item": _item,
    "help": _help,
    "usage": _usage,
}
