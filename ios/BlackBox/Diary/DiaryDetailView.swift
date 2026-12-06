import SwiftUI
import MarkdownUI
import Networking
import DesignSystem

/// 日记阅读与独立记忆状态；后台暂停查询，前台重新对账。
struct DiaryDetailView: View {
    let characterName: String
    let memoryEnabled: Bool

    @Environment(\.scenePhase) private var scenePhase
    @State private var store: DiaryDetailStore

    private struct ObservationKey: Equatable {
        let active: Bool
        let revision: Int
    }

    init(
        entry: DiaryEntrySummary,
        characterId: String,
        characterName: String,
        memoryEnabled: Bool,
        client: any DiaryTransporting,
        onSessionExpired: @escaping () -> Void,
        onUpdate: @escaping (DiaryEntrySummary) -> Void = { _ in }
    ) {
        self.characterName = characterName
        self.memoryEnabled = memoryEnabled
        _store = State(initialValue: DiaryDetailStore(
            entry: entry, characterId: characterId, client: client,
            onSessionExpired: onSessionExpired, onUpdate: onUpdate
        ))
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
                Divider().overlay(Color.bbSeparator)
                memorySyncRow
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
            .padding(.top, 26)
            .padding(.bottom, 20)
            .frame(maxWidth: 760, alignment: .leading)
            .frame(maxWidth: .infinity, alignment: .center)
        }
        .scrollEdgeEffectHidden(true, for: .top)
        .bbPaperBackdrop()
        .navigationTitle("\(characterName)的日记")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .task(id: ObservationKey(active: scenePhase == .active, revision: store.observationRevision)) {
            guard scenePhase == .active else { store.invalidate(); return }
            await store.observe()
        }
        .onDisappear { store.invalidate() }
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
