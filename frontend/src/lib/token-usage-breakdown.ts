import type { TokenUsageEntry, TokenUsageSummary } from "@/hooks/use-token-usage";

export interface TokenUsageBreakdown {
  prompt: number;
  regularInput: number;
  cacheWrite: number;
  cacheRead: number;
  completion: number;
  total: number;
  cost: number;
}

const EMPTY_BREAKDOWN: TokenUsageBreakdown = {
  prompt: 0,
  regularInput: 0,
  cacheWrite: 0,
  cacheRead: 0,
  completion: 0,
  total: 0,
  cost: 0,
};

function getRegularInputTokens(
  promptTokens: number,
  cacheWritePromptTokens: number,
  cacheReadPromptTokens: number,
): number {
  return Math.max(promptTokens - cacheWritePromptTokens - cacheReadPromptTokens, 0);
}

function getCacheWriteTokens(value: number | undefined): number {
  return value ?? 0;
}

function getCacheReadTokens(value: number | undefined): number {
  return value ?? 0;
}

export function createTokenUsageBreakdown(
  row: Pick<
    TokenUsageEntry | TokenUsageSummary,
    | "prompt_tokens"
    | "cache_write_prompt_tokens"
    | "cache_read_prompt_tokens"
    | "completion_tokens"
    | "total_tokens"
    | "estimated_cost"
  >,
): TokenUsageBreakdown {
  const cacheWrite = getCacheWriteTokens(row.cache_write_prompt_tokens);
  const cacheRead = getCacheReadTokens(row.cache_read_prompt_tokens);
  return {
    prompt: row.prompt_tokens,
    regularInput: getRegularInputTokens(row.prompt_tokens, cacheWrite, cacheRead),
    cacheWrite,
    cacheRead,
    completion: row.completion_tokens,
    total: row.total_tokens,
    cost: row.estimated_cost,
  };
}

export function sumTokenUsageBreakdowns(
  rows: Array<
    Pick<
      TokenUsageEntry | TokenUsageSummary,
      | "prompt_tokens"
      | "cache_write_prompt_tokens"
      | "cache_read_prompt_tokens"
      | "completion_tokens"
      | "total_tokens"
      | "estimated_cost"
    >
  >,
): TokenUsageBreakdown {
  return rows.reduce<TokenUsageBreakdown>((acc, row) => {
    const breakdown = createTokenUsageBreakdown(row);
    return {
      prompt: acc.prompt + breakdown.prompt,
      regularInput: acc.regularInput + breakdown.regularInput,
      cacheWrite: acc.cacheWrite + breakdown.cacheWrite,
      cacheRead: acc.cacheRead + breakdown.cacheRead,
      completion: acc.completion + breakdown.completion,
      total: acc.total + breakdown.total,
      cost: acc.cost + breakdown.cost,
    };
  }, EMPTY_BREAKDOWN);
}
