import { describe, it, expect } from "vitest";
import { preprocessContent } from "@/components/chat/markdown-renderer";

describe("preprocessContent", () => {
  // Image placeholder tests
  it("converts [generating_image:uuid] to markdown image syntax", () => {
    const jobId = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
    const input = `Here is an image: [generating_image:${jobId}]`;
    const result = preprocessContent(input);
    expect(result).toBe(
      `Here is an image: ![generating_image](IMG_PLACEHOLDER:${jobId})`,
    );
  });

  it("handles multiple image placeholders", () => {
    const id1 = "11111111-1111-1111-1111-111111111111";
    const id2 = "22222222-2222-2222-2222-222222222222";
    const input = `First: [generating_image:${id1}] Second: [generating_image:${id2}]`;
    const result = preprocessContent(input);
    expect(result).toBe(
      `First: ![generating_image](IMG_PLACEHOLDER:${id1}) Second: ![generating_image](IMG_PLACEHOLDER:${id2})`,
    );
  });

  it("leaves plain text unchanged", () => {
    const input = "Hello, this is just plain text with no placeholders.";
    expect(preprocessContent(input)).toBe(input);
  });

  it("leaves markdown content unchanged when no placeholders present", () => {
    const input = "# Title\n\n**bold** and *italic*\n\n```js\nconsole.log('hi');\n```";
    expect(preprocessContent(input)).toBe(input);
  });

  it("does not transform regular markdown links", () => {
    const input = "[click here](https://example.com)";
    expect(preprocessContent(input)).toBe(input);
  });

  it("handles empty string", () => {
    expect(preprocessContent("")).toBe("");
  });

  // Quote highlighting tests (SillyTavern-style)
  it("wraps curly-quoted text in <qdq> tags", () => {
    const input = "\u201c\u4f60\u597d\u554a\u201d\u5979\u8bf4\u9053";
    const result = preprocessContent(input);
    expect(result).toBe("<qdq>\u201c\u4f60\u597d\u554a\u201d</qdq>\u5979\u8bf4\u9053");
  });

  it("wraps straight-quoted text in <qdq> tags", () => {
    const input = '"hello" she said';
    const result = preprocessContent(input);
    expect(result).toBe('<qdq>"hello"</qdq> she said');
  });

  it("wraps \u300c...\u300d CJK single corner brackets in <qcjk> tags", () => {
    const input = "\u300c\u8fd9\u662f\u5bf9\u8bdd\u300d\u4ed6\u56de\u7b54";
    const result = preprocessContent(input);
    expect(result).toBe("<qcjk>\u300c\u8fd9\u662f\u5bf9\u8bdd\u300d</qcjk>\u4ed6\u56de\u7b54");
  });

  it("wraps \u300e...\u300f CJK double corner brackets in <qcjk2> tags", () => {
    const input = "\u300e\u5185\u5fc3\u72ec\u767d\u300f\u5979\u60f3\u7740";
    const result = preprocessContent(input);
    expect(result).toBe("<qcjk2>\u300e\u5185\u5fc3\u72ec\u767d\u300f</qcjk2>\u5979\u60f3\u7740");
  });

  it("handles mixed quote types in same content", () => {
    const input = "\u201c\u4f60\u597d\u201d\u5979\u8bf4\u3002\u300c\u4f60\u597d\u300d\u4ed6\u56de\u5e94\u3002\u300e\u771f\u7684\u5417\u300f";
    const result = preprocessContent(input);
    expect(result).toContain("<qdq>");
    expect(result).toContain("<qcjk>");
    expect(result).toContain("<qcjk2>");
  });

  it("handles multiple quoted segments", () => {
    const input = "\u201c\u7b2c\u4e00\u53e5\u201d\u7136\u540e\u201c\u7b2c\u4e8c\u53e5\u201d";
    const result = preprocessContent(input);
    expect(result).toBe("<qdq>\u201c\u7b2c\u4e00\u53e5\u201d</qdq>\u7136\u540e<qdq>\u201c\u7b2c\u4e8c\u53e5\u201d</qdq>");
  });
});
