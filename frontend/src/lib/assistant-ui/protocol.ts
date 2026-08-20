export const BLACKBOX_MESSAGE_FORMAT_VERSION = 1 as const;

export type BlackBoxMessageStatus =
  | "complete"
  | "running"
  | "cancelled"
  | "error"
  | "incomplete";

export type BlackBoxTextPart = Readonly<{
  type: "text";
  text: string;
}>;

export type BlackBoxReasoningPart = Readonly<{
  type: "reasoning";
  text: string;
}>;

export type BlackBoxImagePart = Readonly<{
  type: "image";
  image: string;
  filename?: string;
  mime_type?: string;
  provider_metadata?: Readonly<Record<string, unknown>>;
}>;

export type BlackBoxFilePart = Readonly<{
  type: "file";
  data: string;
  filename?: string;
  mime_type: string;
  provider_metadata?: Readonly<Record<string, unknown>>;
}>;

export type BlackBoxDataPart = Readonly<{
  type: `data-${string}`;
  data: unknown;
}>;

export type BlackBoxSourcePart = Readonly<{
  type: "source";
  id: string;
  source_type: "url" | "document";
  title?: string;
  url?: string;
  metadata?: Readonly<Record<string, unknown>>;
}>;

export type BlackBoxToolCallPart = Readonly<{
  type: "tool-call";
  tool_call_id: string;
  tool_name: string;
  args: Readonly<Record<string, unknown>>;
  result?: unknown;
  status: "running" | "complete" | "incomplete" | "requires-action";
}>;

export type BlackBoxMessagePart =
  | BlackBoxTextPart
  | BlackBoxReasoningPart
  | BlackBoxImagePart
  | BlackBoxFilePart
  | BlackBoxDataPart
  | BlackBoxSourcePart
  | BlackBoxToolCallPart;

export type BlackBoxStoredMessage = Readonly<{
  id: string;
  conversation_id: string;
  parent_id: string | null;
  role: "user" | "assistant" | "system";
  parts: readonly BlackBoxMessagePart[];
  metadata: Readonly<Record<string, unknown>>;
  status: BlackBoxMessageStatus;
  format_version: typeof BLACKBOX_MESSAGE_FORMAT_VERSION;
  created_at: string;
  updated_at: string;
}>;

export type BlackBoxMessagePage = Readonly<{
  head_id: string | null;
  messages: readonly BlackBoxStoredMessage[];
  next_cursor: string | null;
  has_more: boolean;
}>;

const MESSAGE_STATUSES = new Set<BlackBoxMessageStatus>([
  "complete",
  "running",
  "cancelled",
  "error",
  "incomplete",
]);

export function isBlackBoxMessageStatus(
  value: unknown,
): value is BlackBoxMessageStatus {
  return typeof value === "string" && MESSAGE_STATUSES.has(value as BlackBoxMessageStatus);
}

export function isBlackBoxDataPart(
  part: BlackBoxMessagePart,
): part is BlackBoxDataPart {
  return part.type.startsWith("data-");
}

export function textFromParts(parts: readonly BlackBoxMessagePart[]): string {
  return parts
    .filter((part): part is BlackBoxTextPart => part.type === "text")
    .map((part) => part.text)
    .join("");
}

export function reasoningFromParts(
  parts: readonly BlackBoxMessagePart[],
): string {
  return parts
    .filter((part): part is BlackBoxReasoningPart => part.type === "reasoning")
    .map((part) => part.text)
    .join("");
}
