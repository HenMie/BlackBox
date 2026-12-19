import SwiftUI
import Networking
import DesignSystem

/// 「问问 TA 记得什么」的查询模式。
enum MemoryAskMode: String, CaseIterable, Identifiable {
    case reflect
    case recall

    var id: String { rawValue }

    var label: String {
        switch self {
        case .reflect: return "综合回忆"
        case .recall: return "原话检索"
        }
    }
}

/// 召回的支撑记忆条目的宽容前端模型。
struct MemoryRecalledFact: Identifiable, Equatable {
    let id: String
    let text: String
    let source: MemoryItem.Source?
    let formedAt: Date?

    init?(_ raw: Components.Schemas.MemoryQueryResultItem, fallbackIndex: Int) {
        let text = (raw.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return nil }
        let rawId = raw.id?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        self.id = rawId.isEmpty ? "recalled-\(fallbackIndex)" : rawId
        self.text = text
        self.source = MemoryItem.parseSource(from: raw.tags)
        self.formedAt = MemoryItem.parseDate(raw.mentionedAt)
            ?? MemoryItem.parseDate(raw.occurredStart)
    }

    static func parseBasedOn(_ rawValue: Any?) -> [MemoryRecalledFact] {
        let items: [[String: Any]]
        if let array = rawValue as? [[String: Any]] {
            items = array
        } else if let dict = rawValue as? [String: Any] {
            if let memories = dict["memories"] as? [[String: Any]] {
                items = memories
            } else if let facts = dict["facts"] as? [[String: Any]] {
                items = facts
            } else {
                items = []
            }
        } else {
            items = []
        }
        return items.enumerated().compactMap { index, entry in
            let text = (entry["text"] as? String ?? entry["content"] as? String ?? "")
                .trimmingCharacters(in: .whitespacesAndNewlines)
            guard !text.isEmpty else { return nil }
            let rawId = (entry["id"] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            let tags = entry["tags"] as? [String]
            let formedRaw = (entry["mentioned_at"] as? String)
                ?? (entry["occurred_start"] as? String)
                ?? (entry["created_at"] as? String)
            return MemoryRecalledFact(
                id: rawId.isEmpty ? "based-on-\(index)" : rawId,
                text: text,
                source: MemoryItem.parseSource(from: tags),
                formedAt: MemoryItem.parseDate(formedRaw)
            )
        }
    }

    private init(id: String, text: String, source: MemoryItem.Source?, formedAt: Date?) {
        self.id = id
        self.text = text
        self.source = source
        self.formedAt = formedAt
    }
}

/// 「问问 TA 记得什么」状态层（支持取消旧请求 / 退出清理防竞态）。
@Observable
@MainActor
final class MemoryAskStore {
    private let client: any MemoryTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private var requestGeneration: Int = 0

    var query: String = ""
    var mode: MemoryAskMode = .reflect
    private(set) var isLoading = false
    private(set) var hasSubmitted = false
    private(set) var errorMessage: String?
    private(set) var answerText: String?
    private(set) var recalledFacts: [MemoryRecalledFact] = []

    init(
        client: any MemoryTransporting,
        characterId: String,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.onSessionExpired = onSessionExpired
    }

    func cancel() {
        requestGeneration += 1
        isLoading = false
    }

    func submit() async {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            errorMessage = "先写下你想问的问题吧"
            return
        }
        requestGeneration += 1
        let generation = requestGeneration
        isLoading = true
        errorMessage = nil
        answerText = nil
        recalledFacts = []
        hasSubmitted = true
        defer {
            if generation == requestGeneration {
                isLoading = false
            }
        }
        do {
            let response = try await client.queryMemory(
                characterId: characterId,
                query: trimmed,
                mode: mode.rawValue,
                profileId: nil,
                maxTokens: 1024
            )
            guard !Task.isCancelled, generation == requestGeneration else { return }
            let trimmedAnswer = response.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            answerText = trimmedAnswer.isEmpty ? nil : trimmedAnswer
            let directResults = (response.results ?? []).enumerated().compactMap { index, item in
                MemoryRecalledFact(item, fallbackIndex: index)
            }
            if !directResults.isEmpty {
                recalledFacts = directResults
            } else {
                recalledFacts = MemoryRecalledFact.parseBasedOn(response.basedOn?.value)
            }
        } catch APIError.unauthenticated {
            guard !Task.isCancelled, generation == requestGeneration else { return }
            onSessionExpired()
        } catch APIError.http(statusCode: 409, code: _, message: _, retryable: _) {
            guard !Task.isCancelled, generation == requestGeneration else { return }
            errorMessage = "TA 的记忆当前已关闭"
        } catch {
            guard !Task.isCancelled, generation == requestGeneration else { return }
            errorMessage = "暂时没能查到相关记忆，请稍后重试"
        }
    }
}

