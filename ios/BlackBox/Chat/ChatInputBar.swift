import SwiftUI
import PhotosUI
import DesignSystem

/// P4 悬浮玻璃输入栏(上下两段式):上半是 1–5 行自适应输入区,下半是功能排——
/// 图片 / 贴纸(可选 accessory)居左,➤ 杏茶实心圆钮居右。
/// 采用原生 iOS 26/27 Liquid Glass(.bbFloatingGlass),所有交互位 ≥ 44×44pt,
/// 支持 iPad 外接键盘 ⌘Return 发送。
struct ChatInputBar<Accessory: View>: View {
    @Binding var text: String
    var onPickImage: (ChatStore.PendingImage) -> Void
    var onSend: () -> Void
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
                .accessibilityLabel("发送")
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
        onPickImage: @escaping (ChatStore.PendingImage) -> Void,
        onSend: @escaping () -> Void,
        onSticker: @escaping () -> Void = {}
    ) {
        self.init(text: text, onPickImage: onPickImage, onSend: onSend, onSticker: onSticker) {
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
