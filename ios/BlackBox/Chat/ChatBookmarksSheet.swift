import SwiftUI
import Networking
import DesignSystem

/// 会话内珍藏消息列表半屏弹层：暖纸卡片、点按定位跳转、左滑取消珍藏。
struct ChatBookmarksSheet: View {
    let characterName: String
    let timeZone: TimeZone
    var loadBookmarks: () async throws -> [ChatMessage]
    var onRemoveBookmark: (String) async -> Bool
    var onSessionExpired: () -> Void
    var onSelectMessage: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var items: [ChatMessage] = []
    @State private var isLoading = true
    @State private var errorMessage: String?

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("珍藏的消息")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                            .accessibilityLabel("关闭")
                    }
                }
                .task { await reload() }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
    }

    @ViewBuilder
    private var content: some View {
        if isLoading {
            VStack(spacing: 10) {
                ProgressView()
                Text("正在加载珍藏…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let errorMessage, items.isEmpty {
            VStack(spacing: 12) {
                BBInlineError(errorMessage)
                    .padding(.horizontal, 16)
                Button {
                    Task { await reload() }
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
            .padding(.top, 20)
        } else if items.isEmpty {
            BBEmptyState(
                symbol: "bookmark",
                title: "还没有珍藏的消息",
                message: "长按任意一条对话消息，点「珍藏」留住它"
            )
        } else {
            List {
                if let errorMessage {
                    BBInlineError(errorMessage)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
                Section {
                    ForEach(items) { item in
                        Button {
                            dismiss()
                            onSelectMessage(item.id)
                        } label: {
                            bookmarkRow(item)
                        }
                        .buttonStyle(.plain)
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                        .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                            Button(role: .destructive) {
                                Task { await remove(item) }
                            } label: {
                                Label("取消珍藏", systemImage: "bookmark.slash")
                            }
                            .tint(Color.bbDanger)
                        }
                    }
                } header: {
                    Text("共 \(items.count) 条珍藏")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                        .textCase(nil)
                }
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .refreshable { await reload() }
        }
    }

    private func bookmarkRow(_ item: ChatMessage) -> some View {
        let preview: String
        if !item.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            preview = item.text
        } else if !item.images.isEmpty {
            preview = "[图片]"
        } else if !item.stickerIds.isEmpty {
            preview = "[贴纸]"
        } else {
            preview = "（无文字内容）"
        }
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Label("已珍藏", systemImage: "bookmark.fill")
                    .font(.caption2)
                    .foregroundStyle(Color.bbAccent)
                    .labelStyle(.iconOnly)
                    .accessibilityLabel("已珍藏")
                Text(item.isMine ? "我" : characterName)
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(item.isMine ? Color.bbAccent : Color.bbInk)
                Spacer()
                Text(ConversationTimeFormatter.string(for: item.createdAt, timeZone: timeZone))
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            Text(preview)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .lineLimit(3)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(.vertical, 4)
        .frame(minHeight: 44, alignment: .leading)
        .contentShape(Rectangle())
    }

    private func reload() async {
        isLoading = items.isEmpty
        errorMessage = nil
        defer { isLoading = false }
        do {
            items = try await loadBookmarks()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let apiError as APIError {
            errorMessage = apiError.userFacingMessage
        } catch {
            errorMessage = "没加载出来，稍后再试"
        }
    }

    private func remove(_ item: ChatMessage) async {
        errorMessage = nil
        let previous = items
        items.removeAll { $0.id == item.id }
        let succeeded = await onRemoveBookmark(item.id)
        if !succeeded {
            items = previous
            errorMessage = "没取消成功，稍后再试"
        }
    }
}
