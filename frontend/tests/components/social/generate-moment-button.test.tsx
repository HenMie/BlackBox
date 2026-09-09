import React from "react";
import { describe, expect, it, beforeEach, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GenerateMomentButton } from "@/components/social/generate-moment-button";
import { ApiError } from "@/lib/api";

const apiMock = vi.hoisted(() => vi.fn());
const toastSuccessMock = vi.hoisted(() => vi.fn());
const toastErrorMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api", async (importActual) => {
  const actual = await importActual<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

vi.mock("sonner", () => ({
  toast: {
    success: toastSuccessMock,
    error: toastErrorMock,
  },
}));

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    button: ({
      children,
      initial: _initial,
      animate: _animate,
      exit: _exit,
      transition: _transition,
      whileHover: _whileHover,
      whileTap: _whileTap,
      ...props
    }: React.ComponentProps<"button"> & {
      initial?: unknown;
      animate?: unknown;
      exit?: unknown;
      transition?: unknown;
      whileHover?: unknown;
      whileTap?: unknown;
    }) => {
      void _initial;
      void _animate;
      void _exit;
      void _transition;
      void _whileHover;
      void _whileTap;
      return <button {...props}>{children}</button>;
    },
  },
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("GenerateMomentButton", () => {
  const characters = [
    { id: "character-1", name: "Alice", avatar_url: null },
    { id: "character-2", name: "Bob", avatar_url: null },
  ] as const;

  beforeEach(() => {
    apiMock.mockReset();
    toastSuccessMock.mockReset();
    toastErrorMock.mockReset();
  });

  it("stays hidden when there are no characters", () => {
    render(
      <GenerateMomentButton
        characterId={null}
        characters={[]}
        onGenerated={vi.fn()}
      />,
    );

    expect(screen.queryByRole("button", { name: "generateMoment" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "chooseCharacterToGenerate" }),
    ).not.toBeInTheDocument();
  });

  it("chooses a character before generating from the mixed feed", async () => {
    const user = userEvent.setup();
    const onGenerated = vi.fn();
    apiMock.mockResolvedValueOnce({ id: "task", status: "completed", result_id: "moment" });

    render(
      <GenerateMomentButton
        characterId={null}
        characters={characters}
        onGenerated={onGenerated}
      />,
    );

    await user.click(screen.getByRole("button", { name: "chooseCharacterToGenerate" }));
    await user.click(screen.getByRole("menuitem", { name: "Alice" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/moments/generate", {
        method: "POST",
        headers: { "Idempotency-Key": expect.any(String) },
        body: JSON.stringify({ character_id: "character-1" }),
      });
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("generateSuccess");
    expect(onGenerated).toHaveBeenCalledWith("character-1");
  });

  it("generates a moment for the selected character", async () => {
    const user = userEvent.setup();
    const onGenerated = vi.fn();
    apiMock.mockResolvedValueOnce({ id: "task", status: "completed", result_id: "moment" });

    render(
      <GenerateMomentButton
        characterId="character-1"
        characters={characters}
        onGenerated={onGenerated}
      />,
    );

    await user.click(screen.getByRole("button", { name: "generateMoment" }));

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith("/v1/moments/generate", {
        method: "POST",
        headers: { "Idempotency-Key": expect.any(String) },
        body: JSON.stringify({ character_id: "character-1" }),
      });
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("generateSuccess");
    expect(onGenerated).toHaveBeenCalledWith("character-1");
  });

  it("blocks duplicate generation while the request is running", async () => {
    const user = userEvent.setup();
    const pendingGenerate = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(pendingGenerate.promise);

    render(
      <GenerateMomentButton
        characterId="character-1"
        characters={characters}
        onGenerated={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "generateMoment" }));

    const generatingButton = screen.getByRole("button", { name: "generating" });
    expect(generatingButton).toBeDisabled();
    expect(generatingButton).toHaveAttribute("aria-busy", "true");
    expect(generatingButton).toHaveAttribute("title", "generating");

    await user.click(generatingButton);
    expect(apiMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      pendingGenerate.resolve({ id: "task", status: "completed", result_id: "moment" });
      await pendingGenerate.promise;
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "generateMoment" })).not.toBeDisabled();
    });
  });

  it("clears pending state on character change and ignores the previous completion", async () => {
    const user = userEvent.setup();
    const onGenerated = vi.fn();
    const pendingGenerate = createDeferred<unknown>();
    apiMock.mockReturnValueOnce(pendingGenerate.promise);

    const { rerender } = render(
      <GenerateMomentButton
        characterId="character-1"
        characters={characters}
        onGenerated={onGenerated}
      />,
    );

    await user.click(screen.getByRole("button", { name: "generateMoment" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "generating" })).toBeDisabled();
    });

    rerender(
      <GenerateMomentButton
        characterId="character-2"
        characters={characters}
        onGenerated={onGenerated}
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "generateMoment" })).not.toBeDisabled();
    });

    await act(async () => {
      pendingGenerate.resolve({ id: "task", status: "completed", result_id: "moment" });
      await pendingGenerate.promise;
    });

    expect(toastSuccessMock).not.toHaveBeenCalled();
    expect(toastErrorMock).not.toHaveBeenCalled();
    expect(onGenerated).not.toHaveBeenCalled();
  });

  it("surfaces the concrete API failure message", async () => {
    const user = userEvent.setup();
    const onGenerated = vi.fn();
    apiMock.mockRejectedValueOnce(new ApiError(422, "No available memories"));

    render(
      <GenerateMomentButton
        characterId="character-1"
        characters={characters}
        onGenerated={onGenerated}
      />,
    );

    await user.click(screen.getByRole("button", { name: "generateMoment" }));

    await waitFor(() => {
      expect(toastErrorMock).toHaveBeenCalledWith("No available memories");
    });
    expect(onGenerated).not.toHaveBeenCalled();
  });
});
