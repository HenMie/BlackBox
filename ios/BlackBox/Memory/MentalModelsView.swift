import SwiftUI
import Networking
import DesignSystem

/// 单条关系画像（Mental Model）前端视图模型，宽容解析上游字段。
struct MentalModelEntry: Identifiable, Equatable {
    let id: String
    let name: String
    let sourceQuery: String
    let content: String
    let lastRefreshedAt: Date?
    let tags: [String]

    init?(_ raw: Components.Schemas.MentalModelItem) {
        guard let id = raw.id?.trimmingCharacters(in: .whitespacesAndNewlines), !id.isEmpty else {
            return nil
        }
        let name = (raw.name ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let sourceQuery = (raw.sourceQuery ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let content = (raw.content ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        self.id = id
        self.name = name.isEmpty ? "关系印象" : name
        self.sourceQuery = sourceQuery
        self.content = content
        self.lastRefreshedAt = MemoryItem.parseDate(raw.lastRefreshedAt)
            ?? MemoryItem.parseDate(raw.updatedAt)
            ?? MemoryItem.parseDate(raw.createdAt)
        self.tags = raw.tags ?? []
    }

    init(
        id: String,
        name: String,
        sourceQuery: String,
        content: String,
        lastRefreshedAt: Date? = nil,
        tags: [String] = []
    ) {
        self.id = id
        self.name = name
        self.sourceQuery = sourceQuery
        self.content = content
        self.lastRefreshedAt = lastRefreshedAt
        self.tags = tags
    }
}

/// 关系画像数据层：加载 / 创建 / 编辑 / 删除 / 刷新（全部按 generation 围栏防竞态）。
@Observable
@MainActor
final class MentalModelStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case unavailable
    }

    private let client: any MemoryTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private var loadGeneration: Int = 0

    private(set) var phase: Phase = .loading
    private(set) var items: [MentalModelEntry] = []
    private(set) var refreshingIDs: Set<String> = []
    var toast: BBToastMessage?

    init(
        client: any MemoryTransporting,
        characterId: String,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        if items.isEmpty {
            phase = .loading
        }
        do {
            let response = try await client.listMentalModels(
                characterId: characterId,
                detail: "full",
                limit: 100,
                offset: 0
            )
            guard generation == loadGeneration else { return }
            items = (response.items ?? []).compactMap(MentalModelEntry.init)
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            if items.isEmpty {
                phase = .unavailable
            } else {
                toast = BBToastMessage("暂时没能更新印象列表", isError: true)
            }
        }
    }

    func create(name: String, sourceQuery: String) async -> ManualMemorySubmitResult {
        let trimmedName = name.trimmingCharacters(in: .whitespacesAndNewlines)
        let trimmedQuery = sourceQuery.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedName.isEmpty else {
            return .failed("请给这条印象起个标题")
        }
        guard !trimmedQuery.isEmpty else {
            return .failed("请写下想让 TA 思考的问题")
        }
        do {
            let created = try await client.createMentalModel(
                characterId: characterId,
                name: trimmedName,
                sourceQuery: trimmedQuery,
                tags: nil,
                maxTokens: 1024
            )
            if let entry = MentalModelEntry(created) {
                items.insert(entry, at: 0)
            } else {
                await load()
            }
            phase = .loaded
            toast = BBToastMessage("已新建印象主题，TA 正在整理")
            return .accepted
        } catch APIError.unauthenticated {
            onSessionExpired()
            return .failed("登录状态已失效，请重新登录")
        } catch APIError.http(statusCode: 409, code: _, message: _, retryable: _) {
            return .failed("已有同名的印象主题，请换个名字")
        } catch APIError.http(statusCode: 422, code: _, message: _, retryable: _) {
            return .failed("内容格式不符合要求，请调整后再试")
        } catch {
            return .failed("没能保存，请检查网络后再试")
        }
    }

    func update(_ entry: MentalModelEntry, name: String, sourceQuery: String) async -> ManualMemorySubmitResult {
        let trimmedName = name.trimmingCharacters(in: .whitespacesAndNewlines)
        let trimmedQuery = sourceQuery.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedName.isEmpty else {
            return .failed("请给这条印象起个标题")
        }
        guard !trimmedQuery.isEmpty else {
            return .failed("请写下想让 TA 思考的问题")
        }
        do {
            let updated = try await client.updateMentalModel(
                characterId: characterId,
                mentalModelId: entry.id,
                name: trimmedName,
                sourceQuery: trimmedQuery,
                tags: nil,
                maxTokens: nil
            )
            if let index = items.firstIndex(where: { $0.id == entry.id }) {
                if let mapped = MentalModelEntry(updated) {
                    items[index] = mapped
                } else {
                    items[index] = MentalModelEntry(
                        id: entry.id,
                        name: trimmedName,
                        sourceQuery: trimmedQuery,
                        content: entry.content,
                        lastRefreshedAt: entry.lastRefreshedAt,
                        tags: entry.tags
                    )
                }
            }
            toast = BBToastMessage("已更新印象主题")
            return .accepted
        } catch APIError.unauthenticated {
            onSessionExpired()
            return .failed("登录状态已失效，请重新登录")
        } catch {
            return .failed("没改成功，请稍后再试")
        }
    }

    func delete(_ entry: MentalModelEntry) async {
        do {
            try await client.deleteMentalModel(characterId: characterId, mentalModelId: entry.id)
            items.removeAll { $0.id == entry.id }
            toast = BBToastMessage("已删除这条印象主题")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }

    func refresh(_ entry: MentalModelEntry) async {
        guard !refreshingIDs.contains(entry.id) else { return }
        refreshingIDs.insert(entry.id)
        defer { refreshingIDs.remove(entry.id) }
        do {
            let response = try await client.refreshMentalModel(
                characterId: characterId,
                mentalModelId: entry.id
            )
            let opId = response.operationId?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            if !opId.isEmpty {
                toast = BBToastMessage("正在重新整理印象，稍后下拉即可查看最新结果")
            } else {
                await load()
                toast = BBToastMessage("已刷新这条印象")
            }
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("刷新失败，请稍后再试", isError: true)
        }
    }
}

/// 「TA 眼中的我」（Mental Models 关系画像）。
struct MentalModelsView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState
    @State private var store: MentalModelStore?
    @State private var showCreateSheet = false
    @State private var editTarget: MentalModelEntry?
    @State private var deleteTarget: MentalModelEntry?
    @State private var refreshHaptic = 0

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("TA 眼中的我")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        showCreateSheet = true
                    } label: {
                        Label("新建印象主题", systemImage: "plus")
                    }
                    .accessibilityLabel("新建印象主题")
                    .keyboardShortcut("n", modifiers: .command)
                }
            }
            .sheet(isPresented: $showCreateSheet) {
                MentalModelEditorSheet(mode: .create) { name, sourceQuery in
                    guard let store else {
                        return .failed("印象列表还在加载中，请稍后再试")
                    }
                    return await store.create(name: name, sourceQuery: sourceQuery)
                }
            }
            .sheet(item: $editTarget) { entry in
                MentalModelEditorSheet(mode: .edit(entry)) { name, sourceQuery in
                    guard let store else {
                        return .failed("印象列表还在加载中，请稍后再试")
                    }
                    return await store.update(entry, name: name, sourceQuery: sourceQuery)
                }
            }
            .alert("删除这条印象主题？", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            )) {
                Button("删除", role: .destructive) {
                    if let target = deleteTarget {
                        Task { await store?.delete(target) }
                    }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: {
                Text("删除后 TA 不会再维护这条关系画像，原始记忆不会被删除。")
            }
            .bbToast(Binding(
                get: { store?.toast },
                set: { store?.toast = $0 }
            ))
            .sensoryFeedback(.impact(weight: .light), trigger: refreshHaptic)
            .task { await prepareAndLoad() }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            VStack(spacing: 14) {
                ForEach(0 ..< 3, id: \.self) { _ in
                    VStack(alignment: .leading, spacing: 10) {
                        RoundedRectangle(cornerRadius: 6, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(width: 140, height: 16)
                        RoundedRectangle(cornerRadius: 6, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 14)
                        RoundedRectangle(cornerRadius: 6, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 14)
                    }
                    .padding(14)
                    .bbCardSurface(cornerRadius: 16)
                }
                Spacer()
            }
            .padding(16)
            .bbReadableWidth(760)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("正在加载关系画像")
        case .unavailable:
            VStack {
                Spacer()
                BBEmptyState(
                    title: "关系画像暂时加载不出来",
                    message: "请稍后重试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                Spacer()
            }
        case .loaded:
            if let store, !store.items.isEmpty {
                ScrollView {
                    LazyVStack(spacing: 12) {
                        HStack(spacing: 6) {
                            Text("✦")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbAccent.opacity(0.6))
                                .accessibilityHidden(true)
                            Text("\(character.name)会根据你们的共同经历，持续更新对你的理解")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.bottom, 2)

                        ForEach(store.items) { entry in
                            mentalModelCard(entry, store: store)
                        }
                    }
                    .padding(16)
                    .bbReadableWidth(760)
                }
                .refreshable {
                    await store.load()
                }
            } else {
                VStack {
                    Spacer()
                    BBEmptyState(
                        symbol: "person.text.rectangle",
                        title: "还没有关系画像",
                        message: "创建一条印象主题，让 \(character.name) 按你的角度整理对你的了解",
                        actionTitle: "新建一条印象主题"
                    ) {
                        showCreateSheet = true
                    }
                    Spacer()
                }
            }
        }
    }

    private func mentalModelCard(_ entry: MentalModelEntry, store: MentalModelStore) -> some View {
        let isRefreshing = store.refreshingIDs.contains(entry.id)
        return VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(entry.name)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                    .frame(maxWidth: .infinity, alignment: .leading)
                if let lastRefreshedAt = entry.lastRefreshedAt {
                    Text(lastRefreshedAt, format: .dateTime.month().day().hour().minute())
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }
            }

            if !entry.content.isEmpty {
                Text(entry.content)
                    .bbMessageTextStyle()
                    .foregroundStyle(Color.bbInk)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                Text("正在整理印象，点按「刷新印象」可重新生成。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }

            if !entry.sourceQuery.isEmpty {
                Text("关注视角：\(entry.sourceQuery)")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .fixedSize(horizontal: false, vertical: true)
            }

            Divider()
                .overlay(Color.bbSeparator)

            HStack(spacing: 4) {
                Button {
                    refreshHaptic += 1
                    Task { await store.refresh(entry) }
                } label: {
                    HStack(spacing: 4) {
                        if isRefreshing {
                            ProgressView()
                                .controlSize(.mini)
                        } else {
                            Image(systemName: "arrow.clockwise")
                        }
                        Text(isRefreshing ? "刷新中…" : "刷新印象")
                    }
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                    .padding(.horizontal, 8)
                }
                .buttonStyle(.plain)
                .disabled(isRefreshing)

                Spacer()

                Button {
                    editTarget = entry
                } label: {
                    Label("编辑", systemImage: "pencil")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 8)
                }
                .buttonStyle(.plain)

                Button(role: .destructive) {
                    deleteTarget = entry
                } label: {
                    Label("删除", systemImage: "trash")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 8)
                }
                .buttonStyle(.plain)
            }
        }
        .padding(14)
        .containerShape(.rect(cornerRadius: 16, style: .continuous))
        .bbCardSurface(cornerRadius: 16)
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = MentalModelStore(
                client: appState.client,
                characterId: character.id,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }
}

