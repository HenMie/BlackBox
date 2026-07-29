export type SessionReset = () => void;

const sessionResets = new Set<SessionReset>();

export function registerSessionReset(reset: SessionReset): () => void {
  sessionResets.add(reset);
  return () => {
    sessionResets.delete(reset);
  };
}

export function runSessionResets() {
  sessionResets.forEach((reset) => reset());
}
