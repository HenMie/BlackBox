import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import MemoryPage from "@/app/memory/page";

const mockApi = vi.fn();
const stableMocks = vi.hoisted(() => ({
  characters: [{ id: "char-1", name: "Alice" }],
  profiles: [{ id: "profile-1", username: "工作身份" }],
  translate: (key: string) => key,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams("character=char-1"),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => stableMocks.translate,
}));

vi.mock("@/hooks/use-auth-guard", () => ({ useAuthGuard: () => true }));
vi.mock("@/hooks/use-characters", () => ({
  useCharacters: () => ({ characters: stableMocks.characters }),
}));
vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: stableMocks.profiles }),
}));
vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, api: (...args: unknown[]) => mockApi(...args) };
});

describe("Hindsight memory page", () => {
  beforeEach(() => {
    mockApi.mockReset();
    mockApi.mockImplementation(async (path: string) => {
      if (path.endsWith("/overview")) {
        return {
          status: "ready",
          memory_enabled: true,
          counts: { memories: 1, documents: 1, mental_models: 1 },
        };
      }
      if (path.endsWith("/memories")) {
        return {
          items: [{ id: "memory-1", text: "喜欢雨天散步", tags: ["profile:profile-1"] }],
        };
      }
      if (path.endsWith("/operations")) {
        return { operations: [{ id: "operation-1", task_type: "retain", status: "completed" }] };
      }
      return { items: [] };
    });
  });

  it("loads role memory and switches to Hindsight operations", async () => {
    const user = userEvent.setup();
    render(<MemoryPage />);

    expect(await screen.findByText("喜欢雨天散步")).toBeInTheDocument();
    expect(screen.getByText("工作身份")).toBeInTheDocument();
    expect(mockApi).toHaveBeenCalledWith("/v1/memory/char-1/overview");
    expect(mockApi).toHaveBeenCalledWith("/v1/memory/char-1/memories");

    await user.click(screen.getByRole("button", { name: "喜欢雨天散步 工作身份" }));
    await user.click(await screen.findByRole("button", { name: "clearObservations" }));
    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith(
        "/v1/memory/char-1/memories/memory-1/observations",
        { method: "DELETE" },
      );
    });

    await user.click(screen.getByRole("tab", { name: "operations" }));

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/memory/char-1/operations");
    });
    expect(await screen.findByText("retain")).toBeInTheDocument();
  });
});
