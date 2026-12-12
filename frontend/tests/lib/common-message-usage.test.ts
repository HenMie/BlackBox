import fs from "node:fs";
import path from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";
import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";

function listSourceFiles(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const filePath = path.join(directory, entry.name);
    if (entry.isDirectory()) return listSourceFiles(filePath);
    return /\.(ts|tsx)$/.test(entry.name) ? [filePath] : [];
  });
}

function extractTranslationNamespace(initializer: ts.Expression): string | null {
  const unwrapped = ts.isAwaitExpression(initializer)
    ? initializer.expression
    : initializer;
  if (
    ts.isCallExpression(unwrapped) &&
    ts.isIdentifier(unwrapped.expression) &&
    (unwrapped.expression.text === "useTranslations" ||
      unwrapped.expression.text === "getTranslations") &&
    unwrapped.arguments.length === 1 &&
    ts.isStringLiteral(unwrapped.arguments[0])
  ) {
    return unwrapped.arguments[0].text;
  }
  return null;
}

function collectStaticMessageUsages() {
  const filePaths = listSourceFiles(path.resolve("src"));
  const sourceFilePaths = new Set(filePaths);
  const program = ts.createProgram(filePaths, {
    jsx: ts.JsxEmit.ReactJSX,
    module: ts.ModuleKind.ESNext,
    moduleResolution: ts.ModuleResolutionKind.Bundler,
    skipLibCheck: true,
    target: ts.ScriptTarget.ESNext,
  });
  const checker = program.getTypeChecker();
  const translationNamespaces = new Map<ts.Symbol, string>();
  const sourceFiles = program
    .getSourceFiles()
    .filter((sourceFile) => sourceFilePaths.has(sourceFile.fileName));

  for (const sourceFile of sourceFiles) {
    function collectBindings(node: ts.Node) {
      if (
        ts.isVariableDeclaration(node) &&
        ts.isIdentifier(node.name) &&
        node.initializer
      ) {
        const namespace = extractTranslationNamespace(node.initializer);
        if (namespace) {
          const symbol = checker.getSymbolAtLocation(node.name);
          if (symbol) translationNamespaces.set(symbol, namespace);
        }
      }
      ts.forEachChild(node, collectBindings);
    }
    collectBindings(sourceFile);
  }

  const usages = new Map<string, string[]>();
  for (const sourceFile of sourceFiles) {
    function collectCalls(node: ts.Node) {
      if (
        ts.isCallExpression(node) &&
        ts.isIdentifier(node.expression) &&
        node.arguments.length >= 1 &&
        ts.isStringLiteral(node.arguments[0])
      ) {
        const symbol = checker.getSymbolAtLocation(node.expression);
        const namespace = symbol ? translationNamespaces.get(symbol) : undefined;
        if (namespace) {
          const fullKey = `${namespace}.${node.arguments[0].text}`;
          const line =
            sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1;
          const locations = usages.get(fullKey) ?? [];
          locations.push(
            `${path.relative(process.cwd(), sourceFile.fileName)}:${line}`,
          );
          usages.set(fullKey, locations);
        }
      }
      ts.forEachChild(node, collectCalls);
    }
    collectCalls(sourceFile);
  }

  return usages;
}

function flattenEntries(
  record: Record<string, unknown>,
  prefix = "",
): Map<string, unknown> {
  const entries = new Map<string, unknown>();
  for (const [key, value] of Object.entries(record)) {
    const nextKey = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value === "object" && !Array.isArray(value)) {
      for (const [nestedKey, nestedValue] of flattenEntries(
        value as Record<string, unknown>,
        nextKey,
      )) {
        entries.set(nestedKey, nestedValue);
      }
    } else {
      entries.set(nextKey, value);
    }
  }
  return entries;
}

function isDynamicLookupKey(fullKey: string): boolean {
  const parts = fullKey.split(".");
  const leaf = parts[parts.length - 1] ?? "";
  return (
    parts[0] === "errors" ||
    leaf.startsWith("catalogStatus_") ||
    (parts[0] === "admin" &&
      parts[1] === "logTable" &&
      parts[2] === "actions") ||
    (parts[0] === "admin" &&
      parts[1] === "errorTable" &&
      (parts[2] === "levels" || parts[2] === "sources"))
  );
}

describe("i18n message catalog integrity", () => {
  it("provides every statically referenced key across all namespaces in supported locales", () => {
    const usages = collectStaticMessageUsages();
    expect(usages.size).toBeGreaterThan(0);

    for (const [locale, messages] of [
      ["en", enMessages],
      ["zh-CN", zhMessages],
    ] as const) {
      const flat = flattenEntries(messages as Record<string, unknown>);
      const missingOrEmpty = [...usages.entries()]
        .filter(([fullKey]) => {
          const value = flat.get(fullKey);
          return typeof value !== "string" || value.trim().length === 0;
        })
        .map(([key, locations]) => `${key}: ${locations.join(", ")}`);

      expect(missingOrEmpty, locale).toEqual([]);
    }
  });

  it("keeps 1:1 non-empty key parity between en and zh-CN catalogs", () => {
    const enFlat = flattenEntries(enMessages as Record<string, unknown>);
    const zhFlat = flattenEntries(zhMessages as Record<string, unknown>);

    expect([...enFlat.keys()].sort()).toEqual([...zhFlat.keys()].sort());

    for (const [locale, flat] of [
      ["en", enFlat],
      ["zh-CN", zhFlat],
    ] as const) {
      const emptyValues = [...flat.entries()]
        .filter(([, value]) => typeof value !== "string" || value.trim().length === 0)
        .map(([key]) => key);
      expect(emptyValues, locale).toEqual([]);
    }
  });

  it("contains zero orphan message keys across all namespaces", () => {
    const filePaths = listSourceFiles(path.resolve("src"));
    const srcCorpus = filePaths
      .map((filePath) => fs.readFileSync(filePath, "utf8"))
      .join("\n");
    const enFlat = flattenEntries(enMessages as Record<string, unknown>);

    const orphans: string[] = [];
    for (const fullKey of [...enFlat.keys()].sort()) {
      if (isDynamicLookupKey(fullKey)) continue;
      const parts = fullKey.split(".");
      const suffixes = parts.map((_, index) => parts.slice(index).join("."));
      const referenced = suffixes.some(
        (suffix) =>
          srcCorpus.includes(`"${suffix}"`) ||
          srcCorpus.includes(`'${suffix}'`),
      );
      if (!referenced) {
        orphans.push(fullKey);
      }
    }

    expect(orphans).toEqual([]);
  });
});
