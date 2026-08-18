import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import AdminModelPresetsPage from "@/app/admin/model-presets/page";

const mocks = vi.hoisted(() => ({
  deletePreset: vi.fn(),
  error: "",
  loading: false,
  presets: [] as Array<Record<string, unknown>>,
  refresh: vi.fn(),
  toastError: vi.fn(),
  toastSuccess: vi.fn(),
  validatePreset: vi.fn(),
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => mocks.toastError(...args),
    success: (...args: unknown[]) => mocks.toastSuccess(...args),
  },
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) => {
    if (values && "name" in values) {
      return `${key}.${String(values.name)}`;
    }
    return key;
  },
}));

vi.mock("@/hooks/use-admin-model-presets", () => ({
  useAdminModelPresets: () => ({
    presets: mocks.presets,
    loading: mocks.loading,
    error: mocks.error,
    refresh: mocks.refresh,
  }),
  deleteAdminModelPreset: (...args: unknown[]) => mocks.deletePreset(...args),
  validateAdminPreset: (...args: unknown[]) => mocks.validatePreset(...args),
}));

vi.mock("@/components/admin/model-task-defaults-section", () => ({
  ModelTaskDefaultsSection: () => <div data-testid="task-defaults" />,
}));

vi.mock("@/components/admin/hindsight-environment-section", () => ({
  HindsightEnvironmentSection: () => <div data-testid="hindsight-environment" />,
}));

vi.mock("@/components/settings/model-preset-dialog", () => ({
  ModelPresetDialog: () => null,
}));

vi.mock("@/components/model-preset-pricing-summary", () => ({
  ModelPresetPricingSummary: () => null,
}));

describe("AdminModelPresetsPage", () => {
  beforeEach(() => {
    mocks.error = "";
    mocks.loading = false;
    mocks.presets = [
      {
        id: "preset-1",
        name: "Primary",
        provider: "openai",
        base_url: "https://api.openai.com/v1",
        key_hint: "sk-...1234",
        model_name: "gpt-4o-mini",
        preset_type: "text",
        input_price_per_million: 1.25,
        cache_write_input_price_per_million: 0.15,
        cache_read_input_price_per_million: 0.05,
        output_price_per_million: 4.5,
        is_valid: true,
        created_at: "2026-02-01T00:00:00Z",
        updated_at: "2026-02-01T00:00:00Z",
      },
    ];
    mocks.deletePreset.mockReset();
    mocks.refresh.mockReset().mockResolvedValue(undefined);
    mocks.toastError.mockReset();
    mocks.toastSuccess.mockReset();
    mocks.validatePreset.mockReset();
  });

  it("keeps the delete confirmation open with API details when preset deletion is rejected", async () => {
    const user = userEvent.setup();

    mocks.deletePreset.mockRejectedValue(
      new ApiError(409, "Preset is referenced by one or more admin task defaults"),
    );

    render(<AdminModelPresetsPage />);

    expect(within(screen.getByRole("list", { name: "presetList" })).getByRole("listitem")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "editFor.Primary" })).toHaveAttribute(
      "title",
      "editFor.Primary",
    );
    const deleteButton = screen.getByRole("button", { name: "deleteFor.Primary" });
    expect(deleteButton).toHaveAttribute("title", "deleteFor.Primary");

    await user.click(deleteButton);
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("deleteConfirm");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(mocks.toastError).toHaveBeenCalledWith(
        "Preset is referenced by one or more admin task defaults",
      );
    });
    expect(within(screen.getByRole("alertdialog")).getByRole("alert", {
      name: "deleteFailed",
    })).toHaveAccessibleDescription(
      "Preset is referenced by one or more admin task defaults",
    );
    expect(mocks.refresh).not.toHaveBeenCalled();
    expect(mocks.toastSuccess).not.toHaveBeenCalled();
  });

  it("shows API details when preset validation is rejected", async () => {
    const user = userEvent.setup();

    mocks.validatePreset.mockRejectedValue(
      new ApiError(503, "Provider validation endpoint timed out"),
    );

    render(<AdminModelPresetsPage />);

    const validateButton = screen.getByRole("button", { name: "validateFor.Primary" });
    expect(validateButton).toHaveAttribute("title", "validateFor.Primary");

    await user.click(validateButton);

    await waitFor(() => {
      expect(mocks.toastError).toHaveBeenCalledWith(
        "Provider validation endpoint timed out",
      );
    });
    expect(mocks.refresh).not.toHaveBeenCalled();
    expect(mocks.toastSuccess).not.toHaveBeenCalled();
  });

  it("ignores a delayed validation failure after a newer preset validation starts", async () => {
    const user = userEvent.setup();
    const firstValidation = createDeferred<void>();
    const secondValidation = createDeferred<void>();

    mocks.presets = [
      mocks.presets[0],
      {
        ...mocks.presets[0],
        id: "preset-2",
        name: "Secondary",
        model_name: "gpt-4.1-mini",
      },
    ];
    mocks.validatePreset.mockImplementation((id: string) => {
      if (id === "preset-1") {
        return firstValidation.promise.then(() => {
          throw new ApiError(503, "Primary validation timed out");
        });
      }
      return secondValidation.promise.then(() => ({
        id: "preset-2",
        is_valid: true,
        message: "Secondary is valid",
      }));
    });

    render(<AdminModelPresetsPage />);

    await user.click(screen.getByRole("button", { name: "validateFor.Primary" }));
    await user.click(screen.getByRole("button", { name: "validateFor.Secondary" }));

    await act(async () => {
      secondValidation.resolve();
      await secondValidation.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(mocks.toastSuccess).toHaveBeenCalledWith("Secondary is valid");
    });

    await act(async () => {
      firstValidation.resolve();
      await firstValidation.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(mocks.toastError).not.toHaveBeenCalledWith("Primary validation timed out");
  });

  it("shows a retryable load error instead of an empty preset state", async () => {
    const user = userEvent.setup();
    mocks.presets = [];
    mocks.error = "admin preset registry unavailable";

    render(<AdminModelPresetsPage />);

    expect(screen.getByRole("alert", { name: "loadFailed" })).toHaveAccessibleDescription(
      "admin preset registry unavailable",
    );
    expect(screen.queryByText("noPresets")).not.toBeInTheDocument();
    expect(screen.queryByTestId("task-defaults")).not.toBeInTheDocument();
    expect(screen.getByTestId("hindsight-environment")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "retryLoad" }));
    expect(mocks.refresh).toHaveBeenCalledTimes(1);
  });

  it("keeps existing admin presets visible when refresh fails", () => {
    mocks.error = "admin preset refresh failed";

    render(<AdminModelPresetsPage />);

    expect(screen.getByRole("alert", { name: "loadFailed" })).toHaveAccessibleDescription(
      "admin preset refresh failed",
    );
    expect(screen.getByText("Primary")).toBeInTheDocument();
    expect(screen.getByTestId("task-defaults")).toBeInTheDocument();
  });
});
