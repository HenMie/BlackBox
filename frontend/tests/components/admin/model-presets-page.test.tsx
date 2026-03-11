import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import AdminModelPresetsPage from "@/app/admin/model-presets/page";

const mocks = vi.hoisted(() => ({
  deletePreset: vi.fn(),
  refresh: vi.fn(),
  toastError: vi.fn(),
  toastSuccess: vi.fn(),
  validatePreset: vi.fn(),
}));

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => mocks.toastError(...args),
    success: (...args: unknown[]) => mocks.toastSuccess(...args),
  },
}));

vi.mock("@/hooks/use-admin-model-presets", () => ({
  useAdminModelPresets: () => ({
    presets: [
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
    ],
    loading: false,
    error: "",
    refresh: mocks.refresh,
  }),
  deleteAdminModelPreset: (...args: unknown[]) => mocks.deletePreset(...args),
  validateAdminPreset: (...args: unknown[]) => mocks.validatePreset(...args),
}));

vi.mock("@/components/admin/model-task-defaults-section", () => ({
  ModelTaskDefaultsSection: () => <div data-testid="task-defaults" />,
}));

vi.mock("@/components/settings/model-preset-dialog", () => ({
  ModelPresetDialog: () => null,
}));

vi.mock("@/components/model-preset-pricing-summary", () => ({
  ModelPresetPricingSummary: () => null,
}));

describe("AdminModelPresetsPage", () => {
  beforeEach(() => {
    mocks.deletePreset.mockReset();
    mocks.refresh.mockReset().mockResolvedValue(undefined);
    mocks.toastError.mockReset();
    mocks.toastSuccess.mockReset();
    mocks.validatePreset.mockReset();
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("shows API conflict details when preset deletion is rejected", async () => {
    const user = userEvent.setup();

    mocks.deletePreset.mockRejectedValue(
      new ApiError(409, "Preset is referenced by one or more admin task defaults"),
    );

    render(<AdminModelPresetsPage />);

    await user.click(screen.getByTitle("delete"));

    await waitFor(() => {
      expect(mocks.toastError).toHaveBeenCalledWith(
        "Preset is referenced by one or more admin task defaults",
      );
    });
    expect(mocks.refresh).not.toHaveBeenCalled();
    expect(mocks.toastSuccess).not.toHaveBeenCalled();
  });
});
