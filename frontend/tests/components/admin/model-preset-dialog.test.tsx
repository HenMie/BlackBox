import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModelPresetDialog } from "@/components/settings/model-preset-dialog";

const mocks = vi.hoisted(() => ({
  create: vi.fn(),
  decrypt: vi.fn(),
  update: vi.fn(),
}));

vi.mock("@/hooks/use-admin-model-presets", () => ({
  createAdminModelPreset: (...args: unknown[]) => mocks.create(...args),
  decryptAdminPresetKey: (...args: unknown[]) => mocks.decrypt(...args),
  updateAdminModelPreset: (...args: unknown[]) => mocks.update(...args),
}));

const preset = {
  id: "preset-1",
  name: "Primary",
  provider: "openai",
  base_url: "https://api.openai.com/v1",
  key_hint: "sk-...1234",
  model_name: "gpt-5.6-terra",
  preset_type: "text",
  input_price_per_million: 1.25,
  cache_write_input_price_per_million: 0.15,
  cache_read_input_price_per_million: 0.05,
  output_price_per_million: 4.5,
  max_output_tokens: 8192,
  capabilities: {
    temperature: true,
    top_p: true,
    reasoning: false,
    thinking: false,
  },
  is_valid: true,
  created_at: "2026-02-01T00:00:00Z",
  updated_at: "2026-02-01T00:00:00Z",
} as const;

