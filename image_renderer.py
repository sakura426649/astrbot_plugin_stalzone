"""Optional Pillow renderer for the text cards.

The plugin still works without Pillow or without a CJK font: the caller gets
``None`` and falls back to the plain-text card.  This keeps Docker/NapCat
deployments safe on minimal Linux images.
"""

from __future__ import annotations

import math
import os
import re
import tempfile
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

try:
    from .pda_format import parse_pda_segments, strip_pda_formatting
except ImportError:  # Direct execution / flat import fallback.
    from pda_format import parse_pda_segments, strip_pda_formatting

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
except Exception:  # pragma: no cover - Pillow is optional at runtime.
    Image = ImageDraw = ImageEnhance = ImageFilter = ImageFont = ImageOps = None  # type: ignore[assignment]

WIDTH = 960
PAD = 44
CARD_BG = "#101923"
CANVAS_BG = "#070c12"
BORDER = "#26384a"
TEXT = "#e7edf5"
MUTED = "#93a6ba"
ACCENT = "#ffb454"
GREEN = "#54d6a1"
SEP_CHARS = set("━─")
SIGNATURE_PREFIX = "Created By"
SIGNATURE_NAME = "@Sakura_Akira"
SIGNATURE = f"{SIGNATURE_PREFIX} {SIGNATURE_NAME}"
SIGNATURE_COLOR = "#e7c27d"
SIGNATURE_HEIGHT = 38
MORE_FEATURES_TIP = "更多功能：/sz help 获取菜单"
CREATOR_WATERMARK_HIDDEN = False


def set_creator_watermark_hidden(hidden: bool) -> None:
    """Toggle the bottom-right creator signature for every rendered card."""
    global CREATOR_WATERMARK_HIDDEN
    CREATOR_WATERMARK_HIDDEN = bool(hidden)


RANK_COLORS = {
    "newbie": "#53C353",
    "stalker": "#4EA8FF",
    "veteran": "#FF6FB5",
    "master": "#FF5C5C",
    "legend": "#FFD166",
}
ITEM_COLOR_MAP = {
    "RANK_NEWBIE": "#53C353",
    "RANK_STALKER": "#4EA8FF",
    "RANK_VETERAN": "#FF6FB5",
    "RANK_MASTER": "#FF5C5C",
    "RANK_LEGEND": "#FFD166",
    "DEFAULT": "#E7EDF5",
    "QUEST_ITEM": "#FFB454",
    "EXCLUSIVE": "#FF5C5C",
}
QUALITY_COLORS = {
    0: "#E7EDF5",
    1: "#53C353",
    2: "#4EA8FF",
    3: "#FF6FB5",
    4: "#FF5C5C",
    5: "#FFD166",
}


def _quality_color(quality: int | None) -> str:
    if quality is None:
        return MUTED
    return QUALITY_COLORS.get(int(quality), MUTED)
SIGNATURE_BAND = 26
_LAST_TEMP_CLEANUP = 0.0
HELP_WIDTH = 1600
HELP_HEIGHT = 1100
HELP_BACKGROUND = Path(__file__).with_name("assets") / "help_background.jpg"
BACKGROUND_DIR = Path(__file__).with_name("assets") / "backgrounds"
BACKGROUND_OPTIONS = ["default"] + [
    f"官方壁纸 {index:02d}" for index in range(1, 17)
]
_CARD_BACKGROUND = HELP_BACKGROUND
_CARD_PANEL_ALPHA = int(round(0.90 * 255))
# Representative card aspects used by the background crop preview.  Renderers
# pick the nearest aspect, so dynamic-height cards share these presets.
BACKGROUND_CROP_PROFILES = (
    {"key": "tall", "label": "竖长卡", "width": 960, "height": 1120},
    {"key": "square", "label": "方卡", "width": 960, "height": 900},
    {"key": "standard", "label": "标准卡", "width": 960, "height": 720},
    {"key": "help", "label": "帮助菜单", "width": 1600, "height": 1100},
    {"key": "watch", "label": "关注/操作卡", "width": 960, "height": 610},
    {"key": "wide", "label": "宽卡/风暴", "width": 1200, "height": 700},
)
_BACKGROUND_CROPS: dict[str, dict[str, float]] = {}
_BACKGROUND_CROPS_VERSION = 0


def background_crop_profiles() -> list[dict[str, Any]]:
    return [dict(profile) for profile in BACKGROUND_CROP_PROFILES]


def background_crops() -> dict[str, dict[str, float]]:
    return {key: dict(value) for key, value in _BACKGROUND_CROPS.items()}


def background_crop_signature() -> str:
    return str(_BACKGROUND_CROPS_VERSION)


def _nearest_background_profile(width: int, height: int) -> dict[str, Any]:
    aspect = max(0.01, float(width) / max(1, height))
    return min(
        BACKGROUND_CROP_PROFILES,
        key=lambda profile: abs(
            math.log(aspect / (profile["width"] / profile["height"]))
        ),
    )


def set_background_crops(crops: Any) -> dict[str, dict[str, float]]:
    """Sanitize and install normalized crop rectangles per card profile."""
    global _BACKGROUND_CROPS, _BACKGROUND_CROPS_VERSION
    result: dict[str, dict[str, float]] = {}
    if isinstance(crops, dict):
        for profile in BACKGROUND_CROP_PROFILES:
            key = str(profile["key"])
            raw = crops.get(key)
            if not isinstance(raw, dict):
                continue
            try:
                x = float(raw.get("x", 0.0))
                y = float(raw.get("y", 0.0))
                w = float(raw.get("w", 1.0))
                h = float(raw.get("h", 1.0))
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(value) for value in (x, y, w, h)):
                continue
            w = min(1.0, max(0.02, w))
            h = min(1.0, max(0.02, h))
            x = min(1.0 - w, max(0.0, x))
            y = min(1.0 - h, max(0.0, y))
            result[key] = {
                "x": round(x, 6),
                "y": round(y, 6),
                "w": round(w, 6),
                "h": round(h, 6),
            }
    _BACKGROUND_CROPS = result
    _BACKGROUND_CROPS_VERSION += 1
    return background_crops()


def _fit_background(base: Any, width: int, height: int) -> Any:
    """Cover-fit the background, honoring the nearest saved crop rectangle."""
    profile = _nearest_background_profile(width, height)
    crop = _BACKGROUND_CROPS.get(str(profile["key"]))
    if not crop:
        return ImageOps.fit(base, (width, height), method=Image.LANCZOS)
    source_w, source_h = base.size
    left = crop["x"] * source_w
    top = crop["y"] * source_h
    box_w = max(1.0, crop["w"] * source_w)
    box_h = max(1.0, crop["h"] * source_h)
    target_aspect = float(width) / max(1, height)
    if box_w / box_h > target_aspect:
        box_w = box_h * target_aspect
    else:
        box_h = box_w / target_aspect
    # Keep the adjusted rectangle centered on the user's chosen rectangle.
    center_x = left + crop["w"] * source_w / 2
    center_y = top + crop["h"] * source_h / 2
    left = center_x - box_w / 2
    top = center_y - box_h / 2
    left = min(max(0.0, left), max(0.0, source_w - box_w))
    top = min(max(0.0, top), max(0.0, source_h - box_h))
    box = (
        int(round(left)),
        int(round(top)),
        int(round(min(source_w, left + box_w))),
        int(round(min(source_h, top + box_h))),
    )
    if box[2] <= box[0] or box[3] <= box[1]:
        return ImageOps.fit(base, (width, height), method=Image.LANCZOS)
    return base.crop(box).resize((width, height), Image.LANCZOS)


def card_background_path() -> Path:
    return _CARD_BACKGROUND


def set_card_background(
    preset: Any = None,
    custom: Any = None,
    opacity: Any = 0.90,
) -> Path:
    """Select the shared card wallpaper and panel opacity."""
    global _CARD_BACKGROUND, _CARD_PANEL_ALPHA
    selected = HELP_BACKGROUND
    custom_text = str(custom or "").strip()
    if custom_text:
        candidate = Path(custom_text).expanduser()
        if not candidate.is_absolute():
            candidate = Path(__file__).resolve().parent / candidate
        if candidate.is_file():
            selected = candidate
    if selected == HELP_BACKGROUND:
        match = re.search(r"(\d{1,2})", str(preset or ""))
        if match:
            number = int(match.group(1))
            candidate = BACKGROUND_DIR / f"wallpaper_{number:02d}.jpg"
            if 1 <= number <= len(BACKGROUND_OPTIONS) - 1 and candidate.is_file():
                selected = candidate
    _CARD_BACKGROUND = selected
    try:
        value = float(opacity)
    except (TypeError, ValueError):
        value = 0.90
    value = min(1.0, max(0.0, value))
    _CARD_PANEL_ALPHA = int(round(value * 255))
    return selected


def card_background_stamp() -> str:
    """Cache key component for help/overlay background changes."""
    try:
        stamp = str(_CARD_BACKGROUND.stat().st_mtime_ns)
    except OSError:
        stamp = "missing"
    return (
        f"{_CARD_BACKGROUND}|{stamp}|{_CARD_PANEL_ALPHA}"
        f"|crop{_BACKGROUND_CROPS_VERSION}"
    )



CJK_FONT_NAME_HINTS = (
    "notosanssc",
    "notosanscjk",
    "notoserifsc",
    "notoserifcjk",
    "sourcehansans",
    "sourcehanserif",
    "wqy-microhei",
    "wqy-zenhei",
    "msyh",
    "simhei",
    "simsun",
    "arialuni",
    "pingfang",
    "stheiti",
    "driodsansfallback",
    "droidsansfallback",
)
CJK_FONT_SUFFIXES = {".ttf", ".ttc", ".otf"}
CJK_FONT_SEARCH_DIRS = (
    Path("/usr/share/fonts/astrbot"),
    Path("/usr/share/fonts/opentype/noto"),
    Path("/usr/share/fonts/truetype/noto"),
    Path("/usr/share/fonts/truetype/wqy"),
    Path("/usr/share/fonts/truetype/arphic"),
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path.home() / ".fonts",
)


def _is_cjk_font_name(path: Path) -> bool:
    name = path.name.casefold()
    return any(hint in name for hint in CJK_FONT_NAME_HINTS)


def _font_weight_rank(path: Path) -> int:
    """Prefer Regular/Book static faces over Light/Thin before VF fallback."""
    name = path.name.casefold()
    if any(hint in name for hint in ("regular", "book", "normal")):
        return 0
    if "medium" in name:
        return 1
    if "bold" in name:
        return 2
    if "thin" in name or "light" in name:
        return 4
    return 3


@lru_cache(maxsize=8)
def _candidate_fonts_for(explicit_env: str) -> tuple[Path, ...]:
    """Build the CJK font search list once per process.

    AstrBot ships NotoSansSC-VF.ttf under /usr/share/fonts/astrbot/ on
    Docker images, which is not one of the classic distro paths.  Keep the
    fixed paths first (cheap), then scan known font directories for CJK names.
    """
    paths: list[Path] = []
    if explicit_env:
        paths.append(Path(explicit_env))
    windir = os.getenv("WINDIR", "").strip()
    if windir:
        fonts = Path(windir) / "Fonts"
        paths.extend(
            [
                fonts / "msyh.ttc",
                fonts / "msyhbd.ttc",
                fonts / "simhei.ttf",
                fonts / "simsun.ttc",
                fonts / "arialuni.ttf",
            ]
        )
    paths.extend(
        [
            Path("/usr/share/fonts/astrbot/NotoSansSC-Regular.otf"),
            Path("/usr/share/fonts/astrbot/NotoSansSC-Regular.ttf"),
            Path("/usr/share/fonts/astrbot/NotoSansSC-Regular.ttc"),
            Path("/usr/share/fonts/astrbot/NotoSansSC-VF.ttf"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
            Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
            Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
            Path("/usr/share/fonts/truetype/arphic/uming.ttc"),
            Path("/System/Library/Fonts/PingFang.ttc"),
            Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        ]
    )
    seen = {str(path) for path in paths}
    discovered: list[Path] = []
    for directory in CJK_FONT_SEARCH_DIRS:
        try:
            if not directory.is_dir():
                continue
            for path in directory.rglob("*"):
                if path.suffix.casefold() not in CJK_FONT_SUFFIXES:
                    continue
                if not _is_cjk_font_name(path):
                    continue
                key = str(path)
                if key not in seen:
                    seen.add(key)
                    discovered.append(path)
        except OSError:
            continue
    paths.extend(
        sorted(discovered, key=lambda path: (_font_weight_rank(path), str(path)))
    )
    return tuple(paths)


def _candidate_fonts() -> list[Path]:
    return list(_candidate_fonts_for(os.getenv("STALZONE_FONT_PATH", "").strip()))


CJK_FONT_WEIGHT = 400
FONT_WEIGHT = CJK_FONT_WEIGHT
FONT_SCALE = 1.0
FONT_SCALE_MIN = 0.80
FONT_SCALE_MAX = 1.30
FONT_WEIGHT_MIN = 100
FONT_WEIGHT_MAX = 900


def font_scale() -> float:
    return FONT_SCALE


def font_weight() -> int:
    return FONT_WEIGHT


def font_settings_signature() -> str:
    return f"{FONT_SCALE:.2f}|{FONT_WEIGHT}"


def set_font_scale(value: Any) -> float:
    global FONT_SCALE
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 1.0
    FONT_SCALE = max(FONT_SCALE_MIN, min(FONT_SCALE_MAX, number))
    return FONT_SCALE


def set_font_weight(value: Any) -> int:
    global FONT_WEIGHT
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        number = CJK_FONT_WEIGHT
    FONT_WEIGHT = max(FONT_WEIGHT_MIN, min(FONT_WEIGHT_MAX, number))
    return FONT_WEIGHT


def _axis_name(value: Any) -> str:
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", "ignore").strip().casefold()
        except Exception:
            return ""
    return str(value or "").strip().casefold()


def _apply_regular_weight(font: Any) -> Any:
    """Pin variable CJK fonts to Regular (400) instead of Thin/default axes."""
    try:
        axes = font.get_variation_axes()
    except Exception:
        return font
    if not axes:
        return font
    values: list[Any] = []
    saw_weight = False
    for axis in axes:
        if not isinstance(axis, dict):
            return font
        name = _axis_name(axis.get("name"))
        default = axis.get("default", FONT_WEIGHT)
        if name in {"weight", "wght"}:
            saw_weight = True
            minimum = axis.get("minimum", FONT_WEIGHT)
            maximum = axis.get("maximum", FONT_WEIGHT)
            try:
                values.append(
                    max(float(minimum), min(float(FONT_WEIGHT), float(maximum)))
                )
            except (TypeError, ValueError):
                values.append(FONT_WEIGHT)
        else:
            values.append(default)
    if not saw_weight:
        return font
    try:
        font.set_variation_by_axes(values)
        return font
    except Exception:
        pass
    try:
        for name in font.get_variation_names():
            if _axis_name(name) in {"regular", "normal", "book"}:
                font.set_variation_by_name(name)
                return font
    except Exception:
        pass
    return font


def _load_font(path: Any, size: int | float) -> Any:
    scaled = max(1, int(round(int(size) * FONT_SCALE)))
    font = ImageFont.truetype(str(path), scaled)  # _font_loader_raw
    return _apply_regular_weight(font)


def find_cjk_font(explicit: str | None = None) -> Path | None:
    """Return a usable CJK font path, or None."""
    if ImageFont is None:
        return None
    candidates = [Path(explicit)] if explicit else []
    candidates.extend(_candidate_fonts())
    for path in candidates:
        try:
            if path.is_file():
                _load_font(str(path), 24)
                return path
        except Exception:
            continue
    return None


def _artist_font_candidates() -> list[Path]:
    paths: list[Path] = []
    explicit = os.getenv("STALZONE_SIGNATURE_FONT", "").strip()
    if explicit:
        paths.append(Path(explicit))
    paths.append(Path(__file__).with_name("assets") / "PlayfairDisplay-Italic.ttf")
    windir = os.getenv("WINDIR", "").strip()
    if windir:
        fonts = Path(windir) / "Fonts"
        paths.extend(
            [
                fonts / "Inkfree.ttf",
                fonts / "Gabriola.ttf",
                fonts / "BRUSHSCI.TTF",
                fonts / "FRSCRIPT.TTF",
                fonts / "LHANDW.TTF",
                fonts / "SCRIPTBL.TTF",
                fonts / "georgiai.ttf",
                fonts / "timesi.ttf",
            ]
        )
    paths.extend(
        [
            Path("/System/Library/Fonts/Supplemental/Snell Roundhand.ttc"),
            Path("/System/Library/Fonts/Supplemental/Zapfino.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
            Path("/usr/share/fonts/type1/urw-base35/Z003-MediumItalic.t1"),
        ]
    )
    return paths


FACTION_ICONS = {
    "freedom": "freedom.png",
    "rise": "freedom.png",
    "duty": "duty.png",
    "frontier": "duty.png",
    "merc": "mercenaries.png",
    "mercenary": "mercenaries.png",
    "mercenaries": "mercenaries.png",
    "covenant": "covenant.png",
    "stalker": "stalkers.png",
    "stalkers": "stalkers.png",
    "loners": "stalkers.png",
    "bandit": "bandits.png",
    "bandits": "bandits.png",
}


def faction_icon_path(faction: str | None) -> Path | None:
    name = str(faction or "").strip().lower()
    filename = FACTION_ICONS.get(name)
    if not filename:
        return None
    path = Path(__file__).with_name("assets") / "factions" / filename
    return path if path.is_file() else None


def find_mono_font(font_path: str | Path | None = None) -> Path | None:
    """Return a usable monospace font for PDA ASCII art."""
    if ImageFont is None:
        return None
    candidates: list[Path] = []
    explicit = os.getenv("STALZONE_MONO_FONT", "").strip()
    if explicit:
        candidates.append(Path(explicit))
    windir = os.getenv("WINDIR", "").strip()
    if windir:
        fonts = Path(windir) / "Fonts"
        candidates.extend(
            [
                fonts / "consola.ttf",
                fonts / "cour.ttf",
                fonts / "lucon.ttf",
            ]
        )
    candidates.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansMono-Regular.ttf"),
            Path("/System/Library/Fonts/Menlo.ttc"),
        ]
    )
    for candidate in candidates:
        try:
            if candidate.is_file():
                _load_font(str(candidate), 12)
                return candidate
        except Exception:
            continue
    return find_cjk_font(str(font_path) if font_path else None)


def find_cjk_mono_font(font_path: str | Path | None = None) -> Path | None:
    """Return a font that can render CJK while keeping art rows stable."""
    if ImageFont is None:
        return None
    candidates: list[Path] = []
    explicit = os.getenv("STALZONE_CJK_MONO_FONT", "").strip()
    if explicit:
        candidates.append(Path(explicit))
    windir = os.getenv("WINDIR", "").strip()
    if windir:
        fonts = Path(windir) / "Fonts"
        candidates.extend(
            [
                fonts / "simsun.ttc",
                fonts / "simhei.ttf",
                fonts / "msyh.ttc",
            ]
        )
    candidates.extend(
        [
            Path("/usr/share/fonts/opentype/noto/NotoSansMonoCJK-Regular.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
            Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        ]
    )
    for candidate in candidates:
        try:
            if candidate.is_file():
                _load_font(str(candidate), 13)
                return candidate
        except Exception:
            continue
    return find_cjk_font(str(font_path) if font_path else None)


def _find_artist_font(font_path: str | Path | None = None) -> Path | None:
    if ImageFont is None:
        return None
    for path in _artist_font_candidates():
        try:
            if path.is_file():
                _load_font(str(path), 24)
                return path
        except Exception:
            continue
    return find_cjk_font(str(font_path) if font_path else None)


ARTIFACT_GOOD_POSITIVE = {
    "生命",
    "健康",
    "耐力",
    "耐力恢复",
    "耐力再生",
    "生命恢复",
    "生命再生",
    "治疗效率",
    "周期性治疗",
    "即时治疗",
    "移动速度",
    "奔跑速度",
    "速度",
    "瞄准速度",
    "瞄准时移动速度",
    "拔枪速度",
    "负重",
    "稳定性",
    "稳定化",
    "伤害",
    "最低伤害",
    "最高伤害",
    "攻击速度",
    "射速",
    "弹匣容量",
    "附加弹匣容量",
    "最大射程",
    "射程",
    "最大伤害距离",
    "最小伤害距离",
    "武器攻击距离",
    "被动范围",
    "主动范围",
    "耐久",
    "最大耐久",
    "状态",
    "人体工学",
    "效率",
    "容量",
    "伤害吸收",
    "内部防护",
    "穿透",
    "穿甲",
    "护甲板穿透",
    "停止作用",
    "减伤",
    "对变异体伤害",
    "四肢伤害倍率",
    "对建筑伤害",
    "爆炸伤害",
    "寒冷伤害",
    "撕裂伤害",
    "化学伤害",
    "电伤害",
    "火焰伤害",
    "绝对伤害",
    "中心伤害",
    "伤害范围",
    "活动收益",
    "子弹防护",
    "爆炸防护",
    "撕裂防护",
    "流血防护",
    "精神辐射防护",
    "辐射防护",
    "高温防护",
    "生物感染防护",
    "防寒",
    "防毒",
    "火抗性",
    "化学抗性",
    "电抗性",
    "撕裂反应",
    "燃烧反应",
    "电反应",
    "化学灼烧反应",
}
ARTIFACT_GOOD_NEGATIVE = {
    "辐射",
    "精神辐射",
    "生物感染",
    "流血",
    "中毒",
    "温度",
    "寒冷",
    "燃烧",
    "重量",
    "后坐力",
    "水平后坐力",
    "垂直后坐力",
    "后坐力增长",
    "晃动",
    "散布",
    "腰射散布",
    "换弹时间",
    "战术换弹时间",
    "完整换弹",
    "单发装填",
    "瞄准时间",
    "拔枪时间",
}
STAT_GREEN = "#6FE0A8"
STAT_RED = "#FF6B6B"


def _stat_direction(label: str) -> int:
    value = re.sub(r"（附加[^）]*）$", "", str(label or "")).strip()
    if value in ARTIFACT_GOOD_POSITIVE:
        return 1
    if value in ARTIFACT_GOOD_NEGATIVE:
        return -1
    return 0


def _artifact_label_color(direction: int, value: str) -> str:
    if direction == 0:
        return MUTED
    signs: list[int] = []
    for match in re.finditer(r"[+-]?\d(?:[\d.,]*\d)?\s*%?", value):
        token = match.group()
        numeric = float(re.sub(r"[^0-9.]", "", token) or 0)
        if numeric:
            signs.append(-1 if token.startswith("-") else 1)
    if not signs:
        return MUTED
    if all(sign == direction for sign in signs):
        return STAT_GREEN
    if all(sign == -direction for sign in signs):
        return STAT_RED
    return TEXT


def _draw_artifact_stat_line(
    draw: Any, x: int, y: int, line: str, font: Any
) -> None:
    label, sep, value = line.partition("：")
    if not sep:
        draw.text((x, y), line, font=font, fill=TEXT)
        return
    direction = _stat_direction(label)
    label_fill = _artifact_label_color(direction, value)
    draw.text((x, y), label + "：", font=font, fill=label_fill)
    cursor = int(x + draw.textlength(label + "：", font=font))
    last = 0
    for match in re.finditer(r"[+-]?\d(?:[\d.,]*\d)?\s*%?", value):
        if match.start() > last:
            draw.text((cursor, y), value[last : match.start()], font=font, fill=TEXT)
            cursor += int(draw.textlength(value[last : match.start()], font=font))
        token = match.group()
        numeric = float(re.sub(r"[^0-9.]", "", token) or 0)
        sign = -1 if token.startswith("-") else 1
        if direction == 0 or numeric == 0:
            fill = TEXT
        elif sign == direction:
            fill = STAT_GREEN
        else:
            fill = STAT_RED
        draw.text((cursor, y), token, font=font, fill=fill)
        cursor += int(draw.textlength(token, font=font))
        last = match.end()
    if last < len(value):
        draw.text((cursor, y), value[last:], font=font, fill=TEXT)


def _wrap(text: str, font: Any, max_width: int) -> list[str]:
    if not text:
        return [""]
    # Preserve indentation for detail rows, then wrap by character.  This is
    # reliable for mixed Chinese/English and avoids breaking Cyrillic names.
    indent = text[: len(text) - len(text.lstrip(" "))]
    body = text[len(indent) :]
    lines: list[str] = []
    current = indent
    for char in body:
        candidate = current + char
        if ImageDraw is not None:
            width = font.getlength(candidate)
        else:  # pragma: no cover
            width = len(candidate) * 12
        if width <= max_width or current.strip() == "":
            current = candidate
        else:
            lines.append(current.rstrip())
            current = indent + char
    if current.strip() or not lines:
        lines.append(current.rstrip())
    return lines


def _remove_old_files(directory: Path, max_age_seconds: int = 86400) -> None:
    global _LAST_TEMP_CLEANUP
    now = time.time()
    # Rendering can happen several times per minute; scanning the temp folder
    # on every render is wasteful once it contains many old cards.
    if now - _LAST_TEMP_CLEANUP < 3600:
        return
    _LAST_TEMP_CLEANUP = now
    try:
        for path in directory.glob("*.png"):
            if now - path.stat().st_mtime > max_age_seconds:
                path.unlink(missing_ok=True)
    except OSError:
        pass


def _normalize_icon(icon: Any, size: int) -> Any:
    """Scale an RGBA icon to fill a square box without distorting it."""
    icon = icon.convert("RGBA")
    icon.thumbnail((size, size), Image.LANCZOS)
    if icon.width < size or icon.height < size:
        scale = min(size / icon.width, size / icon.height)
        if scale > 1:
            icon = icon.resize(
                (
                    max(1, round(icon.width * scale)),
                    max(1, round(icon.height * scale)),
                ),
                Image.LANCZOS,
            )
    return icon


@lru_cache(maxsize=128)
def _normalized_icon_cached(path: str, stamp_ns: int, size: int) -> Any:
    return _normalize_icon(Image.open(path), size)


def _load_normalized_icon(icon_path: str | Path, size: int) -> Any:
    path = Path(icon_path)
    return _normalized_icon_cached(str(path), path.stat().st_mtime_ns, size)


def _paste_corner_icon(
    image: Any,
    icon_path: str | Path | None,
    width: int,
    size: int = 124,
    *,
    pad: int = PAD,
    top: int = PAD - 4,
) -> bool:
    """Draw the top-right item icon in a consistent frame."""
    if image is None or icon_path is None or Image is None:
        return False
    try:
        icon = _load_normalized_icon(icon_path, size)
        left = width - pad - size + (size - icon.width) // 2
        icon_top = top + (size - icon.height) // 2
        image.paste(icon, (left, icon_top), icon)
        return True
    except Exception:
        return False


def _draw_candidate_icon(
    canvas: Any,
    icon_path: str,
    left: int,
    top: int,
    size: int,
) -> bool:
    """Draw a candidate icon with a neutral rim glow for dark artwork."""
    if canvas is None or Image is None:
        return False
    try:
        icon = _load_normalized_icon(icon_path, size)
        if ImageEnhance is not None:
            alpha = icon.getchannel("A")
            rgb = ImageEnhance.Brightness(icon.convert("RGB")).enhance(1.12)
            rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
            rgb = rgb.point(lambda value: int(255 * ((value / 255) ** 0.76)))
            icon = rgb.convert("RGBA")
            icon.putalpha(alpha)
        if ImageFilter is not None:
            pad = 7
            glow = Image.new(
                "RGBA", (size + pad * 2, size + pad * 2), (0, 0, 0, 0)
            )
            silhouette = Image.new("RGBA", icon.size, (190, 200, 212, 0))
            silhouette.putalpha(icon.getchannel("A"))
            glow.alpha_composite(silhouette, (pad, pad))
            glow = glow.filter(ImageFilter.GaussianBlur(5))
            glow.putalpha(
                glow.getchannel("A").point(lambda value: int(value * 0.42))
            )
            canvas.alpha_composite(glow, (left - pad, top - pad))
        canvas.alpha_composite(icon, (left, top))
        return True
    except Exception:
        return False


def _draw_candidate_icon_frame(
    canvas: Any, draw: Any, left: int, top: int, size: int
) -> None:
    """Subtle neutral gradient behind a candidate icon."""
    gradient = Image.new("RGBA", (1, size))
    for offset in range(size):
        ratio = offset / max(1, size - 1)
        gradient.putpixel(
            (0, offset),
            (
                int(32 - 17 * ratio),
                int(45 - 22 * ratio),
                int(60 - 27 * ratio),
                235,
            ),
        )
    gradient = gradient.resize((size, size))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=12, fill=255
    )
    canvas.paste(gradient, (left, top), mask)
    draw.rounded_rectangle(
        (left, top, left + size, top + size),
        radius=12,
        outline=(105, 130, 155, 90),
        width=1,
    )


