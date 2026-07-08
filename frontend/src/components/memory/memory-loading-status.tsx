"use client";

import { cn } from "@/lib/utils";

interface MemoryLoadingStatusProps {
  children: React.ReactNode;
  className?: string;
}

export function MemoryLoadingStatus({
  children,
  className,
}: MemoryLoadingStatusProps) {
  return (
    <p
      role="status"
      aria-live="polite"
      aria-busy="true"
      aria-atomic="true"
      className={cn("text-sm text-muted-foreground", className)}
    >
      {children}
    </p>
  );
}
