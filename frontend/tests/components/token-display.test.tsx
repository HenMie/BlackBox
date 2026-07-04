import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TokenDisplay } from "@/components/token-display";

describe("TokenDisplay", () => {
  it("renders usage tokens without a tilde prefix when expanded", async () => {
    const user = userEvent.setup();

    render(
      <TokenDisplay
        provider="openai"
        model="gpt-5-mini"
        tokens={1234}
      />,
    );

    const trigger = screen.getByRole("button", { name: "showTokenDetails" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    await user.click(trigger);

    expect(screen.getByText("openai/gpt-5-mini")).toBeInTheDocument();
    expect(screen.getByText("1,234 tokens")).toBeInTheDocument();
    expect(screen.queryByText(/~\d/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "hideTokenDetails" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("does not render a token suffix for zero or missing usage", async () => {
    const user = userEvent.setup();

    const { rerender } = render(
      <TokenDisplay provider="openai" model="gpt-5-mini" tokens={0} />,
    );

    await user.click(screen.getByRole("button", { name: "showTokenDetails" }));
    expect(screen.queryByText(/tokens$/)).not.toBeInTheDocument();

    rerender(<TokenDisplay provider="openai" model="gpt-5-mini" />);
    expect(screen.queryByText(/tokens$/)).not.toBeInTheDocument();
  });

  it("uses a softened modern control shell for the trigger", () => {
    render(<TokenDisplay provider="openai" model="gpt-5-mini" tokens={1234} />);

    const trigger = screen.getByRole("button", { name: "showTokenDetails" });
    expect(trigger.className).toContain("bg-background/38");
    expect(trigger.className).toContain("border-white/6");
  });
});
