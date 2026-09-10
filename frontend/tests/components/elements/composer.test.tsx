import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  ComposerContext,
  ComposerModelItem,
  ComposerModelTrigger,
} from "@/components/elements/composer";

describe("assistant-ui Composer elements", () => {
  it("renders the library model trigger and selected model item", () => {
    const { container } = render(
      <>
        <ComposerModelTrigger model="GPT-5.6 Terra" open aria-label="selectModel" />
        <ComposerModelItem
          entry={{ name: "GPT-5.6 Terra", meta: "400K ctx" }}
          selected
          aria-label="GPT-5.6 Terra"
        />
      </>,
    );

    expect(screen.getByRole("button", { name: "selectModel" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(container.querySelector('[data-slot="composer-model-item"]')).toHaveAttribute(
      "data-selected",
      "true",
    );
  });

  it("renders localized context usage and clamps the ring at the context limit", () => {
    const { container } = render(
      <ComposerContext
        usage={{ system: 12, tools: 8, messages: 220, total: 200 }}
        labels={{
          ariaLabel: "上下文用量",
          context: "上下文估算",
          system: "系统",
          tools: "工具",
          messages: "消息",
          total: "总计",
        }}
      />,
    );

    expect(screen.getByRole("button", { name: "上下文用量" })).toBeInTheDocument();
    expect(screen.getByText("上下文估算")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();
    expect(screen.getByText("240k / 200k")).toBeInTheDocument();
    expect(container.querySelector('[data-slot="composer-context"]')).toHaveAttribute(
      "data-warning",
      "true",
    );
  });

  it("keeps the library context control visible without inventing old usage", () => {
    render(
      <ComposerContext
        available={false}
        usage={{ system: 0, tools: 0, messages: 0, total: 200 }}
        labels={{
          ariaLabel: "上下文用量",
          context: "上下文估算",
          system: "系统",
          tools: "工具",
          messages: "消息",
          total: "总计",
          unavailable: "发送下一条消息后显示真实用量。",
        }}
      />,
    );

    expect(screen.getByRole("button", { name: "上下文用量" })).toBeInTheDocument();
    expect(screen.getByText("发送下一条消息后显示真实用量。")).toBeInTheDocument();
    expect(screen.getByText("-- / 200k")).toBeInTheDocument();
    expect(screen.queryByText("0k / 200k")).not.toBeInTheDocument();
  });
});
