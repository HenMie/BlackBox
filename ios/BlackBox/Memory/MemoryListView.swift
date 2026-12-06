import SwiftUI
import DesignSystem

/// P7 记忆列表页(F5 信任闭环:记忆永远可见、可删)。
/// 每条:内容全文 + 形成时间;多身份用户另见来源身份小标(§6,tags `profile:{id}` 宽容解析);
/// 手动写入(tags `source:manual`)的条目另标「你直接告诉 TA 的」。
/// 右上角「告诉 TA 要记住的事」入口:弹层手动写入,归因当前身份,retain 异步。
/// 左滑 / 长按 → 删除(二次确认:"删除后 TA 将不再记得这件事")。
/// 三态:骨架 / 空态("TA 还没有记住什么" + 返回聊天引导)/ "记忆服务暂时不可用"(F8 单独故障)。
struct MemoryListView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var store: MemoryListStore?
    @State private var deleteTarget: MemoryItem?
    @State private var showManualMemorySheet = false

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("TA 的记忆")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                // 「告诉 TA 要记住的事」入口:所有用户可用(单身份只是不显示归因标);
                // 记忆已关闭时藏起来(提交会被 409 拒)。
                if let store, !store.isMemoryDisabled {
                    ToolbarItem(placement: .primaryAction) {
                        Button {
                            showManualMemorySheet = true
                        } label: {
                            Label("告诉 TA 要记住的事", systemImage: "square.and.pencil")
                        }
                        .accessibilityLabel("告诉 TA 要记住的事")
                    }
                }
            }
            .sheet(isPresented: $showManualMemorySheet) {
                ManualMemorySheet { content in
                    guard let store, let profileId = appState.identity.current?.id else { return false }
                    return await store.addManualMemory(content: content, userProfileId: profileId)
                }
            }
            .task { await prepareAndLoad() }
            .alert("删除这条记忆?", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            )) {
                Button("删除", role: .destructive) {
                    if let deleteTarget {
                        Task { await store?.delete(deleteTarget) }
                    }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: {
                Text("删除后 TA 将不再记得这件事")
            }
            .bbToast(Binding(
                get: { store?.toast },
                set: { store?.toast = $0 }
            ))
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .unavailable:
            // F8:记忆是独立服务,可单独故障;错误态给重试,不弹窗。
            VStack {
                Spacer()
                BBEmptyState(
                    title: "记忆服务暂时不可用",
                    message: "稍后再试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                Spacer()
            }
        case .loaded:
            if let store, store.isMemoryDisabled {
                BBEmptyState(
                    title: "TA 的记忆已关闭",
                    message: "可以在编辑伙伴里重新打开"
                )
            } else if let store, !store.items.isEmpty {
                memoryList(store)
            } else {
                // 空态 + 返回聊天的引导(P7)。
                BBEmptyState(
                    title: "TA 还没有记住什么",
                    message: "多聊聊,TA 会慢慢记住你们的事",
                    actionTitle: "回到聊天"
                ) { dismiss() }
            }
        }
    }

    /// 加载态:骨架行 4 条。
    private var skeleton: some View {
        VStack(spacing: 14) {
            ForEach(0 ..< 4, id: \.self) { _ in
                VStack(alignment: .leading, spacing: 8) {
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(height: 16)
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(width: 120, height: 12)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 16)
            }
            Spacer()
        }
        .padding(.top, 20)
        .accessibilityHidden(true)
    }

    private func memoryList(_ store: MemoryListStore) -> some View {
        List {
            // 页首:✦ 是记忆语义符号(bbCaption + bbAccent),与伙伴主页的「共同记忆」呼应;
            // 计数是元信息,bbCaption + 灰褐 + 等宽数字。
            HStack(spacing: 6) {
                Text("✦")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                Text("共同记忆 \(max(store.totalCount, store.items.count)) 条")
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            .listRowSeparator(.hidden)
            // §6:多身份用户顶部说明(单身份零噪音不出现)。
            if appState.identity.showsIdentityUI {
                Text("TA 记得与你所有身份的共同经历")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .listRowSeparator(.hidden)
            }
            ForEach(Array(store.items.enumerated()), id: \.element.id) { index, item in
                VStack(alignment: .leading, spacing: 6) {
                    Text(item.text)
                        .bbMessageTextStyle()
                        .foregroundStyle(Color.bbInk)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    HStack(spacing: 8) {
                        // 手动来源小标:你直接告诉 TA 的;对话来源保持现状不另标(淡雅优先)。
                        if item.source == .manual {
                            Text("你直接告诉 TA 的")
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        // 来源身份归因小标(§6):tag 解析不到 / 身份已删则不显示。
                        if appState.identity.showsIdentityUI,
                           let profileId = item.profileId,
                           let source = appState.identity.identities.first(where: { $0.id == profileId }) {
                            Text("来自 \(source.username)")
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        if let formedAt = item.formedAt {
                            Text(formedAt, format: .dateTime.year().month().day())
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
                .padding(.vertical, 6)
                .onAppear {
                    if index >= store.items.count - 10 {
                        Task { await store.loadMoreIfAvailable() }
                    }
                }
                // observation 是派生印象,上游不允许作废(PATCH 400),不给删除入口。
                .swipeActions(edge: .trailing) {
                    if !item.isObservation {
                        Button(role: .destructive) { deleteTarget = item } label: {
                            Label("删除", systemImage: "trash")
                        }
                        .tint(Color.bbDanger)
                    }
                }
                .contextMenu {
                    if !item.isObservation {
                        Button(role: .destructive) { deleteTarget = item } label: {
                            Label("删除", systemImage: "trash")
                        }
                    }
                }
            }
            if store.isLoadingMore {
                HStack {
                    Spacer()
                    ProgressView()
                    Spacer()
                }
                .padding(.vertical, 12)
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            }
        }
        .listStyle(.plain)
        .listRowSeparatorTint(Color.bbSeparator)
        .scrollContentBackground(.hidden)
        .refreshable { await store.load() }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = MemoryListStore(
                client: appState.client,
                characterId: character.id,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }
}

#Preview("浅色") {
    NavigationStack {
        MemoryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        MemoryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
