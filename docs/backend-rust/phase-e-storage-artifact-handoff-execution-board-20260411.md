# Phase E -- Storage / Artifact Ownership Handoff

Priority: **P5**
Blocker target: Phase 5 blocker #5（storage / artifact 所有权仍在 Python）
Parent: `ralplan-backend-rust-full-replacement-execution-board-20260411.md`
Depends on: Storage migration ADR sign-off，相关 runtime domains 已迁出（Phase D 部分）

---

## 目标

把 uploads / exports / backups / restores / cleanup authority 从 Python 迁到 Rust。
Storage handoff 是距离终局最远的工作域；当前大部分 storage lanes 仍缺 Rust
writer 原语，但 export lane 已有 repo-side Rust writer/runtime primitive，
只是还未完成 shipped owner transfer。

---

## 当前状态

| 域 | 当前 owner | Rust 状态 | 证据 |
|---|---|---|---|
| Export write (trigger/archive) | Python | **已有 internal/runtime + public trigger/download contract，POST shipped owner 已切，download/file-serving 已切到 Rust；storage/artifact owner 仍未切** | `backend/app/services/backup.py::export_user_task`, `rust/crates/api-shell/src/public_api/backup.rs`, `rust/crates/api-shell/src/candidate_write.rs` |
| Backup write (create/archive) | hybrid (Rust producer + repo-local Rust archive writer parity, Python storage/artifact owner) | **已有 internal backup runtime primitive，manual + cron producer 已转 Rust，且 repo-local Rust archive writer 可产出 Python list/read 可见的 backup archive；storage-artifact handoff 仍未发生** | `backend/app/services/backup.py`, `backup_catalog.py`, `rust/crates/api-shell/src/candidate_write.rs`, `rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs` |
| Restore execution | Python | **无 writer** | `backend/app/services/backup_restore.py` |
| Upload path / media | Python | **无 writer** | `backend/app/services/media.py` |
| Cleanup authority | Python | **无候选** | `backup_catalog.py::cleanup_old_backups/exports` |
| Export/backup compatibility probe | Rust | 兼容性仅 | `rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs` |
| Backup public-read | Rust hybrid | GET-only | gateway routing, no write |

### 当前缺失原语（来自 feasibility audit）

- `rust/crates/runtime-kernel/src/candidate_write.rs` 已有 export write domain / runtime primitive
- `rust/crates/api-shell/src/public_api/mod.rs` 已有 public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` contract，且 gateway exact-match public `POST /api/v1/data/export` 已切到 Rust
- `rust/crates/api-shell/src/public_api/backup.rs` 已有 trigger + download handler，且 gateway download/file-serving handoff 已切到 Rust，但 storage/artifact handoff 仍未完成
- Python 独占完整链：`trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir`

### 已有准备工作

| 准备 | 状态 | 文件 |
|---|---|---|
| Mixed old/new artifact drill | 已记录 | `docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md` |
| Cleanup authority live probe | 已记录（Python ownership） | `docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md` |
| Per-artifact inventory board | 已规划 | `docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md` |
| Batch A (exports+backups) | 模板已冻结 | `docs/backend-rust/p5-storage-artifact-batch-a-*.md` |
| Evidence bundle template | 已就绪 | `docs/backend-rust/templates/p5-batch-a-*` |
| Packet materializer script | 已就绪 | `scripts/prepare_backend_rust_batch_a_evidence_packet.py` |

---

## 执行顺序

### Batch A: Exports + Backups（首批）

**为什么 exports first**：
Exports 是当前最简单的 Batch A live owner-flip 候选：仅一条 route-driven Python
export write path，无 cron/manual 多生产者问题。

#### E1: Export writer Rust live-proof progression

**当前 repo-side 已有**：
1. Rust export write domain / runtime primitive 已在 `candidate_write.rs` + `app.rs` 落地
2. Rust public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` contract 已落地
3. export list / job-status / download-ready public-read shape 已有 repo-side parity proof
4. focused repo-side execute gating / archive packing / retention cleanup / export-history discoverability tests 已存在
5. isolated local repo-head Rust export live proof 已记录：`.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json` 证明本地 `blackbox-rust-api` + `blackbox-rust-export-worker` + `blackbox-gateway` 可完成 gateway exact-match export 并让 job/list/download 可见
6. isolated local repo-head export rollback discoverability proof 已记录：`.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json` 证明同一 repo-head drill 中切回 Python rollback target 后，Rust-produced export 的 job/list/download 均返回 200；但这仍不是 published/shipped release-path proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
7. `v0.2.9` -> `v0.2.11` auth-lane published rollback pair **仍不覆盖**
   `blackbox-rust-export-worker`：对应历史 `release.yml` revision 早于
   `rust-export-worker-runtime` target，因此 export artifact-worker 仍无
   truthful released pair / manifest-backed rollback target

