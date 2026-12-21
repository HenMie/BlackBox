# Product

<!-- impeccable:product-schema 1 -->

## Platform

ios

## Users

Primary users use BlackBox as a long-running relationship and communication
product. They return to ongoing conversations expecting tone, memory, identity,
and relationship context to remain continuous instead of feeling reset on each
session. **100% of end-user functionality lives in the native iOS client** (on
both iPhone and iPad) — including chat (with in-place edit, server-side search,
keepsake bookmarks, Markdown/JSON export, archiving, and quick model tuning),
thinking/reasoning view, chat history import, characters, transparent memories
(including Hindsight mental models and operation tracking), diaries, two-way
moments, media gallery, calendar, prompt templates, stickers, usage analytics,
self-service password change, and self-service data backup/export/restore/archive
import. End users never need to open the web app.

Secondary users are system administrators who manage user accounts, model
providers, model catalog & task defaults, error logs, audit logs, and system
settings. They work exclusively in the web frontend (`frontend/`), which
enforces strict administrator-only authentication and rejects non-admin logins.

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
  and landscape left/right, iPad four orientations, display name「黑匣子」,
  version `0.5.1 (2)`, bundle ID `com.henmie.blackbox`). The current release
  goal is a reproducibly verifiable unsigned Prod archive and unsigned IPA
  packaged from it; Apple signing, signed export, and TestFlight are out of
  scope for this stage.
- The web frontend (`frontend/`, Next.js 16) is strictly the administrator
  management console (`/admin/*`, `/auth/login`, `/forbidden`), not a consumer
  client; non-admin logins are blocked before storing credentials.
- The Rust workspace (`rust/`) is the production backend; `backend/` is legacy
  code and not a destination for new features.
- The OpenAPI contract flows from Rust source to the docs snapshot to the two
  iOS copies (`ios/Contracts/openapi.json` and the Networking package copy);
  all three must stay structurally identical and are gated by
  `make check-ios-contract`.
- Standard workflows: `make dev` for the full local stack,
  `make ios-archive-gate IOS_API_BASE_URL=...` for the release gate.

## Capabilities and Constraints

- iOS stack: Swift 6, SwiftUI, iOS 26 minimum with iOS 27 HIG & Liquid Glass
  conformance (native `.glassEffect` floating chrome, `ConcentricRectangle`
  nested geometry, `.sidebarAdaptable` tab bar, `horizontalSizeClass`-driven
  readable-width adaptivity, hardware keyboard shortcuts, and Increase Contrast
  / Reduce Transparency color support); `ios/project.yml` (XcodeGen) is
  the single source of truth for the Xcode project. Local SPM packages:
  DesignSystem, Networking, Persistence; MarkdownUI for diary detail
  rendering.
- Configuration model: Dev allows explicit loopback HTTP only; Prod accepts
  optional `IOS_API_BASE_URL` injected at archive time (must be an absolute
  HTTPS URL when set; empty means first launch opens the dedicated server setup
  screen), with no ATS exemptions. Configuration errors surface directly and
  never fall back to localhost.
- Token lifecycle, serialized 401 refresh, idempotent writes, and SSE
  reconnect are covered by deterministic unit tests; integration tests are a
  manual channel that requires a real Rust backend and must not be treated as
  CI evidence.
- AppIcon（「匣 · 白文印章」light/dark/tinted 1024x1024, no alpha）is committed
  under `ios/BlackBox/Assets.xcassets/AppIcon.appiconset/`, and CI runs the
  contract check, IPA packaging self-test, Dev/Prod simulator unit tests, and
  unsigned Prod archive + IPA verification with `https://archive.invalid`.

Undecided / explicitly out of scope for now: Apple Developer Team,
certificates, provisioning profiles, signed IPA export and TestFlight, Privacy
Manifest, App Store metadata, APNs, and dynamic images.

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

- `DESIGN.md` & `docs/ios/appicon.md` — finalized design language and
  committed「匣 · 白文印章」AppIcon: 杏茶 palette (accessibility-calibrated
  light primary `#A95536` / dark `#D98F6B`, dark background `#1C1A17`), Liquid
  Glass material discipline, dark mode included, `✦` brand signature, derived
  tokens (`bbDanger`, `bbSeparator`, `bbOnAccent`).
- `ios/Contracts/openapi.json` — vendored API snapshot;
  `docs/ios/archive-gate.md` — archive gate reference;
  `docs/ios/unsigned-ipa-release.md` — unsigned IPA release contract;
  `docs/ios/appicon.md` — App Icon specification and landing tooling.

Absences future work must not fabricate: no real production API URL in the
repo, no Apple signing credentials, no testimonials, press, or usage metrics.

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
