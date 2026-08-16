import { describe, expect, it } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("MemoryRecallConfig", () => {
  it("announces initial recall config loading state", () => {
    const pendingLoad = createDeferred<typeof recallConfig>();
    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        pendingLoad.promise.then((memory_recall_config) =>
          HttpResponse.json({ memory_recall_config }),
        ),
      ),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveAttribute("aria-live", "polite");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    expect(loadingStatus).toHaveAttribute("aria-atomic", "true");
    expect(loadingStatus).toHaveTextContent("loading");
  });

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

    expect(
      await screen.findByRole("alert", { name: "memoryLoadFailed" }),
    ).toHaveAccessibleDescription("recall config store unavailable");
    expect(screen.queryByText("recallSectionStructured")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "retryLoad" })).toHaveAttribute(
      "title",
      "retryLoad",
    );
  });

  it("ignores stale load completions after switching characters", async () => {
    const firstLoad = createDeferred<typeof recallConfig>();
    const secondLoad = createDeferred<typeof recallConfig>();
    server.use(
      http.get("/api/v1/characters/:characterId", ({ params }) => {
        if (params.characterId === "char-1") {
          return firstLoad.promise.then((memory_recall_config) =>
            HttpResponse.json({ memory_recall_config }),
          );
        }
        if (params.characterId === "char-2") {
          return secondLoad.promise.then((memory_recall_config) =>
            HttpResponse.json({ memory_recall_config }),
          );
        }
        return HttpResponse.json({ memory_recall_config: recallConfig });
      }),
    );

    const { rerender } = render(<MemoryRecallConfig characterId="char-1" />);

    rerender(<MemoryRecallConfig characterId="char-2" />);

    await act(async () => {
      secondLoad.resolve({
        ...recallConfig,
        characters_recall_k: 15,
      });
      await secondLoad.promise;
    });

    expect(
      await screen.findByRole("spinbutton", { name: "recallCharactersRecall" }),
    ).toHaveValue(15);

    await act(async () => {
      firstLoad.resolve({
        ...recallConfig,
        characters_recall_k: 3,
      });
      await firstLoad.promise;
    });

    expect(
      screen.getByRole("spinbutton", { name: "recallCharactersRecall" }),
    ).toHaveValue(15);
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

    expect(
      await screen.findByRole("alert", { name: "recallSaveFailed" }),
    ).toHaveAccessibleDescription("recall config write denied");
    expect(screen.getByText("recallSectionStructured")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "save" })).toBeEnabled();
  });

  it("announces local validation errors and blocks saving", async () => {
    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        HttpResponse.json({ memory_recall_config: recallConfig }),
      ),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    await screen.findByText("recallSectionStructured");
    fireEvent.change(screen.getByRole("spinbutton", {
      name: "recallCharactersKeep",
    }), { target: { value: "20" } });

    expect(
      await screen.findByRole("alert", { name: "recallValidationFailed" }),
    ).toHaveAccessibleDescription("recallCharactersKeepError");
    expect(screen.getByRole("button", { name: "save" })).toBeDisabled();
  });

  it("announces recall config save while saving", async () => {
    const user = userEvent.setup();
    const pendingSave = createDeferred<void>();

    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        HttpResponse.json({ memory_recall_config: recallConfig }),
      ),
      http.patch("/api/v1/characters/:characterId", () =>
        pendingSave.promise.then(() => HttpResponse.json({})),
      ),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    await screen.findByText("recallSectionStructured");
    fireEvent.change(screen.getByRole("spinbutton", {
      name: "recallCharactersRecall",
    }), { target: { value: "9" } });
    await user.click(screen.getByRole("button", { name: "save" }));

    const savingButton = await screen.findByRole("button", { name: "saving" });
    expect(savingButton).toBeDisabled();
    expect(savingButton).toHaveAttribute("aria-busy", "true");
    expect(savingButton).toHaveAttribute("aria-live", "polite");
    expect(savingButton).toHaveAttribute("aria-atomic", "true");
    expect(savingButton.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("keeps edits made during a save dirty after the older snapshot succeeds", async () => {
    const user = userEvent.setup();
    const pendingSave = createDeferred<void>();
    const submittedRecallCounts: number[] = [];

    server.use(
      http.get("/api/v1/characters/:characterId", () =>
        HttpResponse.json({ memory_recall_config: recallConfig }),
      ),
      http.patch("/api/v1/characters/:characterId", async ({ request }) => {
        const body = await request.json() as { memory_recall_config: typeof recallConfig };
        submittedRecallCounts.push(body.memory_recall_config.characters_recall_k);
        if (submittedRecallCounts.length === 1) {
          await pendingSave.promise;
        }
        return HttpResponse.json({});
      }),
    );

    render(<MemoryRecallConfig characterId="char-1" />);

    const charactersRecallInput = await screen.findByRole("spinbutton", {
      name: "recallCharactersRecall",
    });
    fireEvent.change(charactersRecallInput, { target: { value: "9" } });
    await user.click(screen.getByRole("button", { name: "save" }));
    expect(await screen.findByRole("button", { name: "saving" })).toBeDisabled();

    fireEvent.change(charactersRecallInput, { target: { value: "10" } });

    await act(async () => {
      pendingSave.resolve();
      await pendingSave.promise;
    });

    expect(charactersRecallInput).toHaveValue(10);
    expect(screen.getByRole("button", { name: "save" })).toBeEnabled();
    expect(submittedRecallCounts).toEqual([9]);

    await user.click(screen.getByRole("button", { name: "save" }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "save" })).toBeDisabled();
    });
    expect(submittedRecallCounts).toEqual([9, 10]);
  });

  it("ignores stale save failures after switching characters", async () => {
    const user = userEvent.setup();
    const pendingSave = createDeferred<void>();
    server.use(
      http.get("/api/v1/characters/:characterId", ({ params }) => {
        if (params.characterId === "char-2") {
          return HttpResponse.json({
            memory_recall_config: {
              ...recallConfig,
              characters_recall_k: 16,
            },
          });
        }
        return HttpResponse.json({ memory_recall_config: recallConfig });
      }),
      http.patch("/api/v1/characters/:characterId", ({ params }) => {
        if (params.characterId === "char-1") {
          return pendingSave.promise.then(
            () => HttpResponse.json({}),
            () => HttpResponse.json(
              { detail: "old recall save failed" },
              { status: 503 },
            ),
          );
        }
        return HttpResponse.json({});
      }),
    );

    const { rerender } = render(<MemoryRecallConfig characterId="char-1" />);

    await screen.findByText("recallSectionStructured");
    fireEvent.change(screen.getByRole("spinbutton", {
      name: "recallCharactersRecall",
    }), { target: { value: "9" } });
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "saving" })).toBeDisabled();
    });

    rerender(<MemoryRecallConfig characterId="char-2" />);

    const newCharacterInput = await screen.findByRole("spinbutton", {
      name: "recallCharactersRecall",
    });
    expect(newCharacterInput).toHaveValue(16);
    fireEvent.change(newCharacterInput, { target: { value: "17" } });
    expect(screen.getByRole("button", { name: "save" })).toBeEnabled();

    await act(async () => {
      pendingSave.reject(new Error("old recall save failed"));
      try {
        await pendingSave.promise;
      } catch {
        // Expected rejection; the stale save must not own the visible error.
      }
    });

    expect(screen.queryByText("old recall save failed")).not.toBeInTheDocument();
    expect(
      screen.getByRole("spinbutton", { name: "recallCharactersRecall" }),
    ).toHaveValue(17);
  });
});
