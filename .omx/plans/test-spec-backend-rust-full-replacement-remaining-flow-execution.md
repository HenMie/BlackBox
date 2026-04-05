# Test Spec — backend-rust full replacement remaining flow execution

## Success criteria
- 每阶段都有可读的 blocker burn-down 证据，而不是只增加 docs/commits
- Phase A 完成时：
  - route-owner approval packet / shadow sample-set / job-storage ADR 的 reviewer-facing state 已收口
  - auth hybrid 已被准确纳入 packet / blocker / README 真相
- Phase B 完成时：
  - `/api/v1/auth` hybrid owner chain、rollback target、verification path、approval scope 都已明确
  - opt-in auth smoke / gateway E2E / manual checklist 形成闭环
- Gate B.5 完成时：
  - 验证焦点不再停留在 split topology existence，而是已经补到 broader rollback/release proof
- 每个 runtime/storage/public route handoff 都有：owner chain、rollback target、verification evidence
- 最终 Phase G 完成时：Python backend / TaskIQ runtime / auth fallback / cleanup authority 全部退役

## Scope guardrail
- 这份 test spec 只定义 remaining-flow 后续执行必须满足的验收条件，不是阶段完成证明。
- 它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。
- 它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。

## Verification policy
- docs-only phase：markdown truth alignment + checklist state + cross-doc consistency
- auth closeout phase：Rust auth unit tests + opt-in integration smoke + optional gateway E2E + rollback runbook consistency
- code/runtime phase：targeted pytest + cargo test/check/clippy + relevant e2e/rollback drills
- team phase：每 lane 必须提交 exact changed files + exact verification commands + PASS evidence
- leader 收口前必须再次确认：无 overclaim、no pending blocker hidden by docs-only movement

## External blocker rule
若某阶段的完成定义明确依赖外部 approver review/sign-off，且当前 session 无法代办，则该阶段在仓库侧收口到“approval-ready + state preserved”，并将该外部依赖显式报告为 blocker。
