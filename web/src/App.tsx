import { useCallback, useEffect, useRef, useState } from "react";
import { MsgMarkdown } from "./MsgMarkdown";

type Role = "user" | "assistant";

interface Msg {
  role: Role;
  content: string;
}

/**
 * 后端基址。注意：`??` 无法跳过空字符串；若 .env 里写了 `VITE_API_BASE=` 会变成相对路径，请求会打到 Vite 而非 FastAPI。
 * 空字符串时走「同源 + Vite proxy」：`/api` 由 vite.config 转发到 8000。
 */
function resolveApiBase(): string {
  const raw = import.meta.env.VITE_API_BASE;
  if (typeof raw === "string" && raw.trim() !== "") {
    return raw.trim().replace(/\/$/, "");
  }
  return "";
}

const API_BASE = resolveApiBase();

const EXAMPLE_PROMPTS = ["成都今天天气怎么样？", "帮我做一下职业规划"] as const;

function SendIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="M12 19V5M5 12l7-7 7 7" />
    </svg>
  );
}

export default function App() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [toolLine, setToolLine] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const mainRef = useRef<HTMLElement | null>(null);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = mainRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [messages, loading, toolLine]);

  useEffect(() => {
    const ta = composerRef.current;
    if (!ta) return;
    ta.style.height = "0px";
    const next = Math.min(200, Math.max(48, ta.scrollHeight));
    ta.style.height = `${next}px`;
  }, [input]);

  /** 拆分 SSE 事件（以空行分隔）；drainAll 时在流末尾消化不含结尾空行的剩余缓冲 */
  const consumeSseBlocks = useCallback((raw: string, drainAll: boolean) => {
    const parts = raw.split("\n\n");
    if (drainAll) {
      const blocks = parts.map((p) => p.trim()).filter(Boolean);
      return { blocks, rest: "" };
    }
    if (parts.length <= 1) {
      return { blocks: [] as string[], rest: raw };
    }
    return { blocks: parts.slice(0, -1), rest: parts[parts.length - 1] ?? "" };
  }, []);

  type ParsedSse =
    | { kind: "delta"; content: string }
    | { kind: "tool_exec"; name: string }
    | { kind: "error"; message: string }
    | { kind: "other" };

  const parseSseDataLine = useCallback((raw: string): ParsedSse | undefined => {
    const line = raw.trim();
    if (!line.startsWith("data:")) {
      return undefined;
    }
    const payload = line.slice(5).trim();
    let ev: Record<string, unknown>;
    try {
      ev = JSON.parse(payload) as Record<string, unknown>;
    } catch {
      return undefined;
    }
    if (ev.type === "delta" && typeof ev.content === "string") {
      return { kind: "delta", content: ev.content };
    }
    if (ev.type === "tool_exec" && typeof ev.name === "string") {
      return { kind: "tool_exec", name: ev.name };
    }
    if (ev.type === "error") {
      return {
        kind: "error",
        message: typeof ev.message === "string" ? ev.message : "流式错误",
      };
    }
    return { kind: "other" };
  }, []);

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;

    const nextMessages: Msg[] = [...messages, { role: "user", content: text }];
    setMessages(nextMessages);
    setInput("");
    setLoading(true);
    setToolLine(null);

    abortRef.current?.abort();
    abortRef.current = new AbortController();

    let assistantSoFar = "";
    setMessages([...nextMessages, { role: "assistant", content: "" }]);

    const handleEvent = (payload: string) => {
      const parsed = parseSseDataLine(payload);
      if (!parsed || parsed.kind === "other") return;
      if (parsed.kind === "delta") {
        assistantSoFar += parsed.content;
        setMessages((prev) => {
          const copy = [...prev];
          const last = copy[copy.length - 1];
          if (last?.role === "assistant") {
            copy[copy.length - 1] = { role: "assistant", content: assistantSoFar };
          }
          return copy;
        });
      } else if (parsed.kind === "tool_exec") {
        setToolLine(`工具执行：${parsed.name}`);
      } else if (parsed.kind === "error") {
        setToolLine(parsed.message);
      }
    };

    try {
      const res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: nextMessages.map((m) => ({ role: m.role, content: m.content })),
        }),
        signal: abortRef.current.signal,
      });

      if (!res.ok || !res.body) {
        throw new Error(`HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (value) {
          buf += dec.decode(value, { stream: true });
        }
        if (done) {
          buf += dec.decode();
          const { blocks } = consumeSseBlocks(buf, true);
          for (const block of blocks) {
            const b = block.trim();
            if (!b) continue;
            for (const line of b.split("\n")) {
              const t = line.trim();
              if (t.startsWith("data:")) handleEvent(t);
            }
          }
          break;
        }
        const { blocks, rest } = consumeSseBlocks(buf, false);
        buf = rest;
        for (const block of blocks) {
          const b = block.trim();
          if (!b) continue;
          for (const line of b.split("\n")) {
            const t = line.trim();
            if (t.startsWith("data:")) handleEvent(t);
          }
        }
      }
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      const msg = e instanceof Error ? e.message : String(e);
      setMessages((prev) => {
        const copy = [...prev];
        const last = copy[copy.length - 1];
        if (last?.role === "assistant") {
          copy[copy.length - 1] = { role: "assistant", content: `[错误] ${msg}` };
        }
        return copy;
      });
    } finally {
      setLoading(false);
    }
  }, [consumeSseBlocks, input, loading, messages, parseSseDataLine]);

  return (
    <div className="app-root">
      <div className="bg-blob bg-blob--1" aria-hidden />
      <div className="bg-blob bg-blob--2" aria-hidden />
      <div className="bg-blob bg-blob--3" aria-hidden />

      <div className="app-shell">
        <div className="glass-panel app-card">
          <header className="app-header">
            <div className="app-title-row">
              <div className="app-icon" aria-hidden>
                ✦
              </div>
              <div>
                <h1 className="app-title">个人助理</h1>
                <p className="app-subtitle">天气 · 职业规划 · 流式回复</p>
              </div>
            </div>
            <div className="header-accent-line" aria-hidden />
          </header>

          <main ref={mainRef} className="app-main">
            {messages.length === 0 && (
              <div className="empty-hint">
                向助理提问，支持天气查询与职业规划报告（Word）生成。
                <div className="chip-row">
                  {EXAMPLE_PROMPTS.map((p) => (
                    <button
                      key={p}
                      type="button"
                      className="chip"
                      disabled={loading}
                      onClick={() => setInput(p)}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            )}
            <ul className="msg-list">
              {messages.map((m, i) => (
                <li
                  key={i}
                  className={`msg-bubble ${m.role === "user" ? "msg-bubble--user" : "msg-bubble--assistant"}`}
                >
                  <span className="msg-label">{m.role === "user" ? "你" : "助理"}</span>
                  <div className="msg-body">
                    {m.content ? (
                      <MsgMarkdown content={m.content} variant={m.role === "user" ? "user" : "assistant"} />
                    ) : loading && m.role === "assistant" ? (
                      <span className="typing-dots" aria-label="正在输入">
                        <span />
                        <span />
                        <span />
                      </span>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
            {toolLine && (
              <div className="tool-banner">
                <strong>状态</strong> · {toolLine}
              </div>
            )}
          </main>

          <footer className="app-footer">
            <div className={`composer ${loading ? "composer--disabled" : ""}`}>
              <textarea
                ref={composerRef}
                className="composer-input"
                rows={1}
                value={input}
                disabled={loading}
                placeholder="询问助理…"
                aria-label="消息输入"
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key !== "Enter" || e.shiftKey) return;
                  const ne = e.nativeEvent;
                  if (ne.isComposing || (ne as KeyboardEvent & { keyCode?: number }).keyCode === 229) {
                    return;
                  }
                  e.preventDefault();
                  void send();
                }}
              />
              <div className="composer-bottom">
                <span className="composer-hint">
                  <kbd className="kbd">Enter</kbd> 发送 · <kbd className="kbd">Shift</kbd>+<kbd className="kbd">Enter</kbd>{" "}
                  换行
                </span>
                <button
                  type="button"
                  className="composer-send"
                  disabled={loading || !input.trim()}
                  aria-label="发送"
                  onClick={() => void send()}
                >
                  <SendIcon />
                </button>
              </div>
            </div>
          </footer>
        </div>
      </div>
    </div>
  );
}
