import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  refresh: vi.fn(),
  createPromptScheme: vi.fn(),
  createTemplate: vi.fn(),
  schemeState: {
    schemes: [] as Array<{ id: string; name: string; is_default: boolean; bound_character_count: number }>,
    loading: false,
    error: null as string | null,
  },
}));

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string) => `${namespace}.${key}`,
}));

vi.mock("@/hooks/use-prompt-schemes", () => ({
  usePromptSchemes: () => ({
    schemes: mocks.schemeState.schemes,
    loading: mocks.schemeState.loading,
    error: mocks.schemeState.error,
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
    mocks.schemeState.schemes = [];
    mocks.schemeState.loading = false;
    mocks.schemeState.error = null;
  });

  it("names scheme load failures and exposes retry", async () => {
    const user = userEvent.setup();
    mocks.schemeState.error = "scheme index offline";

    render(
      <PromptSchemeSelector
        scope="chat"
        value={null}
        onChange={vi.fn()}
        label="Prompt scheme"
      />,
    );

    const alert = screen.getByRole("alert", { name: "character.schemeLoadFailed" });
    expect(alert).toHaveAccessibleDescription("scheme index offline");
    expect(alert).toHaveTextContent("scheme index offline");
    const retryButton = screen.getByRole("button", { name: "character.retryLoad" });
    expect(retryButton).toHaveAttribute("title", "character.retryLoad");

    await user.click(retryButton);

    expect(mocks.refresh).toHaveBeenCalledTimes(1);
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

    const creatingButton = await within(dialog).findByRole("button", {
      name: "character.creatingScheme",
    });
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(creatingButton).toHaveAttribute("title", "character.creatingScheme");
    expect(
      within(dialog).getByRole("textbox", { name: "character.schemeName" }),
    ).toBeDisabled();

    createRequest.reject(new Error("template service offline"));

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "character.createSchemeFailed" });
      expect(alert).toHaveAccessibleDescription("template service offline");
      expect(alert).toHaveTextContent("template service offline");
    });
    expect(mocks.createPromptScheme).not.toHaveBeenCalled();
  });

  it("offers cancel before submit and locks pending scheme creation", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const createTemplateRequest = createDeferred<{ id: string }>();
    const createSchemeRequest = createDeferred<{ id: string }>();
    mocks.createTemplate.mockReturnValueOnce(createTemplateRequest.promise);
    mocks.createPromptScheme.mockReturnValueOnce(createSchemeRequest.promise);

    render(
      <PromptSchemeSelector
        scope="chat"
        value={null}
        onChange={onChange}
        label="Prompt scheme"
      />,
    );

    await user.click(screen.getByRole("button", { name: "character.createScheme" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "common.cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "character.createScheme" }));
    const pendingDialog = screen.getByRole("dialog");
    await user.type(
      within(pendingDialog).getByRole("textbox", { name: "character.schemeName" }),
      "Focused Chat",
    );
    await user.click(within(pendingDialog).getByRole("button", { name: "character.createScheme" }));

    const creatingButton = await within(pendingDialog).findByRole("button", {
      name: "character.creatingScheme",
    });
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(within(pendingDialog).getByRole("button", { name: "common.cancel" })).toBeDisabled();
    expect(
      within(pendingDialog).queryByRole("button", { name: "common.close" }),
    ).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await act(async () => {
      createTemplateRequest.resolve({ id: "tpl-created" });
      await createTemplateRequest.promise;
    });
    await waitFor(() => {
      expect(mocks.createPromptScheme).toHaveBeenCalledWith({
        name: "Focused Chat",
        scope: "chat",
        template_id: "tpl-created",
      });
    });
    await act(async () => {
      createSchemeRequest.resolve({ id: "scheme-created" });
      await createSchemeRequest.promise;
    });
    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith("scheme-created");
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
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

    expect(
      await within(dialog).findByRole("button", { name: "character.creatingScheme" }),
    ).toHaveAttribute("title", "character.creatingScheme");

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
