"use client";

import { useMemo } from "react";
import { Streamdown } from "streamdown";
import { code } from "@streamdown/code";
import { cjk } from "@streamdown/cjk";
import "streamdown/styles.css";
import { ImageGenPlaceholder } from "./image-gen-placeholder";
import type { ImageJobState } from "@/stores/chat-store";
import type { Components } from "streamdown";

interface MarkdownRendererProps {
  content: string;
  isStreaming?: boolean;
  imageJobs?: Record<string, ImageJobState>;
}

const IMAGE_PLACEHOLDER_RE = /\[generating_image:([a-f0-9-]+)\]/g;

/** Replace [generating_image:uuid] with Markdown image syntax for Streamdown interception. */
export function preprocessContent(content: string): string {
  let result = content.replace(
    IMAGE_PLACEHOLDER_RE,
    "![generating_image](IMG_PLACEHOLDER:$1)",
  );

  // SillyTavern-style quote highlighting:
  // Wrap "double quoted" text in <qdq> tags for dialogue styling
  // Wrap 「CJK single corner bracket」 text in <qcjk> tags
  // Wrap 『CJK double corner bracket』 text in <qcjk2> tags
  // These tags are whitelisted via Streamdown's allowedTags prop.
  result = result.replace(/\u300e([^\u300f]*?)\u300f/g, "<qcjk2>\u300e$1\u300f</qcjk2>");
  result = result.replace(/\u300c([^\u300d]*?)\u300d/g, "<qcjk>\u300c$1\u300d</qcjk>");
  // Match both curly quotes \u201c...\u201d and straight quotes "..."
  result = result.replace(/\u201c([^\u201d]*?)\u201d/g, "<qdq>\u201c$1\u201d</qdq>");
  result = result.replace(/"([^"]*?)"/g, '<qdq>"$1"</qdq>');

  return result;
}

const plugins = { code, cjk };

const allowedTags = {
  qdq: [],
  qcjk: [],
  qcjk2: [],
};

export function MarkdownRenderer({
  content,
  isStreaming,
  imageJobs,
}: MarkdownRendererProps) {
  const processed = useMemo(() => preprocessContent(content), [content]);

  const components = useMemo<Components>(
    () => ({
      img: ({ src, alt, ...props }) => {
        const srcStr = typeof src === "string" ? src : "";
        if (srcStr.startsWith("IMG_PLACEHOLDER:")) {
          const jobId = srcStr.slice("IMG_PLACEHOLDER:".length);
          return (
            <ImageGenPlaceholder
              jobId={jobId}
              status={imageJobs?.[jobId]?.status ?? "pending"}
              url={imageJobs?.[jobId]?.url}
              width={imageJobs?.[jobId]?.width}
              height={imageJobs?.[jobId]?.height}
              error={imageJobs?.[jobId]?.error}
            />
          );
        }
        // eslint-disable-next-line @next/next/no-img-element
        return <img src={srcStr} alt={alt} className="max-w-full rounded-md" {...props} />;
      },
      a: ({ href, children, ...props }) => (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="text-primary underline underline-offset-2 hover:text-primary/80"
          {...props}
        >
          {children}
        </a>
      ),
      p: ({ children, ...props }) => (
        <p className="text-inherit leading-[1.82] [&:not(:last-child)]:mb-4" {...props}>
          {children}
        </p>
      ),
      pre: ({ children, ...props }) => (
        <pre
          className="my-4 overflow-x-auto rounded-[1rem] border border-paper-border/30 bg-paper-muted/40 px-4 py-3 text-[0.92em]"
          {...props}
        >
          {children}
        </pre>
      ),
      code: ({ children, className, ...props }) => {
        const isBlock = className?.includes("language-");
        if (isBlock) {
          return (
            <code className={className} {...props}>
              {children}
            </code>
          );
        }
        return (
          <code
            className="rounded-md border border-paper-border/20 bg-paper-muted/42 px-1.5 py-0.5 text-[0.92em] font-mono"
            {...props}
          >
            {children}
          </code>
        );
      },
      table: ({ children, ...props }) => (
        <div className="my-4 overflow-x-auto rounded-[1rem] border border-paper-border/22 bg-white/35">
          <table
            className="min-w-full border-collapse text-[0.92em]"
            {...props}
          >
            {children}
          </table>
        </div>
      ),
      th: ({ children, ...props }) => (
        <th
          className="border-b border-paper-border/24 bg-paper-muted/38 px-3 py-2 text-left font-medium"
          {...props}
        >
          {children}
        </th>
      ),
      td: ({ children, ...props }) => (
        <td className="border-b border-paper-border/16 px-3 py-2" {...props}>
          {children}
        </td>
      ),
      blockquote: ({ children, ...props }) => (
        <blockquote
          className="my-3 border-l border-paper-border/55 pl-4 italic leading-[1.78] text-muted-foreground"
          {...props}
        >
          {children}
        </blockquote>
      ),
      ul: ({ children, ...props }) => (
        <ul className="my-3 list-disc list-inside space-y-2 leading-[1.78]" {...props}>
          {children}
        </ul>
      ),
      ol: ({ children, ...props }) => (
        <ol className="my-3 list-decimal list-inside space-y-2 leading-[1.78]" {...props}>
          {children}
        </ol>
      ),
      h1: ({ children, ...props }) => (
        <h1 className="mb-1 text-[1.18em] font-bold leading-snug" {...props}>{children}</h1>
      ),
      h2: ({ children, ...props }) => (
        <h2 className="mb-1 text-[1.1em] font-bold leading-snug" {...props}>{children}</h2>
      ),
      h3: ({ children, ...props }) => (
        <h3 className="mb-0.5 text-[1em] font-bold leading-snug" {...props}>{children}</h3>
      ),
      // SillyTavern-style quote highlighting
      qdq: ({ children }: { children?: React.ReactNode }) => (
        <span className="text-[oklch(0.65_0.15_55)] dark:text-[oklch(0.78_0.12_55)]">{children}</span>
      ),
      qcjk: ({ children }: { children?: React.ReactNode }) => (
        <span className="text-[oklch(0.55_0.18_250)] dark:text-[oklch(0.72_0.14_250)]">{children}</span>
      ),
      qcjk2: ({ children }: { children?: React.ReactNode }) => (
        <span className="text-[oklch(0.58_0.14_330)] dark:text-[oklch(0.74_0.12_330)]">{children}</span>
      ),
    }),
    [imageJobs],
  );

  return (
    <Streamdown
      plugins={plugins}
      components={components}
      allowedTags={allowedTags}
      isAnimating={isStreaming}
      shikiTheme={["github-light", "github-dark"]}
    >
      {processed}
    </Streamdown>
  );
}
