"use client";

import Link from "next/link";

export default function ForbiddenPage() {
  return (
    <main className="flex min-h-dvh items-center justify-center bg-background px-6">
      <div className="max-w-md space-y-3 text-center">
        <h1 className="text-2xl font-semibold">Access denied</h1>
        <p className="text-sm text-muted-foreground">
          You must be an admin to view this page.
        </p>
        <Link href="/" className="text-sm text-primary underline-offset-4 hover:underline">
          Back to home
        </Link>
      </div>
    </main>
  );
}
