import ReactMarkdown from "react-markdown";
import remarkBreaks from "remark-breaks";
import remarkGfm from "remark-gfm";

interface MsgMarkdownProps {
  content: string;
  /** 助理气泡略宽行高；用户气泡更紧凑 */
  variant?: "assistant" | "user";
}

export function MsgMarkdown({ content, variant = "assistant" }: MsgMarkdownProps) {
  if (!content.trim()) return null;

  return (
    <div
      className={`markdown-body markdown-body--${variant}`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkBreaks]}
        components={{
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
