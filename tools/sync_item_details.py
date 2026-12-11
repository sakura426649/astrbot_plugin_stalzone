#!/usr/bin/env python3
"""Rebuild item_details.json from an official EXBO stalzone-database snapshot.

The official item files (``ru/items/**/<id>.json``) carry the same
``infoBlocks`` the game client renders.  This tool keeps the plugin's detail
rows in sync with that data instead of relying on an old WIKI snapshot.

Usage:
    python tools/sync_item_details.py \
        --source /path/to/stalzone-database \
        --index item_index.json \
        --existing item_details.json \
        --out item_details.json

The generated file keeps Chinese descriptions from the previous snapshot and
fills English descriptions/stat rows from the official database.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

SKIP_KEY_LABELS = {"rank", "class"}


def _translation(node: Any) -> str:
    if isinstance(node, str):
        return node
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "translation":
        lines = node.get("lines") or {}
        return str(lines.get("en") or node.get("key") or "").strip()
    if node.get("type") == "text":
        text = node.get("text")
        if isinstance(text, dict):
            return _translation(text)
        return str(text or "").strip()
    return ""


def _formatted(node: dict[str, Any]) -> str:
    formatted = node.get("formatted")
    if isinstance(formatted, dict):
        value = formatted.get("value")
        if isinstance(value, dict):
            text = str(value.get("en") or "").strip()
            if text:
                return text
        elif value:
            return str(value).strip()
    return ""


def _label(node: dict[str, Any]) -> str:
    return _translation(node.get("name") or node.get("key") or "").strip()


def _clean_value(text: str) -> str:
    text = " ".join(str(text or "").replace("\u00a0", " ").split())
    # The client appends "unit(s)" to damage-like numbers; the plugin card
    # already says what the row is, so drop the suffix just like the old data.
    if text.endswith(" unit(s)"):
        text = text[: -len(" unit(s)")].rstrip()
    return text


def _stat_pair(source: dict[str, Any]) -> tuple[str, str] | None:
    kind = source.get("type")
    if kind == "key-value":
        label = _translation(source.get("key")).strip()
        value = _translation(source.get("value")).strip()
    elif kind == "numeric":
        label = _label(source)
        value = _formatted(source) or str(source.get("value", "")).strip()
    elif kind == "range":
        label = _label(source)
        value = _formatted(source)
        if not value:
            low = source.get("min")
            high = source.get("max")
            value = f"[{low}; {high}]"
    else:
        return None
    label = label.strip().rstrip(":")
    value = _clean_value(value)
    if not label or not value:
        return None
    if kind == "key-value" and label.lower() in SKIP_KEY_LABELS:
        return None
    return label, value


def _elements_of(items: Iterable[Any]) -> list[dict[str, Any]]:
    """Flatten ``list`` blocks while keeping their element order."""
    elements: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "list":
            elements.extend(
                el for el in item.get("elements") or [] if isinstance(el, dict)
            )
        else:
            elements.append(item)
    return elements


def _element_groups(node: Any) -> list[list[dict[str, Any]]]:
    """Normalise a compact/detailed payload to a list of element groups.

    Guns store one ``list`` block per group, melee weapons store one block per
    attack type (quick/normal/heavy), and a few items store a flat element
    array.  All three shapes are accepted here.
    """
    if not isinstance(node, list):
        return []
    if all(isinstance(item, dict) for item in node):
        if all(item.get("type") == "list" for item in node):
            return [_elements_of([item]) for item in node]
        return [_elements_of(node)]
    groups: list[list[dict[str, Any]]] = []
    for item in node:
        if isinstance(item, list):
            groups.append(_elements_of(item))
        elif isinstance(item, dict):
            groups.append(_elements_of([item]))
    return groups


def _collect_group(
    compact: list[dict[str, Any]],
    detailed: list[dict[str, Any]] | None,
    out: list[dict[str, str]],
) -> None:
    detailed = detailed or []
    used = [False] * len(detailed)
    for index, element in enumerate(compact):
        source = None
        if index < len(detailed) and _label(detailed[index]) == _label(element):
            source = detailed[index]
            used[index] = True
        else:
            wanted = _label(element)
            for pos, candidate in enumerate(detailed):
                if not used[pos] and _label(candidate) == wanted:
                    source = candidate
                    used[pos] = True
                    break
        pair = _stat_pair(source or element)
        if pair is not None:
            out.append({"label": pair[0], "value": pair[1]})


def _collect_stats(blocks: Any) -> list[dict[str, str]]:
    stats: list[dict[str, str]] = []

    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "list":
            for element in block.get("elements") or []:
                if not isinstance(element, dict):
                    continue
                if element.get("type") == "list":
                    # Nested lists are rare; walk their elements in place.
                    for nested in element.get("elements") or []:
                        pair = _stat_pair(nested) if isinstance(nested, dict) else None
                        if pair is not None:
                            stats.append({"label": pair[0], "value": pair[1]})
                    continue
                pair = _stat_pair(element)
                if pair is not None:
                    stats.append({"label": pair[0], "value": pair[1]})
        elif kind == "grouped":
            compact_groups = _element_groups(block.get("compact"))
            detailed_groups = _element_groups(block.get("detailed"))
            for index, group in enumerate(compact_groups):
                detailed = detailed_groups[index] if index < len(detailed_groups) else []
                _collect_group(group, detailed, stats)
    return stats


def _clean_description(text: str) -> str:
    """Normalise typographic punctuation the CJK font renders with wide gaps."""
    return (
        str(text or "")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2026", "...")
        .strip()
    )


def _collect_description(blocks: Any) -> str:
    fallback = ""
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        elements: Iterable[Any]
        if block.get("type") == "list":
            elements = block.get("elements") or []
        elif block.get("type") == "text":
            elements = [block]
        else:
            continue
        for element in elements:
            if not isinstance(element, dict) or element.get("type") != "text":
                continue
            key = str(element.get("key") or "")
            text = _translation(element).strip()
            if not text:
                continue
            if key.endswith(".description"):
                return _clean_description(text)
            fallback = text
    return _clean_description(fallback)


def _en_name(payload: dict[str, Any]) -> str:
    return _translation(payload.get("name"))


def scan_source(source_dir: Path) -> dict[str, dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    for path in sorted(source_dir.rglob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(payload, dict) or "infoBlocks" not in payload:
            continue
        item_id = path.stem
        blocks = payload.get("infoBlocks")
        stats = _collect_stats(blocks)
        items[item_id] = {
            "en": _en_name(payload),
            "class": _class_of(blocks),
            "rank": _rank_of(blocks),
            "description": _collect_description(blocks),
            "stats": stats,
        }
    return items


def _kv(blocks: Any, label: str) -> str:
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict) or block.get("type") != "list":
            continue
        for element in block.get("elements") or []:
            if not isinstance(element, dict) or element.get("type") != "key-value":
                continue
            if _translation(element.get("key")).strip().lower() == label.lower():
                return _translation(element.get("value")).strip()
    return ""


def _rank_of(blocks: Any) -> str:
    return _kv(blocks, "Rank")


def _class_of(blocks: Any) -> str:
    return _kv(blocks, "Class")


def _merge_legacy_artifact_extras(
    official_stats: list[dict[str, str]],
    old_stats: Any,
) -> list[dict[str, str]]:
    """Keep artifact rows the official database no longer lists.

    Artifacts historically carried an "additional properties" block that the
    official snapshot does not expose.  Those rows are still useful on the
    card, so append any old row that has no matching official occurrence.
    """
    if not isinstance(old_stats, list):
        return official_stats
    remaining: dict[str, int] = {}
    for row in official_stats:
        label = str(row.get("label") or "")
        remaining[label] = remaining.get(label, 0) + 1
    extras: list[dict[str, str]] = []
    for row in old_stats:
        if not isinstance(row, dict):
            continue
        label = str(row.get("label") or "").strip()
        value = str(row.get("value") or "").strip()
        if not label or not value:
            continue
        if remaining.get(label, 0) > 0:
            remaining[label] -= 1
            continue
        candidate = {"label": label, "value": value}
        if candidate not in official_stats and candidate not in extras:
            extras.append(candidate)
    return official_stats + extras


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="stalzone-database root")
    parser.add_argument("--index", default="item_index.json")
    parser.add_argument("--existing", default="item_details.json")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    source_dir = Path(args.source)
    if not (source_dir / "ru" / "items").is_dir():
        print(f"error: {source_dir} has no ru/items directory", file=sys.stderr)
        return 2

    index = json.loads(Path(args.index).read_text(encoding="utf-8"))
    indexed_ids = [str(item.get("id")) for item in index.get("items", []) if item.get("id")]
    category_by_id = {
        str(item.get("id")): str(item.get("cat") or "")
        for item in index.get("items", [])
        if item.get("id")
    }

    existing: dict[str, Any] = {}
    existing_path = Path(args.existing)
    if existing_path.is_file():
        payload = json.loads(existing_path.read_text(encoding="utf-8"))
        existing = payload.get("details") or {}

    official = scan_source(source_dir)
    details: dict[str, Any] = {}
    changed = added = kept = empty = 0

    for item_id in indexed_ids:
        record = official.get(item_id)
        old = existing.get(item_id) if isinstance(existing.get(item_id), dict) else {}
        if record is None:
            if old:
                details[item_id] = dict(old)
                kept += 1
            continue

        stats = record["stats"]
        if not stats and old.get("stats"):
            stats = list(old["stats"])
            empty += 1
        elif old:
            if category_by_id.get(item_id, "").startswith("artefact") and old.get("stats"):
                stats = _merge_legacy_artifact_extras(stats, old["stats"])
            if stats != old.get("stats"):
                changed += 1
        else:
            added += 1

        description = record["description"] or str(old.get("description") or "")
        description_zh = str(old.get("description_zh") or "")
        if not stats and not description and not description_zh:
            continue
        details[item_id] = {
            "rank": record["rank"] or str(old.get("rank") or ""),
            "class": record["class"] or str(old.get("class") or ""),
            "description": description,
            "description_zh": description_zh,
            "stats": stats,
            "falloff": list(old.get("falloff") or []),
        }

    output = {
        "generated_at": datetime.now(timezone.utc).astimezone().date().isoformat(),
        "count": len(details),
        "details": details,
    }
    Path(args.out).write_text(
        json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(
        f"wrote {args.out}: {len(details)} details"
        f" | changed {changed} | added {added} | kept {kept} | empty-official {empty}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
