## ADDED Requirements

### Requirement: User registration
The system SHALL allow new users to register with email and password. Password MUST be hashed using bcrypt with cost=12. Email MUST be unique (case-insensitive).

#### Scenario: Successful registration
- **WHEN** user submits valid email and password (min 8 chars)
- **THEN** system creates user record, returns JWT pair (access + refresh), status 201

#### Scenario: Duplicate email
- **WHEN** user submits email that already exists
- **THEN** system returns 409 Conflict

### Requirement: User login
The system SHALL authenticate users via email + password and return JWT pair.

#### Scenario: Successful login
- **WHEN** user submits correct email and password
- **THEN** system returns access token (TTL=15min) and refresh token (TTL=7d)

#### Scenario: Invalid credentials
- **WHEN** user submits wrong password
- **THEN** system returns 401 Unauthorized (no detail about which field is wrong)

### Requirement: JWT sliding refresh with rotation
The system SHALL implement sliding refresh. Each refresh request MUST rotate the refresh token (old RT invalidated, new RT issued).

#### Scenario: Successful refresh
- **WHEN** client sends valid refresh token
- **THEN** system returns new access token + new refresh token, old refresh token is blacklisted

#### Scenario: Reused refresh token (replay attack)
- **WHEN** client sends a refresh token that has already been used
- **THEN** system revokes entire token family, returns 401

#### Scenario: Expired refresh token
- **WHEN** client sends refresh token older than 7 days
- **THEN** system returns 401, user must re-login

### Requirement: Data isolation
All API endpoints MUST filter data by authenticated user_id. No user SHALL access another user's resources.

#### Scenario: Cross-user access attempt
- **WHEN** User A sends request referencing User B's resource ID
- **THEN** system returns 404 (not 403, to avoid information leakage)
