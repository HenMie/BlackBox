import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { blackBoxDataPartComponents } from "@/components/chat/assistant-data-parts";
import { useChatStore } from "@/stores/chat-store";

const apiMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api", () => ({
  api: apiMock,
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values?.name ? `${key}:${String(values.name)}` : key,
}));

vi.mock("@/hooks/use-media", () => ({
  getMediaUrl: (id: string) => `/api/v1/media/${id}`,
}));

vi.mock("@/components/chat/image-gen-placeholder", () => ({
  ImageGenPlaceholder: (props: Record<string, unknown>) => (
    <div data-testid="image-job">{JSON.stringify(props)}</div>
  ),
}));

vi.mock("@/components/chat/prompt-inspector", () => ({
  PromptInspector: ({ open }: { open: boolean }) =>
    open ? <div role="dialog">prompt detail</div> : null,
}));

function renderPart(name: keyof typeof blackBoxDataPartComponents.by_name, data: unknown) {
  const Component = blackBoxDataPartComponents.by_name[name];
  return render(
    <Component
      type="data"
      name={name}
      data={data}
      status={{ type: "complete" }}
    />,
  );
}

describe("assistant data parts", () => {
  beforeEach(() => {
    apiMock.mockReset();
    useChatStore.setState({
      currentConversationId: "conversation-1",
      currentConversation: {
        id: "conversation-1",
        character_id: "character-1",
        title: "Memory test",
        status: "active",
        last_message_content: null,
        message_count: 2,
        user_profile_id: "profile-1",
        user_profile_name: "Tester",
        created_at: "2026-08-19T00:00:00Z",
        updated_at: "2026-08-19T00:00:00Z",
      },
    });
  });

  it("renders a persisted sticker from its media asset", () => {
    renderPart("sticker", {
      sticker_id: "sticker-1",
      media_asset_id: "asset-1",
      tags: "happy cat",
    });

    expect(screen.getByRole("img", { name: "happy cat" })).toHaveAttribute(
      "src",
      "/api/v1/media/asset-1",
    );
  });

  it("renders token usage without hiding a missing total", () => {
    renderPart("token-usage", {
      provider: "openai",
      model: "gpt-test",
      completion_tokens: 42,
    });

    expect(screen.getByText("openai · gpt-test")).toBeInTheDocument();
    expect(screen.getByText("· 42 tokens")).toBeInTheDocument();
  });

  it("opens the prompt inspector from a structured prompt part", async () => {
    const user = userEvent.setup();
    renderPart("prompt-inspect", {
      model_info: {},
      sections: [],
      messages: [],
      total_token_estimate: 18,
    });

    await user.click(screen.getByRole("button", { name: /title/ }));
    expect(screen.getByRole("dialog")).toHaveTextContent("prompt detail");
  });

  it("resolves a processing memory retain operation to its terminal status", async () => {
    apiMock.mockResolvedValue({ status: "completed" });

    renderPart("memory-retain", {
      status: "processing",
      operation_id: "operation-1",
    });

    await waitFor(() => {
      expect(screen.getByText("writeComplete")).toBeInTheDocument();
    });
    expect(apiMock).toHaveBeenCalledWith(
      "/v1/memory/character-1/operations/operation-1",
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });

  it("hides the transient memory retain start event", () => {
    const { container } = renderPart("memory-retain", { status: "started" });

    expect(container).toBeEmptyDOMElement();
  });

  it("hides the transient memory recall start event", () => {
    const { container } = renderPart("memory-recall", { status: "started" });

    expect(container).toBeEmptyDOMElement();
  });

  it("surfaces malformed and unknown data explicitly", () => {
    renderPart("image-job", { status: "completed" });
    expect(screen.getByRole("alert")).toHaveTextContent(
      "unsupportedDataPart:image-job",
    );

    const Fallback = blackBoxDataPartComponents.Fallback;
    render(
      <Fallback
        type="data"
        name="future-part"
        data={{}}
        status={{ type: "complete" }}
      />,
    );
    expect(screen.getByText("unsupportedDataPart:future-part")).toBeInTheDocument();
  });
});
