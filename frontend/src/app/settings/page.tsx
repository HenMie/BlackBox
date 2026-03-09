"use client";

import { useRef, useState, useCallback, useEffect, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import packageJson from "../../../package.json";
import { clearTokens, getUserRole } from "@/lib/auth";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ScrollReveal } from "@/components/motion";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import Link from "next/link";
import { ApiError, api } from "@/lib/api";
import {
  useModelProfiles,
  PROVIDERS,
} from "@/hooks/use-providers";
import {
  filterPresetsByType,
  useModelPresets,
  type ModelPreset,
} from "@/hooks/use-model-presets";
import { TokenUsageChart } from "@/components/token-usage-chart";
import { useBackups, type BackupInfo } from "@/hooks/use-backup";
import { LocaleSwitcher } from "@/components/locale-switcher";
import { LogOut, Shield, ChevronRight } from "lucide-react";
import { useTheme } from "next-themes";
import { ModelPresetSection } from "@/components/settings/model-preset-section";
import { PromptManagementDialog } from "@/components/prompt-management-dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

const FALLBACK_TIMEZONES = [
  "UTC",
  "Asia/Shanghai",
  "Asia/Tokyo",
  "America/Los_Angeles",
  "Europe/London",
] as const;

const APP_VERSION = process.env.NEXT_PUBLIC_APP_VERSION ?? packageJson.version ?? "dev";

type IntlWithSupportedValuesOf = typeof Intl & {
  supportedValuesOf?: (key: "timeZone") => string[];
};

function getTimezoneOptions() {
  const intlExt = Intl as IntlWithSupportedValuesOf;
  if (typeof intlExt.supportedValuesOf === "function") {
    return [...intlExt.supportedValuesOf("timeZone")].sort();
  }
  return [...FALLBACK_TIMEZONES];
}

