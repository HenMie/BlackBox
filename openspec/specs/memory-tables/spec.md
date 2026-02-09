## ADDED Requirements

### Requirement: Six structured memory tables
The system SHALL maintain 6 memory tables per user per character: world_anchor (single-row), mental_state (single-row), characters (multi-row), tasks (multi-row), chat_summaries (append-only), events (multi-row).

#### Scenario: Single-row constraint enforcement
- **WHEN** a second world_anchor row is attempted for the same user+character
- **THEN** system rejects with unique constraint violation (UPSERT updates existing row)

#### Scenario: Memory CRUD
- **WHEN** user reads memory table "characters" for character X
- **THEN** system returns all rows filtered by user_id AND character_id

### Requirement: Memory visibility configuration
Users SHALL configure each table's visibility, display order, and trigger mode (always/semantic/manual).

#### Scenario: Update visibility config
- **WHEN** user sets memory_characters to trigger_mode=semantic
- **THEN** that table is only loaded when semantic trigger matches

### Requirement: Memory audit log
All memory modifications (AI auto or user manual) MUST be logged in memory_audit_log with source, change_patch (JSON diff), and timestamp.

#### Scenario: AI auto-update logged
- **WHEN** AI writeback updates world_anchor.weather
- **THEN** audit log records source=ai_auto, change_patch={weather: {old, new}}

### Requirement: Version field for conflict detection
All 6 memory tables MUST include a `version INT DEFAULT 1` field, incremented on every successful update.

#### Scenario: Version increment
- **WHEN** any memory record is updated successfully
- **THEN** version field increases by exactly 1
