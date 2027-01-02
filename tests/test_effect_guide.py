"""Tests for the Chinese negative-effect guide cards."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from effect_guide import (  # noqa: E402
    build_effect_usage,
    build_effect_view,
    effect_names_text,
    format_effect_text,
    resolve_effect,
)
from image_renderer import find_cjk_font, render_effect_card  # noqa: E402


class EffectGuideTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(
            (PLUGIN_ROOT / "effects.json").read_text(encoding="utf-8")
        )

    def test_resolve_chinese_and_english_aliases(self):
        cases = {
            "流血": "bleeding",
            "出血": "bleeding",
            "bleeding": "bleeding",
            "Bleed": "bleeding",
            "中毒": "poisoning",
            "poisoning": "poisoning",
            "poison": "poisoning",
            "燃烧": "burning",
            "烧伤": "burning",
            "burning": "burning",
            "burn": "burning",
            "压制": "suppression",
            "火力压制": "suppression",
            "suppression": "suppression",
            "SUPPRESS": "suppression",
        }
        for query, key in cases.items():
            resolved_key, effect = resolve_effect(self.payload, query)
            self.assertEqual(resolved_key, key, query)
            self.assertIsNotNone(effect, query)
        self.assertEqual(resolve_effect(self.payload, "不存在"), (None, None))
        names = effect_names_text(self.payload)
        self.assertIn("流血", names)
        self.assertIn("poisoning", names)
        self.assertIn("压制", names)

    def test_all_effects_have_expected_content(self):
        self.assertEqual(
            set(self.payload["effects"]),
            {"bleeding", "poisoning", "burning", "suppression"},
        )
        texts = {}
        for key, effect in self.payload["effects"].items():
            view = build_effect_view(self.payload, effect)
            texts[key] = format_effect_text(view)
        self.assertIn("总子弹抗性", texts["bleeding"])
        self.assertIn("活力", texts["bleeding"])
        self.assertIn("流血防护（Bleeding protection）", texts["bleeding"])
        self.assertIn("流血抗性（Bleeding resistance）", texts["bleeding"])
        self.assertIn("1500", texts["bleeding"])
        self.assertIn("150", texts["poisoning"])
        self.assertIn("化学伤害", texts["poisoning"])
        self.assertIn("火焰抗性", texts["burning"])
        self.assertIn("19.85", texts["burning"])
        self.assertIn("武器压制", texts["suppression"])
        self.assertIn("1.03", texts["suppression"])
        self.assertIn("142.5", texts["suppression"])

    def test_usage_lists_all_recorded_effects(self):
        text = build_effect_usage(self.payload)
        self.assertIn("目前记录 4 种可查效果", text)
        for word in ("流血", "Bleeding", "bleeding", "中毒", "Poisoning", "燃烧", "Burning", "压制", "Suppression"):
            self.assertIn(word, text)
        self.assertIn("/sz 效果 流血", text)
        self.assertIn("/sz effect poisoning", text)

    def test_render_effect_card(self):
        if not find_cjk_font():
            self.skipTest("CJK font unavailable")
        for key, effect in self.payload["effects"].items():
            view = build_effect_view(self.payload, effect)
            path = render_effect_card(view)
            self.assertIsNotNone(path, key)
            try:
                self.assertIn(f"sz_effect_{key}_", path.name)
                self.assertGreater(path.stat().st_size, 10_000)
            finally:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
