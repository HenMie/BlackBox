import SwiftUI
import PhotosUI
import Networking
import DesignSystem

/// 贴纸域(三期):面板数据层 + 原生搜索与自适应网格选择面板 + 管理页。
/// 并发拉取贴纸包详情、原生 `.searchable`、自适应列宽、Liquid Glass 推荐胶囊与 ≥44pt 触控位。

// MARK: - 数据层

@Observable
@MainActor
final class StickerPickerStore {
    struct StickerItem: Identifiable, Equatable {
        let id: String
        let mediaId: String
        var tags: String
    }

    struct PackItem: Identifiable, Equatable {
        let id: String
        var name: String
        var stickers: [StickerItem]
    }

    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    let onSessionExpired: () -> Void
    private let searchDebounce: Duration

    private(set) var packs: [PackItem] = []
    private(set) var phase: Phase = .loading
    var selectedPackId: String?

    private(set) var searchResults: [StickerItem]?
    private(set) var matchResult: StickerItem?
    private var searchTask: Task<Void, Never>?
    private var searchGeneration = 0
    private var loadGeneration = 0
    private(set) var errorMessage: String?

    init(
        client: BlackBoxClient,
        searchDebounce: Duration = .milliseconds(300),
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.searchDebounce = searchDebounce
        self.onSessionExpired = onSessionExpired
    }

    var selectedPack: PackItem? {
        if let selectedPackId {
            return packs.first { $0.id == selectedPackId }
        }
        return packs.first
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        do {
            let list = try await client.listStickerPacks()
            let client = self.client
            let items: [PackItem] = try await withThrowingTaskGroup(of: (Int, PackItem).self) { group in
                for (index, pack) in list.enumerated() {
                    group.addTask {
                        let detail = try await client.getStickerPack(id: pack.id)
                        return (index, PackItem(
                            id: detail.id,
                            name: detail.name,
                            stickers: detail.stickers.map { sticker in
                                StickerItem(id: sticker.id, mediaId: sticker.mediaAssetId, tags: sticker.tags)
                            }
                        ))
                    }
                }
                var collected: [(Int, PackItem)] = []
                collected.reserveCapacity(list.count)
                for try await pair in group {
                    collected.append(pair)
                }
                return collected.sorted { $0.0 < $1.0 }.map(\.1)
            }
            guard generation == loadGeneration else { return }
            packs = items
            errorMessage = nil
            if selectedPackId == nil || !items.contains(where: { $0.id == selectedPackId }) {
                selectedPackId = items.first?.id
            }
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            errorMessage = "贴纸加载失败，请重试"
            phase = packs.isEmpty ? .failed : .loaded
        }
    }

    // MARK: - 面板搜索

    func updateSearch(_ text: String) {
        searchGeneration += 1
        let generation = searchGeneration
        searchTask?.cancel()
        errorMessage = nil
        let keyword = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !keyword.isEmpty else {
            searchResults = nil
            matchResult = nil
            return
        }
        searchTask = Task { [client, searchDebounce, onSessionExpired] in
            do {
                try await Task.sleep(for: searchDebounce)
            } catch {
                return
            }
            guard !Task.isCancelled else { return }
            do {
                let found = try await client.searchStickers(q: keyword).map { sticker in
                    StickerItem(id: sticker.id, mediaId: sticker.mediaAssetId, tags: sticker.tags)
                }
                var matched: StickerItem?
                if found.isEmpty, let best = try await client.matchSticker(keyword: keyword) {
                    matched = StickerItem(id: best.stickerId, mediaId: best.mediaAssetId, tags: best.tags)
                }
                guard !Task.isCancelled, searchGeneration == generation else { return }
                searchResults = found
                matchResult = matched
            } catch APIError.unauthenticated {
                guard !Task.isCancelled, searchGeneration == generation else { return }
                onSessionExpired()
            } catch {
                guard !Task.isCancelled, searchGeneration == generation else { return }
                searchResults = nil
                matchResult = nil
                errorMessage = "贴纸搜索失败，请重新搜索"
            }
        }
    }

    // MARK: - 管理操作

    func createPack(name: String) async throws {
        let created = try await client.createStickerPack(name: name)
        packs.append(PackItem(id: created.id, name: created.name, stickers: []))
        selectedPackId = created.id
    }

