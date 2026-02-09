## ADDED Requirements

### Requirement: Sticker pack management
Users SHALL create sticker packs, upload stickers, and assign labels + trigger_keywords + emotion_tags to each sticker.

#### Scenario: Create sticker with tags
- **WHEN** user uploads image to a pack with label="happy cat", keywords=["happy","cat","cute"], emotions=["joy"]
- **THEN** sticker is created with searchable tags

### Requirement: AI sticker sending
AI SHALL output [sticker:keyword] markers in responses. Backend matches keyword against trigger_keywords to select best sticker.

#### Scenario: AI sends sticker
- **WHEN** AI response contains [sticker:happy]
- **THEN** backend searches stickers by keyword "happy", selects best match, sends as sticker message type

#### Scenario: No sticker match
- **WHEN** AI outputs [sticker:unknown_keyword] with no match
- **THEN** marker is stripped from response, no sticker sent

### Requirement: AI sticker recognition
When user sends a sticker, the system SHALL inject sticker context (label + emotion_tags) into conversation. If vision model available, use vision recognition.

#### Scenario: Recognize sent sticker
- **WHEN** user sends sticker with label="angry cat", emotion=["anger"]
- **THEN** AI context includes: "User sent sticker: angry cat (emotion: anger)"