export default function SettingsPage() {
  const t = useTranslations("settings");
  const authed = useAuthGuard();
  const [presetsVersion, setPresetsVersion] = useState(0);

  if (!authed) return null;

  return (
    <AppLayout>
    <div className="flex h-full flex-col">
      <div className="border-b px-4 pt-4 pb-3 shrink-0">
        <h1 className="text-xl font-bold">{t("title")}</h1>
      </div>
      {/* Section quick nav */}
      <div className="border-b px-4 py-2 shrink-0 overflow-x-auto scrollbar-none">
        <div className="flex gap-2">
          {[
            { id: "profiles", label: t("userProfiles") },
            { id: "language", label: t("language") },
            { id: "timezone", label: t("timezone") },
            { id: "theme", label: t("theme") },
            { id: "models", label: t("modelAssignment") },
            { id: "prompts", label: t("promptTemplates") },
            { id: "tokens", label: t("tokenUsage") },
            { id: "backup", label: t("dataBackups") },
          ].map((section) => (
            <button
              key={section.id}
              onClick={() =>
                document.getElementById(`settings-${section.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" })
              }
              className="shrink-0 rounded-full px-3 py-1 text-xs font-medium text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
            >
              {section.label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 overflow-y-auto">
    <div className="mx-auto max-w-2xl space-y-6 p-4 md:p-6">
      <div id="settings-profiles"><ScrollReveal><UserProfileSection /></ScrollReveal></div>
      <Separator />
      <ScrollReveal><div id="settings-language"><LanguageSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-timezone"><TimezoneSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-theme"><ThemeSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-models"><ModelPresetSection onPresetsChanged={() => setPresetsVersion(v => v + 1)} /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><EmbeddingImageConfigSection presetsVersion={presetsVersion} /></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-prompts"><PromptTemplatesSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><StickerManagementSection /></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-tokens"><TokenUsageSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><div id="settings-backup"><BackupManagementSection /></div></ScrollReveal>
      <Separator />
      <ScrollReveal><AdminPanelSection /></ScrollReveal>
      <LogoutSection />
      <VersionSection version={APP_VERSION} />
    </div>
      </div>
    </div>
    </AppLayout>
  );
}

function VersionSection({ version }: { version: string }) {
  const t = useTranslations("settings");

  return (
    <section className="pb-1">
      <p className="text-center text-xs text-muted-foreground">
        {t("version")} v{version}
      </p>
    </section>
  );
}

// ── User Profiles ────────────────────────────────────────────────

function UserProfileSection() {
  const t = useTranslations("settings");

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-medium">{t("userProfiles")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("userProfilesDesc")}
      </p>
      <Link href="/settings/profiles">
        <Button variant="outline">{t("manageProfiles")}</Button>
      </Link>
    </section>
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

function TimezoneSection() {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const timezoneOptions = useMemo(getTimezoneOptions, []);
  const defaultTimezone = "Asia/Shanghai";
  const [timezone, setTimezone] = useState(defaultTimezone);
  const [draftTimezone, setDraftTimezone] = useState(defaultTimezone);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const me = await api<{ timezone?: string }>("/v1/auth/me");
        if (cancelled) return;
        const currentTimezone = me.timezone || defaultTimezone;
        setTimezone(currentTimezone);
        setDraftTimezone(currentTimezone);
      } catch {
        if (cancelled) return;
        setMessage(t("timezoneLoadFailed"));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSaveTimezone() {
    if (!draftTimezone || draftTimezone === timezone) return;
    setSaving(true);
    setMessage("");
    try {
      await api("/v1/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ timezone: draftTimezone }),
      });
      setTimezone(draftTimezone);
      setMessage(t("timezoneSaved"));
    } catch (error) {
      if (error instanceof ApiError && error.status === 422) {
        setMessage(t("timezoneInvalid"));
      } else {
        setMessage(t("timezoneSaveFailed"));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("timezone")}</h2>
        <p className="text-sm text-muted-foreground">{t("timezoneDesc")}</p>
      </div>
      <div className="space-y-2">
        <Label htmlFor="timezone-input">{t("timezone")}</Label>
        <Input
          id="timezone-input"
          list="timezone-options"
          value={draftTimezone}
          disabled={loading || saving}
          onChange={(e) => setDraftTimezone(e.target.value)}
          placeholder={t("timezonePlaceholder")}
        />
        <datalist id="timezone-options">
          {timezoneOptions.map((tz) => (
            <option key={tz} value={tz} />
          ))}
        </datalist>
      </div>
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          onClick={handleSaveTimezone}
          disabled={loading || saving || draftTimezone === timezone}
        >
          {saving ? "..." : tc("save")}
        </Button>
        {message && (
          <p className="text-xs text-muted-foreground">{message}</p>
        )}
      </div>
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
  const [promptDialogOpen, setPromptDialogOpen] = useState(false);

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-medium">{t("promptTemplates")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("promptTemplatesDesc")}
      </p>
      <Button variant="outline" onClick={() => setPromptDialogOpen(true)}>
        {t("manageTemplates")}
      </Button>
      <PromptManagementDialog
        open={promptDialogOpen}
        onOpenChange={setPromptDialogOpen}
      />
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

// ── Embedding & Image Generation Config ──────────────────────────

function EmbeddingImageConfigSection({ presetsVersion }: { presetsVersion: number }) {
  const { profiles, loading: profilesLoading, refresh } = useModelProfiles();
  const { presets, loading: presetsLoading, error: presetsError, refresh: refreshPresets } = useModelPresets();
  const t = useTranslations("settings");

  useEffect(() => {
    if (presetsVersion > 0) refreshPresets();
  }, [presetsVersion, refreshPresets]);

  const loading = profilesLoading || presetsLoading;

  if (loading) {
    return (
      <section className="space-y-4">
        <div>
          <Skeleton className="h-5 w-32 mb-2" />
          <Skeleton className="h-4 w-64" />
        </div>
        <div className="space-y-3">
          {Array.from({ length: 2 }).map((_, i) => (
            <div key={i} className="rounded-xl border p-4 space-y-3">
              <Skeleton className="h-4 w-24" />
              <div className="flex gap-3">
                <Skeleton className="h-9 w-[200px]" />
                <Skeleton className="h-9 w-16" />
              </div>
            </div>
          ))}
        </div>
      </section>
    );
  }

  const profileMap = new Map(profiles.map((p) => [p.task_type, p]));

  const taskTypes = [
    { key: "embedding", label: t("taskTypes.embedding"), presetType: "embedding" },
    { key: "image_generation", label: t("taskTypes.image_generation"), presetType: "image_generation" },
    { key: "table_fill", label: t("taskTypes.table_fill"), presetType: "text" },
    { key: "vision", label: t("taskTypes.vision"), presetType: "text" },
    { key: "memory_query", label: t("taskTypes.memory_query"), presetType: "text" },
    { key: "memory_rerank", label: t("taskTypes.memory_rerank"), presetType: "rerank" },
  ];

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-medium">{t("modelAssignment")}</h2>
        <p className="text-sm text-muted-foreground">
          {t("modelAssignmentDesc")}
        </p>
      </div>

      {presets.length === 0 && (
        <p className="text-sm text-muted-foreground">{t("addPresetFirst")}</p>
      )}

      {presetsError && (
        <p className="text-xs text-destructive">{presetsError}</p>
      )}

      <div className="space-y-2">
        {taskTypes.map((tt) => (
          <EmbeddingImageTaskRow
            key={tt.key}
            taskType={tt.key}
            label={tt.label}
            current={profileMap.get(tt.key) ?? null}
            presets={filterPresetsByType(presets, tt.presetType as "text" | "embedding" | "image_generation")}
            onSaved={refresh}
          />
        ))}
      </div>
    </section>
  );
}

function EmbeddingImageTaskRow({
  taskType,
  label,
  current,
  presets,
  onSaved,
}: {
  taskType: string;
  label: string;
  current: { provider: string; model: string; config?: Record<string, unknown> | null } | null;
  presets: ModelPreset[];
  onSaved: () => void;
}) {
  const currentPresetId = (current?.config?.model_preset_id as string) ?? "";
  const [selectedPresetId, setSelectedPresetId] = useState(currentPresetId);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  const dirty = selectedPresetId !== currentPresetId;
  const selectedPreset = presets.find((p) => p.id === selectedPresetId);

  async function handleSave() {
    if (!selectedPreset) return;
    setError("");
    setSaving(true);
    try {
      await api(`/v1/settings/models/${taskType}`, {
        method: "PATCH",
        body: JSON.stringify({
          provider: selectedPreset.provider,
          model: selectedPreset.model_name,
          config: { model_preset_id: selectedPreset.id },
        }),
      });
      onSaved();
    } catch {
      setError(tc("saveFailed"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="gap-0 py-0">
      <CardHeader className="pt-3 pb-1 px-4">
        <CardTitle className="text-sm">{label}</CardTitle>
        {current && (
          <CardDescription className="text-xs">
            {t("current")}: {current.provider} / {current.model}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="px-4 pb-3">
        <div className="flex flex-col sm:flex-row sm:items-end gap-2">
          <div className="flex-1 space-y-1">
            <Label className="text-xs">{t("selectPreset")}</Label>
            <Select value={selectedPresetId} onValueChange={setSelectedPresetId}>
              <SelectTrigger>
                <SelectValue placeholder={tc("select")} />
              </SelectTrigger>
              <SelectContent>
                {presets.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.name} ({PROVIDERS.find((pp) => pp.key === p.provider)?.label ?? p.provider} / {p.model_name})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button size="sm" onClick={handleSave} disabled={saving || !dirty || !selectedPresetId}>
            {saving ? "..." : tc("save")}
          </Button>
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
  const tc = useTranslations("common");
  const [confirmAction, setConfirmAction] = useState<{ type: "restore" | "import"; filename?: string } | null>(null);
  const pendingImportRef = useRef<File | null>(null);

  async function handleRestore(filename: string) {
    setConfirmAction({ type: "restore", filename });
  }

  async function handleExport() {
    setBusy(true);
    setActionMsg("");
    try {
      const result = await startExport();
      setActionMsg(t("exportStarted", { jobId: result.job_id }));
    } catch {
      setActionMsg(t("exportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function handleImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    pendingImportRef.current = file;
    setConfirmAction({ type: "import" });
    e.target.value = "";
  }

  async function handleConfirm() {
    if (!confirmAction) return;
    setBusy(true);
    setActionMsg("");
    setConfirmAction(null);
    try {
      if (confirmAction.type === "restore" && confirmAction.filename) {
        const result = await restore(confirmAction.filename);
        setActionMsg(result.message);
        refresh();
      } else if (confirmAction.type === "import" && pendingImportRef.current) {
        const result = await importData(pendingImportRef.current);
        setActionMsg(result.message);
        refresh();
        pendingImportRef.current = null;
      }
    } catch {
      setActionMsg(
        confirmAction.type === "restore"
          ? t("restoreFailed")
          : t("importFailed"),
      );
    } finally {
      setBusy(false);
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
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="rounded-xl border px-4 py-3 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Skeleton className="h-4 w-24" />
                <Skeleton className="h-5 w-16 rounded-full" />
              </div>
              <Skeleton className="h-8 w-16" />
            </div>
          ))}
        </div>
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

      <AlertDialog open={!!confirmAction} onOpenChange={(open) => { if (!open) setConfirmAction(null); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {confirmAction?.type === "restore"
                ? t("restoreConfirm", { filename: confirmAction.filename ?? "" })
                : t("importConfirm")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction onClick={handleConfirm}>{tc("confirm")}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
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

// ── Admin Panel Link ─────────────────────────────────────────────

function AdminPanelSection() {
  const router = useRouter();
  const t = useTranslations("admin");

  if (getUserRole() !== "admin") return null;

  return (
    <>
      <Separator />
      <section className="pb-2">
        <button
          onClick={() => router.push("/admin")}
          className="flex w-full items-center gap-3 rounded-xl border border-border/50 bg-card/50 backdrop-blur-sm px-4 py-3 text-left transition-colors hover:bg-accent"
        >
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-primary/10 shrink-0">
            <Shield className="size-4 text-primary" />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium">{t("title")}</p>
            <p className="text-xs text-muted-foreground">{t("dashboard")}</p>
          </div>
          <ChevronRight className="size-4 text-muted-foreground shrink-0" />
        </button>
      </section>
    </>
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