    func renamePack(id: String, name: String) async throws {
        _ = try await client.updateStickerPack(id: id, name: name)
        if let index = packs.firstIndex(where: { $0.id == id }) {
            packs[index].name = name
        }
    }

    func deletePack(id: String) async throws {
        try await client.deleteStickerPack(id: id)
        packs.removeAll { $0.id == id }
        if selectedPackId == id { selectedPackId = packs.first?.id }
    }

    func addSticker(packId: String, data: Data, filename: String, mimeType: String) async throws {
        let uploadData: Data
        let uploadFilename: String
        if let prepared = ChatImageCompressor.prepare(data, filename: filename) {
            uploadData = prepared.data
            uploadFilename = prepared.filename
        } else {
            uploadData = data
            uploadFilename = filename.contains(".") ? filename : "\(filename).jpg"
        }
        let asset = try await client.uploadFile(data: uploadData, filename: uploadFilename)
        let tags: String
        if let auto = try? await client.autoTagSticker(mediaAssetId: asset.id) {
            tags = auto.joined(separator: " ")
        } else {
            tags = "未标记"
        }
        let sticker = try await client.addSticker(packId: packId, mediaAssetId: asset.id, tags: tags)
        if let index = packs.firstIndex(where: { $0.id == packId }) {
            packs[index].stickers.append(StickerItem(id: sticker.id, mediaId: sticker.mediaAssetId, tags: sticker.tags))
        }
    }

    func updateTags(stickerId: String, tags: String) async throws {
        let updated = try await client.updateStickerTags(id: stickerId, tags: tags)
        for packIndex in packs.indices {
            if let stickerIndex = packs[packIndex].stickers.firstIndex(where: { $0.id == stickerId }) {
                packs[packIndex].stickers[stickerIndex].tags = updated.tags
            }
        }
    }

    /// 调用视觉模型重新识别并保存贴纸标签。
    @discardableResult
    func reAutoTag(stickerId: String, mediaAssetId: String) async throws -> String {
        let generated = try await client.autoTagSticker(mediaAssetId: mediaAssetId)
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
        let tags = generated.isEmpty ? "未标记" : generated.joined(separator: " ")
        try await updateTags(stickerId: stickerId, tags: tags)
        return tags
    }

    func deleteSticker(stickerId: String) async throws {
        try await client.deleteSticker(id: stickerId)
        for index in packs.indices {
            packs[index].stickers.removeAll { $0.id == stickerId }
        }
    }
}

// MARK: - 选择面板(原生 NavigationStack + .searchable + 自适应网格)

struct StickerPickerView: View {
    let onPick: (String) -> Void

    @Environment(AppState.self) private var appState
    @Environment(AvatarImageStore.self) private var mediaImages
    @Environment(\.dismiss) private var dismiss

    @State private var store: StickerPickerStore?
    @State private var searchText = ""
    @State private var showManageStickers = false

    private let gridColumns = [GridItem(.adaptive(minimum: 76, maximum: 108), spacing: 10)]

