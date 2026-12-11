import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono, Plus_Jakarta_Sans } from "next/font/google";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages } from "next-intl/server";
import { ThemeProvider } from "@/components/theme-provider";
import { ErrorBoundary } from "@/components/error-boundary";
import { MotionProvider } from "@/components/motion";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { Toaster } from "sonner";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const plusJakartaSans = Plus_Jakarta_Sans({
  variable: "--font-plus-jakarta-sans",
  subsets: ["latin"],
});

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getLocale();
  const isZh = locale === "zh-CN";
  const appName = isZh ? "黑匣子管理后台" : "BlackBox Admin Console";

  return {
    title: appName,
    description: isZh
      ? "黑匣子管理员后台，用于管理用户、服务商与模型及系统运行日志。普通用户请使用黑匣子 App。"
      : "BlackBox Admin Console for managing users, model providers, and operational logs. Regular users use the BlackBox app.",
  };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#FAF7F2" },
    { media: "(prefers-color-scheme: dark)", color: "#1C1A17" },
  ],
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html lang={locale} suppressHydrationWarning>
      <body
        className={`${geistSans.variable} ${geistMono.variable} ${plusJakartaSans.variable} antialiased selection:bg-primary/20 selection:text-foreground`}
      >
        <NextIntlClientProvider messages={messages}>
          <SessionResetBoundary>
            <MotionProvider>
              <ThemeProvider>
                <ErrorBoundary>
                  <div className="relative min-h-dvh">
                    <div className="theme-root-ambient-surface pointer-events-none absolute inset-0" />
                    <div className="relative z-10">{children}</div>
                  </div>
                </ErrorBoundary>
                <Toaster
                  richColors
                  position="top-center"
                  toastOptions={{
                    classNames: {
                      toast:
                        "ui-paper-card theme-toast-surface text-foreground",
                      description: "text-muted-foreground",
                      actionButton: "ui-paper-button text-primary-foreground",
                      cancelButton: "ui-paper-button-outline",
                    },
                  }}
                />
              </ThemeProvider>
            </MotionProvider>
          </SessionResetBoundary>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
