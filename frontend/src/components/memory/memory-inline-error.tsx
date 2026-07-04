"use client";

import { cn } from "@/lib/utils";

interface MemoryInlineErrorProps {
  title: string;
  detail: string;
  className?: string;
}

export function MemoryInlineError({ title, detail, className }: MemoryInlineErrorProps) {
  return (
    <div
      role="alert"
      className={cn(
        "space-y-1 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive",
        className,
      )}
    >
      <p className="font-medium">{title}</p>
      <p className="break-words text-xs text-destructive/80">{detail}</p>
    </div>
  );
}
