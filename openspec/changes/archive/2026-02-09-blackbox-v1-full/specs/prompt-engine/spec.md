## ADDED Requirements

### Requirement: Visual block editor
The system SHALL provide a drag-and-drop prompt block editor using @dnd-kit. Each block has: role (system/assistant/user), title, content, enabled toggle, order.

#### Scenario: Reorder blocks
- **WHEN** user drags block from position 3 to position 1
- **THEN** order_no values are updated, prompt assembly reflects new order

### Requirement: Variable injection
Block content SHALL support {{variable}} placeholders. Variables: system.time, system.date, api.weather, memory.*, rag.retrieved, chat.recent, user.input, custom.*.

#### Scenario: Variable resolution
- **WHEN** prompt is assembled with block containing {{memory.world_anchor}}
- **THEN** placeholder is replaced with current world_anchor data for active character

#### Scenario: Undefined variable
- **WHEN** block references {{custom.undefined_var}}
- **THEN** placeholder is replaced with empty string (not left as literal)

### Requirement: Token budget management
The system SHALL enforce a token budget. Blocks are prioritized: enabled blocks are assembled in order, low-priority blocks are dropped when budget is exceeded.

#### Scenario: Budget exceeded
- **WHEN** total assembled tokens exceed model context - reserved_response_tokens
- **THEN** system drops lowest-priority blocks (by reverse order) until within budget

### Requirement: Template scopes
Templates SHALL support scopes: chat, diary, moments. Each scope has independent active template.

#### Scenario: Active template per scope
- **WHEN** chat scope has template A active and diary scope has template B active
- **THEN** chat uses template A for prompt assembly, diary generation uses template B
