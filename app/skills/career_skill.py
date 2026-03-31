"""
职业规划 skill：三项信息齐备后由工具调用；内部 non-stream LLM 生成报告正文，再写入 .docx。
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from docx import Document
from openai import OpenAI

from app.config import CHAT_MODEL, OUTPUT_CAREER_DIR, ZHIPU_API_KEY, ZHIPU_BASE_URL

_REPORT_INSTRUCTION = """
请根据下列用户信息，用中文写一份简短职业规划报告（可分小节，不必套模板），必须包含：
1. 基于兴趣与技能的职业方向建议（可列 2～3 个方向）。
2. 为实现其职业目标，建议学习或提升的关键技能（分条列出）。

用户兴趣：{interests}
用户技能：{skills}
职业目标：{career_goals}

直接输出报告正文，不要开场白或「好的」等客套话。
""".strip()


def _sync_client() -> OpenAI:
    return OpenAI(api_key=ZHIPU_API_KEY, base_url=ZHIPU_BASE_URL)


def _generate_report_body(
    client: OpenAI,
    interests: str,
    skills: str,
    career_goals: str,
) -> str:
    prompt = _REPORT_INSTRUCTION.format(
        interests=interests.strip(),
        skills=skills.strip(),
        career_goals=career_goals.strip(),
    )
    resp = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": "你是资深职业规划顾问，输出专业、务实的中文短文。"},
            {"role": "user", "content": prompt},
        ],
        temperature=0.6,
        stream=False,
    )
    if not resp.choices:
        return "（生成失败：模型未返回内容）"
    return (resp.choices[0].message.content or "").strip()


def _write_docx(path: Path, interests: str, skills: str, goals: str, body: str) -> None:
    doc = Document()
    doc.add_heading("职业规划报告", 0)
    doc.add_paragraph("一、基本信息")
    doc.add_paragraph(f"兴趣：{interests.strip()}")
    doc.add_paragraph(f"技能：{skills.strip()}")
    doc.add_paragraph(f"职业目标：{goals.strip()}")
    doc.add_paragraph("")
    doc.add_heading("二、规划与建议", level=1)
    for para in body.split("\n"):
        p = para.strip()
        if p:
            doc.add_paragraph(p)
    doc.save(str(path))


def create_career_plan_document_impl(
    interests: str,
    skills: str,
    career_goals: str,
) -> str:
    """生成 .docx，返回 JSON 字符串（tool role 消息内容）。"""
    interests = (interests or "").strip()
    skills = (skills or "").strip()
    career_goals = (career_goals or "").strip()
    if not (interests and skills and career_goals):
        return json.dumps(
            {"ok": False, "error": "兴趣、技能、职业目标三项均需非空后再生成文档。"},
            ensure_ascii=False,
        )

    client = _sync_client()
    body = _generate_report_body(client, interests, skills, career_goals)
    file_id = str(uuid.uuid4())
    path = OUTPUT_CAREER_DIR / f"{file_id}.docx"
    _write_docx(path, interests, skills, career_goals, body)

    preview = body[:400] + ("…" if len(body) > 400 else "")
    origin = os.getenv("ASSISTANT_PUBLIC_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
    return json.dumps(
        {
            "ok": True,
            "file_id": file_id,
            "filename": path.name,
            "download_url": f"{origin}/api/career-docs/{file_id}",
            "message": "已生成 Word 文档。请向用户说明可通过下载链接获取完整报告。",
            "report_preview": preview,
        },
        ensure_ascii=False,
    )
