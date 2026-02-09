## ADDED Requirements

### Requirement: SSE streaming chat
The system SHALL stream AI responses via Server-Sent Events. Events: message_start, content_chunk, memory_trigger, memory_update, image_job, token_usage, error, done.

#### Scenario: Normal streaming flow
- **WHEN** user sends a message
- **THEN** server responds with SSE stream: message_start → N content_chunks → token_usage → done

#### Scenario: Stream error recovery
- **WHEN** SSE connection drops mid-stream
- **THEN** client reconnects with Last-Event-ID header, server resumes from that point

### Requirement: Conversation branching
The system SHALL support message branching via parent_id. Regenerating a response creates a new branch (same parent, new regen_group_id).

#### Scenario: Regenerate response
- **WHEN** user clicks regenerate on an assistant message
- **THEN** system creates new message with same parent_id, new regen_group_id, sets is_active=true on new branch

#### Scenario: Switch active branch
- **WHEN** user selects a different branch
- **THEN** system updates is_active flags, frontend re-renders the active path

### Requirement: Message editing
Users SHALL edit their own messages. Editing creates a new branch from the edited message's parent.

#### Scenario: Edit user message
- **WHEN** user edits a previously sent message
- **THEN** system creates new message with same parent_id, edited content, and triggers new AI response on new branch

### Requirement: Message deletion
Users SHALL delete messages. Deletion is soft (marked, not physically removed).

#### Scenario: Delete message
- **WHEN** user deletes a message
- **THEN** message is marked as deleted, not shown in UI, but preserved for branch integrity
