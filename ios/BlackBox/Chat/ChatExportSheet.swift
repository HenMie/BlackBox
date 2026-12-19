import SwiftUI
import UIKit
import Networking
import DesignSystem

/// 单对话导出格式与临时文件写入辅助（供单测与 ShareLink 复用）。
enum ChatExportFormat: String, CaseIterable, Identifiable, Sendable {
    case markdown
    case json

    var id: String { rawValue }

    var title: String {
        switch self {
        case .markdown: "Markdown 文档"
        case .json: "JSON 数据"
        }
    }

    static func pruneTemporaryExports(
        baseDirectory: URL = FileManager.default.temporaryDirectory
    ) {
        let rootDir = baseDirectory.appendingPathComponent("blackbox-exports", isDirectory: true)
        try? FileManager.default.removeItem(at: rootDir)
    }

    static func writeTemporaryFile(
        filename: String,
        content: String,
        baseDirectory: URL = FileManager.default.temporaryDirectory
    ) throws -> URL {
        pruneTemporaryExports(baseDirectory: baseDirectory)
        let exportDir = baseDirectory
            .appendingPathComponent("blackbox-exports", isDirectory: true)
            .appendingPathComponent(UUID().uuidString.lowercased(), isDirectory: true)
        try FileManager.default.createDirectory(at: exportDir, withIntermediateDirectories: true)
        let safeName = URL(fileURLWithPath: filename).lastPathComponent
        let fileURL = exportDir.appendingPathComponent(safeName.isEmpty ? "chat-export.txt" : safeName)
        try Data(content.utf8).write(to: fileURL, options: [.atomic])
        return fileURL
    }

    static func previewSnippet(from content: String, maxCharacters: Int = 800) -> String {
        if content.count <= maxCharacters {
            return content
        }
        return String(content.prefix(maxCharacters)) + "\n…"
    }
}

/// 导出弹层状态机（切换格式时自动拉取并防止旧请求覆盖新结果）。
@Observable
@MainActor
final class ChatExportStore {
    enum Phase: Equatable {
        case loading
        case loaded(Components.Schemas.ConversationExportResponse)
        case failed(String)
    }

    private let exportAction: (String) async throws -> Components.Schemas.ConversationExportResponse
    private let onSessionExpired: () -> Void
    private var generation = 0

    var format: ChatExportFormat = .markdown
    private(set) var phase: Phase = .loading
    private(set) var shareFileURL: URL?

    init(
        exportAction: @escaping (String) async throws -> Components.Schemas.ConversationExportResponse,
        onSessionExpired: @escaping () -> Void
    ) {
        self.exportAction = exportAction
        self.onSessionExpired = onSessionExpired
    }

    func load(format newFormat: ChatExportFormat? = nil) async {
        if let newFormat {
            format = newFormat
        }
        generation &+= 1
        let expected = generation
        phase = .loading
        shareFileURL = nil
        do {
            let response = try await exportAction(format.rawValue)
            guard expected == generation, !Task.isCancelled else { return }
            shareFileURL = try? ChatExportFormat.writeTemporaryFile(
                filename: response.filename,
                content: response.content
            )
            phase = .loaded(response)
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard expected == generation else { return }
            onSessionExpired()
        } catch let apiError as APIError {
            guard expected == generation else { return }
            phase = .failed(apiError.userFacingMessage)
        } catch {
            guard expected == generation else { return }
            phase = .failed("导出未成功，稍后再试")
        }
    }
}

/// P4 单会话导出半屏弹层：格式切换 + 消息数 + 预览 + ShareLink + 复制全文。
struct ChatExportSheet: View {
    @State private var store: ChatExportStore
    @State private var copiedToast: BBToastMessage?
    @Environment(\.dismiss) private var dismiss

    init(
        exportAction: @escaping (String) async throws -> Components.Schemas.ConversationExportResponse,
        onSessionExpired: @escaping () -> Void
    ) {
        _store = State(initialValue: ChatExportStore(
            exportAction: exportAction,
            onSessionExpired: onSessionExpired
        ))
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("导出格式")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        Picker("导出格式", selection: Binding(
                            get: { store.format },
                            set: { next in
                                Task { await store.load(format: next) }
                            }
                        )) {
                            ForEach(ChatExportFormat.allCases) { item in
                                Text(item.title).tag(item)
                            }
                        }
                        .pickerStyle(.segmented)
                    }

                    content
                }
                .padding(20)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .navigationTitle("导出对话")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("关闭")
                }
            }
            .task { await store.load() }
            .onDisappear { ChatExportFormat.pruneTemporaryExports() }
            .bbToast($copiedToast)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            HStack(spacing: 10) {
                ProgressView()
                Text("正在整理对话内容…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .frame(maxWidth: .infinity, alignment: .center)
            .padding(.vertical, 36)

        case let .failed(message):
            VStack(alignment: .leading, spacing: 12) {
                BBInlineError(message)
                Button {
                    Task { await store.load() }
                } label: {
                    Label("重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbAccent)
                        .frame(minHeight: 44)
                }
                .buttonStyle(.plain)
            }

        case let .loaded(payload):
            VStack(alignment: .leading, spacing: 14) {
                HStack {
                    Text(payload.filename)
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbInk)
                        .lineLimit(1)
                    Spacer()
                    Text("共 \(payload.messageCount) 条消息")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }

                VStack(alignment: .leading, spacing: 6) {
                    Text("内容预览")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    ScrollView {
                        Text(ChatExportFormat.previewSnippet(from: payload.content))
                            .font(.footnote.monospaced())
                            .foregroundStyle(Color.bbInk)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .textSelection(.enabled)
                            .padding(12)
                    }
                    .frame(minHeight: 120, maxHeight: 220)
                    .bbCardSurface(cornerRadius: 12)
                }

                if let fileURL = store.shareFileURL {
                    ShareLink(
                        item: fileURL,
                        preview: SharePreview(payload.filename)
                    ) {
                        HStack(spacing: 8) {
                            Image(systemName: "square.and.arrow.up")
                                .accessibilityHidden(true)
                            Text("分享文件")
                                .font(.bbListTitle.weight(.semibold))
                        }
                        .foregroundStyle(Color.bbOnAccent)
                        .frame(maxWidth: .infinity, minHeight: 50)
                        .padding(.horizontal, 16)
                        .background(Color.bbAccent, in: Capsule())
                    }
                    .buttonStyle(.plain)
                }

                Button {
                    UIPasteboard.general.string = payload.content
                    copiedToast = BBToastMessage("已复制全文")
                } label: {
                    HStack(spacing: 6) {
                        Image(systemName: "doc.on.doc")
                            .accessibilityHidden(true)
                        Text("复制全文")
                            .font(.bbMessage.weight(.medium))
                    }
                    .foregroundStyle(Color.bbAccent)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .background(Color.clear, in: Capsule())
                    .overlay {
                        Capsule().strokeBorder(Color.bbAccent, lineWidth: 1)
                    }
                }
                .buttonStyle(.plain)
            }
        }
    }
}
