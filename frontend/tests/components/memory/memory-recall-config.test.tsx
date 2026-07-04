import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRecallConfig } from "@/components/memory/memory-recall-config";
import { server } from "../../mocks/server";

const recallConfig = {
  vector_max_distance: 0.85,
  characters_recall_k: 8,
  events_recall_k: 12,
  tasks_recall_k: 8,
  characters_keep_k: 4,
  events_keep_k: 7,
  tasks_keep_k: 4,
  chat_recall_k: 10,
  chat_keep_k: 5,
  chunk_context_enabled: true,
  chunk_context_keep_k: 4,
  recent_summary_skip_turns: 10,
  recent_summary_load_turns: 12,
  recent_summary_keep_k: 6,
};

describe("MemoryRecallConfig", () => {
  it("shows the concrete load failure without exposing default config as editable", async () => {
    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        HttpResponse.json(
          { detail: "recall config store unavailable" },
          { status: 503 },
        ),
      ),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    expect(await screen.findByRole("alert")).toHaveTextContent("recall config store unavailable");
    expect(screen.queryByText("recallSectionStructured")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "retryLoad" })).toBeInTheDocument();
  });

  it("shows the concrete save failure and keeps edits available", async () => {
    const user = userEvent.setup();

    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        HttpResponse.json({ memory_recall_config: recallConfig }),
      ),
      http.patch("/api/v1/characters/:characterId", () =>
        HttpResponse.json(
          { detail: "recall config write denied" },
          { status: 503 },
        ),
      ),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    await screen.findByText("recallSectionStructured");
    const charactersRecallInput = screen.getByRole("spinbutton", {
      name: "recallCharactersRecall",
    });
    fireEvent.change(charactersRecallInput, { target: { value: "9" } });
    await user.click(screen.getByRole("button", { name: "save" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("recall config write denied");
    expect(screen.getByText("recallSectionStructured")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "save" })).toBeEnabled();
  });
});
