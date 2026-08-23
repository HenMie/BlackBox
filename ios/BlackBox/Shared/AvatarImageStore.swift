import SwiftUI
import Networking
import DesignSystem

/// 鉴权头像加载器:媒体端点需要 Bearer token,`AsyncImage` 直链拿不到,
/// 统一经 `BlackBoxClient.mediaData` 拉取并内存缓存。
/// 只识别自家媒体 URL(`/api/v1/media/{id}`,由上传流程写入 `avatar_url`);
/// 其它形态的 URL 返回 nil,由调用方走首字兜底。
@Observable
@MainActor
final class AvatarImageStore {
    private let client: BlackBoxClient
    private var images: [String: UIImage] = [:]
    /// 简易 LRU(头像 + 消息图片 + 贴纸共用一份缓存;上限防吃内存)。
    private var recent: [String] = []
    private let cacheLimit = 120
    private var inflight: Set<String> = []

    init(client: BlackBoxClient) {
        self.client = client
    }

    /// 同步返回已缓存图;未缓存则触发后台加载(完成后视图经 @Observable 自动刷新)。
    func image(forAvatarUrl avatarUrl: String?) -> UIImage? {
        guard let avatarUrl, let mediaId = Self.mediaId(from: avatarUrl) else { return nil }
        return image(forMediaId: mediaId)
    }

    /// 按媒体 id 直接取(消息图片 / 贴纸;服务端点需要 token,AsyncImage 不可用)。
    func image(forMediaId mediaId: String) -> UIImage? {
        if let image = images[mediaId] {
            touch(mediaId)
            return image
        }
        if !inflight.contains(mediaId) {
            inflight.insert(mediaId)
            Task { await self.load(mediaId: mediaId) }
        }
        return nil
    }

    func invalidate(avatarUrl: String?) {
        guard let avatarUrl, let mediaId = Self.mediaId(from: avatarUrl) else { return }
        images.removeValue(forKey: mediaId)
        recent.removeAll { $0 == mediaId }
    }

    private func touch(_ mediaId: String) {
        recent.removeAll { $0 == mediaId }
        recent.append(mediaId)
    }

    private func evictIfNeeded() {
        while recent.count > cacheLimit {
            let evicted = recent.removeFirst()
            images.removeValue(forKey: evicted)
        }
    }

    private func load(mediaId: String) async {
        defer { inflight.remove(mediaId) }
        guard let data = try? await client.mediaData(id: mediaId),
              let image = UIImage(data: data) else { return }
        images[mediaId] = image
        touch(mediaId)
        evictIfNeeded()
    }

    private static func mediaId(from avatarUrl: String) -> String? {
        guard let url = URL(string: avatarUrl),
              url.path.contains("/api/v1/media/") else { return nil }
        let id = url.lastPathComponent
        return id.isEmpty ? nil : id
    }
}

/// 角色头像:优先显示已加载的鉴权媒体图,加载中 / 无图时退化为 BBAvatar 首字淡染兜底
/// (设计基调 §6:无图时的优雅兜底)。
struct CharacterAvatarView: View {
    let name: String
    let avatarUrl: String?
    var size: CGFloat = 44

    @Environment(AvatarImageStore.self) private var avatarImages

    var body: some View {
        if let image = avatarImages.image(forAvatarUrl: avatarUrl) {
            Image(uiImage: image)
                .resizable()
                .scaledToFill()
                .frame(width: size, height: size)
                .clipShape(Circle())
                .accessibilityLabel(name)
        } else {
            BBAvatar(name: name, size: size)
        }
    }
}

#Preview("浅色") {
    HStack(spacing: 16) {
        CharacterAvatarView(name: "小满", avatarUrl: nil)
        CharacterAvatarView(name: "Ada", avatarUrl: "http://127.0.0.1:8080/api/v1/media/not-cached", size: 56)
    }
    .padding()
    .background(Color.bbBackground)
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    HStack(spacing: 16) {
        CharacterAvatarView(name: "小满", avatarUrl: nil)
        CharacterAvatarView(name: "Ada", avatarUrl: "http://127.0.0.1:8080/api/v1/media/not-cached", size: 56)
    }
    .padding()
    .background(Color.bbBackground)
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
