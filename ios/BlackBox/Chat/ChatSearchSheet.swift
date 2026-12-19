import SwiftUI
import Networking
import DesignSystem

/// 搜索结果摘要高亮纯逻辑（大小写不敏感匹配所有出现位置，供单测直接校验）。
enum ChatSearchHighlighter {
    static func highlightedSnippet(_ snippet: String, query: String) -> AttributedString {
        var attributed = AttributedString(snippet)
        let trimmedQuery = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedQuery.isEmpty, !snippet.isEmpty else { return attributed }

        var searchStart = snippet.startIndex
        while searchStart < snippet.endIndex,
              let range = snippet.range(
                  of: trimmedQuery,
                  options: [.caseInsensitive, .diacriticInsensitive],
                  range: searchStart..<snippet.endIndex
              ) {
            guard !range.isEmpty else { break }
            if let attrStart = AttributedString.Index(range.lowerBound, within: attributed),
               let attrEnd = AttributedString.Index(range.upperBound, within: attributed) {
                attributed[attrStart..<attrEnd].foregroundColor = Color.bbAccent
                attributed[attrStart..<attrEnd].inlinePresentationIntent = .stronglyEmphasized
            }
            searchStart = range.upperBound
        }
        return attributed
    }
}

/// 会话内消息搜索状态机（防抖、取消过期请求、空态/错误态/未登录分流）。
@Observable
@MainActor
final class ChatSearchStore {
    enum Phase: Equatable {
        case idle
        case searching
        case loaded
        case failed(String)
    }

    private let searchAction: (String) async throws -> Components.Schemas.ConversationMessageSearchResponse
    private let onSessionExpired: () -> Void
    private let debounceNanoseconds: UInt64

    var query = ""
    private(set) var phase: Phase = .idle
    private(set) var items: [Components.Schemas.ConversationMessageSearchItem] = []
    private(set) var totalMatches: Int = 0
    private(set) var executedQuery = ""
    private var searchTask: Task<Void, Never>?
    private var requestGeneration = 0

    init(
        searchAction: @escaping (String) async throws -> Components.Schemas.ConversationMessageSearchResponse,
        onSessionExpired: @escaping () -> Void,
        debounceNanoseconds: UInt64 = 300_000_000
    ) {
        self.searchAction = searchAction
        self.onSessionExpired = onSessionExpired
        self.debounceNanoseconds = debounceNanoseconds
    }

    func queryDidChange(_ raw: String) {
        query = raw
        searchTask?.cancel()
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            requestGeneration &+= 1
            phase = .idle
            items = []
            totalMatches = 0
            executedQuery = ""
            return
        }
        let generation = requestGeneration &+ 1
        requestGeneration = generation
        searchTask = Task { @MainActor [weak self] in
            if let delay = self?.debounceNanoseconds, delay > 0 {
                do {
                    try await Task.sleep(nanoseconds: delay)
                } catch {
                    return
                }
            }
            guard let self, !Task.isCancelled, self.requestGeneration == generation else { return }
            await self.performSearch(trimmed: trimmed, generation: generation)
        }
    }

    func submitNow() async {
        searchTask?.cancel()
        searchTask = nil
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            requestGeneration &+= 1
            phase = .idle
            items = []
            totalMatches = 0
            executedQuery = ""
            return
        }
        requestGeneration &+= 1
        let generation = requestGeneration
        let task = Task { @MainActor [weak self] in
            guard let self, !Task.isCancelled, self.requestGeneration == generation else { return }
            await self.performSearch(trimmed: trimmed, generation: generation)
        }
        searchTask = task
        await task.value
    }

    func cancelPending() {
        requestGeneration &+= 1
        searchTask?.cancel()
        searchTask = nil
    }

    private func performSearch(trimmed: String, generation: Int) async {
        guard trimmed.count <= 200 else {
            phase = .failed("关键词最多 200 个字符")
            return
        }
        phase = .searching
        do {
            let response = try await searchAction(trimmed)
            guard requestGeneration == generation, !Task.isCancelled else { return }
            items = response.items
            totalMatches = Int(response.totalMatches)
            executedQuery = trimmed
            phase = .loaded
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard requestGeneration == generation else { return }
            onSessionExpired()
        } catch let apiError as APIError {
            guard requestGeneration == generation else { return }
            phase = .failed(apiError.userFacingMessage)
        } catch {
            guard requestGeneration == generation else { return }
            phase = .failed("搜索没成功，稍后再试")
        }
    }
}

