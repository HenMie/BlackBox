# Relationship Archive Phase 1 review

Date: 2026-03-20
Worker: worker-3
Scope: review/documentation lane for `.omx/plans/prd-frontend-relationship-archive-phase1-team-20260320T032741Z.md`

## Verdict

Phase 1 is **not yet fully aligned** with the PRD/test-spec baseline.

- **Settings** is the closest to spec and already preserves the required compatibility contracts.
- **Chat** still misses the required continuation-first desktop no-selection state for existing users.
- **Social** still duplicates framing between the route header and the feed context card.

## Route review

### `/settings`

Status: **mostly aligned**

Evidence:
- Overview-first archive-management framing exists in `frontend/src/components/settings/settings-workspace.tsx`.
- Desktop sidebar + mobile switcher preserve `panel=` routing through `handleSelectPanel()` and `updatePanelRoute()`.
- Compatibility redirects still exist in:
  - `frontend/src/app/settings/profiles/page.tsx`
  - `frontend/src/app/settings/tokens/page.tsx`
- Direct `/settings/stickers` compatibility page and back link still exist in `frontend/src/app/settings/stickers/page.tsx`.
- Focused verification passed for settings workspace tests/lint/typecheck.

Notes:
- Current copy already reads like archive management, not a legacy heading inventory.
- Existing `e2e/tests/settings.spec.ts` and parts of `navigation.spec.ts` / `backup.spec.ts` are stale versus the new overview contract.

### `/`

Status: **not yet aligned**

Blocking evidence:
- In `frontend/src/app/page.tsx`, desktop no-selection users still fall back to `ChatOnboardingState`.
- The CTA is only provided when `!hasCharacters`; existing users with characters but no active conversation get no explicit continuation-first action from this branch.

PRD conflict:
- Violates the requirement that existing users with characters/conversations should see a clear continuation affordance instead of a generic empty state.

### `/social`

Status: **partially aligned, still blocked**

Blocking evidence:
- `frontend/src/app/social/page.tsx` renders a header with kicker/title/description.
- `frontend/src/components/moments-feed.tsx` renders another context card with a second kicker/title/description block.
- Both branches still repeat the same framing pattern, especially in the default / empty states.

PRD conflict:
- Violates the requirement to reduce duplicate framing rather than restyling it twice.

## Test/spec review

### Good
- `frontend/tests/components/settings-workspace.test.tsx` already reflects the overview-panel model and passed locally.
- Current settings implementation preserves the deep-link contract the PRD calls out.

### Still stale versus Phase 1 PRD
- `e2e/tests/settings.spec.ts`
  - still expects old section headings and quick-nav pills
  - still treats overview stickers/tokens links as required
- `e2e/tests/navigation.spec.ts`
  - still checks removed `/settings/memory`
- `e2e/tests/backup.spec.ts`
  - still anchors backup visibility to the old `/settings` default-page heading model

## Verification evidence

Environment bootstrap:
- `cd frontend && npm ci` -> installed missing worktree dependencies successfully

Focused checks:
- `cd frontend && npm test -- --run tests/components/settings-workspace.test.tsx` -> PASS (7 tests)
- `cd frontend && npm run lint -- src/components/settings/settings-workspace.tsx src/components/settings/settings-workspace-primitives.tsx tests/components/settings-workspace.test.tsx` -> PASS
- `cd frontend && npx tsc --noEmit` -> PASS

## Recommended next integration order

1. Fix chat no-selection continuation state for existing users.
2. Collapse social route/header duplication so only one framing block owns the state context.
3. Rewrite stale settings/navigation/backup e2e assertions to the Phase 1 narrowed settings contract.
4. Re-run combined targeted verification and then collect final desktop/mobile screenshots for `/`, `/social`, `/settings`.
