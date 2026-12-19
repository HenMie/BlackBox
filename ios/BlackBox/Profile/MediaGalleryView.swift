import SwiftUI
import Networking
import DesignSystem

/// 媒体与存储页：展示全部已上传媒体的数量与空间占用、鉴权缩略图网格、预览弹层与确认删除。
struct MediaGalleryView: View {
    private struct PreviewItem: Identifiable {
        let asset: Components.Schemas.MediaAssetResponse
        var id: String { asset.id }
    }

    @Environment(AppState.self) private var appState
    @Environment(AvatarImageStore.self) private var avatarImages
    @State private var store: MediaGalleryStore
    @State private var previewItem: PreviewItem?
    @State private var contextDeleteTarget: Components.Schemas.MediaAssetResponse?

    private let columns = [
        GridItem(.adaptive(minimum: 108, maximum: 160), spacing: 10)
    ]

    init(store: MediaGalleryStore) {
        _store = State(initialValue: store)
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("媒体与存储")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .task {
                if store.phase == .loading && store.items.isEmpty {
                    await store.load()
                }
            }
            .sheet(item: $previewItem) { item in
                let asset = item.asset
                MediaPreviewSheet(
                    asset: asset,
                    timeZone: appState.timezoneSelection.timeZone,
                    isDeleting: store.deletingIds.contains(asset.id),
                    onDelete: {
                        await store.delete(asset)
                    }
                )
            }
            .alert(
                "删除这个文件？",
                isPresented: Binding(
                    get: { contextDeleteTarget != nil },
                    set: { if !$0 { contextDeleteTarget = nil } }
                ),
                presenting: contextDeleteTarget
            ) { asset in
                Button("删除", role: .destructive) {
                    Task {
                        _ = await store.delete(asset)
                    }
                }
                Button("取消", role: .cancel) {}
            } message: { asset in
                Text("删除「\(asset.filename)」后无法恢复，引用它的消息图片或头像可能会无法显示。")
            }
            .bbToast(Binding(
                get: { store.toast },
                set: { store.toast = $0 }
            ))
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            skeleton
        case .failed:
            ScrollView {
                BBEmptyState(
                    title: store.errorMessage ?? "没加载出来",
                    message: "请检查网络后再试一次",
                    actionTitle: "点这里重试"
                ) {
                    Task { await store.load() }
                }
                .padding(.top, 40)
                .bbReadableWidth(760)
            }
            .refreshable { await store.load() }
        case .loaded:
            loaded
        }
    }

    private var skeleton: some View {
        ScrollView {
            VStack(spacing: 16) {
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 82)
                LazyVGrid(columns: columns, spacing: 10) {
                    ForEach(0 ..< 9, id: \.self) { _ in
                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .fill(Color.bbSeparator)
                            .aspectRatio(1, contentMode: .fit)
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载媒体与存储")
    }

    private var loaded: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                summaryCard

                if store.items.isEmpty {
                    BBEmptyState(
                        title: "还没有上传的媒体",
                        message: "聊天图片、头像和贴纸会汇总在这里"
                    )
                    .padding(.top, 24)
                } else {
                    LazyVGrid(columns: columns, spacing: 10) {
                        ForEach(store.items, id: \.id) { asset in
                            mediaTile(asset)
                        }
                    }
                    loadMoreRow
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .refreshable { await store.refresh() }
    }

    private var summaryCard: some View {
        HStack(spacing: 16) {
            VStack(alignment: .leading, spacing: 4) {
                Text("已用空间")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Text(MediaStorageFormatter.byteCount(store.totalBytes))
                    .font(.bbLargeTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
            }
            Spacer(minLength: 12)
            VStack(alignment: .trailing, spacing: 4) {
                Text("文件数量")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Text("\(store.totalCount) 个")
                    .font(.bbListTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
        .accessibilityElement(children: .combine)
    }

    private func mediaTile(_ asset: Components.Schemas.MediaAssetResponse) -> some View {
        let isDeleting = store.deletingIds.contains(asset.id)
        return Button {
            if MediaGalleryStore.isImageMimeType(asset.mimeType),
               avatarImages.failure(forMediaId: asset.id) != nil
            {
                avatarImages.retry(mediaId: asset.id)
            } else {
                previewItem = PreviewItem(asset: asset)
            }
        } label: {
            ZStack(alignment: .bottomTrailing) {
                tileContent(asset)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .aspectRatio(1, contentMode: .fill)
                    .clipped()

                Text(MediaStorageFormatter.byteCount(asset.fileSize))
                    .font(.caption2)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(Color.bbCard.opacity(0.9), in: Capsule())
                    .overlay {
                        Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                    }
                    .padding(6)

                if isDeleting {
                    Color.bbCard.opacity(0.75)
                        .overlay { ProgressView().controlSize(.small) }
                }
            }
            .aspectRatio(1, contentMode: .fit)
            .frame(minWidth: 44, minHeight: 44)
            .background(Color.bbCard)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
        .buttonStyle(.plain)
        .disabled(isDeleting)
        .contextMenu {
            Button {
                previewItem = PreviewItem(asset: asset)
            } label: {
                Label("查看详情", systemImage: "eye")
            }
            Button(role: .destructive) {
                contextDeleteTarget = asset
            } label: {
                Label("删除", systemImage: "trash")
            }
        }
        .accessibilityLabel("\(asset.filename)，\(MediaStorageFormatter.byteCount(asset.fileSize))")
        .accessibilityHint("点按预览或管理这个文件")
    }

    @ViewBuilder
    private func tileContent(_ asset: Components.Schemas.MediaAssetResponse) -> some View {
        if MediaGalleryStore.isImageMimeType(asset.mimeType) {
            if let image = avatarImages.image(forMediaId: asset.id) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFill()
            } else if avatarImages.failure(forMediaId: asset.id) != nil {
                VStack(spacing: 4) {
                    Image(systemName: "arrow.clockwise")
                        .font(.body)
                        .foregroundStyle(Color.bbDanger)
                    Text("加载失败")
                        .font(.caption2)
                        .foregroundStyle(Color.bbSubtext)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color.bbCard)
            } else {
                Color.bbSeparator.opacity(0.35)
                    .overlay { ProgressView().controlSize(.small) }
            }
        } else {
            VStack(spacing: 6) {
                Image(systemName: "doc")
                    .font(.title3)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                Text(asset.filename)
                    .font(.caption2)
                    .foregroundStyle(Color.bbInk)
                    .lineLimit(2)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 6)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color.bbCard)
        }
    }

    @ViewBuilder
    private var loadMoreRow: some View {
        if store.loadMoreFailed {
            Button {
                Task { await store.loadMore() }
            } label: {
                Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        } else if store.isLoadingMore {
            ProgressView()
                .controlSize(.small)
                .frame(maxWidth: .infinity, minHeight: 44)
        } else if store.hasMore {
            Button {
                Task { await store.loadMore() }
            } label: {
                Text("加载更多")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(store.isRefreshing)
        }
    }
}

private struct MediaPreviewSheet: View {
    let asset: Components.Schemas.MediaAssetResponse
    let timeZone: TimeZone
    let isDeleting: Bool
    let onDelete: () async -> Bool

    @Environment(\.dismiss) private var dismiss
    @Environment(AvatarImageStore.self) private var avatarImages
    @State private var showDeleteConfirm = false
    @State private var deleteError: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 18) {
                    previewSurface
                        .frame(maxWidth: .infinity, minHeight: 220)
                        .background(Color.bbCard)
                        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                        .overlay {
                            RoundedRectangle(cornerRadius: 16, style: .continuous)
                                .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                        }

                    BBCardSection {
                        metadataRow("文件名", value: asset.filename)
                        BBRowDivider()
                        metadataRow("文件大小", value: MediaStorageFormatter.byteCount(asset.fileSize))
                        BBRowDivider()
                        metadataRow("类型", value: asset.mimeType)
                        if let dims = MediaStorageFormatter.dimensionsText(width: asset.width, height: asset.height) {
                            BBRowDivider()
                            metadataRow("尺寸", value: dims)
                        }
                        BBRowDivider()
                        metadataRow(
                            "上传时间",
                            value: ChatTimestampFormatter.string(
                                for: asset.createdAt,
                                format: .timeWithDate,
                                timeZone: timeZone
                            )
                        )
                    }

                    if let deleteError {
                        BBInlineError(deleteError)
                    }

                    Button(role: .destructive) {
                        deleteError = nil
                        showDeleteConfirm = true
                    } label: {
                        HStack(spacing: 8) {
                            if isDeleting {
                                ProgressView().controlSize(.small)
                            } else {
                                Image(systemName: "trash")
                                    .accessibilityHidden(true)
                            }
                            Text(isDeleting ? "正在删除…" : "删除文件")
                        }
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbDanger)
                        .frame(maxWidth: .infinity, minHeight: 48)
                        .background(Color.bbDanger.opacity(0.08), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                    .buttonStyle(.plain)
                    .disabled(isDeleting)
                }
                .padding(16)
                .bbReadableWidth(640)
            }
            .navigationTitle("媒体详情")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("关闭")
                }
            }
            .alert("删除这个文件？", isPresented: $showDeleteConfirm) {
                Button("删除", role: .destructive) {
                    Task {
                        let deleted = await onDelete()
                        if deleted {
                            dismiss()
                        } else {
                            deleteError = "没删掉，请稍后再试"
                        }
                    }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("删除「\(asset.filename)」后无法恢复，引用它的消息图片或头像可能会无法显示。")
            }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.page)
    }

    @ViewBuilder
    private var previewSurface: some View {
        if MediaGalleryStore.isImageMimeType(asset.mimeType) {
            if let image = avatarImages.image(forMediaId: asset.id) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFit()
                    .frame(maxHeight: 380)
                    .padding(12)
                    .accessibilityLabel(asset.filename)
            } else if avatarImages.failure(forMediaId: asset.id) != nil {
                VStack(spacing: 8) {
                    Image(systemName: "exclamationmark.triangle")
                        .font(.title2)
                        .foregroundStyle(Color.bbDanger)
                    Text("图片加载失败")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    Button("重试加载") {
                        avatarImages.retry(mediaId: asset.id)
                    }
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                }
                .padding(24)
            } else {
                ProgressView()
                    .padding(40)
            }
        } else {
            VStack(spacing: 10) {
                Image(systemName: "doc")
                    .font(.largeTitle)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                Text(asset.filename)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                    .multilineTextAlignment(.center)
            }
            .padding(24)
        }
    }

    private func metadataRow(_ title: String, value: String) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(title)
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            Spacer(minLength: 8)
            Text(value)
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)
                .multilineTextAlignment(.trailing)
                .textSelection(.enabled)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 12)
        .frame(minHeight: 44)
    }
}
