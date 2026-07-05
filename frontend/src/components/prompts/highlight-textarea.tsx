"use client";

import { useRef, useCallback } from "react";

const VARIABLE_REGEX = /(\{\{[\w.]+(?:\([^)]*\))?\}\})/;
const VARIABLE_REGEX_G = /(\{\{[\w.]+(?:\([^)]*\))?\}\})/g;

function HighlightTextarea({
  value,
  onChange,
  className,
  disabled,
  ariaLabel,
  title,
}: {
  value: string;
  onChange: (value: string) => void;
  className?: string;
  disabled?: boolean;
  ariaLabel?: string;
  title?: string;
}) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);

  const handleScroll = useCallback(() => {
    if (textareaRef.current && overlayRef.current) {
      overlayRef.current.scrollTop = textareaRef.current.scrollTop;
      overlayRef.current.scrollLeft = textareaRef.current.scrollLeft;
    }
  }, []);

  const parts = value.split(VARIABLE_REGEX_G);

  return (
    <div className={`relative ${className ?? ""}`}>
      {/* Highlight overlay */}
      <div
        ref={overlayRef}
        className="absolute inset-0 pointer-events-none overflow-hidden whitespace-pre-wrap break-words text-xs font-mono p-2 leading-[1.625]"
        aria-hidden
      >
        {parts.map((part, i) =>
          VARIABLE_REGEX.test(part) ? (
            <span
              key={i}
              className="bg-primary/20 text-primary rounded px-0.5"
            >
              {part}
            </span>
          ) : (
            <span key={i} className="text-transparent">{part}</span>
          )
        )}
      </div>
      {/* Actual textarea */}
      <textarea
        ref={textareaRef}
        className="relative z-10 w-full min-h-24 bg-transparent text-xs font-mono p-2 leading-[1.625] resize-y border rounded-md focus:outline-none focus:ring-1 focus:ring-ring caret-foreground disabled:opacity-50 disabled:cursor-not-allowed"
        style={{ color: "var(--foreground)" }}
        value={value}
        disabled={disabled}
        aria-label={ariaLabel}
        title={title}
        onChange={(e) => onChange(e.target.value)}
        onScroll={handleScroll}
      />
    </div>
  );
}

export { HighlightTextarea, VARIABLE_REGEX, VARIABLE_REGEX_G };
