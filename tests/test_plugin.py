"""Unit tests for the HTTP client and formatters (no AstrBot required)."""

from __future__ import annotations

import sys
import tempfile
import types
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import Mock, patch
from pathlib import Path

import httpx

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

# api_client imports the AstrBot logger; provide a minimal stub when tests run
# outside an AstrBot installation.
if "astrbot" not in sys.modules:
    _astrbot = types.ModuleType("astrbot")
    _astrbot_api = types.ModuleType("astrbot.api")
    _astrbot_api.logger = types.SimpleNamespace(
        debug=lambda *args, **kwargs: None,
        info=lambda *args, **kwargs: None,
        warning=lambda *args, **kwargs: None,
        error=lambda *args, **kwargs: None,
        exception=lambda *args, **kwargs: None,
    )
    _astrbot.api = _astrbot_api
    sys.modules["astrbot"] = _astrbot
    sys.modules["astrbot.api"] = _astrbot_api

from api_client import (  # noqa: E402
    ApiHealth,
    AuthenticationError,
    BadRequestError,
    DEMO_BASE_URL,
    MissingCredentialsError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    ResponseError,
    ServerError,
    StalzoneAPIClient,
    normalize_base_url,
)
from balance_history import BalanceHistory  # noqa: E402
from command_parser import parse_command  # noqa: E402
from season_pass import (  # noqa: E402
    calculate,
    daily_task_xp,
    next_week_reset,
    parse_arguments,
    weekly_reward,
)
from formatters import (  # noqa: E402
    build_season_pass_view,
    ARTEFACT_STAT_CN,
    ITEM_STAT_CN,
    QUALITY_COLORS,
    _display_price,
    auction_day_cutoff,
    build_appraisal_view,
    build_auction_view,
    build_clan_candidate_view,
    build_emission_alert_view,
    build_emission_view,
    build_empty_auction_view,
    build_item_candidate_view,
    calculate_hq_pvp_score,
    parse_appraisal_query,
    parse_auction_query,
    format_auction,
    format_appraisal_text,
    format_auction_text,
    format_balance_history,
    format_clan,
    format_clan_candidates,
    format_clans_list,
    format_diag,
    format_elapsed_hms,
    format_emission,
    format_help,
    format_item,
    format_item_candidates,
    format_operations,
    format_profile,
    build_profile_view,
    build_roadmap_view,
    format_regions,
    format_roadmap_text,
    format_season_pass,
)
from image_renderer import (  # noqa: E402
    STAT_GREEN,
    _apply_regular_weight,
    _candidate_fonts,
    _load_font,
    _is_cjk_font_name,
    font_scale,
    set_font_scale,
    set_font_weight,
    render_appraisal_card,
    STAT_RED,
    WIDTH,
    card_background_stamp,
    find_cjk_font,
    set_card_background,
    _artifact_label_color,
    _auction_name_column_width,
    _fit_auction_name,
    _fit_background,
    _stat_direction,
    background_crops,
    faction_icon_path,
    item_color,
    rank_color,
    set_background_crops,
    render_auction_card,
    render_candidate_card,
    render_emission_alert_card,
    render_emission_card,
    render_profile_card,
    render_roadmap_card,
    render_text_card,
)
from item_index import ItemIndex, category_label, display_name  # noqa: E402
from pda_format import parse_pda_segments, strip_pda_formatting  # noqa: E402


def json_response(payload: dict, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=payload)


