export type SessionReset = () => void;

const sessionResets = new Set<SessionReset>();
let sessionEpoch = 0;

export class AuthSessionChangedError extends Error {
  constructor() {
    super("Authenticated session changed");
    this.name = "AuthSessionChangedError";
  }
}

export function getSessionEpoch() {
  return sessionEpoch;
}

export function advanceSessionEpoch() {
  sessionEpoch += 1;
  return sessionEpoch;
}

export function assertSessionEpoch(expectedEpoch: number) {
  if (sessionEpoch !== expectedEpoch) {
    throw new AuthSessionChangedError();
  }
}

export function registerSessionReset(reset: SessionReset): () => void {
  sessionResets.add(reset);
  return () => {
    sessionResets.delete(reset);
  };
}

export function runSessionResets() {
  sessionResets.forEach((reset) => reset());
}
