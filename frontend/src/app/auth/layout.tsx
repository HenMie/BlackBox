export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative flex min-h-dvh items-center justify-center bg-background p-4 overflow-hidden">
      {/* Ambient warm glow */}
      <div className="pointer-events-none absolute inset-0 hidden dark:block">
        <div className="absolute top-1/4 left-1/2 [transform:translate(-50%,-50%)] h-[500px] w-[500px] rounded-full bg-[oklch(0.22_0.04_45)] blur-[160px] opacity-50" />
        <div className="absolute bottom-1/4 right-1/4 h-[300px] w-[400px] rounded-full bg-[oklch(0.18_0.03_30)] blur-[140px] opacity-30" />
      </div>
      <div className="relative w-full max-w-sm">
        {children}
      </div>
    </div>
  );
}