    var body: some View {
        NavigationStack {
            searchablePickerContent
                .navigationTitle("贴纸")
                .navigationBarTitleDisplayMode(.inline)
                .onChange(of: searchText) { _, text in
                    store?.updateSearch(text)
                }
                .onChange(of: store?.packs.isEmpty) { _, isEmpty in
                    if isEmpty == true, !searchText.isEmpty {
                        searchText = ""
                    }
                }
                .navigationDestination(isPresented: $showManageStickers) {
                    if let store {
                        StickerManageView(store: store)
                    }
                }
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                            .accessibilityLabel("关闭")
                    }
                    if store != nil {
                        ToolbarItem(placement: .topBarTrailing) {
                            Button {
                                showManageStickers = true
                            } label: {
                                Label("管理贴纸", systemImage: "slider.horizontal.3")
                            }
                            .accessibilityLabel("管理贴纸")
                        }
                    }
                }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .task {
            if store == nil {
                store = StickerPickerStore(
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }
                )
            }
            await store?.load()
        }
    }

    @ViewBuilder
    private var searchablePickerContent: some View {
        if let store, !store.packs.isEmpty {
            pickerContent
                .searchable(
                    text: $searchText,
                    placement: .navigationBarDrawer(displayMode: .always),
                    prompt: "搜索贴纸标签"
                )
        } else {
            pickerContent
        }
    }

    @ViewBuilder
    private var pickerContent: some View {
        VStack(spacing: 0) {
            if let store, !store.packs.isEmpty, store.searchResults == nil {
                packRibbon(store)
            }
            if let error = store?.errorMessage {
                BBInlineError(error)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
            }
            switch store?.phase ?? .loading {
            case .loading:
                ProgressView("正在加载贴纸…")
                    .controlSize(.regular)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .failed:
                BBEmptyState(
                    symbol: "face.smiling",
                    title: "贴纸没加载出来",
                    message: "稍后再试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
            case .loaded:
                if let store, store.searchResults != nil {
                    searchResultsView(store)
                } else {
                    grid
                }
            }
        }
    }

    private func packRibbon(_ store: StickerPickerStore) -> some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(store.packs) { pack in
                    let isSelected = store.selectedPack?.id == pack.id
                    Button {
                        store.selectedPackId = pack.id
                    } label: {
                        Text(pack.name)
                            .font(.bbCaption.weight(isSelected ? .medium : .regular))
                            .foregroundStyle(isSelected ? Color.bbOnAccent : Color.bbInk)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 7)
                            .background(
                                isSelected ? Color.bbAccent : Color.bbCard,
                                in: Capsule()
                            )
                            .overlay {
                                if !isSelected {
                                    Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                                }
                            }
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }
            .padding(.horizontal, 12)
        }
        .padding(.vertical, 4)
    }

    @ViewBuilder
    private func searchResultsView(_ store: StickerPickerStore) -> some View {
        let results = store.searchResults ?? []
        if !results.isEmpty {
            ScrollView {
                LazyVGrid(columns: gridColumns, spacing: 10) {
                    ForEach(results) { sticker in
                        stickerButton(sticker)
                    }
                }
                .padding(12)
            }
        } else if let matched = store.matchResult {
            let isFailed = mediaImages.failure(forMediaId: matched.mediaId) != nil
            VStack(spacing: 12) {
                Text("最接近的贴纸")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Button {
                    if isFailed {
                        mediaImages.retry(mediaId: matched.mediaId)
                    } else {
                        onPick(matched.mediaId)
                        dismiss()
                    }
                } label: {
                    StickerGridCell(mediaId: matched.mediaId, height: 112)
                        .frame(width: 112)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(
                    isFailed
                        ? "贴纸加载失败，点按重试"
                        : (matched.tags.isEmpty ? "发送推荐贴纸" : "发送贴纸，\(matched.tags)")
                )
                Spacer()
            }
            .padding(.top, 24)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            BBEmptyState(
                symbol: "magnifyingglass",
                title: "没有匹配的贴纸",
                message: "换个关键词试试，或去管理贴纸里补充标签"
            )
        }
    }

    @ViewBuilder
    private var grid: some View {
        if let pack = store?.selectedPack {
            if pack.stickers.isEmpty {
                BBEmptyState(
                    symbol: "face.smiling",
                    title: "这个贴纸包还是空的",
                    message: "可以从相册添加几张贴纸",
                    actionTitle: "管理贴纸"
                ) {
                    showManageStickers = true
                }
            } else {
                ScrollView {
                    LazyVGrid(columns: gridColumns, spacing: 10) {
                        ForEach(pack.stickers) { sticker in
                            stickerButton(sticker)
                        }
                    }
                    .padding(12)
                }
            }
        } else {
            BBEmptyState(
                symbol: "face.smiling",
                title: "还没有贴纸包",
                message: "新建贴纸包后，聊天时可以随时发贴纸",
                actionTitle: "管理贴纸"
            ) {
                showManageStickers = true
            }
        }
    }

    private func stickerButton(_ sticker: StickerPickerStore.StickerItem) -> some View {
        let isFailed = mediaImages.failure(forMediaId: sticker.mediaId) != nil
        return Button {
            if isFailed {
                mediaImages.retry(mediaId: sticker.mediaId)
            } else {
                onPick(sticker.mediaId)
                dismiss()
            }
        } label: {
            StickerGridCell(mediaId: sticker.mediaId)
                .frame(maxWidth: .infinity)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(
            isFailed
                ? "贴纸加载失败，点按重试"
                : (sticker.tags.isEmpty ? "发送贴纸" : "发送贴纸，\(sticker.tags)")
        )
    }
}

struct StickerGridCell: View {
    let mediaId: String
    var height: CGFloat = 78

    @Environment(AvatarImageStore.self) private var mediaImages

    var body: some View {
        Group {
            if let image = mediaImages.image(forMediaId: mediaId) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFit()
            } else if mediaImages.failure(forMediaId: mediaId) != nil {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(Color.bbSeparator.opacity(0.35))
                    .overlay {
                        Image(systemName: "arrow.clockwise")
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .accessibilityLabel("贴纸图片加载失败，点按重试")
            } else {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(Color.bbSeparator.opacity(0.4))
                    .overlay { ProgressView().controlSize(.small) }
            }
        }
        .frame(height: height)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

/// 智能推荐条(输入栏上方):Liquid Glass 悬浮胶囊 + ≥44pt 关闭钮。
struct StickerSuggestionStrip: View {
    let sticker: StickerPickerStore.StickerItem
    var onPick: () -> Void
    var onDismiss: () -> Void

    var body: some View {
        HStack(spacing: 8) {
            Button(action: onPick) {
                HStack(spacing: 10) {
                    StickerGridCell(mediaId: sticker.mediaId, height: 38)
                        .frame(width: 38)
                    Text("发这张贴纸？")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbInk)
                }
                .padding(.leading, 8)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("发送推荐的贴纸")

            Spacer(minLength: 4)

            Button(action: onDismiss) {
                Image(systemName: "xmark")
                    .font(.caption.weight(.medium))
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("关闭贴纸推荐")
        }
        .padding(.horizontal, 4)
        .bbFloatingGlassCapsule(interactive: true)
    }
}

// MARK: - 管理页(推入贴纸面板 NavigationStack，使用系统返回键)

struct StickerManageView: View {
    let store: StickerPickerStore

    @State private var showNewPack = false
    @State private var renamingPack: StickerPickerStore.PackItem?
    @State private var deletingPack: StickerPickerStore.PackItem?
    @State private var editingSticker: StickerPickerStore.StickerItem?
    @State private var reTaggingStickerId: String?
    @State private var pendingPackId: String?
    @State private var isUploading = false
    @State private var toast: BBToastMessage?

    var body: some View {
        Group {
            if store.packs.isEmpty {
                BBEmptyState(
                    symbol: "face.smiling",
                    title: "还没有贴纸包",
                    message: "新建贴纸包后，可以从相册添加贴纸",
                    actionTitle: "新建贴纸包"
                ) {
                    showNewPack = true
                }
            } else {
                List {
                    ForEach(store.packs) { pack in
                        packSection(pack)
                    }
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
            }
        }
        .navigationTitle("管理贴纸")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button {
                    showNewPack = true
                } label: {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("新建贴纸包")
            }
        }
        .sheet(isPresented: $showNewPack) {
            TextInputSheet(
                title: "新建贴纸包",
                placeholder: "包名"
            ) { name in
                await createPack(name: name)
            }
        }
        .sheet(item: $renamingPack) { pack in
            TextInputSheet(
                title: "贴纸包改名",
                placeholder: "包名",
                initial: pack.name
            ) { name in
                await renamePack(id: pack.id, name: name)
            }
        }
        .sheet(item: $editingSticker) { sticker in
            TextInputSheet(
                title: "改标签",
                placeholder: "标签（空格分隔）",
                initial: sticker.tags
            ) { tags in
                await updateTags(stickerId: sticker.id, tags: tags)
            }
        }
        .alert(
            "删除贴纸包？",
            isPresented: Binding(
                get: { deletingPack != nil },
                set: { if !$0 { deletingPack = nil } }
            ),
            presenting: deletingPack
        ) { pack in
            Button("删除", role: .destructive) {
                Task { await deletePack(id: pack.id) }
            }
            Button("取消", role: .cancel) {}
        } message: { pack in
            Text("删除后，「\(pack.name)」里的 \(pack.stickers.count) 张贴纸会一并删除。")
        }
        .bbToast($toast)
    }

    private func packSection(_ pack: StickerPickerStore.PackItem) -> some View {
        Section {
            ForEach(pack.stickers) { sticker in
                Button {
                    editingSticker = sticker
                } label: {
                    HStack(spacing: 10) {
                        StickerGridCell(mediaId: sticker.mediaId, height: 56)
                            .frame(width: 56)
                        Text(sticker.tags.isEmpty ? "添加标签" : sticker.tags)
                            .font(.bbCaption)
                            .foregroundStyle(sticker.tags.isEmpty ? Color.bbSubtext : Color.bbInk)
                            .lineLimit(2)
                        Spacer()
                        if reTaggingStickerId == sticker.id {
                            ProgressView()
                                .controlSize(.small)
                                .accessibilityLabel("正在 AI 打标")
                        } else {
                            Image(systemName: "chevron.right")
                                .font(.caption2.weight(.medium))
                                .foregroundStyle(Color.bbSubtext)
                                .accessibilityHidden(true)
                        }
                    }
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(reTaggingStickerId == sticker.id)
                .accessibilityHint("点按修改标签")
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
                .swipeActions(edge: .trailing) {
                    Button(role: .destructive) {
                        Task { await deleteSticker(stickerId: sticker.id) }
                    } label: {
                        Label("删除", systemImage: "trash")
                    }
                    .tint(Color.bbDanger)
                    Button {
                        Task { await reAutoTag(sticker) }
                    } label: {
                        Label("AI 打标", systemImage: "sparkles")
                    }
                    .tint(Color.bbAccent)
                }
                .contextMenu {
                    Button {
                        editingSticker = sticker
                    } label: {
                        Label("编辑标签", systemImage: "tag")
                    }
                    Button {
                        Task { await reAutoTag(sticker) }
                    } label: {
                        Label("AI 重新打标", systemImage: "sparkles")
                    }
                    Button(role: .destructive) {
                        Task { await deleteSticker(stickerId: sticker.id) }
                    } label: {
                        Label("删除", systemImage: "trash")
                    }
                }
            }
            AddStickerRow(
                isUploading: isUploading,
                isPending: isUploading && pendingPackId == pack.id
            ) { item in
                pendingPackId = pack.id
                Task { await addPicked(item, packId: pack.id) }
            }
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        } header: {
            HStack {
                Text(pack.name)
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbSubtext)
                Spacer()
                Menu {
                    Button {
                        renamingPack = pack
                    } label: {
                        Label("重命名贴纸包", systemImage: "pencil")
                    }
                    Button(role: .destructive) {
                        deletingPack = pack
                    } label: {
                        Label("删除贴纸包", systemImage: "trash")
                    }
                } label: {
                    Image(systemName: "ellipsis.circle")
                        .font(.body)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .accessibilityLabel("管理「\(pack.name)」")
            }
            .textCase(nil)
        }
    }

    // MARK: - 操作

    private func createPack(name: String) async -> String? {
        do {
            try await store.createPack(name: name)
            return nil
        } catch APIError.unauthenticated {
            store.onSessionExpired()
            return nil
        } catch {
            return "没建上，稍后再试"
        }
    }

    private func renamePack(id: String, name: String) async -> String? {
        do {
            try await store.renamePack(id: id, name: name)
            return nil
        } catch APIError.unauthenticated {
            store.onSessionExpired()
            return nil
        } catch {
            return "没改成，稍后再试"
        }
    }

    private func addPicked(_ item: PhotosPickerItem, packId: String) async {
        guard let data = try? await item.loadTransferable(type: Data.self) else {
            toast = BBToastMessage("图片没读出来", isError: true)
            return
        }
        isUploading = true
        defer { isUploading = false }
        do {
            try await store.addSticker(packId: packId, data: data, filename: "sticker", mimeType: "image/jpeg")
        } catch APIError.unauthenticated {
            store.onSessionExpired()
        } catch {
            toast = BBToastMessage("没加上，稍后再试", isError: true)
        }
    }

    private func updateTags(stickerId: String, tags: String) async -> String? {
        do {
            try await store.updateTags(stickerId: stickerId, tags: tags)
            return nil
        } catch APIError.unauthenticated {
            store.onSessionExpired()
            return nil
        } catch {
            return "没改成，稍后再试"
        }
    }

    private func reAutoTag(_ sticker: StickerPickerStore.StickerItem) async {
        guard reTaggingStickerId == nil else { return }
        reTaggingStickerId = sticker.id
        defer { reTaggingStickerId = nil }
        do {
            _ = try await store.reAutoTag(stickerId: sticker.id, mediaAssetId: sticker.mediaId)
            toast = BBToastMessage("标签已更新")
        } catch APIError.unauthenticated {
            store.onSessionExpired()
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
        } catch {
            toast = BBToastMessage("AI 打标未成功，请稍后再试", isError: true)
        }
    }

    private func deleteSticker(stickerId: String) async {
        do {
            try await store.deleteSticker(stickerId: stickerId)
        } catch APIError.unauthenticated {
            store.onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    private func deletePack(id: String) async {
        do {
            try await store.deletePack(id: id)
        } catch APIError.unauthenticated {
            store.onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }
}

private struct AddStickerRow: View {
    let isUploading: Bool
    let isPending: Bool
    let onPicked: (PhotosPickerItem) -> Void

    @State private var pickedItem: PhotosPickerItem?

    var body: some View {
        PhotosPicker(selection: $pickedItem, matching: .images) {
            HStack(spacing: 8) {
                Image(systemName: "plus.circle")
                Text(isPending ? "正在添加…" : "从相册添加贴纸")
            }
            .font(.bbCaption)
            .foregroundStyle(Color.bbAccent)
            .frame(minHeight: 44)
        }
        .disabled(isUploading)
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            pickedItem = nil
            onPicked(item)
        }
    }
}

private struct TextInputSheet: View {
    let title: String
    let placeholder: String
    let onSave: @MainActor (String) async -> String?

    @Environment(\.dismiss) private var dismiss
    @State private var text: String
    @State private var isSaving = false
    @State private var errorMessage: String?
    @FocusState private var isFieldFocused: Bool

    init(
        title: String,
        placeholder: String,
        initial: String = "",
        onSave: @escaping @MainActor (String) async -> String?
    ) {
        self.title = title
        self.placeholder = placeholder
        self.onSave = onSave
        _text = State(initialValue: initial)
    }

    private var canSave: Bool {
        !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && !isSaving
    }

    var body: some View {
        NavigationStack {
            Form {
                if let errorMessage {
                    Section {
                        BBInlineError(errorMessage)
                            .listRowInsets(EdgeInsets())
                            .listRowBackground(Color.clear)
                    }
                }
                Section {
                    TextField(placeholder, text: $text)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.done)
                        .onSubmit { saveIfValid() }
                        .focused($isFieldFocused)
                        .disabled(isSaving)
                        .accessibilityLabel(title)
                        .listRowBackground(Color.bbCard)
                }
            }
            .scrollContentBackground(.hidden)
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .disabled(isSaving)
                        .accessibilityLabel("取消")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        saveIfValid()
                    } label: {
                        if isSaving {
                            ProgressView()
                                .controlSize(.small)
                        } else {
                            Text("保存").fontWeight(.semibold)
                        }
                    }
                    .disabled(!canSave)
                }
            }
            .onAppear { isFieldFocused = true }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.height(240), .medium])
        .presentationSizing(.form)
        .interactiveDismissDisabled(isSaving)
    }

    private func saveIfValid() {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, !isSaving else { return }
        isSaving = true
        errorMessage = nil
        Task {
            let error = await onSave(trimmed)
            isSaving = false
            if let error {
                errorMessage = error
            } else {
                isFieldFocused = false
                dismiss()
            }
        }
    }
}

/// 从「我的」独立进入的贴纸管理页：自带数据加载与暖纸背景，无需进入聊天即可管理贴纸包与标签。
struct StickerStandaloneManageView: View {
    @Environment(AppState.self) private var appState
    @State private var store: StickerPickerStore?

    var body: some View {
        Group {
            if let store {
                switch store.phase {
                case .loading:
                    ProgressView("正在加载贴纸…")
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                case .failed:
                    BBEmptyState(
                        symbol: "face.smiling",
                        title: "贴纸没加载出来",
                        message: "稍后再试",
                        actionTitle: "重试"
                    ) {
                        Task { await store.load() }
                    }
                case .loaded:
                    StickerManageView(store: store)
                }
            } else {
                ProgressView("正在加载贴纸…")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .bbPaperBackdrop()
        .navigationTitle("表情贴纸")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .task {
            if store == nil {
                store = StickerPickerStore(
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }
                )
            }
            await store?.load()
        }
    }
}
