## ADDED Requirements

### Requirement: Character CRUD
The system SHALL allow users to create, read, update, and delete AI characters. Each character MUST have: name, avatar, persona description.

#### Scenario: Create character
- **WHEN** user creates a new character with name and persona
- **THEN** system creates character record with unique ID, sets is_default=false

#### Scenario: Delete character with data
- **WHEN** user deletes a character that has associated memories and conversations
- **THEN** system CASCADE deletes all associated data (memories, vectors, conversations)

### Requirement: Per-character embedding binding
Each AI character SHALL record its embedding model and dimension. Dimension defaults to 4096 (Qwen3-Embedding-8B). Once set on first embedding, dimension MUST NOT change for that character.

#### Scenario: First embedding locks dimension
- **WHEN** the first memory vector is created for a character using model with dim=4096
- **THEN** character's embedding_dim is set to 4096 and locked

#### Scenario: Dimension mismatch rejection
- **WHEN** an embedding with dim=1536 is attempted for a character locked to dim=4096
- **THEN** system rejects the operation with 422 error

### Requirement: Character isolation
Each character MUST have fully independent persona, memory tables, conversations, and vector store.

#### Scenario: Memory isolation
- **WHEN** Character A's memory is queried
- **THEN** results contain ONLY data with character_id = A
