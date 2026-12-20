import SwiftUI
import DesignSystem

/// 个人资料卡片展示快照：当前身份已加载时严格展示该身份自身字段，避免无头像/签名的次级身份误回落到默认账号资料。
struct ProfileIdentityDisplay: Equatable, Sendable {
    let name: String
    let avatarUrl: String?
    let signature: String?
    let persona: String?

    var subtitle: String? {
        let trimmedSignature = signature?.trimmingCharacters(in: .whitespacesAndNewlines)
        if let trimmedSignature, !trimmedSignature.isEmpty { return trimmedSignature }
        let trimmedPersona = persona?.trimmingCharacters(in: .whitespacesAndNewlines)
        if let trimmedPersona, !trimmedPersona.isEmpty { return trimmedPersona }
        return nil
    }

    static func resolve(
        current: IdentityStore.Identity?,
        fallbackUsername: String,
        fallbackAvatarUrl: String?,
        fallbackSignature: String? = nil,
        fallbackPersona: String? = nil
    ) -> Self {
        if let current {
            return Self(
                name: current.username,
                avatarUrl: current.avatarUrl,
                signature: current.signature,
                persona: current.persona
            )
        }
        return Self(
            name: fallbackUsername,
            avatarUrl: fallbackAvatarUrl,
            signature: fallbackSignature,
            persona: fallbackPersona
        )
    }
}

/// 我的 Tab 主页：可点按编辑的个人资料卡（多身份下方提供独立的「切换身份」胶囊）
/// + 列表（设置 / 表达模板 / 用量统计 / 数据备份 / 意见反馈）+ 底部极淡品牌落款。
struct ProfileHomeView: View {
    enum Destination: Hashable {
        case profileEdit
        case settings
        case promptTemplates
        case stickers
        case usage
        case backup
        case feedback
#if DEBUG
        case debug
#endif
    }

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: ProfileStore?
    @State private var destination: Destination?
    @State private var showIdentitySheet = false
    @State private var toast: BBToastMessage?
    @State private var appeared = false

    private var hidesTabBar: Bool {
        destination != nil
    }

