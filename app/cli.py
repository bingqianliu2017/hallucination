"""命令行流式对话（同一套 Agent）。"""

from __future__ import annotations

import asyncio
import sys

from openai import AsyncOpenAI

from app.agent import run_agent_stream
from app.config import CHAT_MODEL, ZHIPU_API_KEY, ZHIPU_BASE_URL


async def main() -> None:
    if not ZHIPU_API_KEY.strip():
        print("请设置环境变量 ZHIPU_API_KEY", file=sys.stderr)
        sys.exit(1)
    client = AsyncOpenAI(api_key=ZHIPU_API_KEY, base_url=ZHIPU_BASE_URL)
    history: list[dict[str, str]] = []

    print("输入 exit 退出。助手回复将流式打印。")
    while True:
        try:
            line = input("\n你: ").strip()
        except EOFError:
            break
        if not line or line.lower() in ("exit", "quit"):
            break
        history.append({"role": "user", "content": line})
        print("助理: ", end="", flush=True)
        reply_parts: list[str] = []
        async for ev in run_agent_stream(client=client, model=CHAT_MODEL, messages=history):
            if ev.get("type") == "delta":
                piece = ev.get("content", "")
                reply_parts.append(piece)
                print(piece, end="", flush=True)
            elif ev.get("type") == "tool_exec":
                print(f"\n[工具: {ev.get('name')}]\n", end="", flush=True)
            elif ev.get("type") == "error":
                print(f"\n[错误] {ev.get('message')}", flush=True)
        print()
        history.append({"role": "assistant", "content": "".join(reply_parts) or "（无文本回复）"})


if __name__ == "__main__":
    asyncio.run(main())
