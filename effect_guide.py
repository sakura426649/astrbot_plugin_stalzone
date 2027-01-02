"""Chinese guides for official negative effects.

The content lives in ``effects.json`` so new official posts can be added
without touching the renderer or command handler.
"""

from __future__ import annotations

import re
from typing import Any


def _normalize(value: Any) -> str:
    return re.sub(r"[\s_\-]+", "", str(value or "").strip().lower())


def resolve_effect(
    payload: dict[str, Any] | None, query: str
) -> tuple[str | None, dict[str, Any] | None]:
    """Resolve a Chinese/English effect name or alias to an effect entry."""
    if not isinstance(payload, dict):
        return None, None
    effects = payload.get("effects")
    if not isinstance(effects, dict):
        return None, None
    needle = _normalize(query)
    if not needle:
        return None, None
    for key, effect in effects.items():
        if not isinstance(effect, dict):
            continue
        names = [
            key,
            effect.get("title"),
            effect.get("en"),
            *(effect.get("aliases") or []),
        ]
        if any(_normalize(name) == needle for name in names if name):
            return str(effect.get("key") or key), effect
    return None, None


def effect_names_text(payload: dict[str, Any] | None) -> str:
    if not isinstance(payload, dict):
        return ""
    effects = payload.get("effects")
    if not isinstance(effects, dict):
        return ""
    parts: list[str] = []
    for effect in effects.values():
        if not isinstance(effect, dict):
            continue
        title = str(effect.get("title") or "").strip()
        en = str(effect.get("en") or "").strip().lower()
        if title and en:
            parts.append(f"{title}（{en}）")
        elif title or en:
            parts.append(title or en)
    return "、".join(parts)


def build_effect_usage(payload: dict[str, Any] | None) -> str:
    """Build the /sz 效果 usage block with every recorded queryable effect."""
    effects = (
        payload.get("effects")
        if isinstance(payload, dict) and isinstance(payload.get("effects"), dict)
        else {}
    )
    if not effects:
        return ""
    rows: list[str] = []
    examples: list[str] = []
    for index, effect in enumerate(effects.values()):
        if not isinstance(effect, dict):
            continue
        title = str(effect.get("title") or "").strip()
        en = str(effect.get("en") or "").strip()
        if not title and not en:
            continue
        names: list[str] = []
        for value in [title, en.lower(), *(effect.get("aliases") or [])]:
            text = _normalize(value)
            if value is None:
                continue
            # Keep original spelling for display while removing duplicates.
            shown = str(value).strip()
            if not shown or any(_normalize(existing) == text for existing in names):
                continue
            names.append(shown)
        label = f"{title}（{en.title()}）" if title and en else (title or en)
        rows.append(
            f"  {label}    可填：{' / '.join(names)}"
        )
        if index % 2 == 0:
            examples.append(f"  /sz 效果 {title or en}")
        else:
            examples.append(f"  /sz effect {(en or title).lower()}")
    lines = [
        "用法：/sz 效果 <效果名> 或 /sz effect <effect>",
        f"说明：查看官方负面效果的中文说明、计算公式、等级阈值与属性惩罚；目前记录 {len(rows)} 种可查效果",
        "参数：",
        "  效果名    必填；可填下方任一效果的中文名、英文名或别名",
        *rows,
        "示例：",
        *examples,
    ]
    return chr(10).join(line for line in lines if line)


def build_effect_view(
    payload: dict[str, Any] | None, effect: dict[str, Any]
) -> dict[str, Any]:
    view = dict(effect)
    if isinstance(payload, dict):
        view["updated_at"] = str(payload.get("updated_at") or "").strip()
        view["data_note"] = str(payload.get("note") or "").strip()
    return view


def format_effect_text(view: dict[str, Any] | None) -> str:
    if not isinstance(view, dict):
        return "效果数据未加载，请联系管理员检查 effects.json。"
    title = str(view.get("title") or "")
    en = str(view.get("en") or "")
    lines = [f"STALZONE · {title}（{en}）" if en else f"STALZONE · {title}"]
    tag = str(view.get("tag") or "").strip()
    if tag:
        lines.append(tag)
    summary = str(view.get("summary") or "").strip()
    if summary:
        lines.append("")
        lines.append(summary)
    for section in view.get("sections") or []:
        if not isinstance(section, dict):
            continue
        section_title = str(section.get("title") or "").strip()
        if section_title:
            lines.append("")
            lines.append(f"【{section_title}】")
        kind = str(section.get("kind") or "text")
        if kind == "bullets":
            for item in section.get("items") or []:
                lines.append(f"• {item}")
        elif kind == "formula":
            for item in section.get("items") or []:
                if not isinstance(item, dict):
                    continue
                label = str(item.get("label") or "").strip()
                formula = str(item.get("formula") or "").strip()
                if label:
                    lines.append(f"{label}：{formula}")
                else:
                    lines.append(formula)
                note = str(item.get("note") or "").strip()
                if note:
                    lines.append(f"  {note}")
        elif kind == "table":
            columns = [str(col) for col in (section.get("columns") or [])]
            if columns:
                lines.append("｜".join(columns))
            for row in section.get("rows") or []:
                lines.append("｜".join(str(cell) for cell in row))
            note = str(section.get("note") or "").strip()
            if note:
                lines.append(f"注：{note}")
        else:
            for line in section.get("lines") or section.get("items") or []:
                lines.append(str(line))
    footer = "数据来源：STALZONE 官方 Steam 公告"
    updated = str(view.get("updated_at") or "").strip()
    if updated:
        footer += f"｜整理日期 {updated}"
    lines.append("")
    lines.append(footer)
    return "\n".join(lines)
