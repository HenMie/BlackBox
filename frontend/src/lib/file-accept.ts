export function fileMatchesAccept(file: File, accept?: string): boolean {
  const rules = accept
    ?.split(",")
    .map((rule) => rule.trim().toLowerCase())
    .filter(Boolean);

  if (!rules?.length) return true;

  const fileName = file.name.toLowerCase();
  const fileType = file.type.toLowerCase();

  return rules.some((rule) => {
    if (rule.startsWith(".")) {
      return fileName.endsWith(rule);
    }
    if (rule.endsWith("/*")) {
      return fileType.startsWith(`${rule.slice(0, -1)}`);
    }
    return fileType === rule;
  });
}
