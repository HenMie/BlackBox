"use client";

interface ContentBlockProps {
  content: string;
}

/**
 * 内容块渲染工厂 — 将消息文本渲染为段落。
 * 识别代码块 (```...```) 并使用 <pre> 渲染。
 */
export function ContentBlock({ content }: ContentBlockProps) {
  const blocks = parseBlocks(content);

  return (
    <div className="space-y-2">
      {blocks.map((block, i) =>
        block.type === "code" ? (
          <pre
            key={i}
            className="overflow-x-auto rounded-md bg-muted p-3 text-sm font-mono"
          >
            {block.lang && (
              <div className="mb-1 text-xs text-muted-foreground">{block.lang}</div>
            )}
            <code>{block.text}</code>
          </pre>
        ) : (
          <p key={i} className="whitespace-pre-wrap break-words leading-relaxed">
            {block.text}
          </p>
        ),
      )}
    </div>
  );
}

// ---- 解析 ----

interface Block {
  type: "text" | "code";
  text: string;
  lang?: string;
}

function parseBlocks(content: string): Block[] {
  const blocks: Block[] = [];
  const codeRegex = /```(\w*)\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match;

  while ((match = codeRegex.exec(content)) !== null) {
    // 代码块之前的文本
    if (match.index > lastIndex) {
      const text = content.slice(lastIndex, match.index).trim();
      if (text) blocks.push({ type: "text", text });
    }
    blocks.push({
      type: "code",
      lang: match[1] || undefined,
      text: match[2],
    });
    lastIndex = codeRegex.lastIndex;
  }

  // 剩余文本
  if (lastIndex < content.length) {
    const text = content.slice(lastIndex).trim();
    if (text) blocks.push({ type: "text", text });
  }

  if (blocks.length === 0 && content.trim()) {
    blocks.push({ type: "text", text: content });
  }

  return blocks;
}