/// 「问问 TA 记得什么」弹层（Semantic Recall / Reflect）。
struct MemoryAskSheet: View {
    let characterName: String
    let store: MemoryAskStore

    @Environment(\.dismiss) private var dismiss
    @FocusState private var isQueryFocused: Bool

    private static let samplePrompts = [
        "你记得我最近在忙什么吗？",
        "我平时喜欢喝什么、吃什么？",
        "有哪些我提过的小约定？",
    ]

    var body: some View {
        @Bindable var bindableStore = store
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Picker("回忆方式", selection: $bindableStore.mode) {
                        ForEach(MemoryAskMode.allCases) { mode in
                            Text(mode.label).tag(mode)
                        }
                    }
                    .pickerStyle(.segmented)
                    .accessibilityLabel("回忆方式")

                    VStack(alignment: .leading, spacing: 8) {
                        TextField("比如：你记得我最近在忙什么吗？", text: $bindableStore.query)
                            .focused($isQueryFocused)
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 10)
                            .frame(minHeight: 44)
                            .bbCardSurface(cornerRadius: 16)
                            .submitLabel(.search)
                            .onSubmit {
                                isQueryFocused = false
                                Task { await store.submit() }
                            }

                        if !store.hasSubmitted {
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ForEach(Self.samplePrompts, id: \.self) { prompt in
                                        Button {
                                            store.query = prompt
                                            Task { await store.submit() }
                                        } label: {
                                            Text(prompt)
                                                .font(.bbCaption)
                                                .foregroundStyle(Color.bbSubtext)
                                                .padding(.horizontal, 10)
                                                .padding(.vertical, 6)
                                                .frame(minHeight: 44)
                                                .bbCardSurface(cornerRadius: 12)
                                        }
                                        .buttonStyle(.plain)
                                    }
                                }
                            }
                        }
                    }

                    BBPrimaryButton("问问 \(characterName)", isLoading: store.isLoading) {
                        isQueryFocused = false
                        Task { await store.submit() }
                    }
                    .disabled(store.query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || store.isLoading)

                    if let errorMessage = store.errorMessage {
                        BBInlineError(errorMessage)
                    }

                    resultSection
                }
                .padding(16)
                .bbReadableWidth(760)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("问问 TA 记得什么")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        dismiss()
                    }
                    .accessibilityLabel("关闭")
                }
            }
            .onAppear {
                isQueryFocused = true
            }
            .onDisappear {
                store.cancel()
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
    }

    @ViewBuilder
    private var resultSection: some View {
        if store.isLoading {
            HStack(spacing: 10) {
                ProgressView()
                Text("正在翻找记忆…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(14)
            .bbCardSurface(cornerRadius: 16)
        } else if let answer = store.answerText {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 6) {
                    Text("✦")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent.opacity(0.7))
                        .accessibilityHidden(true)
                    Text("\(characterName)的回忆")
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbSubtext)
                }
                Text(answer)
                    .bbMessageTextStyle()
                    .foregroundStyle(Color.bbInk)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(14)
            .bbCardSurface(cornerRadius: 16)

            if !store.recalledFacts.isEmpty {
                recalledFactsList
            }
        } else if !store.recalledFacts.isEmpty {
            recalledFactsList
        } else if store.hasSubmitted, store.errorMessage == nil {
            VStack(spacing: 6) {
                Text("✦")
                    .font(.title3.weight(.light))
                    .foregroundStyle(Color.bbAccent.opacity(0.2))
                    .accessibilityHidden(true)
                Text("暂时没想起和这个问题相关的记忆")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 24)
        }
    }

    private var recalledFactsList: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(store.answerText == nil ? "找到的相关记忆" : "参考的记忆片段")
                .font(.bbCaption.weight(.medium))
                .foregroundStyle(Color.bbSubtext)
                .padding(.top, 4)

            ForEach(store.recalledFacts) { fact in
                VStack(alignment: .leading, spacing: 6) {
                    Text(fact.text)
                        .bbMessageTextStyle()
                        .foregroundStyle(Color.bbInk)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    HStack(spacing: 8) {
                        if let label = fact.source?.label {
                            Text(label)
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        if let formedAt = fact.formedAt {
                            Text(formedAt, format: .dateTime.year().month().day())
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
                .padding(12)
                .bbCardSurface(cornerRadius: 16)
            }
        }
    }
}
