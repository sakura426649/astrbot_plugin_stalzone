"""Smoke tests for main.py with a tiny AstrBot stub (no AstrBot install)."""

from __future__ import annotations

import asyncio
import os
import json
import logging
import re
import sys
import tempfile
import time
import types
import unittest
import zipfile
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

# Build minimal astrbot modules before importing main.py.
astrbot = types.ModuleType("astrbot")
api = types.ModuleType("astrbot.api")
event_mod = types.ModuleType("astrbot.api.event")
star_mod = types.ModuleType("astrbot.api.star")


class _Filter:
    @staticmethod
    def command(_name):
        return lambda func: func

    @staticmethod
    def regex(_pattern):
        return lambda func: func


class AstrMessageEvent:  # minimal type for annotations
    pass


class Context:
    pass


class Star:
    def __init__(self, context):
        self.context = context


api.logger = types.SimpleNamespace(
    debug=lambda *args, **kwargs: None,
    info=lambda *args, **kwargs: None,
    warning=lambda *args, **kwargs: None,
    error=lambda *args, **kwargs: None,
    exception=lambda *args, **kwargs: None,
)
event_mod.filter = _Filter()
event_mod.AstrMessageEvent = AstrMessageEvent
star_mod.Context = Context
star_mod.Star = Star
sys.modules["astrbot"] = astrbot
sys.modules["astrbot.api"] = api
sys.modules["astrbot.api.event"] = event_mod
sys.modules["astrbot.api.star"] = star_mod
astrbot.api = api
astrbot.api.event = event_mod
astrbot.api.star = star_mod

import main as main_module  # noqa: E402
from item_index import strip_json_comments
from main import (  # noqa: E402
    PluginReply,
    SZ_BARE_RE,
    StalzonePlugin,
    _looks_like_image,
)


class FakeEvent:
    def __init__(self, text: str):
        self.message_str = text

    @staticmethod
    def plain_result(text: str):
        return ("plain", text)


async def collect(plugin: StalzonePlugin, text: str) -> str:
    results = []
    async for item in plugin.sz(FakeEvent(text)):
        results.append(item[1])
    return "\n".join(results)


class FakeClient:
    region = "eu"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get_auction_lots(self, item_id, limit=50):
        return {
            "total": 1,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 100,
                    "buyoutPrice": 10000,
                    "endTime": "2026-10-22T15:00:00Z",
                    "additional": {},
                }
            ],
        }

    async def get_auction_history(self, item_id, limit=20, offset=0):
        return {
            "total": 1,
            "prices": [
                {
                    "amount": 1,
                    "price": 1000,
                    "time": "2026-10-22T05:00:00Z",
                    "additional": {"qlt": 3},
                }
            ],
        }

    async def get_emission(self):
        return {"previousStart": "2026-10-22T03:00:00Z", "previousEnd": "2026-10-22T03:30:00Z"}

    async def get_profile(self, name, *, region=None):
        alliance = "freedom" if (region or self.region) == "ru" else "duty"
        return {"username": name, "status": "online", "alliance": alliance, "stats": []}

    async def get_profile_by_uuid(self, uuid, *, region=None):
        alliance = "freedom" if (region or self.region) == "ru" else "duty"
        return {"username": uuid, "status": "online", "alliance": alliance, "stats": []}

    async def get_regions(self):
        return [{"id": "EU", "name": "EUROPE"}]

    async def list_clans(self, limit=100, offset=0):
        return {
            "totalClans": 1,
            "data": [
                {
                    "id": "647d6c53-b3d7-4d30-8d08-de874eb1d845",
                    "name": "Clan #1",
                    "tag": "TAG",
                    "level": 2,
                    "levelPoints": 100,
                    "alliance": "covenant",
                    "memberCount": 1,
                    "leader": "Test-1",
                }
            ],
        }

    async def get_clan(self, clan_id):
        return (await self.list_clans())["data"][0]

    async def get_operations(self, map_name=None, limit=10):
        return {
            "total": 1,
            "sessions": [
                {
                    "map": map_name or "operation_bigcleanup",
                    "difficulty": 3,
                    "sessionDurationSeconds": 1200,
                    "endTime": "2026-10-22T05:00:00Z",
                    "participants": [{"username": "A"}],
                }
            ],
        }


class EmptyClient(FakeClient):
    async def get_auction_lots(self, item_id, limit=100):
        return {"total": 0, "lots": []}

    async def get_auction_history(self, item_id, limit=100, offset=0):
        return {"total": 0, "prices": []}


class TagClient(FakeClient):
    async def list_clans(self, limit=100, offset=0):
        payload = await super().list_clans(limit=limit, offset=offset)
        payload["data"][0]["tag"] = "RSHT"
        return payload


class ParenthesizedClanClient(FakeClient):
    async def list_clans(self, limit=100, offset=0):
        return {
            "totalClans": 2,
            "data": [
                {
                    "id": "p1",
                    "name": "Alpha (LONG)",
                    "tag": "FIELD1",
                    "level": 1,
                    "levelPoints": 1,
                    "alliance": "duty",
                    "memberCount": 1,
                    "leader": "A",
                },
                {
                    "id": "p2",
                    "name": "Beta",
                    "tag": "LONG",
                    "level": 1,
                    "levelPoints": 1,
                    "alliance": "freedom",
                    "memberCount": 1,
                    "leader": "B",
                },
            ],
        }


class CountingClanClient(FakeClient):
    def __init__(self):
        self.calls = []
        self.clans = [
            {
                "id": f"c{index}",
                "name": f"Clan {index}",
                "tag": f"T{index:03d}",
                "level": 1,
                "levelPoints": 1,
                "alliance": "duty",
                "memberCount": 1,
                "leader": "A",
            }
            for index in range(401)
        ]

    async def list_clans(self, limit=100, offset=0):
        self.calls.append((limit, offset))
        page = self.clans[offset : offset + limit]
        return {"totalClans": len(self.clans), "data": page}


