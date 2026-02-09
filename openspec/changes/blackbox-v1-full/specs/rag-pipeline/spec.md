## ADDED Requirements

### Requirement: Embedding API integration
The system SHALL call external Embedding APIs (configurable per user via user_model_profiles task_type=embedding). Default model: Qwen3-Embedding-8B (dim=4096).

#### Scenario: Successful embedding
- **WHEN** text is submitted for embedding via configured provider
- **THEN** system returns vector of correct dimension matching character's embedding_dim

### Requirement: Vector retrieval with pgvector
The system SHALL perform cosine similarity search on chat_memory_vectors, filtered by user_id + character_id. Top-K results returned (K dynamically adjusted by token budget).

#### Scenario: Retrieval with metadata filter
- **WHEN** query embedding is provided with character_id filter
- **THEN** system returns top-K vectors sorted by cosine similarity, all belonging to that character

### Requirement: Semantic trigger mechanism
Tables 3 (characters), 5 (summaries), 6 (events) SHALL be loaded only when semantic trigger detects relevant keywords in user input.

#### Scenario: Person name triggers character table
- **WHEN** user message contains a name matching memory_characters.name
- **THEN** that character's record is injected into prompt context

#### Scenario: No trigger match
- **WHEN** user message contains no trigger keywords
- **THEN** only always-on tables (1, 2) and budget-permitted table (4) are loaded

### Requirement: Async memory writeback
After each AI response, the system SHALL create a TaskIQ job to: chunk the conversation, generate embeddings, store vectors, update structured tables, and compute importance scores.

#### Scenario: Writeback job created
- **WHEN** AI finishes responding and character has memory_write_enabled=true
- **THEN** async_job of type memory_writeback is created with status=pending

### Requirement: Importance scoring
Each memory vector SHALL have an importance score (0.0-1.0). Score is computed based on: emotional intensity, novelty, user engagement, and topic relevance.

#### Scenario: High importance event
- **WHEN** conversation contains emotionally significant content
- **THEN** resulting vectors have importance > 0.7

### Requirement: Rolling compression
memory_world_anchor.recent_life_track (<=500 chars) and memory_characters.recent_dynamics (<=300 chars) SHALL be periodically compressed to stay within limits.

#### Scenario: Compression triggered
- **WHEN** recent_life_track exceeds 500 characters after update
- **THEN** system summarizes and truncates to <=500 characters
