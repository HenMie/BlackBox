import SwiftUI
import PhotosUI
import DesignSystem

/// P4 输入栏:玻璃材质;占位"和 TA 说点什么…";图片入口(相册选图,
/// 预览后发送);➤ 杏茶实心圆钮。流式中也可输入并发送(进排队)。
struct ChatInputBar: View {
    @Binding var text: String
    /// 选图完成(进入预览)。
    var onPickImage: (ChatStore.PendingImage) -> Void
    var onSend: () -> Void
    /// 贴纸面板入口(三期)。
    var onSticker: () -> Void = {}

    @State private var pickedItem: PhotosPickerItem?

    private var canSend: Bool {
        !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        HStack(alignment: .bottom, spacing: 10) {
            PhotosPicker(selection: $pickedItem, matching: .images) {
                Image(systemName: "photo")
                    .font(.title3)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 36, height: 36)
            }
            .accessibilityLabel("发送图片")

            Button(action: onSticker) {
                Image(systemName: "sticker")
                    .font(.title3)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 36, height: 36)
            }
            .accessibilityLabel("发送贴纸")

            TextField("和 TA 说点什么…", text: $text, axis: .vertical)
                .font(.bbMessage)
                .lineLimit(1 ... 5)
                .padding(.vertical, 8)

            Button(action: onSend) {
                Image(systemName: "arrow.up")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(Color.bbOnAccent)
                    .frame(width: 34, height: 34)
                    .background(
                        canSend ? Color.bbAccent : Color.bbSubtext.opacity(0.35),
                        in: Circle()
                    )
            }
            .disabled(!canSend)
            .accessibilityLabel("发送")
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(
            .regularMaterial,
            in: RoundedRectangle(cornerRadius: 22, style: .continuous)
        )
        .padding(.horizontal, 10)
        .padding(.bottom, 6)
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            pickedItem = nil
            Task { await loadPicked(item) }
        }
    }

    private func loadPicked(_ item: PhotosPickerItem) async {
        guard let data = try? await item.loadTransferable(type: Data.self) else { return }
        // B2:上传前先压缩(大图 downscale 到长边 2048 + jpeg 0.85);
        // 压不了(解码失败等)回退原始数据,保持既有行为。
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

#Preview("浅色") {
    VStack {
        Spacer()
        ChatInputBar(text: .constant("今天过得怎么样?"), onPickImage: { _ in }, onSend: {})
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack {
        Spacer()
        ChatInputBar(text: .constant("今天过得怎么样?"), onPickImage: { _ in }, onSend: {})
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
