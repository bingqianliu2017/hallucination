"""FastAPI：SSE 流式对话 + 职业规划 .docx 下载。"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from app.agent import run_agent_stream
from app.config import (
    CHAT_MODEL,
    OUTPUT_CAREER_DIR,
    ZHIPU_API_KEY,
    ZHIPU_BASE_URL,
)

app = FastAPI(title="Assistant Challenge API", version="0.1.0")

# CORS：浏览器对跨域 POST + JSON 会先 OPTIONS 预检。若页面 Origin 不在白名单（常见：用「Network」
# 地址如 http://192.168.x.x:5174、或 IPv6 http://[::1]:5174）会 400，前端表现为 Failed to fetch。
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5174",
        "http://localhost:5174",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d{1,3}\.\d{1,3})(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_private_network=True,
)

_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        if not ZHIPU_API_KEY.strip():
            raise HTTPException(
                status_code=500,
                detail="未配置 ZHIPU_API_KEY，请在 python_agent/.env 中设置。",
            )
        _client = AsyncOpenAI(api_key=ZHIPU_API_KEY, base_url=ZHIPU_BASE_URL)
    return _client


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)


@app.post("/api/chat/stream")
async def chat_stream(body: ChatRequest):
    client = get_client()
    msgs: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in body.messages]

    async def gen():
        try:
            async for ev in run_agent_stream(client=client, model=CHAT_MODEL, messages=msgs):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as e:  # noqa: BLE001 — 流式错误也要喂给前端
            err = {"type": "error", "message": str(e)}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'reason': 'error'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/career-docs/{file_id}")
async def download_career_doc(file_id: str):
    if not _UUID_RE.match(file_id or ""):
        raise HTTPException(status_code=400, detail="无效的 file_id")
    path = OUTPUT_CAREER_DIR / f"{file_id}.docx"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在或已过期")
    return FileResponse(
        path,
        filename=f"career_plan_{file_id[:8]}.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@app.get("/api/health")
async def health():
    return {"ok": True, "model": CHAT_MODEL}