const backupPreset = {
  ...preset,
  id: "preset-2",
  name: "Secondary",
  key_hint: "sk-...5678",
  model_name: "gpt-5.3",
} as const;

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("ModelPresetDialog", () => {
  beforeEach(() => {
    mocks.create.mockReset();
    mocks.decrypt.mockReset();
    mocks.update.mockReset().mockResolvedValue(undefined);
  });

  it("backfills and submits four pricing fields for an existing preset", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();

    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={onSaved}
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("spinbutton", { name: "inputPrice" })).toHaveValue(1.25);
      expect(
        screen.getByRole("spinbutton", { name: "cacheWriteInputPrice" }),
      ).toHaveValue(0.15);
      expect(
        screen.getByRole("spinbutton", { name: "cacheReadInputPrice" }),
      ).toHaveValue(0.05);
      expect(screen.getByRole("spinbutton", { name: "outputPrice" })).toHaveValue(4.5);
    });

    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(mocks.update).toHaveBeenCalledWith("preset-1", {
        name: "Primary",
        provider: "openai",
        model_name: "gpt-5.6-terra",
        preset_type: "text",
        input_price_per_million: 1.25,
        cache_write_input_price_per_million: 0.15,
        cache_read_input_price_per_million: 0.05,
        output_price_per_million: 4.5,
        max_output_tokens: 8192,
        capabilities: {
          temperature: true,
          top_p: true,
          reasoning: false,
          thinking: false,
          reasoning_efforts: [],
        },
        base_url: "https://api.openai.com/v1",
      });
    });
    expect(onSaved).toHaveBeenCalledTimes(1);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("shows the concrete update failure without closing the dialog", async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();
    mocks.update.mockRejectedValue(new Error("duplicate preset name"));

    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={onSaved}
      />,
    );

    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "updateFailed" })).toHaveAccessibleDescription(
        "duplicate preset name",
      );
    });
    expect(onSaved).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });

  it("keeps the dialog open and disables close affordances while saving", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    const onOpenChange = vi.fn();
    mocks.update.mockReturnValueOnce(updateRequest.promise);

    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = await screen.findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });

  it("shows the concrete decrypt failure", async () => {
    const user = userEvent.setup();
    mocks.decrypt.mockRejectedValue(new Error("key vault unavailable"));

    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={vi.fn()}
        preset={preset}
        onSaved={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "decryptKey" }));

    await waitFor(() => {
      expect(mocks.decrypt).toHaveBeenCalledWith("preset-1");
      expect(screen.getByRole("alert", { name: "decryptFailed" })).toHaveAccessibleDescription(
        "key vault unavailable",
      );
    });
  });

  it("keeps the dialog open and disables close affordances while decrypting", async () => {
    const user = userEvent.setup();
    const decryptRequest = createDeferred<{ id: string; api_key: string }>();
    const onOpenChange = vi.fn();
    mocks.decrypt.mockReturnValueOnce(decryptRequest.promise);

    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "decryptKey" }));

    expect(screen.getByRole("button", { name: "decryptKey" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "close" })).not.toBeInTheDocument();

    await user.keyboard("{Escape}");

    expect(onOpenChange).not.toHaveBeenCalledWith(false);

    await act(async () => {
      decryptRequest.resolve({ id: "preset-1", api_key: "sk-visible-after-decrypt" });
      await decryptRequest.promise;
      await Promise.resolve();
    });
  });

  it("ignores a delayed decrypt result after switching presets", async () => {
    const user = userEvent.setup();
    const decryptRequest = createDeferred<{ id: string; api_key: string }>();
    mocks.decrypt.mockReturnValueOnce(decryptRequest.promise);
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();

    const { rerender } = render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={onSaved}
      />,
    );

    await user.click(screen.getByRole("button", { name: "decryptKey" }));
    expect(screen.getByRole("button", { name: "decryptKey" })).toHaveAttribute(
      "aria-busy",
      "true",
    );

    rerender(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={backupPreset}
        onSaved={onSaved}
      />,
    );

    await act(async () => {
      decryptRequest.resolve({ id: "preset-1", api_key: "sk-old-secret" });
      await decryptRequest.promise;
      await Promise.resolve();
    });

    expect(screen.getByRole("textbox", { name: "name" })).toHaveValue("Secondary");
    expect(screen.getByLabelText("apiKey")).toHaveValue("");
    expect(screen.queryByDisplayValue("sk-old-secret")).not.toBeInTheDocument();
  });

  it("ignores a delayed save failure after switching presets", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    mocks.update.mockReturnValueOnce(updateRequest.promise);
    const onOpenChange = vi.fn();
    const onSaved = vi.fn();

    const { rerender } = render(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={preset}
        onSaved={onSaved}
      />,
    );

    await user.click(screen.getByRole("button", { name: "save" }));
    expect(await screen.findByRole("button", { name: "saving" })).toBeDisabled();

    rerender(
      <ModelPresetDialog
        open={true}
        onOpenChange={onOpenChange}
        preset={backupPreset}
        onSaved={onSaved}
      />,
    );

    await act(async () => {
      updateRequest.reject(new Error("stale update failed"));
      try {
        await updateRequest.promise;
      } catch {
        // The component handles the rejection; the test only flushes it.
      }
      await Promise.resolve();
    });

    expect(screen.getByRole("textbox", { name: "name" })).toHaveValue("Secondary");
    expect(screen.queryByText("stale update failed")).not.toBeInTheDocument();
    expect(onSaved).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });

  it("names provider model and type selectors", () => {
    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={vi.fn()}
        preset={preset}
        onSaved={vi.fn()}
      />,
    );

    expect(screen.getByRole("combobox", { name: "provider" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "modelName" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "type" })).toBeInTheDocument();
  });

  it("names text password pricing and help controls", () => {
    render(
      <ModelPresetDialog
        open={true}
        onOpenChange={vi.fn()}
        preset={preset}
        onSaved={vi.fn()}
      />,
    );

    expect(screen.getByRole("textbox", { name: "name" })).toHaveValue("Primary");
    expect(screen.getByRole("textbox", { name: "baseUrl" })).toHaveValue(
      "https://api.openai.com/v1",
    );
    expect(screen.getByLabelText("apiKey")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "modelName" })).toHaveValue(
      "gpt-5.6-terra",
    );
    expect(screen.getByRole("spinbutton", { name: "inputPrice" })).toHaveValue(1.25);
    expect(
      screen.getByRole("spinbutton", { name: "cacheWriteInputPrice" }),
    ).toHaveValue(0.15);
    expect(
      screen.getByRole("spinbutton", { name: "cacheReadInputPrice" }),
    ).toHaveValue(0.05);
    expect(screen.getByRole("spinbutton", { name: "outputPrice" })).toHaveValue(4.5);

    const cacheWriteHelpButton = screen.getByRole("button", {
      name: "cacheWriteInputPriceHelp",
    });
    const cacheReadHelpButton = screen.getByRole("button", {
      name: "cacheReadInputPriceHelp",
    });
    expect(cacheWriteHelpButton).toHaveAttribute("title", "cacheWriteInputPriceHelp");
    expect(cacheReadHelpButton).toHaveAttribute("title", "cacheReadInputPriceHelp");
  });
});
