const LEGACY_STORAGE_KEY = "memory-hud-pinned";
const STORAGE_KEY_PREFIX = "memory-hud-pinned:v2";

export type MemoryHudPinnedReadResult = Readonly<{
  tables: readonly string[] | null;
  error: unknown | null;
}>;

function storageKey(sessionSubject: string, characterId: string) {
  return [
    STORAGE_KEY_PREFIX,
    encodeURIComponent(sessionSubject),
    encodeURIComponent(characterId),
  ].join(":");
}

function requireSessionSubject(sessionSubject: string | null) {
  if (!sessionSubject) {
    throw new Error("Memory HUD preferences require an authenticated session subject");
  }
  return sessionSubject;
}

function parsePinnedTables(raw: string) {
  const parsed = JSON.parse(raw) as unknown;
  if (!Array.isArray(parsed) || !parsed.every((value) => typeof value === "string")) {
    throw new TypeError("Memory HUD pinned preferences must be a string array");
  }
  return parsed;
}

export function readMemoryHudPinned(
  sessionSubject: string | null,
  characterId: string,
  storage: Storage = localStorage,
): MemoryHudPinnedReadResult {
  try {
    const subject = requireSessionSubject(sessionSubject);
    storage.removeItem(LEGACY_STORAGE_KEY);
    const raw = storage.getItem(storageKey(subject, characterId));
    return {
      tables: raw ? [...parsePinnedTables(raw)] : null,
      error: null,
    };
  } catch (error) {
    return { tables: null, error };
  }
}

export function saveMemoryHudPinned(
  sessionSubject: string | null,
  characterId: string,
  tables: readonly string[],
  storage: Storage = localStorage,
) {
  const subject = requireSessionSubject(sessionSubject);
  storage.removeItem(LEGACY_STORAGE_KEY);
  storage.setItem(
    storageKey(subject, characterId),
    JSON.stringify([...tables]),
  );
}
