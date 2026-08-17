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

function collectCommonMessageUsages() {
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
  const commonTranslationSymbols = new Set<ts.Symbol>();
  const sourceFiles = program
    .getSourceFiles()
    .filter((sourceFile) => sourceFilePaths.has(sourceFile.fileName));

  for (const sourceFile of sourceFiles) {
    function collectBindings(node: ts.Node) {
      if (
        ts.isVariableDeclaration(node) &&
        ts.isIdentifier(node.name) &&
        node.initializer &&
        ts.isCallExpression(node.initializer) &&
        ts.isIdentifier(node.initializer.expression) &&
        node.initializer.expression.text === "useTranslations" &&
        node.initializer.arguments.length === 1 &&
        ts.isStringLiteral(node.initializer.arguments[0]) &&
        node.initializer.arguments[0].text === "common"
      ) {
        const symbol = checker.getSymbolAtLocation(node.name);
        if (symbol) commonTranslationSymbols.add(symbol);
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
        commonTranslationSymbols.has(checker.getSymbolAtLocation(node.expression)!) &&
        node.arguments.length >= 1 &&
        ts.isStringLiteral(node.arguments[0])
      ) {
        const key = node.arguments[0].text;
        const line = sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1;
        const locations = usages.get(key) ?? [];
        locations.push(`${path.relative(process.cwd(), sourceFile.fileName)}:${line}`);
        usages.set(key, locations);
      }
      ts.forEachChild(node, collectCalls);
    }
    collectCalls(sourceFile);
  }

  return usages;
}

describe("common message usage", () => {
  it("provides every statically referenced key in supported locales", () => {
    const usages = collectCommonMessageUsages();

    for (const [locale, messages] of [
      ["en", enMessages],
      ["zh-CN", zhMessages],
    ] as const) {
      const commonMessages = messages.common as Record<string, unknown>;
      const missingOrEmpty = [...usages.entries()]
        .filter(([key]) => {
          const value = commonMessages[key];
          return typeof value !== "string" || value.trim().length === 0;
        })
        .map(([key, locations]) => `${key}: ${locations.join(", ")}`);

      expect(missingOrEmpty, locale).toEqual([]);
    }
  });
});
