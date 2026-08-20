import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  ReasoningPanel,
  type ReasoningStep,
} from "@/components/elements/reasoning-panel";
import { StreamingText } from "@/components/elements/streaming-text";

describe("assistant-ui Elements", () => {
  it("renders streaming text with the official data slot and live cursor", () => {
    const { container } = render(
      <StreamingText
        segments={[{ text: "A streamed answer" }]}
        count={3}
        streaming
      />,
    );

    expect(container.querySelector('[data-slot="streaming-text"]')).toBeInTheDocument();
    expect(container.querySelector('[aria-hidden="true"]')).toBeInTheDocument();
    expect(screen.getByText("streamed")).toBeInTheDocument();
  });

  it("renders the reasoning panel with a collapsible trigger", () => {
    const steps: ReasoningStep[] = [{ title: "Step 1", body: "Inspect input" }];
    const onOpenChange = vi.fn();
    const { container } = render(
      <ReasoningPanel
        steps={steps}
        visibleSteps={1}
        streaming={false}
        open={false}
        onOpenChange={onOpenChange}
        restingLabel="Reasoning complete"
      />,
    );

    expect(container.querySelector('[data-slot="reasoning-panel"]')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reasoning complete" })).toBeInTheDocument();
  });
});
