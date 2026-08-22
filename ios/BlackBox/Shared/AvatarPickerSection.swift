import SwiftUI
import PhotosUI
import DesignSystem

/// 头像选择区:PhotosPicker + 预览 + 说明文案(伙伴 / 身份表单共用)。
/// PhotosPicker 的 label 闭包是非隔离上下文,引用 MainActor 状态会有告警,
/// 因此 label 只放透明热区,预览与角标画在它下面。
struct AvatarPickerSection: View {
    @Binding var pickedImageData: Data?
    let name: String
    let existingAvatarUrl: String?

    @State private var pickedItem: PhotosPickerItem?

    var body: some View {
        VStack(spacing: 8) {
            ZStack(alignment: .bottomTrailing) {
                preview
                PhotosPicker(selection: $pickedItem, matching: .images, photoLibrary: .shared()) {
                    Color.clear
                        .frame(width: 96, height: 96)
                        .contentShape(Circle())
                }
                .buttonStyle(.plain)
                Image(systemName: "camera.fill")
                    .font(.system(size: 12))
                    .foregroundStyle(Color.bbOnAccent)
                    .padding(6)
                    .background(Color.bbAccent, in: Circle())
                    .allowsHitTesting(false)
            }
            Text("头像可选,不选就用名字首字")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
        }
        .onChange(of: pickedItem) { _, newValue in
            Task { await loadPickedImage(newValue) }
        }
    }

    /// 头像预览:新选图 > 已有头像 > 首字兜底。
    @ViewBuilder
    private var preview: some View {
        if let pickedImageData, let image = UIImage(data: pickedImageData) {
            Image(uiImage: image)
                .resizable()
                .scaledToFill()
                .frame(width: 96, height: 96)
                .clipShape(Circle())
        } else {
            CharacterAvatarView(name: name.isEmpty ? "✦" : name, avatarUrl: existingAvatarUrl, size: 96)
        }
    }

    private func loadPickedImage(_ item: PhotosPickerItem?) async {
        guard let item,
              let data = try? await item.loadTransferable(type: Data.self) else { return }
        // 统一压成 jpeg 上传,控制体积。
        if let image = UIImage(data: data), let jpeg = image.jpegData(compressionQuality: 0.85) {
            pickedImageData = jpeg
        } else {
            pickedImageData = data
        }
    }
}

#Preview("浅色") {
    AvatarPickerSection(pickedImageData: .constant(nil), name: "安安", existingAvatarUrl: nil)
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    AvatarPickerSection(pickedImageData: .constant(nil), name: "", existingAvatarUrl: nil)
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
