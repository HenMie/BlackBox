"use client";

import { useId } from "react";
import { AlertCircle } from "lucide-react";

import { cn } from "@/lib/utils";

export function AuthInlineAlert({
  title,
  detail,
  className,
}: {
  title: string;
  detail: string;
  className?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-[1.4rem] border border-destructive/25 bg-destructive/10 px-4 py-3 text-sm text-destructive shadow-[inset_0_1px_0_oklch(1_0_0/0.3)]",
        className,
      )}
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <div className="min-w-0">
          <p id={titleId} className="sr-only">{title}</p>
          <p id={detailId} className="break-words">{detail}</p>
        </div>
      </div>
    </div>
  );
}
