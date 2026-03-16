import { getTranslations } from "next-intl/server";
import { getLocale } from "next-intl/server";
import { MessageSquare } from "lucide-react";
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
    <div className="relative flex min-h-dvh w-full flex-col overflow-hidden">
      {/* Background atmosphere with subtle texture */}
      <div className="absolute inset-0 bg-background">
        {/* Subtle product-color texture — dark mode */}
        <div className="pointer-events-none absolute inset-0 hidden dark:block">
          <div className="absolute top-[15%] left-[20%] h-[720px] w-[720px] rounded-full [background:radial-gradient(circle,oklch(0.20_0.04_45/0.35)_0%,transparent_65%)]" />
          <div className="absolute bottom-[10%] right-[15%] h-[580px] w-[580px] rounded-full [background:radial-gradient(circle,oklch(0.18_0.03_55/0.25)_0%,transparent_65%)]" />
        </div>
        {/* Subtle accent texture — light mode */}
        <div className="pointer-events-none absolute inset-0 dark:hidden">
          <div className="absolute top-[10%] right-[15%] h-[640px] w-[640px] rounded-full [background:radial-gradient(circle,oklch(0.52_0.20_250/0.05)_0%,transparent_70%)]" />
          <div className="absolute bottom-[15%] left-[10%] h-[520px] w-[520px] rounded-full [background:radial-gradient(circle,oklch(0.55_0.18_60/0.04)_0%,transparent_70%)]" />
        </div>
      </div>

      {/* Top bar: theme toggle */}
      <div className="relative z-10 flex items-center justify-end px-4 pt-4">
        <ThemeToggle />
      </div>

      {/* Centered content area */}
      <div className="relative z-10 flex flex-1 items-center justify-center p-4 pb-8 md:p-8">
        <div className="w-full max-w-sm space-y-8">
          {/* Brand info above form */}
          <div className="text-center space-y-3">
            <div className="flex justify-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 border border-primary/10">
                <MessageSquare className="size-7 text-primary" />
              </div>
            </div>
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-foreground mb-2">
                {appName}
              </h1>
              <p className="text-sm text-muted-foreground leading-relaxed">
                {t("heroTagline")}
              </p>
            </div>
          </div>

          {/* Form card */}
          {children}
        </div>
      </div>
    </div>
  );
}
