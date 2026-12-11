from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from command_parser import parse_command
from item_db_update import (
    build_merged_index,
    build_translation_overrides,
    extract_full_icons,
    extract_official_items,
    icon_coverage,
    merge_translation_overrides,
    write_overrides_jsonc,
)
from item_index import ItemIndex, strip_json_comments

PNG = b"\x89PNG\r\n\x1a\n" + b"test-icon"


class ItemDBUpdateTests(unittest.TestCase):
    def _official_zip(self, directory: Path) -> Path:
        path = directory / "official.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "stalzone-database-main/ru/items/weapon/rifle/abc.json",
                json.dumps(
                    {
                        "name": {
                            "key": "item.wpn.abc.name",
                            "lines": {"en": "New Gun", "ru": "Новая"},
                        },
                        "color": "RANK_RARE",
                    }
                ),
            )
            archive.writestr(
                "stalzone-database-main/ru/items/supply/food/food1.json",
                json.dumps(
                    {
                        "name": {
                            "key": "item.food.food1.name",
                            "lines": {"en": "Food", "ru": "Еда"},
                        },
                        "color": "DEFAULT",
                    }
                ),
            )
            archive.writestr(
                "stalzone-database-main/ru/items/weapon/rifle/_variants/abc/1.json",
                "{}",
            )
            archive.writestr(
                "stalzone-database-main/ru/icons/weapon/rifle/abc.png", PNG
            )
            archive.writestr(
                "stalzone-database-main/ru/icons/supply/food/food1.png", PNG
            )
        return path

    def test_extract_and_merge_preserves_chinese_and_flags_new_items(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = self._official_zip(root)
            icons = root / "icons"
            extracted = extract_official_items(source, icons)
            self.assertEqual(set(extracted["items"]), {"abc", "food1"})
            self.assertEqual(extracted["missing_icons"], [])
            self.assertTrue((icons / "abc.png").is_file())
            self.assertTrue((icons / "food1.png").is_file())

            existing = {
                "items": [
                    {
                        "id": "abc",
                        "en": "Old Gun",
                        "ru": "Старая",
                        "zh": "旧枪",
                        "zh_source": "exact",
                        "cat": "weapon/rifle",
                        "color": "DEFAULT",
                        "icon": "https://old/abc.png",
                    },
                    {
                        "id": "oldskin",
                        "en": "Old Skin",
                        "zh": "旧皮肤",
                        "zh_source": "exact",
                        "cat": "other/skins",
                    },
                ]
            }
            merged, stats = build_merged_index(existing, extracted["items"], {})
            by_id = {item["id"]: item for item in merged["items"]}
            self.assertEqual(merged["official_count"], 2)
            self.assertEqual(merged["supplemental_count"], 1)
            self.assertEqual(by_id["abc"]["zh"], "旧枪")
            self.assertEqual(by_id["abc"]["en"], "New Gun")
            self.assertEqual(by_id["abc"]["official_cat"], "weapon/rifle")
            self.assertEqual(by_id["abc"]["icon"], "https://old/abc.png")
            self.assertEqual(by_id["oldskin"]["source"], "supplemental")
            self.assertEqual(by_id["food1"]["zh"], "Food")
            self.assertEqual(by_id["food1"]["zh_source"], "fallback")
            self.assertEqual(stats["untranslated"], ["food1"])
            self.assertEqual(stats["new_items"], 1)
            self.assertEqual(stats["updated_items"], 1)
            self.assertEqual(stats["removed_items"], 1)

            translated, stats2 = build_merged_index(
                merged,
                extracted["items"],
                {"food1": "食物"},
            )
            by_id = {item["id"]: item for item in translated["items"]}
            self.assertEqual(by_id["food1"]["zh"], "食物")
            self.assertEqual(by_id["food1"]["zh_source"], "overlay")
            self.assertNotIn("food1", stats2["untranslated"])

    def test_english_only_item_is_flagged_for_optional_translation(self):
        existing = {
            "items": [
                {
                    "id": "ak",
                    "en": "AK-308",
                    "zh": "AK-308",
                    "zh_source": "exact",
                    "cat": "weapon/rifle",
                }
            ]
        }
        official = {
            "ak": {
                "category": "weapon/rifle",
                "payload": {"name": {"lines": {"en": "AK-308"}}},
            }
        }
        merged, stats = build_merged_index(existing, official, {})
        self.assertEqual(merged["items"][0]["zh"], "AK-308")
        self.assertEqual(merged["items"][0]["zh_source"], "fallback")
        self.assertEqual(stats["untranslated"], ["ak"])

    def test_superseded_pioneer_supplemental_is_dropped(self):
        existing = {
            "items": [
                {
                    "id": "rz6ZNaDw",
                    "en": 'Wide range detector "PIONEER-3"',
                    "zh": '宽频探测器 "先锋-3"',
                    "zh_source": "exact",
                    "cat": "device",
                },
                {
                    "id": "keep",
                    "en": "Keep",
                    "zh": "保留",
                    "zh_source": "exact",
                    "cat": "device",
                },
            ]
        }
        merged, _stats = build_merged_index(existing, {}, {})
        ids = {item["id"] for item in merged["items"]}
        self.assertNotIn("rz6ZNaDw", ids)
        self.assertIn("keep", ids)
        self.assertEqual(merged["supplemental_count"], 1)

    def test_supplemental_auction_id_survives_merge(self):
        existing = {
            "items": [
                {
                    "id": "jRe3XTrk",
                    "en": "Pack of Armor Components (Master)",
                    "zh": "护甲零件包（大师）",
                    "zh_source": "exact",
                    "cat": "other/useful",
                    "auction_id": "1rlkq",
                }
            ]
        }
        merged, _stats = build_merged_index(existing, {}, {})
        item = next(item for item in merged["items"] if item["id"] == "jRe3XTrk")
        self.assertEqual(item["auction_id"], "1rlkq")

    def test_extract_full_icons_and_coverage(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            archive_path = root / "full.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr(
                    "astrbot_plugin_stalzone/item_icons/abc.png", PNG
                )
                archive.writestr("astrbot_plugin_stalzone/main.py", "x")
            dest = root / "icons"
            self.assertEqual(extract_full_icons(archive_path, dest), 1)
            self.assertTrue((dest / "abc.png").is_file())
            coverage = icon_coverage({"abc", "food1"}, [dest])
            self.assertEqual(coverage["matched"], 1)
            self.assertEqual(coverage["missing"], ["food1"])

    def test_jsonc_comments_preserve_strings_and_write_metadata(self):
        source = {
            "id": "",
            "url": "https://example.invalid/a//b",
            "text": "not // a comment",
        }
        text = chr(10).join(
            [
                "{",
                "  // header",
                '  "id": "",',
                '  "url": "https://example.invalid/a//b",',
                '  "text": "not // a comment"',
                "  // tail",
                "}",
            ]
        )
        parsed = json.loads(strip_json_comments(text))
        self.assertEqual(parsed, source)

        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "item_name_overrides.json"
            write_overrides_jsonc(
                path,
                {"abc": "", "food1": "食物"},
                {
                    "abc": {"en": "AK-308", "key": "item.wpn.abc.name"},
                    "food1": {"en": "Food", "key": "item.food.food1.name"},
                },
            )
            text = path.read_text(encoding="utf-8")
            self.assertIn("// en: AK-308 | key: item.wpn.abc.name", text)
            self.assertIn("// en: Food | key: item.food.food1.name", text)
            parsed = json.loads(strip_json_comments(text))
            self.assertEqual(parsed, {"abc": "", "food1": "食物"})

    def test_three_way_translation_merge_preserves_user_edits(self):
        items = [
            {"id": "a", "en": "Alpha", "zh": "新默认", "zh_source": "exact"},
            {"id": "b", "en": "Beta", "zh": "新默认", "zh_source": "exact"},
            {"id": "c", "en": "Gamma", "zh": "新物品", "zh_source": "exact"},
            {"id": "d", "en": "Delta", "zh": "新默认", "zh_source": "exact"},
        ]
        merged, baseline, stats = merge_translation_overrides(
            items,
            {"a": "旧默认", "b": "自定义", "d": ""},
            {"a": "旧默认", "b": "旧默认", "d": "旧默认"},
        )
        self.assertEqual(merged["a"], "新默认")
        self.assertEqual(merged["b"], "自定义")
        self.assertEqual(merged["c"], "新物品")
        self.assertEqual(merged["d"], "新默认")
        self.assertEqual(baseline["a"], "新默认")
        self.assertEqual(stats, {"updated": 2, "preserved": 1, "new_items": 1})

    def test_three_way_merge_without_baseline_keeps_differing_local_names(self):
        merged, baseline, stats = merge_translation_overrides(
            [{"id": "a", "en": "Alpha", "zh": "新默认", "zh_source": "exact"}],
            {"a": "旧名称"},
            {},
        )
        self.assertEqual(merged["a"], "旧名称")
        self.assertEqual(baseline["a"], "新默认")
        self.assertEqual(stats["preserved"], 1)

    def test_full_translation_table_prefills_chinese_and_keeps_edits(self):
        items = [
            {
                "id": "abc",
                "en": "Old Gun",
                "zh": "旧枪",
                "zh_source": "exact",
            },
            {
                "id": "ak",
                "en": "AK-308",
                "zh": "AK-308",
                "zh_source": "exact",
            },
            {
                "id": "food1",
                "en": "Food",
                "zh": "Food",
                "zh_source": "fallback",
            },
        ]
        values = build_translation_overrides(
            items, {"abc": "自定义枪", "food1": "食物"}
        )
        self.assertEqual(values["abc"], "自定义枪")
        self.assertEqual(values["food1"], "食物")
        self.assertEqual(values["ak"], "")

    def test_item_index_loads_commented_overrides(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            index_path = root / "item_index.json"
            index_path.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": "abc",
                                "en": "AK-308",
                                "zh": "AK-308",
                                "cat": "weapon/rifle",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            overrides = root / "item_name_overrides.json"
            overrides.write_text(
                chr(10).join(
                    [
                        "{",
                        '  "abc": "AK-308", // en: AK-308 | key: item.wpn.abc.name',
                        "}",
                    ]
                ),
                encoding="utf-8",
            )
            index = ItemIndex(index_path, overrides_path=overrides)
            self.assertEqual(index.get("abc")["zh"], "AK-308")

    def test_command_aliases_do_not_shadow_version_check(self):
        self.assertEqual(parse_command("/sz 检查")[0], "item_db")
        self.assertEqual(parse_command("/sz 物品库检查")[0], "item_db")
        self.assertEqual(parse_command("/sz 物品库更新")[0], "item_db")
        self.assertEqual(parse_command("/sz 检查更新")[0], "check_version")


if __name__ == "__main__":
    unittest.main()
