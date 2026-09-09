"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2, RotateCcw, Send } from "lucide-react";
import { Input } from "@/components/ui/input";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { API_BASE } from "@/lib/api";
import { assertSessionEpoch, getSessionEpoch } from "@/lib/session-reset";
import { createMomentCommentDrafts, type MomentCommentIntent } from "@/lib/moment-comment-drafts";

interface Props {
  readonly momentId: string;
  readonly userId: string;
  readonly onSend: (intent: MomentCommentIntent) => Promise<unknown>;
}

export function MomentCommentComposer({ momentId, userId, onSend }: Props) {
  const t = useTranslations("moments");
  const { profiles, loading, error: profileError, refresh } = useUserProfiles();
  const errorDetailId = useId();
  const [store, setStore] = useState<ReturnType<typeof createMomentCommentDrafts> | null>(null);
  const [selectedProfile, setSelectedProfile] = useState<string | null>(null);
  const profileId = selectedProfile ?? profiles.find((profile) => profile.is_default)?.id ?? "";
  const [text, setText] = useState("");
  const [pending, setPending] = useState<readonly MomentCommentIntent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState<string | null>(null);
  const busy = useRef(false);
  const epoch = useRef(getSessionEpoch());
  const active = useRef(false);
  const selectedProfileRef = useRef(profileId);

  useEffect(() => {
    active.current = true;
    epoch.current = getSessionEpoch();
    try {
      setStore(createMomentCommentDrafts(localStorage, {
        server: new URL(API_BASE, window.location.href).href, userId, momentId,
      }, () => crypto.randomUUID()));
    } catch {
      setError("draftStorageFailed");
    }
    return () => { active.current = false; };
  }, [momentId, userId]);

  useEffect(() => {
    selectedProfileRef.current = profileId;
    if (!store) return;
    try {
      setText(profileId ? store.readDraft(profileId).text : "");
      setPending(store.pending());
      setError(null);
    } catch {
      setError("draftStorageFailed");
    }
  }, [store, profileId]);

  useEffect(() => {
    if (!store) return;
    const refresh = () => {
      try {
        assertSessionEpoch(epoch.current);
        setPending(store.pending());
        if (profileId) setText(store.readDraft(profileId).text);
      } catch { setError("draftStorageFailed"); }
    };
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, [store, profileId]);

  function edit(value: string) {
    setText(value);
    try {
      assertSessionEpoch(epoch.current);
      if (!store || !profileId) throw new Error("Comment identity unavailable");
      store.edit(profileId, value);
      setError(null);
    } catch { setError("draftStorageFailed"); }
  }

  async function send(original?: MomentCommentIntent) {
    if (!store || busy.current) return;
    busy.current = true;
    setError(null);
    try {
      assertSessionEpoch(epoch.current);
      const profile = profiles.find((candidate) => candidate.id === profileId);
      if (!original && !profile) throw new Error(t("chooseCommentIdentity"));
      const intent = original ?? store.prepare(profile!.id, profile!.username);
      setPending(store.pending());
      setSending(intent.key);
      await onSend(intent);
      // Confirm against the latest stored revision, including edits from another mounted view.
      store.confirm(intent);
      assertSessionEpoch(epoch.current);
      if (!active.current) return;
      setPending(store.pending());
      setText(selectedProfileRef.current ? store.readDraft(selectedProfileRef.current).text : "");
    } catch (failure) {
      if (active.current && getSessionEpoch() === epoch.current) {
        setError(failure instanceof Error ? failure.message : t("commentFailed"));
      }
    } finally {
      busy.current = false;
      if (active.current) setSending(null);
    }
  }

  return (
    <div className="space-y-2">
      <select
        aria-label={t("commentIdentity")}
        className="h-11 max-w-full rounded-md border border-input bg-background px-2 text-sm"
        value={profileId}
        onChange={(event) => setSelectedProfile(event.target.value)}
        disabled={loading}
      >
        <option value="">{t("chooseCommentIdentity")}</option>
        {profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.username}</option>)}
      </select>
      {profileError ? <div role="alert" className="flex items-center gap-2 text-sm text-destructive">
        <p>{profileError}</p>
        <button type="button" className="inline-flex size-11 items-center justify-center"
          title={t("refreshCommentIdentity")} aria-label={t("refreshCommentIdentity")}
          onClick={() => void refresh()}><RotateCcw className="size-4" /></button>
      </div> : null}
      {pending.map((intent) => (
        <div key={intent.key} className="flex items-start gap-2 border-l-2 border-border pl-3 text-sm">
          <div className="min-w-0 flex-1 break-words">
            <p className="text-xs text-muted-foreground">{t("unconfirmedComment", { name: intent.profileName })}</p>
            <p className="whitespace-pre-wrap">{intent.content}</p>
          </div>
          <button type="button" title={t("retryComment")} aria-label={t("retryComment")}
            className="inline-flex size-11 shrink-0 items-center justify-center" disabled={sending !== null}
            onClick={() => void send(intent)}>
            {sending === intent.key ? <Loader2 className="size-4 animate-spin" /> : <RotateCcw className="size-4" />}
          </button>
        </div>
      ))}
      <div className="flex items-center gap-2">
        <Input aria-label={t("addComment")} placeholder={t("addComment")} value={text}
          onChange={(event) => edit(event.target.value)} disabled={!store || !profileId} maxLength={2000}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              if (text.trim() && !error) void send();
            }
          }} />
        <button type="button" aria-label={t("post")} title={t("post")} aria-busy={sending !== null}
          className="inline-flex size-11 shrink-0 items-center justify-center text-primary disabled:opacity-50"
          disabled={!text.trim() || !profileId || !store || sending !== null || error !== null}
          onClick={() => void send()}><Send className="size-4" /></button>
      </div>
      {error ? <div role="alert" aria-label={t("commentFailed")} aria-describedby={errorDetailId} className="text-sm text-destructive">
        <p id={errorDetailId}>{error === "draftStorageFailed" ? t("draftStorageFailed") : error}</p>
      </div> : null}
    </div>
  );
}
