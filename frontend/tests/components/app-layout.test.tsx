import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppLayout } from "@/components/app-layout";

const mockPathname = "/";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => mockPathname,
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  MotionConfig: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({
      children,
      whileHover: _whileHover,
      whileTap: _whileTap,
      ...props
    }: React.ComponentProps<"div"> & {
      whileHover?: unknown;
      whileTap?: unknown;
    }) => {
      void _whileHover;
      void _whileTap;
      return <div {...props}>{children}</div>;
    },
    button: ({
      children,
      whileHover: _whileHover,
      whileTap: _whileTap,
      ...props
    }: React.ComponentProps<"button"> & {
      whileHover?: unknown;
      whileTap?: unknown;
    }) => {
      void _whileHover;
      void _whileTap;
      return <button {...props}>{children}</button>;
    },
  },
}));

vi.mock("@/components/motion", () => ({
  pageVariants: {},
  MOTION_DURATION: { normal: 0.2 },
  MOTION_EASE: { out: [0.22, 1, 0.36, 1] },
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/hooks/use-pwa-install", () => ({
  usePwaInstall: () => ({
    canInstall: false,
    promptInstall: vi.fn(),
    dismiss: vi.fn(),
  }),
}));

vi.mock("@/lib/auth", () => ({
  getUserRole: () => "user",
}));

describe("AppLayout mobile header", () => {
  it("does not render duplicate title bars when mobile back header is active", () => {
    render(
      <AppLayout
        mobileShowBack
        mobileTitle="Alice"
        hideBottomNav
        mobileHeaderExtra={<div>extra-slot</div>}
      >
        <div>content</div>
      </AppLayout>,
    );

    expect(screen.getAllByText("Alice")).toHaveLength(1);
    expect(screen.getByLabelText("backToList")).toBeInTheDocument();
    expect(screen.getByText("extra-slot")).toBeInTheDocument();
  });

  it("renders the generic mobile title bar when back header is inactive", () => {
    render(
      <AppLayout hideBottomNav>
        <div>content</div>
      </AppLayout>,
    );

    expect(screen.getByText("chat")).toBeInTheDocument();
    expect(screen.queryByLabelText("backToList")).not.toBeInTheDocument();
  });

  it("uses a white chat shell on the messages route", () => {
    const { container } = render(
      <AppLayout hideBottomNav>
        <div>content</div>
      </AppLayout>,
    );

    const shell = container.querySelector(".paper-shell");
    const sidebar = container.querySelector("aside");
    const root = container.firstElementChild as HTMLElement | null;

    expect(root?.dataset.module).toBe("chat");
    expect(shell?.className).toContain("border-0");
    expect(shell?.className).toContain("bg-[oklch(1_0_0/0.96)]");
    expect(sidebar?.className).toContain("bg-[oklch(1_0_0/0.52)]");
  });
});
