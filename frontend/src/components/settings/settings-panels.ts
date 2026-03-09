export const SETTINGS_PANEL_QUERY_PARAM = "panel";

export const SETTINGS_PANEL_KEYS = [
  "profile",
  "preferences",
  "models",
  "prompts",
  "stickers",
  "tokens",
  "backup",
] as const;

export type SettingsPanelKey = (typeof SETTINGS_PANEL_KEYS)[number];

export const DEFAULT_SETTINGS_PANEL: SettingsPanelKey = "profile";

export function isSettingsPanel(
  value: string | null | undefined,
): value is SettingsPanelKey {
  return SETTINGS_PANEL_KEYS.includes(value as SettingsPanelKey);
}

export function normalizeSettingsPanel(
  value: string | null | undefined,
): SettingsPanelKey {
  return isSettingsPanel(value) ? value : DEFAULT_SETTINGS_PANEL;
}

export function settingsPanelHref(panel: SettingsPanelKey): string {
  return `/settings?${SETTINGS_PANEL_QUERY_PARAM}=${panel}`;
}
