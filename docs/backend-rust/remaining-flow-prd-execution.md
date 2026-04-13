# PRD — backend-rust full replacement remaining flow execution

## Goal
按当前 repo 真相推进 BlackBox backend-rust 剩余替换主线：从“narrow candidate-write + auth public-route hybrid + open approval/review gates”持续推进到 broad public `/api` cutover 与 Python retirement；适合并行的使用 team，其余由 leader 串行推进。

## Current truthful start state
- Phase 1 / 1.1 complete
- narrow Phase 3 candidate-write materially implemented
- `/api/v1/auth` 已进入 gateway default → Rust 的 hybrid route-family
- Phase 4 owner-boundary planning complete
- Phase 5 仍 blocked
- 当前最短板是 approval / review gates、remaining Python owners、以及 broader rollback/release proof

## Scope guardrail
- 这份 PRD 只定义 remaining-flow 的执行目标与顺序，不是阶段完成记录。
- 它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。
- 它不证明 broad public `/api` cutover、storage / artifact ownership handoff、或 Python retirement 已经发生。

## Ordered execution phases
1. Phase A approval/review closeout
2. Phase B auth/session hybrid closeout
3. Gate B.5 deploy split remaining rollback/release proof
4. Phase C remaining public read + control-plane contract internalization
5. Phase D Python job runtime replacement by domain
6. Phase E storage / artifact ownership handoff
7. Phase F remaining public route-family migration + broad public `/api` route-owner cutover
8. Phase G Python retirement / Phase 5 decommission

## Hard stop rules
- 不得把 auth hybrid 夸大为 broad public `/api` cutover 或 Python retirement
- Python 持有任一生产写路径时，Alembic 仍是唯一 schema migration author
- broad public `/api` cutover 前，必须先完成 approval closeout、auth hybrid closeout、Gate B.5 剩余 proof、route-family batch approval
- 任何 domain owner flip 必须由 leader 串行控制
- 若某阶段完成定义依赖外部 approver review/sign-off 且当前 session 无法代办，则该阶段只能收口到 approval-ready + state preserved，并显式报告 blocker
