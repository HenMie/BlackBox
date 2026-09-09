import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MomentCommentComposer } from "@/components/moment-comment-composer";
import { advanceSessionEpoch } from "@/lib/session-reset";
import type { MomentCommentIntent } from "@/lib/moment-comment-drafts";

vi.mock("@/hooks/use-user-profiles", () => ({ useUserProfiles: () => ({
  profiles: [{ id: "a", username: "Alice", is_default: true }, { id: "b", username: "Bob", is_default: false }],
  loading: false, error: null, refresh: vi.fn(),
}) }));

const props = { momentId: "moment", userId: "user" };

describe("MomentCommentComposer", () => {
  beforeEach(() => localStorage.clear());

  it("recovers a lost response and retries its original key, identity and text", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn().mockRejectedValueOnce(new Error("Response lost")).mockResolvedValue({});
    const view = render(<MomentCommentComposer {...props} onSend={onSend} />);
    await user.type(screen.getByRole("textbox"), "Original");
    await user.click(screen.getByRole("button", { name: "post" }));
    await screen.findByText("Response lost");
    const original = onSend.mock.calls[0][0] as MomentCommentIntent;
    view.unmount();
    render(<MomentCommentComposer {...props} onSend={onSend} />);
    expect(onSend).toHaveBeenCalledTimes(1);
    await user.selectOptions(screen.getByRole("combobox"), "b");
    await user.type(screen.getByRole("textbox"), "Bob's draft");
    await user.click(screen.getByRole("button", { name: "retryComment" }));
    await waitFor(() => expect(onSend).toHaveBeenCalledTimes(2));
    expect(onSend.mock.calls[1][0]).toEqual(original);
    expect(original).toMatchObject({ profileId: "a", content: "Original" });
    expect(screen.getByRole("textbox")).toHaveValue("Bob's draft");
    expect(screen.queryByRole("button", { name: "retryComment" })).not.toBeInTheDocument();
  });

  it("keeps edits made during a send and prevents double submission", async () => {
    let finish!: () => void;
    const onSend = vi.fn(() => new Promise<void>((resolve) => { finish = resolve; }));
    render(<MomentCommentComposer {...props} onSend={onSend} />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Original" } });
    fireEvent.click(screen.getByRole("button", { name: "post" }));
    fireEvent.click(screen.getByRole("button", { name: "post" }));
    expect(onSend).toHaveBeenCalledTimes(1);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "New draft" } });
    await act(async () => finish());
    expect(screen.getByRole("textbox")).toHaveValue("New draft");
  });

  it("does not send when writing the request intent fails", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<MomentCommentComposer {...props} onSend={onSend} />);
    await user.type(screen.getByRole("textbox"), "Original");
    const write = vi.spyOn(localStorage, "setItem").mockImplementation(() => { throw new Error("Disk full"); });
    try {
      await user.click(screen.getByRole("button", { name: "post" }));
      expect(onSend).not.toHaveBeenCalled();
      expect(screen.getByRole("alert")).toHaveTextContent("Disk full");
      expect(screen.getByRole("textbox")).toHaveValue("Original");
    } finally { write.mockRestore(); }
  });

  it("does not dispatch after an account change", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<MomentCommentComposer {...props} onSend={onSend} />);
    await user.type(screen.getByRole("textbox"), "Private draft");
    advanceSessionEpoch();
    await user.click(screen.getByRole("button", { name: "post" }));
    expect(onSend).not.toHaveBeenCalled();
  });
});
