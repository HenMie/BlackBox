import SwiftUI
import PhotosUI
import DesignSystem

/// P4 悬浮玻璃输入栏(上下两段式):上半是 1–5 行自适应输入区,下半是功能排——
/// 图片 / 贴纸(可选 accessory)居左,➤ 杏茶实心圆钮居右。
/// 采用原生 iOS 26/27 Liquid Glass(.bbFloatingGlass),所有交互位 ≥ 44×44pt,
/// 支持 iPad 外接键盘 ⌘Return 发送。
struct ChatInputBar<Accessory: View>: View {
    @Binding var text: String
    var isStreaming: Bool = false
    var isCancelling: Bool = false
    var onPickImage: (ChatStore.PendingImage) -> Void
    var onSend: () -> Void
    var onStop: () -> Void = {}
    var onSticker: () -> Void = {}
    @ViewBuilder var accessory: () -> Accessory

    @State private var pickedItem: PhotosPickerItem?
    @FocusState private var isFocused: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var canSend: Bool {
        !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            TextField("和 TA 说点什么…", text: $text, axis: .vertical)
                .focused($isFocused)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .lineLimit(1 ... 5)
                .padding(.horizontal, 16)
                .padding(.top, 12)
                .padding(.bottom, 4)
                .background {
                    Color.clear
                        .contentShape(Rectangle())
                        .onTapGesture { isFocused = true }
                        .accessibilityHidden(true)
                }

            HStack(spacing: 2) {
                PhotosPicker(selection: $pickedItem, matching: .images) {
                    Image(systemName: "photo")
                        .font(.body)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .accessibilityLabel("发送图片")

                Button(action: onSticker) {
                    Image(systemName: "face.smiling")
                        .font(.body)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("发送贴纸")

                accessory()
                    .padding(.leading, 2)

                Spacer(minLength: 8)

                if isStreaming && !canSend {
                    stopButton(prominent: true)
                } else {
                    if isStreaming {
                        stopButton(prominent: false)
                    }
                    sendButton
                }
            }
            .padding(.horizontal, 8)
            .padding(.bottom, 6)
        }
        .bbFloatingGlass(cornerRadius: 24)
        .padding(.horizontal, 12)
        .padding(.bottom, 6)
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            pickedItem = nil
            Task { await loadPicked(item) }
        }
    }

    private var sendButton: some View {
        Button(action: onSend) {
            Image(systemName: "arrow.up")
                .font(.body.weight(.semibold))
                .foregroundStyle(canSend ? Color.bbOnAccent : Color.bbSubtext)
                .frame(width: 34, height: 34)
                .background(
                    canSend ? Color.bbAccent : Color.bbSeparator,
                    in: Circle()
                )
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(!canSend)
        .keyboardShortcut(.return, modifiers: .command)
        .animation(reduceMotion ? nil : .spring(duration: 0.25), value: canSend)
        .accessibilityLabel(isStreaming ? "排队发送" : "发送")
    }

    private func stopButton(prominent: Bool) -> some View {
        Button(action: onStop) {
            Group {
                if isCancelling {
                    ProgressView()
                        .controlSize(.small)
                        .tint(prominent ? Color.bbBackground : Color.bbSubtext)
                } else if prominent {
                    Image(systemName: "stop.fill")
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(Color.bbBackground)
                } else {
                    Image(systemName: "stop.circle")
                        .font(.body)
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .frame(width: prominent ? 34 : 44, height: prominent ? 34 : 44)
            .background {
                if prominent {
                    Circle().fill(Color.bbInk)
                }
            }
            .frame(width: 44, height: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(isCancelling)
        .keyboardShortcut(.escape, modifiers: [])
        .animation(reduceMotion ? nil : .spring(duration: 0.25), value: isCancelling)
        .accessibilityLabel(isCancelling ? "正在停止回复" : "停止回复")
    }

    private func loadPicked(_ item: PhotosPickerItem) async {
        guard let data = try? await item.loadTransferable(type: Data.self) else { return }
        if let prepared = ChatImageCompressor.prepare(data) {
            onPickImage(ChatStore.PendingImage(
                data: prepared.data,
                filename: prepared.filename,
                mimeType: prepared.mimeType
            ))
            return
        }
        let contentType = item.supportedContentTypes.first
        let mimeType = contentType?.preferredMIMEType ?? "image/jpeg"
        let ext = contentType?.preferredFilenameExtension ?? "jpg"
        onPickImage(ChatStore.PendingImage(data: data, filename: "图片.\(ext)", mimeType: mimeType))
    }
}

extension ChatInputBar where Accessory == EmptyView {
    init(
        text: Binding<String>,
        isStreaming: Bool = false,
        isCancelling: Bool = false,
        onPickImage: @escaping (ChatStore.PendingImage) -> Void,
        onSend: @escaping () -> Void,
        onStop: @escaping () -> Void = {},
        onSticker: @escaping () -> Void = {}
    ) {
        self.init(
            text: text,
            isStreaming: isStreaming,
            isCancelling: isCancelling,
            onPickImage: onPickImage,
            onSend: onSend,
            onStop: onStop,
            onSticker: onSticker
        ) {
            EmptyView()
        }
    }
}

#Preview("浅色") {
    VStack {
        Spacer()
        ChatInputBar(text: .constant("今天过得怎么样？"), onPickImage: { _ in }, onSend: {})
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack {
        Spacer()
        ChatInputBar(text: .constant("今天过得怎么样？"), onPickImage: { _ in }, onSend: {})
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
