import Foundation
import Networking
import DesignSystem

protocol MediaGalleryTransporting: Sendable {
    func listMedia(cursor: String?, limit: Int32?) async throws -> Components.Schemas.MediaPageResponse
    func deleteMedia(id: String) async throws
}

extension BlackBoxClient: MediaGalleryTransporting {}

/// 媒体存储大小格式化（纯函数）。
enum MediaStorageFormatter {
    static func byteCount(_ bytes: Int64) -> String {
        let clamped = max(0, bytes)
        let formatter = ByteCountFormatter()
        formatter.allowedUnits = [.useBytes, .useKB, .useMB, .useGB]
        formatter.countStyle = .file
        formatter.isAdaptive = true
        return formatter.string(fromByteCount: clamped)
    }

    static func dimensionsText(width: Int32?, height: Int32?) -> String? {
        guard let width, let height, width > 0, height > 0 else { return nil }
        return "\(width) × \(height)"
    }
}

/// 媒体与存储数据层：分页拉取用户媒体列表、汇总文件数与存储占用、删除并同步失效图片缓存。
@Observable
@MainActor
final class MediaGalleryStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private static let pageSize: Int32 = 24

    private let client: any MediaGalleryTransporting
    private let onSessionExpired: () -> Void
    private let onInvalidateImage: (String) -> Void

    private(set) var phase: Phase = .loading
    private(set) var isRefreshing = false
    private(set) var items: [Components.Schemas.MediaAssetResponse] = []
    private(set) var nextCursor: String?
    private(set) var hasMore = false
    private(set) var isLoadingMore = false
    private(set) var loadMoreFailed = false
    private(set) var deletingIds: Set<String> = []
    private(set) var serverTotalCount: Int64?
    private(set) var serverTotalBytes: Int64?
    private(set) var errorMessage: String?
    var toast: BBToastMessage?

    private var loadGeneration = 0
    private var mutationEpoch = 0
    private var deletedIds: Set<String> = []

    var totalCount: Int64 {
        serverTotalCount ?? Int64(items.count)
    }

    var totalBytes: Int64 {
        serverTotalBytes ?? items.reduce(0) { $0 + $1.fileSize }
    }

    static func isImageMimeType(_ mimeType: String) -> Bool {
        mimeType.lowercased().hasPrefix("image/")
    }

    init(
        client: any MediaGalleryTransporting,
        onInvalidateImage: @escaping (String) -> Void = { _ in },
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.onInvalidateImage = onInvalidateImage
        self.onSessionExpired = onSessionExpired
    }

    func refresh() async {
        await load(preserveLoadedOnError: true)
    }

    func load(preserveLoadedOnError: Bool = false) async {
        loadGeneration &+= 1
        let generation = loadGeneration
        let epoch = mutationEpoch
        let hadLoaded = (phase == .loaded)
        if hadLoaded {
            isRefreshing = true
        } else {
            phase = .loading
            isRefreshing = false
        }
        defer {
            if generation == loadGeneration {
                isRefreshing = false
            }
        }
        errorMessage = nil
        isLoadingMore = false
        loadMoreFailed = false
        do {
            let page = try await client.listMedia(cursor: nil, limit: Self.pageSize)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            if epoch == mutationEpoch {
                deletedIds.removeAll()
                items = page.items
                serverTotalCount = page.totalCount
                serverTotalBytes = page.totalBytes
            } else {
                // 请求在途期间发生了删除：过滤已删资产，且不用旧快照回写总数/字节数。
                items = page.items.filter { !deletedIds.contains($0.id) }
            }
            nextCursor = page.nextCursor
            hasMore = page.hasMore && page.nextCursor != nil
            phase = .loaded
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            if preserveLoadedOnError && hadLoaded {
                toast = BBToastMessage("没加载出来，请稍后再试", isError: true)
            } else {
                errorMessage = "没加载出来，请检查网络后重试"
                phase = .failed
            }
        }
    }

    func loadMore() async {
        guard !isLoadingMore, !isRefreshing, hasMore, let cursor = nextCursor else { return }
        let generation = loadGeneration
        let epoch = mutationEpoch
        isLoadingMore = true
        loadMoreFailed = false
        defer {
            if generation == loadGeneration {
                isLoadingMore = false
            }
        }
        do {
            let page = try await client.listMedia(cursor: cursor, limit: Self.pageSize)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            let existingIds = Set(items.map(\.id))
            let newItems = page.items.filter { !existingIds.contains($0.id) && !deletedIds.contains($0.id) }
            items.append(contentsOf: newItems)
            nextCursor = page.nextCursor
            hasMore = page.hasMore && page.nextCursor != nil
            if epoch == mutationEpoch {
                if let totalCount = page.totalCount { serverTotalCount = totalCount }
                if let totalBytes = page.totalBytes { serverTotalBytes = totalBytes }
            }
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            loadMoreFailed = true
        }
    }

    @discardableResult
    func delete(_ asset: Components.Schemas.MediaAssetResponse) async -> Bool {
        guard !deletingIds.contains(asset.id) else { return false }
        deletingIds.insert(asset.id)
        defer { deletingIds.remove(asset.id) }
        do {
            try await client.deleteMedia(id: asset.id)
            mutationEpoch &+= 1
            deletedIds.insert(asset.id)
            items.removeAll { $0.id == asset.id }
            if let currentCount = serverTotalCount {
                serverTotalCount = max(0, currentCount - 1)
            }
            if let currentBytes = serverTotalBytes {
                serverTotalBytes = max(0, currentBytes - asset.fileSize)
            }
            onInvalidateImage(asset.id)
            toast = BBToastMessage("已删除")
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
            return false
        }
    }
}
