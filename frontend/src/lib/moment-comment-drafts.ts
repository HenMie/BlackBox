export interface MomentCommentIntent {
  readonly key: string;
  readonly profileId: string;
  readonly profileName: string;
  readonly content: string;
  readonly revision: string;
}

export interface MomentCommentDraft {
  readonly text: string;
  readonly revision: string;
}

export interface MomentCommentScope {
  readonly server: string;
  readonly userId: string;
  readonly momentId: string;
}

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Invalid comment draft storage");
  }
  return value as Record<string, unknown>;
}

function string(value: unknown): string {
  if (typeof value !== "string") throw new Error("Invalid comment draft storage");
  return value;
}

export function createMomentCommentDrafts(
  storage: Storage,
  scope: MomentCommentScope,
  newId: () => string,
) {
  const prefix = `blackbox:moment-comments:v1:${JSON.stringify([scope.server, scope.userId, scope.momentId])}:`;
  const draftKey = (profileId: string) => `${prefix}draft:${profileId}`;
  const intentKey = (key: string) => `${prefix}intent:${key}`;

  function readDraft(profileId: string): MomentCommentDraft {
    const raw = storage.getItem(draftKey(profileId));
    if (raw === null) return { text: "", revision: "" };
    const value = object(JSON.parse(raw));
    return { text: string(value.text), revision: string(value.revision) };
  }

  function edit(profileId: string, text: string): MomentCommentDraft {
    readDraft(profileId);
    const draft = { text, revision: newId() };
    storage.setItem(draftKey(profileId), JSON.stringify(draft));
    return draft;
  }

  function pending(): readonly MomentCommentIntent[] {
    const intents: MomentCommentIntent[] = [];
    for (let index = 0; index < storage.length; index += 1) {
      const key = storage.key(index);
      if (!key?.startsWith(`${prefix}intent:`)) continue;
      const value = object(JSON.parse(storage.getItem(key)!));
      const intent = {
        key: string(value.key), profileId: string(value.profileId),
        profileName: string(value.profileName), content: string(value.content),
        revision: string(value.revision),
      };
      if (intentKey(intent.key) !== key) throw new Error("Invalid comment request storage");
      intents.push(intent);
    }
    return intents;
  }

  function prepare(profileId: string, profileName: string): MomentCommentIntent {
    const draft = readDraft(profileId);
    const content = draft.text.trim();
    if (!content || !profileId) throw new Error("Comment and identity are required");
    const existing = pending().find((intent) => intent.profileId === profileId && intent.revision === draft.revision);
    if (existing) return existing;
    const intent = { key: newId(), profileId, profileName, content, revision: draft.revision };
    storage.setItem(intentKey(intent.key), JSON.stringify(intent));
    return intent;
  }

  function confirm(intent: MomentCommentIntent): void {
    const draft = readDraft(intent.profileId);
    if (draft.revision === intent.revision) storage.removeItem(draftKey(intent.profileId));
    storage.removeItem(intentKey(intent.key));
  }

  return { readDraft, edit, pending, prepare, confirm };
}
