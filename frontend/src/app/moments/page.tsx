"use client";

import { MomentsFeed } from "@/components/moments-feed";

export default function MomentsPage() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b px-4 py-3">
        <h1 className="text-lg font-semibold">Moments</h1>
      </div>
      <MomentsFeed />
    </div>
  );
}
