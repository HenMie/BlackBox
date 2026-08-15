import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppLayout } from "@/components/app-layout";

const mocks = vi.hoisted(() => ({
  pathname: "/",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => mocks.pathname,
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
  it("mounts a stateful left panel only once", () => {
    render(
      <AppLayout leftPanel={<div data-testid="left-panel-probe">contacts</div>}>
        <div>content</div>
      </AppLayout>,
    );

    expect(screen.getAllByTestId("left-panel-probe")).toHaveLength(1);
  });

  it("does not render duplicate title bars when mobile back header is active", () => {
    mocks.pathname = "/";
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
    expect(screen.getByLabelText("backToList")).toHaveAttribute("type", "button");
    expect(screen.getByText("extra-slot")).toBeInTheDocument();
  });

  it("renders the generic mobile title bar when back header is inactive", () => {
    mocks.pathname = "/";
    render(
      <AppLayout hideBottomNav>
        <div>content</div>
      </AppLayout>,
    );

    expect(screen.getByText("chat")).toBeInTheDocument();
    expect(screen.queryByLabelText("backToList")).not.toBeInTheDocument();
  });

  it("labels the mobile bottom navigation through translations", () => {
    mocks.pathname = "/";
    render(
      <AppLayout>
        <div>content</div>
      </AppLayout>,
    );

    expect(screen.getByRole("navigation", { name: "mainNavigation" })).toBeInTheDocument();
    for (const label of ["chat", "social", "settings"]) {
      for (const button of screen.getAllByRole("button", { name: label })) {
        expect(button).toHaveAttribute("title", label);
        expect(button).toHaveAttribute("type", "button");
      }
    }
  });

  it("uses a white chat shell on the messages route", () => {
    mocks.pathname = "/";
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
    expect(container.querySelector("button.rounded-2xl")?.className).toContain("bg-background/52");
  });

  it("uses theme-aware shell chrome on the settings route without recoloring the main reading shell", () => {
    mocks.pathname = "/settings?panel=appearance";
    const { container } = render(
      <AppLayout hideBottomNav>
        <div>content</div>
      </AppLayout>,
    );

    const shell = container.querySelector(".paper-shell");
    const sidebar = container.querySelector("aside");
    const main = container.querySelector("main");
    const root = container.firstElementChild as HTMLElement | null;

    expect(root?.dataset.module).toBe("settings");
    expect(main?.dataset.module).toBe("settings");
    expect(shell?.className).toContain("theme-app-shell-chat-surface");
    expect(shell?.className).toContain("bg-background/96");
    expect(sidebar?.className).toContain("theme-app-shell-rail-surface");
    expect(sidebar?.className).not.toContain("bg-[oklch(1_0_0/0.52)]");
  });
});
