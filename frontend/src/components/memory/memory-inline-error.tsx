"use client";

import { useId } from "react";
import { cn } from "@/lib/utils";

interface MemoryInlineErrorProps {
  title: string;
  detail: string;
  className?: string;
}

export function MemoryInlineError({ title, detail, className }: MemoryInlineErrorProps) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "space-y-1 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive",
        className,
      )}
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId} className="break-words text-xs text-destructive/80">{detail}</p>
    </div>
  );
}