/// P4 会话内搜索半屏弹层：暖纸卡片结果行 + 关键词高亮 + 点按定位跳转。
struct ChatSearchSheet: View {
    let characterName: String
    let timeZone: TimeZone
    @State private var store: ChatSearchStore
    var onSelectHit: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @FocusState private var isSearchFocused: Bool

    init(
        characterName: String,
        timeZone: TimeZone,
        searchAction: @escaping (String) async throws -> Components.Schemas.ConversationMessageSearchResponse,
        onSessionExpired: @escaping () -> Void,
        onSelectHit: @escaping (String) -> Void
    ) {
        self.characterName = characterName
        self.timeZone = timeZone
        _store = State(initialValue: ChatSearchStore(
            searchAction: searchAction,
            onSessionExpired: onSessionExpired
        ))
        self.onSelectHit = onSelectHit
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                searchField
                    .padding(.horizontal, 16)
                    .padding(.top, 8)
                    .padding(.bottom, 10)

                content
            }
            .navigationTitle("搜索聊天记录")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        store.cancelPending()
                        dismiss()
                    }
                    .accessibilityLabel("关闭")
                }
            }
            .onAppear { isSearchFocused = true }
            .onDisappear { store.cancelPending() }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
    }

    private var searchField: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass")
                .font(.subheadline)
                .foregroundStyle(Color.bbSubtext)
                .accessibilityHidden(true)

            TextField(
                "搜索当前对话中的关键词",
                text: Binding(
                    get: { store.query },
                    set: { store.queryDidChange($0) }
                )
            )
            .focused($isSearchFocused)
            .submitLabel(.search)
            .onSubmit {
                Task { await store.submitNow() }
            }
            .font(.bbMessage)
            .foregroundStyle(Color.bbInk)
            .frame(minHeight: 44)

            if !store.query.isEmpty {
                Button {
                    store.queryDidChange("")
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.subheadline)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minWidth: 44, minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("清空搜索词")
            }
        }
        .padding(.leading, 12)
        .padding(.trailing, store.query.isEmpty ? 12 : 2)
        .bbCardSurface(cornerRadius: 12)
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .idle:
            BBEmptyState(
                symbol: "magnifyingglass",
                title: "找回说过的话",
                message: "输入关键词，在当前对话记录中快速定位"
            )
        case .searching:
            VStack(spacing: 10) {
                ProgressView()
                Text("正在搜索…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        case let .failed(message):
            VStack(spacing: 12) {
                BBInlineError(message)
                    .padding(.horizontal, 16)
                Button {
                    Task { await store.submitNow() }
                } label: {
                    Label("重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbAccent)
                        .padding(.horizontal, 16)
                        .frame(minHeight: 44)
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .padding(.top, 16)
        case .loaded:
            if store.items.isEmpty {
                BBEmptyState(
                    symbol: "text.magnifyingglass",
                    title: "没有找到相关消息",
                    message: "换个关键词试试看"
                )
            } else {
                List {
                    Section {
                        ForEach(store.items, id: \.id) { item in
                            Button {
                                store.cancelPending()
                                dismiss()
                                onSelectHit(item.id)
                            } label: {
                                searchRow(item)
                            }
                            .buttonStyle(.plain)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    } header: {
                        Text("找到 \(store.totalMatches) 条结果")
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                            .textCase(nil)
                    }
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
                .scrollDismissesKeyboard(.interactively)
            }
        }
    }

    private func searchRow(_ item: Components.Schemas.ConversationMessageSearchItem) -> some View {
        let roleLabel = item.role == "user" ? "我" : characterName
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Text(roleLabel)
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(item.role == "user" ? Color.bbAccent : Color.bbInk)
                if item.bookmarked == true {
                    Label("已珍藏", systemImage: "bookmark.fill")
                        .font(.caption2)
                        .foregroundStyle(Color.bbAccent)
                        .labelStyle(.iconOnly)
                        .accessibilityLabel("已珍藏")
                }
                Spacer()
                Text(ConversationTimeFormatter.string(for: item.createdAt, timeZone: timeZone))
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            Text(ChatSearchHighlighter.highlightedSnippet(item.snippet, query: store.executedQuery))
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .lineLimit(3)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(.vertical, 4)
        .frame(minHeight: 44, alignment: .leading)
        .contentShape(Rectangle())
    }
}
