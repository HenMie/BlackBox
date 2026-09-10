# Product

<!-- impeccable:product-schema 1 -->

## Platform

ios

## Users

Primary users use BlackBox as a long-running relationship and communication
product. They return to ongoing conversations expecting tone, memory, identity,
and relationship context to remain continuous instead of feeling reset on each
session. Their primary surface is the native iOS client, on both iPhone and
iPad.

Secondary users are power users and admins who manage prompts, model presets,
backups, token usage, profiles, and operational state. They work in the web
frontend, which serves as the admin backend for the product. Those workflows
must stay accessible and trustworthy while remaining visually secondary to the
communication experience.

## Product Purpose

BlackBox helps users continue emotionally continuous conversations, create or
manage relationship threads, preserve context over time, and keep advanced
AI/provider controls understandable without turning the product into a generic
AI dashboard.

Success means the native iOS app first reads as a refined modern chat and
social product: easy to return to, clear about memory and status, quick to
recover from empty or error states, and calm enough for repeated daily use.

## Positioning

A relationship-first companion built on long continuity: memory, identity,
tone, and relationship context persist across sessions as one ongoing
relationship, and that state stays visible and recoverable — not a stateless
chat tool with a settings page.

## Operating Context

- Primary surface: the native SwiftUI app in `ios/` (iOS 26+, iPhone portrait
  and iPad four orientations, version `0.5.0 (1)`, bundle ID
  `com.henmie.blackbox`). The current release goal is a reproducibly
  verifiable unsigned Prod archive; Apple signing, IPA export, and TestFlight
  are out of scope for this stage.
- The web frontend (`frontend/`, Next.js 16) is the admin/management backend
  surface, not a second consumer client.
- The Rust workspace (`rust/`) is the production backend; `backend/` is legacy
  code and not a destination for new features.
- The OpenAPI contract flows from Rust source to the docs snapshot to the two
  iOS copies (`ios/Contracts/openapi.json` and the Networking package copy);
  all three must stay structurally identical and are gated by
  `make check-ios-contract`.
- Standard workflows: `make dev` for the full local stack,
  `make ios-archive-gate IOS_API_BASE_URL=...` for the release gate.

## Capabilities and Constraints

- iOS stack: Swift 6, SwiftUI, iOS 26 minimum; `ios/project.yml` (XcodeGen) is
  the single source of truth for the Xcode project. Local SPM packages:
  DesignSystem, Networking, Persistence; MarkdownUI for diary detail
  rendering.
- Configuration model: Dev allows explicit loopback HTTP only; Prod accepts
  absolute HTTPS URLs only, injected at archive time via `IOS_API_BASE_URL`,
  with no ATS exemptions. Configuration errors surface directly and never fall
  back to localhost.
- Token lifecycle, serialized 401 refresh, idempotent writes, and SSE
  reconnect are covered by deterministic unit tests; integration tests are a
  manual channel that requires a real Rust backend and must not be treated as
  CI evidence.
- AppIcon is not yet committed, so CI runs the contract check and iPhone/iPad
  tests only; the full archive job stays disabled until the icon lands.

Undecided / explicitly out of scope for now: Apple Developer Team,
certificates, provisioning profiles, IPA and TestFlight, Privacy Manifest,
App Store metadata, APNs, dynamic images, and server-side token revocation
UX.

## Brand Commitments

- Personality: 淡雅、温暖、可信 — calm, intimate, polished, quietly premium.
- One unified design language across platforms, led by the iOS client: the
  finalized iOS design language (`tmp/ios-app-design-language.md`, v1.0 定稿)
  is the standard, and the web admin follows it instead of maintaining a
  separate visual identity.
- Anti-references: generic AI SaaS dashboards; backend/admin console chrome as
  the dominant product personality; purple-on-white AI styling, neon futurism,
  and loud glassmorphism; decorative theme styling that overwhelms the
  communication workflow; literal WeChat or Instagram cloning; loud
  novelty-oriented "Chinese style" pastiche.

## Evidence on Hand

- `tmp/ios-app-design-language.md` — finalized (v1.0 定稿) design language:
  杏茶 palette (primary `#C96F4A`), Liquid Glass material discipline, dark
  mode included, `✦` brand signature, derived tokens (`bbDanger`,
  `bbSeparator`, `bbOnAccent`).
- `tmp/ios-app-ui-outline.md`, `tmp/ios-app-page-specs.md`,
  `tmp/ios-app-phase2-plan.md`, `tmp/ios-app-phase3-roadmap.md` — UI outline
  and delivery plans.
- `tmp/design-preview-apricot.html` — palette preview page used for visual
  confirmation of the 杏茶 direction.
- `ios/Contracts/openapi.json` — vendored API snapshot;
  `docs/ios/archive-gate.md` — archive gate reference;
  `docs/ios/appicon.md` — App Icon concept, prompts, and落库 tooling.

Absences future work must not fabricate: no committed AppIcon, no real
production API URL in the repo, no testimonials, press, or usage metrics.

## Product Principles

1. iOS client first: the native app is the product and the web frontend is
   its admin backend; one design language, iOS-led.
2. Communication first: the main experience reads as a modern chat/social
   product before it reads as an AI tool.
3. Continue when possible, create when necessary: returning users are guided
   back into existing relationships; empty states make creation obvious.
4. Tooling recedes, trust remains: model, token, memory, provider, and
   recovery state stay explicit but visually secondary.
5. Consumer polish over AI tropes, with accessibility (WCAG AA, reduced
   motion, no color-only state) treated as part of refinement.

## Accessibility & Inclusion

Target WCAG AA. Keep focus states visible, support keyboard navigation,
respect reduced motion, and ensure status, memory, recovery, and error states
are communicated through text or structure rather than color alone.
