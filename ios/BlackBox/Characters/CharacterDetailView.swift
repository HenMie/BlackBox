import SwiftUI
import Networking
import DesignSystem

/// P6 伙伴主页（纯关系档案）：
/// 资料卡（大头像 / 名字 / 「共同记忆 X 条 · 相识于 <日期>」）+ [和 TA 聊天] 主行动
/// + 记忆预览（含 0 记忆直达录入 & 记忆关闭就地重启）+ 日记预览 + 动态预览 + 日历入口；
/// 右上角单一铅笔按钮进 P5 编辑页（表达风格与自动安排均收拢于编辑页）。
struct CharacterDetailView: View {
    /// 编辑保存后同步给上层列表刷新。
    var onEdited: (CharacterSummary) -> Void = { _ in }
    /// 伙伴被删除（编辑页内二次确认后）：上层负责把本页弹出导航栈。
    var onDeleted: () -> Void = {}
    /// 当从聊天页推入时传入，点按「和 TA 聊天」直接返回原聊天页，避免无限叠推。
    var onOpenChat: (() -> Void)? = nil
    /// 聊天页头像 zoom 转场的命名空间与源 ID（从伙伴列表进入时为 nil，无转场）。
    var zoomNamespace: Namespace.ID? = nil
    var zoomSourceID: String = "partnerAvatar"

    @Environment(AppState.self) private var appState
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: CharacterDetailStore
    /// 区块错落入场标记（首次出现时置真，减弱动效下瞬时到位）。
    @State private var appeared = false
    /// 光环呼吸（慢速 2.8s 往返，减弱动效下常亮）。
    @State private var haloBreathing = false
    @State private var editTarget: CharacterSummary?
    @State private var showMemoryList = false
    @State private var showManualMemorySheet = false
    @State private var showDiaryList = false
    @State private var showMomentsList = false
    @State private var showCalendar = false
    @State private var diaryDetailTarget: DiaryEntrySummary?
    @State private var chatTarget: ChatTarget?
    /// 「换个身份聊」sheet（仅多身份时出现入口，§5）。
    @State private var showIdentitySheet = false
    @State private var toast: BBToastMessage?

    init(
        character: CharacterSummary,
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void,
        onEdited: @escaping (CharacterSummary) -> Void = { _ in },
        onDeleted: @escaping () -> Void = {},
        onOpenChat: (() -> Void)? = nil,
        zoomNamespace: Namespace.ID? = nil,
        zoomSourceID: String = "partnerAvatar"
    ) {
        self.onEdited = onEdited
        self.onDeleted = onDeleted
        self.onOpenChat = onOpenChat
        self.zoomNamespace = zoomNamespace
        self.zoomSourceID = zoomSourceID
        _store = State(initialValue: CharacterDetailStore(
            character: character,
            client: client,
            onSessionExpired: onSessionExpired
        ))
    }

    var body: some View {
        // 从聊天页头像进入:系统 zoom 导航转场(头像放大展开成本页);
        // 从伙伴列表进入:保持系统默认推入。
        if let zoomNamespace {
            detailContent
                .navigationTransition(.zoom(sourceID: zoomSourceID, in: zoomNamespace))
        } else {
            detailContent
        }
    }