/// 新建或编辑关系画像主题的弹层。
struct MentalModelEditorSheet: View {
    enum Mode {
        case create
        case edit(MentalModelEntry)
    }

    private struct PresetSuggestion: Identifiable {
        let id: String
        let name: String
        let query: String
    }

    private static let presets: [PresetSuggestion] = [
        .init(id: "who", name: "我对 TA 来说是怎样的人", query: "结合我们的互动，TA 眼里的我是怎样的人？我的性格、偏好和在意的事是什么？"),
        .init(id: "rhythm", name: "我最近的生活节奏", query: "最近这段时间我在忙什么？我的作息、心情和压力来源有什么变化？"),
        .init(id: "care", name: "需要被记住的相处细节", query: "有哪些关于我的习惯、边界或小愿望是 TA 以后应该特别留意的？"),
    ]

    let mode: Mode
    let onSave: (String, String) async -> ManualMemorySubmitResult

    @Environment(\.dismiss) private var dismiss
    @State private var name: String
    @State private var sourceQuery: String
    @State private var isSaving = false
    @State private var saveError: String?
    @State private var confirmingDiscard = false
    @State private var successHaptic = 0
    @FocusState private var focusedField: Field?

    private let originalName: String
    private let originalQuery: String

    private enum Field {
        case name
        case query
    }

