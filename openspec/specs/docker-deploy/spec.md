## ADDED Requirements

### Requirement: Docker Compose orchestration
The system SHALL be deployable via a single `docker-compose.yml` with services: postgres (with pgvector), redis, backend (FastAPI), frontend (Next.js).

#### Scenario: Fresh deployment
- **WHEN** operator runs `docker compose up -d`
- **THEN** all 4 services start, database migrations run automatically, system is accessible

### Requirement: Port mapping only
Docker Compose SHALL expose backend and frontend ports. No nginx configuration is included. Reverse proxy is configured on the host server separately.

#### Scenario: Port exposure
- **WHEN** docker compose starts
- **THEN** backend is accessible on configured port (default 8000), frontend on configured port (default 3000)

### Requirement: Volume persistence
PostgreSQL data, Redis data, and file storage MUST use named Docker volumes for persistence across container restarts.

#### Scenario: Container restart
- **WHEN** containers are stopped and restarted
- **THEN** all data (database, files, cache) is preserved

### Requirement: Environment configuration
All secrets and configuration MUST be via environment variables (.env file). An .env.example SHALL document all required variables.

#### Scenario: Configuration from env
- **WHEN** operator sets DATABASE_URL, REDIS_URL, SECRET_KEY in .env
- **THEN** all services read configuration from environment
