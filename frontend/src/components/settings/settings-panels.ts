export const SETTINGS_PANEL_QUERY_PARAM = "panel";

export const SETTINGS_PANEL_KEYS = [
  "profile",
  "preferences",
  "appearance",
  "models",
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
  // `overview` was the pre-redesign landing panel. Keep old bookmarks useful.
  if (value === "overview") return DEFAULT_SETTINGS_PANEL;
  return isSettingsPanel(value) ? value : DEFAULT_SETTINGS_PANEL;
}