    init(
        mode: Mode,
        onSave: @escaping (String, String) async -> ManualMemorySubmitResult
    ) {
        self.mode = mode
        self.onSave = onSave
        switch mode {
        case .create:
            self.originalName = ""
            self.originalQuery = ""
            _name = State(initialValue: "")
            _sourceQuery = State(initialValue: "")
        case let .edit(entry):
            self.originalName = entry.name
            self.originalQuery = entry.sourceQuery
            _name = State(initialValue: entry.name)
            _sourceQuery = State(initialValue: entry.sourceQuery)
        }
    }

    private var trimmedName: String { name.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var trimmedQuery: String { sourceQuery.trimmingCharacters(in: .whitespacesAndNewlines) }

    private var hasChanges: Bool {
        trimmedName != originalName.trimmingCharacters(in: .whitespacesAndNewlines)
            || trimmedQuery != originalQuery.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var canSave: Bool {
        !trimmedName.isEmpty && !trimmedQuery.isEmpty && trimmedName.count <= 120 && trimmedQuery.count <= 2000 && !isSaving
    }

    private var title: String {
        switch mode {
        case .create: return "新建印象主题"
        case .edit: return "编辑印象主题"
        }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let saveError {
                        BBInlineError(saveError)
                    }

                    if case .create = mode {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("快捷模板")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ForEach(Self.presets) { preset in
                                        Button {
                                            name = preset.name
                                            sourceQuery = preset.query
                                            saveError = nil
                                        } label: {
                                            Text(preset.name)
                                                .font(.bbCaption)
                                                .foregroundStyle(Color.bbInk)
                                                .padding(.horizontal, 12)
                                                .padding(.vertical, 8)
                                                .frame(minHeight: 44)
                                                .bbCardSurface(cornerRadius: 12)
                                        }
                                        .buttonStyle(.plain)
                                    }
                                }
                            }
                        }
                    }

