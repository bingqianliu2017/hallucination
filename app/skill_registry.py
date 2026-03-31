"""
Purpose: Load OpenClaw-style Skills from app/skill_docs/*.md (YAML frontmatter + Markdown).
Public: load_skills, get_skill, format_catalog_for_prompt, read_skill_document
Dependencies: PyYAML
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

_SKILLS_DIR = Path(__file__).resolve().parent / "skill_docs"

_registry: dict[str, "SkillEntry"] | None = None


@dataclass(frozen=True)
class SkillEntry:
    skill_id: str
    name: str
    description: str
    metadata: dict[str, Any]
    body: str
    full_document: str
    source_path: str


def _parse_frontmatter(raw: str) -> tuple[dict[str, Any], str, str]:
    text = raw.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text, text
    rest = text[3:]
    idx = rest.find("\n---")
    if idx == -1:
        return {}, text, text
    fm_block = rest[:idx]
    body = rest[idx + 4 :].lstrip("\n")
    meta = yaml.safe_load(fm_block) or {}
    if not isinstance(meta, dict):
        return {}, body, text
    return meta, body, text


def load_skills(*, force_reload: bool = False) -> dict[str, SkillEntry]:
    global _registry
    if _registry is not None and not force_reload:
        return _registry
    out: dict[str, SkillEntry] = {}
    if _SKILLS_DIR.is_dir():
        for path in sorted(_SKILLS_DIR.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            meta, body, full_doc = _parse_frontmatter(raw)
            sid = str(meta.get("name") or path.stem).strip()
            if not sid:
                continue
            desc = str(meta.get("description") or "").strip()
            md_raw = meta.get("metadata")
            metadata: dict[str, Any] = md_raw if isinstance(md_raw, dict) else {}
            out[sid] = SkillEntry(
                skill_id=sid,
                name=sid,
                description=desc,
                metadata=metadata,
                body=body,
                full_document=full_doc.strip(),
                source_path=str(path),
            )
    _registry = out
    return out


def get_skill(skill_id: str) -> SkillEntry | None:
    sid = (skill_id or "").strip()
    if not sid:
        return None
    return load_skills().get(sid)


def format_catalog_for_prompt() -> str:
    items = sorted(load_skills().values(), key=lambda s: s.skill_id)
    if not items:
        return "（尚未加载任何知识库；请在 app/skill_docs/ 下添加 *.md）"
    lines: list[str] = []
    for s in items:
        emoji = ""
        oc = s.metadata.get("openclaw") if isinstance(s.metadata, dict) else None
        if isinstance(oc, dict) and oc.get("emoji"):
            emoji = f"{str(oc['emoji']).strip()} "
        lines.append(f"- {emoji}**`{s.skill_id}`** — {s.description}")
    return "\n".join(lines)


def read_skill_document(skill_id: str) -> tuple[bool, str]:
    import json

    sid = (skill_id or "").strip()
    if not sid:
        return False, json.dumps({"error": "缺少参数 skill_id"}, ensure_ascii=False)
    s = get_skill(sid)
    if s is None:
        ids = sorted(load_skills().keys())
        return False, json.dumps(
            {
                "error": f"未知知识库: {sid}",
                "hint": "请从系统提示中的「可用知识库」选择有效 ID",
                "available_skill_ids": ids,
            },
            ensure_ascii=False,
        )
    return True, s.full_document
