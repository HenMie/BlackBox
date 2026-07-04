import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { CharacterForm } from "@/components/memory/forms/character-form";
import { ChatSummaryForm } from "@/components/memory/forms/chat-summary-form";
import { EventForm } from "@/components/memory/forms/event-form";
import { TaskForm } from "@/components/memory/forms/task-form";
import { WorldAnchorForm } from "@/components/memory/forms/world-anchor-form";

describe("Memory forms", () => {
  it("associates character fields with their visible labels", () => {
    render(<CharacterForm onSave={vi.fn()} />);

    expect(screen.getByRole("textbox", { name: /name/ })).toBeRequired();
    expect(
      screen.getByRole("textbox", { name: "relationship" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "description" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "recentDynamics" }),
    ).toBeInTheDocument();
  });

  it("associates event fields with their visible labels", () => {
    render(<EventForm onSave={vi.fn()} />);

    expect(screen.getByRole("textbox", { name: /title/ })).toBeRequired();
    expect(screen.getByLabelText("eventDate")).toHaveAttribute(
      "type",
      "datetime-local",
    );
    expect(
      screen.getByRole("textbox", { name: "description" }),
    ).toBeInTheDocument();
  });

  it("associates chat summary fields with their visible labels", () => {
    render(<ChatSummaryForm onSave={vi.fn()} />);

    expect(screen.getByRole("textbox", { name: /summary/ })).toBeRequired();
    expect(screen.getByLabelText("sourceDate")).toHaveAttribute(
      "type",
      "datetime-local",
    );
  });

  it("associates world anchor fields with their visible labels", () => {
    render(<WorldAnchorForm onSave={vi.fn()} />);

    expect(
      screen.getByRole("textbox", { name: "recentLifeTrack" }),
    ).toBeInTheDocument();
  });

  it("names preset and custom status controls separately", () => {
    render(<TaskForm onSave={vi.fn()} />);

    expect(screen.getByRole("textbox", { name: /title/ })).toBeRequired();
    expect(
      screen.getByRole("combobox", { name: "statusPreset" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "customStatus" }),
    ).toHaveValue("pending");
  });
});
