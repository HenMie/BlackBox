import { getTranslations } from "next-intl/server";
import { MessageSquare } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const t = await getTranslations("auth");

  return (
    <div className="relative flex min-h-dvh w-full flex-col md:flex-row overflow-hidden">
      {/* Left: Hero section — visible on md+ */}
      <div className="hidden md:flex md:w-[45%] lg:w-1/2 relative items-center justify-center p-8 lg:p-12 overflow-hidden select-none">
        {/* Gradient background */}
        <div className="absolute inset-0 bg-gradient-to-br from-[oklch(0.20_0.04_250)] via-[oklch(0.22_0.06_260)] to-[oklch(0.35_0.12_45)]" />
        {/* Decorative glow orbs — radial-gradient for cross-browser compat */}
        <div className="pointer-events-none absolute inset-0">
          <div className="absolute top-[10%] right-[10%] h-[560px] w-[560px] rounded-full [background:radial-gradient(circle,oklch(0.35_0.15_250/0.3)_0%,transparent_70%)]" />
          <div className="absolute bottom-[15%] left-[5%] h-[440px] w-[440px] rounded-full [background:radial-gradient(circle,oklch(0.35_0.12_40/0.25)_0%,transparent_70%)]" />
        </div>
        {/* Content */}
        <div className="relative z-10 max-w-md">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/10 backdrop-blur-sm border border-white/[0.08] mb-8">
            <MessageSquare className="size-7 text-white" />
          </div>
          <h1 className="text-4xl lg:text-5xl font-bold leading-tight text-white mb-4 tracking-tight">
            BlackBox
          </h1>
          <p className="text-lg lg:text-xl text-white/80 leading-relaxed mb-3">
            {t("heroTagline")}
          </p>
          <p className="text-sm text-white/40 tracking-widest uppercase">
            {t("heroSubtitle")}
          </p>
        </div>
      </div>

      {/* Right: Form section */}
      <div className="relative flex flex-1 flex-col bg-background">
        {/* Top bar: mobile branding + theme toggle */}
        <div className="flex items-center justify-between px-4 pt-4 md:justify-end">
          {/* Mobile branding — hidden on md+ */}
          <div className="flex md:hidden items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/10">
              <MessageSquare className="size-4 text-primary" />
            </div>
            <span className="text-base font-bold text-foreground">BlackBox</span>
          </div>
          <ThemeToggle />
        </div>

        {/* Form content area */}
        <div className="relative flex flex-1 items-center justify-center p-4 pb-8 md:p-8 lg:p-12">
          {/* Ambient warm glow — dark mode */}
          <div className="pointer-events-none absolute inset-0 hidden dark:block">
            <div className="absolute top-1/4 left-1/2 [transform:translate(-50%,-50%)] h-[820px] w-[820px] rounded-full [background:radial-gradient(circle,oklch(0.22_0.04_45/0.5)_0%,transparent_70%)]" />
            <div className="absolute bottom-1/4 right-1/4 h-[580px] w-[680px] rounded-full [background:radial-gradient(circle,oklch(0.18_0.03_30/0.3)_0%,transparent_70%)]" />
          </div>
          {/* Subtle accent glow — light mode */}
          <div className="pointer-events-none absolute inset-0 dark:hidden">
            <div className="absolute -top-40 -left-40 h-[660px] w-[660px] rounded-full [background:radial-gradient(circle,oklch(0.52_0.22_250/0.04)_0%,transparent_70%)]" />
          </div>
          <div className="relative w-full max-w-sm">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
