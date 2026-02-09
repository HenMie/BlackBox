## ADDED Requirements

### Requirement: Automatic daily backup
The system SHALL create daily backups per user via TaskIQ scheduled task. Backup includes: user's database records (SQL export) + user's uploaded files. Stored as tar.gz at `storage/backups/{user_id}/YYYY-MM-DD.tar.gz`.

#### Scenario: Daily backup execution
- **WHEN** backup cron triggers at configured time
- **THEN** system exports user data + files into tar.gz, stores in backup directory

### Requirement: 7-day rolling retention
The system SHALL retain only the most recent 7 daily backups. Older backups MUST be automatically deleted after the new backup succeeds.

#### Scenario: Cleanup old backups
- **WHEN** 8th backup is created
- **THEN** oldest backup (day 8 ago) is deleted, exactly 7 remain

#### Scenario: Failed backup does not delete old ones
- **WHEN** today's backup fails
- **THEN** no old backups are deleted (retain last successful 7)

### Requirement: Manual restore
Users SHALL select a backup from available snapshots and initiate restore. During restore, user's data is read-only.

#### Scenario: Restore from backup
- **WHEN** user selects backup from 3 days ago and confirms restore
- **THEN** system replaces user's current data with backup data, user data is read-only during process

#### Scenario: Restore integrity
- **WHEN** restore completes
- **THEN** all foreign key relationships are intact, media files match database records

### Requirement: Manual data export/import
Users SHALL export all their data as downloadable archive. Users SHALL import previously exported archives.

#### Scenario: Full data export
- **WHEN** user clicks export
- **THEN** async job creates archive of all user data + files, provides download link when ready

#### Scenario: Data import
- **WHEN** user uploads a valid export archive
- **THEN** system validates schema, imports data (merge or replace per user choice)
