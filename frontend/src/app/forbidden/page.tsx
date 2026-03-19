import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ForbiddenPage() {
  return (
    <main className="flex min-h-dvh items-center justify-center bg-[linear-gradient(180deg,color-mix(in_oklab,var(--paper-strong)_90%,white),var(--paper)_72%)] px-4 py-10 text-foreground sm:px-6">
      <section className="paper-panel paper-shell w-full max-w-2xl rounded-[2rem] border-transparent bg-paper/88 px-5 py-8 shadow-none sm:px-8 sm:py-10">
        <div className="paper-divider mb-6 flex items-start justify-between gap-4 border-b border-paper-border/60 pb-5">
          <div>
            <p className="paper-eyebrow text-[11px] font-medium tracking-[0.24em] text-muted-foreground">
              权限提示
            </p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-[2rem]">
              当前页面仅限管理员访问
            </h1>
          </div>
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-[1.35rem] bg-paper-muted/70 text-primary shadow-[inset_0_1px_0_oklch(1_0_0/0.3)]">
            <ShieldAlert className="size-7" />
          </div>
        </div>

        <div className="space-y-5">
          <div className="paper-note rounded-[1.5rem] border-transparent px-4 py-4 text-sm leading-6 text-muted-foreground sm:px-5">
            你的账号暂时没有查看此页所需的管理权限。若你认为这是误判，请联系管理员确认角色配置后再重试。
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted-foreground">
              你可以先返回首页，继续浏览其余 scrapbook 页面内容。
            </p>
            <Button asChild variant="outline" className="min-w-32 rounded-full">
              <Link href="/">返回首页</Link>
            </Button>
          </div>
        </div>
      </section>
    </main>
  );
}
