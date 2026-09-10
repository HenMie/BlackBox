import SwiftUI
import PhotosUI
import DesignSystem

/// P4 输入栏(上下两段式):上半是输入区,下半是功能排——
/// 图片 / 贴纸 / 模型选择药丸(以 accessory 注入)居左,➤ 杏茶实心圆钮居右。
/// 玻璃材质 + 发丝线勾边;流式中也可输入并发送(进排队)。
struct ChatInputBar<Accessory: View>: View {
    @Binding var text: String
    /// 选图完成(进入预览)。
    var onPickImage: (ChatStore.PendingImage) -> Void
    var onSend: () -> Void
    /// 贴纸面板入口(三期)。
    var onSticker: () -> Void = {}
    /// 功能排左侧的附加内容(模型选择药丸;没有传 EmptyView)。
    @ViewBuilder var accessory: () -> Accessory

    @State private var pickedItem: PhotosPickerItem?
    /// 输入框焦点(点击输入区任意位置都聚焦,不用瞄准文字那一行)。
    @FocusState private var isFocused: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var canSend: Bool {
        !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            // 上半:输入区。
            // 留白也算输入区命中范围:此前只有文字那一行可点,点在上下/左右留白上
            // 什么都不发生(用户看到的就是“点了输入框等半天才出光标”)。
            TextField("和 TA 说点什么…", text: $text, axis: .vertical)
                .focused($isFocused)
                .font(.bbMessage)
                .lineLimit(1 ... 5)
                .padding(.horizontal, 14)
                .padding(.top, 10)
                .background {
                    Color.clear
                        .contentShape(Rectangle())
                        .onTapGesture { isFocused = true }
                        .accessibilityHidden(true)
                }

            // 下半:功能排(图片 / 贴纸 / 模型药丸 … 发送)。
            HStack(spacing: 4) {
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
                .accessibilityLabel("发送贴纸")

                accessory()
                    .padding(.leading, 2)

                Spacer(minLength: 8)

                Button(action: onSend) {
                    Image(systemName: "arrow.up")
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.bbOnAccent)
                        .frame(width: 34, height: 34)
                        .background(
                            canSend ? Color.bbAccent : Color.bbSubtext.opacity(0.35),
                            in: Circle()
                        )
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .disabled(!canSend)
                // 可发状态切换是一颗小弹簧:按下之前就让人知道"活了"。
                .animation(reduceMotion ? nil : .spring(duration: 0.25), value: canSend)
                .accessibilityLabel("发送")
            }
            .padding(.horizontal, 8)
            .padding(.bottom, 6)
        }
        .background(
            .regularMaterial,
            in: RoundedRectangle(cornerRadius: 22, style: .continuous)
        )
        .overlay {
            // 玻璃之上勾一圈发丝线,输入栏从纸面上浮起来的边界更清晰。
            RoundedRectangle(cornerRadius: 22, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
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

/// 无功能附加内容的便捷初始化(预览、测试用)。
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
        ChatInputBar(text: .constant("今天过得怎么样?"), onPickImage: { _ in }, onSend: {}) {
            ModelSelectorPill(title: "默认模型", action: {})
        }
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack {
        Spacer()
        ChatInputBar(text: .constant("今天过得怎么样?"), onPickImage: { _ in }, onSend: {}) {
            ModelSelectorPill(title: "默认模型", action: {})
        }
        ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
    }
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
