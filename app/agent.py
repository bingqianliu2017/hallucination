"""
Agent loop：流式 chat + 按 index 累积 tool_calls；工具含 read_skill、get_time、get_weather、create_career_plan_document。
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from typing import Any

from openai import AsyncOpenAI

from app.prompts import build_system_prompt
from app.skill_registry import read_skill_document
from app.skills.career_skill import create_career_plan_document_impl
from app.skills.openweather_skill import get_weather_impl
from app.time_tools import get_time_impl
from app.tools_def import TOOL_DEFINITIONS


def _merge_tool_delta(acc: dict[int, dict[str, Any]], tc: Any) -> None:
    idx = getattr(tc, "index", 0) or 0
    if idx not in acc:
        acc[idx] = {"id": "", "name": "", "arguments": ""}
    if getattr(tc, "id", None):
        acc[idx]["id"] = tc.id
    fn = getattr(tc, "function", None)
    if fn is not None:
        if getattr(fn, "name", None):
            acc[idx]["name"] = fn.name
        if getattr(fn, "arguments", None):
            acc[idx]["arguments"] += fn.arguments


def _acc_to_openai_tool_calls(acc: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx in sorted(acc.keys()):
        row = acc[idx]
        out.append(
            {
                "id": row["id"],
                "type": "function",
                "function": {
                    "name": row["name"],
                    "arguments": row["arguments"],
                },
            }
        )
    return out


def _execute_tool(name: str, raw_args: str) -> str:
    try:
        args = json.loads(raw_args) if raw_args else {}
    except json.JSONDecodeError:
        return json.dumps({"error": "工具参数 JSON 无效"}, ensure_ascii=False)

    if name == "read_skill":
        _ok, text = read_skill_document(str(args.get("skill_id", "")))
        return text

    if name == "get_time":
        return get_time_impl(str(args.get("timezone", "")))

    if name == "get_weather":
        return get_weather_impl(str(args.get("loc", "")))

    if name == "create_career_plan_document":
        return create_career_plan_document_impl(
            str(args.get("interests", "")),
            str(args.get("skills", "")),
            str(args.get("career_goals", "")),
        )

    return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)


async def run_agent_stream(
    *,
    client: AsyncOpenAI,
    model: str,
    messages: list[Mapping[str, Any]],
    max_rounds: int = 12,
) -> AsyncIterator[dict[str, Any]]:
    """
    多轮工具循环；行为由 build_system_prompt 与工具定义约束。

    对外产出：
    - {"type":"delta","content": str} — 与上游流式 chunk 同步下发
    - {"type":"tool_exec","name": str}
    - {"type":"done","reason": str}
    """
    api_messages: list[dict[str, Any]] = [
        {"role": "system", "content": build_system_prompt()},
        *[dict(m) for m in messages],
    ]

    for _ in range(max_rounds):
        acc: dict[int, dict[str, Any]] = {}
        content_parts: list[str] = []
        finish_reason: str | None = None

        stream = await client.chat.completions.create(
            model=model,
            messages=api_messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            temperature=0.6,
            stream=True,
        )

        async for chunk in stream:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            delta = choice.delta

            if getattr(delta, "content", None):
                piece = delta.content or ""
                content_parts.append(piece)
                if piece:
                    yield {"type": "delta", "content": piece}

            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls or []:
                    _merge_tool_delta(acc, tc)

            fr = getattr(choice, "finish_reason", None)
            if fr:
                finish_reason = fr

        full_text = "".join(content_parts)
        tool_calls = _acc_to_openai_tool_calls(acc)

        if not tool_calls:
            api_messages.append({"role": "assistant", "content": full_text or ""})
            yield {"type": "done", "reason": finish_reason or "stop"}
            return

        assistant_msg: dict[str, Any] = {"role": "assistant"}
        if full_text:
            assistant_msg["content"] = full_text
        elif tool_calls:
            assistant_msg["content"] = None
        else:
            assistant_msg["content"] = ""
        if tool_calls:
            assistant_msg["tool_calls"] = tool_calls
        api_messages.append(assistant_msg)

        for tc in tool_calls:
            name = tc["function"]["name"]
            raw_args = tc["function"]["arguments"]
            yield {"type": "tool_exec", "name": name}
            result = _execute_tool(name, raw_args)
            api_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                }
            )

    yield {"type": "done", "reason": "max_rounds"}
