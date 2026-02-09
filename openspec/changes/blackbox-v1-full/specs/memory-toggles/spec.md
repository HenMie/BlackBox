## ADDED Requirements

### Requirement: Independent recall and write toggles
Each AI character SHALL have two independent boolean toggles: `memory_recall_enabled` and `memory_write_enabled`, both defaulting to true.

#### Scenario: Recall disabled
- **WHEN** memory_recall_enabled=false for character X
- **THEN** prompt assembly skips ALL memory variable injection AND RAG retrieval for that character

#### Scenario: Write disabled
- **WHEN** memory_write_enabled=false for character X
- **THEN** no async memory writeback tasks are created, no structured table updates occur

#### Scenario: Recall on, write off
- **WHEN** recall=true, write=false for character X
- **THEN** existing memories are used in prompts but no new memories are created from conversations

### Requirement: Toggle takes effect immediately
Toggle changes MUST take effect on the next message sent, not requiring a page reload or new conversation.

#### Scenario: Mid-conversation toggle
- **WHEN** user disables write during an active conversation
- **THEN** the next AI response does NOT trigger memory writeback
