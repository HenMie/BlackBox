## ADDED Requirements

### Requirement: Automatic daily diary generation
The system SHALL generate AI diary entries at a configurable time (default: 02:00 user timezone) for the previous day. No diary generated if no interactions occurred that day.

#### Scenario: Diary generation with interactions
- **WHEN** cron triggers at 02:00 and user had conversations yesterday
- **THEN** system reads yesterday's memory context, calls LLM with diary template, stores entry

#### Scenario: No interactions skip
- **WHEN** cron triggers and user had zero interactions yesterday
- **THEN** no diary entry is created

### Requirement: Diary uniqueness
Only one diary entry SHALL exist per (user_id, entry_date). Re-generation overwrites.

#### Scenario: Duplicate prevention
- **WHEN** diary cron runs twice for same date
- **THEN** second run is skipped (entry already exists)

### Requirement: Diary content enters memory
Generated diary content MUST be vectorized and written to chat_memory_vectors, so AI can recall diary content in future conversations.

#### Scenario: Diary memory integration
- **WHEN** diary is generated
- **THEN** diary text is chunked, embedded, and stored in vector DB with source_type=diary

### Requirement: Calendar view
Frontend SHALL display diary entries in a calendar navigation. Days with entries are highlighted.

#### Scenario: Navigate diary
- **WHEN** user opens diary page
- **THEN** calendar shows current month with highlighted days, clicking a day shows that diary entry
