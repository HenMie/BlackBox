import type { AdminAuditLog } from "@/hooks/use-admin";

type AnyRecord = Record<string, unknown>;

type ChangeRecord = {
  from?: string;
  to?: string;
  updated?: boolean;
};

const CURRENT_TASK_TYPES = new Set([
  "main_chat",
  "diary",
  "moment",
  "image_generation",
  "vision",
]);

export type AuditDisplayOptions = {
  labels: {
    targetModelProvider?: string;
    targetModelPreset: string;
    targetModelTaskDefault: string;
    targetUser: string;
    targetErrorLog?: string;
    targetGeneric: string;
    role: string;
    status: string;
    username?: string;
    revokedSessions?: string;
    level?: string;
    source?: string;
    path?: string;
    statusCode?: string;
    requestId?: string;
    name: string;
    provider: string;
    adapter?: string;
    baseUrl: string;
    model: string;
    type: string;
    apiKey: string;
    taskType: string;
    publicRegistration: string;
    catalogSyncInterval?: string;
    updated: string;
    unknown: string;
  };
  joiner?: string;
  mapRole?: (value: string) => string;
  mapStatus?: (value: string) => string;
  mapPresetType?: (value: string) => string;
  mapTaskType?: (value: string) => string;
};

function asRecord(value: unknown): AnyRecord | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return null;
  }
  return value as AnyRecord;
}

function asString(value: unknown): string | null {
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed ? trimmed : null;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  return null;
}

function capitalizeWord(value: string): string {
  if (!value) {
    return value;
  }
  return value[0].toUpperCase() + value.slice(1);
}

function parseChange(detail: AnyRecord | null, key: string): ChangeRecord | null {
  if (!detail) {
    return null;
  }

  const nested = asRecord(detail[key]);
  if (!nested) {
    return null;
  }

  const from = asString(nested.from);
  const to = asString(nested.to);
  const updated = nested.updated === true;

  if (!from && !to && !updated) {
    return null;
  }

  return { from: from ?? undefined, to: to ?? undefined, updated };
}

function shortId(id: string | null): string | null {
  if (!id) {
    return null;
  }
  return id.length > 12 ? `${id.slice(0, 8)}...` : id;
}

function displayRole(value: string | undefined, options: AuditDisplayOptions): string {
  if (!value) {
    return options.labels.unknown;
  }
  return options.mapRole?.(value) ?? value;
}

function displayStatus(value: string | undefined, options: AuditDisplayOptions): string {
  if (!value) {
    return options.labels.unknown;
  }
  return options.mapStatus?.(value) ?? value;
}

function displayPresetType(value: string | undefined, options: AuditDisplayOptions): string {
  if (!value) {
    return options.labels.unknown;
  }
  return options.mapPresetType?.(value) ?? value;
}

function displayTaskType(value: string | undefined, options: AuditDisplayOptions): string {
  if (!value) {
    return options.labels.unknown;
  }
  return options.mapTaskType?.(value) ?? value;
}

export function formatTaskTypeLabel(
  value: string,
  translate: (key: string) => string,
): string {
  return CURRENT_TASK_TYPES.has(value) ? translate(value) : value;
}

function modelPresetName(detail: AnyRecord | null): string | null {
  const directName = asString(detail?.name) ?? asString(detail?.display_name);
  if (directName) {
    return directName;
  }
  return parseChange(detail, "name")?.to ?? null;
}

function modelPresetProvider(detail: AnyRecord | null): string | null {
  const directProvider = asString(detail?.provider) ?? asString(detail?.provider_key);
  if (directProvider) {
    return directProvider;
  }
  return parseChange(detail, "provider")?.to ?? null;
}

function modelPresetModel(detail: AnyRecord | null): string | null {
  const directModel = asString(detail?.model_name);
  if (directModel) {
    return directModel;
  }
  return parseChange(detail, "model_name")?.to ?? null;
}

function formatChange(
  label: string,
  change: ChangeRecord,
  options: AuditDisplayOptions,
  mapValue?: (value: string | undefined, options: AuditDisplayOptions) => string,
): string | null {
  if (change.updated) {
    return `${label}: ${options.labels.updated}`;
  }

  if (change.from || change.to) {
    const from = mapValue ? mapValue(change.from, options) : (change.from ?? options.labels.unknown);
    const to = mapValue ? mapValue(change.to, options) : (change.to ?? options.labels.unknown);
    return `${label}: ${from} -> ${to}`;
  }

  return null;
}

export function normalizeAuditActionKey(action: string): string {
  return action.replaceAll(".", "_");
}

