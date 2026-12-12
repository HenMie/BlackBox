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
    /// 加载失败时间:冷却期内不重复触发,过期后允许再试。
    private var failures: [String: Date] = [:]
    private var failureMessages: [String: String] = [:]
    private var generation = 0
    /// 失败冷却(一次断联/抖动不再让格子永久转圈);测试可注入更短值。
    private let failureCooldown: TimeInterval
    /// 首次失败后的重试间隔。
    private let retryDelay: Duration

    init(client: BlackBoxClient, failureCooldown: TimeInterval = 15, retryDelay: Duration = .seconds(2)) {
        self.client = client
        self.failureCooldown = failureCooldown
        self.retryDelay = retryDelay
    }

    /// 同步返回已缓存图;未缓存则触发后台加载(完成后视图经 @Observable 自动刷新)。
    func image(forAvatarUrl avatarUrl: String?) -> UIImage? {
        guard let avatarUrl, let mediaId = Self.mediaId(from: avatarUrl) else { return nil }
        return image(forMediaId: mediaId)
    }

    /// 按媒体 id 直接取(消息图片 / 贴纸;服务端点需要 token,AsyncImage 不可用)。
    ///
    /// 纪律:本方法在视图 body 求值期间被调用,**只读不写**。
    /// 任何 @Observable 状态写入(inflight 插入、LRU touch、failures 记录)
    /// 都必须跳到 Task 里做——body 期间写状态会让 SwiftUI 无限重渲染,
    /// 主线程在 runtime 值拷贝里空转(真机卡死的根因)。
    func image(forMediaId mediaId: String) -> UIImage? {
        if let image = images[mediaId] {
            return image
        }
        if inflight.contains(mediaId) { return nil }
        // 失败冷却内不重复触发;过期后允许再试(视图重建时自动重试)。
        if let failedAt = failures[mediaId], Date().timeIntervalSince(failedAt) < failureCooldown {
            return nil
        }
        let requestGeneration = generation
        Task {
            guard self.generation == requestGeneration else { return }
            await self.requestLoad(mediaId: mediaId)
        }
        return nil
    }

    /// 加载入口(Task 内):写 inflight 并发请求;并发调用幂等。
    private func requestLoad(mediaId: String) async {
        guard !inflight.contains(mediaId) else { return }
        inflight.insert(mediaId)
        await load(mediaId: mediaId, generation: generation)
    }

    func reset() {
        generation += 1
        images.removeAll()
        recent.removeAll()
        inflight.removeAll()
        failures.removeAll()
        failureMessages.removeAll()
    }

    func isLoading(mediaId: String) -> Bool { inflight.contains(mediaId) }

    func failure(forMediaId id: String) -> String? { failureMessages[id] }

    func failure(forAvatarUrl url: String) -> String? {
        Self.mediaId(from: url).flatMap { failureMessages[$0] }
    }

    func retry(mediaId: String) {
        failures.removeValue(forKey: mediaId)
        failureMessages.removeValue(forKey: mediaId)
        let requestGeneration = generation
        Task {
            guard self.generation == requestGeneration else { return }
            await self.requestLoad(mediaId: mediaId)
        }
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

    private func load(mediaId: String, generation: Int) async {
        defer {
            if self.generation == generation { inflight.remove(mediaId) }
        }
        // 失败重试一次(间隔 2s);仍失败记冷却,等视图重建时按冷却期再试。
        for attempt in 0 ..< 2 {
            guard self.generation == generation else { return }
            do {
                let data = try await mediaDataWithTimeout(id: mediaId)
                guard let image = UIImage(data: data) else { throw APIError.decoding("媒体内容无法解码为图片") }
                guard self.generation == generation else { return }
                images[mediaId] = image
                touch(mediaId)
                evictIfNeeded()
                failures.removeValue(forKey: mediaId)
                failureMessages.removeValue(forKey: mediaId)
                return
            } catch is CancellationError {
                return
            } catch {
                guard self.generation == generation else { return }
                failureMessages[mediaId] = (error as? APIError)?.description ?? error.localizedDescription
            }
            if attempt == 0 { try? await Task.sleep(for: retryDelay) }
        }
        if self.generation == generation { failures[mediaId] = .now }
    }

    /// 带 20s 超时的媒体拉取:挂起的连接不再永久占用 inflight 位。
    private func mediaDataWithTimeout(id mediaId: String) async throws -> Data {
        try await withThrowingTaskGroup(of: Data.self) { group in
            group.addTask { [client] in
                try await client.mediaData(id: mediaId)
            }
            group.addTask {
                try await Task.sleep(for: .seconds(20))
                throw APIError.transport("图片加载超时")
            }
            defer { group.cancelAll() }
            guard let data = try await group.next() else { throw CancellationError() }
            return data
        }
    }

    static func mediaId(from avatarUrl: String) -> String? {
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
