"use client";

import { BrainCircuit, Database, KeyRound, ListFilter, RefreshCw, ServerCog } from "lucide-react";
import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  type HindsightModelDisplayConfig,
  useAdminHindsightConfig,
} from "@/hooks/use-admin-hindsight-config";
import { isHindsightHealthy } from "@/lib/hindsight-health";

const MODEL_ROWS = [
  { key: "llm", label: "hindsightLlm", icon: BrainCircuit },
  { key: "embeddings", label: "hindsightEmbeddings", icon: Database },
  { key: "reranker", label: "hindsightReranker", icon: ListFilter },
] as const;

const CREDENTIAL_LABEL_KEYS = {
  configured: "hindsightCredentialConfigured",
  missing: "hindsightCredentialMissing",
} as const;

export function HindsightEnvironmentSection() {
  const t = useTranslations("admin.modelPresets");
  const tLog = useTranslations("admin.logTable");
  const { config, loading, error, refresh } = useAdminHindsightConfig();
  const healthy = isHindsightHealthy(config?.runtime_status);

  return (
    <section aria-labelledby="hindsight-environment-title" className="border-y border-border/70 py-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <ServerCog className="size-4 text-muted-foreground" aria-hidden="true" />
            <h2 id="hindsight-environment-title" className="text-base font-semibold">
              {t("hindsightTitle")}
            </h2>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{t("hindsightEnvironmentOnly")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {config ? (
            <>
              <Badge variant={healthy ? "secondary" : "destructive"}>
                {healthy
                  ? t("hindsightHealthy")
                  : config.runtime_status?.trim() || tLog("friendly.unknown")}
              </Badge>
              <Badge variant="outline">v{config.version}</Badge>
              {config.changes_require_restart ? <Badge variant="outline">{t("hindsightRestartRequired")}</Badge> : null}
            </>
          ) : null}
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => void refresh()}
            disabled={loading}
            aria-label={t("hindsightRefresh")}
            title={t("hindsightRefresh")}
          >
            <RefreshCw className={loading ? "size-4 animate-spin" : "size-4"} />
          </Button>
        </div>
      </div>

      {error ? (
        <div role="alert" className="mb-4 border-l-2 border-destructive px-3 py-2 text-sm text-destructive">
          <span className="font-medium">{t("hindsightLoadFailed")}</span>
          <span className="ml-2 break-words">{error}</span>
        </div>
      ) : null}

      {loading && !config ? (
        <div className="space-y-3" aria-label={t("hindsightLoading")}>
          {MODEL_ROWS.map(({ key }) => <Skeleton key={key} className="h-20 w-full" />)}
        </div>
      ) : config ? (
        <div role="list" aria-label={t("hindsightConfigList")} className="divide-y divide-border/70 border-y border-border/70">
          {MODEL_ROWS.map(({ key, label, icon: Icon }) => (
            <ModelConfigRow
              key={key}
              label={t(label)}
              value={config[key]}
              credentialLabel={t(CREDENTIAL_LABEL_KEYS[config[key].credential_status])}
              defaultEndpointLabel={t("hindsightProviderDefault")}
              disabledLabel={t("hindsightDisabled")}
              icon={<Icon className="size-4" aria-hidden="true" />}
            />
          ))}
        </div>
      ) : null}

      {config ? (
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
          <span>{t("hindsightSource")}: ENV</span>
          <span>{t("hindsightExtractionErrors")}: {config.fail_on_extraction_errors ? t("hindsightStrongFail") : t("hindsightDisabled")}</span>
        </div>
      ) : null}
    </section>
  );
}

function ModelConfigRow({
  label,
  value,
  credentialLabel,
  defaultEndpointLabel,
  disabledLabel,
  icon,
}: {
  label: string;
  value: HindsightModelDisplayConfig;
  credentialLabel: string;
  defaultEndpointLabel: string;
  disabledLabel: string;
  icon: React.ReactNode;
}) {
  return (
    <div role="listitem" className="grid min-w-0 gap-3 py-3 sm:grid-cols-[10rem_minmax(0,1fr)_minmax(0,1fr)] sm:items-center">
      <div className="flex min-w-0 items-center gap-2 text-sm font-medium">
        <span className="text-muted-foreground">{icon}</span>
        <span>{label}</span>
        {!value.enabled ? <Badge variant="outline">{disabledLabel}</Badge> : null}
      </div>
      <div className="min-w-0">
        <p className="truncate text-sm">{value.provider}</p>
        <p className="truncate text-xs text-muted-foreground" title={value.model ?? undefined}>
          {value.model ?? "-"}
        </p>
      </div>
      <div className="min-w-0 text-xs text-muted-foreground">
        <p className="truncate" title={value.base_url ?? undefined}>{value.base_url ?? defaultEndpointLabel}</p>
        <p className="mt-1 flex items-center gap-1.5"><KeyRound className="size-3.5" aria-hidden="true" />{credentialLabel}</p>
      </div>
    </div>
  );
}
