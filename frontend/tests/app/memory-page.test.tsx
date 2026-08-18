import { render, screen, waitFor, within } from "@testing-library/react";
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

  it("keeps the operations page stable after retrying a failed operation", async () => {
    const user = userEvent.setup();
    mockApi.mockImplementation(async (path: string) => {
      if (path.endsWith("/overview")) {
        return {
          status: "ready",
          memory_enabled: true,
          counts: { memories: 0, documents: 1, mental_models: 1 },
        };
      }
      if (path.endsWith("/operations/operation-1")) {
        return { id: "operation-1", task_type: "retain", status: "failed" };
      }
      if (path.endsWith("/operations/operation-1/retry")) return null;
      if (path.endsWith("/operations")) {
        return { operations: [{ id: "operation-1", task_type: "retain", status: "failed" }] };
      }
      return { items: [] };
    });

    render(<MemoryPage />);
    await user.click(await screen.findByRole("tab", { name: "operations" }));
    await user.click(await screen.findByRole("button", { name: /retain.*failed/ }));
    await user.click(await screen.findByRole("button", { name: "retry" }));

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith(
        "/v1/memory/char-1/operations/operation-1/retry",
        { method: "POST" },
      );
    });
    expect(await screen.findByRole("tab", { name: "operations" })).toBeInTheDocument();
  });

  it("combines operation summary fields with the Hindsight detail response", async () => {
    const user = userEvent.setup();
    mockApi.mockImplementation(async (path: string) => {
      if (path.endsWith("/overview")) {
        return {
          status: "ready",
          memory_enabled: true,
          counts: { memories: 0, documents: 1, mental_models: 1 },
        };
      }
      if (path.endsWith("/operations/operation-1")) {
        return {
          operation_id: "operation-1",
          operation_type: "retain",
          status: "completed",
        };
      }
      if (path.endsWith("/operations")) {
        return {
          operations: [{
            id: "operation-1",
            task_type: "retain",
            document_id: "conversation:conversation-1",
            status: "completed",
          }],
        };
      }
      return { items: [] };
    });

    render(<MemoryPage />);
    await user.click(await screen.findByRole("tab", { name: "operations" }));
    await user.click(await screen.findByRole("button", { name: /retain.*completed/ }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("retain")).toBeInTheDocument();
    expect(within(dialog).getByText("conversation:conversation-1")).toBeInTheDocument();
  });
});
