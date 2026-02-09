## ADDED Requirements

### Requirement: Token usage logging
Every LLM API call MUST record: user_id, conversation_id, provider, model, task_type, prompt_tokens, completion_tokens, total_tokens, estimated_cost in token_usage_ledger.

#### Scenario: Chat token logging
- **WHEN** a chat message generates an AI response
- **THEN** token_usage_ledger entry is created with accurate token counts from provider response

### Requirement: Daily usage summary
The system SHALL maintain daily aggregated token usage per user (token_usage_daily table). Updated via async job or trigger.

#### Scenario: Daily rollup
- **WHEN** day ends
- **THEN** token_usage_daily is updated with sum of all ledger entries for that user/day, broken down by task_type

### Requirement: Usage history API
Users SHALL query their token usage history with date range filter and period aggregation (daily/weekly/monthly).

#### Scenario: Query usage history
- **WHEN** user requests GET /api/v1/usage/tokens/history?from=2026-01-01&to=2026-01-31
- **THEN** system returns daily breakdown of token usage and estimated costs

### Requirement: Chat page token display
Chat UI SHALL include a toggleable token usage display showing real-time token counts for the current conversation.

#### Scenario: Toggle token display
- **WHEN** user enables token display in chat
- **THEN** each message shows prompt/completion token counts, running total visible
