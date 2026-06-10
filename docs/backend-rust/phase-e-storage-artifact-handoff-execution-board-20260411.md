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
| Restore trigger/execution | hybrid trigger (Rust exact-match ingress/job emitter + Python worker/runtime closeout) | **已有 public exact-match restore trigger ingress + Rust restore-start job-emitter；无 Rust restore executor / stage-and-swap writer** | `nginx.conf`, `rust/crates/api-shell/src/public_api/backup.rs`, `rust/crates/api-shell/src/candidate_write.rs`, `backend/app/services/backup_restore.py` |
| Upload path / media | Python-mounted route with Rust candidate_write list/upload/delete helpers | **已有 Rust metadata-guarded storage-path materializer + internal file write-new/delete/visibility prep primitive（file write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches） + internal MediaAsset create/delete/list/lookup prep primitive + internal MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool primitive + internal upload create/delete composite prep primitive + generated-image rollback visibility prepare evidence as prep-only delete-request materialization（candidate_write 接收 Python 已检测 MIME + allowed prefixes，并重检 dangerous extension / allowed-prefix 后生成相对路径；Rust upload composite 也会对 common PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload byte signatures 做 claimed MIME mismatch guard；candidate_write 模式下 user-upload/generated-image branches 可调用 Rust upload composite prep helper 写入文件 + `MediaAsset` 并直接使用 Rust 返回的 asset payload（仅做 owner mismatch guard，不再回查 Python DB），generated-image candidate_write branch 也可调用 Rust MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool，且 link failure 会回滚刚创建的 Rust upload composite asset/file，user-upload delete branch 也可调用 Rust file+MediaAsset delete composite prep helper 删除文件并删除可见 asset row，candidate_write 模式下 public list 已直接使用 Rust MediaAsset list truth 并做 owner guard，serve 已用 Rust lookup + Rust visibility 作 metadata/visibility gate，delete 已用 Rust lookup 作 metadata/ownership gate（focused regressions now pin that successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete；仍低于 route-family ownership handoff）；file write/delete、MediaAsset create/delete/list/lookup、MessageMedia link with same-user owner gate prep 与 upload create/delete composite 仍低于 media route-family/generated-image owner handoff）** | `backend/app/services/media.py`, `backend/app/services/rust_candidate_write.py`, `rust/crates/api-shell/src/media_storage_path.rs` |
| Cleanup authority | Python | Rust backup/export retention cleanup primitive plus restore staging and generated-image retention candidate coverage（prep；no owner switch） | `backup_catalog.py::cleanup_old_backups/exports`; `rust/crates/api-shell/src/cleanup_plan.rs` narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives and export cleanup to canonical `{job_id}.tar.gz` UUID archives while covering restore staging scratch dirs and generated-image upload candidates; `candidate_write.rs` can delete those candidate_write-gated retention candidates inside Rust execution |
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
6. isolated local repo-head export rollback discoverability proof 已记录：`.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json` 证明同一 repo-head drill 中切回 Python rollback target 后，separate rollback-supplement Rust-produced export job/list/download 均返回 200；但这仍不是 published/shipped release-path proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
7. truthful artifact-worker published baseline / rollback pair 已闭合：`.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` 证明 `v0.2.12` / `v0.2.13` 对 `blackbox-rust-export-worker` 与 `blackbox-rust-backup-worker` 的 release tag、workflow success、以及 per-unit Docker manifest 都已存在，且 `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` 进一步证明 artifact-worker image-tag rollback drill 可在这对已发布 tags 上完成；但这仍不是 published/shipped release-path live export write proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
8. published exact-match Batch A artifact-worker truth 现已记录：`scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py` 与 `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` 证明 published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set 可跑通 exact-match export/backup；`.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` 记录 same-artifact Python rollback discoverability；`.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/summary.json` 与 `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json` 进一步给出 worker-down / rust-only exact-match historical candidate evidence；当时的 `07-restore-trigger-for-backup.json` 返回 502 只作为 published `v0.2.13` 历史 stop-line，当前 repo-head 已单独把 exact `POST /restore` ingress/job-emitter 切到 Rust；`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json` 进一步证明 rust-only export/backup same-artifact writer attribution；`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json` 进一步把 published rollback job ids (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) 与 rust-only writer-attribution job ids (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`) 分层记录，防止把当前证据误合并成 final stop-writing acceptance；相同 backup filename/date 也不能把两组 job id 合并成同一 acceptance artifact。这把剩余 gap 收窄到 final Phase E-wide Python stop-writing claim acceptance、backup cleanup-coupled handoff acceptance、external sign-off、以及 non-Batch-A lanes，而不再是“缺 published release-path smoke”。

**仍必须完成**：
1. gateway exact-match public `POST /api/v1/data/export` traffic owner flip（shipped path）已记录，仍需保持 rollback target explicit
2. `GET /api/v1/data/export/{job_id}/download` owner-flip 已记录；继续把 storage/artifact handoff、Python stop-writing proof、rollback discoverability 保持为显式 non-claim stop-line
3. current local repo-head rollback discoverability evidence 只能作为补充：published/shipped release-path rollback target 仍需单独保持 explicit
3. complete Rust replacement for `trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir` on the shipped public path
4. export list visibility / discoverability 在 real Rust write 后与 Python 语义一致
5. completion-grade published/shipped export write proof 仍需单独成立：当前已发布 pair + published-tag restart drill 只能证明 artifact-worker release target 与 image-tag rollback target 存在，不能替代真正的 shipped-path Rust write proof、Python stop-writing proof、或 real-handoff rollback discoverability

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
- Python `backup_cron_task` 在 `candidate_write` 模式下已改为调用 `create_candidate_backup_start(...)`，不再直接调用 `create_backup(...)` + `cleanup_old_backups_if_enabled(...)`；focused regression now guards that cron candidate branch skips Python archive creation and cleanup, and repo-head now validates the Rust backup-start response identity (`job_id` / `status` / `target_date`) before recording cron success
- 当前 shipped public `/api/v1/data/backup` exact-match route 已落到 Rust，`backend/app/constants.py` 已有 `JobType.BACKUP`
- Rust 已有 backup public trigger + internal backup artifact primitive：public `trigger_backup`、`backup_artifact` candidate domain、backup start/execute request、queue/worker lane、以及 `/_internal/candidate-write/backup/start`
- Python candidate-write backup start acceptance now validates the Rust start
  response identity before public materialization: non-nil `job_id`,
  `status == "pending"`, and exact `target_date` must match the request. This
  hardens producer-transfer prep only; it is not storage/artifact ownership
  handoff.
- repo-local shipped backup root 现在已有一条更窄的 Rust archive writer + list-visibility parity regression：`storage_mixed_artifact_probe` 复用 Rust `write_storage_archive(...)` 在正常 backup root 下产出 Rust-compatible archive，随后 Python `list_backups(...)` 与 `GET /api/v1/data/backups` 都能列出该 archive shape
- isolated local repo-head backup live proof 已记录：`.omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json` 证明本地 `blackbox-rust-api` + `blackbox-rust-backup-worker` + `blackbox-gateway` 可完成 gateway exact-match backup 并让 job/list 可见
- isolated local repo-head backup rollback discoverability proof 已记录：`.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json` 证明同一 repo-head drill 中切回 Python rollback target 后，separate rollback-supplement Rust-produced backup job/list/restore trigger 均返回 200；但这仍不是 published/shipped release-path proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
- truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` 现已覆盖 `blackbox-rust-backup-worker`：published release tags and per-unit Docker manifests are both present for the audited set，且 `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` 证明 published-tag restart drill proves image-tag rollback across that artifact-worker pair。但这仍不是 published/shipped release-path backup write proof、Python stop-writing proof、external sign-off、或 full storage/artifact handoff
- published exact-match Batch A artifact-worker truth 现已记录：`scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py` 与 `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` 证明 published `v0.2.13` exact-match export/backup 已可直接跑通；`.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` 记录 same-artifact Python rollback discoverability；`.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/summary.json` 与 `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json` 进一步给出 worker-down / rust-only exact-match historical candidate evidence；当时的 `07-restore-trigger-for-backup.json` 返回 502 只作为 published `v0.2.13` 历史 stop-line，当前 repo-head 已单独把 exact `POST /restore` ingress/job-emitter 切到 Rust；`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json` 进一步证明 rust-only export/backup same-artifact writer attribution；`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json` 进一步把 published rollback job ids (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) 与 rust-only writer-attribution job ids (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`) 分层记录，防止把当前证据误合并成 final stop-writing acceptance；相同 backup filename/date 也不能把两组 job id 合并成同一 acceptance artifact。该 bundle 仍不是 final Phase E-wide Python stop-writing acceptance、cleanup-coupled backup handoff acceptance、external sign-off、或 full Phase E completion
- backup public trigger owner 与 cron producer 都已转到 Rust，且 branch-level tests now guard the candidate paths against Python AsyncJob/TaskIQ enqueue/archive/cleanup emission；但 storage/artifact owner chain、rollback discoverability、以及完整 handoff proof 仍未完成
- current local repo-head backup rollback discoverability evidence 只能作为补充：虽然 published/shipped artifact-worker baseline / rollback pair 与 published-tag restart drill 已闭合，但真正的 shipped-path backup write proof、Python stop-writing proof、和 external sign-off 仍未完成
- 因此 E2 当前已从 manual-only 推进到 **manual + cron backup producer transferred + repo-local Rust archive/list parity landed + branch-level non-Python-writer guards landed**，但仍不是 final Python stop-writing proof、storage/artifact handoff、也不是 Phase 5 proof

### Batch B: Restore + Upload/Media

#### E3: Restore readability + stage-and-swap parity

**必须完成**：
1. Rust restore execution 等价实现
2. stage-and-swap safety parity
3. import/restore status closeout

**当前 repo truth / remaining stop-lines**：
- Python `POST /api/v1/data/restore` router 仍保留为 direct/rollback target；gateway exact-match `location = /api/v1/data/restore` 现在可把生产 ingress 送到 Rust，Rust public restore trigger 会在 backup 存在性校验通过后调用 candidate_write `/_internal/candidate-write/restore/start` 创建 `AsyncJob(job_type=restore)` 并把 `app.services.backup:restore_user_task` 投递回 Python TaskIQ 队列；candidate_write 关闭或网关回滚时仍保留原 Python 本地 job 创建 + `restore_user_task.kiq(...)` fallback
- Python candidate-write restore start acceptance now validates the Rust start
  response identity before public materialization: non-nil `job_id`,
  `status == "pending"`, and the exact restore-start public message must match
  the route contract. Export start uses the same non-nil job/status/message
  guard. These are route-prep response guards only; restore runtime, import
  closeout, and storage/artifact ownership remain Python-owned.
- Python `restore_user_task` 仍负责 AsyncJob `running/completed/failed` closeout；focused service regression 现在锁定 completed/failed job result/error closeout 仍由 Python task 执行，作为 future restore runtime transfer 前的 closeout parity guard
- Rust `restore_closeout_plan::plan_restore_job_closeout(...)` 现在只预演 completed/failed result/error_message closeout 形状，`plan_restore_runtime_closeout(...)` 只预演 `restoring -> active` user-status reset plus job closeout 形状，并通过 internal `/_internal/candidate-write/restore/closeout-plan` adapter 暴露 non-mutating closeout plan；保持在 prep-only 层，未接管 `restore_user_task`
- `restore_from_backup(...)` 仍负责 `user.status = "restoring" -> "active"`、`_wipe_and_import(...)`、fallback `_extract_upload_files(...)`、以及 post-restore vector rebuild enqueue；candidate_write 下可在 matched Rust preflight 后调用 internal Rust upload-stage helper；request-scoped import path 现在只在 `import-{user_id}-*.tar.gz` tmp basename 与 `settings.STORAGE_PATH/tmp` 边界同时匹配时调用 internal `/_internal/candidate-write/restore/import-archive-preflight` / `/_internal/candidate-write/restore/import-upload-stage`，仍由 Python `import_user_data(...)` 驱动 DB mutation、status closeout 与 fallback upload extraction；restore/import 仍由 Python restore runtime/closeout 驱动
- import 仍是 request-scoped `import_user_data(...)` closeout，不是单独 Rust/TaskIQ restore runtime
- 当前 landed Rust slice 已扩展为 internal `backup_restore_vector_rebuild_followup` helper + candidate_write restore-start job-emitter prep helper（会在 service lookup / ownership gate / enqueue 前拒绝非 basename `.tar.gz` archive filename） + internal `/_internal/candidate-write/restore/archive-preflight` adapter with `user_id`/`filename` identity echo validation + internal `/_internal/candidate-write/restore/closeout-plan` adapter + Rust public restore trigger exact-match ingress/job-emitter helper（会在 backup-list lookup / restore-start service lookup 前拒绝非 basename `.tar.gz` archive filename） + restore_archive readability/import/profile/normalization/preflight/stage prep + restore_closeout_plan completed/failed closeout shape plus user-status reset prep with `user_id`/`job_id` identity echo validation；仍低于 restore execution/runtime handoff
- Rust public `/api/v1/data/restore` handler 现在是 exact-match ingress/job-emitter helper，会先拒绝非 basename `.tar.gz` archive filename，再用 Rust backup-list truth 验证存在性，然后调用 candidate_write restore-start；internal `/_internal/candidate-write/restore/archive-preflight` 现在会把 user backup root 下的 `.tar.gz` basename 映射到 Rust `plan_restore_archive_preflight(...)`，返回非破坏性的 archive/import/normalization/upload replacement-risk summary，但不执行 restore；Python `restore_from_backup(...)` 现在会把该 Rust preflight 与 Python 实际解析出的 archive/import/upload plan 做非破坏性 parity guard，并要求 preflight 回显的 `user_id`/`filename` 匹配请求，identity mismatch/drift 只记录 warning 并继续 Python restore runtime；internal `/_internal/candidate-write/restore/upload-stage` 可在 matched preflight 之后调用 Rust stage/backup upload swap helper，response drift、identity mismatch 或 candidate_write failure 会回退 Python upload extraction；Rust `restore_archive::inspect_restore_archive(...)` 现在可读取 `data.json` table keys 并验证 `uploads/` tar entry safety，`plan_restore_import_from_archive(...)` 可预演 import table row counts、rebuild character ids、user-profile retention、legacy sticker tag migration、AICharacter profile-field clears、conversation default-profile backfill 与 restorable user metadata fields，`plan_restore_archive_preflight(...)` 可把 archive readability、import row plan、profile/normalization retention、rebuild ids 与 upload-stage replace risk 合成非破坏性 preflight summary，`stage_restore_upload_files(...)` 现在也可通过 internal candidate_write upload-stage adapter 在 Python restore runtime 下执行 deterministic stage/backup swap，并且会在触碰 stage/backup/uploads 目录前复用 archive inspection 验证 `data.json` 与 upload entry safety；request-scoped import path 现在只在 `import-{user_id}-*.tar.gz` tmp basename 与 `settings.STORAGE_PATH/tmp` 边界同时匹配时调用 internal `/_internal/candidate-write/restore/import-archive-preflight` / `/_internal/candidate-write/restore/import-upload-stage`，仍由 Python `import_user_data(...)` 驱动 DB mutation、status closeout 与 fallback upload extraction；nginx / route-owner manifest 现在只把 exact `POST /api/v1/data/restore` trigger ingress / job emitter 交给 Rust；`POST /import`、restore worker/runtime、archive/import closeout 与 storage/artifact rollback 仍未交给 Rust
- repo-local restore ingress compatibility 现在也已有一条更窄回归：当 Rust-compatible archive filename 位于正常 backup root 下时，`POST /api/v1/data/restore` 可通过 restore trigger ingress 接受并成功入队；本轮 exact-match route-owner split 只扩大 ingress/job-emitter，不扩大 restore execution
- 因此 E3 当前不证明 restore runtime ownership handoff、Rust-side stage-and-swap parity、import/restore closeout handoff、或 storage/artifact owner handoff

#### E4: Upload / media path compatibility

**必须完成**：
1. Rust upload path generation 等价 `media.py` 逻辑
2. MIME detection / dangerous extension rejection parity
3. filesystem boundary enforcement

**当前 repo truth / remaining stop-lines**：
- `/api/v1/media` 仍由 Python router 挂载；candidate_write 下 list/upload/delete 已可走 Rust list/upload/delete helpers，但 fallback、rollback target、generated-image owner 与 route-family manifest 仍不是完整 Rust ownership handoff
- `media.py` 仍负责 production/candidate_write upload composites 的 MIME detection、dangerous extension rejection、storage path resolution、以及 public route fallback file save/delete；direct Rust public upload sidecar 现在会在 DB boundary 前解析 common image/pdf/video/audio byte signatures（仍低于 gateway owner transfer），candidate_write 模式则继续把 Python 已检测 MIME + allowed prefixes 交给 Rust `/_internal/media/storage-path/materialize` 做 metadata guard + relative storage-path materialization，并额外暴露 `/_internal/media/file/write` / `/_internal/media/file/delete` 作为 internal file write-new/delete/visibility prep helper（write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches），暴露 `/_internal/media/asset/create` 作为 internal MediaAsset create prep helper，暴露 `/_internal/message-media/link` 作为 internal MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool，并暴露 `/_internal/media/upload/create` 作为 internal file+MediaAsset upload composite prep helper（含 common PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload byte-signature mismatch guard）、`/_internal/media/upload/delete` 作为 internal file+MediaAsset delete composite prep helper。candidate_write 模式下 user-upload/generated-image branches 可调用 Rust upload composite prep helper 写入文件 + `MediaAsset` 并直接使用 Rust 返回的 asset payload（仅做 owner mismatch guard，不再回查 Python DB），generated-image candidate_write branch 也可调用 Rust MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool，且 link failure 会回滚刚创建的 Rust upload composite asset/file，user-upload delete branch 也可调用 Rust file+MediaAsset delete composite prep helper 删除文件并删除可见 asset row（仍低于 route-family ownership handoff）；candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete 仍低于 route-family ownership，focused regressions now pin that successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete；Python fallback upload/delete、fallback DB delete、rollback target、route-family manifest 仍保持 Python owner
- `image_gen.py` 仍负责 detached image job create/execute；fallback 仍走 Python `save_file(...)` + `MediaAsset` + `db.add(MessageMedia(...))`，candidate_write branch 现在可调用 Rust upload composite prep helper 写入文件 + `MediaAsset` 并直接使用 Rust 返回的 asset payload（仅做 owner mismatch guard，不再回查 Python DB），并可调用 Rust MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool；如果 link 失败，Python job wrapper 会调用 Rust upload-delete composite 回滚刚创建的 asset/file，避免生成图 link 失败后留下 orphaned candidate artifact；但仍不是 generated-image storage ownership transfer 或 `MessageMedia` ownership handoff
- 当前已有 direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary + Rust upload/media metadata-guarded storage-path materializer + internal file write-new/delete/visibility prep primitive（file write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches） + internal MediaAsset create/delete/list/lookup prep primitive + internal MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool primitive + internal upload create/delete composite prep primitive + generated-image rollback visibility prepare evidence as prep-only delete-request materialization + Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard including PNG complete IHDR chunk boundary, JPEG SOF, GIF complete logical screen, WebP sized primary chunks, PDF version line header, known sized MP4 video ftyp boxes, AVIF/M4A-family sized ftyp boxes, WebM EBML-sized DocType, MP3 ID3v2 declared payload/MPEG frame-length, AAC ADTS frame header, WAV RIFF-sized fmt chunk, Ogg page header plus laced payload, and FLAC STREAMINFO block payload and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool，且 user-upload/generated-image candidate_write upload-composite payload-return prep branches、user-upload candidate_write delete-composite prep branch 与 generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool 已接入，并且 generated-image link failure rollback 会删除刚创建的 Rust upload composite asset/file；且 declared common image/pdf/video/audio MIME unknown-signature guard 已覆盖常见 PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload 声明但仍不是 full libmagic-equivalent Rust byte-level MIME detection；但没有 full libmagic-equivalent Rust byte-level MIME detection handoff、media route-family-complete upload/delete/list owner、public-route-wired `MessageMedia` ownership、generated-image storage owner、或 public route-family owner flip
- 因此 E4 当前只证明 upload/media metadata guard + storage-path materializer parity prep + direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary + internal file write-new/delete/visibility prep（file write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches） + internal MediaAsset create/delete/list/lookup prep + internal MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool + internal upload create/delete composite prep + Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard including PNG complete IHDR chunk boundary, JPEG SOF, GIF complete logical screen, WebP sized primary chunks, PDF version line header, known sized MP4 video ftyp boxes, AVIF/M4A-family sized ftyp boxes, WebM EBML-sized DocType, MP3 ID3v2 declared payload/MPEG frame-length, AAC ADTS frame header, WAV RIFF-sized fmt chunk, Ogg page header plus laced payload, and FLAC STREAMINFO block payload and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool，以及 public list Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family handoff + successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read + missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete + user-upload/generated-image candidate_write upload-composite payload-return prep branches + user-upload candidate_write delete-composite prep branch + generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool + generated-image link failure rollback deletes the just-created Rust upload composite asset/file；不证明 upload/media runtime/storage ownership handoff、public filesystem boundary handoff、full byte-level MIME detection handoff、route-family-complete public-route-wired `MediaAsset` ownership、`MessageMedia` ownership、或 generated-image storage ownership transfer

### Batch C: Cleanup Authority Handoff（最后）

#### E5: Cleanup authority single-chain transfer

**必须完成**：
1. Rust cleanup 等价实现（当前已有 backup `YYYY-MM-DD.tar.gz` archive cleanup、export canonical `{job_id}.tar.gz` UUID archive cleanup、restore staging scratch dir coverage、generated-image candidate coverage 与 candidate_write-gated retention cleanup primitive；仍无 cleanup-handoff runner；standalone cleanup owner switch 仍为 default-off）
2. old cleaner disablement proof（Python `PYTHON_STORAGE_CLEANUP_ENABLED=False` 生效）
3. cleanup authority 单链证明：只有一方执行清理
4. post-handoff rollback discoverability：切回 Python 后 Rust-produced artifacts 仍可发现

**5 个当前缺失原语**（来自 `audit_backend_rust_cleanup_handoff_missing_primitives.py`）：
1. Rust cleanup owner candidate mount scaffold（当前仅 preparation-only context；backup/export/restore-stage/generated-image retention cleanup primitive 不是 owner switch）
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