**仍必须完成**：
1. gateway exact-match public `POST /api/v1/data/export` traffic owner flip（shipped path）已记录，仍需保持 rollback target explicit
2. `GET /api/v1/data/export/{job_id}/download` owner-flip 已记录；继续把 storage/artifact handoff、Python stop-writing proof、rollback discoverability 保持为显式 non-claim stop-line
3. current local repo-head rollback discoverability evidence 只能作为补充：published/shipped release-path rollback target 仍需单独保持 explicit
3. complete Rust replacement for `trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir` on the shipped public path
4. export list visibility / discoverability 在 real Rust write 后与 Python 语义一致
5. truthful published baseline / rollback pair for `blackbox-rust-export-worker`，因为当前 repo-head local rollback discoverability proof 不能替代 release manifest-backed rollback target

**Rust write proof 要求**：
- Rust 独立触发 export -> 产出 archive file -> Python 可发现/列举/下载
- 该 proof 本身仍 **不等于** full storage/artifact handoff；后两者仍需 rollback discoverability 证据

#### E2: Backup writer Rust 实现

**必须完成**：
1. Rust backup create writer 实现
2. Rust backup archive writer（等价 `backup_catalog.py` 写入逻辑）
3. backup list visibility 在 Rust write 后与 Python 一致

**约束**：backup 比 export 复杂（manual + cron 双生产者），需要与 Phase D cron
迁移协调。

**当前 repo truth / remaining stop-lines**：
- Python `backup_cron_task` 在 `candidate_write` 模式下已改为调用 `create_candidate_backup_start(...)`，不再直接调用 `create_backup(...)` + `cleanup_old_backups_if_enabled(...)`
- 当前 shipped public `/api/v1/data/backup` exact-match route 已落到 Rust，`backend/app/constants.py` 已有 `JobType.BACKUP`
- Rust 已有 backup public trigger + internal backup artifact primitive：public `trigger_backup`、`backup_artifact` candidate domain、backup start/execute request、queue/worker lane、以及 `/_internal/candidate-write/backup/start`
- repo-local shipped backup root 现在已有一条更窄的 Rust archive writer + list-visibility parity regression：`storage_mixed_artifact_probe` 复用 Rust `write_storage_archive(...)` 在正常 backup root 下产出 Rust-compatible archive，随后 Python `list_backups(...)` 与 `GET /api/v1/data/backups` 都能列出该 archive shape
- isolated local repo-head backup live proof 已记录：`.omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json` 证明本地 `blackbox-rust-api` + `blackbox-rust-backup-worker` + `blackbox-gateway` 可完成 gateway exact-match backup 并让 job/list 可见
- isolated local repo-head backup rollback discoverability proof 已记录：`.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json` 证明同一 repo-head drill 中切回 Python rollback target 后，Rust-produced backup 的 job/list/restore trigger 均返回 200；但这仍不是 published/shipped release-path proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
- `v0.2.9` -> `v0.2.11` auth-lane published rollback pair 仍不覆盖 `blackbox-rust-backup-worker`：对应历史 `release.yml` revision 早于 `rust-backup-worker-runtime` target，因此 backup artifact-worker 仍无 truthful released pair / manifest-backed rollback target
- backup public trigger owner 与 cron producer 都已转到 Rust，但 storage/artifact owner chain、rollback discoverability、以及完整 handoff proof 仍未完成
- current local repo-head backup rollback discoverability evidence 只能作为补充：published/shipped release-path rollback target、Python stop-writing proof、和 external sign-off 仍未完成
- 因此 E2 当前已从 manual-only 推进到 **manual + cron backup producer transferred + repo-local Rust archive/list parity landed**，但仍不是 storage/artifact handoff、也不是 Phase 5 proof

### Batch B: Restore + Upload/Media

#### E3: Restore readability + stage-and-swap parity

**必须完成**：
1. Rust restore execution 等价实现
2. stage-and-swap safety parity
3. import/restore status closeout

