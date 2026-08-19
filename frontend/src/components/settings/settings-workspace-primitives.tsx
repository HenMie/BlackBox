"use client";

import { Skeleton } from "@/components/ui/skeleton";

export function SettingsWorkspaceLoadingState() {
  return (
    <div className="space-y-6 py-6" role="status" aria-busy="true">
      <div className="space-y-2 border-b pb-6">
        <Skeleton className="h-7 w-48 rounded-md" />
        <Skeleton className="h-4 w-[28rem] max-w-full rounded-md" />
      </div>
      <div className="space-y-4">
        <Skeleton className="h-24 rounded-lg" />
        <Skeleton className="h-40 rounded-lg" />
        <Skeleton className="h-24 rounded-lg" />
      </div>
    </div>
  );
}
