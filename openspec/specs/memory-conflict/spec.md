## ADDED Requirements

### Requirement: User-priority CAS version lock
AI memory writeback MUST use Compare-And-Swap: read current version → process → UPDATE WHERE version=read_version. If CAS fails (version changed by user), AI update is discarded.

#### Scenario: User edits before AI writeback completes
- **WHEN** AI reads memory at version=3, user edits it (version becomes 4), AI attempts CAS with version=3
- **THEN** CAS fails (0 rows affected), AI update is logged as discarded in audit log

#### Scenario: No conflict
- **WHEN** AI reads memory at version=5, no user edit occurs, AI attempts CAS with version=5
- **THEN** update succeeds, version becomes 6

### Requirement: User manual edits always succeed
User manual edits SHALL bypass CAS and always write successfully, incrementing version.

#### Scenario: User edit during AI processing
- **WHEN** user manually edits a memory field
- **THEN** write succeeds unconditionally, version increments, any pending AI CAS will fail

### Requirement: Conflict audit trail
Discarded AI updates MUST be recorded in memory_audit_log with source=ai_auto_discarded and the attempted change_patch.

#### Scenario: Discarded update logged
- **WHEN** AI CAS fails due to version mismatch
- **THEN** audit log records the attempted changes with source=ai_auto_discarded
