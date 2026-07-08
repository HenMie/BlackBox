"use client";

import { useEffect, useId, useState, useMemo, useRef, type ReactNode, type Ref } from "react";
import { useTranslations } from "next-intl";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Code, Search, X, ChevronRight, ArrowLeft, Check } from "lucide-react";
import { usePromptVariables, type VariableNamespace, type Variable, type VariableParameter } from "@/hooks/use-prompt-variables";

interface VariablePickerProps {
  scope: string;
  targetTitle?: string;
  onInsert: (variable: string) => void;
}

interface VariablePickerContentProps extends Omit<VariablePickerProps, "scope"> {
  namespaces: VariableNamespace[];
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

const PICKER_MAX_HEIGHT_CSS = "min(var(--radix-popover-content-available-height, 400px), 320px)";

function VariablePicker({ scope, targetTitle, onInsert }: VariablePickerProps) {
  const { namespaces, loading, error, refresh } = usePromptVariables(scope);

  return (
    <VariablePickerContent
      key={scope}
      targetTitle={targetTitle}
      onInsert={onInsert}
      namespaces={namespaces}
      loading={loading}
      error={error}
      refresh={refresh}
    />
  );
}

function VariablePickerContent({
  targetTitle,
  onInsert,
  namespaces,
  loading,
  error,
  refresh,
}: VariablePickerContentProps) {
  const t = useTranslations();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [expandedNs, setExpandedNs] = useState<Set<string>>(new Set());
  const [configuring, setConfiguring] = useState<Variable | null>(null);
  const [paramValues, setParamValues] = useState<Record<string, string>>({});
  const searchInputRef = useRef<HTMLInputElement>(null);
  const focusSearchAfterBackRef = useRef(false);
  const loadErrorTitleId = useId();
  const loadErrorDetailId = useId();
  const trimmedSearch = search.trim();
  const isSearching = trimmedSearch.length > 0;
  const showClearSearch = search.length > 0;
  const triggerLabel = targetTitle
    ? t("variables.insertForBlock", { title: targetTitle })
    : t("variables.insert");
  const triggerVisibleLabel = targetTitle
    ? t("variables.insertIntoBlockShort", { title: targetTitle })
    : t("variables.insert");
  const searchLabel = targetTitle
    ? t("variables.searchForBlock", { title: targetTitle })
    : t("variables.search");
  const emptyCatalogDescription = targetTitle
    ? t("variables.emptyCatalogForBlock", { title: targetTitle })
    : t("variables.emptyCatalog");
  const noResultsDescription = trimmedSearch
    ? targetTitle
      ? t("variables.noResultsForBlock", {
          query: trimmedSearch,
          title: targetTitle,
        })
      : t("variables.noResultsFor", { query: trimmedSearch })
    : emptyCatalogDescription;
  const clearSearchLabel = trimmedSearch
    ? targetTitle
      ? t("variables.clearSearchForBlock", {
          query: trimmedSearch,
          title: targetTitle,
        })
      : t("variables.clearSearchForQuery", { query: trimmedSearch })
    : t("variables.clearSearch");
  const visibleVariableKeys = useMemo(
    () =>
      new Set(
        namespaces.flatMap((namespace) =>
          namespace.variables.map((variable) => variable.full_key),
        ),
      ),
    [namespaces],
  );
  const activeConfiguring =
    configuring && visibleVariableKeys.has(configuring.full_key)
      ? configuring
      : null;

  useEffect(() => {
    if (activeConfiguring || !focusSearchAfterBackRef.current) return;
    focusSearchAfterBackRef.current = false;
    searchInputRef.current?.focus();
  }, [activeConfiguring]);

  const filteredNamespaces = useMemo(() => {
    if (!trimmedSearch) return namespaces;
    const q = trimmedSearch.toLowerCase();
    return namespaces
      .map((ns) => ({
        ...ns,
        variables: ns.variables.filter(
          (v) =>
            v.full_key.toLowerCase().includes(q) ||
            t(v.description_key).toLowerCase().includes(q)
        ),
      }))
      .filter((ns) => ns.variables.length > 0);
  }, [namespaces, trimmedSearch, t]);

  const toggleNs = (ns: string) => {
    setExpandedNs((prev) => {
      const next = new Set(prev);
      if (next.has(ns)) next.delete(ns);
      else next.add(ns);
      return next;
    });
  };

  const handleVariableClick = (v: Variable) => {
    if (v.parameters && v.parameters.length > 0) {
      // Show parameter configuration
      const defaults: Record<string, string> = {};
      for (const p of v.parameters) {
        defaults[p.name] = p.default;
      }
      setParamValues(defaults);
      setConfiguring(v);
    } else {
      // Direct insert
      onInsert(v.full_key);
      setOpen(false);
      setSearch("");
    }
  };

  const handleParamInsert = () => {
    if (!activeConfiguring) return;

    const params = activeConfiguring.parameters!;
    // Always include parameters so the intent is explicit
    const parts = params.map((p) => {
      const val = paramValues[p.name] ?? p.default;
      return `${p.name}=${val}`;
    });
    const suffix = `(${parts.join(",")})`;
    onInsert(`${activeConfiguring.full_key}${suffix}`);
    setConfiguring(null);
    setParamValues({});
    setOpen(false);
    setSearch("");
  };

  const handleBack = () => {
    focusSearchAfterBackRef.current = true;
    setConfiguring(null);
    setParamValues({});
  };

  const handleClearSearch = () => {
    setSearch("");
    searchInputRef.current?.focus();
  };

  return (
    <Popover open={open} onOpenChange={(v) => { setOpen(v); if (!v) { setConfiguring(null); setParamValues({}); setSearch(""); } }}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className="h-6 max-w-[12rem] min-w-0 gap-1 px-2 text-xs"
          aria-label={triggerLabel}
          title={triggerLabel}
        >
          <Code className="size-3 shrink-0" aria-hidden="true" />
          <span className="min-w-0 truncate">{triggerVisibleLabel}</span>
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-80 p-0 flex flex-col overflow-hidden"
        align="end"
        side="bottom"
        sideOffset={4}
        collisionPadding={8}
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          searchInputRef.current?.focus();
        }}
        style={{ maxHeight: PICKER_MAX_HEIGHT_CSS }}
      >
        {activeConfiguring ? (
          <ParamConfigPanel
            variable={activeConfiguring}
            paramValues={paramValues}
            onParamChange={(name, value) => setParamValues((prev) => ({ ...prev, [name]: value }))}
            onInsert={handleParamInsert}
            onBack={handleBack}
            targetTitle={targetTitle}
            t={t}
          />
        ) : (
          <>
            {/* Search */}
            <div className="p-2 border-b shrink-0">
              <div className="relative">
                <Search className="absolute left-2 top-1/2 -translate-y-1/2 size-3.5 text-muted-foreground" />
                <Input
                  ref={searchInputRef}
                  aria-label={searchLabel}
                  title={searchLabel}
                  placeholder={t("variables.search")}
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="h-7 pl-7 pr-7 text-xs"
                />
                {showClearSearch ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    onClick={handleClearSearch}
                    aria-label={clearSearchLabel}
                    title={clearSearchLabel}
                    className="absolute right-1 top-1/2 size-5 -translate-y-1/2 rounded-sm"
                  >
                    <X className="size-3" />
                  </Button>
                ) : null}
              </div>
            </div>

            {/* Variable list */}
            <div
              className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
              style={{ maxHeight: "calc(min(var(--radix-popover-content-available-height, 400px), 320px) - 48px)" }}
              onWheel={(e) => e.stopPropagation()}
            >
              {loading && namespaces.length === 0 ? (
                <VariablePickerStatus
                  title={t("variables.loading")}
                  description={t("variables.loadingDescription")}
                  busy
                />
              ) : error && namespaces.length === 0 ? (
                <div
                  role="alert"
                  aria-labelledby={loadErrorTitleId}
                  aria-describedby={loadErrorDetailId}
                  className="space-y-2 p-4 text-xs"
                >
                  <p id={loadErrorTitleId} className="sr-only">
                    {t("variables.loadFailed")}
                  </p>
                  <p id={loadErrorDetailId} className="text-destructive">{error}</p>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={refresh}
                    aria-label={t("variables.retryLoad")}
                    title={t("variables.retryLoad")}
                    className="h-7 text-xs"
                  >
                    {t("variables.retryLoad")}
                  </Button>
                </div>
              ) : filteredNamespaces.length === 0 ? (
                <VariablePickerStatus
                  title={t("variables.noResults")}
                  description={noResultsDescription}
                />
              ) : (
                <div className="p-1">
                  {error ? (
                    <div
                      role="alert"
                      aria-labelledby={loadErrorTitleId}
                      aria-describedby={loadErrorDetailId}
                      className="mb-1 flex flex-col gap-2 rounded-md border border-destructive/30 bg-destructive/5 px-2 py-2 text-xs"
                    >
                      <p id={loadErrorTitleId} className="sr-only">
                        {t("variables.loadFailed")}
                      </p>
                      <p id={loadErrorDetailId} className="text-destructive">{error}</p>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={refresh}
                        aria-label={t("variables.retryLoad")}
                        title={t("variables.retryLoad")}
                        className="h-7 w-fit text-xs"
                      >
                        {t("variables.retryLoad")}
                      </Button>
                    </div>
                  ) : null}
                  {loading ? (
                    <VariablePickerStatus
                      title={t("variables.loading")}
                      description={t("variables.refreshingDescription")}
                      busy
                      compact
                    />
                  ) : null}
                  {filteredNamespaces.map((ns) => (
                    <NamespaceGroup
                      key={ns.namespace}
                      ns={ns}
                      expanded={
                        isSearching || expandedNs.has(ns.namespace)
                      }
                      searching={isSearching}
                      onToggle={() => toggleNs(ns.namespace)}
                      onInsert={handleVariableClick}
                      targetTitle={targetTitle}
                      t={t}
                    />
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </PopoverContent>
    </Popover>
  );
}

function VariablePickerStatus({
  title,
  description,
  action,
  busy = false,
  compact = false,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  busy?: boolean;
  compact?: boolean;
}) {
  const titleId = useId();
  const descriptionId = useId();

  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy={busy ? "true" : undefined}
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      className={
        compact
          ? "space-y-0.5 px-2 py-1.5 text-xs"
          : "space-y-1 p-4 text-center text-xs"
      }
    >
      <p id={titleId} className="font-medium text-foreground">
        {title}
      </p>
      <p id={descriptionId} className="text-muted-foreground">
        {description}
      </p>
      {action ? <div className="pt-1">{action}</div> : null}
    </div>
  );
}

function ParamConfigPanel({
  variable,
  paramValues,
  onParamChange,
  onInsert,
  onBack,
  targetTitle,
  t,
}: {
  variable: Variable;
  paramValues: Record<string, string>;
  onParamChange: (name: string, value: string) => void;
  onInsert: () => void;
  onBack: () => void;
  targetTitle?: string;
  t: ReturnType<typeof useTranslations>;
}) {
  const params = variable.parameters!;
  const firstParamInputRef = useRef<HTMLInputElement>(null);
  const previewId = useId();

  useEffect(() => {
    firstParamInputRef.current?.focus();
  }, [variable.full_key]);

  // Build preview string — always show all parameters
  const parts = params.map((p) => {
    const val = paramValues[p.name] ?? p.default;
    return `${p.name}=${val}`;
  });
  const suffix = `(${parts.join(",")})`;
  const baseToken = `{{${variable.full_key}}}`;
  const preview = `{{${variable.full_key}${suffix}}}`;
  const insertConfiguredLabel = targetTitle
    ? t("variables.insertConfiguredVariableForBlock", {
        key: variable.full_key,
        title: targetTitle,
      })
    : t("variables.insertConfiguredVariableFor", {
        key: variable.full_key,
      });
  const previewLabel = targetTitle
    ? t("variables.configuredPreviewForBlock", {
        key: variable.full_key,
        preview,
        title: targetTitle,
      })
    : t("variables.configuredPreviewForVariable", {
        key: variable.full_key,
        preview,
      });
  const backLabel = targetTitle
    ? t("variables.backToVariablesForBlock", {
        key: variable.full_key,
        title: targetTitle,
      })
    : t("variables.backToVariablesForVariable", {
        key: variable.full_key,
      });

  return (
    <div
      className="p-3 space-y-3 overflow-y-auto overscroll-contain"
      style={{ maxHeight: PICKER_MAX_HEIGHT_CSS }}
      onWheel={(e) => e.stopPropagation()}
    >
      {/* Header */}
      <div className="flex min-w-0 items-center gap-2">
        <Button
          type="button"
          variant="ghost"
          size="icon-xs"
          onClick={onBack}
          aria-label={backLabel}
          title={backLabel}
          className="-ml-1 shrink-0"
        >
          <ArrowLeft className="size-3.5" />
        </Button>
        <code
          className="min-w-0 flex-1 truncate rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[11px] text-primary"
          title={baseToken}
        >
          {baseToken}
        </code>
      </div>
      <p className="text-[11px] text-muted-foreground">
        {t(variable.description_key)}
      </p>

      {/* Parameter fields */}
      <div className="space-y-2">
        {params.map((p, index) => (
          <ParamField
            key={p.name}
            param={p}
            variableKey={variable.full_key}
            value={paramValues[p.name] ?? p.default}
            onChange={(val) => onParamChange(p.name, val)}
            targetTitle={targetTitle}
            inputRef={index === 0 ? firstParamInputRef : undefined}
            t={t}
          />
        ))}
      </div>

      {/* Preview + Insert */}
      <div className="space-y-2 pt-1 border-t">
        <code
          id={previewId}
          aria-label={previewLabel}
          title={previewLabel}
          className="block text-[10px] font-mono text-muted-foreground break-all"
        >
          {preview}
        </code>
        <Button
          size="sm"
          className="w-full h-7 text-xs"
          onClick={onInsert}
          aria-label={insertConfiguredLabel}
          aria-describedby={previewId}
          title={insertConfiguredLabel}
        >
          <Check className="size-3 mr-1" />
          {t("variables.insert")}
        </Button>
      </div>
    </div>
  );
}

function ParamField({
  param,
  variableKey,
  value,
  onChange,
  targetTitle,
  inputRef,
  t,
}: {
  param: VariableParameter;
  variableKey: string;
  value: string;
  onChange: (val: string) => void;
  targetTitle?: string;
  inputRef?: Ref<HTMLInputElement>;
  t: ReturnType<typeof useTranslations>;
}) {
  const inputId = useId();
  const paramLabel = targetTitle
    ? t("variables.parameterForBlock", {
        key: variableKey,
        param: param.name,
        title: targetTitle,
      })
    : t("variables.parameterForVariable", {
        key: variableKey,
        param: param.name,
      });

  return (
    <div className="space-y-1">
      <Label htmlFor={inputId} className="text-[11px] text-muted-foreground">
        {t(param.description_key)}
      </Label>
      <Input
        ref={inputRef}
        id={inputId}
        aria-label={paramLabel}
        title={paramLabel}
        className="h-7 text-xs"
        type={param.type === "int" ? "number" : "text"}
        min={param.min_value ?? undefined}
        max={param.max_value ?? undefined}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={param.default}
      />
    </div>
  );
}

function NamespaceGroup({
  ns,
  expanded,
  searching,
  onToggle,
  onInsert,
  targetTitle,
  t,
}: {
  ns: VariableNamespace;
  expanded: boolean;
  searching: boolean;
  onToggle: () => void;
  onInsert: (v: Variable) => void;
  targetTitle?: string;
  t: ReturnType<typeof useTranslations>;
}) {
  const namespaceLabel = t(ns.description_key);
  const searchResultsLabel = targetTitle
    ? t("variables.searchNamespaceResultsForBlock", {
        namespace: namespaceLabel,
        count: ns.variables.length,
        title: targetTitle,
      })
    : t("variables.searchNamespaceResults", {
        namespace: namespaceLabel,
        count: ns.variables.length,
      });
  const toggleLabel = targetTitle
    ? t(
        expanded
          ? "variables.collapseNamespaceForBlock"
          : "variables.expandNamespaceForBlock",
        {
          namespace: namespaceLabel,
          count: ns.variables.length,
          title: targetTitle,
        },
      )
    : t(expanded ? "variables.collapseNamespace" : "variables.expandNamespace", {
        namespace: namespaceLabel,
        count: ns.variables.length,
      });
  const formatParameterCount = (count: number) =>
    t(count === 1 ? "variables.parameterCountOne" : "variables.parameterCountMany", {
      count,
    });

  return (
    <div className="mb-0.5">
      {searching ? (
        <div
          role="heading"
          aria-level={3}
          aria-label={searchResultsLabel}
          title={searchResultsLabel}
          className="flex items-center gap-1.5 w-full px-2 py-1.5 text-xs font-medium text-muted-foreground rounded-sm"
        >
          <Search className="size-3" />
          <span>{namespaceLabel}</span>
          <Badge variant="secondary" className="ml-auto h-4 px-1 text-[10px]">
            {ns.variables.length}
          </Badge>
        </div>
      ) : (
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={expanded}
          aria-label={toggleLabel}
          title={toggleLabel}
          className="flex items-center gap-1.5 w-full px-2 py-1.5 text-xs font-medium text-muted-foreground hover:text-foreground hover:bg-accent/50 rounded-sm transition-colors"
        >
          <ChevronRight
            className={`size-3 transition-transform ${expanded ? "rotate-90" : ""}`}
          />
          <span>{namespaceLabel}</span>
          <Badge variant="secondary" className="ml-auto h-4 px-1 text-[10px]">
            {ns.variables.length}
          </Badge>
        </button>
      )}

      {expanded && (
        <div className="ml-3 border-l pl-1">
          {ns.variables.map((v) => {
            const parameterCount = v.parameters?.length ?? 0;
            const hasParameters = parameterCount > 0;
            const parameterCountLabel = hasParameters
              ? formatParameterCount(parameterCount)
              : null;
            const variableToken = `{{${v.full_key}}}`;
            const variableDescription = t(v.description_key);
            let actionLabel: string;
            if (targetTitle) {
              actionLabel = hasParameters
                ? t("variables.configureVariableForBlock", {
                    key: v.full_key,
                    title: targetTitle,
                  })
                : t("variables.insertVariableForBlock", {
                    key: v.full_key,
                    title: targetTitle,
                  });
            } else {
              actionLabel = hasParameters
                ? t("variables.configureVariableFor", { key: v.full_key })
                : t("variables.insertVariableFor", { key: v.full_key });
            }

            return (
              <button
                type="button"
                key={v.full_key}
                onClick={() => onInsert(v)}
                aria-label={actionLabel}
                title={actionLabel}
                className="flex items-start gap-2 w-full px-2 py-1.5 text-left hover:bg-accent/50 rounded-sm transition-colors group min-w-0 overflow-hidden"
              >
                <code
                  className="max-w-[60%] shrink-0 truncate rounded bg-primary/10 px-1 py-0.5 font-mono text-[11px] text-primary"
                  title={variableToken}
                >
                  {variableToken}
                </code>
                <span
                  className="min-w-0 truncate pt-0.5 text-[11px] leading-tight text-muted-foreground group-hover:text-foreground"
                  title={variableDescription}
                >
                  {variableDescription}
                </span>
                {parameterCountLabel ? (
                  <Badge
                    variant="outline"
                    className="ml-auto h-4 px-1 text-[9px] shrink-0"
                    title={parameterCountLabel}
                  >
                    {parameterCountLabel}
                  </Badge>
                ) : null}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export { VariablePicker };
