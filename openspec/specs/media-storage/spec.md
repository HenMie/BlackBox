## ADDED Requirements

### Requirement: Local file storage
The system SHALL store all user-uploaded files in local Docker volume at `storage/uploads/{user_id}/{year}/{month}/{filename}`. No external object storage.

#### Scenario: File upload
- **WHEN** user uploads a file via POST /api/v1/media/upload
- **THEN** file is stored locally, media_assets record created with storage_path, checksum, dimensions

### Requirement: File serving
Media files SHALL be served via GET /api/v1/media/:id. Backend reads from local path and returns with correct Content-Type.

#### Scenario: Serve image
- **WHEN** frontend requests media by ID
- **THEN** backend returns file bytes with correct mime_type header

### Requirement: Checksum integrity
Each uploaded file SHALL have SHA-256 checksum computed and stored. Duplicate detection via checksum is optional (V1).

#### Scenario: Checksum recorded
- **WHEN** file is uploaded
- **THEN** SHA-256 checksum is computed and stored in media_assets.checksum

### Requirement: File type validation
Upload MUST validate file type by content (magic bytes), not just extension. Allowed: image/*, video/*, application/pdf, common document formats.

#### Scenario: Extension spoofing rejected
- **WHEN** executable file is uploaded with .jpg extension
- **THEN** system detects actual content type and rejects if not allowed
