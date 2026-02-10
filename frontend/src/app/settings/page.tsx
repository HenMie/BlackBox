"use client";

import { useRef, useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated, clearTokens } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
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
import { TokenUsageChart } from "@/components/token-usage-chart";
import { useBackups, type BackupInfo } from "@/hooks/use-backup";
import { LocaleSwitcher } from "@/components/locale-switcher";
import { LogOut } from "lucide-react";
import { useTheme } from "next-themes";

export default function SettingsPage() {
  const router = useRouter();
  const t = useTranslations("settings");
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  if (!authed) return null;

  return (
    <AppLayout>
    <PageTransition>
    <div className="flex h-full flex-col">
      <div className="border-b px-4 pt-4 pb-3 shrink-0">
        <h1 className="text-xl font-bold">{t("title")}</h1>
      </div>
      <div className="flex-1 overflow-y-auto">
    <div className="mx-auto max-w-2xl space-y-6 p-4 md:p-6">
      <LanguageSection />
      <Separator />
      <ThemeSection />
      <Separator />
      <ProviderCredentialsSection />
      <Separator />
      <ModelConfigSection />
      <Separator />
      <PromptTemplatesSection />
      <Separator />
      <MemoryManagementSection />
      <Separator />
      <StickerManagementSection />
      <Separator />
      <TokenUsageSection />
      <Separator />
      <BackupManagementSection />
      <Separator />
      <LogoutSection />
    </div>
      </div>
    </div>
    </PageTransition>
    </AppLayout>
  );
}

// ── Language ───────────────────────────────────────────────────────

function LanguageSection() {
  const t = useTranslations("settings");

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("language")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("languageDesc")}
        </p>
      </div>
      <LocaleSwitcher />
    </section>
  );
}

// ── Theme ─────────────────────────────────────────────────────────

function ThemeSection() {
  const t = useTranslations("settings");
  const { theme, setTheme } = useTheme();

  const options = [
    { value: "light", label: t("themeLight") },
    { value: "dark", label: t("themeDark") },
    { value: "system", label: t("themeSystem") },
  ] as const;

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("theme")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("themeDesc")}
        </p>
      </div>
      <div className="flex gap-2">
        {options.map((opt) => (
          <Button
            key={opt.value}
            variant={theme === opt.value ? "default" : "outline"}
            size="sm"
            onClick={() => setTheme(opt.value)}
          >
            {opt.label}
          </Button>
        ))}
      </div>
    </section>
  );
}

// ── Prompt Templates ──────────────────────────────────────────────

function PromptTemplatesSection() {
  const t = useTranslations("settings");

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-medium">{t("promptTemplates")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("promptTemplatesDesc")}
      </p>
      <Link href="/settings/prompts">
        <Button variant="outline">{t("manageTemplates")}</Button>
      </Link>
    </section>
  );
}

// ── Memory Management ─────────────────────────────────────────────

function MemoryManagementSection() {
  const t = useTranslations("settings");

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-medium">{t("memoryManagement")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("memoryManagementDesc")}
      </p>
      <Link href="/settings/memory">
        <Button variant="outline">{t("manageMemory")}</Button>
      </Link>
    </section>
  );
}

// ── Sticker Management ───────────────────────────────────────────

function StickerManagementSection() {
  const t = useTranslations("stickers");

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-medium">{t("managementTitle")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("managementDesc")}
      </p>
      <Link href="/settings/stickers">
        <Button variant="outline">{t("manageStickers")}</Button>
      </Link>
    </section>
  );
}

// ── Token Usage ───────────────────────────────────────────────────

function TokenUsageSection() {
  const t = useTranslations("settings");

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("tokenUsage")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("tokenUsageDesc")}
        </p>
      </div>
      <TokenUsageChart />
      <div className="flex justify-end">
        <Link href="/settings/tokens">
          <Button variant="outline" size="sm">{t("tokenDetail.viewDetail")}</Button>
        </Link>
      </div>
    </section>
  );
}

// ── Provider Credentials ────────────────────────────────────────────

