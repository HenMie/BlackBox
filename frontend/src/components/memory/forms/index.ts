import type { ComponentType } from "react";
import { WorldAnchorForm } from "./world-anchor-form";
import { MentalStateForm } from "./mental-state-form";
import { CharacterForm } from "./character-form";
import { TaskForm } from "./task-form";
import { ChatSummaryForm } from "./chat-summary-form";
import { EventForm } from "./event-form";

export interface MemoryFormProps {
  record?: {
    id: string;
    user_id: string;
    character_id: string;
    content: Record<string, unknown> | null;
    version: number;
    created_at: string;
    updated_at: string | null;
    name?: string;
    relationship?: string;
    description?: string;
    recent_dynamics?: string;
    title?: string;
    status?: string;
    summary?: string;
    source_date?: string;
    event_date?: string;
    recent_life_track?: string;
  } | null;
  onSave: (data: Record<string, unknown>) => void;
  onCancel?: () => void;
  saving?: boolean;
}

const FORM_MAP: Record<string, ComponentType<MemoryFormProps>> = {
  world_anchor: WorldAnchorForm,
  mental_state: MentalStateForm,
  characters: CharacterForm,
  tasks: TaskForm,
  chat_summaries: ChatSummaryForm,
  events: EventForm,
};

export function getFormComponent(tableKey: string): ComponentType<MemoryFormProps> | null {
  return FORM_MAP[tableKey] ?? null;
}

export {
  WorldAnchorForm,
  MentalStateForm,
  CharacterForm,
  TaskForm,
  ChatSummaryForm,
  EventForm,
};