    var body: some View {
        BBTabNavigationStack(hidesTabBar: hidesTabBar) {
            content
                .bbPaperBackdrop()
                .navigationTitle("我的")
                .task { await prepareAndLoad() }
                .task(id: appState.pendingDeepLink) {
                    await consumeProfileDeepLinkIfNeeded()
                }
                .refreshable {
                    await store?.load()
                    await appState.identity.load()
                }
                .navigationDestination(item: $destination) { destination in
                    switch destination {
                    case .profileEdit:
                        if let store {
                            ProfileEditView(store: store)
                        } else {
                            ContentUnavailableView("资料尚未就绪", systemImage: "person.crop.circle")
                                .bbPaperBackdrop()
                        }
                    case .settings:
                        if let store {
                            SettingsView(profile: store)
                        } else {
                            ContentUnavailableView("资料尚未就绪", systemImage: "person.crop.circle")
                                .bbPaperBackdrop()
                        }
                    case .promptTemplates:
                        PromptTemplateListView(store: PromptTemplateListStore(
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .stickers:
                        StickerStandaloneManageView()
                    case .usage:
                        UsageView(store: UsageStore(
                            client: appState.client,
                            timeZone: appState.timezoneSelection.timeZone,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .backup:
                        if let owner = appState.identity.userId {
                            BackupManagementView(store: BackupStore(
                                client: appState.client,
                                ownerUserId: owner,
                                timeZone: appState.timezoneSelection.timeZone,
                                onDataReplaced: {
                                    await appState.purgeLocalCacheAndReloadAfterDataReplace()
                                    await store?.load()
                                },
                                onSessionExpired: { appState.noteSessionExpired() }
                            ))
                        } else {
                            ContentUnavailableView("账号信息尚未就绪", systemImage: "externaldrive")
                                .bbPaperBackdrop()
                        }
                    case .feedback:
                        FeedbackFormView { toast = BBToastMessage("已提交，感谢反馈") }
#if DEBUG
                    case .debug:
                        DebugView()
#endif
                    }
                }
                .sheet(isPresented: $showIdentitySheet) {
                    IdentitySwitcherSheet(
                        title: "切换身份",
                        identities: appState.identity.identities,
                        currentId: appState.identity.current?.id
                    ) { identity in
                        showIdentitySheet = false
                        switchIdentity(to: identity)
                    }
                    .presentationSizing(.form)
                    .presentationDetents([.medium, .large])
                }
                .bbToast($toast)
        }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            profileSkeleton
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store?.load() }
                } label: {
                    Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .padding(.horizontal, 16)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            if let store { loaded(store) }
        }
    }

    private var profileSkeleton: some View {
        VStack(spacing: 20) {
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .fill(Color.bbSeparator)
                .frame(height: 88)
                .padding(.horizontal, 16)
                .padding(.top, 20)
            Spacer()
        }
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载个人资料")
    }

    private func loaded(_ store: ProfileStore) -> some View {
        ScrollView {
            VStack(spacing: 20) {
                identityHero(store)
                    .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)

                BBCardSection {
                    BBSettingsRow(title: "设置", systemImage: "gearshape", showsChevron: true) {
                        destination = .settings
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "表达模板", systemImage: "text.alignleft", showsChevron: true) {
                        destination = .promptTemplates
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "表情贴纸", systemImage: "face.smiling", showsChevron: true) {
                        destination = .stickers
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "用量统计", systemImage: "gauge", showsChevron: true) {
                        destination = .usage
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "数据备份", systemImage: "externaldrive", showsChevron: true) {
                        destination = .backup
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "意见反馈", systemImage: "envelope", showsChevron: true) {
                        destination = .feedback
                    }
                }
                .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)

                brandFooter
                    .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .onAppear { appeared = true }
    }

    @ViewBuilder
    private func identityHero(_ store: ProfileStore) -> some View {
        let display = ProfileIdentityDisplay.resolve(
            current: appState.identity.current,
            fallbackUsername: store.username,
            fallbackAvatarUrl: store.avatarUrl,
            fallbackSignature: store.signature,
            fallbackPersona: store.persona
        )
        let name = display.name
        let avatarUrl = display.avatarUrl
        let subtitleText = display.subtitle

        VStack(spacing: 12) {
            Button {
                destination = .profileEdit
            } label: {
                HStack(spacing: 14) {
                    CharacterAvatarView(name: name, avatarUrl: avatarUrl, size: 64)
                        .accessibilityHidden(true)

                    VStack(alignment: .leading, spacing: 4) {
                        Text(name.isEmpty ? "未设置称呼" : name)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                            .lineLimit(1)

                        if !store.email.isEmpty {
                            Text(store.email)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                                .lineLimit(1)
                        }

                        if let subtitleText, !subtitleText.isEmpty {
                            Text(subtitleText)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                                .lineLimit(2)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)

                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(Color.bbSubtext)
                        .accessibilityHidden(true)
                }
                .padding(16)
                .frame(maxWidth: .infinity, minHeight: 88, alignment: .leading)
                .bbCardSurface(cornerRadius: 16)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityElement(children: .combine)
            .accessibilityLabel(heroAccessibilityLabel(name: name, email: store.email, persona: subtitleText))
            .accessibilityHint("点按编辑个人资料")

            if appState.identity.showsIdentityUI {
                Button {
                    Task { await appState.identity.load() }
                    showIdentitySheet = true
                } label: {
                    HStack(spacing: 6) {
                        Image(systemName: "person.2")
                            .font(.footnote)
                            .accessibilityHidden(true)
                        Text("切换身份")
                            .font(.bbCaption.weight(.medium))
                    }
                    .foregroundStyle(Color.bbAccent)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 10)
                    .frame(minHeight: 44)
                    .background(Color.bbCard, in: Capsule())
                    .overlay {
                        Capsule()
                            .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                    }
                }
                .buttonStyle(.plain)
                .accessibilityLabel("切换身份")
                .accessibilityHint("当前身份为 \(name)，点按切换到其他身份")
            }
        }
    }

    private func heroAccessibilityLabel(name: String, email: String, persona: String?) -> String {
        var parts = [name.isEmpty ? "未设置称呼" : name]
        if !email.isEmpty { parts.append("邮箱 \(email)") }
        if let persona, !persona.isEmpty { parts.append(persona) }
        return parts.joined(separator: "，")
    }

    private var brandFooter: some View {
        VStack(spacing: 4) {
            HStack(spacing: 5) {
                Text("✦")
                    .foregroundStyle(Color.bbAccent.opacity(0.2))
                    .accessibilityHidden(true)
                Text("黑匣子 · 版本 \(AppVersion.display)")
                    .foregroundStyle(Color.bbSubtext)
            }
            .font(.bbCaption)
            .monospacedDigit()
            .accessibilityElement(children: .combine)
            .accessibilityLabel("黑匣子，版本 \(AppVersion.display)")

#if DEBUG
            Button {
                destination = .debug
            } label: {
                Text("开发者调试")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.horizontal, 12)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
#endif
        }
        .frame(maxWidth: .infinity)
        .padding(.top, 12)
    }

    private func switchIdentity(to identity: IdentityStore.Identity) {
        guard identity.id != appState.identity.current?.id else { return }
        appState.identity.switchTo(identity)
        toast = BBToastMessage("已切换到 \(identity.username)")
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = ProfileStore(
                client: appState.client,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }

    private func consumeProfileDeepLinkIfNeeded() async {
        guard case .settings = appState.pendingDeepLink else { return }
        appState.pendingDeepLink = nil
        if store == nil {
            await prepareAndLoad()
        }
        destination = .settings
    }
}

#Preview("浅色") {
    ProfileHomeView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    ProfileHomeView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