function ProviderCredentialsSection() {
  const { credentials, loading, refresh } = useCredentials();
  const t = useTranslations("settings");

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("loadingCredentials")}</p>;
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("apiKeys")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("apiKeysDesc")}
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
  const t = useTranslations("settings");
  const tc = useTranslations("common");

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
      setValidateMsg(err instanceof ApiError ? err.message : tc("validationFailed"));
    } finally {
      setValidating(false);
    }
  }

  async function handleDelete() {
    if (!confirm(t("deleteKeyConfirm", { provider: credential.provider }))) return;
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
      <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 px-4">
        <div className="flex items-center gap-3">
          <span className="font-medium text-sm">{credential.provider}</span>
          <code className="text-xs text-muted-foreground">{credential.key_hint}</code>
          <Badge variant={credential.is_valid ? "secondary" : "destructive"} className="text-xs">
            {credential.is_valid ? t("valid") : t("invalid")}
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          {validateMsg && <span className="text-xs text-muted-foreground">{validateMsg}</span>}
          <Button variant="outline" size="sm" onClick={handleValidate} disabled={validating}>
            {validating ? "..." : t("test")}
          </Button>
          <Button variant="ghost" size="sm" className="text-destructive" onClick={handleDelete} disabled={deleting}>
            {tc("delete")}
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
  const t = useTranslations("settings");
  const tc = useTranslations("common");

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
      setError(err instanceof ApiError ? err.message : t("failedToAddKey"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row sm:items-end gap-3">
      <div className="space-y-1">
        <Label className="text-xs">{t("provider")}</Label>
        <Select value={provider} onValueChange={setProvider}>
          <SelectTrigger className="w-[140px]">
            <SelectValue placeholder={tc("select")} />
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
        <Label className="text-xs">{t("apiKey")}</Label>
        <Input
          type="password"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder={t("apiKeyPlaceholder")}
        />
      </div>
      <Button type="submit" disabled={saving || !provider || !apiKey}>
        {saving ? tc("adding") : tc("add")}
      </Button>
      {error && <span className="text-xs text-destructive">{error}</span>}
    </form>
  );
}

// ── Model Configuration ────────────────────────────────────────────

function ModelConfigSection() {
  const { profiles, loading, refresh } = useModelProfiles();
  const { credentials } = useCredentials();
  const t = useTranslations("settings");

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("loadingModelConfig")}</p>;
  }

  // Build lookup: task_type -> profile
  const profileMap = new Map(profiles.map((p) => [p.task_type, p]));
  // Available providers = those with a credential
  const availableProviders = [...new Set(credentials.map((c) => c.provider))];

  const taskTypeLabels: Record<string, string> = {
    main_chat: t("taskTypes.main_chat"),
    embedding: t("taskTypes.embedding"),
    memory_analysis: t("taskTypes.memory_analysis"),
    image_generation: t("taskTypes.image_generation"),
  };

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("modelAssignment")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("modelAssignmentDesc")}
        </p>
      </div>

      {availableProviders.length === 0 && (
        <p className="text-sm text-muted-foreground">{t("addKeyFirst")}</p>
      )}

      <div className="space-y-3">
        {TASK_TYPES.map((tt) => (
          <TaskTypeRow
            key={tt.key}
            taskType={tt.key}
            label={taskTypeLabels[tt.key] ?? tt.label}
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
  current: { provider: string; model: string; config?: Record<string, unknown> | null } | null;
  availableProviders: string[];
  onSaved: () => void;
}) {
  const [provider, setProvider] = useState(current?.provider ?? "");
  const [model, setModel] = useState(current?.model ?? "");
  const [baseUrl, setBaseUrl] = useState((current?.config?.base_url as string) ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  const dirty =
    provider !== (current?.provider ?? "") ||
    model !== (current?.model ?? "") ||
    baseUrl !== ((current?.config?.base_url as string) ?? "");

  async function handleSave() {
    if (!provider || !model) return;
    setError("");
    setSaving(true);
    try {
      const config: Record<string, unknown> = {};
      if (baseUrl.trim()) {
        config.base_url = baseUrl.trim();
      }
      await api(`/v1/settings/models/${taskType}`, {
        method: "PATCH",
        body: JSON.stringify({ provider, model, config }),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : tc("saveFailed"));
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
            {t("current")}: {current.provider} / {current.model}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="px-4 pb-3">
        <div className="flex flex-col gap-3">
          <div className="flex flex-col sm:flex-row sm:items-end gap-3">
            <div className="space-y-1">
              <Label className="text-xs">{t("provider")}</Label>
              <Select value={provider} onValueChange={setProvider}>
                <SelectTrigger className="w-[140px]">
                  <SelectValue placeholder={tc("select")} />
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
              <Label className="text-xs">{t("model")}</Label>
              <Input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder={t("modelPlaceholder")}
              />
            </div>
            <Button size="sm" onClick={handleSave} disabled={saving || !dirty || !provider || !model}>
              {saving ? "..." : tc("save")}
            </Button>
          </div>
          <div className="space-y-1">
            <Label className="text-xs">{t("baseUrl")}</Label>
            <Input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder={t("baseUrlPlaceholder")}
            />
          </div>
        </div>
        {error && <p className="text-xs text-destructive mt-1">{error}</p>}
      </CardContent>
    </Card>
  );
}

// ── Backup Management ─────────────────────────────────────────────

function BackupManagementSection() {
  const { backups, loading, refresh, restore, startExport, importData } = useBackups();
  const [actionMsg, setActionMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const t = useTranslations("settings");

  async function handleRestore(filename: string) {
    if (!confirm(t("restoreConfirm", { filename }))) return;
    setBusy(true);
    setActionMsg("");
    try {
      const result = await restore(filename);
      setActionMsg(result.message);
      refresh();
    } catch (err) {
      setActionMsg(err instanceof ApiError ? err.message : t("restoreFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function handleExport() {
    setBusy(true);
    setActionMsg("");
    try {
      const result = await startExport();
      setActionMsg(t("exportStarted", { jobId: result.job_id }));
    } catch (err) {
      setActionMsg(err instanceof ApiError ? err.message : t("exportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function handleImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!confirm(t("importConfirm"))) {
      e.target.value = "";
      return;
    }
    setBusy(true);
    setActionMsg("");
    try {
      const result = await importData(file);
      setActionMsg(result.message);
      refresh();
    } catch (err) {
      setActionMsg(err instanceof ApiError ? err.message : t("importFailed"));
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("dataBackups")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("dataBackupsDesc")}
        </p>
      </div>

      <div className="flex gap-2">
        <Button variant="outline" size="sm" onClick={handleExport} disabled={busy}>
          {busy ? "..." : t("exportData")}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => fileInputRef.current?.click()}
          disabled={busy}
        >
          {t("importData")}
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".tar.gz,.tgz"
          className="hidden"
          onChange={handleImport}
        />
      </div>

      {actionMsg && (
        <p className="text-sm text-muted-foreground">{actionMsg}</p>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground">{t("loadingBackups")}</p>
      ) : backups.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noBackups")}</p>
      ) : (
        <div className="space-y-2">
          {backups.map((b) => (
            <BackupRow
              key={b.filename}
              backup={b}
              onRestore={() => handleRestore(b.filename)}
              disabled={busy}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function BackupRow({
  backup,
  onRestore,
  disabled,
}: {
  backup: BackupInfo;
  onRestore: () => void;
  disabled: boolean;
}) {
  const t = useTranslations("settings");

  return (
    <Card>
      <CardContent className="flex items-center justify-between py-3 px-4">
        <div className="flex items-center gap-3">
          <span className="text-sm font-medium">{backup.date}</span>
          <Badge variant="secondary" className="text-xs">{backup.size_human}</Badge>
        </div>
        <Button variant="outline" size="sm" onClick={onRestore} disabled={disabled}>
          {t("restore")}
        </Button>
      </CardContent>
    </Card>
  );
}

// ── Logout ────────────────────────────────────────────────────────

function LogoutSection() {
  const router = useRouter();
  const t = useTranslations("settings");

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);

  return (
    <section className="pb-4">
      <Button
        variant="outline"
        className="w-full text-destructive hover:text-destructive hover:bg-destructive/10 border-destructive/30"
        onClick={handleLogout}
      >
        <LogOut className="size-4 mr-2" />
        {t("logout")}
      </Button>
    </section>
  );
}