class APIClientTests(unittest.IsolatedAsyncioTestCase):
    def test_temporary_api_messages_are_actionable(self):
        self.assertNotIn("不可用", ServerError.user_message)
        self.assertIn("稍后重试", ServerError.user_message)
        self.assertIn("稍后重试", RateLimitError.user_message)
        self.assertIn("稍后重试", NetworkError.user_message)

    async def test_health_opens_circuit_after_repeated_5xx(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return json_response({"title": "down"}, status=503)

        health = ApiHealth()
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="https://example.test",
        ) as raw:
            api = StalzoneAPIClient(
                "id",
                "secret",
                "eu",
                client=raw,
                max_retries=0,
                retry_base_delay=0,
                health=health,
            )
            for _ in range(3):
                with self.assertRaises(ServerError):
                    await api.get_regions()
            with self.assertRaises(ServerError):
                await api.get_regions()
        self.assertEqual(calls, 3)
        snapshot = health.snapshot()
        self.assertEqual(snapshot["total"], 3)
        self.assertEqual(snapshot["failures"], 3)
        self.assertGreater(snapshot["circuit_seconds"], 0)

    async def test_health_circuits_are_per_endpoint_and_back_off(self):
        with patch("api_client.time.monotonic", return_value=100.0):
            health = ApiHealth()
            for _ in range(3):
                health.record_failure(
                    "/eu/emission", 503, 10, "down", trip=True
                )
            self.assertAlmostEqual(
                health.circuits["eu/emission"]["open_until"], 130.0
            )
            with self.assertRaises(ServerError):
                health.before_request("/eu/emission")
            # A different endpoint is not blocked by the emission circuit.
            health.before_request("/regions")
        with patch("api_client.time.monotonic", return_value=131.0):
            for _ in range(3):
                health.record_failure(
                    "/eu/emission", 503, 10, "down", trip=True
                )
            self.assertAlmostEqual(
                health.circuits["eu/emission"]["open_until"], 191.0
            )
        with patch("api_client.time.monotonic", return_value=192.0):
            health.record_success("/eu/emission", 200, 20)
            self.assertNotIn("eu/emission", health.circuits)
            self.assertEqual(health.snapshot()["circuit_seconds"], 0)

    async def test_connect_timeout_and_retry_after_cap(self):
        api = StalzoneAPIClient(
            "id",
            "secret",
            retry_base_delay=0.5,
            max_retries=0,
        )
        try:
            self.assertEqual(api._client.timeout.connect, 3.5)
            self.assertEqual(api._client.timeout.read, 10.0)
            response = httpx.Response(
                429, headers={"Retry-After": "120"}
            )
            delays: list[float] = []

            async def fake_sleep(delay: float) -> None:
                delays.append(delay)

            with patch("api_client.asyncio.sleep", fake_sleep):
                await api._retry_delay(0, response)
            self.assertEqual(len(delays), 1)
            self.assertGreaterEqual(delays[0], 30.0)
            self.assertLessEqual(delays[0], 30.2)
        finally:
            await api.aclose()

    async def test_custom_timeout_scales_connect_cap(self):
        api = StalzoneAPIClient("id", "secret", timeout=30.0)
        try:
            self.assertEqual(api._client.timeout.read, 30.0)
            self.assertAlmostEqual(api._client.timeout.connect, 10.5)
        finally:
            await api.aclose()

    async def test_timeout_retries_once_with_longer_timeout(self):
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            if len(seen) == 1:
                raise httpx.ReadTimeout("slow", request=request)
            return httpx.Response(200, json=[])

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient(
                "cid",
                "secret",
                region="eu",
                client=http,
                timeout=10.0,
                max_retries=2,
                retry_base_delay=0,
            )
            payload = await api.get_regions()
        self.assertEqual(payload, [])
        self.assertEqual(len(seen), 2)
        first = seen[0].extensions["timeout"]
        second = seen[1].extensions["timeout"]
        self.assertEqual(first["read"], 10.0)
        self.assertAlmostEqual(first["connect"], 3.5)
        self.assertEqual(second["read"], 25.0)
        self.assertAlmostEqual(second["connect"], 8.75)

    async def test_timeout_stops_after_extended_retry(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            raise httpx.ReadTimeout("slow", request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient(
                "cid",
                "secret",
                region="eu",
                client=http,
                timeout=10.0,
                max_retries=2,
                retry_base_delay=0,
            )
            with self.assertRaises(NetworkError):
                await api.get_emission()
        self.assertEqual(calls, 2)

    async def test_success_and_auth_headers(self):
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            path = request.url.path
            if path.endswith("/lots"):
                return json_response({"total": 1, "lots": [{"itemId": "y1q9"}]})
            if path.endswith("/history"):
                return json_response({"total": 1, "prices": [{"price": 1000}]})
            if path.endswith("/emission"):
                return json_response({"currentStart": "2026-10-22T05:00:00Z"})
            if "/profile" in path:
                return json_response({"username": "Test-1"})
            return json_response({}, 500)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            await api.get_auction_lots("y1q9")
            await api.get_auction_history("y1q9")
            await api.get_emission()
            await api.get_profile("Test 1")

        self.assertEqual(seen[0].headers["Client-Id"], "cid")
        self.assertEqual(seen[0].headers["Client-Secret"], "secret")
        self.assertEqual(seen[0].url.path, "/eu/auction/y1q9/lots")
        self.assertEqual(seen[0].url.params["additional"], "true")
        self.assertEqual(seen[0].url.params["sort"], "current_price")
        self.assertEqual(seen[1].url.params["offset"], "0")
        self.assertEqual(seen[2].url.path, "/eu/emission")
        self.assertEqual(seen[3].url.path, "/eu/character/by-name/Test 1/profile")

    async def test_history_offset_is_forwarded(self):
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return json_response({"total": 0, "prices": []})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            await api.get_auction_history("y1q9", limit=50, offset=200)

        self.assertEqual(seen[0].url.params["limit"], "50")
        self.assertEqual(seen[0].url.params["offset"], "200")

    async def test_missing_credentials(self):
        with self.assertRaises(MissingCredentialsError):
            StalzoneAPIClient("", "", region="eu")

    async def test_404_maps_to_not_found(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: json_response({"title": "Not Found", "status": 404}, 404)
            ),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            with self.assertRaises(NotFoundError):
                await api.get_profile("missing")

    async def test_401_maps_to_auth_error(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: json_response({"title": "Unauthorized", "status": 401}, 401)
            ),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            with self.assertRaises(AuthenticationError):
                await api.get_emission()

    async def test_400_maps_to_bad_request(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: json_response({"title": "Bad Request", "status": 400}, 400)
            ),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            with self.assertRaises(BadRequestError):
                await api.get_auction_lots("bad-id")

    async def test_429_maps_to_rate_limit(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: json_response({"title": "Too Many Requests", "status": 429}, 429)
            ),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient(
                "cid", "secret", region="eu", client=http, max_retries=0
            )
            with self.assertRaises(RateLimitError):
                await api.get_emission()

    async def test_retry_429_then_success(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                return json_response({"title": "Too Many Requests"}, 429)
            return json_response({"previousStart": "2026-10-22T03:00:00Z"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient(
                "cid",
                "secret",
                region="eu",
                client=http,
                retry_base_delay=0.0,
            )
            payload = await api.get_emission()
        self.assertEqual(calls, 2)
        self.assertIn("previousStart", payload)

    async def test_timeout_maps_to_network_error(self):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient(
                "cid", "secret", region="eu", client=http, max_retries=0
            )
            with self.assertRaises(NetworkError):
                await api.get_emission()

    async def test_non_json_response(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, text="oops")),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            with self.assertRaises(ResponseError):
                await api.get_emission()

    async def test_empty_item_id_rejected(self):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: json_response({})),
            base_url="https://api.test",
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            with self.assertRaises(BadRequestError):
                await api.get_auction_lots("   ")

    def test_base_url_aliases(self):
        self.assertEqual(normalize_base_url("demo"), DEMO_BASE_URL)
        self.assertEqual(normalize_base_url("production"), "https://eapi.stalzone.com")
        self.assertEqual(normalize_base_url("https://example.test/"), "https://example.test")


class FormatterTests(unittest.TestCase):
    NOW = __import__("datetime").datetime(
        2026, 10, 22, 6, 0, tzinfo=__import__("datetime").timezone.utc
    )

    def test_missing_price_uses_dash(self):
        self.assertEqual(_display_price(None), "—")
        self.assertEqual(_display_price(0), "—")
        self.assertEqual(_display_price(-10), "—")
        self.assertEqual(_display_price(1200), "1,200")

    def test_auction_sorts_lots_by_effective_price(self):
        lots = {
            "total": 2,
            "lots": [
                {"amount": 1, "startPrice": 500, "buyoutPrice": 800, "endTime": "2026-10-22T15:00:00Z", "additional": {"ptn": 1}},
                {"amount": 2, "startPrice": 100, "buyoutPrice": 10000, "endTime": "2026-10-22T14:00:00Z", "additional": {"ptn": 15}},
            ],
        }
        history = {
            "total": 2,
            "prices": [
                {"amount": 1, "price": 1000, "time": "2026-10-22T05:00:00Z"},
                {"amount": 2, "price": 2400, "time": "2026-10-22T05:30:00Z"},
            ],
        }
        text = format_auction("y1q9", lots, history, "eu", now=self.NOW)
        self.assertIn("y1q9", text)
        self.assertIn("在售", text)
        self.assertIn("最近成交", text)
        self.assertIn("按买断价", text)
        self.assertLess(
            text.index("1. y1q9＋15  100"),
            text.index("2. y1q9＋1  500"),
        )
        self.assertLess(text.index("2,400 ×2"), text.index("  1,000"))

    def test_auction_quality_groups_and_levels(self):
        lots = {
            "total": 3,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 5, "ptn": 15},
                },
                {
                    "amount": 1,
                    "startPrice": 1200,
                    "buyoutPrice": 1200,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 5, "ptn": 0},
                },
                {
                    "amount": 1,
                    "startPrice": 500,
                    "buyoutPrice": 500,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 3, "ptn": 1},
                },
            ],
        }
        history = {
            "total": 2,
            "prices": [
                {"amount": 1, "price": 900, "time": "2026-10-22T05:00:00Z", "additional": {"qlt": 5, "ptn": 15}},
                {"amount": 1, "price": 400, "time": "2026-10-22T04:00:00Z", "additional": {"qlt": 3, "ptn": 1}},
            ],
        }
        text = format_auction("wg53", lots, history, "eu", item_label="原子 / Atom", now=self.NOW)
        self.assertIn("【传奇】", text)
        self.assertIn("【稀有】", text)
        self.assertIn("原子＋15", text)
        self.assertIn("原子＋1", text)
        self.assertNotIn("原子＋0", text)
        self.assertIn("可按品质筛选", text)
        view = build_auction_view(
            "wg53", lots, history, "eu", item_label="原子 / Atom", now=self.NOW
        )
        self.assertEqual(
            [group["quality"] for group in view["recent_groups"]], [5, 3]
        )

    def test_artifact_missing_quality_defaults_to_white(self):
        lots = {
            "total": 1,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000,
                    "buyoutPrice": 2000,
                    "endTime": "2026-10-22T15:00:00Z",
                    "additional": {},
                }
            ],
        }
        history = {
            "total": 1,
            "prices": [
                {
                    "amount": 1,
                    "price": 1500,
                    "time": "2026-10-22T05:00:00Z",
                    "additional": {},
                }
            ],
        }
        view = build_auction_view(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
        )
        self.assertEqual(view["active"][0]["quality"], 0)
        self.assertEqual(view["active"][0]["color"], QUALITY_COLORS[0])
        self.assertEqual(view["recent_groups"][0]["label"], "常见（白）")
        filtered = build_auction_view(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
            quality_filter=0,
        )
        self.assertEqual(len(filtered["active"]), 1)

    def test_common_quality_uses_title_white_not_fallback_grey(self):
        lots = {
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 0},
                }
            ]
        }
        view = build_auction_view(
            "wg53", lots, {}, "eu", item_label="原子 / Atom", now=self.NOW
        )
        self.assertEqual(QUALITY_COLORS[0], "#E7EDF5")
        rows = [
            row for row in view["active"] if not row.get("quality_header")
        ]
        self.assertEqual(rows[0]["quality"], 0)
        self.assertEqual(rows[0]["color"], "#E7EDF5")

    def test_item_rank_color(self):
        from formatters import item_rank_color

        self.assertEqual(item_rank_color("DEFAULT"), "#E7EDF5")
        self.assertEqual(item_rank_color("RANK_NEWBIE"), "#53C353")
        self.assertEqual(item_rank_color("RANK_STALKER"), "#4EA8FF")
        self.assertEqual(item_rank_color("RANK_VETERAN"), "#FF6FB5")
        self.assertEqual(item_rank_color("RANK_MASTER"), "#FF5C5C")
        self.assertEqual(item_rank_color("RANK_LEGEND"), "#FFD166")

    def test_non_artifact_history_flat_ten(self):
        lots = {
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 100,
                    "buyoutPrice": 200,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 0},
                },
                {
                    "amount": 1,
                    "startPrice": 300,
                    "buyoutPrice": 300,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 0},
                },
            ]
        }
        history = {
            "prices": [
                {
                    "amount": 1,
                    "price": 1000 + index,
                    "time": f"2026-10-22T{index:02d}:00:00Z",
                    "additional": {"qlt": 0},
                }
                for index in range(10)
            ]
        }
        view = build_auction_view(
            "7l9d3",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="高级账户 180天",
            non_artifact=True,
            item_color="#E7EDF5",
        )
        self.assertEqual(view["recent_total_limit"], 10)
        self.assertEqual(len(view["recent_groups"]), 1)
        self.assertEqual(view["recent_groups"][0]["label"], "")
        self.assertEqual(view["recent_groups"][0]["quality"], None)
        self.assertEqual(len(view["recent_groups"][0]["rows"]), 10)
        self.assertEqual(view["recent_groups"][0]["rows"][0]["color"], "#E7EDF5")
        marked = [
            row for row in view["recent_groups"][0]["rows"] if row.get("lowest")
        ]
        self.assertEqual(len(marked), 1)
        self.assertEqual(marked[0]["price"], "1,000")
        self.assertEqual(view["active"][0]["color"], "#E7EDF5")
        self.assertEqual(view["active"][0]["buyout"], "300")
        self.assertEqual(view["active"][0]["start"], "300")
        text = format_auction_text(view)
        self.assertIn("最近成交（最多 10 条，按时间倒序）", text)
        self.assertIn("高级账户 180天", text)
        self.assertIn("名称  起拍  买断  剩余时间", text)
        self.assertNotIn("名称  起拍  买断  单价", text)

    def test_non_artifact_quality_colors_keep_quantity_logic(self):
        lots = {
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 5},
                },
                {
                    "amount": 1,
                    "startPrice": 900,
                    "buyoutPrice": 900,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 2},
                },
                {
                    "amount": 5,
                    "startPrice": 5000,
                    "buyoutPrice": 5000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 4},
                },
            ]
        }
        history = {
            "prices": [
                {
                    "amount": 1,
                    "price": 1400,
                    "time": "2026-10-22T06:00:00Z",
                    "additional": {"qlt": 5},
                },
                {
                    "amount": 1,
                    "price": 800,
                    "time": "2026-10-22T05:00:00Z",
                    "additional": {"qlt": 3},
                },
            ]
        }
        view = build_auction_view(
            "9yow",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="模块核心",
            non_artifact=True,
            item_color="#E7EDF5",
        )
        self.assertTrue(view["quantity_mode"])
        self.assertEqual(view["quantity_quality_count"], 3)
        headers = [
            row["name"]
            for row in view["active"]
            if row.get("quality_header")
        ]
        self.assertEqual(
            headers,
            ["传奇｜1 种数量", "独特｜1 种数量", "特殊｜1 种数量"],
        )
        by_key = {
            (row["amount"], row["quality"]): row
            for row in view["active"]
            if not row.get("quality_header")
        }
        # Same amount, different qualities remain separate rows; each keeps
        # its own quality color and the existing lowest-offer-per-group rule.
        self.assertEqual(by_key[(1, 5)]["name"], "模块核心")
        self.assertEqual(by_key[(1, 5)]["color"], QUALITY_COLORS[5])
        self.assertEqual(by_key[(1, 2)]["name"], "模块核心")
        self.assertEqual(by_key[(1, 2)]["color"], QUALITY_COLORS[2])
        self.assertEqual(by_key[(5, 4)]["name"], "模块核心×5")
        self.assertEqual(by_key[(5, 4)]["color"], QUALITY_COLORS[4])
        ordered_qualities = [
            row["quality"]
            for row in view["active"]
            if not row.get("quality_header")
        ]
        self.assertEqual(ordered_qualities, [5, 4, 2])
        recent_labels = [group["label"] for group in view["recent_groups"]]
        self.assertEqual(recent_labels, ["传奇（金）", "稀有（粉）"])
        self.assertEqual(
            view["recent_groups"][0]["rows"][0]["color"], QUALITY_COLORS[5]
        )
        self.assertEqual(
            view["recent_groups"][1]["rows"][0]["color"], QUALITY_COLORS[3]
        )
        self.assertFalse(
            any(
                row.get("lowest")
                for group in view["recent_groups"]
                for row in group["rows"]
            )
        )
        text = format_auction_text(view)
        self.assertIn("按数量与品质汇总", text)
        self.assertIn("【传奇｜1 种数量】", text)
        self.assertIn("【独特｜1 种数量】", text)
        self.assertIn("【传奇】", text)
        self.assertIn("【稀有】", text)
        self.assertNotIn("模块核心（稀有）", text)

        ranked = build_auction_view(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
            non_artifact=True,
            item_color="#FFD166",
        )
        self.assertEqual(ranked["active"][0]["color"], "#FFD166")

    def test_non_artifact_stacked_unit_price(self):
        lots = {
            "lots": [
                {
                    "amount": 10,
                    "startPrice": 5000,
                    "buyoutPrice": 6000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 5,
                    "startPrice": 3000,
                    "buyoutPrice": 4000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 20,
                    "startPrice": 9000,
                    "buyoutPrice": 10000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
            ]
        }
        history = {
            "prices": [
                {"amount": 10, "price": 5500, "time": "2026-10-22T03:00:00Z"},
                {"amount": 5, "price": 4000, "time": "2026-10-22T04:00:00Z"},
                {"amount": 2, "price": 2400, "time": "2026-10-22T05:00:00Z"},
            ]
        }
        view = build_auction_view(
            "cig",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="香烟",
            non_artifact=True,
            item_color="#E7EDF5",
        )
        active = view["active"]
        self.assertTrue(view["quantity_mode"])
        self.assertEqual(len(active), 6)
        self.assertEqual(
            [row["offer_label"] for row in active],
            ["竞拍", "竞拍", "买断", "竞拍", "买断", "买断"],
        )
        self.assertEqual(
            [row["unit_price"] for row in active],
            ["450", "500", "500", "600", "600", "800"],
        )
        self.assertEqual(active[0]["name"], "香烟×20")
        self.assertNotIn("lowest", active[0])
        rows = view["recent_groups"][0]["rows"]
        self.assertEqual([row["unit_price"] for row in rows], ["1,200", "800", "550"])
        self.assertTrue(rows[-1]["lowest"])
        self.assertEqual(rows[-1]["name"], "香烟×10")
        text = format_auction_text(view)
        self.assertIn("香烟×20", text)
        self.assertIn("[最低单价]", text)

    def test_auction_quality_filter(self):
        lots = {
            "total": 1,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 5, "ptn": 15},
                }
            ],
        }
        text = format_auction(
            "wg53", lots, {}, "eu", item_label="原子 / Atom", quality_filter=5, now=self.NOW
        )
        self.assertIn("仅看品质：传奇", text)
        self.assertIn("原子＋15", text)
        self.assertNotIn("可按品质筛选", text)

    def test_parse_quality_query(self):
        from formatters import parse_quality_query

        self.assertEqual(parse_quality_query("原子 粉"), ("原子", 3))
        self.assertEqual(parse_quality_query("原子 稀有"), ("原子", 3))
        self.assertEqual(parse_quality_query("原子 legendary"), ("原子", 5))
        self.assertEqual(parse_quality_query("原子"), ("原子", None))

    def test_parse_auction_query_date_and_count(self):
        from datetime import date, datetime, timezone

        now = datetime(2026, 10, 22, 6, 0, tzinfo=timezone.utc)
        self.assertEqual(
            parse_auction_query("原子 粉 6.11 20", now=now),
            ("原子", 3, date(2026, 6, 11), 20, None),
        )
        self.assertEqual(
            parse_auction_query("原子 6/11", now=now),
            ("原子", None, date(2026, 6, 11), None, None),
        )
        self.assertEqual(
            parse_auction_query("原子 粉 25.6.11", now=now),
            ("原子", 3, date(2025, 6, 11), None, None),
        )
        self.assertEqual(
            parse_auction_query("寒冰 / Chilly 粉 2025/6/11 7", now=now),
            ("寒冰 / Chilly", 3, date(2025, 6, 11), 7, None),
        )
        self.assertEqual(
            parse_auction_query("原子 粉", now=now),
            ("原子", 3, None, None, None),
        )
        with self.assertRaises(ValueError):
            parse_auction_query("原子 6.11 20", now=now)
        with self.assertRaises(ValueError):
            parse_auction_query("原子 粉 6.11 201", now=now)

    def test_parse_module_auction_query(self):
        from datetime import date, datetime, timezone

        now = datetime(2026, 10, 22, 6, 0, tzinfo=timezone.utc)
        self.assertEqual(
            parse_auction_query("武器模块 粉", now=now),
            ("武器模块", 3, None, None, None),
        )
        self.assertEqual(
            parse_auction_query("武器模块 抑制器", now=now),
            ("武器模块", None, None, None, "抑制器"),
        )
        self.assertEqual(
            parse_auction_query("武器模块 粉 抑制器", now=now),
            ("武器模块", 3, None, None, "抑制器"),
        )
        self.assertEqual(
            parse_auction_query("武器模块 抑制器 粉", now=now),
            ("武器模块", 3, None, None, "抑制器"),
        )
        self.assertEqual(
            parse_auction_query("weapon module 粉 猎人", now=now),
            ("武器模块", 3, None, None, "猎人"),
        )
        self.assertEqual(
            parse_auction_query("武器模块 粉 抑制器 6.11 20", now=now),
            ("武器模块", 3, date(2026, 6, 11), 20, "抑制器"),
        )

    def test_weapon_module_payload_name_is_translated(self):
        from formatters import _module_display_name

        entry = {"additional": {"name": "Instant Receding Hunter"}}
        self.assertEqual(
            _module_display_name(entry, "武器模块"), "瞬间 后退 猎人"
        )

    def test_weapon_module_affix_colors_follow_each_component(self):
        view = build_auction_view(
            "1pyq",
            {
                "lots": [
                    {
                        "amount": 1,
                        "startPrice": 100,
                        "buyoutPrice": 1000,
                        "endTime": "2026-10-29T06:00:00Z",
                        "additional": {
                            "qlt": 3,
                            "attributes": [
                                {
                                    "definitionId": "recoil_pre",
                                    "quality": 2,
                                },
                                {
                                    "definitionId": "recoil_suf",
                                    "quality": 0,
                                },
                                {
                                    "definitionId": "sadist",
                                    "quality": 1,
                                },
                            ],
                        },
                    }
                ]
            },
            {},
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
        )
        row = view["active"][0]
        self.assertEqual(row["name"], "垂直 后退 猎人")
        self.assertEqual(
            [part["color"] for part in row["name_parts"]],
            [
                QUALITY_COLORS[2],
                QUALITY_COLORS[0],
                QUALITY_COLORS[1],
            ],
        )
        self.assertEqual(row["color"], QUALITY_COLORS[3])

    def test_weapon_module_affix_names_and_filters(self):
        def lot(buyout, quality, attrs):
            return {
                "amount": 1,
                "startPrice": 100,
                "buyoutPrice": buyout,
                "endTime": "2026-10-22T16:00:00Z",
                "additional": {
                    "qlt": quality,
                    "attributes": [{"definitionId": key} for key in attrs],
                },
            }

        lots = {
            "lots": [
                lot(1000, 5, ["recoil_suf", "marksman", "recoil_pre"]),
                lot(900, 2, ["hip_spread_pre", "aim_switch_time_suf", "shoot_factor_decrement_aff"]),
                lot(800, 2, ["shoot_factor_decrement_pre", "aim_switch_time_suf", "shoot_factor_decrement_aff"]),
            ]
        }
        history = {
            "prices": [
                {
                    "amount": 1,
                    "price": 1100,
                    "time": "2026-10-22T06:00:00Z",
                    "additional": {
                        "qlt": 5,
                        "attributes": [
                            {"definitionId": "recoil_suf"},
                            {"definitionId": "recoil_pre"},
                            {"definitionId": "sadist"},
                        ],
                    },
                },
                {
                    "amount": 1,
                    "price": 950,
                    "time": "2026-10-22T05:00:00Z",
                    "additional": {
                        "qlt": 2,
                        "attributes": [
                            {"definitionId": "hip_spread_pre"},
                            {"definitionId": "aim_switch_time_suf"},
                            {"definitionId": "shoot_factor_decrement_aff"},
                        ],
                    },
                },
            ]
        }
        view = build_auction_view(
            "1pyq",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
        )
        self.assertFalse(view["quantity_mode"])
        self.assertEqual(
            [row["name"] for row in view["active"]],
            ["垂直 后退 狙击手", "稳定 颤抖 抑制器", "稳固 颤抖 抑制器"],
        )
        self.assertEqual(view["active"][0]["color"], QUALITY_COLORS[5])
        self.assertEqual(view["active"][1]["color"], QUALITY_COLORS[2])
        self.assertEqual(
            view["recent_groups"][0]["rows"][0]["name"], "垂直 后退 猎人"
        )
        self.assertFalse(
            any(
                row.get("lowest")
                for group in view["recent_groups"]
                for row in group["rows"]
            )
        )

        quality_only = build_auction_view(
            "1pyq",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
            quality_filter=2,
        )
        self.assertEqual(len(quality_only["active"]), 2)
        affix_only = build_auction_view(
            "1pyq",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
            affix_filter="抑制",
        )
        self.assertEqual(len(affix_only["active"]), 2)
        combined = build_auction_view(
            "1pyq",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
            quality_filter=2,
            affix_filter="抑制器",
        )
        self.assertEqual(len(combined["active"]), 2)
        none_match = build_auction_view(
            "1pyq",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="武器模块 / Weapon Module",
            non_artifact=True,
            item_color="#E7EDF5",
            module_mode=True,
            quality_filter=2,
            affix_filter="猎人",
        )
        self.assertIsNone(none_match)

    def test_module_core_recent_three_per_quality(self):
        from datetime import datetime, timedelta, timezone

        base = datetime(2026, 10, 22, 0, 0, tzinfo=timezone.utc)
        prices = []
        for index in range(5):
            prices.append(
                {
                    "amount": 1,
                    "price": 1000 + index,
                    "time": (base + timedelta(hours=index)).isoformat().replace(
                        "+00:00", "Z"
                    ),
                    "additional": {"qlt": 5},
                }
            )
            prices.append(
                {
                    "amount": 1,
                    "price": 500 + index,
                    "time": (base + timedelta(hours=index + 10)).isoformat().replace(
                        "+00:00", "Z"
                    ),
                    "additional": {"qlt": 2},
                }
            )
        view = build_auction_view(
            "9yow",
            {"lots": []},
            {"prices": prices},
            "eu",
            now=self.NOW,
            item_label="模块核心",
            non_artifact=True,
            item_color="#E7EDF5",
            per_quality_recent=True,
        )
        self.assertTrue(view["recent_per_quality"])
        self.assertIsNone(view["recent_total_limit"])
        self.assertEqual(view["recent_limit"], 3)
        self.assertEqual(
            [len(group["rows"]) for group in view["recent_groups"]], [3, 3]
        )
        self.assertEqual(
            [group["label"] for group in view["recent_groups"]],
            ["传奇（金）", "特殊（蓝）"],
        )
        text = format_auction_text(view)
        self.assertIn("每品质最多 3 条", text)

        normal = build_auction_view(
            "9yow",
            {"lots": []},
            {"prices": prices},
            "eu",
            now=self.NOW,
            item_label="模块核心",
            non_artifact=True,
            item_color="#E7EDF5",
        )
        self.assertFalse(normal["recent_per_quality"])
        self.assertEqual(normal["recent_total_limit"], 10)
        self.assertEqual(
            sum(len(group["rows"]) for group in normal["recent_groups"]), 10
        )

    def test_auction_date_filters_history_and_limits(self):
        from datetime import date, datetime, timedelta, timezone

        base = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
        history = {
            "prices": [
                {
                    "amount": 1,
                    "price": 1000 + index,
                    "time": (base + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
                    "additional": {"qlt": 3},
                }
                for index in range(25)
            ]
        }
        history["prices"].append(
            {
                "amount": 1,
                "price": 9999,
                "time": "2026-06-11T16:00:00Z",  # 6/12 00:00 UTC+8
                "additional": {"qlt": 3},
            }
        )
        history["prices"].extend(
            {
                "amount": 1,
                "price": 800 + index,
                "time": (base + timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
                "additional": {"qlt": 0},
            }
            for index in range(8)
        )
        lots = {
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 500,
                    "buyoutPrice": 600,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {"qlt": 3},
                }
            ]
        }
        cutoff = auction_day_cutoff(date(2026, 6, 11))

        view = build_auction_view(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
            quality_filter=3,
            before=cutoff,
            history_limit=20,
        )
        self.assertTrue(view["history_only"])
        self.assertEqual(view["active"], [])
        self.assertEqual(view["before"], "2026/6/11")
        self.assertEqual(len(view["recent_groups"]), 1)
        self.assertEqual(len(view["recent_groups"][0]["rows"]), 20)
        self.assertNotIn(
            "2026/6/12",
            [row["time"] for row in view["recent_groups"][0]["rows"]],
        )

        all_qualities = build_auction_view(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
            before=cutoff,
        )
        self.assertEqual(
            [len(group["rows"]) for group in all_qualities["recent_groups"]],
            [5, 5],
        )

        text = format_auction(
            "wg53",
            lots,
            history,
            "eu",
            now=self.NOW,
            item_label="原子 / Atom",
            quality_filter=3,
            before=cutoff,
            history_limit=20,
        )
        self.assertIn("历史成交", text)
        self.assertIn("截至 2026/6/11", text)
        self.assertIn("最多 20 条", text)
        self.assertNotIn("在售", text)
        self.assertNotIn("最近成交", text)

    def test_auction_caps_high_volume_rows(self):
        lots = {
            "total": 40,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 4},
                }
                for i in range(40)
            ],
        }
        history = {
            "total": 1,
            "prices": [
                {
                    "amount": 1,
                    "price": 2000,
                    "time": "2026-10-24T05:00:00Z",
                    "additional": {"qlt": 4},
                }
            ],
        }
        view = build_auction_view(
            "wg53",
            lots,
            history,
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
            non_artifact=True,
        )
        self.assertIsNotNone(view)
        self.assertEqual(view["active_total"], 40)
        self.assertTrue(view["active_truncated"])
        self.assertEqual(len(view["active"]), 31)
        self.assertTrue(view["active"][15].get("ellipsis"))
        self.assertTrue(any(row.get("lowest") for row in view["active"]))
        text = format_auction_text(view)
        self.assertIn("共 40 条，显示前 15 条和后 15 条", text)
        self.assertIn("中间省略 10 条", text)

    def test_full_display_renders_every_fetched_lot(self):
        lots = {
            "total": 40,
            "lots": [
                {
                    "amount": i % 5 + 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                }
                for i in range(40)
            ],
        }
        view = build_auction_view(
            "cig",
            lots,
            {},
            "ru",
            now=self.NOW,
            item_label="香烟",
            non_artifact=True,
            item_color="#E7EDF5",
            full_display=True,
        )
        self.assertIsNotNone(view)
        self.assertTrue(view["full_display"])
        self.assertTrue(view["full_show_unit"])
        self.assertFalse(view["quantity_mode"])
        self.assertFalse(view["active_truncated"])
        self.assertEqual(len(view["active"]), 40)
        self.assertFalse(any(row.get("ellipsis") for row in view["active"]))
        text = format_auction_text(view)
        self.assertIn("全部显示", text)
        self.assertIn("单价", text)

        artifacts = build_auction_view(
            "wg53",
            {
                "lots": [
                    {
                        "amount": 1,
                        "startPrice": 1000 + i,
                        "buyoutPrice": 2000 + i,
                        "endTime": "2026-10-25T06:00:00Z",
                        "additional": {"qlt": 3, "ptn": i % 10},
                    }
                    for i in range(40)
                ]
            },
            {},
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
            full_display=True,
        )
        self.assertIsNotNone(artifacts)
        self.assertFalse(artifacts["active_grouped"])
        self.assertEqual(len(artifacts["active"]), 40)
        self.assertFalse(any(row.get("quality_header") for row in artifacts["active"]))

    def test_artifact_cap_keeps_cheapest_row_per_level(self):
        lots = {
            "total": 40,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 3, "ptn": i % 10},
                }
                for i in range(40)
            ],
        }
        view = build_auction_view(
            "wg53",
            lots,
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
        )
        self.assertIsNotNone(view)
        self.assertEqual(view["active_total"], 40)
        self.assertTrue(view["active_grouped"])
        rows = [
            row for row in view["active"] if not row.get("quality_header")
        ]
        self.assertEqual(len(rows), 10)
        self.assertEqual(
            [row["level"] for row in rows], list(range(9, -1, -1))
        )
        self.assertEqual({row["level_count"] for row in rows}, {4})
        text = format_auction_text(view)
        self.assertIn("按品质分组显示每级最低买断/竞拍", text)
        self.assertIn("其他品质按 +等级优先最低买断，无买断竞拍更低时并列", text)

    def test_artifact_group_prefers_buyout_over_auction_only(self):
        lots = {
            "total": 41,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 3, "ptn": i % 10},
                }
                for i in range(40)
            ]
            + [
                {
                    "amount": 1,
                    "startPrice": 1,
                    "buyoutPrice": None,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 3, "ptn": 0},
                }
            ],
        }
        view = build_auction_view(
            "wg53",
            lots,
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
        )
        self.assertIsNotNone(view)
        rows = [
            row
            for row in view["active"]
            if not row.get("quality_header") and row["level"] == 0
        ]
        self.assertEqual(len(rows), 2)
        buyout_row = next(row for row in rows if row["buyout_value"] > 0)
        auction_row = next(row for row in rows if row["buyout_value"] == 0)
        self.assertEqual(buyout_row["buyout_value"], 2000)
        self.assertEqual(buyout_row["start_value"], 1000)
        self.assertEqual(auction_row["start_value"], 1)
        self.assertEqual(auction_row["buyout"], "—")

    def test_quantity_group_keeps_buyout_row_for_auction_only_lot(self):
        lots = {
            "total": 4,
            "lots": [
                {
                    "amount": 5,
                    "startPrice": 500,
                    "buyoutPrice": None,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 5,
                    "startPrice": 900,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 10,
                    "startPrice": 1800,
                    "buyoutPrice": 2100,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 10,
                    "startPrice": 1900,
                    "buyoutPrice": 2000,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
            ],
        }
        view = build_auction_view(
            "cig",
            lots,
            {"total": 0, "prices": []},
            "eu",
            now=self.NOW,
            item_label="香烟",
            non_artifact=True,
        )
        self.assertIsNotNone(view)
        amount_five = [
            row for row in view["active"] if int(row.get("amount") or 0) == 5
        ]
        self.assertEqual(len(amount_five), 2)
        self.assertEqual(
            sorted(int(row["buyout_value"]) for row in amount_five), [0, 1000]
        )

    def test_artifact_gold_does_not_trigger_limit(self):
        lots = []
        for i in range(30):
            lots.append(
                {
                    "amount": 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 3, "ptn": i % 10},
                }
            )
        for i in range(6):
            lots.append(
                {
                    "amount": 1,
                    "startPrice": 50000 + i,
                    "buyoutPrice": 60000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 5, "ptn": i},
                }
            )
        view = build_auction_view(
            "wg53",
            {"total": 36, "lots": lots},
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
        )
        self.assertIsNotNone(view)
        self.assertFalse(view["active_truncated"])
        self.assertFalse(view["active_grouped"])
        self.assertEqual(len(view["active"]), 36)
        self.assertFalse(any(row.get("quality_header") for row in view["active"]))

    def test_red_gold_artifacts_all_shown_when_grouped(self):
        lots = []
        for i in range(31):
            lots.append(
                {
                    "amount": 1,
                    "startPrice": 1000 + i,
                    "buyoutPrice": 2000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 3, "ptn": i % 8},
                }
            )
        for i in range(3):
            lots.append(
                {
                    "amount": 1,
                    "startPrice": 50000 + i,
                    "buyoutPrice": 60000 + i,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {"qlt": 5, "ptn": 0},
                }
            )
        view = build_auction_view(
            "wg53",
            {"total": 34, "lots": lots},
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="原子 / Atom",
        )
        self.assertIsNotNone(view)
        self.assertTrue(view["active_grouped"])
        gold_rows = [
            row
            for row in view["active"]
            if row.get("quality") == 5 and not row.get("quality_header")
        ]
        self.assertEqual(len(gold_rows), 3)
        headers = [
            row["name"] for row in view["active"] if row.get("quality_header")
        ]
        self.assertTrue(any("全部显示" in name for name in headers))

    def test_stackable_auction_uses_cheapest_row_per_amount(self):
        lots = []
        for amount in (1, 2, 5, 10, 100):
            for offset in (0, 10, 20):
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
            "y1q9",
            {"total": len(lots), "lots": lots},
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="弹药 / Ammo",
            non_artifact=True,
        )
        self.assertIsNotNone(view)
        self.assertTrue(view["quantity_mode"])
        self.assertEqual(view["quantity_count"], 5)
        self.assertEqual(view["active_total"], 15)
        self.assertEqual(len(view["active"]), 10)
        self.assertEqual(
            [row["offer_kind"] for row in view["active"]],
            ["auction"] * 5 + ["buyout"] * 5,
        )
        self.assertEqual(
            [row["amount"] for row in view["active"]],
            [1, 2, 5, 10, 100, 1, 2, 5, 10, 100],
        )
        self.assertTrue(
            all(
                row["offer_unit_value"]
                == min(
                    (
                        item.get("buyoutPrice")
                        if row["offer_kind"] == "buyout"
                        else item.get("startPrice")
                    )
                    / max(1, item["amount"])
                    for item in lots
                    if item["amount"] == row["amount"]
                )
                for row in view["active"]
            )
        )
        text = format_auction_text(view)
        self.assertIn("按数量汇总", text)
        self.assertIn("5 种数量 / 15 条在售", text)
        self.assertIn("竞拍 · 1,000", text)
        self.assertNotIn("[买断]", text)

    def test_stackable_auction_omits_auction_when_not_cheaper(self):
        lots = {
            "total": 2,
            "lots": [
                {
                    "amount": 2,
                    "startPrice": 5000,
                    "buyoutPrice": 1000,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 5,
                    "startPrice": 1000,
                    "buyoutPrice": 5000,
                    "endTime": "2026-10-25T06:00:00Z",
                    "additional": {},
                },
            ],
        }
        view = build_auction_view(
            "y1q9",
            lots,
            {"total": 0, "prices": []},
            "ru",
            now=self.NOW,
            item_label="弹药 / Ammo",
            non_artifact=True,
        )
        self.assertIsNotNone(view)
        amount_two = [
            row for row in view["active"] if row["amount"] == 2
        ]
        self.assertEqual(len(amount_two), 1)
        self.assertEqual(amount_two[0]["offer_kind"], "buyout")
        amount_five = [
            row for row in view["active"] if row["amount"] == 5
        ]
        self.assertEqual(
            [row["offer_kind"] for row in amount_five],
            ["auction", "buyout"],
        )

    def test_auction_empty(self):
        text = format_auction("nope", {}, {}, "ru", now=self.NOW)
        self.assertIn("未找到相关数据", text)

    def test_emission_active_and_previous(self):
        text = format_emission(
            {
                "currentStart": "2026-10-22T05:00:00Z",
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "eu",
            now=self.NOW,
        )
        self.assertIn("进行中", text)
        self.assertIn("上次爆发", text)
        self.assertNotIn("下一次爆发：", text)

    def test_emission_inactive(self):
        text = format_emission(
            {"previousStart": "2026-10-22T03:00:00Z", "previousEnd": "2026-10-22T03:30:00Z"},
            "ru",
            now=self.NOW,
        )
        self.assertIn("无辐射爆发", text)
        self.assertIn("距离上次风暴", text)
        self.assertIn("2小时30分00秒", text)

    def test_format_diag(self):
        text = format_diag(
            {
                "version": "9.9.9",
                "system": "Linux",
                "python": "3.12.0",
                "region": "EU",
                "api_base": "https://eapi.stalzone.com",
                "env": "生产环境",
                "render_mode": "auto",
                "font": "自动查找",
                "credentials": "已配置",
                "items": 2615,
                "details": 1338,
                "balance_patches": 168,
                "pending": 2,
                "http": "已建立",
                "cache_entries": 3,
                "cache_hits": 8,
                "cache_misses": 2,
                "api_requests": 10,
                "api_successes": 8,
                "api_failures": 2,
                "api_last_status": 503,
                "api_last_latency": 1200,
                "api_avg_latency": 640,
                "api_last_path": "/eu/emission",
                "api_last_error": "HTTP 503: down",
                "api_circuit_seconds": 12,
                "auto_status": "已启用",
                "auto_window": "2–4 小时窗口内",
                "auto_whitelist": 2,
                "auto_targets": 2,
                "auto_last_check": "10-24 12:00",
                "auto_last_send": "成功 2 / 失败 0 · 10-24 12:00",
                "auto_last_error": "—",
            }
        )
        self.assertIn("STALZONE · 运行诊断", text)
        self.assertIn("插件 9.9.9", text)
        self.assertIn("物品索引：2,615 件", text)
        self.assertIn("缓存命中率：80%", text)
        self.assertIn("请求 / 失败：10 / 2", text)
        self.assertIn("自动提醒", text)

    def test_emission_view_active_and_idle(self):
        self.assertEqual(format_elapsed_hms(3661), "1小时01分01秒")
        idle = build_emission_view(
            {
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "ru",
            now=self.NOW,
        )
        self.assertEqual(idle["headline"], "距离上次风暴")
        self.assertEqual(idle["elapsed_text"], "2小时30分00秒")
        self.assertEqual(idle["state_label"], "无辐射爆发")
        self.assertEqual(idle["region"], "RU")
        self.assertIn("11:30", idle["reference_line"])

        active = build_emission_view(
            {
                "currentStart": "2026-10-22T05:00:00Z",
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "eu",
            now=self.NOW,
        )
        self.assertEqual(active["headline"], "本次风暴已持续")
        self.assertEqual(active["elapsed_text"], "1小时00分00秒")
        self.assertEqual(active["state_label"], "风暴进行中")
        self.assertEqual(active["state_key"], "active")

    def test_emission_alert_view(self):
        view = build_emission_alert_view(
            {
                "currentStart": "2026-10-22T05:00:00Z",
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "eu",
            now=__import__("datetime").datetime(
                2026, 10, 22, 5, 17, tzinfo=__import__("datetime").timezone.utc
            ),
        )
        self.assertEqual(view["headline"], "风暴已开始")
        self.assertEqual(view["region"], "EU")
        self.assertEqual(view["start_clock"], "13:00")
        self.assertEqual(view["start_date"], "2026-10-22")
        self.assertEqual(view["elapsed_text"], "17分00秒")
        self.assertEqual(view["start_time"], "2026-10-22 13:00:00 UTC+8")
        self.assertIn("风暴结束后 30 分钟内将伴随神器爆发", view["text"])
        self.assertIn("Tip：神器会在大世界的各处异常点中生成", view["text"])
        self.assertIn("更多功能：sz help 获取菜单", view["text"])
        self.assertIn("辐射风暴已开始", view["text"])
        self.assertIn("请尽快上线", view["text"])
        self.assertNotIn("检测时间", view["text"])
        self.assertEqual(build_emission_alert_view({}, "eu"), {})

    def test_emission_alert_uses_actual_start(self):
        view = build_emission_alert_view(
            {"currentStart": "2026-10-22T05:00:00Z"},
            "eu",
            now=__import__("datetime").datetime(
                2026, 10, 22, 5, 1, tzinfo=__import__("datetime").timezone.utc
            ),
        )
        self.assertEqual(view["start_clock"], "13:00")
        self.assertEqual(view["elapsed_text"], "1分00秒")
        self.assertIn("实际开始：2026-10-22 13:00:00 UTC+8", view["text"])

    def test_profile_fields(self):
        payload = {
            "username": "Test-1",
            "uuid": "abc",
            "status": "offline",
            "alliance": "duty",
            "lastLogin": "2026-10-21T12:00:00Z",
            "displayedAchievements": ["playtime"],
            "clan": {
                "info": {"name": "Clan #1", "tag": "TAG", "level": 2},
                "member": {"name": "Test-1", "rank": "LEADER"},
            },
            "stats": [
                {"id": "level", "type": "INTEGER", "value": {"value": 42}},
                {"id": "playtime", "type": "DURATION", "value": {"seconds": 3600}},
            ],
        }
        text = format_profile(payload, "eu", now=self.NOW)
        self.assertIn("Test-1", text)
        self.assertIn("纪律", text)
        self.assertIn("Clan #1 [TAG]", text)
        self.assertIn("LEADER", text)
        self.assertIn("等级：42", text)

    def test_hq_pvp_score_formula(self):
        stats = [
            {"id": "kil", "type": "INTEGER", "value": 12682},
            {"id": "ast", "type": "INTEGER", "value": 6008},
            {"id": "bul-dea", "type": "INTEGER", "value": 10313},
            {"id": "exp-dea", "type": "INTEGER", "value": 1040},
            {"id": "ble-to-dea", "type": "INTEGER", "value": 77},
            {"id": "col-dea", "type": "INTEGER", "value": 92},
        ]
        hq = calculate_hq_pvp_score(stats)
        self.assertIsNotNone(hq)
        self.assertEqual(hq["deaths"], 11522)
        self.assertEqual(hq["kills"], 12682)
        self.assertEqual(hq["assists"], 6008)
        self.assertEqual(hq["score"], 4125)

    def test_profile_long_name_renders_without_overflow(self):
        payload = {
            "username": "Extremely_Long_Player_Name_That_Must_Not_Overflow",
            "status": "online",
            "alliance": "duty",
            "lastLogin": "2026-10-22T05:59:00Z",
            "stats": [],
        }
        view = build_profile_view(payload, "eu", now=self.NOW)
        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        path = render_profile_card(view)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    def test_hq_current_formula_and_fight_stats(self):
        stats = [
            {"id": "kil", "value": 42083},
            {"id": "kills-bf", "value": 11053},
            {"id": "ast", "value": 16434},
            {"id": "dea", "value": 60286},
            {"id": "bul-dea", "value": 30000},
            {"id": "col-dea", "value": 20000},
            {"id": "exp-dea", "value": 5000},
            {"id": "ble-to-dea", "value": 878},
            {"id": "deaths-bf", "value": 19695},
            {"id": "ano-dea", "value": 627},
            {"id": "won-fights-personal", "value": 1347},
            {"id": "won-fights-equal", "value": 149},
            {"id": "fights-part", "value": 2516},
            {"id": "won-bf", "value": 533},
            {"id": "lost-bf", "value": 634},
            {"id": "part-bf", "value": 1167},
        ]
        hq = calculate_hq_pvp_score(stats)
        self.assertIsNotNone(hq)
        self.assertEqual(hq["kills"], 31030)
        self.assertEqual(hq["deaths"], 36183)
        self.assertEqual(hq["score"], 3286)
        self.assertEqual(hq["wins"], 1496)
        self.assertEqual(hq["losses"], 1020)
        self.assertEqual(hq["win_rate"], 1496 * 100 / 2516)
        self.assertEqual(hq["kd"], 31030 / 36183)
        self.assertEqual(hq["kd_total"], 42083 / 60286)

    def test_profile_hq_section(self):
        payload = {
            "username": "Sakura_Akira",
            "status": "online",
            "alliance": "duty",
            "stats": [
                {"id": "kil", "type": "INTEGER", "value": 12682},
                {"id": "ast", "type": "INTEGER", "value": 6008},
                {"id": "bul-dea", "type": "INTEGER", "value": 10313},
                {"id": "exp-dea", "type": "INTEGER", "value": 1040},
                {"id": "ble-to-dea", "type": "INTEGER", "value": 77},
            ],
        }
        text = format_profile(
            payload,
            "eu",
            hq_url="https://stalzonehq.com/characters/EU/SAKURA_AKIRA",
            lunar_url=None,
        )
        self.assertIn("开放世界 PvP", text)
        self.assertIn("PvP Score：4,158", text)
        self.assertIn("大世界 PvP 死亡（估算）：11,430", text)
        self.assertIn("StalzoneHQ", text)

    def test_profile_lunar_section(self):
        payload = {
            "username": "Sakura_Akira",
            "status": "online",
            "alliance": "freedom",
            "lastLogin": "2026-10-22T05:00:00Z",
            "stats": [],
        }
        lunar = {
            "player": {
                "kd": 2.84,
                "kda": 4.09,
                "total_score": 43164,
                "matches_count": 5,
                "total_kills": 128,
                "total_deaths": 45,
                "total_assists": 56,
                "clan_name": "Grand Fleet",
                "clan_tag": "SURF",
            },
            "matches": [
                {"date": "2026-04-24 00:00:00", "opponent": "Foo", "result": "win", "kills": 30, "deaths": 13, "score": 8774}
            ],
        }
        text = format_profile(payload, "eu", lunar=lunar, lunar_url="https://lunar-zone.com/players/eu/Sakura_Akira")
        self.assertIn("自由", text)
        self.assertIn("K/D：2.84", text)
        self.assertIn("战斗分：43,164", text)
        self.assertIn("Lunar 第三方", text)

    def test_time_is_utc_plus_8(self):
        text = format_emission(
            {"previousStart": "2026-10-22T03:00:00Z", "previousEnd": "2026-10-22T03:30:00Z"},
            "eu",
            now=__import__("datetime").datetime(2026, 10, 22, 6, 0, tzinfo=__import__("datetime").timezone.utc),
        )
        self.assertIn("14:00:00 UTC+8", text)
        self.assertIn("11:30 UTC+8", text)

    def test_profile_missing_stats_does_not_crash(self):
        payload = {"username": "Solo", "status": "online"}
        view = build_profile_view(payload, "ru", now=self.NOW)
        text = format_profile(payload, "ru", now=self.NOW, view=view)
        self.assertIn("Solo", text)
        self.assertIn("API 未返回", text)
        self.assertNotIn("无 / API 未返回", text)
        self.assertEqual(view["clan_label"], "—")
        self.assertEqual(view["clan_rank"], "—")
        self.assertFalse(view["has_clan"])

    def test_help(self):
        text = format_help("eu")
        self.assertIn("/sz auction", text)
        self.assertIn("EU", text)


class AppraisalFormatterTests(unittest.TestCase):
    NOW = datetime(2026, 11, 11, 6, 0, tzinfo=timezone.utc)

    ITEM = {
        "id": "wg53",
        "zh": "原子",
        "en": "Atom",
        "cat": "artefact/electrophysical",
        "color": "RANK_MASTER",
        "icon": "https://cdn.example/wg53.png",
    }

    def _payloads(self):
        lots = {
            "total": 3,
            "lots": [
                {"amount": 1, "currentPrice": 7800, "buyoutPrice": 7800, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "currentPrice": 6500, "buyoutPrice": 6500, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
                {"amount": 1, "currentPrice": 9000, "buyoutPrice": 0, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 5, "ptn": 15}},
            ],
        }
        history = {
            "total": 6,
            "prices": [
                {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "price": 8200, "time": "2026-11-09T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "price": 12000, "time": "2026-11-08T00:00:00Z", "additional": {"qlt": 5, "ptn": 15}},
                {"amount": 1, "price": 4000, "time": "2026-11-07T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
                {"amount": 1, "price": 7500, "time": "2026-11-06T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "price": 8000, "time": "2026-11-05T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            ],
        }
        return history, lots

    def test_parse_appraisal_query(self):
        cases = {
            "原子": ("原子", None, None),
            "原子 +15": ("原子", None, 15),
            "原子 15": ("原子", None, 15),
            "原子 金 +15": ("原子", 5, 15),
            "原子 +15 金": ("原子", 5, 15),
            "原子 金+15": ("原子", 5, 15),
            "原子 金＋15": ("原子", 5, 15),
            "原子+15 金": ("原子", 5, 15),
            "原子＋15 金": ("原子", 5, 15),
            "寒冰 红": ("寒冰", 4, None),
            "AK-308": ("AK-308", None, None),
        }
        for raw, expected in cases.items():
            self.assertEqual(parse_appraisal_query(raw), expected, raw)

    def test_build_appraisal_view_stats_and_levels(self):
        history, lots = self._payloads()
        view = build_appraisal_view(
            self.ITEM, history, lots, "eu", now=self.NOW
        )
        stats = view["stats"]
        self.assertEqual(stats["count"], 6)
        self.assertEqual(stats["min"], 4000)
        self.assertEqual(stats["max"], 12000)
        self.assertEqual(stats["median"], 7500)
        self.assertEqual(stats["p25"], 7000)
        self.assertEqual(view["active"]["lowest_buyout"], 6500)
        self.assertEqual(view["active"]["count"], 3)
        self.assertEqual(view["verdict"]["label"], "全等级概览")
        self.assertIsNone(view["delta_pct"])
        self.assertIn("指定 +等级", view["verdict"]["hint"])
        self.assertNotIn("高于中位价", view["verdict"]["label"])
        levels = {row["level"]: row for row in view["levels"]}
        self.assertEqual(levels[15]["stats"]["median"], 8000)
        self.assertEqual(levels[10]["stats"]["median"], 4000)
        self.assertIn("全等级参考中位", format_appraisal_text(view))
        level_view = build_appraisal_view(
            self.ITEM,
            history,
            lots,
            "eu",
            level_filter=15,
            now=self.NOW,
        )
        self.assertEqual(
            level_view["verdict"]["label"], "当前在售 +15 最低买断接近中位价"
        )
        self.assertIsNotNone(level_view["delta_pct"])

    def test_appraisal_quality_and_level_filter(self):
        history, lots = self._payloads()
        view = build_appraisal_view(
            self.ITEM,
            history,
            lots,
            "eu",
            quality_filter=4,
            level_filter=15,
            now=self.NOW,
        )
        self.assertEqual(view["stats"]["count"], 4)
        self.assertEqual(view["stats"]["median"], 7500)
        self.assertEqual([row["level"] for row in view["levels"]], [15])
        self.assertEqual(view["qualities"], [])

    def test_appraisal_empty_view(self):
        view = build_appraisal_view(
            self.ITEM, {"prices": []}, {"lots": []}, "eu", now=self.NOW
        )
        self.assertTrue(view["empty"])
        self.assertIsNone(view["stats"])
        self.assertIn("暂无成交", format_appraisal_text(view))


class BalanceHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = BalanceHistory(PLUGIN_ROOT / "balance_history.json")

    def test_weapon_history(self):
        result = self.history.search(["AK-308", "АК-308"])
        self.assertTrue(result["patches"])
        self.assertIn("2026-07-22", [patch["date"] for patch in result["patches"]])
        text = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertIn("Damage: 39.8 → 39.1", text)

    def test_latest_october_patch_is_queryable(self):
        result = self.history.search(["FN Scar-H"])
        dates = {patch["date"] for patch in result["patches"]}
        self.assertIn("2026-10-28", dates)
        text = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertIn("45.1 → 44.6", text)

    def test_december_patch_stat_changes_are_queryable(self):
        result = self.history.search(["PKP Pecheneg", "Worn PKP"])
        dates = {patch["date"] for patch in result["patches"]}
        self.assertIn("2026-12-02", dates)
        text = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertIn("45.5 → 45.7", text)
        self.assertIn("40 → 40.2", text)

        smg = self.history.search(["SMG Nut"])
        smg_text = "\n".join(
            change
            for patch in smg["patches"]
            for change in patch["changes"]
        )
        self.assertIn("48.7 → 46.2", smg_text)
        self.assertIn("29 → 27.5", smg_text)

        armor = self.history.search(["Albatross Scout"])
        armor_text = "\n".join(
            change
            for patch in armor["patches"]
            for change in patch["changes"]
        )
        self.assertIn("12%→6%", armor_text)

        snail = self.history.search(["Snail"], artifact=True)
        snail_text = "\n".join(
            change
            for patch in snail["patches"]
            for change in patch["changes"]
        )
        self.assertIn("Recoil: -2.2%", snail_text)

        hunter = self.history.search(["Hunter"])
        hunter_text = "\n".join(
            change
            for patch in hunter["patches"]
            for change in patch["changes"]
        )
        self.assertIn("2.727", hunter_text)

    def test_artifact_history(self):
        result = self.history.search(["Polyhedron"], artifact=True)
        self.assertTrue(result["patches"])
        self.assertIn("2026-01-14", [patch["date"] for patch in result["patches"]])
        text = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertIn("78.5 → 45", text)
        self.assertNotIn("Damage to mutant", text)

    def test_artifact_named_like_stat_uses_exact_headers(self):
        result = self.history.search(
            ["Frost", "冰霜", "Иней", "gyln"], artifact=True
        )
        dates = {patch["date"] for patch in result["patches"]}
        self.assertIn("2025-09-03", dates)
        self.assertNotIn("2026-02-04", dates)  # Frost Troopers mode
        self.assertNotIn("2026-09-30", dates)  # Frost Razor weapon
        changes = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertNotIn("Frost Troopers", changes)
        self.assertNotIn("Frost Razor", changes)
        self.assertNotIn("frost consumables", changes)

    def test_artifact_stat_terms_are_translated(self):
        from formatters import _balance_change_text

        cases = {
            "Psy-emission: 1 → 2": "精神辐射",
            "Reaction to laceration: 2% → Stamina: 9.7%": "耐力",
            "New property added: Temperature: -0,192": "新增属性",
            "Temperature replaced with Laceration protection: 2": "撕裂防护",
            "Added Frost resistance: 75%": "寒冷抗性",
            "Instant healing: 7.2": "即时治疗",
        }
        for source, expected in cases.items():
            self.assertIn(expected, _balance_change_text(source))

    def test_item_without_history(self):
        result = self.history.search(["Hunter’s Suit", "猎人套装"])
        self.assertEqual(result, {"rows": [], "patches": []})

    def test_historical_artifact_patchnotes(self):
        result = self.history.search(
            ["Spiral", "螺旋", "Спираль", "gyq5"], artifact=True
        )
        dates = {patch["date"] for patch in result["patches"]}
        self.assertTrue(
            {
                "2026-06-03",
                "2026-01-14",
                "2025-11-12",
                "2025-09-03",
                "2023-12-20",
                "2023-10-11",
            }.issubset(dates)
        )
        changes = "\n".join(
            change
            for patch in result["patches"]
            for change in patch["changes"]
        )
        self.assertIn("Healing Effectiveness: 7.2% → 6.1%", changes)
        self.assertIn("Stability → -6.80%", changes)
        self.assertIn("Speed 2.8 → 2.5", changes)
        self.assertNotIn("too powerful", changes)

    def test_all_history_patches_are_rendered(self):
        patches = [
            {
                "date": f"2025-01-{day:02d}",
                "title": "Patch Notes",
                "changes": [f"伤害：{day} → {day + 1}"],
            }
            for day in range(1, 13)
        ]
        text = format_balance_history(
            "测试武器", {"rows": [], "patches": patches}
        )
        for day in range(1, 13):
            self.assertIn(f"2025-01-{day:02d}", text)

    def test_no_history_uses_short_card_title(self):
        text = format_balance_history(
            "猎人套装 / Hunter’s Suit", {"rows": [], "patches": []}
        )
        self.assertTrue(text.startswith("━━"))
        self.assertIn("STALZONE · 平衡调整", text)
        self.assertIn("没有找到该物品的平衡调整记录", text)
        self.assertNotIn("没有找到「", text)


class PDAFormattingTests(unittest.TestCase):
    def test_preset_and_reset(self):
        runs = parse_pda_segments("A§0B§6C§RD")
        self.assertEqual(
            runs,
            [
                ("A", "#FFFFFF"),
                ("B", "#000000"),
                ("C", "#FFAA00"),
                ("D", "#FFFFFF"),
            ],
        )

    def test_custom_colour_and_gradient(self):
        runs = parse_pda_segments("§#F3CF6FF§#F4CD66r")
        self.assertEqual(
            runs,
            [("F", "#F3CF6F"), ("r", "#F4CD66")],
        )
        self.assertEqual(strip_pda_formatting("§6橙色§R文字"), "橙色文字")

    def test_profile_card_with_pda_intro(self):
        payload = {
            "username": "Jackal",
            "status": "      §#F3CF6FPSYOPs§R Department\n§6CEO§7 / NA",
            "alliance": "mercenary",
            "stats": [
                {"id": "kil", "type": "INTEGER", "value": 100},
                {"id": "ast", "type": "INTEGER", "value": 20},
                {"id": "bul-dea", "type": "INTEGER", "value": 30},
                {"id": "exp-dea", "type": "INTEGER", "value": 5},
                {"id": "ble-to-dea", "type": "INTEGER", "value": 2},
            ],
        }
        view = build_profile_view(payload, "na")
        text = format_profile(payload, "na", view=view)
        self.assertIn("简介", text)
        self.assertIn("PSYOPs Department", text)
        self.assertNotIn("§", text)
        if find_cjk_font():
            path = render_profile_card(view)
            self.assertIsNotNone(path)
            path.unlink(missing_ok=True)


class SeasonPassTests(unittest.TestCase):
    def test_daily_and_weekly_xp_tables(self):
        self.assertEqual(daily_task_xp(7), 3500)
        self.assertEqual(daily_task_xp(15), 5500)
        self.assertEqual(daily_task_xp(45), 7750)
        self.assertEqual(daily_task_xp(100), 9125)
        self.assertEqual(weekly_reward(14), 0)
        self.assertEqual(weekly_reward(15), 3000)
        self.assertEqual(weekly_reward(45), 8000)
        self.assertEqual(weekly_reward(100), 20000)

    def test_example_calculation(self):
        result = calculate(*parse_arguments("15 15+40 20"))
        self.assertEqual(result.daily_total_xp, 9250)
        self.assertEqual(result.weekly_tasks, 105)
        self.assertEqual(result.weekly_reward_xp, 20000)
        self.assertEqual(result.weekly_xp, 58500)
        self.assertEqual(result.weekly_total_xp, 68500)
        self.assertEqual(result.full_weeks, 2)
        self.assertEqual(result.overloads_used, 40)
        self.assertEqual(result.season_base_xp, 158000)
        self.assertEqual(result.season_total_xp, 168000)
        self.assertEqual(result.final_level_without_overload, 173)
        self.assertEqual(result.final_level_with_overload, 183)

    def test_overload_cap(self):
        result = calculate(*parse_arguments("15 20+20 20"))
        self.assertEqual(result.effective_overloads, 20)
        self.assertEqual(result.overloads_used, 20)
        self.assertEqual(result.daily_base_xp, 5875)
        self.assertEqual(result.daily_overload_xp, 3750)
        self.assertEqual(result.daily_total_xp, 9625)

    def test_overload_total_is_pooled_across_days(self):
        full = calculate(15, 15, 90, 20, 7)
        self.assertEqual(full.active_days, 20)
        self.assertEqual(full.effective_overloads, 90)
        self.assertEqual(full.overloads_used, 90)
        self.assertEqual(full.season_overload_xp, 22_500)
        self.assertEqual(full.daily_overload_xp, 3_750)

        limited = calculate(15, 15, 90, 5, 7)
        self.assertEqual(limited.active_days, 5)
        self.assertEqual(limited.effective_overloads, 75)
        self.assertEqual(limited.overloads_used, 75)
        self.assertEqual(limited.season_overload_xp, 18_750)

        capped = calculate(15, 15, 1000, 20, 7)
        self.assertEqual(capped.effective_overloads, 300)
        self.assertEqual(capped.overloads_used, 300)
        self.assertEqual(capped.season_overload_xp, 75_000)

    def test_overload_total_chip(self):
        view = build_season_pass_view(calculate(15, 15, 90, 20, 7))
        chips = dict(view["input_chips"])
        self.assertEqual(chips["超载"], "总量 90｜赛季可用 90")
        self.assertIn("超载：总量 90 个", "\n".join(view["detail_lines"]))

    def test_no_overload_hides_overload_prediction(self):
        cst = timezone(timedelta(hours=8))
        result = calculate(
            15,
            15,
            0,
            20,
            7,
            now=datetime(2026, 11, 26, 12, 0, tzinfo=cst),
        )
        text = format_season_pass(result)
        self.assertIn("预测等级：", text)
        self.assertIn("今天任务尚未做够", text)
        self.assertIn("今天任务已经做够", text)
        self.assertIn("本周已完成 0–9 个", text)
        self.assertNotIn("使用超载", text)
        self.assertNotIn("不使用超载", text)
        self.assertNotIn("不用超载", text)

    def test_two_days_left_dynamic_ranges(self):
        cst = timezone(timedelta(hours=8))
        result = calculate(
            15,
            40,
            40,
            20,
            7,
            now=datetime(2026, 11, 30, 13, 0, tzinfo=cst),
        )
        view = build_season_pass_view(result)
        block = view["blocks"][0]
        not_done, done = block["today_blocks"]
        self.assertEqual(
            [(row["range"], row["tier"], row["levels"]) for row in not_done["rows"]],
            [
                ("本周已完成 0–14 个", 45, 8),
                ("本周已完成 15–19 个", 45, 5),
                ("本周已完成 20–44 个", 100, 17),
                ("本周已完成 45–99 个", 100, 12),
                ("本周已完成 100 个及以上", 100, 0),
            ],
        )
        self.assertEqual(
            [(row["range"], row["tier"], row["levels"]) for row in done["rows"]],
            [
                ("本周已完成 40–44 个", 45, 5),
                ("本周已完成 45–59 个", 45, 0),
                ("本周已完成 60–99 个", 100, 12),
                ("本周已完成 100 个及以上", 100, 0),
            ],
        )
        text = format_season_pass(result, view=view)
        self.assertIn("今天任务尚未做够（今天还可完成 40 个）", text)
        self.assertIn("今天任务已经做够（今天已完成 40 个及以上）", text)
        self.assertIn("本周已完成 0–14 个：15档(3级) + 45档(5级) → Lv 240", text)
        self.assertIn("本周已完成 15–19 个：15档✓ + 45档(5级) → Lv 237", text)
        self.assertIn("本周已完成 100 个及以上：15档✓ + 45档✓ + 100档✓ → Lv 232", text)

    def test_three_days_left_splits_claimed_tiers(self):
        cst = timezone(timedelta(hours=8))
        result = calculate(
            15,
            40,
            40,
            20,
            7,
            now=datetime(2026, 11, 29, 13, 0, tzinfo=cst),
        )
        view = build_season_pass_view(result)
        block = view["blocks"][0]
        not_done, done = block["today_blocks"]
        self.assertEqual(
            [row["range"] for row in not_done["rows"]],
            [
                "本周已完成 0–14 个",
                "本周已完成 15–44 个",
                "本周已完成 45–99 个",
                "本周已完成 100 个及以上",
            ],
        )
        self.assertEqual(
            [row["range"] for row in done["rows"]],
            [
                "本周已完成 40–44 个",
                "本周已完成 45–99 个",
                "本周已完成 100 个及以上",
            ],
        )

    def test_last_week_day_ranges_for_today_done(self):
        cst = timezone(timedelta(hours=8))
        result = calculate(
            15,
            20,
            40,
            20,
            7,
            now=datetime(2026, 11, 24, 13, 0, tzinfo=cst),
        )
        view = build_season_pass_view(result)
        self.assertEqual(result.current_week_days, 1)
        self.assertEqual(view["days_left"], 1)
        done = view["blocks"][0]["today_blocks"][1]
        self.assertEqual(
            [(row["range"], row["tier"], row["levels"]) for row in done["rows"]],
            [("本周已完成 20 个及以上", 15, 0)],
        )
        text = format_season_pass(result, view=view)
        self.assertIn("本周已完成 20 个及以上：15档✓ → Lv 192", text)

    def test_calendar_aligned_forecast_at_thursday(self):
        cst = timezone(timedelta(hours=8))
        result = calculate(
            15,
            15,
            40,
            20,
            7,
            now=datetime(2026, 11, 26, 12, 0, tzinfo=cst),
        )
        self.assertTrue(result.calendar_aligned)
        self.assertEqual(result.current_week_days, 6)
        self.assertEqual(result.current_week_active_days, 6)
        self.assertEqual(result.full_weeks, 2)
        self.assertEqual(result.remainder_days, 0)
        self.assertEqual(result.active_days, 20)
        self.assertEqual(result.season_base_xp, 150_000)
        self.assertEqual(result.season_total_xp, 160_000)
        self.assertEqual(result.final_level_without_overload, 165)
        self.assertEqual(result.final_level_with_overload, 175)
        self.assertEqual(
            result.next_reset_at,
            datetime(2026, 12, 2, 12, 0, tzinfo=cst),
        )
        text = format_season_pass(result)
        self.assertIn("本周剩余：6 天", text)
        self.assertIn("今天任务尚未做够", text)
        self.assertIn("今天任务已经做够", text)
        self.assertIn("本周已完成 0–9 个：15档(3级) + 45档(5级) → Lv 183", text)
        self.assertIn("本周已完成 10–14 个：15档(3级) + 45档(5级) + 100档(12级) → Lv 195", text)
        self.assertIn("本周已完成 15–24 个：15档✓ + 45档(5级) → Lv 170", text)
        self.assertIn("本周已完成 25–44 个：15档✓ + 45档(5级) + 100档(12级) → Lv 182", text)

    def test_week_reset_boundary(self):
        cst = timezone(timedelta(hours=8))
        before = datetime(2026, 11, 25, 11, 59, tzinfo=cst)
        after = datetime(2026, 11, 25, 12, 0, tzinfo=cst)
        self.assertEqual(
            next_week_reset(before),
            datetime(2026, 11, 25, 12, 0, tzinfo=cst),
        )
        self.assertEqual(
            next_week_reset(after),
            datetime(2026, 12, 2, 12, 0, tzinfo=cst),
        )
        early = calculate(15, 15, 40, 20, 7, now=before)
        fresh = calculate(15, 15, 40, 20, 7, now=after)
        self.assertEqual(early.current_week_days, 1)
        self.assertEqual(fresh.current_week_days, 7)

    def test_four_parameter_overload_form(self):
        self.assertEqual(
            parse_arguments("15 15 3 20"),
            (15, 15, 3, 20, 7),
        )
        self.assertEqual(
            parse_arguments("15 15 3 20 5"),
            (15, 15, 3, 20, 5),
        )
        self.assertEqual(
            parse_arguments("15 15 0 20 5"),
            (15, 15, 0, 20, 5),
        )
        self.assertEqual(
            parse_arguments("15 15+3 20 5"),
            (15, 15, 3, 20, 5),
        )
        self.assertEqual(
            parse_arguments("15 15 20"),
            (15, 15, 0, 20, 7),
        )


class RoadmapTests(unittest.TestCase):
    def setUp(self):
        import json
        self.payload = json.loads(
            (PLUGIN_ROOT / "roadmap.json").read_text(encoding="utf-8")
        )

    def test_statuses_and_next_event(self):
        opening = build_roadmap_view(self.payload, today=date(2026, 12, 2))
        self.assertEqual(len(opening["months"]), 3)
        self.assertEqual(opening["active_count"], 1)
        first = opening["months"][0]["events"][0]
        self.assertEqual(first["title"], "斯巴达克遭遇战")
        self.assertEqual(first["status"], "active")
        self.assertEqual(first["badge"], "进行中")
        self.assertEqual(opening["next_text"], "12.09 限时活动「圣诞树」")

        january = build_roadmap_view(self.payload, today=date(2027, 1, 20))
        self.assertEqual(january["active_count"], 3)
        meltdown = next(
            event
            for month in january["months"]
            for event in month["events"]
            if event["title"] == "限时模式「熔毁」"
        )
        self.assertEqual(meltdown["status"], "active")
        self.assertEqual(meltdown["subtitle"], "博拉尔新节目")

        closed = build_roadmap_view(self.payload, today=date(2027, 3, 20))
        self.assertEqual(closed["active_count"], 0)
        self.assertIsNone(closed["next"])

    def test_noon_boundaries_utc8(self):
        cst = timezone(timedelta(hours=8))

        def status_at(moment, title):
            view = build_roadmap_view(self.payload, now=moment)
            return next(
                event["status"]
                for month in view["months"]
                for event in month["events"]
                if event["title"] == title
            )

        title = "斯巴达克遭遇战"
        self.assertEqual(
            status_at(datetime(2026, 12, 2, 11, 59, tzinfo=cst), title),
            "upcoming",
        )
        self.assertEqual(
            status_at(datetime(2026, 12, 2, 12, 0, tzinfo=cst), title),
            "active",
        )
        self.assertEqual(
            status_at(datetime(2026, 12, 9, 11, 59, tzinfo=cst), title),
            "active",
        )
        self.assertEqual(
            status_at(datetime(2026, 12, 9, 12, 0, tzinfo=cst), title),
            "past",
        )

        single = "独特事件"
        self.assertEqual(
            status_at(datetime(2027, 2, 3, 11, 59, tzinfo=cst), single),
            "upcoming",
        )
        self.assertEqual(
            status_at(datetime(2027, 2, 3, 12, 0, tzinfo=cst), single),
            "active",
        )
        self.assertEqual(
            status_at(datetime(2027, 2, 4, 11, 59, tzinfo=cst), single),
            "active",
        )
        self.assertEqual(
            status_at(datetime(2027, 2, 4, 12, 0, tzinfo=cst), single),
            "past",
        )
        view = build_roadmap_view(
            self.payload, now=datetime(2026, 12, 2, 12, 0, tzinfo=cst)
        )
        event = view["months"][0]["events"][0]
        self.assertEqual(event["start_at"], "2026-12-02T12:00+08:00")
        self.assertEqual(event["end_at"], "2026-12-09T12:00+08:00")

    def test_text_and_renderer(self):
        view = build_roadmap_view(self.payload, today=date(2026, 12, 2))
        text = format_roadmap_text(view)
        self.assertIn("赛季活动时间表", text)
        self.assertIn("12.02 – 12.09", text)
        self.assertIn("斯巴达克遭遇战", text)
        self.assertIn("时间表可能调整", text)
        self.assertIn("12:00", text)
        image = render_roadmap_card(view)
        self.assertIsNotNone(image)
        self.assertTrue(image.is_file())
        self.assertIn("sz_roadmap_", image.name)


class ParserTests(unittest.TestCase):
    def test_command_variants(self):
        cases = {
            "/sz auction y1q9": ("auction", "y1q9"),
            "sz auction y1q9": ("auction", "y1q9"),
            "sz 拍卖 y1q9": ("auction", "y1q9"),
            "SZ 风暴": ("emission", ""),
            "stalzone auction y1q9": ("auction", "y1q9"),
            "auction y1q9": ("auction", "y1q9"),
            "/sz@bot profile Test 1": ("player", "Test 1"),
            "/sz": ("", ""),
            "帮助": ("help", ""),
            "/sz 拍卖 y1q9": ("auction", "y1q9"),
            "/sz 区服": ("regions", ""),
            "/sz 行动": ("operations", ""),
            "/sz diag": ("diag", ""),
            "/sz 诊断": ("diag", ""),
            "/sz 状态": ("diag", ""),
            "/sz 运行状态": ("diag", ""),
            "/sz 战队列表": ("clans", ""),
            "/sz 市场 y1q9": ("auction", "y1q9"),
            "/sz 交易行 y1q9": ("auction", "y1q9"),
            "/sz 风暴": ("emission", ""),
            "/sz 暴风雪": ("blizzard", ""),
            "/sz 暴风雪 确认": ("blizzard", "确认"),
            "/sz 暴风雪确认": ("blizzard_confirm", ""),
            "/sz 暴风雪提醒": ("blizzard_confirm", ""),
            "sz blizzard": ("blizzard", ""),
            "/sz 暴风雪预警": ("blizzard_confirm", ""),
            "/sz snowstorm": ("blizzard", ""),
            "/sz fb": ("emission", ""),
            "/sz FB ru": ("emission", "ru"),
            "/sz 玩家 Sakura": ("player", "Sakura"),
            "/sz 角色 Sakura": ("player", "Sakura"),
            "/sz profile Sakura": ("player", "Sakura"),
            "/sz 物品 寒冰": ("item", "寒冰"),
            "/sz 图标 寒冰": ("icon", "寒冰"),
            "/sz 图像 寒冰": ("icon", "寒冰"),
            "/sz icon 寒冰": ("icon", "寒冰"),
            "/sz 图例 寒冰": ("icon", "寒冰"),
            "/sz 起别名 原子 小原子": ("alias_add", "原子 小原子"),
            "/sz 改名 原子 玻尔原子": ("item_rename", "原子 玻尔原子"),
            "/sz 重命名 原子 玻尔原子": ("item_rename", "原子 玻尔原子"),
            "/sz 别名列表 原子": ("alias_list", "原子"),
            "/sz 删除别名 原子 小原子": ("alias_remove", "原子 小原子"),
            "/sz 调整 AK-308": ("balance", "AK-308"),
            "/sz 调整历史 多面体": ("balance", "多面体"),
            "/sz 候选 1": ("candidate", "1"),
            "sz 候选 2": ("candidate", "2"),
            "/sz 通行证 15 15+2 20": ("pass", "15 15+2 20"),
            "/sz 通行证计算器 15 15 20": ("pass", "15 15 20"),
            "/sz 战队 Clan": ("clan", "Clan"),
            "/sz 插件更新": ("update", ""),
            "/sz 更新插件": ("update", ""),
            "/sz 更新": ("update", ""),
            "/sz update": ("update", ""),
            "/sz 版本": ("check_version", ""),
            "/sz 检查版本": ("check_version", ""),
            "/sz 检查更新": ("check_version", ""),
            "/sz 风暴提醒 白名单 123": ("alert", "白名单 123"),
            "/sz 风暴订阅": ("emission_subscribe", ""),
            "/sz 风暴订阅 取消": ("emission_subscribe", "取消"),
            "/sz 订阅风暴": ("emission_subscribe", ""),
            "/sz 区服切换 eu": ("set_region", "eu"),
            "/sz 默认区服 ru": ("set_region", "ru"),
            "/sz 拍卖显示模式 1": ("auction_mode", "1"),
            "/sz 超时设置 30": ("api_timeout", "30"),
            "/sz 设置超时 20s": ("api_timeout", "20s"),
            "/sz api_timeout 25": ("api_timeout", "25"),
            "/sz timeout 30秒": ("api_timeout", "30秒"),
            "/sz 拍卖历史 KS-12 2": ("auction_history", "KS-12 2"),
            "/sz 估价 原子": ("appraisal", "原子"),
            "/sz 估价 原子 金 +15": ("appraisal", "原子 金 +15"),
            "sz 查价 寒冰 红": ("appraisal", "寒冰 红"),
            "/sz appraise Atom +15": ("appraisal", "Atom +15"),
            "/sz 关注 原子 +15 8000": ("watch", "原子 +15 8000"),
            "sz 价格关注 原子 +15 -20%": ("watch", "原子 +15 -20%"),
            "/sz 关注列表": ("watch_list", ""),
            "/sz 取消关注 2": ("watch_cancel", "2"),
            "/sz 军械库": ("arsenal", ""),
            "/sz arsenal": ("arsenal", ""),
            "/sz 阿森纳": ("arsenal", ""),
            "/sz 千里眼": ("roadmap", ""),
            "/sz 时间轴": ("roadmap", ""),
            "/sz 效果 流血": ("effect", "流血"),
            "/sz effect poisoning": ("effect", "poisoning"),
            "/sz 负面效果 燃烧": ("effect", "燃烧"),
            "/sz debuff suppression": ("effect", "suppression"),
            "/sz 赛季活动": ("roadmap", ""),
            "/sz roadmap": ("roadmap", ""),
            "sz 千里眼": ("roadmap", ""),
            "/sz fb [msg_id:01HXYZABC]": ("emission", ""),
            "sz 拍卖 原子 [msg_id:01HXYZABC]": ("auction", "原子"),
            "sz 玩家 Sakura [msg_id=abc123]": ("player", "Sakura"),
            "/sz 物品 寒冰 [MSG_ID:01HXYZABC]": ("item", "寒冰"),
        }
        for raw, expected in cases.items():
            self.assertEqual(parse_command(raw), expected, raw)


class V2APIClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_profile_region_override_path(self):
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.url.path)
            return json_response({"username": "Test-1"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            await api.get_profile("Test-1", region="ru")
            await api.get_profile_by_uuid(
                "5c7e0994-bc22-4190-9774-5f197b1500e6", region="na"
            )
            await api.get_profile("Test-1")

        self.assertEqual(
            seen,
            [
                "/ru/character/by-name/Test-1/profile",
                "/na/character/by-uuid/5c7e0994-bc22-4190-9774-5f197b1500e6/profile",
                "/eu/character/by-name/Test-1/profile",
            ],
        )

    async def test_new_public_endpoints(self):
        clan = {
            "id": "647d6c53-b3d7-4d30-8d08-de874eb1d845",
            "name": "Clan #1",
            "tag": "TAG",
            "level": 2,
            "levelPoints": 100,
            "alliance": "covenant",
            "memberCount": 1,
            "leader": "Test-1",
        }
        session = {
            "id": 1,
            "map": "operation_bigcleanup",
            "difficulty": 3,
            "sessionDurationSeconds": 1200,
            "endTime": "2026-10-22T05:00:00Z",
            "participants": [{"username": "Test-1"}],
        }
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            path = request.url.path
            if path == "/regions":
                return httpx.Response(200, json=[{"id": "EU", "name": "EUROPE"}])
            if "/character/by-uuid/" in path:
                return json_response({"username": "Test-1"})
            if path.endswith("/clans"):
                return json_response({"totalClans": 1, "data": [clan]})
            if path.endswith("/info"):
                return json_response(clan)
            if path.endswith("/operations/sessions"):
                return json_response({"total": 1, "sessions": [session]})
            return json_response({}, 500)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.test"
        ) as http:
            api = StalzoneAPIClient("cid", "secret", region="eu", client=http)
            regions = await api.get_regions()
            profile = await api.get_profile_by_uuid(
                "5c7e0994-bc22-4190-9774-5f197b1500e6"
            )
            clans = await api.list_clans(limit=10, offset=0)
            clan_info = await api.get_clan(clan["id"])
            ops = await api.get_operations(map_name="operation_bigcleanup", limit=10)

        self.assertEqual(regions[0]["id"], "EU")
        self.assertEqual(profile["username"], "Test-1")
        self.assertEqual(clans["totalClans"], 1)
        self.assertEqual(clan_info["name"], "Clan #1")
        self.assertEqual(ops["total"], 1)
        self.assertEqual(seen[0].url.path, "/regions")
        self.assertIn("/character/by-uuid/", seen[1].url.path)
        self.assertEqual(seen[2].url.params["limit"], "10")
        self.assertIn("/clan/", seen[3].url.path)
        self.assertEqual(seen[4].url.params["map"], "operation_bigcleanup")


class ItemIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = ItemIndex(PLUGIN_ROOT / "item_index.json")

    def test_index_ready(self):
        self.assertTrue(self.index.ready)
        self.assertGreater(len(self.index.items), 2500)
        self.assertEqual([item["id"] for item in self.index.items if not item["zh"]], [])

    def test_part_1_and_3_icons_are_swapped_to_match_rank(self):
        for first_id, third_id in (
            ("gnz45", "55j5q"),
            ("y4643", "4kjko"),
            ("6ojw0", "19yr2"),
            ("kr2rp", "j0w0g"),
        ):
            first = self.index.get(first_id)
            third = self.index.get(third_id)
            self.assertIsNotNone(first, first_id)
            self.assertIsNotNone(third, third_id)
            self.assertTrue(first["icon"].endswith(f"/{third_id}.png"))
            self.assertTrue(third["icon"].endswith(f"/{first_id}.png"))
        # Families whose upstream icons are already correct must stay put.
        for item_id in ("21wo5", "77dlj", "kr2np", "j0w5g"):
            item = self.index.get(item_id)
            self.assertTrue(item["icon"].endswith(f"/{item_id}.png"))
        # Schematics have the part number drawn into the icon itself; they
        # must not be swapped by the weapon-part correction.
        schematic = self.index.get("nxc9y6yv")
        self.assertTrue(schematic["icon"].endswith("/nxc9y6yv.png"))

    def test_hedgehog_and_magma_aliases(self):
        for query, item_id in (
            ("钢刺猬", "5rd1"),
            ("钢铁刺猬", "5rd1"),
            ("冰刺猬", "5r5g"),
            ("岩浆", "jkq7"),
        ):
            item, matches = self.index.resolve(query)
            self.assertIsNotNone(item, query)
            self.assertEqual(item["id"], item_id, query)
        skin, _ = self.index.resolve("岩浆战士")
        self.assertIsNotNone(skin)
        self.assertEqual(skin["id"], "rwk1l")
        self.assertEqual(
            self.index.builtin_aliases("5rd1"), ["钢刺猬", "钢铁刺猬"]
        )
        self.assertEqual(
            self.index.effective_aliases("5rd1"), ["钢刺猬", "钢铁刺猬"]
        )
        self.assertEqual(self.index.builtin_aliases("jkq7"), ["岩浆"])

    def test_detector_builtin_alias(self):
        item, _matches = self.index.resolve("厄尔布鲁士探测器")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "gdj6")
        self.assertEqual(
            self.index.builtin_aliases("gdj6"), ["厄尔布鲁士探测器"]
        )
        canonical, _matches = self.index.resolve("火龙探测器")
        self.assertIsNotNone(canonical)
        self.assertEqual(canonical["id"], "gdj6")

    def test_new_season_items_resolve_with_icons(self):
        self.assertGreaterEqual(len(self.index.items), 2636)
        for query, item_id in (
            ("阿萨梅", "g4v2p"),
            ("PTRD-M 麻醉弹", "ojmm"),
            ("5.45 扩容弹匣", "kn9mp"),
            ("改装版柯尔特沃克", "5lndo"),
        ):
            item, matches = self.index.resolve(query)
            self.assertIsNotNone(item, query)
            self.assertEqual(item["id"], item_id)
            self.assertTrue(
                (PLUGIN_ROOT / "item_icons" / f"{item_id}.png").is_file()
            )

    def test_2026_12_02_new_items_are_translated(self):
        self.assertEqual(len(self.index.items), 2684)
        for query, item_id in (
            ("鹰眼镜", "vjp97"),
            ("钢爪握把", "y3p73"),
            ("SAC-2宽频探测器", "151q"),
            ("凝固汽油", "0rw6d"),
            ("齐亚帕犀牛", "969vq"),
            ("冷酷演算", "p6r05"),
            ("看守者之刀", "7l569"),
            ("貂外骨骼装甲部件", "vn5g7"),
            ("雪人", "6wl06"),
        ):
            item, matches = self.index.resolve(query)
            self.assertIsNotNone(item, query)
            self.assertEqual(item["id"], item_id)
        pioneer, matches = self.index.resolve('宽频探测器 "先锋-3"')
        self.assertIsNotNone(pioneer)
        self.assertEqual(pioneer["id"], "g69g")
        self.assertEqual(len(matches), 1)
        self.assertIsNone(self.index.get("rz6ZNaDw"))

    def test_2026_12_09_new_items_and_stats(self):
        for query, item_id in (
            ("雪豹护甲套装", "2ovo6"),
            ("箭袋容器", "1pnr"),
            ("雪之箭袋", "okg1o"),
            ("兔狲护甲套装", "96knw"),
            ("开尔文", "y37zo"),
            ("新年 LR-300", "g40gp"),
            ("新年 PTRD", "zz7pn"),
            ("PTRD", "g4m6p"),
        ):
            item, matches = self.index.resolve(query)
            self.assertIsNotNone(item, query)
            self.assertEqual(item["id"], item_id)
        ambiguous_lr, ambiguous_matches = self.index.resolve("LR-300")
        self.assertIsNone(ambiguous_lr)
        self.assertTrue(
            {"5ln40", "zz2dn"} <= {item["id"] for item in ambiguous_matches}
        )
        for item_id in ("2ovo6", "1pnr", "zz2dn", "g4m6p"):
            self.assertTrue(
                (PLUGIN_ROOT / "item_icons" / f"{item_id}.png").is_file()
            )
        pkp = {
            (row["label"], row["value"])
            for row in self.index.get_details("4q0rl")["stats"]
        }
        self.assertIn(("Damage", "40.2"), pkp)
        lr300 = {
            (row["label"], row["value"])
            for row in self.index.get_details("zz2dn")["stats"]
        }
        self.assertIn(("Damage", "34.4"), lr300)
        ptrd = {
            (row["label"], row["value"])
            for row in self.index.get_details("g4m6p")["stats"]
        }
        self.assertIn(("Damage", "327"), ptrd)
        snow_leopard = {
            (row["label"], row["value"])
            for row in self.index.get_details("2ovo6")["stats"]
        }
        self.assertIn(("Bullet resistance", "198"), snow_leopard)

    def test_2026_12_12_armor_components_master_mapping(self):
        item, matches = self.index.resolve("护甲零件包（大师）")
        self.assertIsNotNone(item)
        self.assertEqual(item["id"], "jRe3XTrk")
        self.assertEqual(item.get("auction_id"), "1rlkq")
        for item_id, auction_id in (
            ("IGKhe6El", "7l1mr"),
            ("wfN0Phpp", "6w906"),
            ("iUV5K3Nk", "96znw"),
            ("uJj59xnV", "3gq6k"),
            ("LkwM4Yh7", "vj31g"),
            ("GgrcJ4N2", "dmyg9"),
            ("CatBfGCl", "2o0qm"),
            ("nVcwpSEJ", "p6qm5"),
            ("tDpjSLto", "okp04"),
            ("2w5jGvy7", "0rl4r"),
            ("qXZPikj5", "rwvnl"),
            ("jptUfEGC", "771lj"),
            ("GpdSXQyq", "y4g93"),
            ("rdt1m5ve", "dm6l2"),
            ("AeEpXAZ4", "j0gv7"),
            ("UYdYvayN", "9d1p0"),
            ("coh7j2hn", "z3o52"),
            ("wvg0t4vw", "wj3jz"),
            ("dmn2a1yr", "g4156"),
            ("gwe1j1uc", "wj033"),
            ("nin4o6oe", "zz3zk"),
            ("ysq9q3ox", "5l5lo"),
            ("AwYf0Jgw", "1rk5r"),
            ("MSvs6rFq", "6w9k6"),
            ("Ex5ioOif", "m0q6r"),
            ("nxc9y6yv", "w3z0z"),
            ("cpe1d8xz", "5l6n0"),
        ):
            self.assertEqual(self.index.get(item_id).get("auction_id"), auction_id)
        details = self.index.get_details("jRe3XTrk")
        self.assertEqual(details.get("rank"), "Master")
        self.assertIn("最大耐久度", details.get("description_zh", ""))

    def test_superseded_item_user_aliases_follow_official_item(self):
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
                        "generated_at": "2026-12-02",
                        "items": [
                            {
                                "id": "g69g",
                                "en": 'Wide range detector "PIONEER-3"',
                                "zh": '宽频探测器 "先锋-3"',
                                "cat": "device",
                            },
                            {
                                "id": "rz6ZNaDw",
                                "en": "PIONEER-3",
                                "zh": '宽频探测器 "先锋-3"',
                                "cat": "device",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            overrides_path.write_text(
                json.dumps({"rz6ZNaDw": "我的先锋"}), encoding="utf-8"
            )
            aliases_path.write_text(
                json.dumps({"rz6ZNaDw": ["先锋别名"]}), encoding="utf-8"
            )
            index = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
                details_path=root / "item_details.json",
            )
            self.assertIsNone(index.get("rz6ZNaDw"))
            self.assertEqual(index.get("g69g")["zh"], "我的先锋")
            item, _matches = index.resolve("先锋别名")
            self.assertIsNotNone(item)
            self.assertEqual(item["id"], "g69g")

    def test_alias_add_rename_and_persistence(self):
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
            index = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
            )
            self.assertEqual(index.add_alias("a", "小甲"), "小甲")
            self.assertEqual(index.resolve("小甲")[0]["id"], "a")
            with self.assertRaises(ValueError):
                index.add_alias("b", "小甲")
            old_name, preserved = index.rename("a", "大字")
            self.assertEqual(old_name, "甲")
            self.assertTrue(preserved)
            self.assertEqual(index.resolve("大字")[0]["id"], "a")
            self.assertEqual(index.resolve("甲")[0]["id"], "a")
            self.assertIn('"a": "大字"', overrides_path.read_text(encoding="utf-8"))
            reloaded = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
            )
            self.assertEqual(reloaded.resolve("大字")[0]["id"], "a")
            self.assertIn("甲", reloaded.custom_aliases("a"))
            self.assertEqual(reloaded.remove_alias("a", "甲"), "甲")

    def test_ensure_name_table_from_current_index(self):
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
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            index = ItemIndex(
                index_path,
                overrides_path=overrides_path,
                aliases_path=aliases_path,
            )
            index.ensure_name_table()
            self.assertTrue(overrides_path.is_file())
            self.assertIn('"a": "甲"', overrides_path.read_text(encoding="utf-8"))

    def test_official_database_metadata(self):
        import json

        payload = json.loads(
            (PLUGIN_ROOT / "item_index.json").read_text(encoding="utf-8")
        )
        self.assertIn("EXBO-Studio/stalzone-database", payload["source"])
        self.assertGreaterEqual(payload["official_count"], 2300)
        self.assertEqual(payload["count"], len(payload["items"]))
        official = [
            item for item in payload["items"] if item.get("source") == "official"
        ]
        supplemental = [
            item
            for item in payload["items"]
            if item.get("source") == "supplemental"
        ]
        self.assertEqual(len(official), payload["official_count"])
        self.assertEqual(len(supplemental), payload["supplemental_count"])
        self.assertTrue(
            all(
                item.get("official_cat") and item.get("official_icon")
                for item in official
            )
        )
        self.assertTrue(all(not item.get("official_cat") for item in supplemental))
        pistol = next(item for item in payload["items"] if item["id"] == "2onjv")
        self.assertEqual(pistol["official_cat"], "weapon/pistol")
        self.assertEqual(pistol["official_icon"], "ru/icons/weapon/pistol/2onjv.png")
        laptop = next(item for item in payload["items"] if item["id"] == "jptUfEGC")
        self.assertEqual(laptop["source"], "supplemental")

    def test_chinese_artifact(self):
        item, matches = self.index.resolve("寒冰")
        self.assertEqual(item["id"], "ljn2")
        self.assertEqual(item["en"], "Chilly")
        self.assertEqual(len(matches), 1)

    def test_english_artifact(self):
        item, _ = self.index.resolve("Spectral Crystal")
        self.assertEqual(item["id"], "9nd0")
        self.assertIn("电水晶", item["zh"])

    def test_custom_alias_overrides(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            alias_path = Path(directory) / "item_aliases.json"
            alias_path.write_text(
                json.dumps({"ljn2": ["冰晶", "Chilly Ice"]}, ensure_ascii=False),
                encoding="utf-8",
            )
            index = ItemIndex(
                PLUGIN_ROOT / "item_index.json",
                aliases_path=alias_path,
            )
            item, matches = index.resolve("冰晶")
            self.assertEqual(item["id"], "ljn2")
            self.assertEqual(matches[0]["id"], "ljn2")
            self.assertEqual(index.search("Chilly Ice")[0]["id"], "ljn2")

    def test_artifact_additional_stats_are_merged(self):
        item = dict(self.index.get("gyq5"))
        item["cat_label"] = "神器 / 电物理"
        item["display"] = display_name(item)
        text = format_item(item, self.index.get_details("gyq5"))
        self.assertIn(
            "移动速度：[+0.85%; +1%]（附加：[+0.28%; +0.35%]）", text
        )
        self.assertIn(
            "负重：[+7.4; +8.7]（附加：[+2.465; +2.9]）", text
        )
        self.assertIn("治疗效率（附加）：[+5.02%; +6.1%]", text)
        self.assertNotIn("负重（附加）：", text)

    def test_short_name_prefers_base_weapon_over_variant(self):
        short, _ = self.index.resolve("x95")
        full, _ = self.index.resolve("FN IWI Tavor X95")
        self.assertEqual(short["id"], "2ony6")
        self.assertEqual(full["id"], "2ony6")
        variant, _ = self.index.resolve("X95 (A)")
        self.assertEqual(variant["id"], "lyv9k")
        ks12, _ = self.index.resolve("KS-12")
        self.assertEqual(ks12["id"], "vj2mp")

    def test_short_ambiguous_weapon_token_shows_candidates(self):
        mk47, mk47_matches = self.index.resolve("mk47")
        self.assertIsNone(mk47)
        mk47_ids = {item["id"] for item in mk47_matches}
        self.assertIn("4q0gl", mk47_ids)  # MK47 Mutant body
        self.assertIn("knlvj", mk47_ids)  # Melted MK47 skin
        self.assertNotIn("m2k7", mk47_ids)  # unrelated fuzzy ID match
        mp7, mp7_matches = self.index.resolve("mp7")
        self.assertIsNone(mp7)
        mp7_ids = {item["id"] for item in mp7_matches}
        self.assertIn("lylnq", mp7_ids)  # HK MP7A2 body
        self.assertIn("qjvg4", mp7_ids)  # Melted MP7 skin
        # Explicit skin names still resolve to the skin.
        skin, _ = self.index.resolve("melted mk47")
        self.assertEqual(skin["id"], "knlvj")
        # Ambiguous two-character weapon tokens show candidates instead of an
        # arbitrary suffix match.
        self.assertIsNone(self.index.resolve("m4")[0])
        # "LR-300" is both the event weapon and the Chinese name of LR-300 SG;
        # both must appear as candidates unless "SG" is specified explicitly.
        lr300, lr300_matches = self.index.resolve("lr300")
        self.assertIsNone(lr300)
        self.assertTrue(
            {"5ln40", "zz2dn"} <= {item["id"] for item in lr300_matches}
        )
        lr300_sg, _ = self.index.resolve("LR-300 SG")
        self.assertEqual(lr300_sg["id"], "5ln40")

    def test_exact_chinese_artifact_name_wins(self):
        item, matches = self.index.resolve("冰霜")
        self.assertEqual(item["id"], "gyln")
        self.assertEqual(item["cat"], "artefact/thermal")
        # Genuine duplicate names still require a choice.
        duplicate, duplicate_matches = self.index.resolve("变压器")
        self.assertIsNone(duplicate)
        self.assertGreaterEqual(len(duplicate_matches), 2)
        # Same Chinese name for a weapon and another item must not silently
        # pick the non-weapon entry.
        for query in ("逆变器", "清道夫的AKS"):
            item, matches = self.index.resolve(query)
            self.assertIsNone(item)
            self.assertTrue(
                any(
                    str(candidate.get("cat") or "").startswith("weapon/")
                    for candidate in matches
                )
            )

    def test_skin_name_does_not_shadow_prefixed_weapon(self):
        # "蜜獾" is both the exact name of the Ratel skin and the suffix of
        # the AAC Honey Badger weapon. The bare query should mean the weapon;
        # the skin remains reachable by its English name or ID.
        weapon, matches = self.index.resolve("蜜獾")
        self.assertIsNotNone(weapon)
        self.assertEqual(weapon["id"], "m02jr")
        self.assertEqual(weapon["cat"], "weapon/assault_rifle")
        self.assertTrue(
            any(candidate["id"] == "2o3l6" for candidate in matches)
        )
        skin, _ = self.index.resolve("Ratel")
        self.assertEqual(skin["id"], "2o3l6")

    def test_item_filters_parse_quality_and_category(self):
        self.assertEqual(self.index.parse_filters("准镜 红"), ("准镜", 4, None))
        self.assertEqual(
            self.index.parse_filters("准镜 红 瞄具"),
            ("准镜", 4, "attachment/collimator_sights"),
        )
        self.assertEqual(
            self.index.parse_filters("准镜 瞄具 红"),
            ("准镜", 4, "attachment/collimator_sights"),
        )
        self.assertEqual(
            self.index.parse_filters("准镜 瞄具"),
            ("准镜", None, "attachment/collimator_sights"),
        )
        # An item whose name is itself a filter word must not be swallowed.
        self.assertEqual(self.index.parse_filters("红"), ("红", None, None))

    def test_item_filters_narrow_matches_in_one_pass(self):
        item, matches = self.index.resolve("准镜", quality=4)
        self.assertIsNone(item)
        self.assertTrue(matches)
        self.assertTrue(
            all(candidate["color"] == "RANK_MASTER" for candidate in matches)
        )
        self.assertTrue(
            all(
                candidate["cat"] == "attachment/collimator_sights"
                for candidate in matches
            )
        )
        item, matches = self.index.resolve(
            "准镜",
            quality=4,
            category="attachment/collimator_sights",
        )
        self.assertIsNone(item)
        self.assertEqual(len(matches), 11)
        self.assertIsNone(
            self.index.resolve(
                "准镜",
                quality=5,
                category="attachment/collimator_sights",
            )[0]
        )
        weapon, _ = self.index.resolve(
            "AAC 蜜獾",
            quality=4,
            category="weapon/assault_rifle",
        )
        self.assertEqual(weapon["id"], "m02jr")
        # A raw ID still respects an explicitly contradictory filter.
        self.assertIsNone(self.index.resolve("m02jr", quality=0)[0])

    def test_non_artifact_derived_translations(self):
        premium = self.index.get("7l9d3")
        self.assertIsNotNone(premium)
        self.assertEqual(premium["zh"], "高级账户 180天")
        self.assertEqual(self.index.resolve("高级账户 180天")[0]["id"], "7l9d3")

        ammo = self.index.get("3vzg")
        self.assertEqual(ammo["zh"], "12号径 鹿弹")
        grenade = self.index.get("dsxs222x")
        self.assertEqual(grenade["zh"], "暴风雪")
        self.assertEqual(self.index.get("Dx54DzxD")["zh"], "逆变器")
        self.assertEqual(self.index.get("xz3235xD")["zh"], "符文")

    def test_display_translation_variants(self):
        from item_index import display_translation

        self.assertEqual(display_translation(self.index.get("wg53")), "原子")
        self.assertEqual(display_translation(self.index.get("zz2rn")), "")
        self.assertEqual(
            display_translation(self.index.get("vj297")), "格洛克18X"
        )
        self.assertEqual(
            display_translation(self.index.get("7l9d3")), "高级账户 180天"
        )

    def test_display_name_hides_locale_keys(self):
        from item_index import display_name

        ammo = self.index.get("3vzg")
        self.assertEqual(display_name(ammo), "12号径 鹿弹")
        missing = self.index.get("krzyp")
        self.assertEqual(display_name(missing), "Digamma小组追踪器")
        details = dict(self.index.get("wg53"))
        details["display"] = display_name(details)
        self.assertIn("原子", details["display"])

    def test_manual_name_override(self):
        with tempfile.TemporaryDirectory() as directory:
            override = Path(directory) / "item_name_overrides.json"
            override.write_text('{"xz3235xD":"符文"}', encoding="utf-8")
            index = ItemIndex(
                PLUGIN_ROOT / "item_index.json", overrides_path=override
            )
            self.assertEqual(index.get("xz3235xD")["zh"], "符文")

    def test_atom_details(self):
        atom = self.index.get("wg53")
        self.assertIsNotNone(atom)
        details = self.index.get_details("wg53")
        self.assertTrue(details.get("stats"))
        self.assertIn("玻尔原子模型", details.get("description_zh", ""))
        text = format_item(dict(atom, cat_label="神器 / 电物理"), details)
        self.assertIn("原子", text)
        self.assertIn("生命：", text)
        self.assertIn("辐射：", text)

    def test_weapon_id_and_english(self):
        self.assertEqual(self.index.resolve("vjr1n")[0]["id"], "vjr1n")
        self.assertEqual(self.index.resolve("AK-74M")[0]["id"], "vjr1n")
        for query in ("ak-308", "AK-308", "Ak-308"):
            self.assertEqual(self.index.resolve(query)[0]["id"], "dmjdn")
        self.assertEqual(self.index.resolve("Ak-308 (a)")[0]["id"], "j5vz0")

    def test_ambiguous_names(self):
        item, matches = self.index.resolve("Transformer")
        self.assertIsNone(item)
        self.assertGreaterEqual(len(matches), 2)

    def test_synonym_item_search(self):
        item, matches = self.index.resolve("高级会员")
        self.assertIsNone(item)
        self.assertIn("m0jyj", [candidate["id"] for candidate in matches])
        self.assertTrue(any("高级账户" in candidate["zh"] for candidate in matches))

    def test_single_character_item_search(self):
        matches = self.index.search("原", limit=8)
        self.assertTrue(matches)
        self.assertEqual(matches[0]["id"], "wg53")
        item, candidates = self.index.resolve("原")
        self.assertIsNone(item)
        self.assertIn("wg53", [candidate["id"] for candidate in candidates])

    def test_artifact_translation_coverage(self):
        mapped = dict(ITEM_STAT_CN)
        mapped.update(ARTEFACT_STAT_CN)
        for item in self.index.items:
            if item["cat"].startswith("artefact"):
                details = self.index.get_details(item["id"])
                for stat in details.get("stats", []):
                    label = stat.get("label", "")
                    self.assertIn(label, mapped, f"{item['en']}: {label}")

    def test_artifact_terms(self):
        atom = dict(self.index.get("wg53"))
        atom["cat_label"] = category_label(atom["cat"])
        from item_index import display_name

        atom["display"] = display_name(atom)
        text = format_item(atom, self.index.get_details("wg53"))
        self.assertIn("精神辐射", text)
        self.assertEqual(ITEM_STAT_CN["Bleeding"], "流血")
        self.assertNotIn("心灵", text)
        self.assertNotIn("出血", text)
        self.assertIn(ITEM_STAT_CN["Healing effectiveness"], "治疗效率")
        self.assertEqual(ITEM_STAT_CN["Laceration protection"], "撕裂防护")
        self.assertEqual(ITEM_STAT_CN["Bullet resistance"], "子弹防护")
        self.assertEqual(ARTEFACT_STAT_CN["Reload"], "充能时间")

    def test_category_label(self):
        self.assertIn("神器", category_label("artefact/thermal"))


class V2FormatterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = ItemIndex(PLUGIN_ROOT / "item_index.json")

    def _item(self, item_id):
        item = dict(self.index.get(item_id))
        item["cat_label"] = category_label(item["cat"])
        from item_index import display_name

        item["display"] = display_name(item)
        return item

    def test_format_item(self):
        text = format_item(self._item("ljn2"))
        self.assertIn("寒冰 / Chilly", text)
        self.assertIn("ljn2", text)
        self.assertIn("/sz auction ljn2", text)

    def test_format_item_name_index(self):
        item = self._item("ljn2")
        item["name_aliases"] = ["寒冰碎片", "冰晶"]
        item["name_custom"] = True
        text = format_item(item)
        self.assertIn("● 名称索引", text)
        self.assertIn("显示名称：寒冰(Chilly)（自定义）", text)
        self.assertIn("别名：寒冰碎片、冰晶", text)

    def test_item_candidates(self):
        text = format_item_candidates("Razor", [self._item("ljn2"), self._item("9nd0")])
        self.assertIn("没有精确匹配「Razor」", text)
        self.assertIn("ljn2", text)

    def test_candidate_views(self):
        view = build_item_candidate_view(
            "寒冰", [self._item("ljn2"), self._item("9nd0")]
        )
        self.assertEqual(view["count"], 2)
        self.assertEqual(view["entries"][0]["index"], 1)
        self.assertEqual(view["entries"][0]["title"], "寒冰")
        self.assertEqual(view["entries"][0]["subtitle"], "Chilly")
        self.assertIn("ID ljn2", view["entries"][0]["meta"])
        self.assertTrue(view["entries"][0]["color"].startswith("#"))

        clan_view = build_clan_candidate_view(
            "Clan",
            [
                {
                    "id": "abc",
                    "name": "Clan #1",
                    "tag": "TAG",
                    "level": 2,
                    "memberCount": 5,
                    "alliance": "covenant",
                }
            ],
        )
        self.assertEqual(clan_view["entries"][0]["title"], "Clan #1 [TAG]")
        self.assertIn("阵营 契约", clan_view["entries"][0]["meta"])
        self.assertEqual(clan_view["entries"][0]["faction"], "covenant")

    def test_clan_and_regions(self):
        clan = {
            "id": "abc",
            "name": "Clan #1",
            "tag": "TAG",
            "level": 2,
            "levelPoints": 100,
            "alliance": "covenant",
            "memberCount": 1,
            "leader": "Test-1",
        }
        text = format_clan(clan, "eu")
        self.assertIn("Clan #1 [TAG]", text)
        self.assertIn("User token", text)
        regions = format_regions([{"id": "EU", "name": "EUROPE"}])
        self.assertIn("EU — EUROPE", regions)

    def test_clan_list_translates_merc_short_code(self):
        text = format_clans_list(
            {
                "totalClans": 1,
                "data": [
                    {
                        "id": "abc",
                        "name": "Merc Clan",
                        "tag": "MERC",
                        "level": 1,
                        "memberCount": 5,
                        "alliance": "merc",
                    }
                ],
            },
            1,
        )
        self.assertIn("阵营 佣兵", text)

    def test_clan_description_strips_pda_codes(self):
        clan = {
            "id": "abc",
            "name": "Clan #1",
            "tag": "TAG",
            "description": "§c红色简介§r\n§#FFAA00第二行§r",
        }
        text = format_clan(clan, "eu")
        self.assertNotIn("§", text)
        self.assertIn("红色简介", text)
        self.assertIn("第二行", text)

    def test_faction_labels(self):
        clan = {
            "id": "abc",
            "name": "Covenant Clan",
            "tag": "COV",
            "level": 1,
            "levelPoints": 0,
            "alliance": "covenant",
            "memberCount": 1,
            "leader": "A",
        }
        text = format_clan(clan, "eu")
        self.assertIn("契约", text)
        self.assertNotIn("盟约", text)
        for alliance, label in (("rise", "崛起"), ("frontier", "边境"), ("loners", "潜行者")):
            clan["alliance"] = alliance
            self.assertIn(f"阵营：{label}", format_clan(clan, "eu"))

    def test_operations(self):
        payload = {
            "total": 1,
            "sessions": [
                {
                    "map": "operation_bigcleanup",
                    "difficulty": 3,
                    "sessionDurationSeconds": 1200,
                    "endTime": "2026-10-22T05:00:00Z",
                    "participants": [{"username": "A"}],
                }
            ],
        }
        text = format_operations(payload)
        self.assertIn("行动记录", text)
        self.assertIn("operation_bigcleanup", text)
        self.assertIn("20 分钟", text)

    def test_help_has_v2_commands(self):
        text = format_help("eu")
        self.assertIn("/sz item", text)
        self.assertIn("/sz clan", text)
        self.assertIn("/sz operations", text)
        self.assertIn("拍卖行", text)
        self.assertIn("风暴", text)
        self.assertIn("拍卖筛选", text)
        self.assertIn("武器模块", text)
        self.assertIn("模块核心 蓝", text)
        self.assertNotIn("/sz 市场", text)
        self.assertNotIn("/sz 交易", text)
        self.assertNotIn("/sz 爆发", text)
        self.assertNotIn("/sz profile", text)


class FontDetectionTests(unittest.TestCase):
    def test_astrbot_noto_font_is_a_candidate(self):
        paths = {
            str(path).replace("\\", "/")
            for path in _candidate_fonts()
        }
        self.assertIn(
            "/usr/share/fonts/astrbot/NotoSansSC-VF.ttf",
            paths,
        )

    def test_variable_font_is_pinned_to_regular_weight(self):
        class FakeVariableFont:
            def __init__(self):
                self.values = None
                self.by_name = None

            def get_variation_axes(self):
                return [
                    {
                        "name": b"Weight",
                        "minimum": 100,
                        "maximum": 900,
                        "default": 100,
                    },
                    {
                        "name": b"Width",
                        "minimum": 75,
                        "maximum": 100,
                        "default": 100,
                    },
                ]

            def set_variation_by_axes(self, values):
                self.values = values

            def set_variation_by_name(self, name):
                self.by_name = name

            def get_variation_names(self):
                return [b"Thin", b"Regular"]

        from image_renderer import font_weight
        old_weight = font_weight()
        fake = FakeVariableFont()
        try:
            set_font_weight(400)
            _apply_regular_weight(fake)
            self.assertEqual(fake.values, [400.0, 100])
            self.assertIsNone(fake.by_name)
        finally:
            set_font_weight(old_weight)

    def test_font_scale_changes_requested_size(self):
        font = find_cjk_font()
        if font is None:
            self.skipTest("CJK font unavailable")
        old = font_scale()
        try:
            set_font_scale(1.20)
            loaded = _load_font(font, 20)
            self.assertEqual(loaded.size, 24)
            set_font_scale(0.90)
            loaded = _load_font(font, 20)
            self.assertEqual(loaded.size, 18)
        finally:
            set_font_scale(old)

    def test_cjk_font_name_filter(self):
        self.assertTrue(_is_cjk_font_name(Path("NotoSansSC-VF.ttf")))
        self.assertTrue(_is_cjk_font_name(Path("wqy-microhei.ttc")))
        self.assertTrue(_is_cjk_font_name(Path("SourceHanSans-Regular.otf")))
        self.assertFalse(_is_cjk_font_name(Path("DejaVuSans.ttf")))
        self.assertFalse(_is_cjk_font_name(Path("PlayfairDisplay-Italic.ttf")))


class ImageRendererTests(unittest.TestCase):
    def test_auction_name_fit_keeps_level_and_amount_suffix(self):
        from PIL import Image, ImageDraw, ImageFont

        font_path = find_cjk_font()
        if font_path is None:
            self.skipTest("No CJK font")
        font = ImageFont.truetype(str(font_path), 19)
        draw = ImageDraw.Draw(Image.new("RGB", (400, 60)))
        artifact = _fit_auction_name(
            draw, "伊里奇 灯泡(Ilyich Lamp)＋15", font, 150
        )
        self.assertTrue(artifact.endswith("＋15"))
        self.assertIn("…", artifact)
        self.assertLessEqual(draw.textlength(artifact, font=font), 150)
        stack = _fit_auction_name(
            draw, "7.62毫米穿甲燃烧弹×100", font, 150
        )
        self.assertTrue(stack.endswith("×100"))
        self.assertIn("…", stack)
        self.assertLessEqual(draw.textlength(stack, font=font), 150)

    def test_auction_name_column_reserves_recent_indent(self):
        # A 140px name in both tables must keep six pixels of slack after the
        # recent list's 16px indent; the old budget left exactly zero.
        width = _auction_name_column_width(140.0, 140.0, 0.0, 360.0)
        self.assertGreater(width - 28, 140.0)
        self.assertEqual(
            _auction_name_column_width(500.0, 500.0, 0.0, 360.0), 360.0
        )

    def test_card_background_preset_and_opacity(self):
        from PIL import Image

        try:
            selected = set_card_background("03 瞭望塔", "", 0.5)
            self.assertEqual(selected.name, "wallpaper_03.jpg")
            self.assertIn("|128", card_background_stamp())
            custom = Path(tempfile.gettempdir()) / "sz_bg_custom.png"
            Image.new("RGB", (16, 16), (30, 40, 50)).save(custom)
            try:
                selected = set_card_background("03 瞭望塔", custom, 0.25)
                self.assertEqual(selected, custom)
                self.assertIn("|64", card_background_stamp())
            finally:
                custom.unlink(missing_ok=True)
        finally:
            set_card_background("default", "", 0.9)

    def test_background_crop_rectangle_applies_to_nearest_profile(self):
        from PIL import Image, ImageDraw

        picture = Image.new("RGB", (400, 200))
        draw = ImageDraw.Draw(picture)
        draw.rectangle((0, 0, 199, 199), fill=(255, 0, 0))
        draw.rectangle((200, 0, 399, 199), fill=(0, 0, 255))
        try:
            set_background_crops(
                {"wide": {"x": 0.5, "y": 0.0, "w": 0.5, "h": 1.0}}
            )
            self.assertEqual(
                background_crops()["wide"],
                {"x": 0.5, "y": 0.0, "w": 0.5, "h": 1.0},
            )
            cropped = _fit_background(picture, 1200, 700)
            self.assertEqual(cropped.size, (1200, 700))
            self.assertEqual(cropped.getpixel((600, 350)), (0, 0, 255))
        finally:
            set_background_crops({})
        self.assertEqual(background_crops(), {})

    def test_rank_colors(self):
        self.assertEqual(rank_color("Newbie"), "#53C353")
        self.assertEqual(rank_color("Stalker"), "#4EA8FF")
        self.assertEqual(rank_color("Veteran"), "#FF6FB5")
        self.assertEqual(rank_color("Master"), "#FF5C5C")
        self.assertEqual(rank_color("Legend"), "#FFD166")
        self.assertIsNone(rank_color("Picklock"))
        self.assertEqual(item_color({"color": "RANK_MASTER"}), "#FF5C5C")
        self.assertEqual(item_color({"color": "DEFAULT"}), "#E7EDF5")
        self.assertEqual(
            item_color({"color": "RANK_NEWBIE", "rank": "Newbie"}), "#53C353"
        )

    def test_signature_text(self):
        from image_renderer import SIGNATURE

        self.assertEqual(SIGNATURE, "Created By @Sakura_Akira")

    def test_attachment_stat_colours_and_reaction_translation(self):
        self.assertEqual(_stat_direction("垂直后坐力"), -1)
        self.assertEqual(_artifact_label_color(-1, "-0.75%"), STAT_GREEN)
        self.assertEqual(ITEM_STAT_CN["Reaction to burns"], "燃烧反应")
        self.assertEqual(ITEM_STAT_CN["Reaction to laceration"], "撕裂反应")

    def test_faction_icons(self):
        for faction in (
            "freedom",
            "rise",
            "duty",
            "frontier",
            "mercenaries",
            "covenant",
            "merc",
            "stalker",
            "stalkers",
            "loners",
            "bandit",
            "bandits",
        ):
            path = faction_icon_path(faction)
            self.assertIsNotNone(path, faction)
            self.assertTrue(path.is_file())
        self.assertEqual(faction_icon_path("rise"), faction_icon_path("freedom"))
        self.assertEqual(faction_icon_path("frontier"), faction_icon_path("duty"))
        self.assertEqual(faction_icon_path("loners"), faction_icon_path("stalkers"))
        self.assertIsNone(faction_icon_path("unknown"))

    def test_artifact_stat_colours(self):
        self.assertEqual(_stat_direction("生命"), 1)
        self.assertEqual(_stat_direction("精神辐射"), -1)
        self.assertEqual(_stat_direction("流血"), -1)
        self.assertEqual(_stat_direction("撕裂反应"), 1)
        self.assertEqual(_artifact_label_color(1, "[+2%; +3%]"), STAT_GREEN)
        self.assertEqual(_artifact_label_color(1, "[-2%; -3%]"), STAT_RED)
        self.assertEqual(_artifact_label_color(-1, "[+20; +30]"), STAT_RED)
        self.assertEqual(_artifact_label_color(-1, "[-20; -30]"), STAT_GREEN)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_auction_signature_stays_inside_card(self):
        from PIL import Image

        path = render_auction_card(
            {
                "title": "原子 / Atom｜EU",
                "region": "EU",
                "now": "2026-10-23 14:00",
                "active": [
                    {
                        "name": "原子",
                        "start": "1,000",
                        "buyout": "2,000",
                        "remaining": "2天",
                    }
                ],
                "recent_groups": [],
            }
        )
        self.assertIsNotNone(path)
        with Image.open(path) as source:
            image = source.convert("RGB")
            width, height = image.size
            gold_y = [
                y
                for y in range(height)
                for x in range(0, width, 2)
                if all(
                    abs(channel - target) <= 6
                    for channel, target in zip(image.getpixel((x, y)), (231, 194, 125))
                )
            ]
        self.assertTrue(gold_y)
        self.assertLess(max(gold_y), height - 4)
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_candidate_card_two_columns(self):
        from PIL import Image

        view = build_item_candidate_view(
            "x",
            [
                {"display": "原子 / Atom", "cat_label": "神器", "color": "DEFAULT", "id": "wg53"},
                {"display": "原罪 / Sin", "cat_label": "其他物品", "color": "RANK_MASTER", "id": "7lrr9"},
                {"display": "原型机 / Prototype", "cat_label": "其他 / 外观", "color": "RANK_MASTER", "id": "1r6pq"},
            ],
        )
        path = render_candidate_card(view)
        self.assertIsNotNone(path)
        with Image.open(path) as image:
            self.assertEqual(image.size, (1200, 530))
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_creator_watermark_can_be_hidden(self):
        import image_renderer as renderer

        old = renderer.CREATOR_WATERMARK_HIDDEN
        try:
            renderer.set_creator_watermark_hidden(True)
            draw = Mock()
            renderer._draw_signature(
                draw,
                1200,
                100,
                find_cjk_font(),
                None,
                more_tip=False,
                max_bottom=500,
            )
            draw.text.assert_not_called()
            draw.textlength.assert_not_called()

            tip_draw = Mock()
            renderer._draw_signature(
                tip_draw,
                1200,
                100,
                find_cjk_font(),
                None,
                more_tip=True,
                max_bottom=500,
            )
            tip_draw.text.assert_called_once()
            self.assertEqual(
                tip_draw.text.call_args.args[1], renderer.MORE_FEATURES_TIP
            )
            tip_draw.textlength.assert_not_called()
        finally:
            renderer.set_creator_watermark_hidden(old)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_emission_card(self):
        from PIL import Image

        view = build_emission_view(
            {
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "ru",
        )
        path = render_emission_card(view)
        self.assertIsNotNone(path)
        with Image.open(path) as image:
            self.assertEqual(image.size, (1200, 780))
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_emission_alert_card(self):
        from PIL import Image

        view = build_emission_alert_view(
            {
                "currentStart": "2026-10-22T05:00:00Z",
                "previousStart": "2026-10-22T03:00:00Z",
                "previousEnd": "2026-10-22T03:30:00Z",
            },
            "ru",
            now=__import__("datetime").datetime(
                2026, 10, 22, 5, 17, tzinfo=__import__("datetime").timezone.utc
            ),
        )
        path = render_emission_alert_card(view)
        self.assertIsNotNone(path)
        with Image.open(path) as image:
            self.assertEqual(image.size, (1200, 700))
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_item_card_name_block(self):
        from PIL import Image

        path = render_text_card(
            "STALZONE · 物品\nGlock 18X\n\n● 标识\nID：vj297",
            item_meta={
                "en": "Glock 18X",
                "zh": "格洛克18X",
                "color": "RANK_MASTER",
                "rank": "Master",
            },
        )
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertEqual(image.width, WIDTH)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_render_card_with_icon(self):
        icon = PLUGIN_ROOT / "item_icons" / "wg53.png"
        if not icon.exists():
            self.skipTest("Atom icon not downloaded")
        idx = ItemIndex(PLUGIN_ROOT / "item_index.json")
        item = dict(idx.get("wg53"))
        item["cat_label"] = category_label(item["cat"])
        from item_index import display_name

        item["display"] = display_name(item)
        text = format_item(item, idx.get_details("wg53"))
        path = render_text_card(text, icon_path=icon)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_render_appraisal_card(self):
        from PIL import Image

        history = {
            "prices": [
                {"amount": 1, "price": 7000, "time": "2026-11-10T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "price": 8200, "time": "2026-11-09T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
                {"amount": 1, "price": 4000, "time": "2026-11-08T00:00:00Z", "additional": {"qlt": 4, "ptn": 10}},
            ]
        }
        lots = {
            "lots": [
                {"amount": 1, "currentPrice": 7800, "buyoutPrice": 7800, "endTime": "2026-11-12T00:00:00Z", "additional": {"qlt": 4, "ptn": 15}},
            ]
        }
        view = build_appraisal_view(
            AppraisalFormatterTests.ITEM,
            history,
            lots,
            "eu",
            quality_filter=4,
            now=AppraisalFormatterTests.NOW,
        )
        icon = PLUGIN_ROOT / "item_icons" / "wg53.png"
        path = render_appraisal_card(
            view, icon_path=icon if icon.exists() else None
        )
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertEqual(image.width, 1280)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_render_card_to_png(self):
        lots = {
            "total": 1,
            "lots": [
                {
                    "amount": 1,
                    "startPrice": 2999999,
                    "buyoutPrice": 3000000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                }
            ],
        }
        history = {
            "total": 1,
            "prices": [{"amount": 1, "price": 1300000, "time": "2026-09-21T00:01:00Z"}],
        }
        text = format_auction("ljn2", lots, history, "eu", item_label="寒冰 / Chilly")
        path = render_text_card(text)
        self.assertIsNotNone(path)
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1000)
        path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_auction_card_columns_follow_name_length(self):
        from PIL import Image

        view = {
            "title": "原子 / Atom (wg53)",
            "region": "EU",
            "now": "2026-10-22 17:30",
            "active": [
                {
                    "name": "原子",
                    "color": "#E7EDF5",
                    "start": "1,520,000",
                    "buyout": "1,120,000",
                    "remaining": "剩余7小时29分钟",
                }
            ],
            "recent_groups": [],
            "recent_limit": 3,
            "quality_filter": None,
            "quality_filter_label": None,
        }
        path = render_auction_card(view)
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertGreaterEqual(image.width, 700)
                self.assertLess(image.width, WIDTH)
        finally:
            path.unlink(missing_ok=True)

        view["active"][0]["name"] = "“幽灵”超重型防护服＋15"
        view["active"][0]["start"] = "12,345,678"
        view["active"][0]["buyout"] = "12,345,678"
        path = render_auction_card(view)
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertLessEqual(image.width, WIDTH)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_stacked_non_artifact_auction_card_renders(self):
        from PIL import Image

        lots = {
            "lots": [
                {
                    "amount": 10,
                    "startPrice": 5000,
                    "buyoutPrice": 6000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 20,
                    "startPrice": 9000,
                    "buyoutPrice": 10000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
            ]
        }
        history = {
            "prices": [
                {"amount": 10, "price": 5500, "time": "2026-10-22T03:00:00Z"},
                {"amount": 2, "price": 2400, "time": "2026-10-22T05:00:00Z"},
            ]
        }
        view = build_auction_view(
            "cig",
            lots,
            history,
            "eu",
            now=FormatterTests.NOW,
            item_label="香烟",
            non_artifact=True,
            item_color="#E7EDF5",
        )
        path = render_auction_card(view)
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertGreaterEqual(image.width, 520)
                self.assertLessEqual(image.width, WIDTH)
                self.assertGreater(image.height, 430)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_quantity_card_draws_item_icon(self):
        from PIL import Image

        lots = {
            "lots": [
                {
                    "amount": 10,
                    "startPrice": 5000,
                    "buyoutPrice": 6000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
                {
                    "amount": 20,
                    "startPrice": 9000,
                    "buyoutPrice": 10000,
                    "endTime": "2026-10-22T16:00:00Z",
                    "additional": {},
                },
            ]
        }
        view = build_auction_view(
            "d1p5",
            lots,
            {"prices": []},
            "eu",
            now=FormatterTests.NOW,
            item_label="10mm 穿甲弹 / AP Round",
            non_artifact=True,
        )
        icon_path = Path(tempfile.gettempdir()) / "sz_quantity_icon_test.png"
        Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(icon_path)
        path = None
        try:
            path = render_auction_card(view, icon_path=icon_path)
            self.assertIsNotNone(path)
            with Image.open(path) as image:
                rgb = image.convert("RGB")
                pixel = rgb.getpixel((image.width - 76, 72))
                self.assertGreater(pixel[0], 200)
                self.assertLess(pixel[1], 80)
                # A 64px source icon must be upscaled to the 124px frame.
                left = image.width - 44 - 129
                crop = rgb.crop((left, 35, image.width - 39, 169))
                points = [
                    (x, y)
                    for y in range(crop.height)
                    for x in range(crop.width)
                    if (
                        (color := crop.getpixel((x, y)))[0] > 200
                        and color[1] < 80
                        and color[2] < 80
                    )
                ]
                self.assertTrue(points)
                xs = [point[0] for point in points]
                ys = [point[1] for point in points]
                self.assertGreaterEqual(max(xs) - min(xs) + 1, 118)
                self.assertGreaterEqual(max(ys) - min(ys) + 1, 118)
        finally:
            icon_path.unlink(missing_ok=True)
            if path is not None:
                path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_auction_history_card_renders_without_active_table(self):
        from PIL import Image

        view = {
            "title": "原子 / Atom (wg53)",
            "region": "EU",
            "now": "2026-10-22 17:30",
            "active": [],
            "recent_groups": [
                {
                    "quality": 3,
                    "label": "稀有（粉）",
                    "color": "#FF6FB5",
                    "rows": [
                        {
                            "name": "原子",
                            "color": "#FF6FB5",
                            "price": "904,700",
                            "amount": 1,
                            "time": "2026/6/3 03:00",
                        },
                        {
                            "name": "原子",
                            "color": "#FF6FB5",
                            "price": "903,400",
                            "amount": 1,
                            "time": "2026/6/3 02:00",
                        },
                    ],
                }
            ],
            "recent_limit": 20,
            "quality_filter": 3,
            "quality_filter_label": "稀有（粉）",
            "history_only": True,
            "before": "2026/6/11",
            "history_note": "截至 2026/6/11｜最多 20 条",
        }
        path = render_auction_card(view)
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertGreaterEqual(image.width, 620)
                self.assertLessEqual(image.width, WIDTH)
                self.assertGreaterEqual(image.height, 430)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(find_cjk_font(), "No CJK font installed")
    def test_empty_auction_card_renders_colored_item_name(self):
        from PIL import Image

        view = build_empty_auction_view(
            "wg53",
            "原子 / Atom",
            "eu",
            quality_filter=3,
            before=auction_day_cutoff(
                __import__("datetime").date(2026, 10, 1)
            ),
            note="已检查最近 4000 条成交，仍未到达该日期。",
        )
        path = render_auction_card(view)
        self.assertIsNotNone(path)
        try:
            with Image.open(path) as image:
                self.assertEqual(image.width, 760)
                self.assertGreater(image.height, 300)
                self.assertLessEqual(image.height, 430)
        finally:
            path.unlink(missing_ok=True)

    def test_text_card_has_sections(self):
        text = format_help("eu")
        self.assertIn("━━", text)
        self.assertIn("●", text)


if __name__ == "__main__":
    unittest.main()
