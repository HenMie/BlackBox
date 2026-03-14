import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import { PromptPreview } from "@/components/prompts/prompt-preview";
import type { RenderPreviewResult } from "@/hooks/use-prompts";

describe("PromptPreview", () => {
  it("highlights unresolved variables in preview blocks and shows shared stats", () => {
    const previewResult: RenderPreviewResult = {
      total_chars: 34,
      total_token_estimate: 8,
      rendered_blocks: [
        {
          block_id: "block-1",
          role: "system",
          title: "test",
          content: "Today 2026-03-05 / {{chat.current_input}}",
          segments: [
            { kind: "text", text: "Today ", full_key: null },
            { kind: "resolved_variable", text: "2026-03-05", full_key: "system.date" },
            { kind: "text", text: " / ", full_key: null },
            {
              kind: "unresolved_variable",
              text: "{{chat.current_input}}",
              full_key: "chat.current_input",
            },
          ],
        },
      ],
    };

    render(<PromptPreview previewResult={previewResult} loading={false} />);

    const resolved = screen.getByText("2026-03-05");
    const unresolved = screen.getByText("{{chat.current_input}}");
    const unresolvedKey = screen.getByText("chat.current_input");

    expect(resolved.closest("span")?.className).toContain("bg-primary/15");
    expect(unresolved.closest("span")?.className).toContain("bg-amber-500/15");
    expect(unresolvedKey.className).toContain("border-amber-500/30");
    expect(screen.getByTestId("prompt-preview-total-chars")).toHaveTextContent("34");
    expect(screen.getByTestId("prompt-preview-total-tokens")).toHaveTextContent("~8");
  });
});
