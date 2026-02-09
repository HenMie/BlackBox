## ADDED Requirements

### Requirement: TipTap mixed message input
The system SHALL use TipTap editor for chat input from Phase 1. Text input in TipTap, attachments in separate preview area above editor.

#### Scenario: Text with attachments
- **WHEN** user types text and adds 2 image attachments
- **THEN** send payload contains content (text) + attachments array [{media_id, type, position}]

#### Scenario: Attachments only
- **WHEN** user sends attachments without text
- **THEN** message is created with content=null and attachments populated

### Requirement: Attachment preview area
Selected attachments (images, stickers, files) SHALL appear in a preview area outside TipTap. Each attachment has a remove button.

#### Scenario: Remove attachment before send
- **WHEN** user clicks remove on a queued attachment
- **THEN** attachment is removed from preview, not uploaded/sent

### Requirement: Mixed message rendering
Message bubbles SHALL render: text on top, attachments below (images tiled, files as download cards, stickers displayed).

#### Scenario: Render mixed message
- **WHEN** a message with text + 2 images + 1 sticker is loaded
- **THEN** bubble shows text, then images in grid, then sticker