    /// 页面主体(zoom 转场修饰按命名空间有无在外层套用)。
    private var detailContent: some View {
        ScrollView {
            VStack(spacing: 20) {
                profileCard
                    .padding(.top, 28)
                    .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
                BBPrimaryButton("和 TA 聊天", isLoading: store.isStartingChat) {
                    Task { await openChat() }
                }
                .padding(.horizontal, 48)
                .bbReadableWidth(520)
                .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)
                // §5「换个身份聊」:仅多身份用户可见(单身份零噪音)。
                if appState.identity.showsIdentityUI {
                    Button("换个身份聊") { showIdentitySheet = true }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minWidth: 44, minHeight: 44)
                        .contentShape(Rectangle())
                }
                memorySection
                    .padding(.horizontal, 16)
                    .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)
                diarySection
                    .padding(.horizontal, 16)
                    .bbStaggeredEntrance(appeared: appeared, order: 3, reduceMotion: reduceMotion)
                momentsSection
                    .padding(.horizontal, 16)
                    .bbStaggeredEntrance(appeared: appeared, order: 4, reduceMotion: reduceMotion)
                calendarSection
                    .padding(.horizontal, 16)
                    .bbStaggeredEntrance(appeared: appeared, order: 5, reduceMotion: reduceMotion)
            }
            .padding(.bottom, 32)
            .frame(maxWidth: 760)
            .frame(maxWidth: .infinity)
        }
        .bbPaperBackdrop()
        .refreshable { await prepareAndLoad() }
        .onAppear {
            appeared = true
            guard !reduceMotion else {
                haloBreathing = false
                return
            }
            withAnimation(.easeInOut(duration: 2.8).repeatForever(autoreverses: true)) {
                haloBreathing = true
            }
        }
        .onChange(of: reduceMotion) { _, reduced in
            if reduced {
                haloBreathing = false
            } else {
                withAnimation(.easeInOut(duration: 2.8).repeatForever(autoreverses: true)) {
                    haloBreathing = true
                }
            }
        }
        .navigationTitle(store.character.name)
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    editTarget = store.character
                } label: {
                    Image(systemName: "pencil")
                }
                .accessibilityLabel("编辑资料")
            }
        }
        .task { await prepareAndLoad() }
        .navigationDestination(item: $editTarget) { character in
            CharacterFormView(
                mode: .edit(character),
                onSaved: { updated in
                    store.noteEdited(updated)
                    onEdited(updated)
                },
                onDeleted: {
                    editTarget = nil
                    onDeleted()
                }
            )
        }
        .navigationDestination(isPresented: $showMemoryList) {
            MemoryListView(character: store.character) { updated in
                store.noteEdited(updated)
                onEdited(updated)
            }
        }
        .onChange(of: showMemoryList) { wasShowing, isShowing in
            if wasShowing && !isShowing {
                Task { await store.memories.load() }
            }
        }
        .navigationDestination(isPresented: $showDiaryList) {
            DiaryListView(character: store.character)
        }
        .navigationDestination(isPresented: $showMomentsList) {
            MomentsFeedView(
                characterFilter: store.character.id,
                character: store.character,
                hidesTabBar: true,
                title: "TA 的动态"
            )
        }
        .navigationDestination(isPresented: $showCalendar) {
            CalendarMonthView(character: store.character)
        }
        .navigationDestination(item: $diaryDetailTarget) { entry in
            DiaryDetailView(
                entry: entry, characterId: store.character.id, characterName: store.character.name,
                memoryEnabled: store.character.memoryEnabled,
                client: store.client, onSessionExpired: store.onSessionExpired
            )
        }
        .navigationDestination(item: $chatTarget) { target in
            ChatView(
                target: target,
                onCharacterDeleted: {
                    chatTarget = nil
                    onDeleted()
                }
            )
        }
        .sheet(isPresented: $showManualMemorySheet) {
            ManualMemorySheet(onSubmitResult: { content in
                guard let profileId = appState.identity.current?.id else {
                    return .failed("身份信息尚未准备好，请稍后再试")
                }
                let accepted = await store.memories.addManualMemory(
                    content: content,
                    userProfileId: profileId
                )
                if accepted {
                    toast = BBToastMessage("好，TA 会记住的")
                    return .accepted
                }
                return .failed("没记下来，请检查网络后再试")
            })
        }
        .sheet(isPresented: $showIdentitySheet) {
            IdentitySwitcherSheet(
                title: "换个身份聊",
                identities: appState.identity.identities.filter { $0.id != appState.identity.current?.id },
                currentId: nil
            ) { identity in
                showIdentitySheet = false
                chatAsIdentity(identity)
            }
            .presentationDetents([.medium, .large])
            .presentationSizing(.form)
        }
        .bbToast($toast)
    }

    // MARK: - 资料卡

    private var profileCard: some View {
        VStack(spacing: 10) {
            CharacterAvatarView(
                name: store.character.name,
                avatarUrl: store.character.avatarUrl,
                size: 96
            )
            .accessibilityHidden(true)
            .background {
                // 笔记本封面的徽章:一圈杏茶淡染光环托起头像(全页唯一装饰性主色),
                // 2.8s 慢呼吸,减弱动效时常亮。
                Circle()
                    .fill(Color.bbAccentTint(for: colorScheme))
                    .frame(width: 116, height: 116)
                    .scaleEffect(reduceMotion ? 1.0 : (haloBreathing ? 1.05 : 1.0))
            }
            Text(store.character.name)
                .font(.bbLargeTitle)
                .foregroundStyle(Color.bbInk)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 20)
            HStack(spacing: 4) {
                if showsMemoryCountInSubtitle {
                    Text("✦")
                        .foregroundStyle(Color.bbAccent)
                        .accessibilityHidden(true)
                }
                Text(subtitleText)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            .font(.bbCaption)
            .multilineTextAlignment(.center)
            .padding(.horizontal, 20)
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .combine)
    }

    private var showsMemoryCountInSubtitle: Bool {
        store.memories.phase == .loaded && !store.memories.isMemoryDisabled
    }

    /// "共同记忆 X 条 · 相识于 <创建日期>";记忆区不可用时只保留相识日期(不撒谎)。
    private var subtitleText: String {
        let met = store.character.createdAt.formatted(.dateTime.year().month().day())
        if showsMemoryCountInSubtitle {
            return "共同记忆 \(store.memories.totalCount) 条 · 相识于 \(met)"
        }
        return "相识于 \(met)"
    }

    // MARK: - 区块标题(SF Symbols,禁止 emoji 文案)

    private func sectionHeader(_ title: String, systemImage: String) -> some View {
        HStack(spacing: 6) {
            Image(systemName: systemImage)
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .accessibilityHidden(true)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }

    /// 记忆区专用标题:✦ 是记忆召回的品牌语义符号(§8),这里用它代替 SF Symbol。
    private var memorySectionHeader: some View {
        HStack(spacing: 6) {
            Text("✦")
                .font(.bbCaption)
                .foregroundStyle(Color.bbAccent)
                .accessibilityHidden(true)
            Text("TA 的记忆")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }

    // MARK: - 记忆预览

    private var memorySection: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                memorySectionHeader
                Spacer()
                if store.memories.phase == .loaded, !store.memories.isMemoryDisabled, !store.memories.items.isEmpty {
                    Button {
                        showMemoryList = true
                    } label: {
                        HStack(spacing: 2) {
                            Text("查看全部")
                            Image(systemName: "chevron.right")
                                .font(.caption)
                                .accessibilityHidden(true)
                        }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("character-memory-see-all")
                }
            }

            switch store.memories.phase {
            case .loading:
                memorySkeleton
            case .unavailable:
                // F8：记忆服务单独故障，只影响该区块，聊天入口照常；提供局部重试。
                Button {
                    Task { await store.memories.load() }
                } label: {
                    memoryMessage("记忆暂时加载不出来，点这里重试", systemImage: "exclamationmark.triangle")
                        .frame(minHeight: 44, alignment: .leading)
                }
                .buttonStyle(.plain)
            case .loaded:
                if store.memories.isMemoryDisabled {
                    VStack(alignment: .leading, spacing: 4) {
                        memoryMessage("记忆已关闭", systemImage: "moon.zzz")
                        Button {
                            Task { await enableMemory() }
                        } label: {
                            HStack(spacing: 6) {
                                if store.isEnablingMemory {
                                    ProgressView().controlSize(.mini)
                                }
                                Text(store.isEnablingMemory ? "正在开启…" : "重新开启")
                            }
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(store.isEnablingMemory ? Color.bbSubtext : Color.bbAccent)
                            .frame(minHeight: 44, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(store.isEnablingMemory)
                    }
                } else if store.memories.items.isEmpty {
                    VStack(alignment: .leading, spacing: 4) {
                        memoryMessage("TA 还没有记住什么，多聊聊吧", systemImage: nil)
                        Button {
                            showManualMemorySheet = true
                        } label: {
                            Label("告诉 TA 一件事", systemImage: "square.and.pencil")
                                .font(.bbCaption.weight(.medium))
                                .foregroundStyle(Color.bbAccent)
                                .frame(minHeight: 44, alignment: .leading)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                } else {
                    memoryPreviewRows
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private var memorySkeleton: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(0 ..< 3, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 6, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 15)
            }
        }
        .accessibilityHidden(true)
    }

    private func memoryMessage(_ text: String, systemImage: String?) -> some View {
        HStack(spacing: 6) {
            if let systemImage {
                Image(systemName: systemImage)
                    .font(.footnote)
            }
            Text(text)
        }
        .font(.bbCaption)
        .foregroundStyle(Color.bbSubtext)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, 6)
    }

    private var memoryPreviewRows: some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            ForEach(store.memories.items) { item in
                Button {
                    showMemoryList = true
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(DiaryEntrySummary.previewSummary(item.text, maxCharacters: 64))
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .fixedSize(horizontal: false, vertical: true)
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if let formedAt = item.formedAt {
                            Text(formedAt, format: .dateTime.year().month().day())
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                    .padding(.vertical, 8)
                    .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                if item.id != store.memories.items.last?.id {
                    Divider().overlay(Color.bbSeparator)
                }
            }
        }
    }

    // MARK: - 日记预览

    private var diarySection: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                sectionHeader("TA 的日记", systemImage: "book")
                Spacer()
                Button {
                    showDiaryList = true
                } label: {
                    HStack(spacing: 2) {
                        Text("查看全部")
                        Image(systemName: "chevron.right")
                            .font(.caption)
                            .accessibilityHidden(true)
                    }
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }

            SocialGenerationView(characterId: store.character.id, kind: .diary,
                onCompleted: { await store.diary.load() }, onOpenDiary: { diaryDetailTarget = $0 })

            switch store.diary.phase {
            case .loading:
                memorySkeleton
            case .failed:
                // 行内错误重试,只影响该区块。
                Button {
                    Task { await store.diary.load() }
                } label: {
                    memoryMessage("日记没加载出来，点这里重试", systemImage: "exclamationmark.triangle")
                        .frame(minHeight: 44, alignment: .leading)
                }
                .buttonStyle(.plain)
            case .loaded:
                if let error = store.diary.errorMessage {
                    Button {
                        Task { await store.diary.load() }
                    } label: {
                        memoryMessage(error, systemImage: "exclamationmark.triangle")
                            .frame(minHeight: 44, alignment: .leading)
                    }
                    .buttonStyle(.plain)
                }
                if store.diary.entries.isEmpty {
                    memoryMessage("TA 还没有写日记", systemImage: nil)
                } else {
                    diaryPreviewRows
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    /// 最新 3 条预览:日期 + 开头几行,点行进详情。
    private var diaryPreviewRows: some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(store.diary.entries.prefix(3)) { entry in
                Button {
                    Task { diaryDetailTarget = await store.diary.open(entry) }
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        HStack(spacing: 8) {
                            Text(entry.displayDate)
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                            ZStack {
                                if store.diary.loadingEntryId == entry.id {
                                    ProgressView()
                                }
                            }
                            .frame(width: 20, height: 20)
                        }
                        Text(DiaryEntrySummary.previewSummary(entry.excerpt, maxCharacters: 64))
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .fixedSize(horizontal: false, vertical: true)
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .padding(.vertical, 8)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                if entry.id != store.diary.entries.prefix(3).last?.id {
                    Divider().overlay(Color.bbSeparator)
                }
            }
        }
    }

    // MARK: - 动态预览(三期)

    /// 动态区块:header 右侧「查看全部 ›」与记忆/日记区块统一;
    /// 正文预览最新 2 条 + 行间分隔线。
    private var momentsSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                sectionHeader("TA 的动态", systemImage: "newspaper")
                Spacer()
                if store.moments.phase == .loaded, !store.moments.items.isEmpty {
                    Button {
                        showMomentsList = true
                    } label: {
                        HStack(spacing: 2) {
                            Text("查看全部")
                            Image(systemName: "chevron.right")
                                .font(.caption)
                                .accessibilityHidden(true)
                        }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }

            SocialGenerationView(characterId: store.character.id, kind: .moment,
                onCompleted: {
                    await store.moments.load()
                    appState.noteMomentsGenerated()
                }, onOpenMoment: { showMomentsList = true })

            switch store.moments.phase {
            case .loading:
                memorySkeleton
            case .failed:
                // 行内错误重试,只影响该区块。
                Button {
                    Task { await store.moments.load() }
                } label: {
                    memoryMessage("动态没加载出来，点这里重试", systemImage: "exclamationmark.triangle")
                        .frame(minHeight: 44, alignment: .leading)
                }
                .buttonStyle(.plain)
            case .loaded:
                if store.moments.items.isEmpty {
                    memoryMessage("TA 还没发过动态，让 TA 发一条吧", systemImage: nil)
                } else {
                    momentPreviewRows
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private var momentPreviewRows: some View {
        VStack(alignment: .leading, spacing: 0) {
            let previewItems = Array(store.moments.items.prefix(2))
            ForEach(previewItems) { moment in
                Button {
                    showMomentsList = true
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(DiaryEntrySummary.previewSummary(moment.content, maxCharacters: 64))
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .fixedSize(horizontal: false, vertical: true)
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Text(MomentTimeText.string(for: moment.publishedAt))
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .padding(.vertical, 8)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                if moment.id != previewItems.last?.id {
                    Divider().overlay(Color.bbSeparator)
                }
            }
        }
    }

    // MARK: - 日历入口

    private var calendarSection: some View {
        Button {
            showCalendar = true
        } label: {
            HStack(spacing: 8) {
                Image(systemName: "calendar")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                Text("TA 的日历")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Spacer()
                Text("日记与纪念日")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    // MARK: - 动作

    private func prepareAndLoad() async {
        async let memories: () = store.memories.load()
        async let diary: () = store.diary.load()
        async let moments: () = store.moments.load()
        _ = await (memories, diary, moments)
    }

    private func enableMemory() async {
        if let updated = await store.enableMemory() {
            onEdited(updated)
            toast = BBToastMessage("已重新开启记忆")
        } else {
            toast = BBToastMessage("没开启成功，请稍后再试", isError: true)
        }
    }

    private func openChat() async {
        if let onOpenChat {
            onOpenChat()
            return
        }
        if let target = await store.openChat(profileId: appState.identity.current?.id) {
            chatTarget = target
        } else {
            toast = BBToastMessage("没进去，请稍后再试", isError: true)
        }
    }

    /// §5「换个身份聊」：全局切到选中身份（旧身份的聊天页由各列表弹回，流式后台继续），
    /// 再找/建（伙伴 × 新身份）对话，交给对话 Tab 推进聊天页。
    private func chatAsIdentity(_ identity: IdentityStore.Identity) {
        appState.identity.switchTo(identity)
        Task {
            do {
                let target = try await store.chatTarget(for: identity.id)
                appState.pendingChatOpen = target
                appState.selectedTab = .conversations
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch {
                toast = BBToastMessage("没进去，请稍后再试", isError: true)
            }
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        CharacterDetailView(
            character: CharacterSummary(
                id: "b3f6c8d2-0000-4000-8000-000000000003",
                name: "小满",
                avatarUrl: nil,
                memoryEnabled: true,
                createdAt: .now
            ),
            client: AppState().client,
            onSessionExpired: {}
        )
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        CharacterDetailView(
            character: CharacterSummary(
                id: "b3f6c8d2-0000-4000-8000-000000000003",
                name: "小满",
                avatarUrl: nil,
                memoryEnabled: true,
                createdAt: .now
            ),
            client: AppState().client,
            onSessionExpired: {}
        )
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
