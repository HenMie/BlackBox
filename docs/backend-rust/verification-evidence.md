# Verification evidence for worker-3 backend-rust docs lane

Date: 2026-03-25
Worker: worker-3

## Commands run

### Grounding current runtime topology
- `nl -ba backend/app/main.py | sed -n '41,90p;131,170p'`
- `nl -ba Dockerfile | sed -n '1,120p'`
- `nl -ba docker-entrypoint.sh | sed -n '1,120p'`
- `nl -ba nginx.conf | sed -n '1,120p'`
- `nl -ba docker-compose.yml | sed -n '1,220p'`
- `nl -ba docker-compose.dev.yml | sed -n '1,220p'`

### Grounding job/runtime semantics
- `nl -ba backend/app/taskiq_broker.py | sed -n '1,80p'`
- `nl -ba backend/app/taskiq_scheduler.py | sed -n '1,80p'`
- `rg -n "TaskiqMessage|lpush\(|kiq\(|LabelScheduleSource|memory_writeback_task|export_user_task|restore_user_task" backend/app`
- `nl -ba backend/app/services/chat.py | sed -n '186,270p;941,1005p'`
- `nl -ba backend/app/routers/conversations.py | sed -n '70,110p;480,560p'`
- `nl -ba backend/app/routers/memory.py | sed -n '900,980p'`
- `nl -ba backend/app/models/token_usage.py | sed -n '1,180p'`

### Grounding verification seed material
- `nl -ba backend/app/services/provider_validation.py | sed -n '1,180p'`
- `nl -ba backend/tests/unit/services/test_provider_validation.py | sed -n '1,260p'`
- `nl -ba backend/tests/unit/services/test_memory_rebuild.py | sed -n '1,260p'`
- `nl -ba backend/tests/api/test_backup_router.py | sed -n '1,220p'`
- `rg -n "message_start|token_usage|memory_update|image_job|text/event-stream|EventSourceResponse|SSE" backend/tests backend/app/routers backend/app/services`
- `rg -n "golden|corpus|fixture|transcript|parity|shadow|dual-run|mirror|Apalis|ADR|job semantics|deploy split" backend frontend tests e2e .`

### Environment checks
- `command -v python && python --version && command -v uv || true && command -v ruff || true`
- `ls backend/.venv 2>/dev/null || true`

## Results summary

- PASS: current deploy topology is single-image, multi-process, and not yet split
- PASS: current `/api` control plane does not yet support Python/Rust ownership split
- PASS: job/runtime semantics exist in code today and justify a dedicated ADR gate
- PASS: test seeds exist for provider validation, AsyncJob behavior, and chat SSE events
- PASS: no Rust workspace or checked-in backend-rust ADR/corpus artifacts existed before this lane
- NOTE: detached worktree currently lacks `backend/.venv`, so backend test execution was not
  performed in this review/doc lane
