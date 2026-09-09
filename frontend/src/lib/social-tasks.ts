import { api } from "./api";
import { assertSessionEpoch, getSessionEpoch } from "./session-reset";

export interface SocialGenerationTask {
  readonly id: string;
  readonly kind: "diary" | "moment" | "moment_reply";
  readonly status: "queued" | "running" | "completed" | "failed" | "skipped" | "uncertain";
  readonly result_id: string | null;
  readonly error_code: string | null;
  readonly error_message: string | null;
  readonly retryable: boolean;
}

export async function submitSocialGeneration(
  kind: "diary" | "moment",
  body: Readonly<Record<string, string>>,
  key: string,
): Promise<SocialGenerationTask> {
  const epoch = getSessionEpoch();
  const path = kind === "diary" ? "/v1/diary/generate" : "/v1/moments/generate";
  let task = await api<SocialGenerationTask>(path, {
    method: "POST",
    headers: { "Idempotency-Key": key },
    body: JSON.stringify(body),
  });
  assertSessionEpoch(epoch);
  while (task.status === "queued" || task.status === "running") {
    await new Promise<void>((resolve) => setTimeout(resolve, 1000));
    assertSessionEpoch(epoch);
    task = await api<SocialGenerationTask>(`/v1/social/tasks/${task.id}`);
    assertSessionEpoch(epoch);
  }
  if (task.status !== "completed" || !task.result_id) {
    throw new Error(task.error_message ?? "Generation did not complete");
  }
  return task;
}