export function formatAuditActionLabel(
  action: string,
  actionMessages?: Record<string, unknown> | null,
): string {
  const key = normalizeAuditActionKey(action);
  const translated = asString(actionMessages?.[key]);
  if (translated) {
    return translated;
  }

  return action
    .split(".")
    .map((part) => part.split("_").map(capitalizeWord).join(" "))
    .join(" · ");
}

export function formatAuditTarget(log: AdminAuditLog, options: AuditDisplayOptions): string {
  const detail = asRecord(log.detail);

  if (log.action.startsWith("model_provider.")) {
    const displayName = asString(detail?.display_name);
    const providerKey = asString(detail?.provider_key);
    if (displayName && providerKey) {
      return `${displayName} (${providerKey})`;
    }
    if (displayName) return displayName;
    if (providerKey) return providerKey;
    return `${options.labels.targetModelProvider ?? options.labels.provider} #${shortId(log.target_id) ?? options.labels.unknown}`;
  }

  if (log.action.startsWith("model_preset.") || log.action.startsWith("model_entry.")) {
    const name = modelPresetName(detail);
    const modelName = modelPresetModel(detail);

    if (name && modelName) {
      return `${name} (${modelName})`;
    }
    if (name) {
      return name;
    }
    if (modelName) {
      return modelName;
    }

    return `${options.labels.targetModelPreset} #${shortId(log.target_id) ?? options.labels.unknown}`;
  }

  if (log.action.startsWith("model_task_default.")) {
    const taskType = asString(detail?.task_type) ?? log.target_id;
    return `${options.labels.targetModelTaskDefault} ${displayTaskType(taskType ?? undefined, options)}`;
  }

  if (log.action.startsWith("user.")) {
    const email = asString(detail?.email);
    if (email) {
      return email;
    }

    return `${options.labels.targetUser} #${shortId(log.target_id) ?? options.labels.unknown}`;
  }

  if (log.action === "error_log.delete") {
    return `${options.labels.targetErrorLog ?? "Error Log"} #${shortId(log.target_id) ?? options.labels.unknown}`;
  }

  return `${options.labels.targetGeneric} #${shortId(log.target_id) ?? options.labels.unknown}`;
}

