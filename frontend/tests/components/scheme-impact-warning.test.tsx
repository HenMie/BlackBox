import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SchemeImpactWarning } from "@/components/scheme-impact-warning";

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string) => `${namespace}.${key}`,
}));

const fetchSchemeBoundCharactersMock = vi.hoisted(() => vi.fn());

vi.mock("@/hooks/use-prompt-schemes", () => ({
  fetchSchemeBoundCharacters: fetchSchemeBoundCharactersMock,
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("SchemeImpactWarning", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows a retryable failure instead of hiding unknown impact", async () => {
    const user = userEvent.setup();
    fetchSchemeBoundCharactersMock
      .mockRejectedValueOnce(new Error("scheme bindings offline"))
      .mockResolvedValueOnce([
        { id: "current", name: "Current", avatar_url: null },
        { id: "other", name: "Other Character", avatar_url: null },
      ]);

    render(<SchemeImpactWarning schemeId="scheme-1" currentCharacterId="current" />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("character.impactLoadFailed");
    expect(alert).toHaveTextContent("scheme bindings offline");
    expect(screen.queryByText("Other Character")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "character.retryLoad" }));

    await waitFor(() => {
      expect(screen.getByText("Other Character")).toBeInTheDocument();
    });
    expect(fetchSchemeBoundCharactersMock).toHaveBeenCalledTimes(2);
  });

  it("ignores stale retry completions after the scheme changes", async () => {
    const user = userEvent.setup();
    const staleRetry = createDeferred<Array<{ id: string; name: string; avatar_url: string | null }>>();
    fetchSchemeBoundCharactersMock
      .mockRejectedValueOnce(new Error("scheme bindings offline"))
      .mockReturnValueOnce(staleRetry.promise)
      .mockResolvedValueOnce([
        { id: "current", name: "Current", avatar_url: null },
        { id: "new-other", name: "New Scheme Character", avatar_url: null },
      ]);

    const { rerender } = render(
      <SchemeImpactWarning schemeId="scheme-1" currentCharacterId="current" />,
    );

    await screen.findByRole("alert");
    await user.click(screen.getByRole("button", { name: "character.retryLoad" }));

    rerender(<SchemeImpactWarning schemeId="scheme-2" currentCharacterId="current" />);

    expect(await screen.findByText("New Scheme Character")).toBeInTheDocument();

    await act(async () => {
      staleRetry.resolve([
        { id: "current", name: "Current", avatar_url: null },
        { id: "old-other", name: "Old Scheme Character", avatar_url: null },
      ]);
      await staleRetry.promise;
    });

    expect(screen.getByText("New Scheme Character")).toBeInTheDocument();
    expect(screen.queryByText("Old Scheme Character")).not.toBeInTheDocument();
  });
});