class MainSmokeTests(unittest.IsolatedAsyncioTestCase):
    def make_plugin(self):
        plugin = StalzonePlugin(
            Context(),
            {
                "region": "eu",
                "api_base": "https://dapi.stalzone.com",
                "render_mode": "text",
                "lunar_enrich": False,
                "sc_core_fallback": False,
                "command_cooldown": 0,
            },
        )
        plugin._pass_now = datetime(
            2026, 11, 26, 12, 0, tzinfo=timezone(timedelta(hours=8))
        )
        return plugin

    async def test_help(self):
        text = await collect(self.make_plugin(), "/sz help")
        self.assertIn("STALZONE · 查询帮助", text)
        self.assertIn("/sz auction", text)

    async def test_help_image_is_cached(self):
        from PIL import Image

        plugin = self.make_plugin()
        first = await plugin._help_image()
        if first is None:
            self.skipTest("Pillow or CJK font unavailable")
        second = await plugin._help_image()
        self.assertEqual(first, second)
        self.assertTrue(first.exists())
        with Image.open(first) as image:
            self.assertEqual(image.size, (1600, 1100))

    async def test_usage_without_argument(self):
        text = await collect(self.make_plugin(), "/sz auction")
        self.assertIn("用法", text)

    async def test_missing_credentials_is_friendly(self):
        text = await collect(self.make_plugin(), "/sz emission")
        self.assertIn("未配置", text)

    async def test_bare_sz_triggers_without_slash(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        results = []
        async for item in plugin.sz_bare(FakeEvent("sz 拍卖 wg53")):
            results.append(item[1])
        text = "\n".join(results)
        self.assertIn("在售", text)
        self.assertIn("最近成交", text)

        event = FakeEvent("SZ 拍卖 wg53")
        first = []
        async for item in plugin.sz_bare(event):
            first.append(item[1])
        second = []
        async for item in plugin.sz(event):
            second.append(item[1])
        self.assertTrue(first)
        self.assertEqual(second, [])

    async def test_appraisal_command_and_usage(self):
        class AppraisalClient(FakeClient):
            region = "eu"

            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {
                    "total": 3,
                    "prices": [
                        {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "price": 8200, "time": "2026-11-09T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "price": 4000, "time": "2026-11-08T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
                    ],
                }

            async def get_auction_lots(self, item_id, limit=50):
                return {
                    "total": 2,
                    "lots": [
                        {"amount": 1, "currentPrice": 7800, "buyoutPrice": 7800, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "currentPrice": 6500, "buyoutPrice": 6500, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
                    ],
                }

        plugin = self.make_plugin()
        plugin._make_client = lambda: AppraisalClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz 估价 原子 红")
        self.assertIn("神器估价", text)
        self.assertIn("中位价", text)
        self.assertIn("最低成交", text)
        self.assertIn("等级明细", text)
        self.assertIn("+15", text)

        filtered = await collect(plugin, "/sz 估价 原子 红 +15")
        self.assertIn("神器估价", filtered)
        self.assertIn("+15", filtered)

        usage = await collect(plugin, "/sz 估价")
        self.assertIn("用法：/sz 估价", usage)

        no_quality = await collect(plugin, "/sz 估价 原子")
        self.assertIn("用法：/sz 估价", no_quality)

        attached = await collect(plugin, "/sz 估价 原子 金＋0")
        self.assertIn("神器估价", attached)

        non_artifact = await collect(plugin, "/sz 估价 AK-308 金")
        self.assertIn("不是神器", non_artifact)

        missing = await collect(plugin, "/sz 估价 马莲 金＋0")
        self.assertIn("马莲", missing)
        self.assertNotIn("金＋0", missing)

    async def test_appraisal_merges_sc_core_history_and_deduplicates(self):
        class AppraisalClient(FakeClient):
            region = "eu"

            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {
                    "total": 3,
                    "prices": [
                        {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "price": 8200, "time": "2026-11-09T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "price": 4000, "time": "2026-11-08T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
                    ],
                }

            async def get_auction_lots(self, item_id, limit=50):
                return {"total": 0, "lots": []}

        plugin = self.make_plugin()
        plugin.config["sc_core_fallback"] = True
        plugin._make_client = lambda: AppraisalClient()  # type: ignore[assignment]

        async def fake_sc_history(item_id, region, page, quality=None):
            self.assertEqual(item_id, "wg53")
            self.assertEqual(page, 1)
            self.assertEqual(quality, 4)
            return {
                "total": 2,
                "prices": [
                    {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00.000Z", "additional": {"qlt": 4, "ptn": 15}},
                    {"amount": 1, "price": 7500, "time": "2026-11-07T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                ],
            }

        plugin._fetch_sc_core_history_page = fake_sc_history  # type: ignore[assignment]
        result = await plugin._handle_appraisal(
            "原子 红 +15", event=FakeEvent("/sz 估价 原子 红 +15")
        )
        self.assertIsInstance(result, main_module.PluginReply)
        view = result.appraisal_view
        self.assertIsNotNone(view)
        self.assertEqual(view["sample_count"], 3)
        self.assertTrue(
            any("已合并第三方存档 1 条额外成交" in note for note in view["notes"])
        )

    def test_merge_appraisal_history_entries_deduplicates(self):
        official = [
            {
                "time": "2026-11-11T06:00:00Z",
                "price": 10000,
                "amount": 1,
                "additional": {"qlt": 4, "ptn": 15},
            },
            {
                "time": "2026-11-11T05:00:00Z",
                "price": 9000,
                "amount": 1,
                "additional": {"qlt": 4, "ptn": 15},
            },
        ]
        extra = [
            {
                "time": "2026-11-11T06:00:00.000Z",
                "price": "10,000",
                "amount": 1,
            },
            {
                "time": "2026-11-11T04:00:00Z",
                "price": 9500,
                "amount": 1,
                "additional": {"qlt": 4, "ptn": 15},
            },
        ]
        merged, added = main_module._merge_appraisal_history_entries(
            official, extra
        )
        self.assertEqual(len(merged), 3)
        self.assertEqual(added, 1)
        self.assertEqual(merged[0]["price"], 10000)
        self.assertEqual(
            merged[0]["additional"], {"qlt": 4, "ptn": 15}
        )
        self.assertEqual(merged[-1]["price"], 9500)

    async def test_appraisal_uses_sc_core_when_official_history_fails(self):
        class FailingHistoryClient(FakeClient):
            region = "eu"

            async def get_auction_history(self, item_id, limit=20, offset=0):
                raise RuntimeError("official history unavailable")

            async def get_auction_lots(self, item_id, limit=50):
                return {"total": 0, "lots": []}

        plugin = self.make_plugin()
        plugin.config["sc_core_fallback"] = True
        plugin._make_client = lambda: FailingHistoryClient()  # type: ignore[assignment]

        async def fake_sc_history(item_id, region, page, quality=None):
            return {
                "total": 1,
                "prices": [
                    {
                        "amount": 1,
                        "price": 7300,
                        "time": "2026-11-10T00:00:00Z",
                        "additional": {"qlt": 4, "ptn": 15},
                    }
                ],
            }

        plugin._fetch_sc_core_history_page = fake_sc_history  # type: ignore[assignment]
        result = await plugin._handle_appraisal(
            "原子 红 +15", event=FakeEvent("/sz 估价 原子 红 +15")
        )
        self.assertIsInstance(result, main_module.PluginReply)
        view = result.appraisal_view
        self.assertIsNotNone(view)
        self.assertEqual(view["sample_count"], 1)
        self.assertTrue(
            any(
                "官方成交历史暂时不可用，本次使用第三方存档成交" in note
                for note in view["notes"]
            )
        )

    async def test_appraisal_skips_sc_when_official_sample_is_enough(self):
        prices = [
            {
                "amount": 1,
                "price": 7000 + index,
                "time": f"2026-11-{1 + index // 10:02d}T{index % 10:02d}:00:00Z",
                "additional": {"qlt": 4, "ptn": 15},
            }
            for index in range(12)
        ]

        class EnoughHistoryClient(FakeClient):
            region = "eu"

            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {"total": len(prices), "prices": prices}

            async def get_auction_lots(self, item_id, limit=50):
                return {"total": 0, "lots": []}

        plugin = self.make_plugin()
        plugin.config["sc_core_fallback"] = True
        plugin._make_client = lambda: EnoughHistoryClient()  # type: ignore[assignment]
        sc_calls = []

        async def fake_sc_history(item_id, region, page, quality=None):
            sc_calls.append((item_id, page, quality))
            return {"total": 1, "prices": []}

        plugin._fetch_sc_core_history_page = fake_sc_history  # type: ignore[assignment]
        result = await plugin._handle_appraisal(
            "原子 红 +15", event=FakeEvent("/sz 估价 原子 红 +15")
        )
        self.assertIsInstance(result, main_module.PluginReply)
        self.assertEqual(sc_calls, [])
        view = result.appraisal_view
        self.assertIsNotNone(view)
        self.assertTrue(
            any(
                "已达合并阈值" in note and "未调用第三方存档" in note
                for note in view["notes"]
            )
        )

    async def test_appraisal_candidates_use_candidate_card(self):
        plugin = self.make_plugin()
        candidates = [
            plugin.item_index.get("wg53"),
            plugin.item_index.get("ljn2"),
        ]
        candidates = [item for item in candidates if item]
        self.assertGreaterEqual(len(candidates), 2)
        plugin._resolve_item = lambda _query: (None, candidates)  # type: ignore[assignment]
        result = await plugin._handle_appraisal(
            "马莲 金", event=FakeEvent("/sz 估价 马莲 金")
        )
        self.assertIsInstance(result, main_module.PluginReply)
        self.assertEqual(result.sub, "candidates")
        self.assertIsNotNone(result.candidate_view)

    async def test_appraisal_image_card(self):
        from image_renderer import find_cjk_font

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")

        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", path)

        class AppraisalClient(FakeClient):
            region = "eu"

            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {
                    "prices": [
                        {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                        {"amount": 1, "price": 8200, "time": "2026-11-09T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                    ]
                }

            async def get_auction_lots(self, item_id, limit=50):
                return {
                    "lots": [
                        {"amount": 1, "currentPrice": 7800, "buyoutPrice": 7800, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                    ]
                }

        plugin = self.make_plugin()
        plugin.config["render_mode"] = "image"
        plugin._make_client = lambda: AppraisalClient()  # type: ignore[assignment]
        results = [
            item async for item in plugin.sz(ImageEvent("/sz 估价 原子 红 +15"))
        ]
        self.assertEqual(results[0][0], "image")
        path = Path(results[0][1])
        self.assertTrue(path.exists())
        try:
            from PIL import Image

            with Image.open(path) as image:
                self.assertEqual(image.width, 1280)
        finally:
            path.unlink(missing_ok=True)

    def test_bare_sz_requires_trailing_space(self):
        self.assertIsNone(re.match(SZ_BARE_RE, "sz"))
        self.assertIsNone(re.match(SZ_BARE_RE, "szabc"))
        self.assertIsNotNone(re.match(SZ_BARE_RE, "sz 拍卖 原子"))
        self.assertIsNotNone(re.match(SZ_BARE_RE, "SZ help"))
        self.assertIsNotNone(re.match(SZ_BARE_RE, "stalzone 拍卖"))

    async def test_auction_region_suffix(self):
        seen: list[str | None] = []

        class RegionClient(FakeClient):
            def __init__(self, region):
                self.region = region

        def make_client(region=None):
            seen.append(region)
            return RegionClient(region or "ru")

        plugin = self.make_plugin()
        plugin._make_client = make_client  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 wg53 eu")
        self.assertIn("在售", text)
        self.assertEqual(seen[-1], "eu")
        await collect(plugin, "/sz 拍卖 wg53")
        self.assertIsNone(seen[-1])

        history_seen: list[str | None] = []

        def make_history_client(region=None):
            history_seen.append(region)
            return RegionClient(region or "ru")

        plugin._make_client = make_history_client  # type: ignore[assignment]
        await collect(plugin, "/sz 拍卖历史 KS-12 ru")
        self.assertEqual(history_seen[-1], "ru")

    async def test_auction_uses_mapped_auction_id(self):
        seen: list[tuple[str, str]] = []

        class MappingClient(FakeClient):
            async def get_auction_lots(self, item_id, limit=50):
                seen.append(("lots", item_id))
                return await super().get_auction_lots(item_id, limit)

            async def get_auction_history(self, item_id, limit=20, offset=0):
                seen.append(("history", item_id))
                return await super().get_auction_history(item_id, limit, offset)

        plugin = self.make_plugin()
        from item_index import ItemIndex

        plugin.item_index = ItemIndex(
            PLUGIN_ROOT / "item_index.json",
            details_path=PLUGIN_ROOT / "item_details.json",
        )
        plugin._make_client = lambda: MappingClient()  # type: ignore[assignment]

        text = await collect(plugin, "/sz 拍卖 护甲零件包（大师）")
        self.assertIn("在售", text)
        self.assertTrue(seen)
        self.assertTrue(all(item_id == "1rlkq" for _, item_id in seen), seen)

        seen.clear()
        await collect(plugin, "/sz 拍卖历史 jRe3XTrk")
        self.assertTrue(seen)
        self.assertTrue(all(item_id == "1rlkq" for _, item_id in seen), seen)

    async def test_auction_success(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 wg53")
        self.assertIn("在售", text)
        self.assertIn("最近成交", text)
        self.assertIn("1,000", text)

    async def test_auction_date_history_only(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 原子 粉 26.10.22 20")
        self.assertIn("历史成交", text)
        self.assertNotIn("在售", text)
        self.assertIn("截至 2026/10/22", text)
        self.assertIn("最多 20 条", text)
        self.assertIn("1,000", text)

    async def test_auction_count_without_quality_is_rejected(self):
        text = await collect(self.make_plugin(), "/sz 拍卖 原子 26.10.22 20")
        self.assertIn("需要同时指定品质和时间", text)

    async def test_dated_history_walks_200_at_a_time(self):
        class PagedClient:
            region = "eu"

            def __init__(self, prices):
                self.prices = prices
                self.offsets = []

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.offsets.append(offset)
                return {
                    "total": len(self.prices),
                    "prices": self.prices[offset : offset + limit],
                }

        base = datetime(2026, 10, 22, tzinfo=timezone.utc)
        prices = [
            {
                "amount": 1,
                "price": 100000 + index,
                "time": (base - timedelta(hours=index)).isoformat().replace(
                    "+00:00", "Z"
                ),
                "additional": {"qlt": 3 if index % 2 == 0 else 0},
            }
            for index in range(1200)
        ]
        before = datetime(2026, 9, 15, 23, 59, 59, tzinfo=timezone.utc)
        client = PagedClient(prices)
        payload, errors = await self.make_plugin()._fetch_dated_history(
            client,
            "wg53",
            before=before,
            quality_filter=3,
            limit=20,
        )
        self.assertEqual(errors, [])
        matching = [
            entry
            for entry in payload["prices"]
            if entry["additional"]["qlt"] == 3
        ]
        self.assertGreaterEqual(len(matching), 20)
        for entry in payload["prices"]:
            timestamp = datetime.fromisoformat(entry["time"].replace("Z", "+00:00"))
            self.assertLessEqual(timestamp, before)
        self.assertEqual(
            client.offsets,
            [200 * index for index in range(len(client.offsets))],
        )
        self.assertGreater(len(client.offsets), 1)

    async def test_normal_auction_uses_small_limits(self):
        class RecordingClient(FakeClient):
            def __init__(self):
                self.calls = []

            async def get_auction_lots(self, item_id, limit=50):
                self.calls.append(("lots", limit))
                return await super().get_auction_lots(item_id, limit=limit)

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.calls.append(("history", limit, offset))
                return await super().get_auction_history(
                    item_id, limit=limit, offset=offset
                )

        client = RecordingClient()
        plugin = self.make_plugin()
        plugin._make_client = lambda: client  # type: ignore[assignment]
        await collect(plugin, "/sz 拍卖 wg53")
        self.assertIn(("lots", 100), client.calls)
        self.assertIn(("history", 100, 0), client.calls)

        dated = RecordingClient()
        plugin._make_client = lambda: dated  # type: ignore[assignment]
        await collect(plugin, "/sz 拍卖 原子 粉 26.10.22 20")
        self.assertIn(("history", 200, 0), dated.calls)
        self.assertNotIn(("lots", 100), dated.calls)

    async def test_update_command_dispatches_to_updater(self):
        plugin = self.make_plugin()
        called = []

        async def fake_update(event):
            called.append(event)
            return "updater-called"

        plugin._handle_self_update = fake_update  # type: ignore[assignment]
        text = await collect(plugin, "/sz 更新")
        self.assertIn("updater-called", text)
        self.assertEqual(len(called), 1)

    async def test_alert_whitelist_commands_share_config(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

        plugin = self.make_plugin()
        plugin.config["emission_group_blacklist"] = ["111"]
        added = await plugin._handle_alert_setting("白名单 111", AdminEvent(""))
        self.assertIn("已加入", added)
        self.assertEqual(plugin.config["emission_group_whitelist"], ["111"])
        self.assertEqual(plugin.config["emission_group_blacklist"], [])
        removed = await plugin._handle_alert_setting("黑名单 111", AdminEvent(""))
        self.assertIn("移除", removed)
        self.assertEqual(plugin.config["emission_group_whitelist"], [])
        readded = await plugin._handle_alert_setting("白名单 111", AdminEvent(""))
        self.assertIn("已加入", readded)
        self.assertEqual(plugin.config["emission_group_whitelist"], ["111"])

    def test_grouped_config_migration_and_nested_values(self):
        class GroupedConfig(dict):
            def save_config(self):
                return None

        config = GroupedConfig(
            {"region": "na", "api": {"region": "ru"}, "display": {}}
        )
        plugin = StalzonePlugin(Context(), config)
        self.assertNotIn("region", config)
        self.assertEqual(config["api"]["region"], "na")
        self.assertEqual(plugin._cfg("region"), "na")
        config["api"]["region"] = "eu"
        self.assertEqual(plugin._cfg("region"), "eu")
        config["api"]["region"] = "ru"
        self.assertEqual(plugin._cfg("region"), "ru")
        plugin._set_cfg("region", "sea")
        self.assertEqual(config["api"]["region"], "sea")
        self.assertNotIn("region", config)

    async def test_region_and_auction_mode_commands(self):
        plugin = self.make_plugin()
        self.assertIn("EU", plugin._handle_set_region("eu"))
        self.assertEqual(plugin.config["region"], "eu")
        self.assertIn("全部显示", plugin._handle_auction_mode("1"))
        self.assertEqual(plugin.config["auction_display_mode"], "full")
        self.assertIn("聚合显示", plugin._handle_auction_mode("聚合"))
        self.assertEqual(plugin.config["auction_display_mode"], "aggregate")
        self.assertIn("只能", plugin._handle_set_region("地心"))

    async def test_api_timeout_command_updates_config(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

        plugin = self.make_plugin()
        results = []
        async for item in plugin.sz(AdminEvent("/sz 超时设置 30")):
            results.append(item[1])
        self.assertIn("30", "\n".join(results))
        self.assertEqual(plugin.config["api_timeout"], 30)
        self.assertEqual(plugin._api_timeout(), 30.0)

        results = []
        async for item in plugin.sz(AdminEvent("/sz 超时设置 20s")):
            results.append(item[1])
        self.assertIn("20", "\n".join(results))
        self.assertEqual(plugin.config["api_timeout"], 20)

        results = []
        async for item in plugin.sz(AdminEvent("/sz 超时设置 查看")):
            results.append(item[1])
        self.assertIn("20", "\n".join(results))

        results = []
        async for item in plugin.sz(AdminEvent("/sz 超时设置 1")):
            results.append(item[1])
        self.assertIn("5–60", "\n".join(results))
        self.assertEqual(plugin.config["api_timeout"], 20)

        results = []
        async for item in plugin.sz(AdminEvent("/sz 超时设置")):
            results.append(item[1])
        self.assertIn("用法：", "\n".join(results))
        self.assertIn("参数：", "\n".join(results))

        results = []
        async for item in plugin.sz(FakeEvent("/sz 超时设置 30")):
            results.append(item[1])
        self.assertIn("仅 AstrBot 管理员", "\n".join(results))
        self.assertEqual(plugin.config["api_timeout"], 20)

    def test_group_owner_and_admin_are_privileged(self):
        class RawEvent:
            role = "member"

            def is_admin(self):
                return False

            def __init__(self, role):
                self.message_obj = types.SimpleNamespace(
                    raw_message={"sender": {"role": role}},
                    sender=types.SimpleNamespace(user_id="1"),
                    group=None,
                )

        self.assertTrue(
            StalzonePlugin._event_is_admin(RawEvent("owner"))
        )
        self.assertTrue(
            StalzonePlugin._event_is_admin(RawEvent("admin"))
        )
        self.assertFalse(
            StalzonePlugin._event_is_admin(RawEvent("member"))
        )

    async def test_diag_requires_privilege_and_sz_stops_event(self):
        class MemberEvent(FakeEvent):
            role = "member"

            def is_admin(self):
                return False

            def stop_event(self):
                self.stopped = True

        plugin = self.make_plugin()
        event = MemberEvent("/sz diag")
        results = [item[1] async for item in plugin.sz(event)]
        self.assertIn("仅 AstrBot 管理员", "\n".join(results))
        self.assertTrue(event._has_send_oper)
        self.assertTrue(event.stopped)

    async def test_missing_argument_usage_blocks(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

        plugin = self.make_plugin()
        for command in (
            "/sz 拍卖",
            "/sz 物品",
            "/sz 玩家",
            "/sz 调整",
            "/sz 通行证计算",
            "/sz 战队",
            "/sz 候选",
        ):
            text = await collect(plugin, command)
            self.assertIn("用法：", text, command)
            self.assertIn("示例：", text, command)
        for command in (
            "/sz 风暴提醒",
            "/sz 默认区服",
            "/sz 拍卖显示模式",
        ):
            results = []
            async for item in plugin.sz(AdminEvent(command)):
                results.append(item[1])
            text = "\n".join(results)
            self.assertIn("用法：", text, command)
            self.assertIn("参数：", text, command)

    async def test_missing_argument_renders_usage_image(self):
        from image_renderer import find_cjk_font

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")

        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", path)

        plugin = self.make_plugin()
        plugin.config["render_mode"] = "image"
        cache_dir = tempfile.TemporaryDirectory()
        self.addCleanup(cache_dir.cleanup)
        plugin._help_cache_dir = Path(cache_dir.name)

        results = [item async for item in plugin.sz(ImageEvent("/sz 拍卖"))]
        self.assertEqual(results[0][0], "image")
        image_path = Path(results[0][1])
        self.assertTrue(image_path.exists())
        self.assertGreater(image_path.stat().st_size, 1024)
        self.assertEqual(image_path.parent.name, "usage")

        cached = await plugin._usage_image("auction")
        self.assertEqual(cached, image_path)
        repeated = [item async for item in plugin.sz(ImageEvent("/sz 拍卖"))]
        self.assertEqual(repeated[0][1], str(image_path))

    def test_all_usage_blocks_render(self):
        from image_renderer import find_cjk_font, render_usage_card

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        for key, text in main_module.USAGE.items():
            with self.subTest(command=key):
                title, code, accent = main_module.USAGE_META.get(
                    key, ("指令说明", "COMMAND", "#FFB454")
                )
                path = render_usage_card(
                    text, title=title, code=code, accent=accent
                )
                self.assertIsNotNone(path)
                try:
                    self.assertTrue(path.exists())
                    self.assertGreater(path.stat().st_size, 1024)
                finally:
                    path.unlink(missing_ok=True)

    async def test_llm_tools_render_query_images(self):
        from image_renderer import find_cjk_font

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")

        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", path)

        plugin = self.make_plugin()
        plugin.config["render_mode"] = "image"
        plugin._make_client = lambda region=None: FakeClient()  # type: ignore[assignment]
        cache_dir = tempfile.TemporaryDirectory()
        self.addCleanup(cache_dir.cleanup)
        plugin._help_cache_dir = Path(cache_dir.name)
        calls = (
            ("llm_auction", ("原子",), {}),
            ("llm_auction_history", ("原子",), {}),
            ("llm_item", ("原子",), {}),
            ("llm_player", ("Test-1",), {}),
            ("llm_emission", (), {}),
            ("llm_balance", ("AK-308",), {}),
            ("llm_pass", (15, 15, 20), {}),
        )
        for name, args, kwargs in calls:
            with self.subTest(tool=name):
                results = [
                    item
                    async for item in getattr(plugin, name)(
                        ImageEvent("/sz"), *args, **kwargs
                    )
                ]
                self.assertEqual(results[0][0], "image")
                self.assertTrue(Path(results[0][1]).exists())

    async def test_llm_auction_composes_parameters(self):
        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", path)

        plugin = self.make_plugin()
        plugin.config["render_mode"] = "image"
        captured = []

        async def fake_auction(query, **kwargs):
            captured.append(query)
            return f"拍卖参数：{query}"

        plugin._handle_auction = fake_auction  # type: ignore[assignment]
        [item async for item in plugin.llm_auction(
            ImageEvent("/sz"),
            "原子",
            quality="粉",
            affix="抑制器",
            date="2026-10-28",
            quantity=20,
        )]
        self.assertEqual(captured, ["原子 粉 抑制器 2026.10.28 20"])

    async def test_llm_tools_can_be_disabled(self):
        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", path)

        plugin = self.make_plugin()
        plugin.config["llm_tools_enabled"] = False
        results = [
            item async for item in plugin.llm_item(ImageEvent("/sz"), "原子")
        ]
        self.assertEqual(results[0][0], "plain")
        self.assertIn("已关闭", results[0][1])

    async def test_item_db_command_requires_admin(self):
        text = await collect(self.make_plugin(), "/sz 物品库检查")
        self.assertIn("管理员", text)

    def test_runtime_item_index_survives_plugin_updates(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            bundled = base / "bundled_item_index.json"
            runtime = base / "item_index.json"

            def write(path, stamp, item_id, source=None):
                item = {"id": item_id, "en": item_id, "zh": item_id}
                if source:
                    item["source"] = source
                path.write_text(
                    json.dumps(
                        {
                            "generated_at": stamp,
                            "items": [item],
                        }
                    ),
                    encoding="utf-8",
                )

            write(bundled, "2026-11-11", "old")
            plugin = self.make_plugin()
            selected = plugin._ensure_runtime_item_index(
                base, bundled_path=bundled
            )
            self.assertEqual(selected, runtime)
            self.assertIn('"old"', runtime.read_text(encoding="utf-8"))

            write(runtime, "2026-12-02", "new")
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            self.assertIn('"new"', runtime.read_text(encoding="utf-8"))

            write(bundled, "2026-12-03", "bundle-new")
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            self.assertIn('"bundle-new"', runtime.read_text(encoding="utf-8"))

            runtime.unlink()
            backup = base / "item_db_backups" / "20261204" / "item_index.json"
            backup.parent.mkdir(parents=True)
            write(backup, "2026-12-04", "backup-new")
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            self.assertIn('"backup-new"', runtime.read_text(encoding="utf-8"))

            # Same calendar day must still compare full timestamps, otherwise
            # a later package build cannot refresh an older runtime copy.
            write(runtime, "2026-12-02T10:00:00+08:00", "runtime-10")
            write(bundled, "2026-12-02T12:00:00+08:00", "bundle-12")
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            self.assertIn('"bundle-12"', runtime.read_text(encoding="utf-8"))

            # A later package refresh must not discard official items that a
            # runtime /sz 检查 discovered after the previous package build.
            write(
                runtime,
                "2026-12-02T11:00:00+08:00",
                "runtime-official",
                source="official",
            )
            write(
                bundled,
                "2026-12-02T12:00:00+08:00",
                "bundle-12",
                source="official",
            )
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            payload = json.loads(runtime.read_text(encoding="utf-8"))
            ids = {item["id"] for item in payload["items"]}
            self.assertEqual(ids, {"bundle-12", "runtime-official"})
            self.assertEqual(payload["count"], 2)
            self.assertEqual(payload["official_count"], 2)

    def test_runtime_newer_index_gets_bundled_supplemental_items(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            bundled = base / "bundled_item_index.json"
            runtime = base / "item_index.json"
            runtime.write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-12T01:00:00+08:00",
                        "items": [
                            {
                                "id": "IGKhe6El",
                                "en": "Pack of Armor Components (Newbie)",
                                "zh": "护甲零件包（新手）",
                                "source": "supplemental",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            bundled.write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-11T12:00:00+08:00",
                        "items": [
                            {
                                "id": "IGKhe6El",
                                "en": "Pack of Armor Components (Newbie)",
                                "zh": "护甲零件包（新手）",
                                "source": "supplemental",
                                "auction_id": "7l1mr",
                            },
                            {
                                "id": "jRe3XTrk",
                                "en": "Pack of Armor Components (Master)",
                                "zh": "护甲零件包（大师）",
                                "source": "supplemental",
                                "auction_id": "1rlkq",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            plugin = self.make_plugin()
            plugin._ensure_runtime_item_index(base, bundled_path=bundled)
            payload = json.loads(runtime.read_text(encoding="utf-8"))
            by_id = {item["id"]: item for item in payload["items"]}
            self.assertEqual(by_id["IGKhe6El"]["auction_id"], "7l1mr")
            self.assertEqual(by_id["IGKhe6El"]["zh"], "护甲零件包（新手）")
            self.assertEqual(by_id["jRe3XTrk"]["auction_id"], "1rlkq")
            self.assertEqual(payload["count"], 2)
            self.assertEqual(payload["supplemental_count"], 2)

    def test_runtime_icons_override_bundled_icons(self):
        plugin = self.make_plugin()
        first, second = plugin._local_icon_paths("ljn2")
        self.assertEqual(first, plugin._cache_dir() / "item_icons" / "ljn2.png")
        self.assertEqual(second, Path(main_module.__file__).with_name("item_icons") / "ljn2.png")

        icon_dir = plugin._cache_dir() / "item_icons"
        icon_dir.mkdir(parents=True, exist_ok=True)
        (icon_dir / "runtime-only-icon.png").write_bytes(b"png")
        light, missing, _note = plugin._choose_update_asset(
            {"items": [{"id": "runtime-only-icon", "cat": "weapon/rifle"}]}
        )
        self.assertFalse(light)
        self.assertEqual(missing, 0)

    async def test_item_db_check_acknowledges_and_sends_result(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

            async def send(self, chain):
                sent.append(chain)

        sent = []
        plugin = self.make_plugin()

        class FakeChain:
            @staticmethod
            def message(text):
                return ("plain", text)

        async def fake_update(event):
            return "物品库检查完成：新增 1"

        plugin._run_item_db_update = fake_update  # type: ignore[assignment]
        with patch.object(main_module, "MessageChain", FakeChain):
            text = await plugin._handle_item_db_check(AdminEvent("/sz 检查"))
            self.assertIn("已开始", text)
            task = plugin._item_db_task
            self.assertIsNotNone(task)
            await task
        self.assertIsNone(plugin._item_db_task)
        self.assertEqual(len(sent), 1)
        self.assertIn("新增 1", str(sent[0]))

    async def test_item_db_check_rejects_concurrent_run(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

            async def send(self, chain):
                return None

        plugin = self.make_plugin()
        release = asyncio.Event()
        started = asyncio.Event()

        async def slow_update(event):
            started.set()
            await release.wait()
            return "完成"

        plugin._run_item_db_update = slow_update  # type: ignore[assignment]
        event = AdminEvent("/sz 检查")
        first = await plugin._handle_item_db_check(event)
        self.assertIn("已开始", first)
        await started.wait()
        second = await plugin._handle_item_db_check(event)
        self.assertIn("已有", second)
        release.set()
        await plugin._item_db_task
        self.assertIsNone(plugin._item_db_task)

    async def test_alias_list_and_item_card_include_builtin_aliases(self):
        plugin = self.make_plugin()
        listed = await plugin._handle_alias_list(
            FakeEvent("/sz 别名列表 钢刺球"), "钢刺球"
        )
        self.assertIn("内置别名：钢刺猬、钢铁刺猬", listed)
        self.assertIn("自定义别名：无", listed)
        reply = await plugin._handle_item("钢刺球")
        self.assertIn("钢刺猬", reply.text)

    async def test_version_check_does_not_update(self):
        plugin = self.make_plugin()

        async def latest():
            return {"tag_name": "v9.9.9", "assets": []}

        plugin._fetch_latest_release = latest  # type: ignore[assignment]
        text = await plugin._handle_version_check()
        self.assertIn(f"v{main_module.PLUGIN_VERSION}", text)
        self.assertIn("v9.9.9", text)
        self.assertIn("可使用 /sz 更新", text)

    async def test_self_update_latest_and_admin_guard(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

            async def send(self, chain):
                return None

        class MemberEvent(FakeEvent):
            role = "member"

            def is_admin(self):
                return False

        plugin = self.make_plugin()

        async def latest():
            return {"tag_name": f"v{main_module.PLUGIN_VERSION}", "assets": []}

        plugin._fetch_latest_release = latest  # type: ignore[assignment]
        latest_text = await plugin._handle_self_update(AdminEvent("/sz 更新"))
        self.assertIn("已是最新版本", latest_text)
        denied = await plugin._handle_self_update(MemberEvent("/sz 更新"))
        self.assertIn("管理员", denied)

    async def test_self_update_flow_uses_light_package_and_backs_up(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

            async def send(self, chain):
                return None

        plugin = self.make_plugin()
        calls = []

        async def latest():
            return {
                "tag_name": "v9.9.9",
                "assets": [
                    {
                        "name": main_module.UPDATE_LIGHT_ASSET_NAME,
                        "browser_download_url": "https://example.invalid/light.zip",
                    },
                    {
                        "name": main_module.UPDATE_ASSET_NAME,
                        "browser_download_url": "https://example.invalid/full.zip",
                    },
                ],
            }

        async def index(_tag):
            return {"items": []}

        async def download(_url, destination):
            destination.write_bytes(b"x" * 2048)

        plugin._fetch_latest_release = latest  # type: ignore[assignment]
        plugin._fetch_release_item_index = index  # type: ignore[assignment]
        plugin._download_update_asset = download  # type: ignore[assignment]
        plugin._backup_plugin_dir = lambda root, backup: calls.append(
            ("backup", root, backup)
        )  # type: ignore[assignment]
        plugin._apply_update_zip = lambda *args: calls.append(
            ("apply", *args)
        )  # type: ignore[assignment]
        scheduled = []
        plugin._schedule_plugin_reload = lambda **kwargs: scheduled.append(
            kwargs
        ) or False  # type: ignore[assignment]
        event = AdminEvent("/sz 更新")
        text = await plugin._handle_self_update(event)
        self.assertIn("更新已安装", text)
        self.assertIn("轻量包", text)
        self.assertTrue(any(call[0] == "backup" for call in calls))
        self.assertTrue(any(call[0] == "apply" for call in calls))
        self.assertIs(scheduled[0]["event"], event)
        self.assertIn("热重载完成", scheduled[0]["notify_text"])

    def test_item_db_icon_status_accepts_official_full_gaps(self):
        plugin = self.make_plugin()
        full = {
            "matched": 2621,
            "total": 2636,
            "ratio": 2621 / 2636,
            "missing": [f"x{i}" for i in range(15)],
        }
        self.assertIn("完整", plugin._item_db_icon_status(full))
        light = {
            "matched": 828,
            "total": 2636,
            "ratio": 828 / 2636,
            "missing": [f"x{i}" for i in range(1808)],
        }
        self.assertIn("不完整", plugin._item_db_icon_status(light))

    async def test_item_db_runtime_update_preserves_chinese_and_writes_slots(self):
        plugin = self.make_plugin()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            data = root / "data"
            data.mkdir()
            index_path = root / "item_index.json"
            index_path.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": "abc",
                                "en": "Old Gun",
                                "ru": "Старая",
                                "zh": "旧枪",
                                "zh_source": "exact",
                                "cat": "weapon/rifle",
                                "source": "official",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            plugin.item_index = main_module.ItemIndex(
                index_path,
                overrides_path=data / "item_name_overrides.json",
                aliases_path=data / "item_aliases.json",
            )
            plugin._cache_dir = lambda: data  # type: ignore[assignment]

            async def status(_event, _text):
                return None

            async def no_full(_event):
                return False, "skip"

            downloaded_urls = []

            async def download(_url, destination, *, timeout=180.0):
                downloaded_urls.append(_url)
                with zipfile.ZipFile(destination, "w") as archive:
                    archive.writestr(
                        "db-main/ru/items/weapon/rifle/abc.json",
                        json.dumps(
                            {"name": {"lines": {"en": "New Gun", "ru": "Новая"}}}
                        ),
                    )
                    archive.writestr(
                        "db-main/ru/items/supply/food/food1.json",
                        json.dumps(
                            {
                                "name": {
                                    "key": "item.food.food1.name",
                                    "lines": {"en": "Food", "ru": "Еда"},
                                }
                            }
                        ),
                    )
                    for index in range(100):
                        archive.writestr(
                            f"db-main/ru/items/other/misc/filler{index}.json",
                            json.dumps(
                                {
                                    "name": {
                                        "lines": {"en": f"Filler {index}"}
                                    }
                                }
                            ),
                        )
                    archive.writestr(
                        "db-main/ru/icons/weapon/rifle/abc.png",
                        bytes([137]) + b"PNG" + bytes([13, 10, 26, 10]) + b"x",
                    )
                    archive.writestr(
                        "db-main/ru/icons/supply/food/food1.png",
                        bytes([137]) + b"PNG" + bytes([13, 10, 26, 10]) + b"x",
                    )

            async def commit():
                return "abc123"

            plugin._update_status = status  # type: ignore[assignment]
            plugin._install_item_db_full_icons = no_full  # type: ignore[assignment]
            plugin._download_update_asset = download  # type: ignore[assignment]
            plugin._fetch_official_commit = commit  # type: ignore[assignment]
            text = await plugin._run_item_db_update(FakeEvent("/sz"))
            self.assertIn("物品库检查/补全完成", text)
            self.assertTrue(
                downloaded_urls
                and downloaded_urls[0].endswith("/archive/abc123.zip")
            )
            merged = json.loads(index_path.read_text(encoding="utf-8"))
            by_id = {item["id"]: item for item in merged["items"]}
            self.assertEqual(by_id["abc"]["zh"], "旧枪")
            self.assertEqual(by_id["food1"]["zh"], "Food")
            self.assertEqual(merged["official_commit"], "abc123")
            override_text = (data / "item_name_overrides.json").read_text(
                encoding="utf-8"
            )
            overrides = json.loads(strip_json_comments(override_text))
            self.assertEqual(overrides["food1"], "")
            self.assertEqual(overrides["abc"], "旧枪")
            self.assertIn("// en: Food", override_text)
            self.assertIn("| key: item.food.food1.name", override_text)
            self.assertTrue((data / "item_icons" / "food1.png").is_file())
            baseline = json.loads(
                (data / "item_name_defaults.json").read_text(encoding="utf-8")
            )
            self.assertEqual(baseline["defaults"]["abc"], "旧枪")
            self.assertEqual(baseline["defaults"]["food1"], "")

            async def unexpected_download(*_args, **_kwargs):
                raise AssertionError("official archive should not be downloaded")

            plugin._download_update_asset = unexpected_download  # type: ignore[assignment]
            second = await plugin._run_item_db_update(FakeEvent("/sz"))
            self.assertIn("无需重新下载", second)

    async def test_self_update_package_choice(self):
        plugin = self.make_plugin()
        light, missing, _reason = plugin._choose_update_asset(
            {
                "items": [
                    {"id": "g4v2p", "cat": "weapon/melee"},
                ]
            }
        )
        self.assertFalse(light)
        self.assertEqual(missing, 0)
        known_iconless, known_missing, _reason = plugin._choose_update_asset(
            {
                "items": [
                    {"id": "1rk6g", "cat": "armor/clothes"},
                    {"id": "5lrg1", "cat": "armor/combined"},
                    {"id": "96jyz", "cat": "attachment/accessory"},
                    {"id": "3gp95", "cat": "attachment/mag"},
                ]
            }
        )
        self.assertFalse(known_iconless)
        self.assertEqual(known_missing, 0)
        full, missing, reason = plugin._choose_update_asset(
            {
                "items": [
                    {"id": "not-an-icon", "cat": "weapon/rifle"},
                ]
            }
        )
        self.assertTrue(full)
        self.assertEqual(missing, 1)
        self.assertIn("完整包", reason)
        self.assertEqual(main_module._version_key("v1.5.2"), (1, 5, 2))

    def test_auto_update_schedule_and_default_disabled_migration(self):
        cst = timezone(timedelta(hours=8))
        due = main_module.StalzonePlugin._auto_update_due
        self.assertTrue(due(datetime(2026, 11, 28, 12, tzinfo=cst), None))
        # No configured time: startup check, then every 24 hours.
        now = datetime(2026, 11, 28, 12, tzinfo=cst)
        self.assertFalse(due(now, now - timedelta(hours=23)))
        self.assertTrue(due(now, now - timedelta(hours=24)))
        # Configured daily time, e.g. 04:30 UTC+8.
        yesterday = datetime(2026, 11, 27, 23, 0, tzinfo=cst)
        self.assertFalse(
            due(datetime(2026, 11, 28, 4, 29, tzinfo=cst), yesterday, "04:30")
        )
        self.assertTrue(
            due(datetime(2026, 11, 28, 4, 30, tzinfo=cst), yesterday, "04:30")
        )
        self.assertTrue(
            due(
                datetime(2026, 11, 28, 4, 30, tzinfo=cst),
                datetime(2026, 11, 28, 4, 20, tzinfo=cst),
                "04:30",
            )
        )
        self.assertFalse(
            due(
                datetime(2026, 11, 28, 4, 30, tzinfo=cst),
                datetime(2026, 11, 28, 4, 25, tzinfo=cst),
                "04:30",
            )
        )
        self.assertFalse(
            due(
                datetime(2026, 11, 28, 5, 0, tzinfo=cst),
                datetime(2026, 11, 28, 4, 31, tzinfo=cst),
                "04:30",
            )
        )
        # Invalid time falls back to the 24-hour interval.
        self.assertTrue(due(now, now - timedelta(hours=24), "25:99"))
        with tempfile.TemporaryDirectory() as raw:
            plugin = self.make_plugin()
            self.assertFalse(plugin._cfg_bool("auto_update", False))
            root = Path(raw)
            (root / "auto_update_default_v1.marker").write_text(
                "1", encoding="utf-8"
            )
            plugin.config["auto_update"] = True
            plugin._migrate_auto_update_disabled(root)
            self.assertFalse(plugin._cfg_bool("auto_update", False))
            self.assertTrue(
                (root / "auto_update_default_v2.marker").is_file()
            )
            plugin.config["auto_update"] = True
            plugin._migrate_auto_update_disabled(root)
            self.assertTrue(plugin._cfg_bool("auto_update", False))

    def test_auto_update_command_toggle_and_time(self):
        plugin = self.make_plugin()
        self.assertIn("已关闭", plugin._handle_auto_update(""))
        opened = plugin._handle_auto_update("开启 04:30")
        self.assertIn("已开启", opened)
        self.assertIn("04:30", opened)
        self.assertTrue(plugin._cfg_bool("auto_update", False))
        self.assertEqual(plugin._cfg("auto_update_time", ""), "04:30")
        timed = plugin._handle_auto_update("时间 23:15")
        self.assertIn("23:15", timed)
        self.assertEqual(plugin._cfg("auto_update_time", ""), "23:15")
        cleared = plugin._handle_auto_update("清除时间")
        self.assertIn("已清除", cleared)
        self.assertEqual(plugin._cfg("auto_update_time", ""), "")
        self.assertIn("时间格式", plugin._handle_auto_update("开启 25:00"))
        closed = plugin._handle_auto_update("关闭")
        self.assertIn("已关闭", closed)
        self.assertFalse(plugin._cfg_bool("auto_update", False))

    async def test_auto_update_command_dispatch_and_group_admin(self):
        plugin = self.make_plugin()
        denied = await collect(plugin, "/sz 自动更新 开启 04:30")
        self.assertIn("仅 AstrBot 管理员", denied)
        self.assertFalse(plugin._cfg_bool("auto_update", False))

        class GroupAdminEvent(FakeEvent):
            def __init__(self, text: str):
                super().__init__(text)
                self.message_obj = types.SimpleNamespace(
                    raw_message={"sender": {"role": "admin"}},
                    sender=types.SimpleNamespace(user_id="1"),
                    group=None,
                )

        results = []
        async for item in plugin.sz(
            GroupAdminEvent("/sz 自动更新 开启 04:30")
        ):
            results.append(item[1])
        text = chr(10).join(results)
        self.assertIn("已开启", text)
        self.assertTrue(plugin._cfg_bool("auto_update", False))
        self.assertEqual(plugin._cfg("auto_update_time", ""), "04:30")

    def test_arsenal_refresh_modes(self):
        plugin = self.make_plugin()
        plugin._arsenal_cache_region = plugin._region()
        now = datetime.now(timezone.utc)
        plugin._arsenal_generated_at = now.isoformat()
        self.assertFalse(plugin._arsenal_cache_stale())
        plugin._arsenal_generated_at = (
            now - timedelta(hours=4)
        ).isoformat()
        self.assertTrue(plugin._arsenal_cache_stale())
        plugin.config["arsenal_refresh_hours"] = "6"
        self.assertFalse(plugin._arsenal_cache_stale())
        plugin.config["arsenal_refresh_mode"] = "off"
        self.assertFalse(plugin._arsenal_cache_stale())
        self.assertIn("已关闭", plugin._arsenal_refresh_label())
        plugin.config["arsenal_refresh_mode"] = "daily"
        plugin.config["arsenal_refresh_hour"] = str(
            datetime.now(main_module.CST).hour
        )
        plugin._arsenal_generated_at = (
            now - timedelta(hours=2)
        ).isoformat()
        self.assertTrue(plugin._arsenal_cache_stale())
        plugin._arsenal_generated_at = now.isoformat()
        self.assertFalse(plugin._arsenal_cache_stale())
        self.assertIn("每天", plugin._arsenal_refresh_label())

    def test_item_db_daily_sync_guards_today(self):
        plugin = self.make_plugin()
        plugin._item_db_sync_state = {
            "last_sync_date": datetime.now(
                main_module.CST
            ).strftime("%Y-%m-%d")
        }
        plugin._schedule_item_db_sync()
        self.assertIsNone(plugin._item_db_sync_task)

    def test_background_upload_keeps_only_newest_file(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            folder = (
                base
                / "files"
                / "display"
                / "card_background_upload"
            )
            folder.mkdir(parents=True)
            first = folder / "first.png"
            second = folder / "second.png"
            first.write_bytes(b"first")
            second.write_bytes(b"second")
            plugin = self.make_plugin()
            plugin._cache_dir = lambda: base  # type: ignore[assignment]
            plugin.config["card_background_upload"] = [
                "files/display/card_background_upload/first.png",
                "files/display/card_background_upload/second.png",
            ]
            plugin._normalize_background_upload()
            files = list(folder.iterdir())
            self.assertEqual([path.name for path in files], ["background.png"])
            self.assertEqual(files[0].read_bytes(), b"second")
            self.assertEqual(
                plugin._cfg("card_background_upload", []),
                ["files/display/card_background_upload/background.png"],
            )
            self.assertEqual(
                plugin._uploaded_background_path(), files[0]
            )

            # Re-uploading a third file overwrites the same canonical file.
            third = folder / "third.png"
            third.write_bytes(b"third")
            plugin.config["card_background_upload"] = [
                "files/display/card_background_upload/background.png",
                "files/display/card_background_upload/third.png",
            ]
            plugin._normalize_background_upload()
            files = list(folder.iterdir())
            self.assertEqual([path.name for path in files], ["background.png"])
            self.assertEqual(files[0].read_bytes(), b"third")

            captured = []
            plugin.config["card_background_custom"] = str(
                base / "legacy-not-used.jpg"
            )
            with patch.object(
                main_module,
                "set_card_background",
                lambda preset, custom, opacity: captured.append(
                    (preset, str(custom), opacity)
                )
                or Path("x"),
            ):
                plugin._apply_card_background()
            self.assertEqual(captured[0][1], str(files[0]))

    def test_legacy_background_path_migrates_to_upload(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            legacy = base / "old.jpg"
            legacy.write_bytes(b"legacy")
            plugin = self.make_plugin()
            plugin._cache_dir = lambda: base  # type: ignore[assignment]
            plugin.config["card_background_custom"] = str(legacy)
            plugin.config["card_background_upload"] = []
            plugin._migrate_background_custom_to_upload(base)
            canonical = (
                base
                / "files"
                / "display"
                / "card_background_upload"
                / "background.jpg"
            )
            self.assertEqual(canonical.read_bytes(), b"legacy")
            self.assertEqual(
                plugin._cfg("card_background_upload", []),
                ["files/display/card_background_upload/background.jpg"],
            )
            self.assertEqual(plugin._cfg("card_background_custom", ""), "")

    def test_background_preview_payload_contains_image_and_profiles(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as raw:
            picture = Path(raw) / "background.png"
            Image.new("RGB", (64, 48), (20, 30, 40)).save(picture)
            plugin = self.make_plugin()
            main_module.set_card_background("default", picture, 0.9)
            try:
                payload = plugin._background_preview_payload()
                self.assertTrue(
                    payload["image"].startswith("data:image/png;base64,")
                )
                self.assertEqual(payload["filename"], "background.png")
                self.assertEqual(len(payload["profiles"]), 6)
                self.assertIn("wide", {item["key"] for item in payload["profiles"]})
            finally:
                main_module.set_card_background("default", "", 0.9)

    def test_background_preview_routes_register(self):
        class PreviewContext(Context):
            def __init__(self):
                self.routes = []

            def register_web_api(self, route, handler, methods, desc):
                self.routes.append((route, tuple(methods), handler.__name__))

        plugin = self.make_plugin()
        context = PreviewContext()
        plugin.context = context
        plugin._register_background_preview_apis()
        self.assertEqual(len(context.routes), 3)
        self.assertTrue(plugin._background_preview_apis_registered)
        self.assertEqual(
            {route.rsplit("/", 1)[-1] for route, _methods, _handler in context.routes},
            {"state", "crops", "upload"},
        )

    async def test_background_preview_save_endpoint(self):
        import types

        with tempfile.TemporaryDirectory() as raw:
            plugin = self.make_plugin()
            plugin._background_crops_path = Path(raw) / "background_crops.json"
            web = types.ModuleType("astrbot.api.web")

            class FakeRequest:
                async def json(self, default=None):
                    return {
                        "profiles": {
                            "wide": {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.4}
                        }
                    }

            web.request = FakeRequest()
            web.json_response = lambda data: {"data": data}
            web.error_response = lambda message, status_code=400: {
                "error": message,
                "status": status_code,
            }
            web.PluginUploadFile = object
            old = sys.modules.get("astrbot.api.web")
            sys.modules["astrbot.api.web"] = web
            try:
                response = await plugin._bg_preview_save_crops()
            finally:
                if old is None:
                    sys.modules.pop("astrbot.api.web", None)
                else:
                    sys.modules["astrbot.api.web"] = old
            self.assertTrue(response["data"]["saved"])
            self.assertEqual(
                response["data"]["crops"]["wide"]["x"], 0.1
            )
            main_module.set_background_crops({})

    async def test_background_preview_upload_endpoint(self):
        import types

        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            plugin = self.make_plugin()
            plugin._cache_dir = lambda: base  # type: ignore[assignment]

            class FakeUpload:
                filename = "new.png"

                async def save(self, destination, *, max_bytes=None):
                    Path(destination).write_bytes(b"background")
                    return 10

            class FakeRequest:
                async def files(self):
                    return {"file": FakeUpload()}

            web = types.ModuleType("astrbot.api.web")
            web.request = FakeRequest()
            web.PluginUploadFile = FakeUpload
            web.json_response = lambda data: {"data": data}
            web.error_response = lambda message, status_code=400: {
                "error": message,
                "status": status_code,
            }
            old = sys.modules.get("astrbot.api.web")
            sys.modules["astrbot.api.web"] = web
            try:
                response = await plugin._bg_preview_upload()
            finally:
                if old is None:
                    sys.modules.pop("astrbot.api.web", None)
                else:
                    sys.modules["astrbot.api.web"] = old
                main_module.set_card_background("default", "", 0.9)
            self.assertTrue(response["data"]["saved"])
            target = (
                base
                / "files"
                / "display"
                / "card_background_upload"
                / "background.png"
            )
            self.assertEqual(target.read_bytes(), b"background")
            self.assertEqual(
                plugin._cfg("card_background_upload", []),
                ["files/display/card_background_upload/background.png"],
            )

    def test_background_crop_file_round_trip(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            plugin = self.make_plugin()
            plugin._cache_dir = lambda: base  # type: ignore[assignment]
            plugin._background_crops_path = base / "background_crops.json"
            saved = plugin._save_background_crops(
                {"wide": {"x": 0.25, "y": 0.1, "w": 0.5, "h": 0.4}}
            )
            self.assertEqual(saved["wide"]["x"], 0.25)
            self.assertTrue(
                (base / "background_crops.json").is_file()
            )
            main_module.set_background_crops({})
            plugin._load_background_crops()
            self.assertEqual(main_module.background_crops()["wide"]["x"], 0.25)
            main_module.set_background_crops({})

    def test_price_watch_interval_migrates_to_low_power_once(self):
        with tempfile.TemporaryDirectory() as raw:
            plugin = self.make_plugin()
            root = Path(raw)
            plugin.config["price_watch_interval"] = 60
            plugin._migrate_price_watch_low_power(root)
            self.assertEqual(plugin._cfg("price_watch_interval", 180), 180)
            marker = root / "price_watch_low_power_v2.marker"
            self.assertTrue(marker.is_file())
            # A later explicit choice must not be rewritten on every restart.
            plugin.config["price_watch_interval"] = 60
            plugin._migrate_price_watch_low_power(root)
            self.assertEqual(plugin._cfg("price_watch_interval", 180), 60)

    def test_github_proxy_url_candidates(self):
        url = "https://github.com/x/y/releases/download/v1/a.zip"
        self.assertEqual(
            main_module._github_url_candidates(url),
            [
                url,
                "https://gh-proxy.com/" + url,
                "https://v4.gh-proxy.org/" + url,
            ],
        )
        self.assertEqual(
            main_module._github_url_candidates("https://example.com/a.zip"),
            ["https://example.com/a.zip"],
        )

    def test_prune_update_backups_keeps_latest_two(self):
        data_dir = Path(tempfile.mkdtemp())
        root = data_dir / "update_backups"
        root.mkdir()
        for index in range(5):
            path = root / f"1.0.{index}"
            path.mkdir()
            os.utime(path, (index + 1, index + 1))
        StalzonePlugin._prune_update_backups(data_dir)
        self.assertEqual(
            sorted(path.name for path in root.iterdir()),
            ["1.0.3", "1.0.4"],
        )

    def test_prune_temp_archives_removes_only_stale_zips(self):
        data_dir = Path(tempfile.mkdtemp())
        item_db = data_dir / "item_db"
        updates = data_dir / "updates"
        item_db.mkdir()
        updates.mkdir()
        stale = item_db / "official-old.zip"
        fresh = item_db / "official-new.zip"
        update_stale = updates / "update-old.zip"
        for path in (stale, fresh, update_stale):
            path.write_bytes(b"zip")
        old = time.time() - 7200
        for path in (stale, update_stale):
            os.utime(path, (old, old))
        StalzonePlugin._prune_temp_archives(data_dir)
        self.assertFalse(stale.exists())
        self.assertFalse(update_stale.exists())
        self.assertTrue(fresh.exists())

    async def test_background_slot_skips_when_busy(self):
        plugin = self.make_plugin()
        async with plugin._background_api_lock:
            async with plugin._background_slot(timeout=0.05) as acquired:
                self.assertFalse(acquired)
        async with plugin._background_slot(timeout=0.5) as acquired:
            self.assertTrue(acquired)
        self.assertFalse(plugin._background_api_lock.locked())
        with self.assertRaises(TimeoutError):
            async with plugin._background_slot(timeout=0.5) as acquired:
                self.assertTrue(acquired)
                raise TimeoutError("body timeout")
        self.assertFalse(plugin._background_api_lock.locked())

    async def test_background_gate_skips_when_busy(self):
        plugin = self.make_plugin()
        gate = plugin._api_gate()
        for _ in range(6):
            await gate.acquire()
        try:
            async with plugin._background_gate(timeout=0.05) as acquired:
                self.assertFalse(acquired)
        finally:
            for _ in range(6):
                gate.release()
        async with plugin._background_gate(timeout=0.5) as acquired:
            self.assertTrue(acquired)
        self.assertFalse(gate.locked())

    def test_cache_keeps_same_object(self):
        plugin = self.make_plugin()
        value = {"lots": [1, 2, 3]}
        plugin._cache_set("test-key", value, 10.0)
        self.assertIs(plugin._cache_get("test-key"), value)

    def test_auto_state_save_skips_unchanged_writes(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        plugin._auto_state = {"active": True}
        plugin._save_auto_state()
        plugin._auto_state_path.write_text("sentinel", encoding="utf-8")
        plugin._save_auto_state()
        self.assertEqual(
            plugin._auto_state_path.read_text(encoding="utf-8"), "sentinel"
        )
        plugin._auto_state["active"] = False
        plugin._save_auto_state()
        saved = json.loads(
            plugin._auto_state_path.read_text(encoding="utf-8")
        )
        self.assertFalse(saved["active"])

    def test_apply_update_zip_installs_and_rolls_back(self):
        import zipfile

        plugin_root = Path(tempfile.mkdtemp()) / "plugin"
        plugin_root.mkdir()
        (plugin_root / "main.py").write_text("OLD", encoding="utf-8")
        (plugin_root / "metadata.yaml").write_text("version: 1.0.0\n", encoding="utf-8")
        backup_root = plugin_root.parent / "backup"
        backup_root.mkdir()
        (backup_root / "main.py").write_text("OLD", encoding="utf-8")
        (backup_root / "metadata.yaml").write_text("version: 1.0.0\n", encoding="utf-8")

        archive_path = plugin_root.parent / "update.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr(
                "astrbot_plugin_stalzone/main.py", "NEW"
            )
            archive.writestr(
                "astrbot_plugin_stalzone/metadata.yaml",
                "version: 9.9.9\n",
            )
        StalzonePlugin._apply_update_zip(
            archive_path, plugin_root, backup_root, "v9.9.9"
        )
        self.assertEqual((plugin_root / "main.py").read_text(), "NEW")

        bad_archive = plugin_root.parent / "bad.zip"
        with zipfile.ZipFile(bad_archive, "w") as archive:
            archive.writestr("astrbot_plugin_stalzone/main.py", "BROKEN")
            archive.writestr(
                "astrbot_plugin_stalzone/metadata.yaml", "version: 9.9.9\n"
            )
        with self.assertRaises(main_module.PluginUpdateError):
            StalzonePlugin._apply_update_zip(
                bad_archive, plugin_root, backup_root, "v1.0.0"
            )
        self.assertEqual((plugin_root / "main.py").read_text(), "OLD")

    async def test_auction_full_display_config_wires_through(self):
        plugin = self.make_plugin()
        plugin.config["auction_display_mode"] = "full"
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        result = await plugin._handle_auction("wg53")
        self.assertIsInstance(result, PluginReply)
        self.assertTrue(result.auction_view["full_display"])

    async def test_module_core_recent_uses_per_quality_limit(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        result = await plugin._handle_auction("模块核心")
        self.assertIsInstance(result, PluginReply)
        self.assertTrue(result.auction_view["recent_per_quality"])
        self.assertIsNone(result.auction_view["recent_total_limit"])

    async def test_module_core_quality_filter_shows_ten_history_rows(self):
        class CoreClient(FakeClient):
            async def get_auction_lots(self, item_id, limit=50):
                return {
                    "total": 2,
                    "lots": [
                        {
                            "amount": 1,
                            "startPrice": 100,
                            "buyoutPrice": 1000,
                            "endTime": "2026-10-29T06:00:00Z",
                            "additional": {"qlt": 2},
                        },
                        {
                            "amount": 5,
                            "startPrice": 100,
                            "buyoutPrice": 5000,
                            "endTime": "2026-10-29T06:00:00Z",
                            "additional": {"qlt": 3},
                        },
                    ],
                }

            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {
                    "total": 15,
                    "prices": [
                        {
                            "amount": 1,
                            "price": 1000 + index,
                            "time": f"2026-10-28T{index:02d}:00:00Z",
                            "additional": {"qlt": 2 if index < 12 else 3},
                        }
                        for index in range(15)
                    ],
                }

        plugin = self.make_plugin()
        plugin._make_client = lambda: CoreClient()  # type: ignore[assignment]
        result = await plugin._handle_auction("模块核心 蓝")
        self.assertIsInstance(result, PluginReply)
        view = result.auction_view
        self.assertFalse(view["recent_per_quality"])
        self.assertEqual(view["quality_filter"], 2)
        self.assertIsNone(view["recent_total_limit"])
        self.assertEqual(view["recent_limit"], 10)
        self.assertEqual(len(view["recent_groups"]), 1)
        self.assertEqual(view["recent_groups"][0]["label"], "特殊（蓝）")
        self.assertEqual(len(view["recent_groups"][0]["rows"]), 10)

    async def test_weapon_module_filters_quality_and_affix(self):
        class ModuleClient(FakeClient):
            def __init__(self):
                self.calls = []

            async def get_auction_lots(self, item_id, limit=50):
                self.calls.append(("lots", item_id, limit))
                return {
                    "total": 2,
                    "lots": [
                        {
                            "amount": 1,
                            "startPrice": 100,
                            "buyoutPrice": 900,
                            "endTime": "2026-10-29T06:00:00Z",
                            "additional": {
                                "qlt": 3,
                                "attributes": [
                                    {"definitionId": "hip_spread_pre"},
                                    {"definitionId": "aim_switch_time_suf"},
                                    {"definitionId": "shoot_factor_decrement_aff"},
                                ],
                            },
                        },
                        {
                            "amount": 1,
                            "startPrice": 100,
                            "buyoutPrice": 1200,
                            "endTime": "2026-10-29T06:00:00Z",
                            "additional": {
                                "qlt": 5,
                                "attributes": [
                                    {"definitionId": "recoil_suf"},
                                    {"definitionId": "marksman"},
                                    {"definitionId": "recoil_pre"},
                                ],
                            },
                        },
                    ],
                }

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.calls.append(("history", item_id, limit, offset))
                return {"total": 0, "prices": []}

        client = ModuleClient()
        plugin = self.make_plugin()
        plugin._make_client = lambda: client  # type: ignore[assignment]
        result = await plugin._handle_auction("武器模块 粉 抑制器")
        self.assertIsInstance(result, PluginReply)
        self.assertIsNotNone(result.auction_view)
        view = result.auction_view
        self.assertTrue(view["module_mode"])
        self.assertEqual(view["quality_filter"], 3)
        self.assertEqual(view["affix_filter"], "抑制器")
        self.assertEqual(len(view["active"]), 1)
        self.assertEqual(view["active"][0]["name"], "稳定 颤抖 抑制器")
        self.assertIn(("lots", "1pyq", 200), client.calls)

    async def test_auction_uses_catalog_id_case(self):
        class RecordingClient(FakeClient):
            calls = []

            async def get_auction_lots(self, item_id, limit=100):
                RecordingClient.calls.append(item_id)
                return {"total": 0, "lots": []}

            async def get_auction_history(self, item_id, limit=100, offset=0):
                RecordingClient.calls.append(item_id)
                return {"total": 0, "prices": []}

        plugin = self.make_plugin()
        plugin._make_client = lambda: RecordingClient()  # type: ignore[assignment]
        result = await plugin._handle_auction("G69G")
        self.assertIsInstance(result, PluginReply)
        self.assertTrue(RecordingClient.calls)
        self.assertTrue(all(item_id == "g69g" for item_id in RecordingClient.calls))

    async def test_non_marketable_auction_item_is_friendly(self):
        from api_client import BadRequestError
        from main import PendingChoice
        import time

        class RejectingAuctionClient(FakeClient):
            async def get_auction_lots(self, item_id, limit=100):
                raise BadRequestError("HTTP 400", status_code=400)

            async def get_auction_history(self, item_id, limit=100, offset=0):
                raise BadRequestError("HTTP 400", status_code=400)

        plugin = self.make_plugin()
        plugin._make_client = lambda: RejectingAuctionClient()  # type: ignore[assignment]

        async def no_lunar(_item_id, _region, limit=200):
            return None

        plugin._fetch_lunar_auction_history = no_lunar  # type: ignore[assignment]
        direct = await plugin._handle_auction("G69G")
        self.assertIsInstance(direct, PluginReply)
        self.assertIsNotNone(direct.auction_view)
        self.assertIn("暂不支持拍卖查询", direct.text)
        self.assertTrue(direct.auction_view["unsupported"])

        item = plugin.item_index.get("g69g")
        self.assertIsNotNone(item)
        event = FakeEvent("/sz 候选 1")
        plugin._pending_choices[plugin._choice_scope(event)] = PendingChoice(
            kind="auction",
            query="G69G",
            candidates=[item],
            created=time.monotonic(),
        )
        replayed = await plugin._handle_candidate("1", event)
        self.assertIsInstance(replayed, PluginReply)
        self.assertEqual(replayed.sub, "auction")
        self.assertIsNotNone(replayed.auction_view)
        self.assertIn("暂不支持拍卖查询", replayed.text)
        self.assertTrue(replayed.auction_view["unsupported"])

    async def test_item_name_commands(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            index_path = root / "item_index.json"
            overrides_path = root / "item_name_overrides.json"
            aliases_path = root / "item_aliases.json"
            index_path.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": "a",
                                "en": "Alpha",
                                "zh": "甲",
                                "cat": "artefact/thermal",
                                "key": "k.a",
                            },
                            {
                                "id": "b",
                                "en": "Beta",
                                "zh": "乙",
                                "cat": "artefact/thermal",
                                "key": "k.b",
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            overrides_path.write_text(
                json.dumps({"a": "甲", "b": "乙"}, ensure_ascii=False),
                encoding="utf-8",
            )
            from item_index import ItemIndex

            plugin = self.make_plugin()
            plugin.item_index = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
            )

            class AdminEvent(FakeEvent):
                role = "admin"

                def is_admin(self):
                    return True

            async def run(text: str) -> str:
                results = []
                async for item in plugin.sz(AdminEvent(text)):
                    results.append(item[1])
                return chr(10).join(results)

            added = await run("/sz 起别名 甲 小甲")
            self.assertIn("已为", added)
            self.assertEqual(plugin.item_index.resolve("小甲")[0]["id"], "a")
            listed = await run("/sz 别名列表 甲")
            self.assertIn("小甲", listed)
            renamed = await run("/sz 改名 甲 大字")
            self.assertIn("显示名称已更新", renamed)
            self.assertEqual(plugin.item_index.resolve("大字")[0]["id"], "a")
            self.assertEqual(plugin.item_index.resolve("甲")[0]["id"], "a")
            removed = await run("/sz 删除别名 大字 小甲")
            self.assertIn("删除别名", removed)

            class GroupAdminEvent(FakeEvent):
                def __init__(self, text: str):
                    super().__init__(text)
                    self.message_obj = types.SimpleNamespace(
                        raw_message={"sender": {"role": "admin"}},
                        sender=types.SimpleNamespace(user_id="1"),
                        group=None,
                    )

            group_results = []
            async for item in plugin.sz(
                GroupAdminEvent("/sz 起别名 大字 群管别名")
            ):
                group_results.append(item[1])
            group_added = chr(10).join(group_results)
            self.assertIn("已为", group_added)
            self.assertEqual(
                plugin.item_index.resolve("群管别名")[0]["id"], "a"
            )
            denied = await collect(plugin, "/sz 起别名 大字 另一个")
            self.assertIn("仅 AstrBot 管理员", denied)

    async def test_item_name_command_candidate_continuation(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            index_path = root / "item_index.json"
            overrides_path = root / "item_name_overrides.json"
            aliases_path = root / "item_aliases.json"
            index_path.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": "a",
                                "en": "Alpha",
                                "zh": "同名",
                                "cat": "artefact/thermal",
                                "key": "k.a",
                            },
                            {
                                "id": "b",
                                "en": "Beta",
                                "zh": "同名",
                                "cat": "artefact/thermal",
                                "key": "k.b",
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            overrides_path.write_text(
                json.dumps({"a": "同名", "b": "同名"}, ensure_ascii=False),
                encoding="utf-8",
            )
            from item_index import ItemIndex

            plugin = self.make_plugin()
            plugin.item_index = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
            )

            class ChoiceEvent(FakeEvent):
                role = "admin"
                unified_msg_origin = "aiocqhttp:GroupMessage:123"

                def is_admin(self):
                    return True

                def get_sender_id(self):
                    return "u1"

            event = ChoiceEvent("/sz 起别名 同名 小名")
            first = []
            async for item in plugin.sz(event):
                first.append(item[1])
            self.assertIn("候选", chr(10).join(first))
            second = []
            async for item in plugin.sz(ChoiceEvent("/sz 候选 1")):
                second.append(item[1])
            self.assertIn("已为", chr(10).join(second))
            self.assertEqual(plugin.item_index.resolve("小名")[0]["id"], "a")

    async def test_season_pass_calculator(self):
        text = await collect(self.make_plugin(), "/sz 通行证 15 15+40 20")
        self.assertIn("STALZONE · 通行证计算", text)
        self.assertIn("每日合计：9,250", text)
        self.assertIn("每周任务数：105", text)
        self.assertIn("赛季基础经验（含超载）：160,000", text)
        self.assertIn("本周已完成 0–9 个：15档(3级) + 45档(5级) → Lv 183", text)

        alias = await collect(
            self.make_plugin(), "/sz 通行证等级预测 15 15+40 20"
        )
        self.assertIn("STALZONE · 通行证计算", alias)

        four_params = await collect(
            self.make_plugin(), "/sz 通行证 15 15 40 20"
        )
        self.assertIn("总量 40｜赛季可用 40", four_params)
        self.assertIn("本周已完成 0–9 个：15档(3级) + 45档(5级) → Lv 183", four_params)

        no_overload = await collect(self.make_plugin(), "/sz 通行证 15 15 20")
        self.assertIn("预测等级：", no_overload)
        self.assertIn("本周已完成 0–9 个：15档(3级) + 45档(5级) → Lv 173", no_overload)
        self.assertNotIn("使用超载", no_overload)
        self.assertNotIn("不使用超载", no_overload)
        self.assertNotIn("不用超载", no_overload)

    async def test_season_pass_image_view(self):
        plugin = self.make_plugin()
        result = await plugin._handle_pass("15 15+40 20")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "pass")
        self.assertTrue(result.pass_view["has_overload"])
        self.assertEqual(result.pass_view["final_with"], 175)
        from image_renderer import find_cjk_font, render_pass_card

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        path = render_pass_card(result.pass_view)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    async def test_season_pass_usage(self):
        text = await collect(self.make_plugin(), "/sz 通行证")
        self.assertIn("用法", text)

    async def test_balance_weapon_history(self):
        text = await collect(self.make_plugin(), "/sz 调整 AK-308")
        self.assertIn("平衡调整", text)
        self.assertIn("2026-07-22", text)
        self.assertIn("39.8 → 39.1", text)

    async def test_balance_full_name_and_short_name_match_same_weapon(self):
        full = await collect(
            self.make_plugin(), "/sz 调整 FN IWI Tavor X95"
        )
        short = await collect(self.make_plugin(), "/sz 调整 x95")
        for text in (full, short):
            self.assertIn("IWI Tavor X95", text)
            self.assertIn("2026-09-02", text)
            self.assertIn("2026-03-04", text)
            self.assertIn("最低伤害", text)

    async def test_balance_missing_item_is_not_history_miss(self):
        text = await collect(
            self.make_plugin(), "/sz 调整 不存在武器xyz"
        )
        self.assertIn("不存在", text)
        self.assertIn("物品", text)
        self.assertNotIn("没有找到该物品的平衡调整记录", text)

    async def test_balance_artifact_history(self):
        text = await collect(self.make_plugin(), "/sz 调整 多面体")
        self.assertIn("Polyhedron", text)
        self.assertIn("2026-07-22", text)

    async def test_balance_artifact_historical_patchnotes(self):
        text = await collect(self.make_plugin(), "/sz 调整 螺旋")
        for date in (
            "2026-06-03",
            "2026-01-14",
            "2025-11-12",
            "2025-09-03",
            "2023-12-20",
            "2023-10-11",
        ):
            self.assertIn(date, text)
        self.assertIn("治疗效率", text)
        self.assertIn("7.2% → 6.1%", text)
        self.assertIn("移动速度", text)
        self.assertIn("稳定性", text)
        self.assertNotIn("too powerful", text)

    async def test_balance_without_history(self):
        text = await collect(self.make_plugin(), "/sz 调整 猎人套装")
        self.assertIn("STALZONE · 平衡调整", text)
        self.assertIn("没有找到该物品的平衡调整记录", text)
        self.assertIn("猎人套装", text)

    async def test_item_chinese(self):
        text = await collect(self.make_plugin(), "/sz item 寒冰")
        self.assertIn("寒冰 / Chilly", text)
        self.assertIn("ljn2", text)

    async def test_icon_command_returns_icon_only(self):
        plugin = self.make_plugin()
        result = await plugin._handle_icon("寒冰")
        self.assertIsInstance(result, main_module.PluginReply)
        self.assertEqual(result.sub, "icon")
        self.assertIn("ljn2", str(result.icon_url))
        self.assertIn("图标", result.text)
        image = await plugin._render_image("", "icon", result.icon_url)
        self.assertIsNotNone(image)
        self.assertTrue(image.is_file())
        usage = await collect(plugin, "/sz 图标")
        self.assertIn("用法：/sz 图标", usage)
        filtered = await plugin._handle_icon("AAC 蜜獾 红 突击步枪")
        self.assertIsInstance(filtered, main_module.PluginReply)
        self.assertEqual(filtered.sub, "icon")

        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", str(path))

        emitted = [
            item
            async for item in plugin.sz(ImageEvent("/sz 图标 寒冰"))
        ]
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0][0], "image")
        self.assertTrue(str(emitted[0][1]).endswith("ljn2.png"))

    def test_font_settings_apply_and_clear_text_cache(self):
        from image_renderer import (
            font_scale,
            font_weight,
            set_font_scale,
            set_font_weight,
        )

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        plugin = self.make_plugin()
        plugin._cache_dir = lambda: root  # type: ignore[assignment]
        plugin._font_settings_marker = root / "font_render_settings.txt"
        plugin._font_settings_marker.write_text("old|1.00|400\n", encoding="utf-8")
        (root / "help").mkdir()
        (root / "usage").mkdir()
        (root / "help" / "help_old.png").write_bytes(b"x")
        (root / "usage" / "usage_old.png").write_bytes(b"x")
        plugin.config["font_scale"] = "1.10"
        plugin.config["font_weight"] = "500"
        old_scale, old_weight = font_scale(), font_weight()
        try:
            plugin._apply_font_settings()
            self.assertEqual(font_scale(), 1.10)
            self.assertEqual(font_weight(), 500)
            self.assertFalse((root / "help" / "help_old.png").exists())
            self.assertFalse((root / "usage" / "usage_old.png").exists())
            self.assertIn("1.10", plugin._font_settings_marker.read_text(encoding="utf-8"))
        finally:
            set_font_scale(old_scale)
            set_font_weight(old_weight)

    def test_font_preview_state_and_render(self):
        plugin = self.make_plugin()
        state = plugin._font_preview_state_payload()
        self.assertEqual(state["scale"], "1.00")
        self.assertEqual(state["weight"], "600")
        self.assertTrue(state["scale_options"])
        self.assertTrue(state["weight_options"])
        from image_renderer import find_cjk_font

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        payload = plugin._font_preview_image_payload(1.10, 500)
        self.assertTrue(payload["image"].startswith("data:image/png;base64,"))
        self.assertEqual(payload["scale"], "1.10")
        self.assertEqual(payload["weight"], "500")

    async def test_roadmap_command_returns_image(self):
        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", str(path))

        plugin = self.make_plugin()
        reply = await plugin._handle_roadmap()
        self.assertEqual(reply.sub, "roadmap")
        self.assertTrue(reply.roadmap_view["months"])
        plugin.config["render_mode"] = "image"
        emitted = [
            item async for item in plugin.sz(ImageEvent("/sz 千里眼"))
        ]
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0][0], "image")
        self.assertTrue(str(emitted[0][1]).endswith(".png"))
        self.assertIn("sz_roadmap_", Path(emitted[0][1]).name)

    async def test_effect_command_and_usage(self):
        class ImageEvent(FakeEvent):
            @staticmethod
            def image_result(path):
                return ("image", str(path))

        plugin = self.make_plugin()
        reply = await plugin._handle_effect("流血")
        self.assertEqual(reply.sub, "effect")
        self.assertEqual(reply.effect_view["key"], "bleeding")
        self.assertIn("武器伤害", reply.text)
        self.assertIn("1500", reply.text)

        english = []
        async for item in plugin.sz(FakeEvent("/sz effect poisoning")):
            english.append(item[1])
        poison_text = chr(10).join(english)
        self.assertIn("中毒", poison_text)
        self.assertIn("化学伤害", poison_text)

        usage = await collect(plugin, "/sz 效果")
        self.assertIn("用法：/sz 效果", usage)
        self.assertIn("目前记录 12 种可查效果", usage)
        for name in ("流血", "中毒", "燃烧", "压制", "辐射", "停止效果", "超重"):
            self.assertIn(name, usage)
        self.assertIn("示例：", usage)

        unknown = await collect(plugin, "/sz 效果 不存在")
        self.assertIn("未找到效果", unknown)
        self.assertIn("流血", unknown)
        self.assertIn("suppression", unknown)

        plugin.config["render_mode"] = "image"
        emitted = [
            item async for item in plugin.sz(ImageEvent("/sz 效果 燃烧"))
        ]
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0][0], "image")
        self.assertIn("sz_effect_burning_", Path(emitted[0][1]).name)

    async def test_arsenal_command_uses_snapshot(self):
        plugin = self.make_plugin()
        for command in ("/sz 军械库", "/sz arsenal", "/sz 阿森纳"):
            text = await collect(plugin, command)
            self.assertIn("军械库收购清单", text, command)
            self.assertIn("每日 12:00", text, command)
        view = plugin._arsenal_view()
        self.assertIsNotNone(view)
        self.assertEqual(len(view["entries"]), 49)
        self.assertGreaterEqual(
            sum(1 for entry in view["entries"] if entry.get("ranked")), 40
        )
        by_name = {entry["name"]: entry for entry in view["entries"]}
        self.assertNotIn("大神器碎片", by_name)
        self.assertNotIn("滤芯", by_name)
        self.assertNotIn("笔记本电脑", by_name)
        self.assertEqual(by_name["原神器"]["unit_price"], 4000)
        self.assertEqual(by_name["强化巨魔眼睛"]["unit_price"], 10000)
        self.assertEqual(by_name["探测器组件"]["unit_price"], 2400)
        self.assertEqual(by_name["探测器组件"]["source"], "回收")
        self.assertEqual(by_name["消毒液"]["unit_price"], 750)
        self.assertEqual(by_name["淋巴"]["unit_price"], 1200)
        self.assertNotIn("每日 每日", await collect(plugin, "/sz 军械库"))

    def test_arsenal_median_drops_outliers(self):
        from datetime import datetime, timezone, timedelta

        now = datetime.now(timezone.utc)
        prices = [100, 110, 120, 130, 140, 150, 160, 170, 180, 190]
        payload = {
            "prices": [
                {
                    "price": price,
                    "time": (now - timedelta(hours=1)).isoformat(),
                }
                for price in [1, *prices, 999999]
            ]
        }
        plugin = self.make_plugin()
        median, deals, dropped = plugin._arsenal_median(payload)
        self.assertEqual(deals, 12)
        self.assertEqual(dropped, 2)
        self.assertIsNotNone(median)
        self.assertGreaterEqual(median, 100)
        self.assertLessEqual(median, 190)

    def test_arsenal_median_uses_unit_price_for_stacks(self):
        from datetime import datetime, timezone, timedelta

        now = datetime.now(timezone.utc)
        payload = {
            "prices": [
                {
                    "price": 2000,
                    "amount": 2,
                    "time": (now - timedelta(hours=1)).isoformat(),
                }
                for _ in range(6)
            ]
        }
        plugin = self.make_plugin()
        median, deals, dropped = plugin._arsenal_median(payload)
        self.assertEqual(deals, 6)
        self.assertEqual(dropped, 2)
        self.assertEqual(median, 1000)

    def test_arsenal_median_weights_stack_amounts(self):
        from datetime import datetime, timezone, timedelta

        now = datetime.now(timezone.utc)
        rows = [(110, 1), (120, 5), (125, 1), (130, 1), (135, 1)]
        payload = {
            "prices": [
                {
                    "price": price * amount,
                    "amount": amount,
                    "time": (now - timedelta(hours=1)).isoformat(),
                }
                for price, amount in rows
            ]
        }
        plugin = self.make_plugin()
        median, deals, dropped = plugin._arsenal_median(payload)
        self.assertEqual(deals, 5)
        self.assertEqual(dropped, 0)
        self.assertEqual(median, 120)

    def test_arsenal_cache_prunes_unknown_keys(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin._arsenal_cache_path = Path(temp.name) / "arsenal_prices.json"
        first_key = plugin._arsenal_static[0]["key"]
        plugin._arsenal_prices = {
            first_key: {"price": 100},
            "removed_item": {"price": 200},
            "bad_entry": {"price": 0},
        }
        plugin._arsenal_generated_at = "2026-11-01T00:00:00+00:00"
        plugin._arsenal_cache_region = "eu"
        plugin._prune_arsenal_cache()
        self.assertEqual(set(plugin._arsenal_prices), {first_key})

    async def test_arsenal_refresh_swaps_snapshot(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin._arsenal_cache_path = Path(temp.name) / "arsenal_prices.json"
        plugin._arsenal_static = [
            {
                "key": "test-item",
                "lunar_id": "wg53",
                "catalog_id": "wg53",
                "zh": "测试物品",
                "en": "Test Item",
                "color": "RANK_MASTER",
                "reputation": 10,
                "daily_limit": "100",
                "accepted": True,
                "price_source": "auction",
            }
        ]

        class HistoryClient(FakeClient):
            calls = 0

            async def get_auction_history(self, item_id, limit=20, offset=0):
                HistoryClient.calls += 1
                return {
                    "total": 6,
                    "prices": [
                        {
                            "amount": 1,
                            "price": 100 + index * 10,
                            "time": datetime.now(timezone.utc).isoformat(),
                            "additional": {},
                        }
                        for index in range(6)
                    ],
                }

        plugin._make_client = lambda: HistoryClient()  # type: ignore[assignment]
        # Use a real logger + capturing handler so a mismatched %-placeholder
        # raises here instead of only in a deployed AstrBot process.
        real_logger = logging.getLogger("stalzone.arsenal.test")
        real_logger.handlers = []
        with self.assertLogs(real_logger, level="INFO"):
            with patch.object(main_module, "logger", real_logger):
                await plugin._refresh_arsenal_snapshot()
        self.assertEqual(HistoryClient.calls, 1)
        self.assertEqual(plugin._arsenal_prices["test-item"]["price"], 130)
        self.assertTrue(plugin._arsenal_cache_path.exists())

    async def test_arsenal_uses_mapped_auction_id_and_marks_unmarketable(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin._arsenal_cache_path = Path(temp.name) / "arsenal_prices.json"
        plugin._arsenal_static = [
            {
                "key": "laptop",
                "lunar_id": "771lj",
                "catalog_id": "jptUfEGC",
                "zh": "笔记本电脑",
                "en": "Laptop",
                "reputation": 12,
                "daily_limit": "85",
                "accepted": True,
                "price_source": "auction",
                "seed_price": 24500,
            }
        ]

        class BadClient(FakeClient):
            calls = []

            async def get_auction_history(self, item_id, limit=20, offset=0):
                BadClient.calls.append(item_id)
                raise main_module.BadRequestError("invalid item", status_code=400)

        plugin._make_client = lambda: BadClient()  # type: ignore[assignment]
        await plugin._refresh_arsenal_snapshot()
        self.assertEqual(BadClient.calls, ["771lj"])
        self.assertTrue(plugin._arsenal_prices["laptop"]["unavailable"])
        view = plugin._arsenal_view()
        entry = next(item for item in view["entries"] if item["name"] == "笔记本电脑")
        self.assertEqual(entry["unit_price"], 24500)
        self.assertEqual(entry["source"], "参考")
        self.assertTrue(entry["ranked"])

    def test_manual_arsenal_item_is_priced(self):
        plugin = self.make_plugin()
        view = plugin._arsenal_view()
        radio = next(
            item for item in view["entries"] if item["name"] == "军用无线电发射器"
        )
        self.assertEqual(radio["unit_price"], 20000)
        self.assertEqual(radio["source"], "手动")
        self.assertEqual(radio["weight"], 0.4)

    async def test_arsenal_uses_reference_price_after_cache_without_quote(self):
        plugin = self.make_plugin()
        plugin._arsenal_static = [
            {
                "key": "laptop",
                "lunar_id": "771lj",
                "catalog_id": "jptUfEGC",
                "zh": "笔记本电脑",
                "en": "Laptop",
                "reputation": 12,
                "daily_limit": "85",
                "accepted": True,
                "price_source": "auction",
                "seed_price": 24500,
            }
        ]
        plugin._arsenal_prices = {}
        plugin._arsenal_generated_at = "2026-11-01T00:00:00+00:00"
        plugin._arsenal_cache_region = "eu"
        view = plugin._arsenal_view()
        entry = view["entries"][0]
        self.assertEqual(entry["unit_price"], 24500)
        self.assertEqual(entry["source"], "参考")

    async def test_arsenal_refresh_yields_to_foreground(self):
        import asyncio

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin._arsenal_cache_path = Path(temp.name) / "arsenal_prices.json"
        plugin._arsenal_static = [
            {
                "key": "test-item",
                "lunar_id": "wg53",
                "zh": "测试物品",
                "reputation": 10,
                "daily_limit": "100",
                "accepted": True,
                "price_source": "auction",
            }
        ]

        class HistoryClient(FakeClient):
            calls = 0

            async def get_auction_history(self, item_id, limit=20, offset=0):
                HistoryClient.calls += 1
                return {
                    "total": 5,
                    "prices": [
                        {"amount": 1, "price": 100, "time": "2026-10-30T05:00:00Z"}
                    ],
                }

        plugin._make_client = lambda: HistoryClient()  # type: ignore[assignment]

        async def no_lunar(item_id, region):
            return None

        plugin._fetch_lunar_history = no_lunar  # type: ignore[assignment]
        plugin._query_begin()
        task = asyncio.create_task(plugin._refresh_arsenal_snapshot())
        await asyncio.sleep(0.2)
        self.assertEqual(HistoryClient.calls, 0)
        plugin._query_end()
        await asyncio.wait_for(task, timeout=2.0)
        self.assertEqual(HistoryClient.calls, 1)

    async def test_arsenal_card_renders(self):
        from image_renderer import find_cjk_font, render_arsenal_card

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        plugin = self.make_plugin()
        view = plugin._arsenal_view()
        path = render_arsenal_card(view)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1024)
        path.unlink(missing_ok=True)

    async def test_item_quality_category_filters(self):
        plugin = self.make_plugin()
        result = await plugin._handle_item("准镜 红 瞄具")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "candidates")
        self.assertEqual(result.candidate_view["count"], 11)
        detail = await plugin._handle_item("AAC 蜜獾 红 突击步枪")
        self.assertIsInstance(detail, PluginReply)
        self.assertEqual(detail.item_meta["en"], "AAC Honey Badger")
        empty = await plugin._handle_item("准镜 金 瞄具")
        self.assertIsInstance(empty, PluginReply)
        self.assertEqual(empty.sub, "notice")
        self.assertIn("没有符合", empty.notice_view["note"])

    async def test_auction_history_page_one_uses_official(self):
        class HistoryClient(FakeClient):
            def __init__(self):
                self.calls = []

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.calls.append((item_id, limit, offset))
                return {
                    "total": 401,
                    "prices": [
                        {
                            "amount": 1,
                            "price": 1000,
                            "time": "2026-10-22T05:00:00Z",
                            "additional": {},
                        }
                    ],
                }

        plugin = self.make_plugin()
        client = HistoryClient()
        plugin._make_client = lambda: client  # type: ignore[assignment]
        result = await plugin._handle_auction_history("KS-12")
        self.assertIsInstance(result, PluginReply)
        self.assertIsNone(result.auction_view["history_page"])
        self.assertTrue(result.auction_view["history_official"])
        self.assertIn("官方最近 200 条", result.text)
        self.assertEqual(client.calls[0], ("vj2mp", 200, 0))

    async def test_history_official_quality_filter(self):
        class QualityClient(FakeClient):
            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {
                    "total": 200,
                    "prices": [
                        {
                            "amount": 1,
                            "price": 1000,
                            "time": "2026-10-22T05:00:00Z",
                            "additional": {"qlt": 3},
                        },
                        {
                            "amount": 1,
                            "price": 2000,
                            "time": "2026-10-22T04:00:00Z",
                            "additional": {"qlt": 4},
                        },
                    ],
                }

        plugin = self.make_plugin()
        plugin._make_client = lambda: QualityClient()  # type: ignore[assignment]
        result = await plugin._handle_auction_history("原子 红")
        self.assertIsInstance(result, PluginReply)
        self.assertTrue(result.auction_view["history_official"])
        self.assertEqual(result.auction_view["history_filter_label"], "红")
        self.assertEqual(result.auction_view["history_total"], 1)
        self.assertIn("官方最近 200 条", result.text)
        self.assertIn("筛选后 1 条", result.text)

    async def test_history_page_number_always_uses_sc_core(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        calls = []

        async def fake_sc_page(item_id, region, page, quality=None):
            calls.append((item_id, region, page, quality))
            return {
                "prices": [
                    {
                        "amount": 1,
                        "price": 3000,
                        "time": "2026-10-21T05:00:00Z",
                        "additional": {},
                    }
                ],
                "total": 401,
                "source": "sc_core",
            }

        plugin._fetch_sc_core_history_page = fake_sc_page  # type: ignore[assignment]
        result = await plugin._handle_auction_history("KS-12 1")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(calls, [("vj2mp", "eu", 1, None)])
        self.assertEqual(result.auction_view["history_page"], 1)
        self.assertIn("SC CORE", result.text)

    async def test_auction_history_page_two_uses_sc_core(self):
        class HistoryClient(FakeClient):
            def __init__(self):
                self.calls = []

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.calls.append((item_id, limit, offset))
                return {"total": 401, "prices": []}

        plugin = self.make_plugin()
        client = HistoryClient()
        plugin._make_client = lambda: client  # type: ignore[assignment]
        calls = []

        async def fake_sc_page(item_id, region, page, quality=None):
            calls.append((item_id, region, page, quality))
            prices = []
            if page < 4:
                prices = [
                    {
                        "amount": 1,
                        "price": 2200,
                        "time": "2026-10-21T05:00:00Z",
                        "additional": {},
                    }
                ]
            return {"prices": prices, "total": 401, "source": "sc_core"}

        plugin._fetch_sc_core_history_page = fake_sc_page  # type: ignore[assignment]
        result = await plugin._handle_auction_history("KS-12 2")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.auction_view["history_page"], 2)
        self.assertEqual(result.auction_view["history_source"], "sc_core")
        self.assertIn("第 2 页", result.text)
        self.assertIn("SC CORE", result.text)
        self.assertEqual(calls, [("vj2mp", "eu", 2, None)])
        self.assertEqual(client.calls, [])
        beyond = await plugin._handle_auction_history("KS-12 4")
        self.assertIsInstance(beyond, PluginReply)
        self.assertIn("没有更多成交记录", beyond.text)
        self.assertIn("最多第 3 页", beyond.text)

    async def test_history_quality_filter_uses_sc_core_page(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        calls = []

        async def fake_sc_page(item_id, region, page, quality=None):
            calls.append((item_id, region, page, quality))
            return {
                "prices": [
                    {
                        "amount": 1,
                        "price": 2500,
                        "time": "2026-10-21T05:00:00Z",
                        "additional": {"qlt": 4},
                    }
                ],
                "total": 401,
                "source": "sc_core",
            }

        plugin._fetch_sc_core_history_page = fake_sc_page  # type: ignore[assignment]
        result = await plugin._handle_auction_history("原子 2 红")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(calls, [("wg53", "eu", 2, 4)])
        self.assertEqual(result.auction_view["history_page"], 2)
        self.assertEqual(result.auction_view["history_filter_label"], "红")
        self.assertIn("品质 红", result.text)
        self.assertIn("SC CORE", result.text)

    async def test_auction_history_falls_back_to_lunar(self):
        class EmptyHistoryClient(FakeClient):
            async def get_auction_history(self, item_id, limit=20, offset=0):
                return {"total": 0, "prices": []}

        plugin = self.make_plugin()
        plugin._make_client = lambda: EmptyHistoryClient()  # type: ignore[assignment]

        async def fake_lunar(item_id, region, limit=200):
            self.assertEqual(item_id, "1pyq")
            return {
                "total": 6,
                "prices": [
                    {
                        "amount": 1,
                        "price": 100000 + index * 1000,
                        "time": datetime.now(timezone.utc).isoformat(),
                        "additional": {
                            "qlt": index % 6,
                            "attributes": [
                                {"definitionId": "recoil_pre", "quality": index % 6},
                                {"definitionId": "aiming_speed_modifier_pre", "quality": (index + 1) % 6},
                                {"definitionId": "ergonomics_pre", "quality": (index + 2) % 6},
                            ],
                        },
                    }
                    for index in range(6)
                ],
            }

        plugin._fetch_lunar_auction_history = fake_lunar  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 武器模块")
        self.assertIn("Lunar 第三方成交缓存", text)
        self.assertIn("垂直 聚焦 舒适", text)

    async def test_auction_premium_chinese_name(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 高级账户 180天")
        self.assertIn("高级账户 180天", text)
        self.assertIn("7l9d3", text)

    async def test_dated_history_stops_on_repeated_pages(self):
        class RepeatingClient:
            region = "eu"

            def __init__(self, prices):
                self.prices = prices
                self.calls = 0

            async def get_auction_history(self, item_id, limit=20, offset=0):
                self.calls += 1
                return {"total": 4000, "prices": self.prices}

        prices = [
            {
                "amount": 1,
                "price": 1000 + index,
                "time": "2026-10-22T05:00:00Z",
                "additional": {"qlt": 3},
            }
            for index in range(200)
        ]
        client = RepeatingClient(prices)
        before = datetime(2026, 1, 1, tzinfo=timezone.utc)
        payload, errors = await self.make_plugin()._fetch_dated_history(
            client,
            "wg53",
            before=before,
            quality_filter=3,
            limit=20,
        )
        self.assertEqual(errors, [])
        self.assertEqual(client.calls, 3)
        self.assertEqual(payload["scanned"], 600)
        self.assertTrue(payload["repeated_page"])
        self.assertEqual(payload["prices"], [])

    async def test_sc_core_fallback_fills_old_history(self):
        plugin = self.make_plugin()
        plugin.config["sc_core_fallback"] = True
        plugin._make_client = lambda: EmptyClient()  # type: ignore[assignment]

        async def fake_sc_history(*args, **kwargs):
            return {
                "prices": [
                    {
                        "time": "2026-06-10T10:00:00Z",
                        "price": 12345,
                        "amount": 1,
                        "additional": {"qlt": 3},
                    }
                ],
                "source": "sc_core",
                "window_exhausted": False,
            }, []

        plugin._fetch_sc_core_history = fake_sc_history  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 原子 粉 6.11")
        self.assertIn("历史成交", text)
        self.assertIn("12,345", text)
        self.assertIn("SC CORE", text)

    async def test_auction_no_data_includes_item_name(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: EmptyClient()  # type: ignore[assignment]

        async def no_lunar(item_id, region, limit=200):
            return None

        plugin._fetch_lunar_auction_history = no_lunar  # type: ignore[assignment]
        text = await collect(plugin, "/sz 拍卖 原子")
        self.assertIn("未查到关于「原子」的成交记录", text)
        self.assertNotIn("稀有", text)

        dated = await collect(plugin, "/sz 拍卖 原子 26.6.11")
        self.assertIn("截至 2026/6/11 未查到关于「原子」的成交记录", dated)

    async def test_premium_synonym_suggests_candidates(self):
        auction = await collect(self.make_plugin(), "/sz 拍卖 高级会员")
        self.assertIn("没有精确匹配「高级会员」", auction)
        self.assertIn("高级账户", auction)

        item = await collect(self.make_plugin(), "/sz 物品 高级会员")
        self.assertIn("没有精确匹配「高级会员」", item)
        self.assertIn("高级账户", item)

    async def test_short_item_query_suggests_candidates(self):
        text = await collect(self.make_plugin(), "/sz 市场 原")
        self.assertIn("没有精确匹配「原」", text)
        self.assertIn("原子", text)
        self.assertIn("sz 候选", text)

    async def test_candidate_list_builds_image_view(self):
        plugin = self.make_plugin()
        result = await plugin._handle_item("AK", event=FakeEvent("/sz 物品 AK"))
        self.assertIsInstance(result, PluginReply)
        view = result.candidate_view
        self.assertIsNotNone(view)
        self.assertGreater(len(view["entries"]), 1)
        self.assertEqual(view["entries"][0]["index"], 1)
        self.assertEqual(result.sub, "candidates")

    async def test_candidate_selection_replays_auction(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        first = await collect(plugin, "/sz 拍卖 原 粉")
        self.assertIn("没有精确匹配「原」", first)
        self.assertIn("sz 候选 <序号>", first)

        result = await collect(plugin, "/sz 候选 1")
        self.assertIn("STALZONE · 拍卖行", result)
        self.assertIn("原子", result)
        self.assertIn("仅看品质：稀有", result)

        # The pending list is consumed after a successful selection.
        again = await collect(plugin, "/sz 候选 1")
        self.assertIn("没有待选择的候选", again)

    async def test_candidate_selection_replays_item(self):
        plugin = self.make_plugin()
        first = await collect(plugin, "/sz 物品 原")
        self.assertIn("没有精确匹配「原」", first)
        # ``sz 1`` is the short form of ``sz 候选 1``.
        result = await collect(plugin, "/sz 1")
        self.assertIn("STALZONE · 物品", result)
        self.assertIn("ID：wg53", result)

    async def test_candidate_invalid_index_keeps_pending(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        await collect(plugin, "/sz 拍卖 原 粉")
        invalid = await collect(plugin, "/sz 候选 99")
        self.assertIn("序号超出范围", invalid)
        result = await collect(plugin, "/sz 候选 1")
        self.assertIn("STALZONE · 拍卖行", result)

    async def test_candidate_selection_replays_clan(self):
        class MultiClanClient(FakeClient):
            async def list_clans(self, limit=100, offset=0):
                return {
                    "totalClans": 2,
                    "data": [
                        {
                            "id": "c1",
                            "name": "Clan #1",
                            "tag": "TAG1",
                            "level": 1,
                            "levelPoints": 1,
                            "alliance": "duty",
                            "memberCount": 1,
                            "leader": "A",
                        },
                        {
                            "id": "c2",
                            "name": "Clan #2",
                            "tag": "TAG2",
                            "level": 2,
                            "levelPoints": 2,
                            "alliance": "freedom",
                            "memberCount": 2,
                            "leader": "B",
                        },
                    ],
                }

        plugin = self.make_plugin()
        plugin._make_client = lambda: MultiClanClient()  # type: ignore[assignment]
        first = await collect(plugin, "/sz 战队 Cla")
        self.assertIn("STALZONE · 战队候选", first)
        self.assertIn("sz 候选", first)
        result = await collect(plugin, "/sz 候选 2")
        self.assertIn("Clan #2 [TAG2]", result)
        self.assertIn("ID：c2", result)

    async def test_auction_bilingual_name(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz auction 寒冰")
        self.assertIn("寒冰 / Chilly", text)
        self.assertIn("ljn2", text)

    async def test_regions(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz regions")
        self.assertIn("EU — EUROPE", text)

    async def test_clans_list(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz clans")
        self.assertIn("Clan #1 [TAG]", text)

    async def test_clan_search(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz clan Clan #1")
        self.assertIn("Clan #1 [TAG]", text)
        self.assertIn("User token", text)

    async def test_clan_tag_length_and_parenthesized_priority(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: ParenthesizedClanClient()  # type: ignore[assignment]
        # "LONG" is both a tag in Alpha's name and Beta's tag field; the
        # parenthesized name tag wins.
        text = await collect(plugin, "/sz 战队 [long]")
        self.assertIn("Alpha (LONG) [FIELD1]", text)
        self.assertNotIn("Beta", text)
        # Tags are not restricted to four letters.
        text = await collect(plugin, "/sz 战队 FIELD1")
        self.assertIn("Alpha (LONG) [FIELD1]", text)
        # Without a tag match, fall back to the full name.
        text = await collect(plugin, "/sz 战队 Beta")
        self.assertIn("Beta [LONG]", text)

    async def test_clan_directory_is_cached(self):
        plugin = self.make_plugin()
        client = CountingClanClient()
        plugin._make_client = lambda: client  # type: ignore[assignment]
        await collect(plugin, "/sz 战队 does-not-exist")
        first_calls = len(client.calls)
        self.assertEqual(first_calls, 3)
        await collect(plugin, "/sz 战队 does-not-exist")
        self.assertEqual(len(client.calls), first_calls)

    async def test_clan_not_found_mentions_private_profile(self):
        plugin = self.make_plugin()
        client = CountingClanClient()
        client.clans = []
        plugin._make_client = lambda: client  # type: ignore[assignment]
        text = await collect(plugin, "/sz 战队 unknown")
        self.assertIn("战队名称错误或战队资料未公开", text)

    async def test_operations(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz operations operation_bigcleanup")
        self.assertIn("行动记录", text)
        self.assertIn("operation_bigcleanup", text)

    async def test_player_region_override(self):
        class RegionClient(FakeClient):
            last_region = ""

            def __init__(self, region):
                self.region = region
                RegionClient.last_region = region

        plugin = self.make_plugin()
        plugin._make_client = lambda region=None: RegionClient(region or "eu")  # type: ignore[assignment]
        text = await collect(plugin, "/sz 玩家 aaa Ru")
        self.assertIn("aaa｜RU", text)
        self.assertIn("阵营：自由", text)
        self.assertEqual(RegionClient.last_region, "ru")

        text = await collect(plugin, "/sz 玩家 bbb")
        self.assertIn("bbb｜EU", text)
        self.assertIn("阵营：纪律", text)
        self.assertEqual(RegionClient.last_region, "eu")

        text = await collect(plugin, "/sz 玩家 ccc Nea")
        self.assertIn("ccc｜NEA", text)
        self.assertEqual(RegionClient.last_region, "nea")

    async def test_clan_region_override(self):
        class ClanRegionClient(FakeClient):
            last_region = ""

            def __init__(self, region):
                self.region = region
                ClanRegionClient.last_region = region

        plugin = self.make_plugin()
        plugin._make_client = lambda region=None: ClanRegionClient(region or "eu")  # type: ignore[assignment]
        text = await collect(plugin, "/sz 战队 TAG nea")
        self.assertIn("Clan #1 [TAG]", text)
        self.assertIn("NEA", text)
        self.assertEqual(ClanRegionClient.last_region, "nea")

    async def test_missing_item_returns_notice_card(self):
        plugin = self.make_plugin()
        result = await plugin._handle_item("qqqzzzxxx999")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "notice")
        self.assertIn("未查到关于「qqqzzzxxx999」的物品信息", result.text)
        self.assertEqual(result.notice_view["kind_label"], "物品")
        self.assertEqual(result.notice_view["query"], "qqqzzzxxx999")
        self.assertEqual(result.notice_view["region"], "全服")

    def test_notice_query_casing_preserves_input(self):
        plugin = self.make_plugin()
        upper = plugin._not_found("player", "SAKURA_AKIRA")
        self.assertEqual(upper.notice_view["query"], "sakura_akira")
        mixed = plugin._not_found("player", "Sakura_Akira")
        self.assertEqual(mixed.notice_view["query"], "Sakura_Akira")
        self.assertIn("Sakura_Akira", mixed.text)

    async def test_missing_auction_item_uses_item_notice(self):
        plugin = self.make_plugin()
        result = await plugin._handle_auction("qqqzzzxxx999")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "notice")
        self.assertEqual(result.notice_view["kind_label"], "物品")
        self.assertEqual(result.notice_view["region"], "全服")
        self.assertIn("物品库中不存在该物品", result.notice_view["note"])

    async def test_missing_player_returns_notice_card(self):
        from api_client import NotFoundError

        class MissingProfileClient(FakeClient):
            async def get_profile(self, name, *, region=None):
                raise NotFoundError("HTTP 404", status_code=404)

        plugin = self.make_plugin()
        plugin._make_client = lambda region=None: MissingProfileClient()  # type: ignore[assignment]
        result = await plugin._handle_profile("Nobody Nea")
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "notice")
        self.assertIn("未查到关于「Nobody」的玩家信息", result.text)
        self.assertEqual(result.notice_view["region"], "NEA")
        self.assertIn("NEA 区服", result.notice_view["note"])

    def test_base_icon_package_is_slim(self):
        icons = list((PLUGIN_ROOT / "item_icons").glob("*.png"))
        self.assertGreaterEqual(len(icons), 800)
        self.assertLessEqual(len(icons), 900)

    def test_notice_card_renders_query(self):
        from image_renderer import find_cjk_font, render_notice_card

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        path = render_notice_card(
            {
                "title": "STALZONE · 查询结果",
                "kind_label": "玩家",
                "query": "Nobody",
                "region": "RU",
                "now": "2026-10-23 20:00",
                "note": "请检查角色名拼写与区服。",
            }
        )
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    async def test_notice_card_routes_through_plugin(self):
        plugin = self.make_plugin()
        plugin.config["render_mode"] = "image"
        result = await plugin._handle_item("qqqzzzxxx999")
        self.assertIsInstance(result, PluginReply)
        path = await plugin._render_image(
            result.text,
            result.sub or "",
            notice_view=result.notice_view,
        )
        if path is None:
            self.skipTest("Pillow or CJK font unavailable")
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    async def test_shared_http_client_reused(self):
        plugin = self.make_plugin()
        plugin.config.update({"client_id": "id", "client_secret": "secret"})
        first = plugin._make_client()
        second = plugin._make_client()
        self.assertIs(first._client, second._client)
        await plugin.terminate()

    async def test_emission_region_override(self):
        class EmissionRegionClient(FakeClient):
            last_region = ""

            def __init__(self, region):
                self.region = region
                EmissionRegionClient.last_region = region

        plugin = self.make_plugin()
        plugin._make_client = lambda region=None: EmissionRegionClient(region or "eu")  # type: ignore[assignment]
        text = await collect(plugin, "/sz 风暴 RU")
        self.assertIn("RU｜", text)
        self.assertIn("距离上次风暴", text)
        self.assertEqual(EmissionRegionClient.last_region, "ru")

        await collect(plugin, "/sz 风暴")
        self.assertEqual(EmissionRegionClient.last_region, "eu")

        # Some clients repeat the subcommand as the argument or append an
        # invisible character; `/sz 风暴` must still query the default region.
        repeated = await collect(plugin, "/sz 风暴 风暴")
        self.assertIn("距离上次风暴", repeated)
        invisible = await collect(plugin, "/sz 风暴 \u200b")
        self.assertIn("距离上次风暴", invisible)

        # Invalid region values fall back to the configured default instead of
        # blocking the query with the usage card.
        fallback = await collect(plugin, "/sz 风暴 xx")
        self.assertIn("距离上次风暴", fallback)
        self.assertEqual(EmissionRegionClient.last_region, "eu")

        # Prefixless `sz fb` is the alias form the bug report used.
        bare = [
            item async for item in plugin.sz_bare(FakeEvent("sz fb"))
        ]
        self.assertTrue(bare)
        self.assertIn("距离上次风暴", bare[0][1])

    async def test_llm_emission_ignores_non_region_value(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda region=None: FakeClient()  # type: ignore[assignment]
        results = [
            item
            async for item in plugin.llm_emission(
                FakeEvent("/sz"), region="风暴"
            )
        ]
        self.assertTrue(results)
        self.assertIn("距离上次风暴", results[0][1])

    async def test_emission_cache_hits(self):
        class CountingClient(FakeClient):
            calls = 0

            async def get_emission(self):
                CountingClient.calls += 1
                return {
                    "previousStart": "2026-10-22T03:00:00Z",
                    "previousEnd": "2026-10-22T03:30:00Z",
                }

        plugin = self.make_plugin()
        plugin._make_client = lambda: CountingClient()  # type: ignore[assignment]
        first = await collect(plugin, "/sz 风暴")
        second = await collect(plugin, "/sz 风暴")
        self.assertIn("距离上次风暴", first)
        self.assertIn("距离上次风暴", second)
        self.assertEqual(CountingClient.calls, 1)
        self.assertEqual(plugin._cache_stats()[1], 1)

    async def test_group_cooldown(self):
        plugin = self.make_plugin()
        plugin.config["command_cooldown"] = 2.0
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        first = await collect(plugin, "/sz 区服")
        second = await collect(plugin, "/sz 区服")
        self.assertIn("EU", first)
        self.assertIn("查询太频繁", second)

    async def test_762_candidates_have_bundled_icons(self):
        plugin = self.make_plugin()
        result = await plugin._handle_item("7.62", event=FakeEvent("/sz 物品 7.62"))
        self.assertIsInstance(result, PluginReply)
        await plugin._attach_candidate_icons(result.candidate_view)
        entries = result.candidate_view["entries"]
        self.assertTrue(entries)
        self.assertTrue(all(entry.get("icon_path") for entry in entries))
        self.assertTrue(_looks_like_image(bytes([0x89, 80, 78, 71, 13, 10, 26, 10])))
        self.assertFalse(_looks_like_image(b"<html>not an image</html>"))

    async def test_diag_command(self):
        class AdminEvent(FakeEvent):
            role = "admin"

            def is_admin(self):
                return True

        plugin = self.make_plugin()
        results = []
        async for item in plugin.sz(AdminEvent("/sz diag")):
            results.append(item[1])
        text = "\n".join(results)
        self.assertIn("STALZONE · 运行诊断", text)
        self.assertIn("插件 ", text)
        self.assertIn("凭证：未配置", text)
        self.assertIn("API 缓存", text)
        alias_results = []
        async for item in plugin.sz(AdminEvent("/sz 状态")):
            alias_results.append(item[1])
        alias = "\n".join(alias_results)
        self.assertIn("STALZONE · 运行诊断", alias)

    async def test_diag_image_view(self):
        plugin = self.make_plugin()
        result = await plugin._handle_diag()
        self.assertIsInstance(result, PluginReply)
        self.assertEqual(result.sub, "diag")
        self.assertIn("groups", result.diag_view)
        self.assertIn("metrics", result.diag_view)
        from image_renderer import find_cjk_font, render_diag_card

        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        path = render_diag_card(result.diag_view)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    async def test_player_command(self):
        plugin = self.make_plugin()
        plugin._make_client = lambda: FakeClient()  # type: ignore[assignment]
        text = await collect(plugin, "/sz player Sakura")
        self.assertIn("Sakura", text)
        self.assertIn("角色资料", text)

    async def test_icon_extension_directory_is_used(self):
        from shutil import copyfile

        with tempfile.TemporaryDirectory() as temp:
            old = os.environ.get("ASTRBOT_DATA_DIR")
            os.environ["ASTRBOT_DATA_DIR"] = temp
            try:
                plugin = StalzonePlugin(Context(), {"region": "eu"})
                extension = (
                    Path(temp) / "astrbot_plugin_stalzone" / "item_icons"
                )
                extension.mkdir(parents=True, exist_ok=True)
                target = extension / "extensiontest.png"
                copyfile(PLUGIN_ROOT / "logo.png", target)
                found = await plugin._fetch_icon(
                    "https://example.test/extensiontest.png"
                )
                self.assertEqual(found, target)
            finally:
                if old is None:
                    os.environ.pop("ASTRBOT_DATA_DIR", None)
                else:
                    os.environ["ASTRBOT_DATA_DIR"] = old

    async def test_item_atom_details(self):
        text = await collect(self.make_plugin(), "/sz item 原子")
        self.assertIn("原子", text)
        self.assertIn("生命：", text)
        self.assertIn("玻尔原子模型", text)

    async def test_unknown_command(self):
        text = await collect(self.make_plugin(), "/sz nope")
        self.assertIn("未知指令", text)


class AutoEmissionTests(unittest.IsolatedAsyncioTestCase):
    GROUP_TARGET = "aiocqhttp:GroupMessage:123456"
    OTHER_GROUP_TARGET = "aiocqhttp:GroupMessage:654321"
    PRIVATE_TARGET = "aiocqhttp:FriendMessage:123456"
    OFFICIAL_TARGET = "qq_official:GroupMessage:GROUP-abc123"
    OFFICIAL_WEBHOOK_TARGET = (
        "qq_official_webhook:GroupMessage:USER-111_GROUP-xyz789"
    )
    CUSTOM_ONEBOT_TARGET = "qq:GroupMessage:123456"
    UNIQUE_ONEBOT_TARGET = "aiocqhttp:GroupMessage:111222_333444"

    class Client(FakeClient):
        def __init__(self, payload):
            self.payload = payload
            self.calls = 0

        async def get_emission(self):
            self.calls += 1
            return self.payload

    class TargetEvent(FakeEvent):
        def __init__(self, text: str, target: str):
            super().__init__(text)
            self.unified_msg_origin = target

    def make_plugin(self):
        plugin = StalzonePlugin(
            Context(),
            {
                "region": "eu",
                "api_base": "https://dapi.stalzone.com",
                "render_mode": "text",
                "lunar_enrich": False,
                "sc_core_fallback": False,
                "command_cooldown": 0,
                "emission_notify_target": self.GROUP_TARGET,
            },
        )
        plugin._pass_now = datetime(
            2026, 11, 26, 12, 0, tzinfo=timezone(timedelta(hours=8))
        )
        return plugin

    def test_watermark_switch_applies_globally(self):
        import image_renderer as renderer

        old = renderer.CREATOR_WATERMARK_HIDDEN
        try:
            StalzonePlugin(
                Context(),
                {"region": "eu", "hide_creator_watermark": True},
            )
            self.assertTrue(renderer.CREATOR_WATERMARK_HIDDEN)
            StalzonePlugin(Context(), {"region": "eu"})
            self.assertFalse(renderer.CREATOR_WATERMARK_HIDDEN)
        finally:
            renderer.set_creator_watermark_hidden(old)

    def test_help_cache_key_tracks_watermark_setting(self):
        plugin = self.make_plugin()
        before = plugin._help_cache_path()
        plugin.config["hide_creator_watermark"] = True
        after = plugin._help_cache_path()
        self.assertNotEqual(before, after)

    def test_enabled_by_default_and_config_flag(self):
        plugin = StalzonePlugin(Context(), {})
        self.assertTrue(plugin._auto_notify_enabled())
        plugin.config["emission_auto_notify"] = False
        self.assertFalse(plugin._auto_notify_enabled())

    def test_api_timeout_config_clamps(self):
        plugin = self.make_plugin()
        self.assertEqual(plugin._api_timeout(), 10.0)
        plugin.config["api_timeout"] = 30
        self.assertEqual(plugin._api_timeout(), 30.0)
        plugin.config["api_timeout"] = 1
        self.assertEqual(plugin._api_timeout(), 5.0)
        plugin.config["api_timeout"] = 999
        self.assertEqual(plugin._api_timeout(), 60.0)
        plugin.config["api_timeout"] = "bad"
        self.assertEqual(plugin._api_timeout(), 10.0)

    def test_background_config_applies_globally(self):
        import image_renderer as renderer

        try:
            StalzonePlugin(
                Context(),
                {
                    "region": "eu",
                    "card_background": "03 瞭望塔",
                    "card_panel_opacity": 0.5,
                },
            )
            stamp = renderer.card_background_stamp()
            self.assertIn("wallpaper_03.jpg", stamp)
            self.assertIn("|128", stamp)
        finally:
            StalzonePlugin(Context(), {"region": "eu"})

    async def test_empty_whitelist_skips_api_polling(self):
        plugin = self.make_plugin()
        client = self.Client({})
        plugin._make_client = lambda: client  # type: ignore[assignment]
        await plugin._emission_auto_tick(force=True)
        self.assertEqual(client.calls, 0)
        self.assertEqual(plugin._notify_targets(), [])

    async def test_outside_window_uses_slow_probe(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [self.GROUP_TARGET]
        client = self.Client({"previousEnd": "2026-10-22T03:30:00Z"})
        plugin._make_client = lambda: client  # type: ignore[assignment]
        plugin._auto_state = {
            "last_previous_end": (
                datetime.now(timezone.utc) - timedelta(hours=1)
            ).isoformat()
        }
        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 1)
        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 1)
        plugin._auto_state["last_probe_at"] = (
            datetime.now(timezone.utc) - timedelta(minutes=4)
        ).isoformat()
        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 2)

    async def test_slow_probe_catches_storm_after_old_window(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [self.GROUP_TARGET]
        now = datetime.now(timezone.utc)
        old_end = (now - timedelta(hours=6)).isoformat()
        client = self.Client(
            {
                "currentStart": (now - timedelta(minutes=5)).isoformat(),
                "previousStart": (now - timedelta(hours=6)).isoformat(),
                "previousEnd": old_end,
            }
        )
        plugin._make_client = lambda: client  # type: ignore[assignment]
        plugin._auto_state = {"last_previous_end": old_end}
        sent = []

        async def fake_send(payload, region, targets):
            sent.append(list(targets))
            return list(targets), []

        plugin._send_emission_alert = fake_send  # type: ignore[assignment]
        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 1)
        self.assertEqual(sent, [[self.GROUP_TARGET]])
        self.assertTrue(plugin._auto_state["active"])

    async def test_window_detects_once_and_deduplicates(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [self.GROUP_TARGET]
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=8)
        client = self.Client(
            {
                "currentStart": start.isoformat(),
                "previousStart": (now - timedelta(hours=4)).isoformat(),
                "previousEnd": (now - timedelta(hours=3)).isoformat(),
            }
        )
        plugin._make_client = lambda: client  # type: ignore[assignment]
        plugin._auto_state = {
            "last_previous_end": (now - timedelta(hours=2, minutes=30)).isoformat()
        }
        sent = []

        async def fake_send(payload, region, targets):
            sent.append((payload, region, list(targets)))
            return list(targets), []

        plugin._send_emission_alert = fake_send  # type: ignore[assignment]
        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 1)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][1], "eu")
        self.assertEqual(sent[0][2], [self.GROUP_TARGET])
        self.assertTrue(plugin._auto_state["active"])
        self.assertEqual(plugin._auto_state["last_notified_start"], start.isoformat())

        await plugin._emission_auto_tick()
        self.assertEqual(client.calls, 2)
        self.assertEqual(len(sent), 1)

    async def test_send_false_is_treated_as_failure(self):
        class FailingContext(Context):
            async def send_message(self, target, chain):
                return False

        class FakeChain:
            def message(self, text):
                return self

        plugin = StalzonePlugin(FailingContext(), {"region": "eu"})
        payload = {"currentStart": datetime.now(timezone.utc).isoformat()}
        with patch.object(main_module, "MessageChain", FakeChain), patch.object(
            main_module,
            "render_emission_alert_card",
            lambda view, font_path=None: None,
        ):
            sent, failed = await plugin._send_emission_alert(
                payload, "eu", [self.GROUP_TARGET]
            )
        self.assertEqual(sent, [])
        self.assertEqual(failed, [self.GROUP_TARGET])

    async def test_partial_delivery_retries_only_failed_groups(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = ["111111", "222222"]
        now = datetime.now(timezone.utc)
        client = self.Client(
            {
                "currentStart": now.isoformat(),
                "previousEnd": (now - timedelta(hours=3)).isoformat(),
            }
        )
        plugin._make_client = lambda: client  # type: ignore[assignment]
        calls = []

        async def fake_send(payload, region, targets):
            calls.append(list(targets))
            if len(calls) == 1:
                return [targets[0]], [targets[1]]
            return list(targets), []

        plugin._send_emission_alert = fake_send  # type: ignore[assignment]
        await plugin._emission_auto_tick(force=True)
        first = "aiocqhttp:GroupMessage:111111"
        second = "aiocqhttp:GroupMessage:222222"
        self.assertEqual(calls[0], [first, second])
        self.assertEqual(plugin._auto_state["notified_targets"], [first])
        await plugin._emission_auto_tick(force=True)
        self.assertEqual(calls[1], [second])
        self.assertEqual(
            plugin._auto_state["notified_targets"], [first, second]
        )

    async def test_alert_send_uses_proactive_message_chain(self):
        class RecordingContext(Context):
            def __init__(self):
                self.sent = []

            async def send_message(self, target, chain):
                self.sent.append((target, chain))

        class FakePlain:
            def __init__(self, text):
                self.text = text

        class FakeChain:
            def __init__(self, components=None):
                self.components = list(components or [])

            def message(self, text):
                self.components.append(FakePlain(text))
                return self

        context = RecordingContext()
        plugin = StalzonePlugin(
            context,
            {"region": "eu", "emission_notify_target": self.GROUP_TARGET},
        )
        payload = {
            "currentStart": datetime.now(timezone.utc).isoformat(),
            "previousEnd": (
                datetime.now(timezone.utc) - timedelta(hours=3)
            ).isoformat(),
        }
        with patch.object(main_module, "MessageChain", FakeChain), patch.object(
            main_module,
            "render_emission_alert_card",
            lambda view, font_path=None: None,
        ):
            sent, failed = await plugin._send_emission_alert(
                payload, "eu", [self.GROUP_TARGET]
            )
        self.assertEqual(sent, [self.GROUP_TARGET])
        self.assertEqual(failed, [])
        self.assertEqual(len(context.sent), 1)
        target, chain = context.sent[0]
        self.assertEqual(target, self.GROUP_TARGET)
        self.assertIn("辐射风暴已开始", chain.components[0].text)

    async def test_subscription_command_mentions_and_persists(self):
        class SubscribeEvent(FakeEvent):
            def __init__(self, text, target, user_id, name, private):
                super().__init__(text)
                self.unified_msg_origin = target
                self.user_id = user_id
                self.name = name
                self.private = private

            def get_sender_id(self):
                return self.user_id

            def get_sender_name(self):
                return self.name

            def is_private_chat(self):
                return self.private

            def chain_result(self, chain):
                return ("chain", chain)

        class FakeAt:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakePlain:
            def __init__(self, text):
                self.text = text

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin.config["client_id"] = "test"
        plugin.config["client_secret"] = "test"
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        plugin._auto_state = {}
        plugin._start_emission_auto = lambda: None  # type: ignore[assignment]
        event = SubscribeEvent(
            "/sz 风暴订阅",
            self.GROUP_TARGET,
            "456",
            "Tester",
            False,
        )
        with patch.object(main_module, "AstrAt", FakeAt), patch.object(
            main_module, "AstrPlain", FakePlain
        ):
            result = plugin._handle_emission_subscribe(event)
        self.assertEqual(result[0], "chain")
        self.assertEqual(result[1][0].kwargs["qq"], "456")
        self.assertIn("已成功订阅下一场风暴", result[1][1].text)
        subscribers = plugin._emission_subscribers()
        self.assertEqual(len(subscribers), 1)
        saved = json.loads(plugin._auto_state_path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["subscribers"]), 1)

        restarted = self.make_plugin()
        restarted._auto_state_path = plugin._auto_state_path
        restarted._auto_state = restarted._load_auto_state()
        self.assertEqual(len(restarted._emission_subscribers()), 1)

        status = plugin._handle_emission_subscribe(event, "状态")
        self.assertIn("已订阅下一场风暴", status[1])
        cancelled = plugin._handle_emission_subscribe(event, "取消")
        self.assertIn("已取消风暴订阅", cancelled[1])
        self.assertEqual(plugin._emission_subscribers(), {})

    async def test_blizzard_mentions_all_when_bot_is_admin(self):
        class FakeAt:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakePlain:
            def __init__(self, text):
                self.text = text

        class RoleBot:
            def __init__(self, role="admin", error=None):
                self.role = role
                self.error = error
                self.calls = []

            async def call_action(self, action, **params):
                self.calls.append((action, params))
                if self.error is not None:
                    raise self.error
                return {
                    "user_id": params["user_id"],
                    "group_id": params["group_id"],
                    "role": self.role,
                }

        class BlizzardEvent:
            def __init__(self, bot=None, group_id="456", text="/sz 暴风雪"):
                self.message_str = text
                self.unified_msg_origin = (
                    f"aiocqhttp:GroupMessage:{group_id}"
                    if group_id
                    else "aiocqhttp:FriendMessage:456"
                )
                self.bot = bot
                self._group_id = group_id

            def get_group_id(self):
                return self._group_id

            def get_self_id(self):
                return "123"

            def get_sender_id(self):
                return "999"

            def get_sender_name(self):
                return "Tester"

            def is_private_chat(self):
                return not self._group_id

            def get_platform_name(self):
                return "aiocqhttp"

            def plain_result(self, text):
                return ("plain", text)

            def chain_result(self, chain):
                return ("chain", chain)

        plugin = self.make_plugin()
        bot = RoleBot("admin")
        with patch.object(main_module, "AstrAt", FakeAt), patch.object(
            main_module, "AstrPlain", FakePlain
        ):
            preview = []
            async for item in plugin.sz(BlizzardEvent(bot=bot)):
                preview.append(item)
            self.assertEqual(len(preview), 1)
            self.assertEqual(preview[0][0], "plain")
            self.assertEqual(preview[0][1], main_module.BLIZZARD_CONFIRM_PROMPT)
            self.assertIn("/sz 暴风雪确认", preview[0][1])
            self.assertIn("拥有群主/管理员时会 @全体成员", preview[0][1])
            self.assertEqual(bot.calls, [])
            self.assertEqual(plugin._blizzard_cooldowns, {})

            results = []
            async for item in plugin.sz(
                BlizzardEvent(bot=bot, text="/sz 暴风雪 确认")
            ):
                results.append(item)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], "chain")
        self.assertEqual(results[0][1][0].kwargs["qq"], "all")
        self.assertEqual(
            results[0][1][1].text,
            "【暴风雪预警】 已触发暴风雪提醒：暴风雪可能临近或已经开始。"
            "（群成员手动触发，非官方自动检测，请以游戏内实际情况为准）",
        )
        self.assertEqual(bot.calls[0][0], "get_group_member_info")
        self.assertEqual(bot.calls[0][1]["group_id"], 456)
        self.assertEqual(bot.calls[0][1]["user_id"], 123)
        self.assertTrue(bot.calls[0][1]["no_cache"])

        again = await plugin._handle_blizzard(
            BlizzardEvent(bot=bot, text="/sz 暴风雪 确认"), "确认"
        )
        self.assertEqual(again[0], "plain")
        self.assertIn("秒后再试", again[1])

    async def test_blizzard_direct_trigger_forms_skip_prompt(self):
        class FakeAt:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakePlain:
            def __init__(self, text):
                self.text = text

        class RoleBot:
            async def call_action(self, action, **params):
                return {
                    "user_id": params["user_id"],
                    "group_id": params["group_id"],
                    "role": "admin",
                }

        class BlizzardEvent:
            def __init__(self, text):
                self.message_str = text
                self.unified_msg_origin = "aiocqhttp:GroupMessage:456"
                self.bot = RoleBot()

            def get_group_id(self):
                return "456"

            def get_self_id(self):
                return "123"

            def get_sender_id(self):
                return "999"

            def get_sender_name(self):
                return "Tester"

            def is_private_chat(self):
                return False

            def get_platform_name(self):
                return "aiocqhttp"

            def plain_result(self, text):
                return ("plain", text)

            def chain_result(self, chain):
                return ("chain", chain)

        forms = [
            "/sz 暴风雪确认",
            "/sz 暴风雪提醒",
            "/sz 暴风雪预警",
            "/sz 暴风雪 提醒",
            "/sz 暴风雪 确认",
            "/sz 暴风雪 发送",
        ]
        with patch.object(main_module, "AstrAt", FakeAt), patch.object(
            main_module, "AstrPlain", FakePlain
        ):
            for text in forms:
                plugin = self.make_plugin()
                results = []
                async for item in plugin.sz(BlizzardEvent(text)):
                    results.append(item)
                self.assertEqual(len(results), 1, text)
                self.assertEqual(results[0][0], "chain", text)
                self.assertEqual(results[0][1][0].kwargs["qq"], "all", text)
                self.assertEqual(
                    results[0][1][1].text,
                    main_module.BLIZZARD_ALERT_TEXT,
                    text,
                )

    async def test_blizzard_falls_back_without_at_all_permission(self):
        class RoleBot:
            def __init__(self, role="member", error=None):
                self.role = role
                self.error = error

            async def call_action(self, action, **params):
                if self.error is not None:
                    raise self.error
                return {
                    "user_id": params["user_id"],
                    "group_id": params["group_id"],
                    "role": self.role,
                }

        class BlizzardEvent:
            def __init__(self, bot=None, group_id="456", text="/sz 暴风雪"):
                self.message_str = text
                self.unified_msg_origin = (
                    f"aiocqhttp:GroupMessage:{group_id}"
                    if group_id
                    else "aiocqhttp:FriendMessage:456"
                )
                self.bot = bot
                self._group_id = group_id
                self.session_id = group_id or "456"

            def get_group_id(self):
                return self._group_id

            def get_self_id(self):
                return "123"

            def is_private_chat(self):
                return not self._group_id

            def plain_result(self, text):
                return ("plain", text)

        plugin = self.make_plugin()
        result = await plugin._handle_blizzard(
            BlizzardEvent(bot=RoleBot("member")), "确认"
        )
        self.assertEqual(result[0], "plain")
        self.assertEqual(result[1], main_module.BLIZZARD_ALERT_TEXT)

        plugin._blizzard_cooldowns.clear()
        result = await plugin._handle_blizzard(
            BlizzardEvent(bot=RoleBot(error=RuntimeError("adapter offline"))),
            "确认",
        )
        self.assertEqual(result[0], "plain")
        self.assertEqual(result[1], main_module.BLIZZARD_ALERT_TEXT)

        plugin._blizzard_cooldowns.clear()
        result = await plugin._handle_blizzard(
            BlizzardEvent(group_id=""), "确认"
        )
        self.assertEqual(result[0], "plain")
        self.assertEqual(result[1], main_module.BLIZZARD_ALERT_TEXT)

    async def test_private_subscription_has_no_mention(self):
        class SubscribeEvent(FakeEvent):
            def __init__(self, text):
                super().__init__(text)
                self.unified_msg_origin = self.target = (
                    "aiocqhttp:FriendMessage:456"
                )

            def get_sender_id(self):
                return "456"

            def get_sender_name(self):
                return "Tester"

            def is_private_chat(self):
                return True

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        plugin = self.make_plugin()
        plugin.config["client_id"] = "test"
        plugin.config["client_secret"] = "test"
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        plugin._auto_state = {}
        plugin._start_emission_auto = lambda: None  # type: ignore[assignment]
        result = plugin._handle_emission_subscribe(SubscribeEvent("/sz 风暴订阅"))
        self.assertEqual(result[0], "plain")
        self.assertIn("已成功订阅下一场风暴", result[1])
        self.assertNotIn("@", result[1])

    async def test_storm_notifies_each_subscriber_once(self):
        class FakeAt:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakePlain:
            def __init__(self, text):
                self.text = text

        class FakeChain:
            def __init__(self, components=None):
                self.components = list(components or [])

            def at(self, name, qq):
                self.components.append(FakeAt(name=name, qq=qq))
                return self

            def message(self, text):
                self.components.append(FakePlain(text))
                return self

        class RecordingContext(Context):
            def __init__(self):
                self.sent = []

            async def send_message(self, target, chain):
                self.sent.append((target, chain))
                return True

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        now = datetime.now(timezone.utc)
        context = RecordingContext()
        plugin = StalzonePlugin(
            context,
            {"region": "eu", "render_mode": "text"},
        )
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        group_key = plugin._subscriber_key(self.GROUP_TARGET, "456")
        private_key = plugin._subscriber_key(self.PRIVATE_TARGET, "789")
        plugin._auto_state = {
            "subscribers": {
                group_key: {
                    "session": self.GROUP_TARGET,
                    "user_id": "456",
                    "name": "Tester",
                    "private": False,
                    "created_at": (now - timedelta(hours=1)).isoformat(),
                },
                private_key: {
                    "session": self.PRIVATE_TARGET,
                    "user_id": "789",
                    "name": "Private",
                    "private": True,
                    "created_at": (now - timedelta(hours=1)).isoformat(),
                },
            }
        }
        with patch.object(main_module, "MessageChain", FakeChain):
            sent = await plugin._notify_emission_subscribers(
                {"currentStart": now.isoformat()}, now
            )
        self.assertEqual(sent, 2)
        self.assertEqual(len(context.sent), 2)
        group_target, group_chain = context.sent[0]
        self.assertEqual(group_target, self.GROUP_TARGET)
        self.assertIsInstance(group_chain.components[0], FakeAt)
        self.assertIn("下一场风暴需重新订阅", group_chain.components[1].text)
        private_target, private_chain = context.sent[1]
        self.assertEqual(private_target, self.PRIVATE_TARGET)
        self.assertIsInstance(private_chain.components[0], FakePlain)
        self.assertNotIn("@", private_chain.components[0].text)
        self.assertEqual(plugin._emission_subscribers(), {})

    async def test_multiple_group_subscribers_share_one_message(self):
        class FakeAt:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakePlain:
            def __init__(self, text):
                self.text = text

        class FakeChain:
            def __init__(self, components=None):
                self.components = list(components or [])

            def at(self, name, qq):
                self.components.append(FakeAt(name=name, qq=qq))
                return self

            def message(self, text):
                self.components.append(FakePlain(text))
                return self

        class RecordingContext(Context):
            def __init__(self):
                self.sent = []

            async def send_message(self, target, chain):
                self.sent.append((target, chain))
                return True

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        now = datetime.now(timezone.utc)
        context = RecordingContext()
        plugin = StalzonePlugin(
            context,
            {"region": "eu", "render_mode": "text"},
        )
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        subscribers = {}
        for user_id, name in (("456", "Tester-A"), ("789", "Tester-B")):
            subscribers[plugin._subscriber_key(self.GROUP_TARGET, user_id)] = {
                "session": self.GROUP_TARGET,
                "user_id": user_id,
                "name": name,
                "private": False,
                "created_at": (now - timedelta(hours=1)).isoformat(),
            }
        plugin._auto_state = {"subscribers": subscribers}
        with patch.object(main_module, "MessageChain", FakeChain):
            sent = await plugin._notify_emission_subscribers(
                {"currentStart": now.isoformat()}, now
            )
        self.assertEqual(sent, 2)
        self.assertEqual(len(context.sent), 1)
        target, chain = context.sent[0]
        self.assertEqual(target, self.GROUP_TARGET)
        mentions = [
            component.kwargs["qq"]
            for component in chain.components
            if isinstance(component, FakeAt)
        ]
        self.assertEqual(mentions, ["456", "789"])
        self.assertEqual(len(chain.components), 3)
        self.assertIn("下一场风暴需重新订阅", chain.components[2].text)
        self.assertEqual(plugin._emission_subscribers(), {})

    async def test_storm_subscription_waits_for_next_storm(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        now = datetime.now(timezone.utc)
        plugin = self.make_plugin()
        plugin._auto_state_path = Path(temp.name) / "emission_auto_state.json"
        key = plugin._subscriber_key(self.PRIVATE_TARGET, "789")
        plugin._auto_state = {
            "subscribers": {
                key: {
                    "session": self.PRIVATE_TARGET,
                    "user_id": "789",
                    "name": "Private",
                    "private": True,
                    "created_at": now.isoformat(),
                }
            }
        }
        sent = await plugin._notify_emission_subscribers(
            {"currentStart": (now - timedelta(minutes=5)).isoformat()}, now
        )
        self.assertEqual(sent, 0)
        self.assertEqual(len(plugin._emission_subscribers()), 1)

    async def test_subscription_polls_without_group_whitelist(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = []
        now = datetime.now(timezone.utc)
        client = self.Client(
            {
                "currentStart": (now - timedelta(minutes=3)).isoformat(),
                "previousEnd": (now - timedelta(hours=3)).isoformat(),
            }
        )
        plugin._make_client = lambda: client  # type: ignore[assignment]
        key = plugin._subscriber_key(self.PRIVATE_TARGET, "789")
        plugin._auto_state = {
            "last_previous_end": (now - timedelta(hours=3)).isoformat(),
            "subscribers": {
                key: {
                    "session": self.PRIVATE_TARGET,
                    "user_id": "789",
                    "name": "Private",
                    "private": True,
                    "created_at": (now - timedelta(hours=1)).isoformat(),
                }
            },
        }
        notified = []

        async def fake_notify(payload, start=None):
            notified.append((payload, start))
            return 1

        plugin._notify_emission_subscribers = fake_notify  # type: ignore[assignment]
        await plugin._emission_auto_tick(force=True)
        self.assertEqual(client.calls, 1)
        self.assertEqual(len(notified), 1)
        self.assertEqual(plugin._auto_diag()["auto_status"], "仅订阅提醒")
        self.assertNotEqual(plugin._auto_diag()["auto_window"], "不轮询")

    async def test_active_end_anchors_window_if_api_lags(self):
        from formatters import parse_auction_time

        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [self.GROUP_TARGET]
        now = datetime.now(timezone.utc)
        old_end = (now - timedelta(hours=4, minutes=40)).isoformat()
        client = self.Client({"previousEnd": old_end})
        plugin._make_client = lambda: client  # type: ignore[assignment]
        plugin._auto_state = {
            "active": True,
            "last_previous_end": old_end,
            "last_notified_start": (now - timedelta(minutes=8)).isoformat(),
        }
        await plugin._emission_auto_tick()
        self.assertFalse(plugin._auto_state["active"])
        anchored = parse_auction_time(plugin._auto_state["last_previous_end"])
        self.assertIsNotNone(anchored)
        self.assertLess(abs((anchored - now).total_seconds()), 10)

    async def test_terminate_cancels_reminder_and_closes_http(self):
        class FakeHTTP:
            closed = False

            async def aclose(self):
                self.closed = True

        plugin = self.make_plugin()
        http = FakeHTTP()
        plugin._http_client = http  # type: ignore[assignment]
        plugin._auto_task = __import__("asyncio").create_task(
            __import__("asyncio").sleep(60)
        )
        task = plugin._auto_task
        await plugin.terminate()
        self.assertTrue(task.cancelled())
        self.assertTrue(http.closed)

    async def test_alert_send_uses_image_and_cleans_temp_file(self):
        class RecordingContext(Context):
            def __init__(self):
                self.sent = []

            async def send_message(self, target, chain):
                self.sent.append((target, chain))

        class FakeChain:
            def __init__(self, components=None):
                self.components = list(components or [])
                self.image_path = None

            def file_image(self, path):
                self.image_path = path
                return self

        context = RecordingContext()
        plugin = StalzonePlugin(
            context,
            {"region": "eu", "emission_notify_target": self.GROUP_TARGET},
        )
        payload = {
            "currentStart": datetime.now(timezone.utc).isoformat(),
        }
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "alert.png"
            image.write_bytes(b"not-a-real-png")
            renders = []

            def fake_render(view, font_path=None):
                renders.append(1)
                return image

            with patch.object(main_module, "MessageChain", FakeChain), patch.object(
                main_module,
                "render_emission_alert_card",
                fake_render,
            ):
                sent, failed = await plugin._send_emission_alert(
                    payload, "eu", [self.GROUP_TARGET, self.OTHER_GROUP_TARGET]
                )
            self.assertEqual(sent, [self.GROUP_TARGET, self.OTHER_GROUP_TARGET])
            self.assertEqual(failed, [])
            self.assertEqual(len(renders), 1)
            self.assertFalse(image.exists())
            expected_path = str(image)
        self.assertEqual(len(context.sent), 2)
        self.assertEqual(context.sent[0][1].image_path, expected_path)
        self.assertEqual(context.sent[1][1].image_path, expected_path)

    def test_private_chat_is_not_remembered(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin._auto_state = {}
        plugin._remember_notify_target(
            self.TargetEvent("/sz 风暴", self.PRIVATE_TARGET)
        )
        self.assertNotIn("target", plugin._auto_state)
        self.assertEqual(plugin._notify_targets(), [])

    def test_official_group_keys_are_parsed(self):
        plugin = self.make_plugin()
        self.assertEqual(
            plugin._group_key(self.OFFICIAL_TARGET), "GROUP-abc123"
        )
        self.assertEqual(
            plugin._group_key(self.OFFICIAL_WEBHOOK_TARGET), "GROUP-xyz789"
        )
        self.assertEqual(
            plugin._group_key("aiocqhttp:GroupMessage:123456"), "123456"
        )
        self.assertEqual(plugin._group_key("GROUP-abc123"), "GROUP-abc123")

    def test_official_targets_are_not_auto_alert_targets(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = [self.OFFICIAL_TARGET]
        plugin._auto_state = {}
        self.assertFalse(plugin._auto_target_allowed(self.OFFICIAL_TARGET))
        self.assertEqual(plugin._notify_targets(), [])
        plugin._remember_notify_target(
            self.TargetEvent("/sz 风暴", self.OFFICIAL_TARGET)
        )
        self.assertNotIn("target", plugin._auto_state)
        self.assertNotIn("platform", plugin._auto_state)

    def test_mixed_whitelist_keeps_onebot_targets_only(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [
            self.OFFICIAL_TARGET,
            "123456",
        ]
        self.assertEqual(
            plugin._notify_targets(), ["aiocqhttp:GroupMessage:123456"]
        )

    async def test_official_only_whitelist_skips_api_polling(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = [self.OFFICIAL_TARGET]
        client = self.Client({})
        plugin._make_client = lambda: client  # type: ignore[assignment]
        await plugin._emission_auto_tick(force=True)
        self.assertEqual(client.calls, 0)

    async def test_official_platform_command_path(self):
        plugin = self.make_plugin()
        event = self.TargetEvent("/sz help", self.OFFICIAL_TARGET)
        results = []
        async for item in plugin.sz(event):
            results.append(item)
        self.assertTrue(results)
        self.assertNotIn("target", plugin._auto_state)

    def test_custom_onebot_platform_prefix_from_state(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = ["123456", "654321"]
        plugin._auto_state = {"platform": "qq"}
        self.assertEqual(
            plugin._notify_targets(),
            ["qq:GroupMessage:123456", "qq:GroupMessage:654321"],
        )
        self.assertTrue(plugin._auto_target_allowed(self.CUSTOM_ONEBOT_TARGET))

    def test_onebot_unique_session_normalizes_to_group(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = ["333444"]
        plugin._auto_state = {"platform": "aiocqhttp"}
        self.assertEqual(plugin._group_key(self.UNIQUE_ONEBOT_TARGET), "333444")
        self.assertTrue(
            plugin._auto_target_allowed(self.UNIQUE_ONEBOT_TARGET)
        )
        self.assertEqual(
            plugin._notify_targets(), ["aiocqhttp:GroupMessage:333444"]
        )
        plugin.config["emission_group_whitelist"] = [self.UNIQUE_ONEBOT_TARGET]
        self.assertEqual(
            plugin._notify_targets(), ["aiocqhttp:GroupMessage:333444"]
        )

    def test_non_qq_platform_is_not_auto_alert_target(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = ["123456"]
        plugin._auto_state = {"platform": "telegram"}
        self.assertEqual(plugin._notify_targets(), [])
        self.assertFalse(
            plugin._auto_target_allowed("telegram:GroupMessage:123456")
        )

    def test_custom_onebot_full_umo_whitelist(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = [
            self.CUSTOM_ONEBOT_TARGET
        ]
        self.assertEqual(
            plugin._notify_targets(), [self.CUSTOM_ONEBOT_TARGET]
        )

    def test_whitelist_broadcasts_every_allowed_group(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [
            "111111",
            "aiocqhttp:GroupMessage:222222",
            "333333",
            "222222",
        ]
        plugin.config["emission_group_blacklist"] = ["333333"]
        self.assertEqual(
            plugin._notify_targets(),
            [
                "aiocqhttp:GroupMessage:111111",
                "aiocqhttp:GroupMessage:222222",
            ],
        )

    def test_empty_whitelist_sends_nothing(self):
        plugin = self.make_plugin()
        plugin._auto_state = {"target": "aiocqhttp:GroupMessage:999999"}
        self.assertEqual(plugin._notify_targets(), [])
        plugin.config["emission_group_whitelist"] = ["999999"]
        self.assertEqual(
            plugin._notify_targets(), ["aiocqhttp:GroupMessage:999999"]
        )

    def test_remember_ignores_groups_outside_whitelist(self):
        plugin = self.make_plugin()
        plugin.config["emission_notify_target"] = ""
        plugin.config["emission_group_whitelist"] = ["123456"]
        plugin._auto_state = {}
        plugin._remember_notify_target(
            self.TargetEvent("/sz 风暴", "aiocqhttp:GroupMessage:999999")
        )
        self.assertNotIn("target", plugin._auto_state)
        plugin._remember_notify_target(
            self.TargetEvent("/sz 风暴", self.GROUP_TARGET)
        )
        self.assertEqual(plugin._auto_state["target"], self.GROUP_TARGET)
        self.assertEqual(plugin._notify_targets(), [self.GROUP_TARGET])

    async def test_force_probe_updates_window_after_restart(self):
        plugin = self.make_plugin()
        plugin.config["emission_group_whitelist"] = [self.GROUP_TARGET]
        now = datetime.now(timezone.utc)
        previous_end = now - timedelta(hours=5)
        client = self.Client({"previousEnd": previous_end.isoformat()})
        plugin._make_client = lambda: client  # type: ignore[assignment]
        plugin._auto_state = {}
        await plugin._emission_auto_tick(force=True)
        self.assertEqual(client.calls, 1)
        self.assertFalse(plugin._auto_state["active"])
        self.assertEqual(
            plugin._auto_state["last_previous_end"], previous_end.isoformat()
        )

    async def test_target_and_active_state_survive_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            old = os.environ.get("ASTRBOT_DATA_DIR")
            os.environ["ASTRBOT_DATA_DIR"] = temp
            try:
                first = StalzonePlugin(Context(), {"region": "eu"})
                first._remember_notify_target(
                    self.TargetEvent("/sz 风暴", self.GROUP_TARGET)
                )
                start = datetime.now(timezone.utc).isoformat()
                first._auto_state.update(
                    {"active": True, "last_notified_start": start}
                )
                first._save_auto_state()
                second = StalzonePlugin(Context(), {"region": "eu"})
                self.assertEqual(second._auto_state["target"], self.GROUP_TARGET)
                self.assertEqual(second._notify_targets(), [])
                self.assertTrue(second._auto_state["active"])
                self.assertEqual(second._auto_state["last_notified_start"], start)
                client = self.Client(
                    {
                        "currentStart": start,
                        "previousEnd": (
                            datetime.now(timezone.utc) - timedelta(hours=3)
                        ).isoformat(),
                    }
                )
                second._make_client = lambda: client  # type: ignore[assignment]
                second.config["emission_group_whitelist"] = [self.GROUP_TARGET]
                sent = []

                async def fake_send(payload, region, targets):
                    sent.append((payload, region, list(targets)))
                    return list(targets), []

                second._send_emission_alert = fake_send  # type: ignore[assignment]
                await second._emission_auto_tick(force=True)
                self.assertEqual(len(sent), 0)
                self.assertEqual(client.calls, 1)
            finally:
                if old is None:
                    os.environ.pop("ASTRBOT_DATA_DIR", None)
                else:
                    os.environ["ASTRBOT_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
