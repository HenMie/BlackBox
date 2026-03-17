import { getTranslations } from "next-intl/server";
import { getLocale } from "next-intl/server";
import { BookHeart, MessageSquare, Sparkles } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const locale = await getLocale();
  const appName = locale === "zh-CN" ? "黑匣子" : "BlackBox";
  const t = await getTranslations("auth");

  return (
    <div className="relative flex min-h-dvh w-full flex-col overflow-hidden px-4 py-4 md:px-8 md:py-6">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute left-[10%] top-[8%] h-[360px] w-[360px] rounded-full bg-[radial-gradient(circle,oklch(0.84_0.07_76/0.26),transparent_68%)] blur-3xl" />
        <div className="absolute bottom-[8%] right-[8%] h-[320px] w-[320px] rounded-full bg-[radial-gradient(circle,oklch(0.9_0.02_55/0.26),transparent_70%)] blur-3xl" />
      </div>

      <div className="relative z-10 flex items-center justify-between gap-3">
        <div className="paper-chip rounded-full px-4 py-1.5 text-[11px] font-medium">
          {locale === "zh-CN" ? "Auth / Scrapbook" : "Auth / Scrapbook"}
        </div>
        <ThemeToggle />
      </div>

      <div className="relative z-10 flex flex-1 items-center justify-center py-6 md:py-10">
        <div className="paper-panel paper-shell grid w-full max-w-6xl overflow-hidden rounded-[2rem] border border-paper-border/80 md:grid-cols-[minmax(0,1.05fr)_minmax(360px,0.95fr)]">
          <section className="paper-divider relative flex flex-col justify-between gap-6 border-b border-paper-border/70 bg-paper/84 px-6 py-7 md:border-b-0 md:border-r md:px-10 md:py-10">
            <div className="space-y-6">
              <div className="flex items-center gap-4">
                <div className="flex h-14 w-14 items-center justify-center rounded-[1.4rem] border border-paper-border/80 bg-primary/10 text-primary shadow-[0_10px_24px_oklch(0.58_0.07_63/0.14)]">
                  <MessageSquare className="size-7" />
                </div>
                <div>
                  <p className="paper-eyebrow text-[11px] font-medium">{appName}</p>
                  <h1 className="mt-2 text-3xl font-semibold tracking-tight text-foreground md:text-4xl">
                    {locale === "zh-CN" ? "先登录，再继续翻开这本册子。" : "Open the scrapbook, one calm page at a time."}
                  </h1>
                </div>
              </div>
              <p className="max-w-xl text-sm leading-7 text-muted-foreground md:text-[15px]">
                {t("heroTagline")}
              </p>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="paper-note rounded-[1.5rem] p-4">
                <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                  <BookHeart className="size-4 text-primary" />
                  <span>{locale === "zh-CN" ? "真实入口" : "Real entry point"}</span>
                </div>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">
                  {locale === "zh-CN"
                    ? "登录成功后回到消息工作台；注册开放、关闭或不可用都要明确写清。"
                    : "Login returns you to the message workspace, with registration state always explicit."}
                </p>
              </div>
              <div className="paper-note rounded-[1.5rem] p-4">
                <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                  <Sparkles className="size-4 text-primary" />
                  <span>{locale === "zh-CN" ? "温和而清晰" : "Calm and explicit"}</span>
                </div>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">
                  {locale === "zh-CN"
                    ? "类纸材质只服务阅读与判断，不掩盖错误、状态与下一步动作。"
                    : "Paper-like surfaces support reading clarity, never hiding errors or next steps."}
                </p>
              </div>
            </div>
          </section>

          <section className="flex items-center bg-paper-muted/45 px-4 py-5 md:px-8 md:py-10">
            <div className="mx-auto w-full max-w-md space-y-4">
              <div className="space-y-2 px-2">
                <p className="paper-eyebrow text-[11px] font-medium">{locale === "zh-CN" ? "登录工作台" : "Auth workspace"}</p>
                <p className="text-sm leading-6 text-muted-foreground">
                  {locale === "zh-CN"
                    ? "把主动作、状态反馈和下一步入口收在同一张纸页里。"
                    : "Keep the main action, state feedback, and next entry on the same page."}
                </p>
              </div>
              {children}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