@lru_cache(maxsize=6)
def _background_base(
    path: str, stamp_ns: int, width: int, height: int, crops_version: int = 0
) -> Any:
    """Resize/brighten/blur a wallpaper once per card size.

    Auction cards are rendered repeatedly at the same few heights; avoiding
    a fresh LANCZOS fit and Gaussian blur on every query removes the largest
    fixed cost in image output.  ``stamp_ns`` keeps the cache honest when the
    user swaps a custom background file, and ``crops_version`` does the same
    when the crop preview saves new rectangles.
    """
    base = Image.open(path).convert("RGB")
    base = _fit_background(base, width, height)
    base = ImageEnhance.Brightness(base).enhance(0.48)
    return base.filter(ImageFilter.GaussianBlur(1.4))


def _card_canvas(width: int, height: int, *, alpha: int = 232) -> Any:
    """Dark, wallpaper-backed canvas with a readable translucent card."""
    if Image is None or ImageDraw is None:
        return None
    try:
        background = _CARD_BACKGROUND
        if not background.is_file():
            background = HELP_BACKGROUND
        if (
            ImageEnhance is None
            or ImageFilter is None
            or ImageOps is None
            or not background.is_file()
        ):
            raise OSError("background unavailable")
        base = _background_base(
            str(background),
            background.stat().st_mtime_ns,
            width,
            height,
            _BACKGROUND_CROPS_VERSION,
        )
        canvas = base.convert("RGBA")
    except Exception:
        canvas = Image.new("RGBA", (width, height), (16, 25, 35, 255))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, width, height), fill=(3, 7, 12, 35))
    panel_alpha = (
        _CARD_PANEL_ALPHA if _CARD_PANEL_ALPHA is not None else alpha
    )
    draw.rounded_rectangle(
        (12, 12, width - 12, height - 12),
        radius=26,
        fill=(10, 17, 26, panel_alpha),
        outline=(100, 122, 146, 70),
        width=2,
    )
    return Image.alpha_composite(canvas, overlay)


