import { describe, it, expect } from "vitest";
import { preprocessContent } from "@/components/chat/markdown-renderer";

describe("preprocessContent", () => {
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
});
