import { getTranslations } from "next-intl/server";
import { Shield } from "lucide-react";
import { LocaleSwitcher } from "@/components/locale-switcher";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const t = await getTranslations("auth");

  return (
    <div className="relative flex min-h-dvh w-full flex-col overflow-hidden px-4 py-4 md:px-8 md:py-6">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute left-[10%] top-[8%] h-[360px] w-[360px] rounded-full bg-[radial-gradient(circle,oklch(0.84_0.07_76/0.26),transparent_68%)] dark:bg-[radial-gradient(circle,oklch(0.32_0.04_55/0.14),transparent_68%)] blur-3xl" />
        <div className="absolute bottom-[8%] right-[8%] h-[320px] w-[320px] rounded-full bg-[radial-gradient(circle,oklch(0.9_0.02_55/0.26),transparent_70%)] dark:bg-[radial-gradient(circle,oklch(0.28_0.02_55/0.14),transparent_70%)] blur-3xl" />
      </div>

      <div className="relative z-10 flex items-center justify-end gap-2">
        <LocaleSwitcher className="h-9 w-[112px]" />
        <ThemeToggle />
      </div>

      <div className="relative z-10 flex flex-1 items-center justify-center py-6 md:py-10">
        <div className="paper-panel paper-shell grid w-full max-w-5xl overflow-hidden rounded-[1.5rem] bg-paper md:grid-cols-[minmax(0,1fr)_minmax(360px,0.9fr)]">
          <section className="relative flex flex-col justify-center gap-6 bg-paper px-6 py-7 md:px-10 md:py-10">
            <div className="max-w-xl space-y-5">
              <div className="flex items-center gap-4">
                <div className="flex h-14 w-14 items-center justify-center rounded-[1.2rem] bg-primary/10 text-primary">
                  <Shield className="size-7" />
                </div>
                <div>
                  <p className="text-sm font-medium text-foreground/82">
                    {t("adminConsoleTitle")}
                  </p>
                  <h1 className="mt-2 text-3xl font-semibold tracking-tight text-foreground md:text-4xl">
                    {t("adminConsoleHeading")}
                  </h1>
                </div>
              </div>
              <p className="max-w-xl text-sm leading-7 text-muted-foreground md:text-[15px]">
                {t("authPanelHint")}
              </p>
            </div>
          </section>

          <section className="flex items-center border-t border-paper-border bg-paper-muted/45 px-6 py-7 md:border-l md:border-t-0 md:px-10 md:py-10">
            <div className="mx-auto w-full max-w-md">
              {children}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