def render_text_card(
    text: str,
    *,
    font_path: str | None = None,
    width: int = WIDTH,
    icon_path: str | Path | None = None,
    item_meta: dict[str, Any] | None = None,
) -> Path | None:
    """Render a card-like text block to a PNG in the system temp directory."""
    if Image is None or ImageDraw is None or ImageFont is None:
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None

    try:
        title_font = _load_font(str(path), 34)
        subtitle_font = _load_font(str(path), 20)
        section_font = _load_font(str(path), 24)
        body_font = _load_font(str(path), 20)
        footer_font = _load_font(str(path), 16)
        item_name_font = _load_font(str(path), 30)
    except Exception:
        return None

    raw_lines = text.splitlines()
    # Drop the leading/trailing separators; the renderer draws its own rules.
    while raw_lines and raw_lines[0].strip() and set(raw_lines[0].strip()) <= SEP_CHARS:
        raw_lines.pop(0)
    while raw_lines and raw_lines[-1].strip() and set(raw_lines[-1].strip()) <= SEP_CHARS:
        raw_lines.pop()

    content_width = width - PAD * 2
    blocks: list[tuple[str, str, Any, str, int]] = []
    # (kind, text, font, color, gap_before)

    # First line = title, following lines before a separator = subtitle.
    title = ""
    subtitle: list[str] = []
    body_start = 0
    for index, line in enumerate(raw_lines):
        stripped = line.strip()
        if not stripped:
            continue
        if set(stripped) <= SEP_CHARS:
            body_start = index + 1
            break
        if not title:
            title = stripped
        else:
            subtitle.append(stripped)
    if not title:
        title = "STALZONE"
    blocks.append(("title", title, title_font, TEXT, 0))
    if item_meta:
        blocks.append(("spacer", "", body_font, TEXT, 60))
    else:
        for line in subtitle:
            blocks.append(("subtitle", line, subtitle_font, MUTED, 4))
    blocks.append(("rule", "", body_font, BORDER, 18))

    footer_start = len(raw_lines)
    for index in range(len(raw_lines) - 1, body_start - 1, -1):
        stripped = raw_lines[index].strip()
        if stripped and set(stripped) <= SEP_CHARS:
            footer_start = index
            break

    for index in range(body_start, footer_start):
        line = raw_lines[index].rstrip()
        stripped = line.strip()
        if not stripped:
            blocks.append(("gap", "", body_font, TEXT, 8))
            continue
        if set(stripped) <= SEP_CHARS:
            blocks.append(("rule", "", body_font, BORDER, 14))
            continue
        if stripped.startswith(("▸", "◆", "●")):
            blocks.append(("section", stripped, section_font, ACCENT, 18))
            continue
        for wrapped in _wrap(line, body_font, content_width):
            blocks.append(("body", wrapped, body_font, TEXT, 3))

    footer = [line.strip() for line in raw_lines[footer_start:] if line.strip()]
    if footer:
        blocks.append(("rule", "", body_font, BORDER, 18))
        for line in footer:
            if set(line) <= SEP_CHARS:
                continue
            for wrapped in _wrap(line, footer_font, content_width):
                blocks.append(("footer", wrapped, footer_font, MUTED, 3))

    # Measure height. The signature sits immediately below the final content
    # line instead of being pinned to the bottom of a fixed-height card.
    height = PAD
    for kind, line, font, _color, gap in blocks:
        height += gap
        if kind == "rule":
            height += 2
        elif kind == "gap":
            height += 6
        elif kind == "spacer":
            pass  # the spacer gap was already added above
        else:
            bbox = font.getbbox(line or "Ag")
            height += bbox[3] - bbox[1] + 6
    content_height = height
    height = max(240, content_height + 8 + SIGNATURE_HEIGHT + 18)

    image = _card_canvas(width, height, alpha=214)
    if image is None:
        return None
    draw = ImageDraw.Draw(image)
    # Accent bar next to the title.
    draw.rounded_rectangle((PAD, PAD + 4, PAD + 7, PAD + 44), radius=3, fill=ACCENT)

    _paste_corner_icon(image, icon_path, width, 124)

    y = PAD
    left = PAD + 26 if title else PAD
    for kind, line, font, color, gap in blocks:
        y += gap
        if kind == "rule":
            draw.line((PAD, y, width - PAD, y), fill=color, width=1)
            y += 2
            continue
        if kind == "gap":
            y += 6
            continue
        if kind == "spacer":
            continue
        if kind == "title":
            draw.text((left, y), line, font=font, fill=color)
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6
        elif (
            kind == "body"
            and item_meta
            and str(item_meta.get("cat") or "").startswith(("artefact", "attachment"))
            and "：" in line
            and re.search(r"[+-]\s*\d", line)
            and not line.startswith(("ID：", "类别：", "等级：", "距离衰减："))
        ):
            _draw_artifact_stat_line(draw, PAD, y, line, font)
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6
        elif (
            kind == "body"
            and item_meta
            and line.startswith(("显示名称：", "英文名：", "物品 ID：", "别名："))
        ):
            label, _, value = line.partition("：")
            draw.text((PAD, y), label + "：", font=font, fill=MUTED)
            value_color = TEXT
            if label == "显示名称":
                value_color = item_color(item_meta) or TEXT
            elif label == "别名":
                value_color = ACCENT
            elif label == "物品 ID":
                value_color = "#AFC3D1"
            draw.text(
                (PAD + draw.textlength(label + "：", font=font), y),
                value,
                font=font,
                fill=value_color,
            )
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6
        elif kind == "body" and line.startswith("等级："):
            rank = line[len("等级：") :].strip()
            colored = rank_color(rank)
            if colored:
                prefix = "等级："
                draw.text((PAD, y), prefix, font=font, fill=TEXT)
                draw.text(
                    (PAD + draw.textlength(prefix, font=font), y),
                    rank,
                    font=font,
                    fill=colored,
                )
            else:
                draw.text((PAD, y), line, font=font, fill=color)
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6
        elif kind == "body" and (
            line.startswith("不用超载：") or line.startswith("使用超载：")
        ):
            match = re.match(
                r"^(不用超载|使用超载)：(.*?) → (\d+)(（\+\d+级）)$", line
            )
            if match:
                prefix = f"{match.group(1)}：{match.group(2)} → "
                level = match.group(3)
                suffix = match.group(4)
                draw.text((PAD, y), prefix, font=font, fill=TEXT)
                level_x = PAD + draw.textlength(prefix, font=font)
                draw.text((level_x, y), level, font=font, fill="#FFD166")
                draw.text(
                    (level_x + draw.textlength(level, font=font), y),
                    suffix,
                    font=font,
                    fill="#6FE0A8",
                )
            else:
                draw.text((PAD, y), line, font=font, fill=color)
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6
        else:
            draw.text((PAD, y), line, font=font, fill=color)
            bbox = font.getbbox(line or "Ag")
            y += bbox[3] - bbox[1] + 6

    if item_meta:
        meta = item_meta if isinstance(item_meta, dict) else {}
        en = str(meta.get("en") or "").strip()
        zh = str(meta.get("zh") or "").strip()
        if not en:
            en = zh or str(meta.get("id") or "未知物品")
        show_zh = bool(zh and zh.casefold() != en.casefold())
        name_color = item_color(meta)
        name_y = PAD + 52
        name_width = width - left - PAD
        name = f"{en} ({zh})" if show_zh else en
        fitted = _fit_text(draw, name, item_name_font, name_width)
        draw.text((left, name_y), fitted, font=item_name_font, fill=name_color)

    _draw_signature(draw, width, y + 8, font_path, footer_font, max_bottom=height)

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        image.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_notice_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1100,
) -> Path | None:
    """Render the selected N2 banner-style not-found card."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None
    display_path = _find_display_font(font_path) or path
    mono_path = find_mono_font(path)
    try:
        eyebrow_font = _load_font(str(mono_path or path), 13)
        header_region_font = _load_font(str(path), 13)
        headline_font = _load_font(str(display_path), 40)
        meta_font = _load_font(str(path), 15)
        section_font = _load_font(str(path), 14)
        note_font = _load_font(str(path), 20)
        hint_font = _load_font(str(path), 13)
        footer_font = _load_font(str(path), 13)
    except Exception:
        return None

    kind = str(view.get("kind_label") or "数据").strip()
    query = str(view.get("query") or "").strip() or "未知"
    region = str(view.get("region") or "").strip().upper()
    now = str(view.get("now") or "").strip()
    note = str(view.get("note") or "").strip() or "请检查查询内容后重试。"
    accent = str(view.get("accent") or ACCENT)
    is_error = bool(view.get("error"))
    footer_text = str(view.get("footer") or "STALZONE · 查询结果")

    headline_labels = {
        "玩家": "没有找到这个玩家",
        "物品": "没有找到这个物品",
        "拍卖": "没有找到相关拍卖",
        "战队": "没有找到这个战队",
        "平衡调整": "没有找到相关调整",
    }
    headline = str(
        view.get("headline")
        or headline_labels.get(kind, "没有找到相关信息")
    )
    hints = {
        "玩家": "可尝试切换区服、检查角色名拼写，或直接提供 UUID。",
        "物品": "可尝试更短的关键词、检查物品 ID，或先查看候选。",
        "拍卖": "可尝试切换区服、检查物品名/ID，或先查看候选。",
        "战队": "可尝试切换区服、检查战队名/标签，或直接提供 UUID。",
        "平衡调整": "可尝试检查物品名/ID，或先确认物品是否存在。",
    }
    hint = str(
        view.get("hint") or hints.get(kind, "可尝试检查查询内容后重试。")
    )

    query_max_w = min(640, width - 2 * PAD - 150)
    query_size = 56
    query_font = _load_font(str(display_path), query_size)
    query_lines = _wrap(query, query_font, query_max_w)
    while len(query_lines) > 2 and query_size > 38:
        query_size -= 2
        query_font = _load_font(str(display_path), query_size)
        query_lines = _wrap(query, query_font, query_max_w)
    if len(query_lines) > 3:
        query_lines = query_lines[:3]
    query_line_h = max(58, query_size + 16)

    query_y = 150
    query_bottom = query_y + len(query_lines) * query_line_h
    meta_y = query_bottom + 20
    divider_y = meta_y + 42
    note_title_y = divider_y + 26
    note_lines = _wrap(note, note_font, width - 2 * PAD)[:3]
    note_y = note_title_y + 30
    hint_lines = _wrap(hint, hint_font, width - 2 * PAD)[:2]
    hint_y = note_y + len(note_lines) * 29 + 16
    content_bottom = hint_y + len(hint_lines) * 18 + 30
    footer_y = max(430, content_bottom + 24)
    height = footer_y + 82

    canvas = _card_canvas(width, height, alpha=238)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    # Large, deliberately low-contrast watermark.
    if is_error:
        draw.text(
            (width - PAD, 76),
            str(view.get("watermark") or "RETRY"),
            font=_load_font(str(display_path), 130),
            fill="#16222E",
            anchor="ra",
        )
    else:
        watermark = str(view.get("watermark") or "404")
        if watermark == "404":
            draw.text(
                (width - 404, 84),
                watermark,
                font=_load_font(str(display_path), 190),
                fill="#16222E",
            )
        else:
            draw.text(
                (width - PAD, 84),
                watermark,
                font=_load_font(str(display_path), 120),
                fill="#16222E",
                anchor="ra",
            )
    draw.text(
        (PAD, 32),
        str(
            view.get("eyebrow")
            or ("STALZONE / SERVICE NOTICE" if is_error else "STALZONE / QUERY RESULT")
        ),
        font=eyebrow_font,
        fill=accent,
    )
    draw.text(
        (width - PAD, 32),
        f"{region} · RESULT" if region else "RESULT",
        font=header_region_font, fill=MUTED, anchor="ra",
    )
    draw.text((PAD, 94), headline, font=headline_font, fill=TEXT)
    qy = query_y
    for line in query_lines:
        draw.text((PAD, qy), line, font=query_font, fill=accent)
        qy += query_line_h

    meta_parts = [kind]
    if region:
        meta_parts.append(region)
    if now:
        meta_parts.append(f"{now} UTC+8")
    draw.text((PAD + 2, meta_y), " · ".join(meta_parts), font=meta_font, fill=MUTED)
    draw.line((PAD, divider_y, width - PAD, divider_y), fill=(90, 110, 130, 70), width=1)

    draw.text((PAD, note_title_y), "建议 / RECOMMENDATION", font=section_font, fill=accent)
    ny = note_y
    for line in note_lines:
        draw.text((PAD, ny), line, font=note_font, fill=TEXT)
        ny += 29
    hy = hint_y
    for line in hint_lines:
        draw.text((PAD, hy), line, font=hint_font, fill=MUTED)
        hy += 18
    draw.text(
        (PAD, hy + 6), "插件状态：/sz diag 或 /sz 状态",
        font=hint_font, fill="#71889A",
    )

    draw.line((PAD, footer_y, width - PAD, footer_y), fill=(90, 110, 130, 65), width=1)
    draw.text((PAD, footer_y + 12), footer_text, font=footer_font, fill=MUTED)
    _draw_signature(
        draw, width, height - 50, path, footer_font, max_bottom=height,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_notice_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


USAGE_TITLE_COLOR = "#F2F6FB"
USAGE_BODY_COLOR = "#C6D3E2"
USAGE_OPTIONAL_COLOR = "#7FC4FF"
USAGE_COMMAND_COLOR = "#54D6A1"
USAGE_TERMINAL_BG = (4, 8, 13, 208)

_USAGE_SECTION_RE = re.compile(
    r"^(用法|别名|说明|参数|权限|示例|提示)\s*[：:]\s*(.*)$"
)
_USAGE_SYNTAX_TOKEN_RE = re.compile(r"<[^>]*>|\[[^\]]*\]|/sz|或|\s+|.", re.S)
_USAGE_SYNTAX_COLOR_RE = re.compile(r"(<[^>]*>|\[[^\]]*\]|/sz|或)")


def _usage_sections(text: str) -> list[tuple[str, list[str]]]:
    """Split a USAGE block into (section, values) pairs."""
    sections: list[tuple[str, list[str]]] = []
    values: list[str] | None = None
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = _USAGE_SECTION_RE.match(line)
        if match:
            values = [match.group(2).strip()] if match.group(2).strip() else []
            sections.append((match.group(1), values))
        elif values is not None:
            values.append(line)
    return sections


def _usage_param_row(line: str) -> tuple[str, str]:
    parts = re.split(r"\s{2,}", str(line).strip(), maxsplit=1)
    if len(parts) == 2 and parts[0].strip():
        return parts[0].strip(), parts[1].strip()
    return "", str(line).strip()


def _wrap_syntax(text: str, font: Any, max_width: int) -> list[str]:
    """Wrap a syntax line without breaking <required> or [optional] tokens."""
    tokens = _USAGE_SYNTAX_TOKEN_RE.findall(str(text or ""))
    lines: list[str] = []
    current = ""
    for token in tokens:
        if token.isspace():
            if current:
                current += token
            continue
        candidate = current + token
        if not current or font.getlength(candidate) <= max_width:
            current = candidate
        else:
            lines.append(current.rstrip())
            current = token
    if current.strip():
        lines.append(current.rstrip())
    return lines or [""]


def _draw_usage_syntax(
    draw: Any,
    x: int,
    y: int,
    text: str,
    font: Any,
    accent: str,
) -> int:
    """Draw one syntax line with colored placeholders; returns the end x."""
    cursor = float(x)
    for part in _USAGE_SYNTAX_COLOR_RE.split(str(text or "")):
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            color = accent
        elif part.startswith("[") and part.endswith("]"):
            color = USAGE_OPTIONAL_COLOR
        elif part == "/sz":
            color = USAGE_COMMAND_COLOR
        elif part == "或":
            color = MUTED
        else:
            color = USAGE_TITLE_COLOR
        draw.text((cursor, y), part, font=font, fill=color)
        cursor += float(draw.textlength(part, font=font))
    return int(cursor)


def _draw_usage_label(
    draw: Any,
    x: int,
    y: int,
    zh: str,
    en: str,
    zh_font: Any,
    en_font: Any,
    accent: str,
) -> None:
    draw.text((x, y), zh, font=zh_font, fill=accent)
    draw.text(
        (x + draw.textlength(zh, font=zh_font) + 10, y + 3),
        en,
        font=en_font,
        fill="#71889A",
    )


def _blend_rgb(
    color: str,
    alpha: float,
    base: tuple[int, int, int] = (9, 15, 23),
) -> tuple[int, int, int]:
    """Blend a hex color onto an opaque base for direct RGBA drawing.

    ImageDraw writes alpha values verbatim on an RGBA canvas, so translucent
    fills become fully opaque again after ``convert("RGB")``. Pre-blending
    keeps the permission strip and row bands soft.
    """
    value = str(color or "").lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    try:
        target = [int(value[index : index + 2], 16) for index in (0, 2, 4)]
    except (ValueError, StopIteration):
        target = [255, 180, 84]
    ratio = max(0.0, min(1.0, float(alpha)))
    return tuple(
        int(round(base[index] * (1.0 - ratio) + target[index] * ratio))
        for index in range(3)
    )


def render_usage_card(
    text: str,
    *,
    title: str = "指令说明",
    code: str = "COMMAND",
    accent: str = ACCENT,
    font_path: str | None = None,
    width: int = 1080,
    output: str | Path | None = None,
) -> Path | None:
    """Render a USAGE block as a dark command-guide card."""
    if Image is None or ImageDraw is None or ImageFont is None:
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_path = _find_display_font(font_path) or font_file
    mono_path = find_mono_font(font_path) or font_file
    try:
        title_font = _load_font(str(display_path), 42)
        watermark_font = _load_font(str(display_path), 62)
        eyebrow_font = _load_font(str(mono_path), 13)
        subtitle_font = _load_font(str(font_file), 16)
        label_font = _load_font(str(font_file), 16)
        label_en_font = _load_font(str(mono_path), 11)
        syntax_font = _load_font(str(font_file), 25)
        alias_font = _load_font(str(font_file), 17)
        body_font = _load_font(str(font_file), 20)
        param_name_font = _load_font(str(font_file), 19)
        param_desc_font = _load_font(str(font_file), 19)
        permission_font = _load_font(str(font_file), 17)
        example_font = _load_font(str(font_file), 21)
        small_font = _load_font(str(font_file), 14)
        tiny_font = _load_font(str(font_file), 12)
        footer_font = _load_font(str(font_file), 15)
    except Exception:
        return None

    pad = 56
    content_w = width - pad * 2
    sections = _usage_sections(text)
    if not sections:
        sections = [("说明", [str(text or "")])]

    layout: list[dict[str, Any]] = []
    syntax_lines: list[str] = []
    alias_lines: list[str] = []
    for name, values in sections:
        if name == "用法":
            for value in values:
                syntax_lines.extend(
                    _wrap_syntax(value, syntax_font, content_w - 74)
                )
        elif name == "别名":
            for value in values:
                alias_lines.extend(
                    _wrap_syntax(value, alias_font, content_w - 148)
                )
    if syntax_lines:
        syntax_h = 22 + len(syntax_lines) * 34 + 22
        if alias_lines:
            syntax_h += 10 + len(alias_lines) * 26
        layout.append(
            {
                "kind": "syntax",
                "lines": syntax_lines,
                "aliases": alias_lines,
                "h": 24 + syntax_h,
            }
        )

    for name, values in sections:
        if name in {"用法", "别名"}:
            continue
        if name in {"说明", "提示"}:
            lines: list[str] = []
            for value in values:
                lines.extend(_wrap(value, body_font, content_w))
            layout.append(
                {
                    "kind": "text",
                    "name": name,
                    "lines": lines,
                    "h": 34 + len(lines) * 29,
                }
            )
        elif name == "参数":
            rows = [_usage_param_row(value) for value in values if value]
            name_widths = [
                param_name_font.getlength(row[0]) for row in rows if row[0]
            ]
            name_col = min(
                max(120, max(name_widths) + 48) if name_widths else 0,
                content_w - 250,
            )
            measured = []
            for param_name, desc in rows:
                desc_w = content_w - (name_col + 22 if param_name else 22) - 10
                desc_lines = _wrap(desc, param_desc_font, max(120, desc_w))
                row_h = max(42, len(desc_lines) * 27 + 14)
                measured.append((param_name, desc_lines, row_h))
            layout.append(
                {
                    "kind": "params",
                    "rows": measured,
                    "name_col": name_col,
                    "h": 34 + sum(row[2] for row in measured),
                }
            )
        elif name == "权限":
            lines = []
            for value in values:
                lines.extend(_wrap(value, permission_font, content_w - 48))
            layout.append(
                {
                    "kind": "permission",
                    "lines": lines,
                    "h": 34 + 22 + len(lines) * 25,
                }
            )
        elif name == "示例":
            example_lines: list[str] = []
            for value in values:
                example_lines.extend(
                    _wrap_syntax(value, example_font, content_w - 96)
                )
            layout.append(
                {
                    "kind": "examples",
                    "lines": example_lines,
                    "h": 34 + 36 + 16 + len(example_lines) * 32 + 16,
                }
            )

    if not layout:
        return None

    top = 206
    cursor_y = top
    for block in layout:
        cursor_y += int(block["h"]) + 30
    content_bottom = cursor_y - 30
    footer_y = content_bottom + 26
    height = max(560, footer_y + SIGNATURE_HEIGHT + 30)

    canvas = _card_canvas(width, height, alpha=238)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    # Header: eyebrow, oversized command code watermark, title and subtitle.
    draw.text((pad, 32), "STALZONE / COMMAND GUIDE", font=eyebrow_font, fill=accent)
    draw.text(
        (width - pad, 38),
        code,
        font=watermark_font,
        fill="#16222E",
        anchor="ra",
    )
    draw.rounded_rectangle((pad, 88, pad + 6, 142), radius=3, fill=accent)
    draw.text((pad + 24, 82), title, font=title_font, fill=USAGE_TITLE_COLOR)
    _draw_usage_syntax(
        draw,
        pad + 25,
        140,
        "参数中 <必填> 高亮、[可选] 标记 · 示例可直接发送",
        subtitle_font,
        accent,
    )
    draw.line((pad, 178, width - pad, 178), fill="#2A3A4A", width=1)

    y = top
    for block in layout:
        kind = block["kind"]
        if kind == "syntax":
            _draw_usage_label(
                draw, pad, y, "用法", "SYNTAX", label_font, label_en_font, accent
            )
            box_top = y + 28
            box_h = int(block["h"]) - 24
            draw.rounded_rectangle(
                (pad, box_top, width - pad, box_top + box_h),
                radius=14,
                fill=USAGE_TERMINAL_BG,
                outline="#22303F",
                width=1,
            )
            draw.rounded_rectangle(
                (pad + 1, box_top + 14, pad + 4, box_top + box_h - 14),
                radius=2,
                fill=accent,
            )
            line_y = box_top + 22
            for line in block["lines"]:
                _draw_usage_syntax(
                    draw, pad + 28, line_y, line, syntax_font, accent
                )
                line_y += 34
            if block["aliases"]:
                alias_y = line_y + 6
                draw.text(
                    (pad + 28, alias_y + 2),
                    "别名",
                    font=small_font,
                    fill=MUTED,
                )
                for alias in block["aliases"]:
                    _draw_usage_syntax(
                        draw, pad + 78, alias_y, alias, alias_font, accent
                    )
                    alias_y += 26
            y = box_top + box_h + 30
        elif kind == "text":
            name = block["name"]
            _draw_usage_label(
                draw,
                pad,
                y,
                name,
                "DESCRIPTION" if name == "说明" else "NOTE",
                label_font,
                label_en_font,
                accent,
            )
            line_y = y + 34
            for line in block["lines"]:
                draw.text(
                    (pad, line_y), line, font=body_font, fill=USAGE_BODY_COLOR
                )
                line_y += 29
            y += int(block["h"]) + 30
        elif kind == "params":
            _draw_usage_label(
                draw,
                pad,
                y,
                "参数",
                "PARAMETERS",
                label_font,
                label_en_font,
                accent,
            )
            row_y = y + 34
            name_col = int(block["name_col"])
            for index, (param_name, desc_lines, row_h) in enumerate(
                block["rows"]
            ):
                if index % 2 == 0:
                    draw.rounded_rectangle(
                        (
                            pad - 12,
                            row_y - 4,
                            width - pad + 12,
                            row_y + row_h - 8,
                        ),
                        radius=9,
                        fill="#0A121B",
                    )
                if param_name:
                    desc_text = "".join(desc_lines)
                    name_color = (
                        accent
                        if "必填" in desc_text
                        else (
                            USAGE_OPTIONAL_COLOR
                            if "可选" in desc_text
                            else USAGE_TITLE_COLOR
                        )
                    )
                    draw.polygon(
                        (
                            (pad + 2, row_y + 4),
                            (pad + 9, row_y + 10),
                            (pad + 2, row_y + 16),
                        ),
                        fill=name_color,
                    )
                    draw.text(
                        (pad + 22, row_y),
                        param_name,
                        font=param_name_font,
                        fill=name_color,
                    )
                    desc_x = pad + name_col
                else:
                    desc_x = pad + 22
                desc_y = row_y
                for desc_line in desc_lines:
                    draw.text(
                        (desc_x, desc_y),
                        desc_line,
                        font=param_desc_font,
                        fill=USAGE_BODY_COLOR,
                    )
                    desc_y += 27
                row_y += row_h
            y = row_y + 30
        elif kind == "permission":
            _draw_usage_label(
                draw,
                pad,
                y,
                "权限",
                "ACCESS",
                label_font,
                label_en_font,
                accent,
            )
            pill_top = y + 30
            pill_h = 22 + len(block["lines"]) * 25
            draw.rounded_rectangle(
                (pad, pill_top, width - pad, pill_top + pill_h),
                radius=10,
                fill="#0F1822",
                outline=_blend_rgb(accent, 0.42, (42, 56, 70)),
                width=1,
            )
            draw.rounded_rectangle(
                (pad + 1, pill_top + 8, pad + 4, pill_top + pill_h - 8),
                radius=2,
                fill=accent,
            )
            diamond_x = pad + 24
            diamond_y = pill_top + pill_h // 2
            draw.polygon(
                (
                    (diamond_x, diamond_y - 5),
                    (diamond_x + 5, diamond_y),
                    (diamond_x, diamond_y + 5),
                    (diamond_x - 5, diamond_y),
                ),
                fill=accent,
            )
            line_y = pill_top + (pill_h - len(block["lines"]) * 25) // 2 + 1
            for line in block["lines"]:
                draw.text(
                    (pad + 42, line_y),
                    line,
                    font=permission_font,
                    fill=USAGE_BODY_COLOR,
                )
                line_y += 25
            y = pill_top + pill_h + 30
        elif kind == "examples":
            _draw_usage_label(
                draw,
                pad,
                y,
                "示例",
                "EXAMPLES",
                label_font,
                label_en_font,
                accent,
            )
            box_top = y + 28
            box_h = int(block["h"]) - 24
            draw.rounded_rectangle(
                (pad, box_top, width - pad, box_top + box_h),
                radius=14,
                fill=USAGE_TERMINAL_BG,
                outline="#22303F",
                width=1,
            )
            for dot_index, dot_color in enumerate(
                ("#FF6B6B", "#FFD166", "#54D6A1")
            ):
                draw.ellipse(
                    (
                        pad + 16 + dot_index * 13,
                        box_top + 13,
                        pad + 22 + dot_index * 13,
                        box_top + 19,
                    ),
                    fill=dot_color,
                )
            draw.text(
                (pad + 62, box_top + 9),
                "COMMAND PREVIEW",
                font=label_en_font,
                fill="#71889A",
            )
            draw.text(
                (width - pad - 18, box_top + 9),
                "可直接发送",
                font=tiny_font,
                fill="#71889A",
                anchor="ra",
            )
            line_y = box_top + 38
            for line in block["lines"]:
                draw.text(
                    (pad + 24, line_y),
                    "›",
                    font=example_font,
                    fill=USAGE_COMMAND_COLOR,
                )
                _draw_usage_syntax(
                    draw, pad + 52, line_y, line, example_font, accent
                )
                line_y += 32
            y = box_top + box_h + 30

    draw.line((pad, footer_y, width - pad, footer_y), fill="#2A3A4A", width=1)
    _draw_signature(
        draw,
        width,
        footer_y + 12,
        font_file,
        footer_font,
        right_margin=pad,
        max_bottom=height,
        more_tip=True,
        tip_x=pad,
    )

    if output is not None:
        target = Path(output)
        temporary: Path | None = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".tmp")
            canvas.convert("RGB").save(temporary, "PNG", compress_level=1)
            temporary.replace(target)
            return target
        except OSError:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_usage_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def _fit_text(draw: Any, text: str, font: Any, max_width: int) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    # Binary search the longest prefix that fits.  The old character-by-
    # character loop was O(n^2) on long nicknames/item names.
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if draw.textlength(text[:mid] + "…", font=font) <= max_width:
            low = mid
        else:
            high = mid - 1
    return (text[:low] + "…") if low else "…"


def _fit_auction_name(
    draw: Any, text: str, font: Any, max_width: int
) -> str:
    """Truncate the base name but keep `＋level` / `×amount` visible."""
    value = str(text)
    marker = ""
    for candidate in ("＋", "+", "×"):
        index = value.rfind(candidate)
        if index <= 0:
            continue
        tail = value[index + 1 :]
        if tail and re.fullmatch(r"\d[\d,]*", tail):
            marker = candidate
            suffix = value[index:]
            base = value[:index].rstrip()
            break
    if not marker:
        return _fit_text(draw, value, font, max_width)
    suffix_w = int(draw.textlength(suffix, font=font))
    if max_width <= suffix_w + 12:
        return _fit_text(draw, suffix, font, max_width)
    fitted = _fit_text(draw, base, font, max_width - suffix_w - 4)
    separator = " " if marker == "+" else ""
    return f"{fitted}{separator}{suffix}"


def _draw_colored_name(
    draw: Any,
    parts: Any,
    x: int,
    y: int,
    font: Any,
    max_width: int,
) -> bool:
    """Draw per-affix colored module name segments when they fit."""
    if not isinstance(parts, list) or not parts:
        return False
    values: list[tuple[str, str]] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        text = str(part.get("text") or "")
        if text:
            values.append((text, str(part.get("color") or TEXT)))
    if not values:
        return False
    space = float(draw.textlength(" ", font=font))
    total = sum(float(draw.textlength(text, font=font)) for text, _ in values)
    total += space * max(0, len(values) - 1)
    if total > max_width:
        return False
    offset = float(x)
    for index, (text, color) in enumerate(values):
        if index:
            offset += space
        draw.text((offset, y), text, font=font, fill=color)
        offset += float(draw.textlength(text, font=font))
    return True


def _auction_name_column_width(
    active_width: float,
    recent_width: float,
    badge_extra: float,
    cap: float,
) -> float:
    """Budget the name column for both tables, including the recent indent.

    Recent rows start 16px to the right of the active rows and still end 12px
    before the price column, so their text needs 28px of the column itself.
    Six extra pixels keep a five-character name from ending in an ellipsis on
    rounding alone.
    """
    return min(
        max(
            160.0,
            active_width + 18 + badge_extra,
            recent_width + 34 + badge_extra,
        ),
        cap,
    )


def _find_display_font(explicit: str | None = None) -> Path | None:
    """Prefer a bold CJK face for the emission poster, then the configured font."""
    if ImageFont is None:
        return None
    candidates: list[Path] = []
    windir = os.getenv("WINDIR", "").strip()
    if windir:
        fonts = Path(windir) / "Fonts"
        candidates.extend(
            [
                fonts / "msyhbd.ttc",
                fonts / "simhei.ttf",
                fonts / "msyh.ttc",
            ]
        )
    candidates.extend(
        [
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"),
            Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        ]
    )
    if explicit:
        candidates.append(Path(explicit))
    for candidate in candidates:
        try:
            if candidate.is_file():
                _load_font(str(candidate), 24)
                return candidate
        except Exception:
            continue
    return find_cjk_font(explicit)


def _emission_canvas(width: int, height: int) -> Any:
    """Doomsday-style dark poster: dim wallpaper, red core glow, trefoil watermark."""
    if Image is None or ImageDraw is None:
        return None
    try:
        background = _CARD_BACKGROUND
        if not background.is_file():
            background = HELP_BACKGROUND
        if (
            ImageEnhance is None
            or ImageFilter is None
            or ImageOps is None
            or not background.is_file()
        ):
            raise OSError("background unavailable")
        base = Image.open(background).convert("RGB")
        base = _fit_background(base, width, height)
        base = ImageEnhance.Brightness(base).enhance(0.20)
        base = base.filter(ImageFilter.GaussianBlur(2.1))
        canvas = base.convert("RGBA")
    except Exception:
        canvas = Image.new("RGBA", (width, height), (8, 8, 10, 255))

    size = 220
    glow = Image.new("L", (size, size), 0)
    pixels = glow.load()
    centre = size / 2
    for yy in range(size):
        for xx in range(size):
            dx = (xx - centre) / centre
            dy = (yy - centre) / centre
            distance = min(1.0, (dx * dx + dy * dy) ** 0.5)
            pixels[xx, yy] = int(255 * (max(0.0, 1.0 - distance) ** 2.2))
    glow = glow.resize((width, height), Image.LANCZOS)
    red = Image.new("RGBA", (width, height), (128, 16, 10, 255))
    canvas = Image.composite(red, canvas, glow.point(lambda value: int(value * 0.58)))

    vignette = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vignette)
    for step in range(80):
        alpha = min(150, int(step * 1.7))
        vdraw.rectangle(
            (step, step, width - step, height - step),
            outline=(0, 0, 0, alpha),
            width=1,
        )
    canvas = Image.alpha_composite(canvas, vignette)

    icon_path = Path(__file__).with_name("assets") / "factions" / "stalkers.png"
    try:
        icon = Image.open(icon_path).convert("RGBA")
        icon_size = max(380, int(min(width, height) * 0.68))
        scale = icon_size / max(icon.size)
        icon = icon.resize(
            (int(icon.width * scale), int(icon.height * scale)), Image.LANCZOS
        )
        alpha = icon.getchannel("A").point(lambda value: int(value * 0.10))
        tint = Image.new("RGBA", icon.size, (190, 38, 22, 255))
        tint.putalpha(alpha)
        canvas.alpha_composite(
            tint,
            ((width - icon.width) // 2, (height - icon.height) // 2),
        )
    except Exception:
        pass

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (16, 16, width - 16, height - 16),
        radius=24,
        outline=(150, 45, 30, 130),
        width=2,
    )
    draw.rectangle((0, 0, width, 9), fill=(165, 28, 18, 220))
    draw.rectangle((0, height - 9, width, height), fill=(165, 28, 18, 220))
    for x in range(-height, width, 72):
        draw.line((x, 0, x + 36, 10), fill=(210, 55, 35, 70), width=3)
        draw.line((x, height - 10, x + 36, height), fill=(210, 55, 35, 70), width=3)
    return canvas


def render_arsenal_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1500,
) -> Path | None:
    """Render the arsenal buy list from an already-computed snapshot."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    mono_file = find_mono_font(font_path) or font_file
    entries = [entry for entry in (view.get("entries") or []) if isinstance(entry, dict)]
    if not entries:
        return None
    try:
        title_font = _load_font(str(display_file), 50)
        subtitle_font = _load_font(str(font_file), 19)
        chip_font = _load_font(str(font_file), 14)
        head_font = _load_font(str(font_file), 14)
        name_font = _load_font(str(font_file), 17)
        sub_font = _load_font(str(font_file), 11)
        num_font = _load_font(str(font_file), 15)
        small_font = _load_font(str(font_file), 12)
        summary_name = _load_font(str(font_file), 17)
    except Exception:
        return None

    margin = 52
    gap = 24
    panel_w = (width - margin * 2 - gap) // 2
    row_h = 42
    per_column = (len(entries) + 1) // 2
    header_h = 300
    table_h = 34 + per_column * row_h
    footer_h = 100
    height = max(900, header_h + table_h + footer_h)
    canvas = _card_canvas(width, height, alpha=238)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    accent = "#FFB454"
    body = "#E7EDF5"
    muted = "#8FA2B8"

    def _arsenal_value(value: Any) -> int | None:
        try:
            return int(float(str(value).strip()))
        except (TypeError, ValueError):
            return None

    def money(value: Any) -> str:
        number = _arsenal_value(value)
        if number is None:
            return "—"
        if number >= 1_000_000:
            return f"{number / 1_000_000:.2f}M"
        if number >= 1_000:
            return f"{number / 1_000:.1f}K"
        return f"{number:,}"

    def exact(value: Any) -> str:
        number = _arsenal_value(value)
        return f"{number:,}" if number is not None else "—"

    draw.text((margin, 28), "STALZONE / ARSENAL BUY LIST", font=chip_font, fill=accent)
    draw.rounded_rectangle((margin, 66, margin + 6, 126), radius=3, fill=accent)
    draw.text((margin + 22, 60), "军械库收购清单", font=title_font, fill=body)
    draw.text(
        (margin + 24, 124),
        "每日限量 · 10K 声望成本 · 近 3 日成交中位数",
        font=subtitle_font,
        fill="#A9BACD",
    )
    chips = [
        f"{str(view.get('region') or 'EU').upper()} · {view.get('generated_at') or '—'}",
        f"{len(entries)} 项",
        str(view.get("reset_label") or "每日 12:00 重置"),
    ]
    chip_right = width - margin
    for text in reversed(chips):
        chip_w = int(chip_font.getlength(text)) + 26
        draw.rounded_rectangle(
            (chip_right - chip_w, 46, chip_right, 80),
            radius=17,
            fill="#0C1621",
            outline="#33465A",
            width=1,
        )
        draw.text((chip_right - chip_w + 13, 55), text, font=chip_font, fill="#C6D3E2")
        chip_right -= chip_w + 8

    box_top = 168
    box_h = 86
    box_w = (width - margin * 2 - 24) // 3
    best = [entry for entry in entries if entry.get("ranked")][:2]
    summary: list[tuple[str, str, str, str]] = []
    for index, entry in enumerate(best):
        summary.append(
            (
                "最划算 10K" if index == 0 else "次优 10K",
                str(entry.get("name") or ""),
                f"{money(entry.get('total_price'))} ₽ · 限量 {entry.get('limit_text')}/日",
                str(entry.get("color") or body),
            )
        )
    summary.append(
        (
            "价格来源",
            f"{int(view.get('auction_count') or 0)} 拍卖 / "
            f"{int(view.get('manual_count') or 0)} 手动 / "
            f"{int(view.get('reference_count') or 0)} 参考 / "
            f"{int(view.get('recycle_count') or 0)} 回收",
            "手动/参考/回收为固定价；拍卖取近 3 日成交中位数",
            muted,
        )
    )
    for index, (label, name, detail, color) in enumerate(summary):
        x = margin + index * (box_w + 12)
        draw.rounded_rectangle(
            (x, box_top, x + box_w, box_top + box_h),
            radius=12,
            fill="#0A131D",
            outline="#26384A",
            width=1,
        )
        draw.rounded_rectangle(
            (x + 1, box_top + 12, x + 5, box_top + box_h - 12),
            radius=2,
            fill=color,
        )
        draw.text((x + 18, box_top + 12), label, font=chip_font, fill=color)
        draw.text(
            (x + 18, box_top + 32),
            _fit_text(draw, name, summary_name, box_w - 36),
            font=summary_name,
            fill=body,
        )
        draw.text(
            (x + 18, box_top + 60),
            _fit_text(draw, detail, small_font, box_w - 36),
            font=small_font,
            fill=muted,
        )

    table_top = header_h
    draw.line((margin, table_top - 14, width - margin, table_top - 14), fill="#2A3A4A", width=1)
    columns = [entries[:per_column], entries[per_column:]]
    for col, group in enumerate(columns):
        x = margin + col * (panel_w + gap)
        draw.text((x + 46, table_top + 2), "物品", font=head_font, fill="#7F93A8")
        draw.text((x + 315, table_top + 2), "限量/日", font=head_font, fill="#7F93A8", anchor="ra")
        draw.text((x + 370, table_top + 2), "声望", font=head_font, fill="#7F93A8", anchor="ra")
        draw.text((x + 450, table_top + 2), "单价", font=head_font, fill="#7F93A8", anchor="ra")
        draw.text((x + 615, table_top + 2), "10K 成本", font=head_font, fill="#7F93A8", anchor="ra")
        draw.text((x + 515, table_top + 2), "重量", font=head_font, fill="#7F93A8", anchor="ra")
        draw.text((x + 680, table_top + 2), "来源", font=head_font, fill="#7F93A8", anchor="ra")
        row_y = table_top + 30
        for local_index, entry in enumerate(group):
            if local_index % 2 == 0:
                draw.rounded_rectangle(
                    (x - 8, row_y - 3, x + panel_w + 8, row_y + row_h - 7),
                    radius=7,
                    fill="#08111A",
                )
            ranked = bool(entry.get("ranked"))
            top = ranked and int(entry.get("rank") or 0) <= 3
            if top:
                draw.rounded_rectangle(
                    (x - 8, row_y - 3, x - 4, row_y + row_h - 7),
                    radius=2,
                    fill=accent,
                )
            draw.text(
                (x + 2, row_y + 3),
                str(entry.get("rank") or "—"),
                font=small_font,
                fill=accent if top else "#607386",
            )
            icon_path = entry.get("icon_path")
            if icon_path:
                try:
                    icon = _load_normalized_icon(icon_path, 30)
                    canvas.alpha_composite(icon, (x + 24, row_y + 1))
                except Exception:
                    pass
            color = str(entry.get("color") or body)
            draw.text(
                (x + 64, row_y - 1),
                _fit_text(draw, str(entry.get("name") or ""), name_font, 185),
                font=name_font,
                fill=color,
            )
            draw.text(
                (x + 64, row_y + 21),
                _fit_text(draw, str(entry.get("en") or ""), sub_font, 185),
                font=sub_font,
                fill="#71889A",
            )
            accepted = bool(entry.get("accepted", True))
            draw.text(
                (x + 315, row_y + 6),
                str(entry.get("limit_text") or "—"),
                font=num_font,
                fill="#FF6B6B" if not accepted else body,
                anchor="ra",
            )
            draw.text(
                (x + 370, row_y + 6),
                str(entry.get("reputation") or ""),
                font=num_font,
                fill="#C6D3E2",
                anchor="ra",
            )
            draw.text(
                (x + 450, row_y + 6),
                exact(entry.get("unit_price")) if accepted else "—",
                font=num_font,
                fill="#C6D3E2",
                anchor="ra",
            )
            draw.text(
                (x + 615, row_y + 6),
                (
                    exact(entry.get("total_price"))
                    if accepted and entry.get("total_price") is not None
                    else ("—" if not accepted else "无报价")
                ),
                font=num_font,
                fill=(
                    accent
                    if top
                    else ("#71889A" if entry.get("total_price") is None else body)
                ),
                anchor="ra",
            )
            weight = entry.get("weight")
            try:
                weight_text = f"{float(weight):g} kg" if weight is not None else "—"
            except (TypeError, ValueError):
                weight_text = "—"
            draw.text(
                (x + 515, row_y + 6),
                weight_text,
                font=num_font,
                fill=muted,
                anchor="ra",
            )
            source = "—"
            if accepted:
                source = str(entry.get("source") or "拍卖")
            source_color = (
                "#54D6A1"
                if source == "回收"
                else (
                    "#FFB454"
                    if source == "手动"
                    else (
                        "#8FA2B8"
                        if source == "参考"
                        else ("#7FC4FF" if source == "拍卖" else "#71889A")
                    )
                )
            )
            draw.text(
                (x + 680, row_y + 6),
                source,
                font=small_font,
                fill=source_color,
                anchor="ra",
            )
            row_y += row_h

    footer_y = height - footer_h
    draw.line((margin, footer_y, width - margin, footer_y), fill="#2A3A4A", width=1)
    draw.text(
        (margin, footer_y + 12),
        str(
            view.get("data_note")
            or "拍卖价：近 3 日成交中位数并剔除极值｜手动价：策展设定｜无限制=无每日上限｜不收=当前不接收"
        ),
        font=small_font,
        fill=muted,
    )
    draw.text(
        (margin, footer_y + 34),
        str(
            view.get("cache_note")
            or "数据来自官方 API 与手动价格；缓存快照更新后整图切换"
        ),
        font=small_font,
        fill="#5D7083",
    )
    _draw_signature(
        draw,
        width,
        footer_y + 34,
        font_file,
        small_font,
        right_margin=margin,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_arsenal_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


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


def render_effect_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1280,
) -> Path | None:
    """Render a Chinese negative-effect guide card from effects.json."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
        or not str(view.get("title") or "").strip()
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    mono_file = find_mono_font(font_path) or font_file
    try:
        eyebrow_font = _load_font(str(mono_file), 13)
        title_font = _load_font(str(display_file), 54)
        subtitle_font = _load_font(str(font_file), 18)
        tag_font = _load_font(str(font_file), 16)
        summary_font = _load_font(str(font_file), 21)
        section_font = _load_font(str(font_file), 24)
        body_font = _load_font(str(font_file), 19)
        bullet_font = _load_font(str(font_file), 19)
        formula_label_font = _load_font(str(font_file), 15)
        formula_font = _load_font(str(font_file), 20)
        note_font = _load_font(str(font_file), 16)
        table_head_font = _load_font(str(font_file), 16)
        table_cell_font = _load_font(str(font_file), 17)
        footer_font = _load_font(str(font_file), 13)
    except Exception:
        return None

    margin = 56
    content_w = width - margin * 2
    accent = str(view.get("accent") or "#FF6B6B")
    body = "#E7EDF5"
    muted = "#8FA2B8"
    faint = "#536778"
    panel = "#0A131D"
    border = "#26384A"
    ops: list[tuple[Any, ...]] = []

    def add_text(x: int, y: int, value: Any, font: Any, fill: str) -> None:
        ops.append(("text", int(x), int(y), str(value), font, fill))

    def wrap(value: Any, font: Any, max_width: int) -> list[str]:
        return _wrap(str(value or ""), font, max_width)

    # Header
    ops.append(("rect", margin, 54, margin + 6, 128, accent, None, 3, 0))
    add_text(margin + 22, 30, "STALZONE / EFFECT GUIDE", eyebrow_font, "#9DB3C8")
    title = str(view.get("title") or "").strip()
    add_text(margin + 22, 50, title, title_font, body)
    en = str(view.get("en") or "").strip()
    if en:
        pill_w = int(tag_font.getlength(en)) + 32
        pill_x = width - margin - pill_w
        ops.append(
            ("rect", pill_x, 48, pill_x + pill_w, 84, "#0C1621", accent, 18, 2)
        )
        add_text(pill_x + 16, 55, en, tag_font, accent)
    subtitle = str(view.get("tag") or "").strip()
    if subtitle:
        add_text(margin + 24, 120, subtitle, subtitle_font, muted)

    y = 160
    summary = str(view.get("summary") or "").strip()
    if summary:
        for line in wrap(summary, summary_font, content_w):
            add_text(margin, y, line, summary_font, "#D7E2EE")
            y += 31
        y += 8
    ops.append(("line", margin, y, width - margin, y, border, 1))
    y += 24

    for section in view.get("sections") or []:
        if not isinstance(section, dict):
            continue
        section_title = str(section.get("title") or "").strip()
        if section_title:
            ops.append(
                ("rect", margin, y + 3, margin + 4, y + 29, accent, None, 2, 0)
            )
            add_text(margin + 16, y, section_title, section_font, accent)
            y += 42
        kind = str(section.get("kind") or "text")
        if kind == "bullets":
            for item in section.get("items") or []:
                item_text = str(item or "").strip()
                if not item_text:
                    continue
                add_text(margin + 4, y, "•", bullet_font, accent)
                for line in wrap(item_text, bullet_font, content_w - 30):
                    add_text(margin + 28, y, line, bullet_font, body)
                    y += 28
                y += 8
            y += 4
        elif kind == "formula":
            for item in section.get("items") or []:
                if not isinstance(item, dict):
                    continue
                label = str(item.get("label") or "").strip()
                formula = str(item.get("formula") or "").strip()
                note = str(item.get("note") or "").strip()
                if label:
                    add_text(margin + 4, y, label, formula_label_font, muted)
                    y += 24
                if formula:
                    lines = wrap(formula, formula_font, content_w - 40)
                    box_h = len(lines) * 30 + 24
                    ops.append(
                        (
                            "rect",
                            margin,
                            y,
                            margin + content_w,
                            y + box_h,
                            panel,
                            border,
                            10,
                            1,
                        )
                    )
                    ops.append(
                        (
                            "rect",
                            margin,
                            y + 8,
                            margin + 3,
                            y + box_h - 8,
                            accent,
                            None,
                            1,
                            0,
                        )
                    )
                    fy = y + 12
                    for line in lines:
                        add_text(margin + 18, fy, line, formula_font, body)
                        fy += 30
                    y += box_h + 8
                if note:
                    for line in wrap(note, note_font, content_w - 34):
                        add_text(margin + 4, y, line, note_font, muted)
                        y += 23
                    y += 4
                y += 8
            y += 2
        elif kind == "table":
            columns = [str(col) for col in (section.get("columns") or [])]
            rows = [
                [str(cell) for cell in row]
                for row in (section.get("rows") or [])
            ]
            if columns:
                ncol = len(columns)
                widths: list[float] = []
                for index, col in enumerate(columns):
                    width_value = int(table_head_font.getlength(col)) + 28
                    for row in rows:
                        if index < len(row):
                            width_value = max(
                                width_value,
                                int(table_cell_font.getlength(row[index])) + 28,
                            )
                    widths.append(float(width_value))
                total = sum(widths)
                if total < content_w:
                    extra = content_w - total
                    widths = [
                        item + extra * (item / total) for item in widths
                    ]
                elif total > content_w:
                    scale = content_w / total
                    widths = [item * scale for item in widths]
                head_h = 40
                row_h = 42
                table_h = head_h + len(rows) * row_h
                ops.append(
                    (
                        "rect",
                        margin,
                        y,
                        margin + content_w,
                        y + table_h,
                        panel,
                        border,
                        12,
                        1,
                    )
                )
                cx = float(margin)
                for index, col in enumerate(columns):
                    add_text(int(cx + 14), y + 10, col, table_head_font, accent)
                    cx += widths[index]
                ops.append(
                    (
                        "line",
                        margin + 1,
                        y + head_h,
                        margin + content_w - 1,
                        y + head_h,
                        border,
                        1,
                    )
                )
                for row_index, row in enumerate(rows):
                    ry = y + head_h + row_index * row_h
                    cx = float(margin)
                    for index in range(ncol):
                        value = row[index] if index < len(row) else ""
                        add_text(int(cx + 14), ry + 10, value, table_cell_font, body)
                        cx += widths[index]
                    if row_index + 1 < len(rows):
                        ops.append(
                            (
                                "line",
                                margin + 1,
                                ry + row_h,
                                margin + content_w - 1,
                                ry + row_h,
                                "#1B2A3A",
                                1,
                            )
                        )
                y += table_h + 12
            note = str(section.get("note") or "").strip()
            if note:
                for line in wrap("注：" + note, note_font, content_w - 10):
                    add_text(margin + 4, y, line, note_font, muted)
                    y += 23
                y += 4
            y += 4
        else:
            for line in section.get("lines") or section.get("items") or []:
                for wrapped in wrap(str(line), body_font, content_w):
                    add_text(margin, y, wrapped, body_font, body)
                    y += 28
                y += 6
            y += 4
        y += 12

    footer_top = y + 8
    height = footer_top + 96
    canvas = _card_canvas(width, height, alpha=242)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    for op in ops:
        if op[0] == "text":
            _, x, y0, value, font, fill = op
            draw.text((x, y0), value, font=font, fill=fill)
        elif op[0] == "rect":
            _, x1, y1, x2, y2, fill, outline, radius, outline_width = op
            draw.rounded_rectangle(
                (x1, y1, x2, y2),
                radius=radius,
                fill=fill,
                outline=outline,
                width=outline_width,
            )
        elif op[0] == "line":
            _, x1, y1, x2, y2, fill, line_width = op
            draw.line((x1, y1, x2, y2), fill=fill, width=line_width)
    draw.line(
        (margin, footer_top, width - margin, footer_top), fill=border, width=1
    )
    updated = str(view.get("updated_at") or "").strip()
    source_text = "数据来源：STALZONE 官方 Steam 公告"
    if updated:
        source_text += f"｜整理日期 {updated}｜以游戏内实际版本为准"
    draw.text(
        (margin, footer_top + 16), source_text, font=footer_font, fill=muted
    )
    _draw_signature(
        draw,
        width,
        height - 62,
        font_path,
        footer_font,
        right_margin=margin,
        max_bottom=height,
        more_tip=False,
    )
    draw.text(
        (margin, height - 34), MORE_FEATURES_TIP, font=footer_font, fill=faint
    )
    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    key = str(view.get("key") or "effect")
    target = (
        out_dir
        / f"sz_effect_{key}_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    )
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_roadmap_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1280,
    height: int = 860,
) -> Path | None:
    """Render the seasonal-events roadmap as a three-column timeline."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    months = [month for month in (view.get("months") or []) if isinstance(month, dict)]
    if not months:
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    mono_file = find_mono_font(font_path) or font_file
    try:
        eyebrow_font = _load_font(str(mono_file), 12)
        title_font = _load_font(str(display_file), 44)
        subtitle_font = _load_font(str(font_file), 17)
        chip_font = _load_font(str(font_file), 12)
        month_font = _load_font(str(font_file), 26)
        month_en_font = _load_font(str(mono_file), 11)
        event_font = _load_font(str(font_file), 17)
        event_sub_font = _load_font(str(font_file), 12)
        date_font = _load_font(str(mono_file), 13)
        badge_font = _load_font(str(font_file), 11)
        legend_font = _load_font(str(font_file), 11)
        note_font = _load_font(str(font_file), 12)
    except Exception:
        return None
    # Grow the canvas if a future season has more rows than the current one.
    longest = 0
    for month in months[:3]:
        used = 0
        for event in month.get("events") or []:
            if not isinstance(event, dict):
                continue
            used += 78 if str(event.get("subtitle") or "").strip() else 64
        longest = max(longest, used)
    height = max(height, 166 + 72 + longest + 110)
    canvas = _card_canvas(width, height, alpha=240)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    tone = ROADMAP_TONE_COLORS
    body = "#E7EDF5"
    muted = "#7C8FA4"
    faint = "#536778"
    margin = 48
    gap = 24
    col_w = (width - margin * 2 - gap * 2) // 3

    draw.text(
        (margin, 28),
        f"STALZONE / {str(view.get('season_en') or 'FROZEN WIND')}",
        font=eyebrow_font,
        fill="#7FC4FF",
    )
    draw.rounded_rectangle(
        (margin, 56, margin + 5, 108), radius=2, fill="#7FC4FF"
    )
    draw.text(
        (margin + 18, 48),
        str(view.get("title") or "赛季活动时间表"),
        font=title_font,
        fill=body,
    )
    draw.text(
        (margin + 20, 102),
        "千里眼 · 未来活动一览",
        font=subtitle_font,
        fill="#A9BACD",
    )

    chips: list[str] = []
    if view.get("period_text"):
        chips.append(str(view["period_text"]))
    chips.append(f"今天 {view.get('today_text') or '—'}")
    chips.append("起止 12:00")
    chips.append(f"进行中 {int(view.get('active_count') or 0)}")
    next_event = view.get("next")
    if isinstance(next_event, dict) and next_event.get("start_date") is not None:
        chips.append(f"下一场 {next_event['start_date']:%m.%d}")
    chip_right = width - margin
    for text in reversed(chips):
        chip_w = int(chip_font.getlength(text)) + 24
        draw.rounded_rectangle(
            (chip_right - chip_w, 42, chip_right, 72),
            radius=15,
            fill=(8, 15, 24, 220),
            outline="#33465A",
            width=1,
        )
        draw.text(
            (chip_right - chip_w + 12, 51),
            text,
            font=chip_font,
            fill="#C6D3E2",
        )
        chip_right -= chip_w + 8

    draw.line((margin, 142, width - margin, 142), fill="#2A3A4A", width=1)
    top = 166
    for index, month in enumerate(months[:3]):
        x = margin + index * (col_w + gap)
        draw.text(
            (x, top),
            str(month.get("label") or ""),
            font=month_font,
            fill=body,
        )
        draw.text(
            (x + 4, top + 34),
            f"{month.get('year') or ''} · {month.get('en') or ''}",
            font=month_en_font,
            fill=faint,
        )
        draw.line((x, top + 58, x + col_w, top + 58), fill="#2A3A4A", width=1)
        row_y = top + 72
        for event in month.get("events") or []:
            if not isinstance(event, dict):
                continue
            subtitle = str(event.get("subtitle") or "").strip()
            row_h = 78 if subtitle else 64
            status = str(event.get("status") or "upcoming")
            color = tone.get(str(event.get("tone") or "default"), body)
            if status == "past":
                color = muted
            elif status == "active":
                draw.rounded_rectangle(
                    (x - 8, row_y - 2, x + col_w + 8, row_y + row_h - 8),
                    radius=8,
                    fill=(10, 19, 29, 190),
                    outline=color,
                    width=1,
                )
            draw.rounded_rectangle(
                (x + 2, row_y + 6, x + 5, row_y + row_h - 16),
                radius=2,
                fill=color,
            )
            title = str(event.get("title") or "")
            title_color = body if status != "past" else muted
            date_color = (
                color
                if status == "active"
                else (muted if status == "past" else "#A9BACD")
            )
            draw.text(
                (x + 16, row_y + 4),
                _fit_text(draw, title, event_font, col_w - 92),
                font=event_font,
                fill=title_color,
            )
            if subtitle:
                draw.text(
                    (x + 16, row_y + 25),
                    _fit_text(draw, subtitle, event_sub_font, col_w - 92),
                    font=event_sub_font,
                    fill=muted if status == "past" else "#A9BACD",
                )
                date_y = row_y + 45
            else:
                date_y = row_y + 28
            draw.text(
                (x + 16, date_y),
                str(event.get("date_text") or ""),
                font=date_font,
                fill=date_color,
            )
            badge = str(event.get("badge") or "")
            if badge:
                badge_w = int(badge_font.getlength(badge)) + 16
                badge_x = x + col_w - badge_w - 2
                draw.rounded_rectangle(
                    (badge_x, row_y + 10, x + col_w - 2, row_y + 30),
                    radius=10,
                    fill=(8, 14, 22, 230),
                    outline=color,
                    width=1,
                )
                draw.text(
                    (badge_x + 8, row_y + 14),
                    badge,
                    font=badge_font,
                    fill=color,
                )
            row_y += row_h

    legend_y = height - 92
    legend = [
        ("节日/限时", "#54D6A1"),
        ("通行证", "#4EA8FF"),
        ("异常涌动", "#FFD166"),
        ("排位/熔毁", "#FF5C5C"),
        ("剧情", "#FF6FB5"),
    ]
    cursor = margin
    for label, color in legend:
        draw.ellipse((cursor, legend_y + 4, cursor + 7, legend_y + 11), fill=color)
        draw.text((cursor + 13, legend_y), label, font=legend_font, fill=muted)
        cursor += 16 + int(legend_font.getlength(label)) + 18
    draw.line(
        (margin, height - 72, width - margin, height - 72),
        fill="#2A3A4A",
        width=1,
    )
    draw.text(
        (margin, height - 62),
        f"数据更新 {view.get('updated_at') or '—'} · "
        f"{view.get('note') or '时间表可能调整'} · 起止 12:00（UTC+8）",
        font=note_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 62,
        font_file,
        note_font,
        right_margin=margin,
        max_bottom=height,
        more_tip=False,
    )
    draw.text(
        (margin, height - 32),
        MORE_FEATURES_TIP,
        font=note_font,
        fill=faint,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = (
        out_dir
        / f"sz_roadmap_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    )
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_appraisal_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    icon_path: str | Path | None = None,
    width: int = 1280,
) -> Path | None:
    """Render artifact price appraisal with level/quality breakdown."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    levels = [row for row in (view.get("levels") or []) if isinstance(row, dict)]
    qualities = [
        row for row in (view.get("qualities") or []) if isinstance(row, dict)
    ]
    try:
        title_font = _load_font(str(display_file), 46)
        eyebrow_font = _load_font(str(font_file), 14)
        name_font = _load_font(str(font_file), 32)
        subtitle_font = _load_font(str(font_file), 18)
        chip_font = _load_font(str(font_file), 14)
        hero_label_font = _load_font(str(font_file), 14)
        hero_value_font = _load_font(str(font_file), 32)
        hero_value_small = _load_font(str(font_file), 25)
        section_font = _load_font(str(font_file), 20)
        head_font = _load_font(str(font_file), 14)
        body_font = _load_font(str(font_file), 18)
        row_font = _load_font(str(font_file), 16)
        note_font = _load_font(str(font_file), 14)
        footer_font = _load_font(str(font_file), 15)
    except Exception:
        return None

    margin = 52
    accent = "#FFD166"
    body = "#E7EDF5"
    muted = "#8FA2B8"
    panel = (10, 19, 29, 196)
    border = "#26384A"

    def money(value: Any) -> str:
        try:
            number = int(float(str(value).strip()))
        except (TypeError, ValueError):
            return "—"
        if number >= 1_000_000:
            return f"{number / 1_000_000:.2f}M"
        if number >= 10_000:
            return f"{number:,.0f}"
        return f"{number:,}"

    stats = view.get("stats") if isinstance(view.get("stats"), dict) else None
    active = view.get("active") if isinstance(view.get("active"), dict) else {}
    verdict = view.get("verdict") if isinstance(view.get("verdict"), dict) else {}

    # Height: header + hero + range + verdict + tables + notes + footer.
    header_h = 300
    hero_h = 152
    range_h = 110
    verdict_h = 58
    level_section_h = 58 + max(1, len(levels)) * 42 if levels else 0
    quality_section_h = 58 + max(1, len(qualities)) * 42 if qualities else 0
    note_lines = min(3, max(1, len(view.get("notes") or [])))
    notes_h = 30 + note_lines * 22
    footer_h = 86
    height = max(
        720,
        header_h
        + hero_h
        + range_h
        + verdict_h
        + 28
        + level_section_h
        + quality_section_h
        + notes_h
        + footer_h,
    )
    canvas = _card_canvas(width, height, alpha=240)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    quality = view.get("quality")
    item_color = _quality_color(int(quality)) if isinstance(quality, int) else accent
    if not item_color:
        item_color = accent

    # Header ----------------------------------------------------------------
    draw.text(
        (margin, 26),
        "STALZONE / ARTEFACT APPRAISAL",
        font=eyebrow_font,
        fill=accent,
    )
    draw.rounded_rectangle(
        (margin, 62, margin + 6, 118), radius=3, fill=item_color
    )
    draw.text((margin + 22, 52), "神器估价", font=title_font, fill=body)
    draw.text(
        (margin + 24, 110),
        "近期成交 · 当前买断 · 按等级拆分",
        font=subtitle_font,
        fill="#A9BACD",
    )
    chips = [
        str(view.get("region") or "EU").upper(),
        str(view.get("sample_label") or "近期"),
        f"{int(view.get('sample_count') or 0)} 笔",
    ]
    chip_right = width - margin
    for text in reversed(chips):
        chip_w = int(chip_font.getlength(text)) + 24
        draw.rounded_rectangle(
            (chip_right - chip_w, 44, chip_right, 76),
            radius=16,
            fill="#0C1621",
            outline=border,
            width=1,
        )
        draw.text(
            (chip_right - chip_w + 12, 52), text, font=chip_font, fill="#C6D3E2"
        )
        chip_right -= chip_w + 8

    identity_y = 164
    icon_size = 108
    if icon_path is not None:
        try:
            _draw_candidate_icon_frame(canvas, draw, margin, identity_y, icon_size)
            icon = _load_normalized_icon(str(icon_path), icon_size)
            canvas.alpha_composite(icon, (margin, identity_y))
        except Exception:
            icon_size = 0
    text_x = margin + (icon_size + 24 if icon_size else 0)
    draw.text(
        (text_x, identity_y - 4),
        _fit_text(draw, str(view.get("name") or "未知神器"), name_font, width - text_x - margin),
        font=name_font,
        fill=item_color,
    )
    scope_bits = [str(view.get("scope") or "")]
    if view.get("item_id"):
        scope_bits.append(f"ID {view.get('item_id')}")
    draw.text(
        (text_x, identity_y + 46),
        " · ".join(bit for bit in scope_bits if bit),
        font=subtitle_font,
        fill="#C6D3E2",
    )
    if stats:
        draw.text(
            (text_x, identity_y + 80),
            f"近 {int(stats.get('count') or 0)} 笔成交 · "
            f"{int(stats.get('units') or 0)} 件样本",
            font=chip_font,
            fill=muted,
        )

    # Hero stats ------------------------------------------------------------
    hero_y = header_h
    box_gap = 14
    box_w = (width - margin * 2 - box_gap * 3) // 4
    hero_items = [
        ("中位价", money(stats.get("median")) if stats else "—", accent),
        ("最低成交", money(stats.get("min")) if stats else "—", "#54D6A1"),
        ("最高成交", money(stats.get("max")) if stats else "—", "#FF7A5C"),
        (
            "当前在售最低买断",
            money(active.get("lowest_buyout")),
            "#4EA8FF",
        ),
    ]
    for index, (label, value, color) in enumerate(hero_items):
        x = margin + index * (box_w + box_gap)
        draw.rounded_rectangle(
            (x, hero_y, x + box_w, hero_y + 118),
            radius=14,
            fill="#0A131D",
            outline="#26384A",
            width=1,
        )
        draw.text((x + 20, hero_y + 18), label, font=hero_label_font, fill=muted)
        value_font = hero_value_small if len(value) > 7 else hero_value_font
        draw.text((x + 20, hero_y + 48), value, font=value_font, fill=color)
        if index == 3:
            detail = (
                f"在售 {int(active.get('count') or 0)} 条"
                if active.get("count")
                else "暂无买断"
            )
            draw.text(
                (x + 20, hero_y + 88), detail, font=chip_font, fill="#8FA2B8"
            )

    # Range bar -------------------------------------------------------------
    range_y = hero_y + 138
    range_left = margin + 8
    range_right = width - margin - 8
    draw.text(
        (margin, range_y),
        "成交区间",
        font=section_font,
        fill=body,
    )
    bar_y = range_y + 42
    draw.rounded_rectangle(
        (range_left, bar_y, range_right, bar_y + 8),
        radius=4,
        fill="#1A2939",
    )
    if stats and stats.get("median") is not None:
        low = int(stats.get("min") or 0)
        high = int(stats.get("max") or 0)
        median = int(stats.get("median") or 0)
        span = max(1, high - low)

        def _x(value: int) -> int:
            ratio = max(0.0, min(1.0, (value - low) / span))
            return int(range_left + ratio * (range_right - range_left))

        draw.rounded_rectangle(
            (range_left, bar_y, _x(median), bar_y + 8),
            radius=4,
            fill="#6B5A2A",
        )
        draw.ellipse(
            (_x(median) - 7, bar_y - 3, _x(median) + 7, bar_y + 11),
            fill=accent,
        )
        draw.text(
            (range_left, bar_y + 20),
            money(low),
            font=chip_font,
            fill=muted,
        )
        # Keep the median label clear of the "成交区间" heading when the
        # median sits at the far-left edge (e.g. min == median).
        median_label_x = max(
            margin + 100,
            min(_x(median) - 30, range_right - 110),
        )
        draw.text(
            (median_label_x, bar_y - 32),
            f"中位 {money(median)}",
            font=chip_font,
            fill=accent,
        )
        draw.text(
            (range_right, bar_y + 20),
            money(high),
            font=chip_font,
            fill=muted,
            anchor="ra",
        )
        if active.get("lowest_buyout") is not None:
            current = int(active["lowest_buyout"])
            cx = _x(current)
            draw.line((cx, bar_y - 6, cx, bar_y + 14), fill="#4EA8FF", width=2)
            current_label = f"当前 {money(current)}"
            label_w = int(chip_font.getlength(current_label))
            # Keep the current-price label out of the min/max labels when the
            # active buyout is below the historical low or above the high.
            if current <= low or cx <= range_left + max(70, (range_right - range_left) * 0.12):
                label_x = range_left + 90
            elif current >= high or cx >= range_right - max(70, (range_right - range_left) * 0.12):
                label_x = range_right - label_w - 90
            else:
                label_x = min(cx + 6, range_right - label_w - 12)
            draw.text(
                (label_x, bar_y + 20),
                current_label,
                font=chip_font,
                fill="#4EA8FF",
            )

    # Verdict / suggestion --------------------------------------------------
    verdict_y = range_y + 104
    verdict_color = str(verdict.get("color") or "#4EA8FF")
    label = str(verdict.get("label") or "—")
    delta = view.get("delta_pct")
    delta_text = f"　{float(delta):+.1f}%" if delta is not None else ""
    pill_text = _fit_text(draw, label + delta_text, chip_font, 460)
    pill_w = int(chip_font.getlength(pill_text)) + 34
    draw.rounded_rectangle(
        (margin, verdict_y, margin + pill_w, verdict_y + 38),
        radius=19,
        fill="#0C1621",
        outline=verdict_color,
        width=1,
    )
    draw.text(
        (margin + 16, verdict_y + 9),
        pill_text,
        font=chip_font,
        fill=verdict_color,
    )
    hint = str(verdict.get("hint") or "")
    if hint:
        suggestion = hint
    elif stats:
        suggestion = (
            f"合理买价 ≤ {money(view.get('buy_line'))}    "
            f"捡漏线 ≤ {money(view.get('steal_line'))}"
        )
    else:
        suggestion = "暂无成交样本，无法给出建议买价"
    suggestion = _fit_text(
        draw,
        suggestion,
        chip_font,
        max(120, width - (margin + pill_w + 22) - margin),
    )
    draw.text(
        (margin + pill_w + 22, verdict_y + 9),
        suggestion,
        font=chip_font,
        fill="#C6D3E2",
    )

    # Tables ---------------------------------------------------------------
    table_y = verdict_y + verdict_h + 10
    columns = [
        ("等级", 72),
        ("成交", 250),
        ("最低", 390),
        ("中位", 550),
        ("最高", 720),
        ("在售最低", 900),
    ]

    def draw_table(
        rows: list[dict[str, Any]],
        start_y: int,
        heading: str,
        selected_level: int | None = None,
        first_column: str = "等级",
    ) -> int:
        draw.text((margin, start_y), heading, font=section_font, fill=body)
        header_y = start_y + 38
        draw.rounded_rectangle(
            (margin, header_y, width - margin, header_y + 34),
            radius=9,
            fill="#0C1621",
            outline="#26384A",
            width=1,
        )
        for index, (text, x) in enumerate(columns):
            draw.text(
                (x, header_y + 8),
                first_column if index == 0 else text,
                font=head_font,
                fill=muted,
            )
        row_y = header_y + 34
        for index, row in enumerate(rows):
            row_stats = row.get("stats") if isinstance(row.get("stats"), dict) else {}
            row_active = (
                row.get("active") if isinstance(row.get("active"), dict) else {}
            )
            if index % 2 == 0:
                draw.rounded_rectangle(
                    (margin, row_y, width - margin, row_y + 40),
                    radius=7,
                    fill=(12, 22, 33, 132),
                )
            is_selected = (
                selected_level is not None
                and int(row.get("level") or 0) == selected_level
            )
            if is_selected:
                draw.rounded_rectangle(
                    (margin, row_y, width - margin, row_y + 40),
                    radius=7,
                    outline=accent,
                    width=1,
                )
            label_color = str(row.get("color") or body)
            draw.text(
                (columns[0][1], row_y + 10),
                str(row.get("label") or "—"),
                font=row_font,
                fill=label_color,
            )
            values = [
                str(int(row_stats.get("count") or 0)),
                money(row_stats.get("min")),
                money(row_stats.get("median")),
                money(row_stats.get("max")),
                money(row_active.get("lowest_buyout")),
            ]
            for offset, value in enumerate(values, start=1):
                draw.text(
                    (columns[offset][1], row_y + 10),
                    value,
                    font=row_font,
                    fill="#C6D3E2",
                )
            row_y += 42
        return row_y

    table_end = table_y
    if levels:
        table_end = draw_table(
            levels,
            table_y,
            "等级明细",
            selected_level=int(view["level"]) if isinstance(view.get("level"), int) else None,
        )
    if qualities:
        table_end = draw_table(
            qualities,
            table_end + 18,
            "品质明细",
            first_column="品质",
        )

    # Notes / footer --------------------------------------------------------
    note_y = table_end + 16
    for note in (view.get("notes") or [])[:3]:
        wrapped = _wrap(str(note), note_font, width - margin * 2)
        for line in wrapped[:1]:
            draw.text((margin, note_y), f"· {line}", font=note_font, fill="#8FA2B8")
            note_y += 22
    draw.line(
        (margin, height - footer_h + 4, width - margin, height - footer_h + 4),
        fill="#26384A",
        width=1,
    )
    draw.text(
        (margin, height - footer_h + 18),
        "官方 API + SC CORE 存档（如有）｜价格为卢布｜买断价可能已被抢购｜估价仅供参考",
        font=note_font,
        fill="#7F92A8",
    )
    _draw_signature(
        draw,
        width,
        height - 54,
        font_path,
        footer_font,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = (
        out_dir
        / f"sz_appraisal_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    )
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_watch_list_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1000,
) -> Path | None:
    """Render per-user price-watch blocks with the caller's block pinned."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    users = [user for user in (view.get("users") or []) if isinstance(user, dict)]
    page = max(1, int(view.get("page") or 1))
    pages = max(1, int(view.get("pages") or 1))
    try:
        eyebrow_font = _load_font(str(font_file), 15)
        title_font = _load_font(str(font_file), 44)
        subtitle_font = _load_font(str(font_file), 19)
        chip_font = _load_font(str(font_file), 15)
        user_font = _load_font(str(font_file), 30)
        badge_font = _load_font(str(font_file), 18)
        row_font = _load_font(str(font_file), 30)
        target_font = _load_font(str(font_file), 30)
        quality_font = _load_font(str(font_file), 19)
        small_font = _load_font(str(font_file), 20)
        footer_font = _load_font(str(font_file), 15)
    except Exception:
        return None

    margin = 44
    accent = "#54D6A1"
    body = "#E7EDF5"
    muted = "#8FA2B8"
    blue = "#4EA8FF"
    block_header = 56
    row_h = 72
    block_gap = 14
    header_h = 270
    footer_h = 96
    total_blocks = 0
    for user in users:
        items = [item for item in (user.get("items") or []) if isinstance(item, dict)]
        total_blocks += block_header + max(1, len(items)) * row_h + 18
    height = header_h + max(120, total_blocks) + footer_h + max(0, len(users) - 1) * block_gap
    canvas = _card_canvas(width, height, alpha=240)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    draw.text((margin, 28), "STALZONE / PRICE WATCH", font=eyebrow_font, fill=accent)
    draw.rounded_rectangle((margin, 64, margin + 6, 118), radius=3, fill=accent)
    draw.text((margin + 22, 54), "神器价格关注", font=title_font, fill=body)
    draw.text(
        (margin + 24, 116),
        "买断命中提醒后自动取消 · 竞拍命中只提醒 · 官方限制：上架满 10 分钟才对外暴露",
        font=subtitle_font,
        fill="#A9BACD",
    )
    chips = [
        str(view.get("region") or "EU").upper(),
        f"本群 {int(view.get('session_items') or 0)}/{int(view.get('session_limit') or 5)} 种",
        f"全局 {int(view.get('global_items') or 0)} 种",
        f"每 {int(view.get('refresh_minutes') or 2)} 分钟",
    ]
    if pages > 1:
        chips.append(f"第 {page}/{pages} 页")
    chip_right = width - margin
    for text in reversed(chips):
        chip_w = int(chip_font.getlength(text)) + 24
        draw.rounded_rectangle(
            (chip_right - chip_w, 44, chip_right, 76),
            radius=16,
            fill="#0C1621",
            outline="#33465A",
            width=1,
        )
        draw.text((chip_right - chip_w + 12, 52), text, font=chip_font, fill="#C6D3E2")
        chip_right -= chip_w + 8

    columns = [
        ("#", margin + 20),
        ("物品", margin + 68),
        ("品质", margin + 488),
        ("目标价", margin + 566),
    ]
    for label, x in columns:
        draw.text((x, 220), label, font=chip_font, fill=muted)
    draw.text((width - margin - 20, 220), "剩余", font=chip_font, fill=muted, anchor="ra")
    draw.line((margin, 248, width - margin, 248), fill="#26384A", width=1)

    y = header_h
    if not users:
        draw.rounded_rectangle(
            (margin, y, width - margin, y + 120),
            radius=16,
            fill="#0A131D",
            outline="#26384A",
            width=1,
        )
        draw.text((margin + 24, y + 30), "本会话还没有神器价格关注", font=user_font, fill=body)
        draw.text(
            (margin + 26, y + 74),
            "发送 /sz 关注 <神器> <品质> +等级 <目标价> 创建第一条关注。",
            font=small_font,
            fill=muted,
        )
    else:
        for user in users:
            items = [item for item in (user.get("items") or []) if isinstance(item, dict)]
            own = bool(user.get("own"))
            block_h = block_header + max(1, len(items)) * row_h + 18
            draw.rounded_rectangle(
                (margin, y, width - margin, y + block_h),
                radius=16,
                fill="#0B1A20" if own else "#0A131D",
                outline=accent if own else "#26384A",
                width=2 if own else 1,
            )
            if own:
                draw.rounded_rectangle(
                    (margin, y + 20, margin + 6, y + block_h - 20),
                    radius=3,
                    fill=accent,
                )
            user_name = str(user.get("user_name") or "未知用户")
            if user.get("continued"):
                user_name += "（续）"
            fitted_name = _fit_text(draw, user_name, user_font, 500)
            draw.text(
                (margin + 26, y + 18),
                fitted_name,
                font=user_font,
                fill=accent if own else body,
            )
            if own:
                badge_x = margin + 26 + int(user_font.getlength(fitted_name)) + 12
                draw.rounded_rectangle(
                    (badge_x, y + 22, badge_x + 34, y + 54),
                    radius=7,
                    fill=accent,
                )
                draw.text((badge_x + 8, y + 25), "你", font=badge_font, fill="#07120D")
            draw.text(
                (width - margin - 26, y + 24),
                f"{int(user.get('total_items') or len(items))} 项",
                font=chip_font,
                fill=muted,
                anchor="ra",
            )
            row_y = y + block_header
            for item in items:
                quality_color = str(item.get("quality_color") or _quality_color(item.get("quality")))
                draw.text((margin + 20, row_y + 22), f"#{item.get('index')}", font=small_font, fill=muted)
                draw.text(
                    (margin + 68, row_y + 16),
                    _fit_auction_name(
                        draw, str(item.get("item_label") or ""), row_font, 400
                    ),
                    font=row_font,
                    fill=quality_color,
                )
                quality_short = str(item.get("quality_short") or "")
                if quality_short and quality_short != "全部品质":
                    chip_w = int(quality_font.getlength(quality_short)) + 18
                    chip_right = 600
                    chip_left = chip_right - chip_w
                    draw.rounded_rectangle(
                        (chip_left, row_y + 23, chip_right, row_y + 53),
                        radius=8,
                        fill="#0C1621",
                        outline=quality_color,
                        width=1,
                    )
                    draw.text(
                        (chip_left + 9, row_y + 27),
                        quality_short,
                        font=quality_font,
                        fill=quality_color,
                    )
                draw.text(
                    (610, row_y + 18),
                    _fit_text(
                        draw,
                        str(item.get("target_short") or item.get("target") or ""),
                        target_font,
                        260,
                    ),
                    font=target_font,
                    fill=body,
                )
                draw.text(
                    (width - margin - 20, row_y + 22),
                    str(item.get("remaining") or ""),
                    font=small_font,
                    fill="#C6D3E2",
                    anchor="ra",
                )
                row_y += row_h
            y += block_h + block_gap

    draw.line((margin, height - footer_h + 6, width - margin, height - footer_h + 6), fill="#26384A", width=1)
    footer_text = (
        "普通用户只能取消/续期自己的关注；管理员/群主/群管可操作本群其他人的关注"
    )
    if pages > 1:
        footer_text = f"普通用户只能操作自己的关注｜翻页：/sz 关注列表 <页码>（共 {pages} 页）"
    draw.text(
        (margin, height - footer_h + 22),
        footer_text,
        font=footer_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 54,
        font_path,
        footer_font,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )
    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_watch_list_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_watch_action_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    icon_path: str | Path | None = None,
    width: int = 960,
) -> Path | None:
    """Render a completed watch action (cancel, renew or clear)."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    try:
        eyebrow_font = _load_font(str(font_file), 14)
        title_font = _load_font(str(font_file), 42)
        badge_font = _load_font(str(font_file), 15)
        item_font = _load_font(str(font_file), 40)
        label_font = _load_font(str(font_file), 15)
        value_font = _load_font(str(font_file), 28)
        body_font = _load_font(str(font_file), 18)
        footer_font = _load_font(str(font_file), 14)
    except Exception:
        return None
    margin = 52
    accent = str(view.get("accent") or "#54D6A1")
    body = "#E7EDF5"
    muted = "#8FA2B8"
    quality_color = str(view.get("quality_color") or accent)
    has_item = bool(str(view.get("item_label") or "").strip())
    height = 610 if has_item else 560
    canvas = _card_canvas(width, height, alpha=242)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 28), "STALZONE / PRICE WATCH", font=eyebrow_font, fill=accent)
    badge_text = str(view.get("badge") or "已完成")
    badge_w = max(82, int(badge_font.getlength(badge_text)) + 32)
    draw.rounded_rectangle(
        (width - margin - badge_w, 38, width - margin, 72),
        radius=17,
        fill=accent,
    )
    draw.text(
        (width - margin - badge_w + 17, 45),
        badge_text,
        font=badge_font,
        fill="#07120D",
    )
    draw.rounded_rectangle((margin, 64, margin + 6, 118), radius=3, fill=accent)
    draw.text(
        (margin + 22, 54),
        str(view.get("title") or "操作完成"),
        font=title_font,
        fill=body,
    )
    draw.text(
        (margin + 24, 110),
        f"神器价格关注 · {str(view.get('region') or 'EU').upper()}",
        font=body_font,
        fill="#A9BACD",
    )

    info_y = 300
    if has_item:
        identity_y = 164
        icon_size = 100
        if icon_path is not None:
            try:
                _draw_candidate_icon_frame(canvas, draw, margin, identity_y, icon_size)
                canvas.alpha_composite(
                    _load_normalized_icon(str(icon_path), icon_size),
                    (margin, identity_y),
                )
            except Exception:
                icon_size = 0
        text_x = margin + (icon_size + 24 if icon_size else 0)
        draw.text(
            (text_x, identity_y + 28),
            _fit_text(
                draw,
                str(view.get("item_label") or ""),
                item_font,
                width - text_x - margin,
            ),
            font=item_font,
            fill=quality_color,
        )
    else:
        draw.text(
            (margin, 158),
            str(view.get("headline") or ""),
            font=item_font,
            fill=accent,
        )

    draw.rounded_rectangle(
        (margin, info_y, width - margin, info_y + 150),
        radius=16,
        fill="#0A131D",
        outline="#26384A",
        width=1,
    )
    if has_item:
        fields = [
            ("目标价", str(view.get("target") or "—")),
            ("有效期", str(view.get("expiry") or "—")),
            ("说明", str(view.get("detail") or "")),
        ]
    else:
        # The headline is already drawn above the panel; repeating it as a
        # labeled "target price" made the clear-all card read "目标价 3 条".
        fields = [("说明", str(view.get("detail") or ""))]
    y = info_y + 20
    for label, value in fields:
        if not value:
            continue
        draw.text((margin + 24, y), label, font=label_font, fill=muted)
        draw.text(
            (margin + 130, y - 4),
            _fit_text(
                draw,
                value,
                value_font if label != "说明" else body_font,
                width - (margin + 130) - margin - 10,
            ),
            font=value_font if label != "说明" else body_font,
            fill=body if label != "说明" else "#C6D3E2",
        )
        y += 42

    draw.line((margin, height - 88, width - margin, height - 88), fill="#26384A", width=1)
    draw.text(
        (margin, height - 68),
        "买断命中提醒后自动取消；竞拍命中只提醒｜/sz 关注列表 查看当前关注",
        font=footer_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 46,
        font_path,
        footer_font,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )
    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_watch_action_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_watch_created_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    icon_path: str | Path | None = None,
    width: int = 960,
) -> Path | None:
    """Render the confirmation for a newly created/updated price watch."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    try:
        eyebrow_font = _load_font(str(font_file), 14)
        title_font = _load_font(str(font_file), 42)
        subtitle_font = _load_font(str(font_file), 17)
        item_font = _load_font(str(font_file), 40)
        chip_font = _load_font(str(font_file), 15)
        target_label_font = _load_font(str(font_file), 15)
        target_font = _load_font(str(font_file), 44)
        body_font = _load_font(str(font_file), 18)
        small_font = _load_font(str(font_file), 14)
        footer_font = _load_font(str(font_file), 14)
    except Exception:
        return None

    margin = 52
    accent = "#54D6A1"
    body = "#E7EDF5"
    muted = "#8FA2B8"
    blue = "#4EA8FF"
    quality_color = str(view.get("quality_color") or accent)
    height = 720
    canvas = _card_canvas(width, height, alpha=242)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    draw.text((margin, 28), "STALZONE / PRICE WATCH", font=eyebrow_font, fill=accent)
    badge_text = "已生效"
    badge_w = 82
    draw.rounded_rectangle(
        (width - margin - badge_w, 38, width - margin, 72),
        radius=17,
        fill=accent,
    )
    draw.text(
        (width - margin - badge_w + 17, 45),
        badge_text,
        font=chip_font,
        fill="#07120D",
    )
    draw.rounded_rectangle((margin, 64, margin + 6, 118), radius=3, fill=accent)
    title = "关注已更新" if view.get("updated") else "关注已创建"
    draw.text((margin + 22, 54), title, font=title_font, fill=body)
    draw.text(
        (margin + 24, 110),
        f"神器价格关注 · {str(view.get('region') or 'EU').upper()} · 已开始监控"
        " · 官方限制：上架满 10 分钟才对外暴露",
        font=subtitle_font,
        fill="#A9BACD",
    )

    identity_y = 164
    icon_size = 108
    if icon_path is not None:
        try:
            _draw_candidate_icon_frame(canvas, draw, margin, identity_y, icon_size)
            canvas.alpha_composite(
                _load_normalized_icon(str(icon_path), icon_size),
                (margin, identity_y),
            )
        except Exception:
            icon_size = 0
    text_x = margin + (icon_size + 24 if icon_size else 0)
    draw.text(
        (text_x, identity_y + 30),
        _fit_text(
            draw,
            str(view.get("item_label") or ""),
            item_font,
            width - text_x - margin - 120,
        ),
        font=item_font,
        fill=quality_color,
    )
    panel_y = 306
    draw.rounded_rectangle(
        (margin, panel_y, width - margin, panel_y + 126),
        radius=16,
        fill="#0A131D",
        outline="#26384A",
        width=1,
    )
    draw.text((margin + 24, panel_y + 18), "目标价", font=target_label_font, fill=muted)
    draw.text(
        (margin + 24, panel_y + 44),
        _fit_text(draw, str(view.get("target") or ""), target_font, 560),
        font=target_font,
        fill=body,
    )
    draw.text(
        (width - margin - 24, panel_y + 24),
        "有效期至",
        font=target_label_font,
        fill=muted,
        anchor="ra",
    )
    draw.text(
        (width - margin - 24, panel_y + 50),
        str(view.get("expiry") or "—"),
        font=body_font,
        fill="#C6D3E2",
        anchor="ra",
    )

    rule_y = panel_y + 154
    box_gap = 18
    box_w = (width - margin * 2 - box_gap) // 2
    auction_alerts = bool(view.get("auction_alerts", True))
    rules = [
        ("买断命中", "发送提醒后自动取消该条关注；没买到需重新关注", accent),
        (
            "竞拍命中" if auction_alerts else "竞拍提醒已关闭",
            "只发送提醒，不取消关注；同挂单不重复提醒"
            if auction_alerts
            else "配置中已关闭，当前只监控买断价",
            "#FFB454",
        ),
    ]
    for index, (heading, text, color) in enumerate(rules):
        x = margin + index * (box_w + box_gap)
        draw.rounded_rectangle(
            (x, rule_y, x + box_w, rule_y + 82),
            radius=14,
            fill="#0A131D",
            outline="#26384A",
            width=1,
        )
        draw.rounded_rectangle((x + 18, rule_y + 18, x + 24, rule_y + 64), radius=3, fill=color)
        draw.text((x + 38, rule_y + 14), heading, font=body_font, fill=color)
        draw.text(
            (x + 38, rule_y + 44),
            _fit_text(draw, text, small_font, box_w - 56),
            font=small_font,
            fill=muted,
        )

    note = str(view.get("auction_note") or "").strip()
    if note:
        draw.text(
            (margin, rule_y + 108),
            _fit_text(draw, note, small_font, width - margin * 2),
            font=small_font,
            fill="#FFB454",
        )

    draw.line((margin, height - 92, width - margin, height - 92), fill="#26384A", width=1)
    draw.text(
        (margin, height - 72),
        "数据来自官方拍卖 API｜买断价可能已被抢购｜关注到期会自动清理",
        font=footer_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 48,
        font_path,
        footer_font,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )
    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_watch_created_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_watch_alert_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    icon_path: str | Path | None = None,
    width: int = 960,
) -> Path | None:
    """Render a price alert with an explicit buyout/auction badge."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    display_file = _find_display_font(font_path) or font_file
    try:
        eyebrow_font = _load_font(str(font_file), 14)
        badge_font = _load_font(str(font_file), 16)
        title_font = _load_font(str(display_file), 44)
        subtitle_font = _load_font(str(font_file), 17)
        item_font = _load_font(str(font_file), 44)
        chip_font = _load_font(str(font_file), 15)
        region_font = _load_font(str(font_file), 24)
        price_label_font = _load_font(str(font_file), 16)
        price_font = _load_font(str(font_file), 44)
        value_font = _load_font(str(font_file), 44)
        note_font = _load_font(str(font_file), 18)
        small_font = _load_font(str(font_file), 14)
        footer_font = _load_font(str(font_file), 14)
    except Exception:
        return None

    margin = 52
    accent = str(view.get("accent") or "#54D6A1")
    body = "#E7EDF5"
    muted = "#8FA2B8"
    blue = "#4EA8FF"
    quality_color = str(view.get("quality_color") or accent)
    note = str(view.get("note") or "")
    hint = str(view.get("hint") or "")
    note_lines = _wrap(note, note_font, width - margin * 2)[:3]
    hint_lines = _wrap(hint, small_font, width - margin * 2)[:2]
    height = 680 + max(0, len(note_lines) - 1) * 26 + max(0, len(hint_lines) - 1) * 20
    canvas = _card_canvas(width, height, alpha=242)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    draw.text((margin, 28), "STALZONE / PRICE ALERT", font=eyebrow_font, fill=accent)
    badge_text = str(view.get("title") or view.get("kind_label") or "价格提醒")
    badge_w = int(badge_font.getlength(badge_text)) + 32
    draw.rounded_rectangle((width - margin - badge_w, 40, width - margin, 76), radius=18, fill=accent)
    draw.text((width - margin - badge_w + 16, 48), badge_text, font=badge_font, fill="#07120D")
    draw.rounded_rectangle((margin, 66, margin + 6, 122), radius=3, fill=accent)
    draw.text((margin + 22, 56), "神器价格提醒", font=title_font, fill=body)
    draw.text(
        (margin + 24, 112),
        "官方限制：上架满 10 分钟才对外暴露 · 价格为卢布 · 买断可能已被抢购",
        font=subtitle_font,
        fill="#A9BACD",
    )

    identity_y = 164
    icon_size = 112
    icon_x = margin
    if icon_path is not None:
        try:
            _draw_candidate_icon_frame(canvas, draw, icon_x, identity_y, icon_size)
            canvas.alpha_composite(
                _load_normalized_icon(str(icon_path), icon_size),
                (icon_x, identity_y),
            )
        except Exception:
            icon_size = 0
    text_x = margin + (icon_size + 24 if icon_size else 0)
    identity_center = identity_y + (icon_size // 2 if icon_size else 28)
    region_text = str(view.get("region") or "EU").upper()
    region_w = int(region_font.getlength(region_text)) + 48
    region_h = 52
    region_right = width - margin
    region_left = region_right - region_w
    region_top = identity_center - region_h // 2
    draw.rounded_rectangle(
        (region_left, region_top, region_right, region_top + region_h),
        radius=26,
        fill="#0C1621",
        outline=accent,
        width=2,
    )
    draw.text(
        (region_left + region_w / 2, region_top + region_h / 2),
        region_text,
        font=region_font,
        fill=accent,
        anchor="mm",
    )
    draw.text(
        (text_x, identity_center - 26),
        _fit_text(
            draw,
            str(view.get("item_label") or ""),
            item_font,
            max(120, region_left - text_x - 26),
        ),
        font=item_font,
        fill=quality_color,
    )

    hero_y = 300
    draw.rounded_rectangle(
        (margin, hero_y, width - margin, hero_y + 160),
        radius=18,
        fill="#0A131D",
        outline="#26384A",
        width=1,
    )
    draw.text(
        (margin + 26, hero_y + 20),
        str(view.get("price_label") or "当前价格"),
        font=price_label_font,
        fill=muted,
    )
    price_text = f"{int(view.get('price') or 0):,}"
    target_text = f"≤ {int(view.get('target') or 0):,}"
    has_auction_buyout = (
        bool(view.get("buyout")) and view.get("kind") == "auction"
    )
    # Keep the price and target the same size (the user explicitly asked for
    # that).  The auction buyout is shown below the current auction price, so
    # it must not steal horizontal room from the target column.
    price_room = 420 - 26 - 14
    target_room = (width - margin - 24) - (margin + 450) - 14
    font_size = 44
    while font_size > 24:
        probe = _load_font(str(font_file), font_size)
        if (
            probe.getlength(price_text) <= price_room
            and probe.getlength(target_text) <= target_room
        ):
            break
        font_size -= 2
    price_font = _load_font(str(font_file), font_size)
    value_font = _load_font(str(font_file), font_size)
    draw.text((margin + 26, hero_y + 46), price_text, font=price_font, fill=accent)
    draw.line((margin + 420, hero_y + 24, margin + 420, hero_y + 136), fill="#33465A", width=1)
    draw.text((margin + 450, hero_y + 22), "目标价", font=price_label_font, fill=muted)
    draw.text(
        (margin + 450, hero_y + 50),
        target_text,
        font=value_font,
        fill=blue,
    )
    draw.text((margin + 450, hero_y + 116), str(view.get("remaining") or ""), font=chip_font, fill="#C6D3E2")
    if has_auction_buyout:
        draw.text(
            (margin + 26, hero_y + 104),
            "买断",
            font=chip_font,
            fill=muted,
        )
        draw.text(
            (margin + 66, hero_y + 101),
            f"{int(view['buyout']):,} 卢布",
            font=note_font,
            fill="#C6D3E2",
        )
    else:
        draw.text((margin + 26, hero_y + 116), "卢布", font=chip_font, fill=muted)

    note_y = hero_y + 188
    draw.text((margin, note_y), "提醒详情 / DETAILS", font=chip_font, fill=accent)
    note_y += 28
    for line in note_lines:
        draw.text((margin, note_y), line, font=note_font, fill=body)
        note_y += 26
    note_y += 8
    for line in hint_lines:
        draw.text((margin, note_y), line, font=small_font, fill=accent)
        note_y += 20

    draw.line((margin, height - 92, width - margin, height - 92), fill="#26384A", width=1)
    draw.text(
        (margin, height - 72),
        "数据来自官方拍卖 API｜买断价可能已被抢购｜估价与提醒仅供参考",
        font=footer_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 48,
        font_path,
        footer_font,
        max_bottom=height,
        more_tip=True,
        tip_x=margin,
    )
    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_watch_alert_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def render_emission_alert_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1200,
    height: int = 700,
) -> Path | None:
    """Render the proactive "emission started" alert in the same poster style."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
        or not view.get("headline")
    ):
        return None
    path = _find_display_font(font_path)
    if path is None:
        return None
    canvas = _emission_canvas(width, height)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    try:
        header_font = _load_font(str(path), 32)
        kicker_font = _load_font(str(path), 15)
        headline_font = _load_font(str(path), 66)
        clock_font = _load_font(str(path), 118)
        sub_font = _load_font(str(path), 21)
        small_font = _load_font(str(path), 16)
        chip_font = _load_font(str(path), 18)
        action_font = _load_font(str(path), 27)
        artifact_font = _load_font(str(path), 20)
        tip_font = _load_font(str(path), 14)
    except Exception:
        return None

    red = "#ff4b32"
    ember = "#ff9b5c"
    bone = "#f2e6d0"
    muted = "#b49a83"
    pad = 60
    centre = width / 2
    draw.rectangle((pad, 46, pad + 6, 90), fill=red)
    draw.text((pad + 22, 38), "STALZONE · 辐射风暴警报", font=header_font, fill=bone)
    draw.text(
        (width - pad, 44), f"{view.get('region', '')} · 自动监测",
        font=small_font, fill=muted, anchor="ra",
    )
    chip_text = "风暴进行中"
    chip_w = int(draw.textlength(chip_text, font=chip_font)) + 50
    chip_x = width - pad - chip_w
    draw.rounded_rectangle(
        (chip_x, 78, chip_x + chip_w, 116), radius=19,
        fill=(35, 8, 6, 220), outline=red, width=2,
    )
    draw.ellipse((chip_x + 14, 91, chip_x + 24, 101), fill=red)
    draw.text((chip_x + 32, 84), chip_text, font=chip_font, fill=red)

    draw.text(
        (centre, 154), "E M I S S I O N   D E T E C T E D",
        font=kicker_font, fill="#b34735", anchor="mm",
    )
    draw.text((centre, 204), "风暴已开始", font=headline_font, fill=bone, anchor="mm")

    clock = str(view.get("start_clock") or "--:--")
    clock_x = centre
    if ImageFilter is not None:
        halo_mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(halo_mask).text(
            (clock_x, 310), clock, font=clock_font, fill=255, anchor="mm"
        )
        halo_mask = halo_mask.filter(ImageFilter.GaussianBlur(25))
        halo = Image.new("RGBA", (width, height), (255, 55, 30, 255))
        halo.putalpha(halo_mask.point(lambda value: int(value * 0.5)))
        canvas.alpha_composite(halo)
    draw.text(
        (clock_x + 4, 316), clock, font=clock_font,
        fill=(0, 0, 0, 160), anchor="mm",
    )
    draw.text(
        (clock_x, 310), clock, font=clock_font, fill=red, anchor="mm",
        stroke_width=2, stroke_fill=(60, 5, 2, 255),
    )
    draw.text(
        (centre, 390),
        f"实际开始于 {view.get('start_date', '')}  ·  {view.get('region', '')}",
        font=sub_font, fill=bone, anchor="mm",
    )
    draw.text(
        (centre, 424),
        f"已持续 {view.get('elapsed_text', '—')}",
        font=small_font, fill=muted, anchor="mm",
    )
    draw.text(
        (centre, 466),
        str(view.get("artifact_notice") or "风暴结束后 30 分钟内将伴随神器爆发"),
        font=artifact_font, fill="#ffb27a", anchor="mm",
    )
    draw.text((centre, 506), "请尽快上线", font=action_font, fill=ember, anchor="mm")

    draw.line((pad, 546, width - pad, 546), fill=(150, 45, 30, 130), width=1)
    draw.text(
        (pad, 562),
        f"实际开始：{view.get('start_time', '')}",
        font=small_font, fill=muted,
    )
    draw.text(
        (width - pad, 562),
        "自动检测 · 官方 API · UTC+8",
        font=small_font, fill=muted, anchor="ra",
    )
    draw.text(
        (pad, height - 70),
        str(view.get("more_tip") or "更多功能：sz help 获取菜单"),
        font=tip_font,
        fill=muted,
    )
    draw.text(
        (pad, height - 42),
        str(view.get("artifact_tip") or "Tip：神器会在大世界的各处异常点中生成"),
        font=tip_font,
        fill=muted,
    )
    _draw_signature(
        draw,
        width,
        height - 58,
        path,
        small_font,
        max_bottom=height,
        more_tip=False,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_emission_alert_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_emission_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1200,
    height: int = 780,
) -> Path | None:
    """Render the emission query as a large doomsday-style count-up poster."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
        or not view.get("headline")
    ):
        return None
    path = _find_display_font(font_path)
    if path is None:
        return None

    canvas = _emission_canvas(width, height)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    try:
        header_font = _load_font(str(path), 32)
        sub_font = _load_font(str(path), 19)
        kicker_font = _load_font(str(path), 15)
        chip_font = _load_font(str(path), 21)
        label_font = _load_font(str(path), 54)
        detail_font = _load_font(str(path), 22)
        small_font = _load_font(str(path), 16)
        value_font = _load_font(str(path), 18)
    except Exception:
        return None

    alert_red = "#ff4b32"
    ember = "#ff8a4c"
    bone = "#f2e6d0"
    muted = "#a89684"
    dim_red = "#8f3d30"
    pad = 60
    centre_x = width / 2
    state_key = str(view.get("state_key") or "unknown")
    state_label = str(view.get("state_label") or "暂无数据")
    active = state_key == "active"
    state_color = alert_red if active else ("#d9a05c" if state_key == "idle" else muted)

    draw.rectangle((pad, 50, pad + 6, 94), fill=alert_red)
    draw.text((pad + 22, 42), "STALZONE · 辐射爆发", font=header_font, fill=bone)
    draw.text(
        (pad, 92),
        f"{view.get('region', '')}｜{view.get('now', '')} UTC+8",
        font=sub_font,
        fill=muted,
    )

    draw.text(
        (width - pad, 48),
        "R A D I A T I O N   A L E R T",
        font=kicker_font,
        fill=dim_red,
        anchor="ra",
    )
    chip_text = state_label
    chip_width = int(draw.textlength(chip_text, font=chip_font)) + 58
    chip_x = width - pad - chip_width
    chip_y = 80
    draw.rounded_rectangle(
        (chip_x, chip_y, chip_x + chip_width, chip_y + 42),
        radius=21,
        fill=(28, 7, 6, 205),
        outline=state_color,
        width=2,
    )
    draw.ellipse(
        (chip_x + 16, chip_y + 15, chip_x + 26, chip_y + 25),
        fill=state_color,
    )
    draw.text(
        (chip_x + 34, chip_y + 8),
        chip_text,
        font=chip_font,
        fill=state_color,
    )

    kicker = (
        "C U R R E N T   E M I S S I O N"
        if active
        else "T I M E   S I N C E   L A S T   E M I S S I O N"
    )
    draw.text((centre_x, 180), kicker, font=kicker_font, fill=dim_red, anchor="mm")

    headline = str(view["headline"])
    label_y = 232
    draw.text((centre_x, label_y), headline, font=label_font, fill=bone, anchor="mm")
    label_width = draw.textlength(headline, font=label_font)
    for direction in (-1, 1):
        inner = centre_x + direction * (label_width / 2 + 28)
        outer = inner + direction * 76
        draw.line((inner, label_y, outer, label_y), fill=(150, 50, 35, 180), width=2)

    elapsed = str(view.get("elapsed_text") or "暂无数据")
    time_size = 118
    max_time_width = width - pad * 2 - 80
    while time_size > 54:
        time_font = _load_font(str(path), time_size)
        if draw.textlength(elapsed, font=time_font) <= max_time_width:
            break
        time_size -= 4
    time_font = _load_font(str(path), time_size)
    time_y = 358
    if ImageFilter is not None:
        halo_mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(halo_mask).text(
            (centre_x, time_y),
            elapsed,
            font=time_font,
            fill=255,
            anchor="mm",
        )
        halo_mask = halo_mask.filter(ImageFilter.GaussianBlur(24))
        halo = Image.new("RGBA", (width, height), (255, 55, 30, 255))
        halo.putalpha(halo_mask.point(lambda value: int(value * 0.55)))
        canvas.alpha_composite(halo)
    draw.text(
        (centre_x + 4, time_y + 6),
        elapsed,
        font=time_font,
        fill=(0, 0, 0, 165),
        anchor="mm",
    )
    draw.text(
        (centre_x, time_y),
        elapsed,
        font=time_font,
        fill=alert_red,
        anchor="mm",
        stroke_width=2,
        stroke_fill=(60, 5, 2, 255),
    )

    rule_y = 452
    draw.line(
        (centre_x - 250, rule_y, centre_x + 250, rule_y),
        fill=(150, 45, 30, 150),
        width=2,
    )
    draw.text(
        (centre_x, 492),
        _fit_text(draw, str(view.get("reference_line") or ""), detail_font, width - pad * 2),
        font=detail_font,
        fill=bone,
        anchor="mm",
    )
    details = view.get("details") or []
    for index, line in enumerate(details[:2]):
        draw.text(
            (centre_x, 534 + index * 32),
            _fit_text(draw, str(line), value_font, width - pad * 2),
            font=value_font,
            fill=muted,
            anchor="mm",
        )

    bottom_y = 650
    draw.text(
        (pad + 10, bottom_y),
        f"状态：{state_label}",
        font=value_font,
        fill=state_color,
    )
    draw.text(
        (width - pad - 10, bottom_y),
        f"区服：{view.get('region', '')}",
        font=value_font,
        fill=muted,
        anchor="ra",
    )

    footer = _fit_text(
        draw,
        str(view.get("footer") or ""),
        small_font,
        width - pad * 2 - 280,
    )
    draw.text((pad + 10, 694), footer, font=small_font, fill=muted)
    _draw_signature(
        draw,
        width,
        height - 62,
        path,
        small_font,
        right_margin=62,
        max_bottom=height,
        tip_color=muted,
        tip_x=pad,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_emission_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_help_card(
    *,
    region: str = "EU",
    demo: bool = False,
    version: str = "",
    font_path: str | None = None,
    background_path: str | Path | None = None,
    output: str | Path | None = None,
) -> Path | None:
    """Render the full help menu as a cached, wallpaper-backed card."""
    if Image is None or ImageDraw is None or ImageFont is None:
        return None
    font_file = find_cjk_font(font_path)
    if font_file is None:
        return None
    if (
        ImageEnhance is None
        or ImageFilter is None
        or ImageOps is None
    ):
        return None
    try:
        title_font = _load_font(str(font_file), 64)
        subtitle_font = _load_font(str(font_file), 24)
        chip_font = _load_font(str(font_file), 19)
        tag_font = _load_font(str(font_file), 18)
        command_font = _load_font(str(font_file), 23)
        desc_font = _load_font(str(font_file), 19)
        index_font = _load_font(str(font_file), 40)
        small_font = _load_font(str(font_file), 17)
    except Exception:
        return None

    width, height = HELP_WIDTH, HELP_HEIGHT
    background = Path(background_path) if background_path else _CARD_BACKGROUND
    try:
        canvas = Image.open(background).convert("RGB")
        canvas = _fit_background(canvas, width, height)
        canvas = ImageEnhance.Brightness(canvas).enhance(0.64)
        canvas = canvas.filter(ImageFilter.GaussianBlur(1.1))
        canvas = canvas.convert("RGBA")
    except Exception:
        canvas = Image.new("RGBA", (width, height), (8, 14, 22, 255))

    shade = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.rectangle((0, 0, width, height), fill=(4, 8, 14, 95))
    sd.rectangle((0, 0, width, 200), fill=(3, 7, 12, 80))
    sd.rectangle((0, height - 120, width, height), fill=(3, 7, 12, 95))
    canvas = Image.alpha_composite(canvas, shade)

    chips = [
        f"{region.upper()} · {'演示环境' if demo else '生产环境'}",
        "UTC+8",
        f"v{version}" if version else "STALZONE",
    ]
    chip_boxes: list[tuple[str, int, int, int, int]] = []
    chip_right = width - 60
    for text in reversed(chips):
        chip_w = int(chip_font.getlength(text)) + 34
        chip_boxes.append((text, chip_right - chip_w, 52, chip_w, 38))
        chip_right -= chip_w + 10
    chip_boxes.reverse()

    modules = [
        (
            "拍卖行",
            "AUCTION",
            "/sz 拍卖 <物品> [品质] [词条] [区服]",
            [
                "在售/历史；区服放最后；翻页 /sz 拍卖历史",
                "武器模块：粉 抑制器；模块核心：蓝",
            ],
            ACCENT,
        ),
        (
            "辐射爆发",
            "EMISSION",
            "/sz 风暴 [区服] · /sz 暴风雪",
            ["查看风暴状态｜订阅 /sz 风暴订阅", "手动暴风雪提醒需 /sz 暴风雪确认"],
            GREEN,
        ),
        (
            "玩家资料",
            "PLAYER",
            "/sz 玩家 <角色名/UUID> [区服]",
            ["查看角色资料、战队与区服", "可指定 EU/RU/NA/SEA/NEA，默认配置区服"],
            "#4EA8FF",
        ),
        (
            "价格关注",
            "PRICE WATCH",
            "/sz 关注 <神器> <品质> +等级 <目标价>",
            ["等级/品质为下限；买断命中后取消，竞拍只提醒", "上架满 10 分钟才可见｜列表 /sz 关注列表"],
            "#54D6A1",
        ),
        (
            "物品图鉴",
            "ITEM",
            "/sz 物品 <名称/ID> [品质] [类型]",
            ["查看属性、描述和 ID；图标 /sz 图标 <名称/ID>", "筛选示例：准镜 红 瞄具"],
            "#FFD166",
        ),
        (
            "调整历史",
            "BALANCE",
            "/sz 调整 <装备>",
            ["查看官方平衡调整历史", "覆盖 2023-2026 武器/神器/配件"],
            "#FF9D5C",
        ),
        (
            "通行证计算",
            "PASS",
            "/sz 通行证计算 <等级> <每日> [超载总数] <天数> [周天数]",
            ["计算通行证经验与等级预测", "超载总数按每日上限 15 扣除；支持剩余/每周天数"],
            "#B69CFF",
        ),
        (
            "其他",
            "MORE",
            "/sz 效果 · /sz 千里眼 · /sz 军械库 · /sz 估价",
            [
                "负面效果公式（流血/中毒/燃烧/压制）、赛季活动、军械库、估价",
                "名称管理：起别名 / 改名 / 别名列表（管理员/群管）",
            ],
            "#8FA2B8",
        ),
    ]
    card_w = (width - 120 - 24) // 2
    card_h = 180
    start_y = 214
    row_gap = 20
    cards: list[tuple[int, str, str, str, list[str], str, int, int]] = []
    for index, (tag, code, command, lines, color) in enumerate(modules, 1):
        x = 60 + ((index - 1) % 2) * (card_w + 24)
        y = start_y + ((index - 1) // 2) * (card_h + row_gap)
        cards.append((index, tag, code, command, lines, color, x, y))

    panels = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panels)
    for _text, x, y, chip_w, chip_h in chip_boxes:
        pd.rounded_rectangle(
            (x, y, x + chip_w, y + chip_h),
            radius=19,
            fill=(5, 10, 17, 155),
            outline=(255, 255, 255, 36),
            width=1,
        )
    for _index, _tag, _code, _command, _lines, _color, x, y in cards:
        pd.rounded_rectangle(
            (x, y, x + card_w, y + card_h),
            radius=20,
            fill=(7, 13, 21, 176),
            outline=(255, 255, 255, 30),
            width=1,
        )
    canvas = Image.alpha_composite(canvas, panels)
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle((18, 18, width - 18, height - 18), radius=30, outline="#334353", width=2)
    draw.rounded_rectangle((60, 54, 68, 120), radius=4, fill=ACCENT)
    draw.text((90, 30), "STALZONE", font=title_font, fill=TEXT)
    draw.text(
        (92, 112),
        "数据查询帮助  ·  斜杠可省略，sz 后加空格即可触发",
        font=subtitle_font,
        fill="#C6D3E2",
    )
    for text, x, y, chip_w, chip_h in chip_boxes:
        draw.text((x + 17, y + 8), text, font=chip_font, fill="#DCE7F3")
    draw.line((60, 186, width - 60, 186), fill="#3A4A5C", width=1)

    for index, tag, code, command, lines, color, x, y in cards:
        draw.rounded_rectangle((x + 22, y + 24, x + 28, y + card_h - 24), radius=3, fill=color)
        draw.text((x + 48, y + 20), f"{tag}  /  {code}", font=tag_font, fill=color)
        draw.text(
            (x + card_w - 76, y + 12),
            f"{index:02d}",
            font=index_font,
            fill="#5B6C80",
        )
        fitted = _fit_text(draw, command, command_font, card_w - 150)
        draw.text((x + 48, y + 56), fitted, font=command_font, fill="#F2F6FB")
        for line_index, line in enumerate(lines):
            fitted_line = _fit_text(draw, line, desc_font, card_w - 100)
            draw.text(
                (x + 48, y + 102 + line_index * 28),
                fitted_line,
                font=desc_font,
                fill="#A9BACD",
            )

    draw.line((60, 1018, width - 60, 1018), fill="#2A3A4A", width=1)

    footer = "数据：STALZONE 官方 API｜时间：UTC+8｜玩家/战队/风暴可加区服 EU/RU/NA/SEA/NEA｜背景：可配置官方壁纸"
    draw.text((60, 1030), footer, font=small_font, fill="#8FA2B8")
    _draw_signature(
        draw,
        width,
        1052,
        font_file,
        small_font,
        right_margin=60,
        max_bottom=height,
        more_tip=False,
    )

    if output is not None:
        target = Path(output)
        temporary: Path | None = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".tmp")
            canvas.convert("RGB").save(temporary, "PNG", compress_level=1)
            temporary.replace(target)
            return target
        except OSError:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    target = out_dir / f"sz_help_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(target, "PNG", compress_level=1)
    except OSError:
        return None
    return target


def rank_color(rank: Any) -> str | None:
    return RANK_COLORS.get(str(rank or "").strip().lower())


def item_color(meta: dict[str, Any] | None) -> str:
    meta = meta if isinstance(meta, dict) else {}
    mapped = ITEM_COLOR_MAP.get(str(meta.get("color") or "").strip().upper())
    if mapped:
        return mapped
    return rank_color(meta.get("rank")) or TEXT


def _draw_signature(
    draw: Any,
    width: int,
    y: int,
    font_path: str | Path | None = None,
    fallback_font: Any = None,
    *,
    right_margin: int = PAD,
    max_bottom: int | None = None,
    more_tip: bool = True,
    tip_color: str = MUTED,
    tip_x: int = PAD,
) -> int:
    """Draw the bottom-right artistic signature with a shared text baseline."""
    if ImageFont is None:
        return y
    if max_bottom is not None:
        # Keep the signature and the shared-baseline tip inside the rounded
        # border (inset 12px) with a small visible margin.
        y = max(0, min(y, int(max_bottom) - SIGNATURE_HEIGHT - 16))
    art_path = _find_artist_font(font_path)
    name_path = find_cjk_font(str(font_path) if font_path else None)
    if art_path is None and name_path is None:
        return y
    try:
        art_font = _load_font(str(art_path or name_path), 28)
        name_font = (
            _load_font(str(name_path), 19)
            if name_path is not None
            else fallback_font
        )
    except Exception:
        if fallback_font is None:
            return y
        art_font = fallback_font
        name_font = fallback_font
    if name_font is None:
        name_font = art_font
    art_ascent, art_descent = art_font.getmetrics()
    name_ascent, name_descent = name_font.getmetrics()
    baseline = y + max(art_ascent, name_ascent)
    if more_tip:
        tip_font = None
        for size in (15, 14):
            try:
                tip_font = _load_font(str(name_path or art_path), size)
                break
            except Exception:
                continue
        if tip_font is None and fallback_font is not None:
            tip_font = fallback_font
        if tip_font is not None:
            tip_ascent, _ = tip_font.getmetrics()
            draw.text(
                (tip_x, baseline - tip_ascent),
                MORE_FEATURES_TIP,
                font=tip_font,
                fill=tip_color,
            )
    if CREATOR_WATERMARK_HIDDEN:
        return y
    prefix_w = draw.textlength(SIGNATURE_PREFIX, font=art_font)
    gap = 9
    name_w = draw.textlength(SIGNATURE_NAME, font=name_font)
    total_w = prefix_w + gap + name_w
    x = max(16, width - right_margin - int(total_w))
    art_top = baseline - art_ascent
    name_top = baseline - name_ascent
    # Soft drop shadow + gold script text; both parts share one baseline.
    draw.text(
        (x + 1, art_top + 2),
        SIGNATURE_PREFIX,
        font=art_font,
        fill="#3b2d18",
    )
    draw.text(
        (x, art_top),
        SIGNATURE_PREFIX,
        font=art_font,
        fill=SIGNATURE_COLOR,
    )
    draw.text(
        (x + prefix_w + gap + 1, name_top + 1),
        SIGNATURE_NAME,
        font=name_font,
        fill="#3b2d18",
    )
    draw.text(
        (x + prefix_w + gap, name_top),
        SIGNATURE_NAME,
        font=name_font,
        fill="#d9c79f",
    )
    return max(
        y + SIGNATURE_HEIGHT,
        baseline + max(art_descent, name_descent) + 2,
    )


def _color_is_dark(color: str) -> bool:
    value = str(color or "").lstrip("#")
    if len(value) != 6:
        return False
    try:
        red, green, blue = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return False
    return (red * 299 + green * 587 + blue * 114) / 255000 < 0.26


def _draw_pda_line(
    draw: Any,
    x: int,
    y: int,
    line: str,
    font: Any,
    default_color: str = TEXT,
) -> int:
    """Draw one PDA-formatted line and return its width."""
    start = x
    for run, color in parse_pda_segments(line, default_color):
        if not run:
            continue
        if _color_is_dark(color):
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                draw.text((x + dx, y + dy), run, font=font, fill="#9DB0C2")
        draw.text((x, y), run, font=font, fill=color)
        x += int(draw.textlength(run, font=font))
    return x - start


def _profile_bio_layout(
    view: dict[str, Any],
    width: int,
    body_font: Any,
    mono_path: Path | None,
    cjk_mono_path: Path | None = None,
) -> dict[str, Any]:
    raw_lines = [line.rstrip() for line in str(view.get("bio") or "").splitlines()]
    while raw_lines and not raw_lines[0].strip():
        raw_lines.pop(0)
    while raw_lines and not raw_lines[-1].strip():
        raw_lines.pop()
    raw_lines = raw_lines[:22]
    plain_lines = [strip_pda_formatting(line) for line in raw_lines]
    art_like = any(
        len(line) > 55 or (len(line) > 20 and line.count("  ") >= 3)
        for line in plain_lines
    )
    has_cjk = any(re.search(r"[一-鿿]", line) for line in plain_lines)
    max_width = width - 2 * PAD - 36
    art_path = (cjk_mono_path or mono_path) if has_cjk else mono_path
    if art_like and art_path is not None:
        size = 13
        font = _load_font(str(art_path), size)
        while size > 8 and max(
            (font.getlength(line) for line in plain_lines), default=0
        ) > max_width:
            size -= 1
            font = _load_font(str(art_path), size)
        line_h = size + 4
    elif art_like:
        font = body_font
        line_h = 20
    else:
        font = body_font
        line_h = 26
    return {
        "lines": raw_lines,
        "font": font,
        "line_h": line_h,
        "height": 36 + len(raw_lines) * line_h if raw_lines else 0,
        "art_like": art_like,
    }


def _profile_fact(
    draw: Any,
    x: int,
    y: int,
    label: str,
    value: str,
    label_font: Any,
    value_font: Any,
    max_width: int,
) -> None:
    draw.text((x, y), label, font=label_font, fill=MUTED)
    label_width = int(draw.textlength(label, font=label_font))
    fitted = _fit_text(draw, value, value_font, max(40, max_width - label_width - 12))
    draw.text((x + label_width + 10, y), fitted, font=value_font, fill=TEXT)


def _draw_section_heading(draw: Any, x: int, y: int, text: str, fnt: Any, accent: str = ACCENT) -> None:
    """Draw a section label with the accent aligned to the actual glyph box."""
    draw.text((x + 12, y), text, font=fnt, fill=TEXT)
    try:
        bbox = fnt.getbbox(text)
        top = y + int(bbox[1])
        bottom = y + int(bbox[3])
    except Exception:
        top, bottom = y + 2, y + 20
    if bottom - top < 12:
        top, bottom = y + 2, y + 20
    draw.rounded_rectangle((x, top, x + 4, bottom), radius=2, fill=accent)


def render_profile_card(
    view: dict[str, Any],
    *,
    font_path: str | None = None,
) -> Path | None:
    """Render the selected tactical-dossier profile layout."""
    if Image is None or ImageDraw is None or ImageFont is None:
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None
    display_path = _find_display_font(font_path) or path
    mono_path = find_mono_font(path)
    cjk_mono_path = find_cjk_mono_font(path)
    try:
        title_font = _load_font(str(display_path), 37)
        section_font = _load_font(str(path), 21)
        body_font = _load_font(str(path), 20)
        small_font = _load_font(str(path), 15)
        label_font = _load_font(str(path), 13)
        chip_font = _load_font(str(path), 14)
        metric_font = _load_font(str(path), 17)
        score_font = _load_font(str(display_path), 54)
        hero_score_font = _load_font(str(display_path), 48)
        pvp_label_font = _load_font(str(display_path), 18)
        meta_label_font = _load_font(str(path), 16)
        meta_value_font = _load_font(str(path), 17)
        combat_label_font = _load_font(str(path), 18)
        combat_value_font = _load_font(str(path), 20)
        stat_label_font = _load_font(str(path), 18)
        stat_value_font = _load_font(str(path), 19)
        achievement_font = _load_font(str(path), 16)
        mono_font = _load_font(str(mono_path or path), 14)
    except Exception:
        return None

    width = 1200
    left_x, left_w = PAD, 330
    right_x = 408
    right_w = width - right_x - PAD
    header_y = 36
    divider_y = 68
    content_y = 104

    bio = _profile_bio_layout(
        view, right_w + 2 * PAD, body_font, mono_path, cjk_mono_path
    )
    bio_lines = bio.get("lines") or []
    bio_height = int(bio.get("height") or 0)
    stat_rows = [str(row) for row in (view.get("stat_rows") or [])]
    stat_note = ""
    if stat_rows and stat_rows[-1].startswith("另有"):
        stat_note = stat_rows.pop()
    per_col = max(1, (len(stat_rows) + 1) // 2)
    stats_height = per_col * 36
    achievements = [str(x) for x in (view.get("achievements") or [])]
    hq = view.get("hq") if isinstance(view.get("hq"), dict) else None
    ach_y = 692
    ach_chip_h = 44
    ach_gap = 10
    ach_block_h = len(achievements) * ach_chip_h + max(0, len(achievements) - 1) * ach_gap if achievements else 0
    ach_end = ach_y + 30 + ach_block_h if achievements else 0

    y = content_y
    if bio_height:
        y += 42 + bio_height + 28
    y += 42 + 128 + 24  # combat heading + panel + gap
    y += 42 + stats_height + (24 if stat_note else 0) + 28
    right_end = y
    height = max(1120, right_end + 110, ach_end + 300 if achievements else 0)

    image = _card_canvas(width, height, alpha=232)
    if image is None:
        return None
    draw = ImageDraw.Draw(image)

    draw.text(
        (PAD, header_y), "STALZONE / PLAYER DOSSIER",
        font=mono_font, fill="#7FC4FF",
    )
    draw.text(
        (width - PAD, header_y), f"{view.get('region', '')} · PUBLIC RECORD",
        font=mono_font, fill=MUTED, anchor="ra",
    )
    draw.line((PAD, divider_y, width - PAD, divider_y), fill=(90, 110, 130, 90), width=1)

    # Left identity rail. Keep it dark: no full-height accent stripe.
    rail_top = 92
    rail_bottom = height - 44
    draw.rounded_rectangle(
        (left_x, rail_top, left_x + left_w, rail_bottom),
        radius=18, fill=(8, 14, 23, 215),
        outline=(100, 130, 160, 85), width=1,
    )
    faction_path = faction_icon_path(str(view.get("alliance_raw") or ""))
    if faction_path is not None:
        try:
            faction = Image.open(faction_path).convert("RGBA")
            bbox = faction.getchannel("A").getbbox()
            if bbox:
                faction = faction.crop(bbox)
            faction.thumbnail((176, 176), Image.LANCZOS)
            fx = left_x + (left_w - faction.width) // 2
            image.alpha_composite(faction, (fx, rail_top + 58))
        except Exception:
            pass
    faction_label = f"{view.get('alliance', '未知')} / {str(view.get('alliance_raw') or '').upper()}"
    draw.text(
        (left_x + left_w // 2, rail_top + 190),
        faction_label,
        font=chip_font, fill="#FFD166", anchor="ma",
    )
    raw_name = str(view.get("name") or "未知")
    name_size = 37
    name_font = title_font
    while name_size > 22 and name_font.getlength(raw_name) > left_w - 34:
        name_size -= 1
        name_font = _load_font(str(display_path), name_size)
    draw.text(
        (left_x + left_w // 2, rail_top + 218),
        _fit_text(draw, raw_name, name_font, left_w - 34),
        font=name_font, fill=TEXT, anchor="ma",
    )

    region_text = f"区服 {str(view.get('region') or '未知').upper()}"
    region_w = int(draw.textlength(region_text, font=chip_font)) + 26
    chip_x = left_x + (left_w - region_w) // 2
    draw.rounded_rectangle(
        (chip_x, rail_top + 290, chip_x + region_w, rail_top + 322),
        radius=16, fill=(18, 39, 57, 235),
        outline=(90, 160, 210, 160), width=1,
    )
    draw.text((chip_x + 13, rail_top + 297), region_text, font=chip_font, fill="#9FD4FF")
    draw.line(
        (left_x + 24, rail_top + 338, left_x + left_w - 24, rail_top + 338),
        fill=(110, 135, 160, 70), width=1,
    )

    meta_rows = [
        ("战队", str(view.get("clan_label") or "无")),
        ("职位", str(view.get("clan_rank") or "—")),
        (
            "战队等级",
            str(
                view.get("clan_level")
                if view.get("clan_level") is not None
                else ("未公开" if view.get("has_clan") else "—")
            ),
        ),
        ("最后登录", str(view.get("last_login") or "未知").replace(" UTC+8", "")),
    ]
    my = rail_top + 360
    for key, value in meta_rows:
        draw.text((left_x + 26, my), key, font=meta_label_font, fill="#B4C6D6")
        fitted = _fit_text(draw, value, meta_value_font, left_w - 100)
        draw.text(
            (left_x + left_w - 26 - int(draw.textlength(fitted, font=meta_value_font)), my),
            fitted, font=meta_value_font, fill=TEXT,
        )
        my += 48

    if achievements:
        _draw_section_heading(
            draw, left_x + 24, ach_y, "展示成就 / ACHIEVEMENTS",
            _load_font(str(path), 15), "#FFD166",
        )
        cy = ach_y + 30
        for item in achievements:
            draw.rounded_rectangle(
                (left_x + 24, cy, left_x + left_w - 24, cy + ach_chip_h),
                radius=12, fill=(17, 25, 34, 235), outline=(82, 104, 124, 90), width=1,
            )
            draw.ellipse((left_x + 39, cy + 18, left_x + 47, cy + 26), fill="#9DB8CC")
            draw.text(
                (left_x + 58, cy + 11),
                _fit_text(draw, item, achievement_font, left_w - 100),
                font=achievement_font, fill="#DCE6EF",
            )
            cy += ach_chip_h + ach_gap

    source_y = max(rail_top + 680, rail_bottom - 220)
    draw.text((left_x + 28, source_y), "记录来源", font=label_font, fill=MUTED)
    draw.text((left_x + 28, source_y + 22), "官方公开资料 + StalzoneHQ", font=small_font, fill=TEXT)
    draw.text(
        (left_x + 28, source_y + 46),
        f"查询时间 {view.get('now', '')} UTC+8", font=small_font, fill=MUTED,
    )

    # Right-hand content column.
    ry = content_y
    if bio_height:
        _draw_section_heading(
            draw, right_x, ry, "简介 / STATUS", section_font, "#FFD166"
        )
        panel_y = ry + 42
        draw.rounded_rectangle(
            (right_x, panel_y, right_x + right_w, panel_y + bio_height),
            radius=14, fill=(7, 13, 21, 155),
            outline=(82, 104, 126, 75), width=1,
        )
        line_y = panel_y + 18
        for line in bio_lines:
            _draw_pda_line(draw, right_x + 18, line_y, line, bio["font"], "#E2EBF5")
            line_y += int(bio.get("line_h") or 17)
        ry += 42 + bio_height + 28

    section_y = ry
    _draw_section_heading(
        draw, right_x, section_y, "战斗概览 / COMBAT", section_font, "#FFD166"
    )
    panel_y = section_y + 40
    draw.rounded_rectangle(
        (right_x, panel_y, right_x + right_w, panel_y + 128),
        radius=14, fill=(12, 19, 28, 195),
        outline=(78, 98, 118, 70), width=1,
    )
    if hq:
        draw.text((right_x + 22, panel_y + 13), "PvP SCORE", font=pvp_label_font, fill="#F0D49C")
        draw.text((right_x + 20, panel_y + 40), f"{hq.get('score', 0):,}", font=hero_score_font, fill="#FFD166")
        values = [
            ("击杀", f"{hq.get('kills', 0):,}"),
            ("助攻", f"{hq.get('assists', 0):,}"),
            ("PvP 死亡", f"{hq.get('deaths', 0):,}"),
            ("K/D", f"{hq.get('kd', 0):.2f}"),
        ]
        for index, (key, value) in enumerate(values):
            mx = right_x + 258 + index * 116
            draw.text((mx, panel_y + 22), key, font=combat_label_font, fill="#B4C6D6")
            draw.text((mx, panel_y + 48), value, font=combat_value_font, fill=TEXT)
    else:
        draw.text((right_x + 22, panel_y + 42), "暂无 PvP 统计", font=body_font, fill=MUTED)
    ry = panel_y + 128 + 24
    section_label_y = ry
    _draw_section_heading(
        draw, right_x, section_label_y, "官方统计 / STATISTICS", section_font, "#FFD166"
    )
    stats_y = section_label_y + 42
    col_w = right_w // 2
    for index, row in enumerate(stat_rows):
        label_text, sep, value = row.partition("：")
        if not sep:
            label_text, value = row, ""
        col = index // per_col
        row_index = index % per_col
        xx = right_x + col * col_w
        yy = stats_y + row_index * 36
        draw.text((xx, yy), _fit_text(draw, label_text, stat_label_font, col_w - 90), font=stat_label_font, fill="#B4C6D6")
        draw.text((xx + col_w - 20, yy), value, font=stat_value_font, fill=TEXT, anchor="ra")
    if stat_note:
        draw.text((right_x, stats_y + per_col * 36 + 4), stat_note, font=label_font, fill=MUTED)
    ry = stats_y + per_col * 36 + (24 if stat_note else 0) + 28

    footer_y = height - 100
    draw.line((right_x, footer_y, right_x + right_w, footer_y), fill=(90, 110, 130, 65), width=1)
    draw.text((right_x, footer_y + 15), "STALZONE · 玩家档案", font=small_font, fill=MUTED)
    draw.text(
        (right_x, footer_y + 37),
        "数据：STALZONE 官方公开 API｜PvP：StalzoneHQ 公式｜时间：UTC+8",
        font=small_font, fill=MUTED,
    )
    _draw_signature(
        draw,
        width,
        footer_y + 62,
        path,
        small_font,
        max_bottom=height,
        tip_x=60,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_profile_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        image.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_diag_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
) -> Path | None:
    """Render a dense, readable diagnostics dashboard."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None
    mono_path = find_mono_font(path)
    display_path = _find_display_font(font_path) or path
    try:
        title_font = _load_font(str(display_path), 34)
        section_font = _load_font(str(path), 20)
        body_font = _load_font(str(path), 15)
        label_font = _load_font(str(path), 13)
        small_font = _load_font(str(path), 12)
        mono_font = _load_font(str(mono_path or path), 12)
        metric_font = _load_font(str(display_path), 31)
        chip_font = _load_font(str(path), 13)
    except Exception:
        return None

    def text_width(value: Any, fnt: Any) -> int:
        return int(draw.textlength(str(value), font=fnt))

    width = 1200
    groups = [
        group for group in (view.get("groups") or [])
        if isinstance(group, dict)
    ]
    left = [g for g in groups if g.get("column") != 1]
    right = [g for g in groups if g.get("column") == 1]
    col_x = (PAD, 610)
    col_w = (540, 544)
    body_top = 322

    def group_height(group: dict[str, Any]) -> int:
        return 38 + len(group.get("rows") or []) * 29 + 12

    left_groups_h = sum(group_height(g) for g in left)
    right_h = sum(group_height(g) for g in right)
    summary_h = 160
    left_h = left_groups_h + summary_h + 12
    body_h = max(left_h, right_h)
    footer_h = 102
    height = max(1040, body_top + body_h + footer_h)
    canvas = _card_canvas(width, height, alpha=234)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    accent = "#5AD1FF"
    state_key = str(view.get("status_key") or "ok")
    state_color = {
        "ok": "#69F0B0",
        "warn": "#FFD166",
        "bad": "#FF7A7A",
    }.get(state_key, "#A9B8C8")
    draw.text((PAD, 34), "STALZONE · 运行状态", font=title_font, fill=TEXT)
    status_text = str(view.get("status") or "未知")
    chip_w = text_width(status_text, chip_font) + 38
    chip_x = width - PAD - chip_w
    draw.rounded_rectangle(
        (chip_x, 34, chip_x + chip_w, 70), radius=18,
        fill=(16, 24, 28, 230), outline=_rgba_value(state_color, 160), width=1,
    )
    draw.ellipse((chip_x + 13, 46, chip_x + 21, 54), fill=state_color)
    draw.text((chip_x + 27, 41), status_text, font=chip_font, fill=state_color)
    draw.text(
        (PAD, 82),
        f"插件 {view.get('version', '?')}  ·  Python {view.get('python', '?')}  ·  {view.get('system', '?')}",
        font=body_font, fill="#C7D5E4",
    )
    draw.text(
        (width - PAD, 82),
        f"{view.get('region', '?')} · {view.get('env', '?')} · {view.get('now', '?')} UTC+8",
        font=small_font, fill=MUTED, anchor="ra",
    )
    draw.line((PAD, 112, width - PAD, 112), fill=(90, 110, 130, 80), width=1)

    # Health strip
    health_items = list(view.get("health") or [])
    if health_items:
        gap = 8
        cell_w = (width - 2 * PAD - gap * (len(health_items) - 1)) // len(health_items)
        for index, (label, state, detail) in enumerate(health_items):
            hx = PAD + index * (cell_w + gap)
            color = {"ok": "#69F0B0", "warn": "#FFD166", "bad": "#FF7A7A"}.get(state, "#A9B8C8")
            text = _fit_text(draw, f"{label} {detail}", small_font, cell_w - 32)
            draw.rounded_rectangle(
                (hx, 128, hx + cell_w, 156), radius=14,
                fill=(15, 24, 33, 220), outline=_rgba_value(color, 90), width=1,
            )
            draw.ellipse((hx + 10, 138, hx + 16, 144), fill=color)
            draw.text((hx + 23, 133), text, font=small_font, fill=color)

    # Top metrics
    metrics = [m for m in (view.get("metrics") or []) if isinstance(m, dict)][:4]
    tile_gap = 12
    tile_w = (width - 2 * PAD - tile_gap * max(0, len(metrics) - 1)) // max(1, len(metrics))
    for index, metric in enumerate(metrics):
        x = PAD + index * (tile_w + tile_gap)
        y = 176
        draw.rounded_rectangle(
            (x, y, x + tile_w, y + 94), radius=12,
            fill=(11, 20, 30, 220), outline=(70, 96, 118, 75), width=1,
        )
        draw.text((x + 16, y + 12), str(metric.get("label") or ""), font=label_font, fill=MUTED)
        draw.text((x + 15, y + 38), str(metric.get("value") or "—"), font=metric_font, fill=accent)
        unit = str(metric.get("unit") or "")
        if unit:
            draw.text((x + 17, y + 76), unit, font=small_font, fill="#7E93A8")

    def draw_group(group: dict[str, Any], x: int, y: int, w: int) -> int:
        title = str(group.get("title") or "")
        subtitle = str(group.get("subtitle") or "")
        _draw_section_heading(draw, x, y, title, section_font, accent)
        if subtitle:
            draw.text(
                (x + w, y + 6),
                subtitle, font=mono_font, fill="#56758B", anchor="ra",
            )
        draw.line((x, y + 34, x + w, y + 34), fill=(80, 105, 125, 70), width=1)
        yy = y + 44
        for key, value in group.get("rows") or []:
            draw.text((x, yy), str(key), font=label_font, fill=MUTED)
            value_text = _fit_text(draw, str(value), small_font, w - 150)
            draw.text((x + w, yy), value_text, font=small_font, fill=TEXT, anchor="ra")
            yy += 29
        return y + group_height(group)

    for index, group in enumerate(left):
        y = body_top + sum(group_height(g) for g in left[:index])
        draw_group(group, col_x[0], y, col_w[0])
    for index, group in enumerate(right):
        y = body_top + sum(group_height(g) for g in right[:index])
        draw_group(group, col_x[1], y, col_w[1])

    # Conclusion panel fills the lower-left rail and summarizes the raw data.
    summary_y = body_top + left_groups_h + 12
    panel_h = min(summary_h, max(120, body_top + body_h - summary_y - 8))
    draw.rounded_rectangle(
        (PAD, summary_y, PAD + col_w[0], summary_y + panel_h),
        radius=12, fill=(10, 20, 29, 220),
        outline=(75, 105, 125, 85), width=1,
    )
    draw.text((PAD + 16, summary_y + 12), "诊断结论 / SUMMARY", font=label_font, fill=accent)
    status_text = str(view.get("status") or "未知")
    status_w = text_width(status_text, small_font) + 30
    status_x = PAD + col_w[0] - 16 - status_w
    draw.rounded_rectangle(
        (status_x, summary_y + 8, status_x + status_w, summary_y + 32),
        radius=12, fill=(15, 24, 28, 230),
        outline=_rgba_value(state_color, 110), width=1,
    )
    draw.ellipse((status_x + 10, summary_y + 17, status_x + 16, summary_y + 23), fill=state_color)
    draw.text((status_x + 22, summary_y + 12), status_text, font=small_font, fill=state_color)
    sy = summary_y + 46
    for line in (view.get("summary_lines") or [])[:4]:
        draw.text(
            (PAD + 16, sy),
            _fit_text(draw, str(line), small_font, col_w[0] - 32),
            font=small_font, fill="#B8C9D8",
        )
        sy += 20
    footer_y = height - 82
    draw.line((PAD, footer_y, width - PAD, footer_y), fill=(80, 105, 125, 65), width=1)
    note = str(view.get("footer_note") or "诊断不包含凭证或玩家数据")
    note_lines = _wrap(note, small_font, width - 2 * PAD - 430)[:2]
    for line in note_lines:
        draw.text((PAD, footer_y + 12), line, font=small_font, fill=MUTED)
        footer_y += 18
    _draw_signature(
        draw, width, height - 64, path, small_font, max_bottom=height,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_diag_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_pass_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
) -> Path | None:
    """Render season-pass scenarios as overload / today / task-range blocks."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None
    display_path = _find_display_font(font_path) or path
    mono_path = find_mono_font(path)
    try:
        title_font = _load_font(str(display_path), 34)
        body_font = _load_font(str(path), 16)
        block_title = _load_font(str(path), 20)
        medium_title = _load_font(str(path), 17)
        medium_note = _load_font(str(path), 12)
        range_font = _load_font(str(path), 14)
        tier_font = _load_font(str(path), 12)
        final_font = _load_font(str(display_path), 28)
        chip_font = _load_font(str(path), 13)
        note_font = _load_font(str(path), 13)
        detail_label = _load_font(str(path), 13)
        detail_value = _load_font(str(display_path), 23)
        detail_sub = _load_font(str(path), 12)
        small_font = _load_font(str(path), 12)
        mono_font = _load_font(str(mono_path or path), 12)
    except Exception:
        return None

    def width_of(value: Any, fnt: Any) -> int:
        return int(draw.textlength(str(value), font=fnt))

    W, PAD = 1200, 46
    state = {
        "draw": None,
    }
    blocks = list(view.get("blocks") or [])
    chips = list(view.get("input_chips") or [])
    detail_cards = list(view.get("detail_cards") or [])
    level = int(view.get("level") or 0)
    has_overload = bool(view.get("has_overload"))

    chips_y = 124
    blocks_y = 178
    block_gap = 16
    medium_gap = 14
    inner_pad = 20
    inner_w = W - 2 * PAD - 2 * inner_pad
    medium_w = (inner_w - medium_gap) // 2

    def medium_height(today: dict[str, Any]) -> int:
        return 62 + len(today.get("rows") or []) * 44 + 8

    def block_height(block: dict[str, Any]) -> int:
        heights = [
            medium_height(today)
            for today in block.get("today_blocks") or []
        ]
        return 52 + (max(heights) if heights else 0) + 16

    blocks_total = sum(block_height(block) for block in blocks)
    if len(blocks) > 1:
        blocks_total += block_gap * (len(blocks) - 1)
    note_y = blocks_y + blocks_total + 12
    detail_y = note_y + 30
    detail_cards_y = detail_y + 38
    detail_h = 84
    footer_y = detail_cards_y + detail_h + 38
    height = max(640, footer_y + 74)

    canvas = _card_canvas(W, height, alpha=234)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)
    state["draw"] = draw

    green = "#69F0B0"
    cyan = "#7FC4FF"
    gold = "#FFD479"

    def chip_value(key: str, default: str = "—") -> str:
        return next((str(value) for name, value in chips if name == key), default)

    draw.text((PAD, 30), "STALZONE · 通行证预测", font=title_font, fill=TEXT)
    draw.text(
        (W - PAD, 36),
        "SEASON PASS / FORECAST",
        font=mono_font,
        fill=(115, 150, 168),
        anchor="ra",
    )
    draw.text(
        (PAD, 80),
        f"当前 Lv {level}  ·  每日 {chip_value('每日任务')}  ·  "
        f"剩余 {chip_value('剩余天数')}  ·  每周 {chip_value('每周计划')}",
        font=body_font,
        fill="#C7D5E4",
    )
    draw.line((PAD, 110, W - PAD, 110), fill=(80, 120, 115, 80), width=1)

    # Input chips.
    cx = PAD
    for key, value in chips:
        text = f"{key} {value}"
        cw = width_of(text, chip_font) + 28
        draw.rounded_rectangle(
            (cx, chips_y, cx + cw, chips_y + 32),
            radius=16,
            fill=(14, 25, 32, 225),
            outline=(74, 110, 125, 90),
            width=1,
        )
        draw.text(
            (cx + 14, chips_y + 8),
            text,
            font=chip_font,
            fill="#B9CDD9",
        )
        cx += cw + 8

    y = blocks_y
    for block in blocks:
        accent = green if block.get("accent") == "green" else cyan
        b_height = block_height(block)
        draw.rounded_rectangle(
            (PAD, y, W - PAD, y + b_height),
            radius=18,
            fill=(8, 18, 22, 230),
            outline=(70, 150, 120, 100) if accent == green else (70, 120, 160, 100),
            width=1,
        )
        draw.rounded_rectangle(
            (PAD + 1, y + 18, PAD + 5, y + b_height - 18),
            radius=2,
            fill=accent,
        )
        draw.text(
            (PAD + 24, y + 14),
            str(block.get("label") or ""),
            font=block_title,
            fill=accent,
        )
        mediums = list(block.get("today_blocks") or [])
        m_height = max(
            (medium_height(today) for today in mediums),
            default=0,
        )
        for index, today in enumerate(mediums):
            mx = PAD + inner_pad + index * (medium_w + medium_gap)
            my = y + 52
            draw.rounded_rectangle(
                (mx, my, mx + medium_w, my + m_height),
                radius=14,
                fill=(10, 23, 29, 220),
                outline=(74, 116, 115, 80),
                width=1,
            )
            draw.text(
                (mx + 16, my + 12),
                str(today.get("label") or ""),
                font=medium_title,
                fill="#DCEAF3",
            )
            draw.text(
                (mx + 16, my + 36),
                str(today.get("note") or ""),
                font=medium_note,
                fill=MUTED,
            )
            draw.line(
                (mx + 16, my + 54, mx + medium_w - 16, my + 54),
                fill=(70, 110, 105, 75),
                width=1,
            )
            row_y = my + 64
            for row in today.get("rows") or []:
                range_text = str(row.get("range") or "")
                final_text = f"Lv {int(row.get('final') or 0)}"
                draw.text(
                    (mx + 16, row_y + 22),
                    range_text,
                    font=range_font,
                    fill="#C7D5E4",
                    anchor="lm",
                )
                draw.text(
                    (mx + medium_w - 16, row_y + 22),
                    final_text,
                    font=final_font,
                    fill=TEXT,
                    anchor="rm",
                )
                chain_x = mx + 16 + width_of(range_text, range_font) + 14
                components = list(row.get("components") or [])
                if not components:
                    draw.text(
                        (chain_x, row_y + 22),
                        "未达 15 档",
                        font=tier_font,
                        fill=MUTED,
                        anchor="lm",
                    )
                else:
                    tx = chain_x
                    for index, component in enumerate(components):
                        tier = int(component.get("tier") or 0)
                        levels = int(component.get("levels") or 0)
                        claimed = bool(component.get("claimed"))
                        if tier >= 100:
                            color = gold
                        elif tier >= 45:
                            color = cyan
                        elif tier >= 15:
                            color = green
                        else:
                            color = MUTED
                        if claimed:
                            text = f"{tier}档"
                            draw.text(
                                (tx, row_y + 22),
                                text,
                                font=tier_font,
                                fill="#7D8D99",
                                anchor="lm",
                            )
                            tx += width_of(text, tier_font)
                            check_x = tx + 4
                            check_y = row_y + 22
                            draw.line(
                                (
                                    check_x,
                                    check_y,
                                    check_x + 4,
                                    check_y + 4,
                                ),
                                fill="#7D8D99",
                                width=2,
                            )
                            draw.line(
                                (
                                    check_x + 4,
                                    check_y + 4,
                                    check_x + 11,
                                    check_y - 5,
                                ),
                                fill="#7D8D99",
                                width=2,
                            )
                            tx += 14
                        else:
                            text = f"{tier}档({levels}级)"
                            draw.text(
                                (tx, row_y + 22),
                                text,
                                font=tier_font,
                                fill=color,
                                anchor="lm",
                            )
                            tx += width_of(text, tier_font)
                        if index + 1 < len(components):
                            draw.text(
                                (tx + 4, row_y + 22),
                                "+",
                                font=tier_font,
                                fill=MUTED,
                                anchor="lm",
                            )
                            tx += width_of("+", tier_font) + 8
                row_y += 44
        y += b_height + block_gap

    range_note = str(view.get("range_note") or "")
    draw.text((PAD, note_y), range_note, font=note_font, fill=MUTED)

    draw.text((PAD, detail_y), "计算明细", font=medium_title, fill=green)
    draw.line(
        (PAD, detail_y + 27, W - PAD, detail_y + 27),
        fill=(70, 110, 105, 75),
        width=1,
    )
    gap = 18
    card_w = (W - 2 * PAD - 2 * gap) // 3
    for index, card in enumerate(detail_cards):
        x = PAD + index * (card_w + gap)
        draw.rounded_rectangle(
            (x, detail_cards_y, x + card_w, detail_cards_y + detail_h),
            radius=12,
            fill=(9, 20, 25, 195),
            outline=(70, 110, 115, 65),
            width=1,
        )
        draw.text(
            (x + 16, detail_cards_y + 10),
            str(card.get("label") or ""),
            font=detail_label,
            fill=MUTED,
        )
        draw.text(
            (x + 16, detail_cards_y + 31),
            str(card.get("value") or ""),
            font=detail_value,
            fill=TEXT,
        )
        draw.text(
            (x + 16, detail_cards_y + 63),
            _fit_text(
                draw,
                str(card.get("sub") or ""),
                detail_sub,
                card_w - 32,
            ),
            font=detail_sub,
            fill="#91A7B6",
        )

    draw.line(
        (PAD, footer_y, W - PAD, footer_y),
        fill=(75, 110, 105, 65),
        width=1,
    )
    draw.text(
        (PAD, footer_y + 12),
        str(view.get("footer") or ""),
        font=small_font,
        fill=MUTED,
    )
    _draw_signature(
        draw,
        W,
        height - 58,
        path,
        small_font,
        max_bottom=height,
        tip_x=PAD,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_pass_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def _rgba_value(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = str(color or "").lstrip("#")
    if len(value) == 8:
        try:
            red, green, blue, existing = (
                int(value[index : index + 2], 16) for index in (0, 2, 4, 6)
            )
            return (red, green, blue, min(alpha, existing))
        except ValueError:
            pass
    if len(value) != 6:
        return (231, 237, 245, alpha)
    try:
        red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    except ValueError:
        return (231, 237, 245, alpha)
    return (red, green, blue, alpha)


def render_candidate_card(
    view: dict[str, Any] | None,
    *,
    font_path: str | None = None,
    width: int = 1200,
) -> Path | None:
    """Render item/clan candidates as a two-column grid of framed cards."""
    if (
        Image is None
        or ImageDraw is None
        or ImageFont is None
        or not isinstance(view, dict)
    ):
        return None
    entries = [entry for entry in (view.get("entries") or []) if isinstance(entry, dict)]
    if not entries:
        return None

    title_path = _find_display_font(font_path)
    body_path = find_cjk_font(font_path) or title_path
    if title_path is None or body_path is None:
        return None

    pad = 46
    column_gap = 18
    card_h = 132
    row_gap = 16
    header_h = 160
    footer_h = 90
    rows = (len(entries) + 1) // 2
    height = header_h + rows * card_h + max(0, rows - 1) * row_gap + footer_h
    canvas = _card_canvas(width, height, alpha=228)
    if canvas is None:
        return None
    draw = ImageDraw.Draw(canvas)

    try:
        title_font = _load_font(str(title_path), 36)
        subtitle_font = _load_font(str(body_path), 19)
        hint_font = _load_font(str(body_path), 17)
        chip_font = _load_font(str(body_path), 16)
        index_font = _load_font(str(title_path), 54)
        index_font_small = _load_font(str(title_path), 44)
        name_font = _load_font(str(title_path), 26)
        detail_font = _load_font(str(body_path), 16)
        meta_font = _load_font(str(body_path), 14)
        footer_font = _load_font(str(body_path), 15)
        placeholder_font = _load_font(str(body_path), 15)
    except Exception:
        return None

    accent = ACCENT
    draw.rounded_rectangle((pad, 40, pad + 7, 84), radius=3, fill=accent)
    draw.text(
        (pad + 24, 32),
        str(view.get("title") or "STALZONE · 候选"),
        font=title_font,
        fill=TEXT,
    )
    count_text = f"{len(entries)} 个候选"
    chip_width = int(draw.textlength(count_text, font=chip_font)) + 28
    chip_x = width - pad - chip_width
    draw.rounded_rectangle(
        (chip_x, 38, chip_x + chip_width, 72),
        radius=17,
        fill=(28, 42, 58, 210),
        outline=(110, 135, 160, 90),
        width=1,
    )
    draw.text(
        (chip_x + 14, 46),
        count_text,
        font=chip_font,
        fill="#DCE8F5",
    )
    draw.text(
        (pad, 92),
        str(view.get("subtitle") or ""),
        font=subtitle_font,
        fill=MUTED,
    )
    draw.text(
        (pad, 122),
        str(view.get("hint") or ""),
        font=hint_font,
        fill=accent,
    )
    draw.line((pad, 150, width - pad, 150), fill=BORDER, width=1)

    frame_w = (width - 2 * pad - column_gap) // 2
    icon_size = 92
    icon_pad = 16
    text_x_offset = 102

    for position, entry in enumerate(entries):
        row, column = divmod(position, 2)
        x = pad + column * (frame_w + column_gap)
        y = header_h + row * (card_h + row_gap)
        color = str(entry.get("color") or TEXT)
        border = _rgba_value(color, 120)
        draw.rounded_rectangle(
            (x, y, x + frame_w, y + card_h),
            radius=15,
            fill=(13, 21, 31, 238),
            outline=border,
            width=2,
        )
        draw.line(
            (
                x + 90,
                y + 18,
                x + 90,
                y + card_h - 18,
            ),
            fill=(80, 100, 120, 80),
            width=1,
        )
        index = int(entry.get("index") or position + 1)
        index_font_value = index_font if index < 10 else index_font_small
        draw.text(
            (x + 45, y + card_h / 2 - 2),
            str(index),
            font=index_font_value,
            fill=color,
            anchor="mm",
        )

        icon_left = x + frame_w - icon_pad - icon_size
        icon_top = y + (card_h - icon_size) // 2
        _draw_candidate_icon_frame(canvas, draw, icon_left, icon_top, icon_size)

        icon_source = str(entry.get("icon_path") or "").strip()
        if not icon_source and entry.get("faction"):
            faction_path = faction_icon_path(str(entry.get("faction")))
            icon_source = str(faction_path) if faction_path else ""
        icon_rendered = False
        if icon_source:
            inner = icon_size - 16
            icon_rendered = _draw_candidate_icon(
                canvas,
                icon_source,
                icon_left + (icon_size - inner) // 2,
                icon_top + (icon_size - inner) // 2,
                inner,
            )
        if not icon_rendered:
            draw.text(
                (icon_left + icon_size / 2, icon_top + icon_size / 2),
                "暂无图标",
                font=placeholder_font,
                fill=MUTED,
                anchor="mm",
            )

        text_width = icon_left - (x + text_x_offset) - 12
        title = str(entry.get("title") or "未命名")
        draw.text(
            (x + text_x_offset, y + 22),
            _fit_text(draw, title, name_font, text_width),
            font=name_font,
            fill=color,
        )
        subtitle = str(entry.get("subtitle") or "").strip()
        if subtitle:
            draw.text(
                (x + text_x_offset, y + 60),
                _fit_text(draw, subtitle, detail_font, text_width),
                font=detail_font,
                fill="#A9BCD0",
            )
        meta = str(entry.get("meta") or "").strip()
        if meta:
            draw.text(
                (x + text_x_offset, y + 88),
                _fit_text(draw, meta, meta_font, text_width),
                font=meta_font,
                fill=MUTED,
            )

    footer_y = height - 66
    draw.line((pad, footer_y - 18, width - pad, footer_y - 18), fill=BORDER, width=1)
    draw.text(
        (pad + 8, footer_y),
        _fit_text(
            draw,
            str(view.get("footer") or ""),
            footer_font,
            width - 2 * pad - 280,
        ),
        font=footer_font,
        fill=MUTED,
    )
    _draw_signature(
        draw,
        width,
        height - 58,
        body_path,
        footer_font,
        right_margin=58,
        max_bottom=height,
        tip_x=pad,
    )

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_candidates_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        canvas.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output


def render_auction_card(
    view: dict[str, Any],
    *,
    font_path: str | None = None,
    icon_path: str | Path | None = None,
) -> Path | None:
    """Draw the compact, colored auction table described by the user.

    The generic text renderer colors a whole line; this renderer colors only
    item names, keeps numeric columns aligned and puts recent trades below a
    divider.
    """
    if Image is None or ImageDraw is None or ImageFont is None:
        return None
    path = find_cjk_font(font_path)
    if path is None:
        return None
    try:
        title_font = _load_font(str(path), 34)
        subtitle_font = _load_font(str(path), 19)
        head_font = _load_font(str(path), 19)
        body_font = _load_font(str(path), 19)
        small_font = _load_font(str(path), 16)
        group_font = _load_font(str(path), 21)
    except Exception:
        return None

    active = view.get("active") or []
    groups = view.get("recent_groups") or []
    if view.get("empty"):
        width = 760
        try:
            empty_font = _load_font(str(path), 28)
        except Exception:
            empty_font = body_font
        y = 190
        if view.get("before"):
            y += 36
        note = str(view.get("empty_note") or "")
        note_lines = _wrap(note, small_font, width - 2 * PAD)[:3] if note else []
        content_bottom = (
            y + 60 + len(note_lines) * 22 if note_lines else y + 42
        )
        height = max(300, content_bottom + 6 + SIGNATURE_HEIGHT + 18)
        image = _card_canvas(width, height, alpha=228)
        if image is None:
            return None
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((PAD, PAD + 4, PAD + 7, PAD + 44), radius=3, fill=ACCENT)
        draw.text((PAD + 26, PAD), "STALZONE · 拍卖行", font=title_font, fill=TEXT)
        _paste_corner_icon(image, icon_path, width, 124)
        draw.text(
            (PAD, PAD + 48),
            _fit_text(draw, str(view.get("title", "")), subtitle_font, width - PAD - 174),
            font=subtitle_font,
            fill=MUTED,
        )
        draw.text(
            (PAD, PAD + 74),
            f"{view.get('region', '')}｜查询时间：{view.get('now', '')} UTC+8",
            font=subtitle_font,
            fill=MUTED,
        )
        draw.line((PAD, 165, width - PAD, 165), fill=BORDER, width=1)
        y = 190
        if view.get("before"):
            draw.text(
                (PAD, y),
                f"截至 {view['before']}",
                font=small_font,
                fill=MUTED,
            )
            y += 36
        if view.get("unsupported"):
            notice = "该物品暂不支持拍卖查询"
            draw.text(
                ((width - draw.textlength(notice, font=empty_font)) / 2, y),
                notice, font=empty_font, fill=TEXT,
            )
        else:
            prefix = "未查到关于「"
            suffix = "」的成交记录"
            name = str(view.get("empty_name") or view.get("short") or "物品")
            prefix_w = draw.textlength(prefix, font=empty_font)
            suffix_w = draw.textlength(suffix, font=empty_font)
            name = _fit_text(
                draw,
                name,
                empty_font,
                width - 2 * PAD - prefix_w - suffix_w - 16,
            )
            total_w = prefix_w + draw.textlength(name, font=empty_font) + suffix_w
            x = max(PAD, int((width - total_w) / 2))
            draw.text((x, y), prefix, font=empty_font, fill=TEXT)
            x += prefix_w
            draw.text(
                (x, y),
                name,
                font=empty_font,
                fill=str(view.get("empty_color") or TEXT),
            )
            x += draw.textlength(name, font=empty_font)
            draw.text((x, y), suffix, font=empty_font, fill=TEXT)
        note_y = y + 60
        for line in note_lines:
            draw.text((PAD, note_y), line, font=small_font, fill=MUTED)
            note_y += 22
        _draw_signature(
            draw, width, content_bottom + 6, path, small_font, max_bottom=height
        )
        out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
        out_dir.mkdir(parents=True, exist_ok=True)
        _remove_old_files(out_dir)
        output = out_dir / f"sz_auction_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
        try:
            image.convert("RGB").save(output, "PNG", compress_level=1)
        except OSError:
            return None
        return output

    left = PAD + 10
    gap = 26

    def _text_width(value: Any, font: Any) -> float:
        try:
            return float(font.getlength(str(value)))
        except Exception:
            return float(len(str(value)) * 19)

    active_rows = [
        row
        for row in active
        if isinstance(row, dict)
        and not row.get("quality_header")
        and not row.get("ellipsis")
    ]
    recent_rows = [
        row
        for group in groups
        if isinstance(group, dict)
        for row in (group.get("rows") or [])
        if isinstance(row, dict)
    ]

    # The name column only needs to be as wide as this result's longest name.
    # That keeps short names close to the prices instead of stranded at the
    # left edge of a fixed 960px table.
    non_artifact = bool(view.get("non_artifact"))
    show_unit = bool(
        view.get("quantity_mode") or view.get("full_show_unit")
    )
    badge_extra = (
        58.0
        if non_artifact
        and any(row.get("lowest") for row in active_rows + recent_rows)
        else 0.0
    )
    # Active rows start at `left` with 12px of right padding, while recent
    # rows are indented 16px under their quality group and use the same
    # endpoint. Budget each table separately; otherwise a five-character name
    # loses a character in the recent list simply because of that indent.
    active_name_w = max(
        (_text_width(row.get("name", ""), body_font) for row in active_rows),
        default=38.0,
    )
    recent_name_w = max(
        (
            _text_width(row.get("name", ""), body_font)
            for group in groups
            if isinstance(group, dict)
            for row in (group.get("rows") or [])
            if isinstance(row, dict)
        ),
        default=38.0,
    )
    name_w = _auction_name_column_width(
        active_name_w,
        recent_name_w,
        badge_extra,
        380.0 if non_artifact else 360.0,
    )

    def _row_price(row: dict[str, Any]) -> str:
        price = str(row.get("price", ""))
        amount = row.get("amount")
        if not non_artifact and isinstance(amount, int) and amount > 1:
            price += f" ×{amount}"
        return price

    time_w = max(
        (_text_width(row.get("time", ""), body_font) for row in recent_rows),
        default=0.0,
    )
    history_only = bool(view.get("history_only"))

    if non_artifact:
        start_w = max(
            56.0,
            _text_width("起拍", head_font),
            _text_width("—", body_font),
        ) + 18
        buyout_w = max(
            56.0,
            _text_width("买断", head_font),
            max((_text_width(row.get("buyout", ""), body_font) for row in active_rows), default=0.0),
        ) + 18
        unit_w = max(
            56.0,
            _text_width("单价", head_font),
            max(
                (_text_width(row.get("unit_price", ""), body_font) for row in active_rows + recent_rows),
                default=0.0,
            ),
        ) + 18
        remaining_w = max(
            56.0,
            _text_width("剩余时间", head_font),
            max((_text_width(row.get("remaining", ""), body_font) for row in active_rows), default=0.0),
        ) + 10
        price_w = max(
            56.0,
            _text_width("成交价", head_font),
            max((_text_width(_row_price(row), body_font) for row in recent_rows), default=0.0),
        ) + 18

        def _layout_active(
            name_width: float, include_unit: bool
        ) -> tuple[int, int, int, int, int, float]:
            nr = int(left + name_width)
            sr = int(nr + gap + start_w)
            br = int(sr + gap + buyout_w)
            if include_unit:
                ur = int(br + gap + unit_w)
                rx = int(ur + gap)
            else:
                ur = br
                rx = int(br + gap)
            end = max(rx + remaining_w, (ur if include_unit else br) + gap + time_w)
            return nr, sr, br, ur, rx, end

        def _layout_history(name_width: float) -> tuple[int, int, int, int, float]:
            nr = int(left + name_width)
            pr = int(nr + gap + price_w)
            ur = int(pr + gap + unit_w)
            tx = int(ur + gap)
            return nr, pr, ur, tx, tx + time_w

        name_right, start_right, buyout_right, unit_right, remaining_x, active_end = _layout_active(name_w, show_unit)
        _, price_right, history_unit_right, time_x, history_end = _layout_history(name_w)
        desired = max(active_end if not history_only else 0.0, history_end) + PAD + 10
        if desired > WIDTH:
            name_w = max(160.0, name_w - (desired - WIDTH))
            name_right, start_right, buyout_right, unit_right, remaining_x, active_end = _layout_active(name_w, show_unit)
            _, price_right, history_unit_right, time_x, history_end = _layout_history(name_w)
            desired = max(active_end if not history_only else 0.0, history_end) + PAD + 10
        width = int(max(700, min(WIDTH, desired)))
    elif history_only:
        price_w = max(
            56.0,
            max((_text_width(_row_price(row), body_font) for row in recent_rows), default=0.0),
        ) + 18

        def _layout_history(name_width: float) -> tuple[int, int, int, float]:
            nr = int(left + name_width)
            pr = int(nr + gap + price_w)
            tx = int(pr + gap)
            return nr, pr, tx, tx + time_w

        name_right, price_right, time_x, content_end = _layout_history(name_w)
        desired = content_end + PAD + 10
        if desired > WIDTH:
            name_w = max(160.0, name_w - (desired - WIDTH))
            name_right, price_right, time_x, content_end = _layout_history(name_w)
            desired = content_end + PAD + 10
        width = int(max(620, min(WIDTH, desired)))
        start_right = buyout_right = unit_right = remaining_x = price_right
        history_unit_right = price_right
    else:
        start_w = max(
            56.0,
            _text_width("起拍", head_font),
            max(
                (_text_width(row.get("start", ""), body_font) for row in active_rows),
                default=0.0,
            ),
        ) + 18
        buyout_w = max(
            56.0,
            _text_width("买断", head_font),
            max((_text_width(row.get("buyout", ""), body_font) for row in active_rows), default=0.0),
        ) + 18
        remaining_w = max(
            56.0,
            _text_width("剩余时间", head_font),
            max((_text_width(row.get("remaining", ""), body_font) for row in active_rows), default=0.0),
        ) + 10

        def _layout(name_width: float) -> tuple[int, int, int, int, float]:
            nr = int(left + name_width)
            sr = int(nr + gap + start_w)
            br = int(sr + gap + buyout_w)
            rx = int(br + gap)
            end = max(rx + remaining_w, br + gap + time_w)
            return nr, sr, br, rx, end

        name_right, start_right, buyout_right, remaining_x, content_end = _layout(name_w)
        if non_artifact:
            remaining_x = buyout_right + gap
        desired = content_end + PAD + 10
        if desired > WIDTH:
            name_w = max(160.0, name_w - (desired - WIDTH))
            name_right, start_right, buyout_right, remaining_x, content_end = _layout(name_w)
            if non_artifact:
                remaining_x = buyout_right + gap
            desired = content_end + PAD + 10
        width = int(max(700, min(WIDTH, desired)))
        price_right = buyout_right
        time_x = buyout_right + gap
        unit_right = history_unit_right = buyout_right
    line_h = 34
    group_h = 34
    header_h = 170
    groups_h = sum(
        group_h + max(1, len(group.get("rows") or [])) * 32
        for group in groups
        if isinstance(group, dict)
    )
    if not groups:
        # The renderer prints a 32px "暂无成交记录" placeholder.
        groups_h = 32
    history_header_h = 28 if non_artifact else 0
    # Keep the footer tight: the old 84px tail left a visible empty strip
    # below the signature.
    tail_h = SIGNATURE_HEIGHT + (92 if history_only else 71)
    if history_only:
        height = header_h + 32 + history_header_h + groups_h + tail_h
    else:
        note_lines = [
            line
            for line in str(view.get("active_note") or "").split("\n")
            if line
        ]
        active_h = 30 + sum(
            group_h if row.get("quality_header") else line_h
            for row in active
        )
        if note_lines:
            active_h += 24 * len(note_lines)
        recent_h = 32 + history_header_h + groups_h
        height = header_h + active_h + 35 + recent_h + tail_h
    max_height = (
        12000
        if view.get("quantity_mode") or view.get("full_display")
        else (8000 if history_only else 6000)
    )
    height = max(460, min(height, max_height))

    image = _card_canvas(width, height, alpha=228)
    if image is None:
        return None
    draw = ImageDraw.Draw(image)
    try:
        badge_font = _load_font(str(path), 14)
    except Exception:
        badge_font = small_font

    def _draw_lowest_badge(x: int, y: int, text: str) -> None:
        badge_w = int(draw.textlength(text, font=badge_font)) + 12
        badge_h = 18
        badge_y = y + 4
        draw.rounded_rectangle(
            (x, badge_y, x + badge_w, badge_y + badge_h),
            radius=4,
            fill="#0E2B21",
            outline="#54D6A1",
            width=1,
        )
        draw.text(
            (x + badge_w / 2, badge_y + badge_h / 2),
            text,
            font=badge_font,
            fill="#7FE3B0",
            anchor="mm",
        )

    def _draw_history_header(row_y: int) -> None:
        draw.text((left, row_y), "名称", font=head_font, fill="#7F93A8")
        for label, x in (("成交价", price_right), ("单价", history_unit_right)):
            draw.text(
                (x - draw.textlength(label, font=head_font), row_y),
                label,
                font=head_font,
                fill=MUTED,
            )
        draw.text((time_x, row_y), "时间", font=head_font, fill=MUTED)

    draw.rounded_rectangle((PAD, PAD + 4, PAD + 7, PAD + 44), radius=3, fill=ACCENT)
    draw.text((PAD + 26, PAD), "STALZONE · 拍卖行", font=title_font, fill=TEXT)
    _paste_corner_icon(image, icon_path, width, 124)
    subtitle_width = max(120, width - PAD - 30 - (138 if icon_path else 0))
    subtitle = _fit_text(draw, str(view.get("title", "")), subtitle_font, subtitle_width)
    draw.text((PAD, PAD + 48), subtitle, font=subtitle_font, fill=MUTED)
    draw.text(
        (PAD, PAD + 74),
        f"{view.get('region', '')}｜查询时间：{view.get('now', '')} UTC+8",
        font=subtitle_font,
        fill=MUTED,
    )
    y = header_h
    draw.line((PAD, y - 18, width - PAD, y - 18), fill=BORDER, width=1)
    if history_only:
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
        elif view.get("recent_per_quality"):
            history_heading = (
                f"历史成交（每品质最多 {view.get('recent_limit', 3)} 条，"
                "按时间倒序）"
            )
        elif view.get("recent_grouped_quality"):
            history_heading = "历史成交（按品质分组，组内时间倒序）"
        else:
            history_heading = "历史成交（按时间倒序）"
        draw.text((left, y), history_heading, font=head_font, fill=ACCENT)
        y += 28
        note = str(view.get("history_note") or "")
        if view.get("history_page"):
            page_item = str(view.get("short") or view.get("item_id") or "")
            note = f"翻页：/sz 拍卖历史 {page_item} <页码>"
        if note:
            draw.text((left, y), note, font=small_font, fill=MUTED)
        y += 26
        if non_artifact:
            _draw_history_header(y)
            y += history_header_h
    else:
        draw.text((left, y), "名称", font=head_font, fill="#7F93A8")
        active_headers = [("起拍", start_right), ("买断", buyout_right)]
        if show_unit:
            active_headers.append(("单价", unit_right))
        for label, x in active_headers:
            draw.text((x - draw.textlength(label, font=head_font), y), label, font=head_font, fill=MUTED)
        draw.text((remaining_x, y), "剩余时间", font=head_font, fill=MUTED)
        y += 30

        if active:
            for row in active:
                if row.get("quality_header"):
                    header = _fit_text(
                        draw,
                        str(row.get("name", "")),
                        group_font,
                        width - 2 * PAD,
                    )
                    draw.text(
                        (left, y),
                        header,
                        font=group_font,
                        fill=str(row.get("color") or ACCENT),
                    )
                    y += group_h
                    continue
                if row.get("ellipsis"):
                    draw.text(
                        (width / 2, y),
                        str(row.get("name", "")),
                        font=small_font,
                        fill=MUTED,
                        anchor="ma",
                    )
                    y += line_h
                    continue
                color = str(row.get("color") or TEXT)
                if not _draw_colored_name(
                    draw,
                    row.get("name_parts"),
                    left,
                    y,
                    body_font,
                    name_right - left - 12,
                ):
                    name = _fit_auction_name(
                        draw,
                        str(row.get("name", "")),
                        body_font,
                        name_right - left - 12,
                    )
                    draw.text((left, y), name, font=body_font, fill=color)
                values = [
                    (row.get("start", "—"), start_right),
                    (row.get("buyout", "—"), buyout_right),
                ]
                if show_unit:
                    values.append((row.get("unit_price", "—"), unit_right))
                for value, x in values:
                    text = str(value)
                    draw.text((x - draw.textlength(text, font=body_font), y), text, font=body_font, fill=TEXT)
                draw.text((remaining_x, y), str(row.get("remaining", "")), font=body_font, fill=MUTED)
                y += line_h
        else:
            draw.text((left, y), "当前无在售", font=body_font, fill=MUTED)
            y += line_h
        for note_line in note_lines:
            draw.text(
                (left, y),
                _fit_text(
                    draw,
                    note_line,
                    small_font,
                    width - 2 * PAD,
                ),
                font=small_font,
                fill=MUTED,
            )
            y += 24
        y += 18
        draw.line((PAD, y, width - PAD, y), fill=BORDER, width=1)
        y += 18
        if view.get("recent_per_quality"):
            recent_heading = (
                f"最近成交（每品质最多 {view.get('recent_limit', 3)} 条，"
                "按时间倒序）"
            )
        elif (
            view.get("recent_grouped_quality")
            and view.get("recent_total_limit") is None
        ):
            recent_heading = (
                f"最近成交（每品质最多 {view.get('recent_limit', 10)} 条，"
                "按时间倒序）"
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
                f"最近成交（每品质最多 {view.get('recent_limit', 3)} 条，按时间倒序）"
            )
        draw.text(
            (left, y),
            recent_heading,
            font=head_font,
            fill=ACCENT,
        )
        y += 32
        if non_artifact:
            _draw_history_header(y)
            y += history_header_h
    if groups:
        for group in groups:
            label = str(group.get("label") or "").split("（", 1)[0]
            color = str(group.get("color") or MUTED)
            if label:
                draw.text((left, y), label, font=group_font, fill=color)
                y += group_h
            else:
                y += 4
            for row in group.get("rows") or []:
                name = str(row.get("name", ""))
                name_color = str(row.get("color") or color)
                if not _draw_colored_name(
                    draw,
                    row.get("name_parts"),
                    left + 16,
                    y,
                    body_font,
                    max(60, int(name_w) - 28),
                ):
                    name = _fit_auction_name(
                        draw,
                        name,
                        body_font,
                        max(60, int(name_w) - 28),
                    )
                    draw.text(
                        (left + 16, y), name, font=body_font, fill=name_color
                    )
                if row.get("lowest"):
                    _draw_lowest_badge(
                        left + 16 + int(draw.textlength(name, font=body_font)) + 6,
                        y,
                        str(
                            row.get("lowest_label")
                            or ("最低单价" if non_artifact else "最低价")
                        ),
                    )
                price = _row_price(row)
                draw.text(
                    (price_right - draw.textlength(price, font=body_font), y),
                    price,
                    font=body_font,
                    fill=TEXT,
                )
                if non_artifact:
                    unit = str(row.get("unit_price", "—"))
                    draw.text(
                        (history_unit_right - draw.textlength(unit, font=body_font), y),
                        unit,
                        font=body_font,
                        fill=TEXT,
                    )
                draw.text((time_x, y), str(row.get("time", "")), font=body_font, fill=MUTED)
                y += 32
    else:
        draw.text((left, y), "暂无成交记录", font=body_font, fill=MUTED)
        y += 32
    y += 8
    if not view.get("non_artifact"):
        if view.get("quality_filter") is None:
            draw.text(
                (left, y),
                "可按品质筛选：物品名 + 白/绿/蓝/粉/红/金",
                font=small_font,
                fill=MUTED,
            )
        else:
            draw.text(
                (left, y),
                f"仅看品质：{(view.get('quality_filter_label') or '未知').split('（', 1)[0]}",
                font=small_font,
                fill=MUTED,
            )
    y += 24
    draw.text(
        (left, y),
        str(
            view.get("data_note")
            or "数据来自官方 API｜价格随时变化｜时间为 UTC+8（北京时间）"
        ),
        font=small_font,
        fill=MUTED,
    )
    _draw_signature(draw, width, y + 26, path, small_font, max_bottom=height)

    out_dir = Path(tempfile.gettempdir()) / "astrbot_plugin_stalzone"
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_old_files(out_dir)
    output = out_dir / f"sz_auction_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        image.convert("RGB").save(output, "PNG", compress_level=1)
    except OSError:
        return None
    return output
