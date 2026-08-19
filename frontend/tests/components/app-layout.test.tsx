import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppLayout } from "@/components/app-layout";

const mocks = vi.hoisted(() => ({
  pathname: "/",
  compactViewport: false,
  compactDesktopViewport: false,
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
    aside: ({
      children,
      animate,
      initial: _initial,
      transition: _transition,
      ...props
    }: React.ComponentProps<"aside"> & {
      animate?: { width?: number };
      initial?: unknown;
      transition?: unknown;
    }) => {
      void _initial;
      void _transition;
      return <aside {...props} style={{ ...props.style, width: animate?.width }}>{children}</aside>;
    },
    div: ({
      children,
      whileHover: _whileHover,
      whileTap: _whileTap,
      animate: _animate,
      initial: _initial,
      exit: _exit,
      transition: _transition,
      ...props
    }: React.ComponentProps<"div"> & {
      whileHover?: unknown;
      whileTap?: unknown;
      animate?: unknown;
      initial?: unknown;
      exit?: unknown;
      transition?: unknown;
    }) => {
      void _whileHover;
      void _whileTap;
      void _animate;
      void _initial;
      void _exit;
      void _transition;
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

vi.mock("@/hooks/use-media-query", () => ({
  MEDIUM_VIEWPORT_QUERY: "medium",
  COMPACT_DESKTOP_VIEWPORT_QUERY: "compact-desktop",
  useMediaQuery: (query: string) => {
    if (query === "medium") return mocks.compactViewport;
    if (query === "compact-desktop") return mocks.compactDesktopViewport;
    return false;
  },
}));

describe("AppLayout shell", () => {
  beforeEach(() => {
    mocks.pathname = "/";
    mocks.compactViewport = false;
    mocks.compactDesktopViewport = false;
    window.localStorage.clear();
  });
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

    expect(screen.getAllByRole("navigation", { name: "mainNavigation" })).toHaveLength(2);
    for (const label of ["chat", "friends", "discovery", "settings"]) {
      for (const button of screen.getAllByRole("button", { name: label })) {
        expect(button).toHaveAttribute("title", label);
        expect(button).toHaveAttribute("type", "button");
      }
    }
  });

  it("maps the friends route to the friends navigation item without expanding by default", () => {
    mocks.pathname = "/friends";
    render(
      <AppLayout leftPanel={<div>friend list</div>}>
        <div>friend detail</div>
      </AppLayout>,
    );

    for (const button of screen.getAllByRole("button", { name: "friends" })) {
      expect(button).toHaveAttribute("aria-current", "page");
    }
    for (const button of screen.getAllByRole("button", { name: "discovery" })) {
      expect(button).not.toHaveAttribute("aria-current");
    }
    expect(screen.getByRole("button", { name: "expandNavigation" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("defaults every desktop route to a collapsed rail without a saved preference", () => {
    for (const pathname of ["/", "/friends", "/social", "/settings"]) {
      mocks.pathname = pathname;
      const view = render(
        <AppLayout
          leftPanel={pathname === "/friends" ? <div>friend list</div> : undefined}
          leftPanelVariant={pathname === "/friends" ? "friends" : undefined}
        >
          <div>content</div>
        </AppLayout>,
      );

      expect(view.container.querySelector("aside")).toHaveAttribute(
        "data-desktop-rail-expanded",
        "false",
      );
      expect(screen.getByRole("button", { name: "expandNavigation" })).toHaveAttribute(
        "aria-expanded",
        "false",
      );
      view.unmount();
    }
  });

  it("persists the explicit desktop rail preference across routes", async () => {
    const user = await import("@testing-library/user-event").then(({ default: userEvent }) => userEvent.setup());
    window.localStorage.setItem("blackbox:desktop-rail-expanded", "true");
    mocks.pathname = "/friends";
    const view = render(
      <AppLayout leftPanel={<div>friend list</div>} leftPanelVariant="friends">
        <div>friend detail</div>
      </AppLayout>,
    );

    const collapseButton = screen.getByRole("button", { name: "collapseNavigation" });
    await user.click(collapseButton);
    expect(window.localStorage.getItem("blackbox:desktop-rail-expanded")).toBe("false");
    expect(screen.getByRole("button", { name: "expandNavigation" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );

    view.unmount();
    mocks.pathname = "/";
    render(<AppLayout><div>messages</div></AppLayout>);
    expect(screen.getByRole("button", { name: "expandNavigation" })).toBeInTheDocument();
  });

  it.each([
    ["/", "conversation"],
    ["/friends", "friends"],
    ["/social", "discovery"],
    ["/settings", "settings"],
  ] as const)("uses the shared 320px middle column on %s", (pathname, variant) => {
    mocks.pathname = pathname;
    const { container } = render(
      <AppLayout
        leftPanelVariant={variant}
        leftPanel={<div className="app-middle-panel">middle panel</div>}
      >
        <div>detail</div>
      </AppLayout>,
    );

    const panel = container.querySelector("#desktop-left-panel");
    expect(panel).toHaveAttribute("data-left-panel-variant", variant);
    expect(panel).toHaveClass("app-middle-panel-shell", "shadow-none");
    expect(panel).toHaveStyle({ width: "320px", boxShadow: "none" });
    expect(container.querySelector("aside")).toHaveStyle({
      width: "410px",
      boxShadow: "none",
    });
    expect(container.querySelector(".app-navigation-rail")).toBeInTheDocument();
  });

  it("temporarily collapses the rail on compact desktop without overwriting preference", () => {
    window.localStorage.setItem("blackbox:desktop-rail-expanded", "true");
    mocks.pathname = "/friends";
    mocks.compactDesktopViewport = true;
    const { container } = render(
      <AppLayout leftPanel={<div>friend list</div>} leftPanelVariant="friends">
        <div>friend detail</div>
      </AppLayout>,
    );

    expect(container.querySelector("aside")).toHaveAttribute("data-desktop-rail-expanded", "false");
    expect(window.localStorage.getItem("blackbox:desktop-rail-expanded")).toBe("true");
  });

  it("uses the flat messaging shell on the messages route", () => {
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
    expect(shell?.className).toContain("chat-main-surface");
    expect(sidebar?.className).toContain("chat-sidebar-surface");
    expect(container.querySelector("button.chat-nav-item-active")).toHaveClass("rounded-full");
  });

  it("keeps the circular brand mark inside the collapsed navigation rail", () => {
    const { container } = render(
      <AppLayout hideBottomNav>
        <div>content</div>
      </AppLayout>,
    );

    const brandMark = container.querySelector('[aria-label="BlackBox"] > span');
    expect(brandMark).toHaveClass("h-11", "w-11", "rounded-full", "shrink-0");
  });

  it.each(["/friends", "/social", "/settings"])(
    "keeps the main content shell borderless on %s",
    (pathname) => {
      mocks.pathname = pathname;
      const { container } = render(
        <AppLayout hideBottomNav>
          <div>content</div>
        </AppLayout>,
      );

      expect(container.querySelector(".paper-shell")).not.toHaveClass("paper-panel");
    },
  );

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