export function formatAuditDetail(log: AdminAuditLog, options: AuditDisplayOptions): string {
  const detail = asRecord(log.detail);
  if (!detail) {
    return options.labels.unknown;
  }

  const joiner = options.joiner ?? " | ";

  if (
    log.action === "user.role_change" ||
    log.action === "user.status_change" ||
    log.action === "user.update"
  ) {
    const changes: string[] = [];

    const roleChange = parseChange(detail, "role");
    if (roleChange) {
      const text = formatChange(options.labels.role, roleChange, options, displayRole);
      if (text) changes.push(text);
    }

    const statusChange = parseChange(detail, "status");
    if (statusChange) {
      const text = formatChange(options.labels.status, statusChange, options, displayStatus);
      if (text) changes.push(text);
    }

    const usernameChange = parseChange(detail, "username");
    if (usernameChange) {
      const text = formatChange(
        options.labels.username ?? options.labels.name,
        usernameChange,
        options,
      );
      if (text) changes.push(text);
    }

    return changes.length > 0 ? changes.join(joiner) : options.labels.unknown;
  }

  if (log.action === "user.password_reset") {
    const email = asString(detail.email);
    return email ? `${options.labels.targetUser}: ${email}` : options.labels.updated;
  }

  if (log.action === "user.revoke_sessions") {
    const email = asString(detail.email);
    const revokedCount = asString(detail.revoked_count);
    const parts = [
      email ? `${options.labels.targetUser}: ${email}` : null,
      revokedCount ? `${options.labels.revokedSessions ?? "Revoked sessions"}: ${revokedCount}` : null,
    ].filter(Boolean) as string[];
    return parts.length > 0 ? parts.join(joiner) : options.labels.updated;
  }

  if (log.action === "error_log.delete") {
    const level = asString(detail.level);
    const source = asString(detail.source);
    const statusCode = asString(detail.status_code);
    const path = asString(detail.path);
    const requestId = asString(detail.request_id);
    const parts = [
      level ? `${options.labels.level ?? "Level"}: ${level}` : null,
      source ? `${options.labels.source ?? "Source"}: ${source}` : null,
      statusCode ? `${options.labels.statusCode ?? "Status"}: ${statusCode}` : null,
      path ? `${options.labels.path ?? "Path"}: ${path}` : null,
      requestId ? `${options.labels.requestId ?? "Request ID"}: ${requestId}` : null,
    ].filter(Boolean) as string[];
    return parts.length > 0 ? parts.join(joiner) : options.labels.unknown;
  }

  if (log.action === "user.create" || log.action === "user.delete") {
    const role = asString(detail.role);
    return `${options.labels.role}: ${displayRole(role ?? undefined, options)}`;
  }

  if (log.action.startsWith("model_provider.")) {
    const displayName = asString(detail.display_name);
    const providerKey = asString(detail.provider_key);
    const adapter = asString(detail.adapter_kind);
    const keyUpdated = detail.api_key_updated === true;
    const parts = [
      displayName ? `${options.labels.name}: ${displayName}` : null,
      providerKey ? `${options.labels.provider}: ${providerKey}` : null,
      adapter ? `${options.labels.adapter ?? "Adapter"}: ${adapter}` : null,
      keyUpdated ? `${options.labels.apiKey}: ${options.labels.updated}` : null,
    ].filter(Boolean) as string[];
    return parts.length > 0 ? parts.join(joiner) : options.labels.unknown;
  }

  if (
    log.action === "model_preset.create" ||
    log.action === "model_preset.delete" ||
    log.action === "model_preset.decrypt" ||
    log.action.startsWith("model_entry.")
  ) {
    const name = modelPresetName(detail);
    const provider = modelPresetProvider(detail);
    const model = modelPresetModel(detail);
    const type = asString(detail.preset_type);

    const parts = [
      name ? `${options.labels.name}: ${name}` : null,
      provider ? `${options.labels.provider}: ${provider}` : null,
      model ? `${options.labels.model}: ${model}` : null,
      type ? `${options.labels.type}: ${displayPresetType(type, options)}` : null,
    ].filter(Boolean) as string[];

    return parts.length > 0 ? parts.join(joiner) : options.labels.unknown;
  }

  if (log.action === "model_preset.update") {
    const changes: string[] = [];

    const nameChange = parseChange(detail, "name");
    if (nameChange) {
      const text = formatChange(options.labels.name, nameChange, options);
      if (text) changes.push(text);
    }

    const providerChange = parseChange(detail, "provider");
    if (providerChange) {
      const text = formatChange(options.labels.provider, providerChange, options);
      if (text) changes.push(text);
    }

    const baseUrlChange = parseChange(detail, "base_url");
    if (baseUrlChange) {
      const text = formatChange(options.labels.baseUrl, baseUrlChange, options);
      if (text) changes.push(text);
    }

    const modelChange = parseChange(detail, "model_name");
    if (modelChange) {
      const text = formatChange(options.labels.model, modelChange, options);
      if (text) changes.push(text);
    }

    const typeChange = parseChange(detail, "preset_type");
    if (typeChange) {
      const text = formatChange(options.labels.type, typeChange, options, displayPresetType);
      if (text) changes.push(text);
    }

    const apiKeyChange = parseChange(detail, "api_key");
    if (apiKeyChange) {
      const text = formatChange(options.labels.apiKey, apiKeyChange, options);
      if (text) changes.push(text);
    }

    return changes.length > 0 ? changes.join(joiner) : options.labels.unknown;
  }

  if (log.action === "system_settings.update") {
    const parts: string[] = [];
    const registrationChange = parseChange(detail, "allow_public_registration");
    if (registrationChange) {
      const text = formatChange(options.labels.publicRegistration, registrationChange, options);
      if (text) parts.push(text);
    }
    const intervalChange = parseChange(detail, "model_catalog_sync_interval_hours");
    if (intervalChange) {
      const text = formatChange(
        options.labels.catalogSyncInterval ?? "Catalog Sync Interval",
        intervalChange,
        options,
      );
      if (text) parts.push(text);
    }
    return parts.length > 0 ? parts.join(joiner) : options.labels.unknown;
  }

  if (log.action === "model_task_default.update" || log.action === "model_task_default.clear") {
    const taskType = asString(detail.task_type);
    const name = modelPresetName(detail);
    const provider = modelPresetProvider(detail);
    const model = modelPresetModel(detail);
    const type = asString(detail.preset_type);

    const parts = [
      taskType ? `${options.labels.taskType}: ${displayTaskType(taskType, options)}` : null,
      name ? `${options.labels.name}: ${name}` : null,
      provider ? `${options.labels.provider}: ${provider}` : null,
      model ? `${options.labels.model}: ${model}` : null,
      type ? `${options.labels.type}: ${displayPresetType(type, options)}` : null,
    ].filter(Boolean) as string[];

    return parts.length > 0 ? parts.join(joiner) : options.labels.unknown;
  }

  return options.labels.unknown;
}
