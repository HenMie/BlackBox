import { render, screen, waitFor } from "@testing-library/react";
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
});
