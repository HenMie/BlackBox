"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import {
  useCredentials,
  useModelProfiles,
  TASK_TYPES,
  PROVIDERS,
  type Credential,
  type ValidateResult,
} from "@/hooks/use-providers";

export default function SettingsPage() {
  return (
    <div className="mx-auto max-w-2xl space-y-8 p-6">
      <h1 className="text-2xl font-semibold">Settings</h1>
      <ProviderCredentialsSection />
      <Separator />
      <ModelConfigSection />
      <Separator />
      <section className="space-y-2">
        <h2 className="text-lg font-medium">Prompt Templates</h2>
        <p className="text-sm text-muted-foreground">
          Design and manage prompt templates with drag-and-drop blocks.
        </p>
        <Link href="/settings/prompts">
          <Button variant="outline">Manage Templates</Button>
        </Link>
      </section>
    </div>
  );
}

// ── Provider Credentials ────────────────────────────────────────────

function ProviderCredentialsSection() {
  const { credentials, loading, refresh } = useCredentials();

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading credentials...</p>;
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">API Keys</h2>
        <p className="text-sm text-muted-foreground">
          Add your LLM provider API keys. Keys are encrypted (AES-256-GCM) before storage.
        </p>
      </div>

      {credentials.length > 0 && (
        <div className="space-y-2">
          {credentials.map((cred) => (
            <CredentialRow key={cred.id} credential={cred} onChanged={refresh} />
          ))}
        </div>
      )}

      <AddCredentialForm onAdded={refresh} />
    </section>
  );
}

function CredentialRow({
  credential,
  onChanged,
}: {
  credential: Credential;
  onChanged: () => void;
}) {
  const [validating, setValidating] = useState(false);
  const [validateMsg, setValidateMsg] = useState("");
  const [deleting, setDeleting] = useState(false);

  async function handleValidate() {
    setValidateMsg("");
    setValidating(true);
    try {
      const result = await api<ValidateResult>(
        `/v1/providers/credentials/${credential.id}/validate`,
        { method: "POST" }
      );
      setValidateMsg(result.message);
      onChanged();
    } catch (err) {
      setValidateMsg(err instanceof ApiError ? err.message : "Validation failed");
    } finally {
      setValidating(false);
    }
  }

  async function handleDelete() {
    if (!confirm(`Delete ${credential.provider} API key?`)) return;
    setDeleting(true);
    try {
      await api(`/v1/providers/credentials/${credential.id}`, { method: "DELETE" });
      onChanged();
    } catch {
      // ignore
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Card>
      <CardContent className="flex items-center justify-between py-3 px-4">
        <div className="flex items-center gap-3">
          <span className="font-medium text-sm">{credential.provider}</span>
          <code className="text-xs text-muted-foreground">{credential.key_hint}</code>
          <Badge variant={credential.is_valid ? "secondary" : "destructive"} className="text-xs">
            {credential.is_valid ? "Valid" : "Invalid"}
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          {validateMsg && <span className="text-xs text-muted-foreground">{validateMsg}</span>}
          <Button variant="outline" size="sm" onClick={handleValidate} disabled={validating}>
            {validating ? "..." : "Test"}
          </Button>
          <Button variant="ghost" size="sm" className="text-destructive" onClick={handleDelete} disabled={deleting}>
            Delete
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function AddCredentialForm({ onAdded }: { onAdded: () => void }) {
  const [provider, setProvider] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!provider || !apiKey) return;
    setError("");
    setSaving(true);
    try {
      await api("/v1/providers/credentials", {
        method: "POST",
        body: JSON.stringify({ provider, api_key: apiKey }),
      });
      setApiKey("");
      setProvider("");
      onAdded();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add key");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex items-end gap-3">
      <div className="space-y-1">
        <Label className="text-xs">Provider</Label>
        <Select value={provider} onValueChange={setProvider}>
          <SelectTrigger className="w-[140px]">
            <SelectValue placeholder="Select..." />
          </SelectTrigger>
          <SelectContent>
            {PROVIDERS.map((p) => (
              <SelectItem key={p.key} value={p.key}>
                {p.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="flex-1 space-y-1">
        <Label className="text-xs">API Key</Label>
        <Input
          type="password"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder="sk-..."
        />
      </div>
      <Button type="submit" disabled={saving || !provider || !apiKey}>
        {saving ? "Adding..." : "Add"}
      </Button>
      {error && <span className="text-xs text-destructive">{error}</span>}
    </form>
  );
}

// ── Model Configuration ────────────────────────────────────────────

function ModelConfigSection() {
  const { profiles, loading, refresh } = useModelProfiles();
  const { credentials } = useCredentials();

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading model config...</p>;
  }

  // Build lookup: task_type -> profile
  const profileMap = new Map(profiles.map((p) => [p.task_type, p]));
  // Available providers = those with a credential
  const availableProviders = [...new Set(credentials.map((c) => c.provider))];

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">Model Assignment</h2>
        <p className="text-sm text-muted-foreground">
          Assign a provider and model to each task type. Only providers with added API keys are shown.
        </p>
      </div>

      {availableProviders.length === 0 && (
        <p className="text-sm text-muted-foreground">Add an API key above first.</p>
      )}

      <div className="space-y-3">
        {TASK_TYPES.map((tt) => (
          <TaskTypeRow
            key={tt.key}
            taskType={tt.key}
            label={tt.label}
            current={profileMap.get(tt.key) ?? null}
            availableProviders={availableProviders}
            onSaved={refresh}
          />
        ))}
      </div>
    </section>
  );
}

function TaskTypeRow({
  taskType,
  label,
  current,
  availableProviders,
  onSaved,
}: {
  taskType: string;
  label: string;
  current: { provider: string; model: string } | null;
  availableProviders: string[];
  onSaved: () => void;
}) {
  const [provider, setProvider] = useState(current?.provider ?? "");
  const [model, setModel] = useState(current?.model ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const dirty = provider !== (current?.provider ?? "") || model !== (current?.model ?? "");

  async function handleSave() {
    if (!provider || !model) return;
    setError("");
    setSaving(true);
    try {
      await api(`/v1/settings/models/${taskType}`, {
        method: "PATCH",
        body: JSON.stringify({ provider, model }),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader className="pb-2 pt-3 px-4">
        <CardTitle className="text-sm">{label}</CardTitle>
        {current && (
          <CardDescription className="text-xs">
            Current: {current.provider} / {current.model}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="px-4 pb-3">
        <div className="flex items-end gap-3">
          <div className="space-y-1">
            <Label className="text-xs">Provider</Label>
            <Select value={provider} onValueChange={setProvider}>
              <SelectTrigger className="w-[140px]">
                <SelectValue placeholder="Select..." />
              </SelectTrigger>
              <SelectContent>
                {availableProviders.map((p) => (
                  <SelectItem key={p} value={p}>
                    {PROVIDERS.find((pp) => pp.key === p)?.label ?? p}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex-1 space-y-1">
            <Label className="text-xs">Model</Label>
            <Input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="e.g. gpt-4o, gemini-2.0-flash"
            />
          </div>
          <Button size="sm" onClick={handleSave} disabled={saving || !dirty || !provider || !model}>
            {saving ? "..." : "Save"}
          </Button>
        </div>
        {error && <p className="text-xs text-destructive mt-1">{error}</p>}
      </CardContent>
    </Card>
  );
}
