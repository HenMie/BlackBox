import SwiftUI
import UIKit
import MarkdownUI
import Networking
import DesignSystem

/// 日记阅读与独立记忆状态；支持上下篇切换、复制/分享、重新生成与删除。
struct DiaryDetailView: View {
    let characterId: String
    let characterName: String
    let memoryEnabled: Bool
    private let client: any DiaryTransporting
    private let orderedEntries: [DiaryEntrySummary]
    private let onSessionExpired: () -> Void
    private let onUpdate: (DiaryEntrySummary) -> Void
    private let onDelete: ((String) -> Void)?
    private let onRegenerate: ((DiaryEntrySummary) -> Void)?

    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.dismiss) private var dismiss
    @State private var store: DiaryDetailStore
    @State private var showDeleteConfirm = false
    @State private var showRegenerateConfirm = false
    @State private var isDeleting = false
    @State private var toast: BBToastMessage?

    private struct ObservationKey: Equatable {
        let active: Bool
        let entryId: String
        let revision: Int
    }

    init(
        entry: DiaryEntrySummary,
        characterId: String,
        characterName: String,
        memoryEnabled: Bool,
        client: any DiaryTransporting,
        orderedEntries: [DiaryEntrySummary] = [],
        onSessionExpired: @escaping () -> Void,
        onUpdate: @escaping (DiaryEntrySummary) -> Void = { _ in },
        onDelete: ((String) -> Void)? = nil,
        onRegenerate: ((DiaryEntrySummary) -> Void)? = nil
    ) {
        self.characterId = characterId
        self.characterName = characterName
        self.memoryEnabled = memoryEnabled
        self.client = client
        self.orderedEntries = orderedEntries
        self.onSessionExpired = onSessionExpired
        self.onUpdate = onUpdate
        self.onDelete = onDelete
        self.onRegenerate = onRegenerate
        _store = State(initialValue: DiaryDetailStore(
            entry: entry, characterId: characterId, client: client,
            onSessionExpired: onSessionExpired, onUpdate: onUpdate
        ))
    }

    private var currentIndex: Int? {
        orderedEntries.firstIndex(where: { $0.id == store.entry.id })
    }

    private var previousEntry: DiaryEntrySummary? {
        guard let idx = currentIndex, idx + 1 < orderedEntries.count else { return nil }
        return orderedEntries[idx + 1]
    }

    private var nextEntry: DiaryEntrySummary? {
        guard let idx = currentIndex, idx > 0 else { return nil }
        return orderedEntries[idx - 1]
    }

    private var shareText: String {
        "\(characterName)的日记 · \(store.entry.displayDate)\n\n\(store.entry.content)"
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text(store.entry.displayDate)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                Markdown(store.entry.content)
                    .markdownTextStyle(\.text) {
                        // MarkdownUI applies Dynamic Type to this base size internally.
                        FontSize(17)
                        ForegroundColor(Color.bbInk)
                    }
                    .markdownTextStyle(\.strong) { FontWeight(.semibold) }
                    .markdownTextStyle(\.link) {
                        ForegroundColor(Color.bbAccent)
                        UnderlineStyle(.single)
                    }
                    .bbMessageTextStyle()
                    .textSelection(.enabled)
                if shouldShowMemorySyncRow {
                    Divider().overlay(Color.bbSeparator)
                    memorySyncRow
                } else if store.errorMessage != nil || store.retryErrorMessage != nil {
                    Divider().overlay(Color.bbSeparator)
                }
                if let error = store.errorMessage {
                    HStack(alignment: .top, spacing: 8) {
                        Label(error, systemImage: "exclamationmark.triangle")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbDanger)
                        Spacer(minLength: 0)
                        Button { store.requestRefresh() } label: {
                            Image(systemName: "arrow.clockwise")
                                .frame(width: 44, height: 44)
                        }
                        .accessibilityLabel("刷新日记状态")
                    }
                }
                if let error = store.retryErrorMessage {
                    Label(error, systemImage: "exclamationmark.triangle")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
            .frame(maxWidth: 760, alignment: .leading)
            .frame(maxWidth: .infinity, alignment: .center)
        }
        .bbPaperBackdrop()
        .navigationTitle("\(characterName)的日记")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                if orderedEntries.count > 1 {
                    Button {
                        if let previousEntry { switchTo(previousEntry) }
                    } label: {
                        Image(systemName: "chevron.left")
                    }
                    .disabled(previousEntry == nil)
                    .accessibilityLabel("上一篇日记")

                    Button {
                        if let nextEntry { switchTo(nextEntry) }
                    } label: {
                        Image(systemName: "chevron.right")
                    }
                    .disabled(nextEntry == nil)
                    .accessibilityLabel("下一篇日记")
                }
                Menu {
                    ShareLink(item: shareText) {
                        Label("分享日记", systemImage: "square.and.arrow.up")
                    }
                    Button {
                        UIPasteboard.general.string = store.entry.content
                        toast = BBToastMessage("已复制日记内容")
                    } label: {
                        Label("复制全文", systemImage: "doc.on.doc")
                    }
                    if onRegenerate != nil {
                        Button {
                            showRegenerateConfirm = true
                        } label: {
                            Label("重新生成", systemImage: "arrow.clockwise")
                        }
                    }
                    Divider()
                    Button(role: .destructive) {
                        showDeleteConfirm = true
                    } label: {
                        Label("删除日记", systemImage: "trash")
                    }
                    .disabled(isDeleting)
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
                .accessibilityLabel("更多日记操作")
            }
        }
        .alert("删除这篇日记？", isPresented: $showDeleteConfirm) {
            Button("删除", role: .destructive) {
                Task { await deleteCurrentEntry() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("删除 \(store.entry.displayDate) 的日记后无法恢复")
        }
        .alert("重新生成这篇日记？", isPresented: $showRegenerateConfirm) {
            Button("重新生成", role: .destructive) {
                let target = store.entry
                onRegenerate?(target)
                dismiss()
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("将替换 \(store.entry.displayDate) 当前的日记内容")
        }
        .bbToast($toast)
        .task(id: ObservationKey(active: scenePhase == .active, entryId: store.entry.id, revision: store.observationRevision)) {
            guard scenePhase == .active else { store.invalidate(); return }
            guard store.entry.memorySyncStatus != "completed" || store.entry.memorySyncError != nil else { return }
            await store.observe()
        }
        .onDisappear { store.invalidate() }
    }

    private func switchTo(_ target: DiaryEntrySummary) {
        store.invalidate()
        store = DiaryDetailStore(
            entry: target,
            characterId: characterId,
            client: client,
            onSessionExpired: onSessionExpired,
            onUpdate: onUpdate
        )
    }

    private func deleteCurrentEntry() async {
        guard !isDeleting else { return }
        isDeleting = true
        defer { isDeleting = false }
        let targetId = store.entry.id
        do {
            try await client.deleteDiaryEntry(entryId: targetId)
            onDelete?(targetId)
            dismiss()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("日记没删掉，稍后再试", isError: true)
        }
    }

    /// 成功静默原则：已开启记忆且同步完成无报错时，不在正文底部显示后台管道状态。
    private var shouldShowMemorySyncRow: Bool {
        guard memoryEnabled else { return true }
        if store.entry.memorySyncError != nil { return true }
        return store.entry.memorySyncStatus != "completed"
    }

    private var memorySyncRow: some View {
        HStack(alignment: .top, spacing: 8) {
            HStack(alignment: .top, spacing: 8) {
                Image(systemName: syncSymbol)
                    .accessibilityHidden(true)
                Text(syncLabel)
                    .font(.bbCaption)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .foregroundStyle(Color.bbInk)
            Spacer(minLength: 0)
            if memoryEnabled && ["failed", "pending", "unconfirmed", "disabled"].contains(store.entry.memorySyncStatus) {
                Button {
                    Task { await store.retryMemorySync() }
                } label: {
                    ZStack {
                        if store.isRetrying { ProgressView() }
                        else { Image(systemName: "arrow.triangle.2.circlepath") }
                    }
                    .frame(width: 44, height: 44)
                }
                .disabled(store.isRetrying)
                .accessibilityLabel("同步到记忆")
            }
        }
        .foregroundStyle(Color.bbInk)
        .accessibilityElement(children: .contain)
    }

    private var syncLabel: String {
        guard memoryEnabled else { return "记忆已关闭" }
        if store.entry.memorySyncStatus == "processing", store.entry.memorySyncError != nil {
            return "记忆状态暂时无法确认"
        }
        switch store.entry.memorySyncStatus {
        case "completed": return "已同步到记忆"
        case "processing": return "记忆同步中"
        case "pending": return "等待同步到记忆"
        case "failed": return "记忆同步失败"
        case "disabled": return "尚未同步到记忆"
        case "unconfirmed": return "历史记忆状态待确认"
        default: return "记忆状态无法识别"
        }
    }

    private var syncSymbol: String {
        guard memoryEnabled else { return "pause.circle" }
        switch store.entry.memorySyncStatus {
        case "completed": return "checkmark.circle"
        case "processing", "pending": return "arrow.triangle.2.circlepath"
        default: return "exclamationmark.circle"
        }
    }
}