**当前 repo truth / remaining stop-lines**：
- Python `POST /api/v1/data/restore` 仍创建 `AsyncJob(job_type=restore)` 并调用 `restore_user_task.kiq(...)`
- Python `restore_user_task` 仍负责 AsyncJob `running/completed/failed` closeout
- `restore_from_backup(...)` 仍负责 `user.status = "restoring" -> "active"`、`_wipe_and_import(...)`、`_extract_upload_files(...)`、以及 post-restore vector rebuild enqueue
- import 仍是 request-scoped `import_user_data(...)` closeout，不是单独 Rust/TaskIQ restore runtime
- 当前 landed Rust slice 仍只有 internal `backup_restore_vector_rebuild_followup` helper
- repo-local restore ingress compatibility 现在也已有一条更窄回归：当 Rust-compatible archive filename 位于正常 backup root 下时，`POST /api/v1/data/restore` 仍会通过现有 Python 入口接受并成功入队
- 因此 E3 当前不证明 restore runtime ownership handoff、Rust-side stage-and-swap parity、或 import/restore closeout handoff

#### E4: Upload / media path compatibility

**必须完成**：
1. Rust upload path generation 等价 `media.py` 逻辑
2. MIME detection / dangerous extension rejection parity
3. filesystem boundary enforcement

**当前 repo truth / remaining stop-lines**：
- `/api/v1/media` upload/list/delete 仍全部由 Python router/service 执行
- `media.py` 仍负责 MIME detection、dangerous extension rejection、storage path resolution、以及 file save/delete
- `image_gen.py` 仍负责 detached image job create/execute 与 generated image storage write path
- 当前没有 Rust upload/media candidate primitive 或 public route owner flip
- 因此 E4 当前不证明 upload/media runtime ownership handoff、filesystem boundary handoff、或 generated-image storage ownership transfer

### Batch C: Cleanup Authority Handoff（最后）

#### E5: Cleanup authority single-chain transfer

**必须完成**：
1. Rust cleanup 等价实现
2. old cleaner disablement proof（Python `PYTHON_STORAGE_CLEANUP_ENABLED=False` 生效）
3. cleanup authority 单链证明：只有一方执行清理
4. post-handoff rollback discoverability：切回 Python 后 Rust-produced artifacts 仍可发现

**5 个当前缺失原语**（来自 `audit_backend_rust_cleanup_handoff_missing_primitives.py`）：
1. Rust cleanup owner candidate mount scaffold（当前仅 preparation-only context）
2. Resolved compose storage visibility（当前仅 scaffold-only compose shape）
3. Live docker inspect evidence（不存在）
4. Owner-switch proof（不存在）
5. Post-handoff cleanup rollback drill artifact（不存在）

---

## 每类 artifact 的 handoff 证据要求

| 证据 | Export | Backup | Restore | Upload | Cleanup |
|---|---|---|---|---|---|
| Rust write proof | 需要 | 需要 | 需要 | 需要 | 需要 |
| Python stop-writing proof | 需要 | 需要 | 需要 | 需要 | 需要 |
| Rollback discoverability | 需要 | 需要 | 需要 | 需要 | 需要 |
| External storage sign-off | 需要 | 需要 | 需要 | 需要 | 需要 |
| Old-cleaner disablement | N/A | N/A | N/A | N/A | **需要** |

---

## 进入条件

- Storage migration ADR 至少 approval-ready，最好已 sign-off
- Mixed old/new artifact drill 已记录（已满足）
- 相关 runtime domains 已迁出（Phase D 中对应域）

## 退出条件

- Python rollback 后仍能发现、读取、下载、恢复 Rust-produced artifacts
- Old cleaner disablement proof 完整
- Cleanup authority 单链明确
- `route-owner-manifest-v0.md` storage/artifact owner 更新为 Rust

## 不适合并行

- Cleanup authority handoff（最后且串行）
- 各 artifact class 的 owner flip（按 Batch 顺序）

---

## Team 分配建议

| Lane | 角色 | 可并行 |
|---|---|---|
| E1 export | executor | 是（Batch A） |
| E2 backup | executor | 与 E1 部分并行 |
| E3 restore | executor | 是（Batch B） |
| E4 upload/media | executor | 是（Batch B） |
| E5 cleanup | executor | 串行（Batch C，最后） |
| E-verify | verifier | 每个 Batch 后 |
| E-docs | writer | 是 |

---

## 审计脚本

- `scripts/audit_backend_rust_storage_compatibility_truth.py`
- `scripts/audit_backend_rust_cleanup_authority_truth.py`
- `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`
- `scripts/audit_backend_rust_media_owner_truth.py`
- `scripts/audit_backend_rust_export_restore_owner_truth.py`
- `scripts/audit_backend_rust_storage_approval_readiness_truth.py`
- `scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py`
- `scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py`
- `scripts/audit_backend_rust_batch_a_live_candidate_selection.py`
- `scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`
- `scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py`
- `scripts/audit_backend_rust_storage_artifact_blocker_truth.py`
