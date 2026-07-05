const PROMPT_ROLE_LABEL_KEYS = {
  system: "roleOptions.system",
  user: "roleOptions.user",
  assistant: "roleOptions.assistant",
} as const;

type PromptEditorTranslation = (key: string) => string;

function getPromptRoleLabel(t: PromptEditorTranslation, role: string) {
  const labelKey = PROMPT_ROLE_LABEL_KEYS[role as keyof typeof PROMPT_ROLE_LABEL_KEYS];
  return labelKey ? t(labelKey) : role;
}

export { getPromptRoleLabel };
