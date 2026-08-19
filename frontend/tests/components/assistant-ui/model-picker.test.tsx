import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ModelPicker, type PickableModel } from "@/components/assistant-ui/model-picker";

const models: PickableModel[] = [
  {
    id: "openai/gpt-5",
    name: "GPT-5",
    family: "openai",
    context: "65K out",
    price: "$1.25 / 1M",
    capabilities: ["gpt-5"],
  },
  {
    id: "anthropic/claude-sonnet",
    name: "Claude Sonnet",
    family: "anthropic",
    context: "32K out",
    price: "$3.00 / 1M",
    capabilities: ["claude-sonnet"],
  },
  {
    id: "unavailable",
    name: "Unavailable",
    family: "retired",
    context: "-",
    price: "-",
    capabilities: ["removed"],
    disabled: true,
  },
];

describe("ModelPicker", () => {
  it("groups models, marks the selected draft, and applies a new selection", async () => {
    const user = userEvent.setup();
    const onValueChange = vi.fn();

    render(
      <ModelPicker
        models={models}
        selectedId="openai/gpt-5"
        onSelect={onValueChange}
      />,
    );

    expect(screen.getByText("gpt-5")).toBeInTheDocument();
    expect(screen.getByText("anthropic")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /GPT-5gpt-565K out/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await user.click(screen.getByRole("button", { name: /Claude Sonnetclaude-sonnet32K out/ }));
    expect(onValueChange).toHaveBeenCalledWith("anthropic/claude-sonnet");
  });

  it("keeps unavailable models visible but prevents selecting them", async () => {
    const user = userEvent.setup();
    const onValueChange = vi.fn();

    render(<ModelPicker models={models} selectedId="openai/gpt-5" onSelect={onValueChange} />);

    const unavailable = screen.getByRole("button", { name: /Unavailable/ });
    expect(unavailable).toBeDisabled();
    await user.click(unavailable);
    expect(onValueChange).not.toHaveBeenCalled();
  });
});
