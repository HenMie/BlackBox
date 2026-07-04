import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  refresh: vi.fn(),
  createPromptScheme: vi.fn(),
  createTemplate: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string) => `${namespace}.${key}`,
}));

vi.mock("@/hooks/use-prompt-schemes", () => ({
  usePromptSchemes: () => ({
    schemes: [],
    loading: false,
    error: null,
    refresh: mocks.refresh,
  }),
  createPromptScheme: (...args: unknown[]) => mocks.createPromptScheme(...args),
}));

vi.mock("@/hooks/use-prompts", () => ({
  createTemplate: (...args: unknown[]) => mocks.createTemplate(...args),
}));

import { PromptSchemeSelector } from "@/components/prompt-scheme-selector";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("PromptSchemeSelector", () => {
  beforeEach(() => {
    mocks.refresh.mockReset().mockResolvedValue(undefined);
    mocks.createPromptScheme.mockReset().mockResolvedValue({ id: "scheme-new" });
    mocks.createTemplate.mockReset().mockResolvedValue({ id: "tpl-new" });
  });

  it("names the create pending state", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<unknown>();
    mocks.createTemplate.mockReturnValueOnce(createRequest.promise);

    render(
      <PromptSchemeSelector
        scope="chat"
        value={null}
        onChange={vi.fn()}
        label="Prompt scheme"
      />,
    );

    expect(screen.getByRole("combobox", { name: "Prompt scheme" })).toBeInTheDocument();
    const createSchemeButton = screen.getByRole("button", { name: "character.createScheme" });
    expect(createSchemeButton).toHaveAttribute("title", "character.createScheme");
    await user.click(createSchemeButton);
    const dialog = screen.getByRole("dialog");
    await user.type(
      within(dialog).getByRole("textbox", { name: "character.schemeName" }),
      "Focused Chat",
    );
    await user.click(within(dialog).getByRole("button", { name: "character.createScheme" }));

    const creatingButton = await within(dialog).findByRole("button", { name: "common.creating" });
    expect(creatingButton).toHaveAttribute("aria-busy", "true");

    createRequest.reject(new Error("template service offline"));

    await waitFor(() => {
      expect(within(dialog).getByRole("alert")).toHaveTextContent("template service offline");
    });
    expect(mocks.createPromptScheme).not.toHaveBeenCalled();
  });

  it("ignores stale create completions after the selector scope changes", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const createRequest = createDeferred<{ id: string }>();
    mocks.createTemplate.mockReturnValueOnce(createRequest.promise);

    const { rerender } = render(
      <PromptSchemeSelector
        scope="chat"
        value={null}
        onChange={onChange}
        label="Prompt scheme"
      />,
    );

    await user.click(screen.getByRole("button", { name: "character.createScheme" }));
    const dialog = screen.getByRole("dialog");
    await user.type(
      within(dialog).getByRole("textbox", { name: "character.schemeName" }),
      "Focused Chat",
    );
    await user.click(within(dialog).getByRole("button", { name: "character.createScheme" }));

    expect(await within(dialog).findByRole("button", { name: "common.creating" })).toBeInTheDocument();

    rerender(
      <PromptSchemeSelector
        scope="diary"
        value={null}
        onChange={onChange}
        label="Prompt scheme"
      />,
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await act(async () => {
      createRequest.resolve({ id: "tpl-stale" });
      await createRequest.promise;
    });

    expect(mocks.createPromptScheme).not.toHaveBeenCalled();
    expect(mocks.refresh).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