                    VStack(alignment: .leading, spacing: 6) {
                        Text("主题名称")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        TextField("例如：我对 TA 来说是怎样的人", text: $name)
                            .focused($focusedField, equals: .name)
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 10)
                            .frame(minHeight: 44)
                            .bbCardSurface(cornerRadius: 12)
                            .onChange(of: name) { _, _ in
                                if saveError != nil { saveError = nil }
                            }
                        if trimmedName.count > 100 {
                            Text(trimmedName.count > 120 ? "标题超出 \(trimmedName.count - 120) 字（上限 120 字）" : "还可输入 \(120 - trimmedName.count) 字")
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(trimmedName.count > 120 ? Color.bbDanger : Color.bbSubtext)
                                .frame(maxWidth: .infinity, alignment: .trailing)
                        }
                    }

                    VStack(alignment: .leading, spacing: 6) {
                        Text("想让 TA 从哪方面整理")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        TextEditor(text: $sourceQuery)
                            .focused($focusedField, equals: .query)
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .padding(10)
                            .frame(minHeight: 120)
                            .scrollContentBackground(.hidden)
                            .bbCardSurface(cornerRadius: 16)
                            .accessibilityLabel("想让 TA 从哪方面整理")
                            .onChange(of: sourceQuery) { _, _ in
                                if saveError != nil { saveError = nil }
                            }
                        if trimmedQuery.count > 1800 {
                            Text(trimmedQuery.count > 2000 ? "描述超出 \(trimmedQuery.count - 2000) 字（上限 2000 字）" : "还可输入 \(2000 - trimmedQuery.count) 字")
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(trimmedQuery.count > 2000 ? Color.bbDanger : Color.bbSubtext)
                                .frame(maxWidth: .infinity, alignment: .trailing)
                        }
                    }
                }
                .padding(16)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .accessibilityLabel("取消")
                    .disabled(isSaving)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        save()
                    } label: {
                        if isSaving {
                            ProgressView()
                                .accessibilityLabel("正在保存")
                        } else {
                            Text("保存")
                                .fontWeight(.semibold)
                        }
                    }
                    .disabled(!canSave)
                    .keyboardShortcut(.return, modifiers: .command)
                }
            }
            .confirmationDialog("放弃这条印象主题的编辑？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .onAppear {
                focusedField = .name
            }
            .sensoryFeedback(.success, trigger: successHaptic)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .interactiveDismissDisabled(hasChanges || isSaving)
    }

    private func save() {
        guard canSave else { return }
        saveError = nil
        isSaving = true
        Task {
            let result = await onSave(trimmedName, trimmedQuery)
            isSaving = false
            switch result {
            case .accepted:
                successHaptic += 1
                dismiss()
            case let .failed(message):
                saveError = message
            }
        }
    }
}
