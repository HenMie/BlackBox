import Link from "next/link";
import { FileQuestion } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex h-dvh items-center justify-center bg-background">
      <div className="flex flex-col items-center gap-6 text-center px-4">
        <div className="flex h-20 w-20 items-center justify-center rounded-3xl bg-muted">
          <FileQuestion className="size-10 text-muted-foreground/50" />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-bold">404</h1>
          <p className="text-sm text-muted-foreground">
            Page not found
          </p>
        </div>
        <Link href="/">
          <Button variant="outline">Back to Home</Button>
        </Link>
      </div>
    </div>
  );
}
