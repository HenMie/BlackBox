import SwiftUI
import PhotosUI
import Networking
import DesignSystem

/// 贴纸域(三期):面板数据层 + 选择面板 + 管理页。
/// 贴纸库 = 包 → 贴纸(引用已上传的媒体资产);加贴纸时可选 AI 自动打标
/// (vision 模型,不可用时手填)。面板点选即发送(data-sticker part),
/// 不动输入栏草稿。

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
    /// 搜索防抖间隔(测试可注入 0)。
    private let searchDebounce: Duration

    private(set) var packs: [PackItem] = []
    private(set) var phase: Phase = .loading
    var selectedPackId: String?

    /// 面板搜索(三期 search/match 端点):非 nil 表示处于搜索态,
    /// 空数组 + matchResult 共同决定"无结果 / 最佳匹配推荐"的展示。
    private(set) var searchResults: [StickerItem]?
    private(set) var matchResult: StickerItem?
    private var searchTask: Task<Void, Never>?
    private var searchGeneration = 0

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
        do {
            let list = try await client.listStickerPacks()
            // 个人产品包数少,一次全拉详情(含包内贴纸)。
            var items: [PackItem] = []
            for pack in list {
                if let detail = try? await client.getStickerPack(id: pack.id) {
                    items.append(PackItem(
                        id: detail.id,
                        name: detail.name,
                        stickers: detail.stickers.map { sticker in
                            StickerItem(id: sticker.id, mediaId: sticker.mediaAssetId, tags: sticker.tags)
                        }
                    ))
                }
            }
            packs = items
            if selectedPackId == nil || !items.contains(where: { $0.id == selectedPackId }) {
                selectedPackId = items.first?.id
            }
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = packs.isEmpty ? .failed : .loaded
        }
    }

    // MARK: - 面板搜索(search 端点;无结果时 match 端点兜底推荐)

    /// 更新搜索词:空词退出搜索态;非空词防抖后跨包搜索,
    /// search 无结果时再用 match 找一张最佳匹配。代际递增丢弃迟到响应。
    func updateSearch(_ text: String) {
        searchGeneration += 1
        let generation = searchGeneration
        searchTask?.cancel()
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
                onSessionExpired()
            } catch {
                guard !Task.isCancelled, searchGeneration == generation else { return }
                searchResults = []
                matchResult = nil
            }
        }
    }

    // MARK: - 管理操作(成功后就地更新,失败 toast 由调用方出)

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

    /// 加贴纸:压缩上传 → AI 自动打标(失败降级为占位标签,可手改)→ 入库。
    func addSticker(packId: String, data: Data, filename: String, mimeType: String) async throws {
        let uploadData: Data
        let uploadFilename: String
        if let prepared = ChatImageCompressor.prepare(data, filename: filename) {
            uploadData = prepared.data
            uploadFilename = prepared.filename
        } else {
            uploadData = data
            uploadFilename = filename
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

    func deleteSticker(stickerId: String) async throws {
        try await client.deleteSticker(id: stickerId)
        for index in packs.indices {
            packs[index].stickers.removeAll { $0.id == stickerId }
        }
    }
}

// MARK: - 选择面板(输入栏弹层)

/// 贴纸面板:包 tab + 4 列网格,点选即发;「管理」进管理页(同一 sheet 内切换)。
struct StickerPickerView: View {
    let onPick: (String) -> Void

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var store: StickerPickerStore?
    @State private var showManage = false
    @State private var searchText = ""

    var body: some View {
        Group {
            if showManage, let store {
                StickerManageView(store: store, onDone: { showManage = false })
            } else {
                pickerContent
            }
        }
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
    private var pickerContent: some View {
        VStack(spacing: 0) {
            header
            if store?.phase == .loaded {
                searchField
            }
            switch store?.phase ?? .loading {
            case .loading:
                ProgressView()
                    .controlSize(.regular)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .failed:
                BBEmptyState(
                    symbol: "sticker",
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
        .background(Color.bbBackground)
    }

    private var searchField: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass")
                .font(.caption)
                .foregroundStyle(Color.bbSubtext)
            TextField("搜索贴纸标签", text: $searchText)
                .font(.bbCaption)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .onChange(of: searchText) { _, text in
                    store?.updateSearch(text)
                }
            if !searchText.isEmpty {
                Button {
                    searchText = ""
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.caption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("清空搜索")
            }
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 7)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        .padding(.horizontal, 12)
        .padding(.bottom, 8)
    }

    /// 搜索态:跨包结果网格;无结果但有 match 时给"最接近的一张";
    /// 两者都空则明确空态(不清空搜索词,用户可继续改)。
    @ViewBuilder
    private func searchResultsView(_ store: StickerPickerStore) -> some View {
        let results = store.searchResults ?? []
        if !results.isEmpty {
            ScrollView {
                LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 4), spacing: 8) {
                    ForEach(results) { sticker in
                        StickerGridCell(mediaId: sticker.mediaId)
                            .onTapGesture {
                                onPick(sticker.mediaId)
                                dismiss()
                            }
                            .accessibilityLabel("发送贴纸")
                    }
                }
                .padding(12)
            }
        } else if let matched = store.matchResult {
            VStack(spacing: 10) {
                Text("标签没有完全匹配,这张最接近")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                StickerGridCell(mediaId: matched.mediaId)
                    .frame(width: 120)
                    .onTapGesture {
                        onPick(matched.mediaId)
                        dismiss()
                    }
                    .accessibilityLabel("发送推荐贴纸")
                Spacer()
            }
            .padding(.top, 24)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            BBEmptyState(
                symbol: "magnifyingglass",
                title: "没有匹配的贴纸",
                message: "换个关键词,或去管理里给贴纸补上标签"
            )
        }
    }

    private var header: some View {
        HStack(spacing: 8) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(store?.packs ?? []) { pack in
                        Button {
                            store?.selectedPackId = pack.id
                        } label: {
                            Text(pack.name)
                                .font(.bbCaption)
                                .foregroundStyle(store?.selectedPack?.id == pack.id ? Color.bbOnAccent : Color.bbInk)
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                                .background(
                                    store?.selectedPack?.id == pack.id ? Color.bbAccent : Color.bbCard,
                                    in: Capsule()
                                )
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(.horizontal, 12)
            }
            Spacer(minLength: 0)
            Button {
                showManage = true
            } label: {
                Image(systemName: "slider.horizontal.3")
                    .font(.subheadline)
                    .foregroundStyle(Color.bbSubtext)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("管理贴纸")
            .padding(.trailing, 12)
        }
        .padding(.vertical, 10)
    }

    @ViewBuilder
    private var grid: some View {
        if let pack = store?.selectedPack {
            if pack.stickers.isEmpty {
                BBEmptyState(
                    symbol: "sticker",
                    title: "这个包还没有贴纸",
                    message: "去管理里加几张吧",
                    actionTitle: "去添加"
                ) { showManage = true }
            } else {
                ScrollView {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 4), spacing: 8) {
                        ForEach(pack.stickers) { sticker in
                            StickerGridCell(mediaId: sticker.mediaId)
                                .onTapGesture {
                                    onPick(sticker.mediaId)
                                    dismiss()
                                }
                                .accessibilityLabel("发送贴纸")
                        }
                    }
                    .padding(12)
                }
            }
        } else {
            BBEmptyState(
                symbol: "sticker",
                title: "还没有贴纸包",
                message: "去管理里建一个,从相册添加贴纸",
                actionTitle: "去添加"
            ) { showManage = true }
        }
    }
}

/// 贴纸网格单元:鉴权取图,取图中给淡底占位。
struct StickerGridCell: View {
    let mediaId: String

    @Environment(AvatarImageStore.self) private var mediaImages

    var body: some View {
        Group {
            if let image = mediaImages.image(forMediaId: mediaId) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFit()
            } else {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(Color.bbSeparator.opacity(0.4))
                    .overlay { ProgressView().controlSize(.small) }
            }
        }
        .frame(height: 78)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

// MARK: - 管理页

/// 贴纸管理:建包 / 改名 / 删包;包内加贴纸(相册选图,AI 打标)、改标签、删贴纸。
struct StickerManageView: View {
    let store: StickerPickerStore
    let onDone: () -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var newPackName = ""
    @State private var showNewPack = false
    @State private var editingSticker: StickerPickerStore.StickerItem?
    @State private var editedTags = ""
    @State private var pendingPackId: String?
    @State private var pickedItem: PhotosPickerItem?
    @State private var isUploading = false
    @State private var toast: BBToastMessage?

    var body: some View {
        NavigationStack {
            List {
                ForEach(store.packs) { pack in
                    packSection(pack)
                }
            }
            .navigationTitle("管理贴纸")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("完成") {
                        onDone()
                    }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        newPackName = ""
                        showNewPack = true
                    } label: {
                        Image(systemName: "plus")
                    }
                    .accessibilityLabel("新建贴纸包")
                }
            }
            .alert("新建贴纸包", isPresented: $showNewPack) {
                TextField("包名", text: $newPackName)
                Button("创建") {
                    let name = newPackName.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !name.isEmpty else { return }
                    Task { await createPack(name: name) }
                }
                Button("取消", role: .cancel) {}
            }
            .alert(
                "改标签",
                isPresented: Binding(
                    get: { editingSticker != nil },
                    set: { if !$0 { editingSticker = nil } }
                ),
                presenting: editingSticker
            ) { sticker in
                TextField("标签(空格分隔)", text: $editedTags)
                Button("保存") {
                    let tags = editedTags.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !tags.isEmpty else { return }
                    Task { await updateTags(stickerId: sticker.id, tags: tags) }
                }
                Button("取消", role: .cancel) {}
            } message: { _ in
                Text("标签用于搜索;AI 自动打标不准时可以改")
            }
            .bbToast($toast)
        }
    }

    private func packSection(_ pack: StickerPickerStore.PackItem) -> some View {
        let pickerLabel = isUploading && pendingPackId == pack.id ? "正在添加…" : "从相册添加贴纸"
        return Section {
            ForEach(pack.stickers) { sticker in
                Button {
                    editedTags = sticker.tags
                    editingSticker = sticker
                } label: {
                    HStack(spacing: 10) {
                        StickerGridCell(mediaId: sticker.mediaId)
                            .frame(width: 56, height: 56)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(sticker.tags.isEmpty ? "无标签" : sticker.tags)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbInk)
                                .lineLimit(1)
                            Text("点按改标签")
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
                .buttonStyle(.plain)
                .swipeActions {
                    Button(role: .destructive) {
                        Task { await deleteSticker(stickerId: sticker.id) }
                    } label: {
                        Label("删除", systemImage: "trash")
                    }
                }
            }
            PhotosPicker(selection: $pickedItem, matching: .images) {
                HStack(spacing: 8) {
                    Image(systemName: "plus.circle")
                    Text(pickerLabel)
                }
                .font(.bbCaption)
                .foregroundStyle(Color.bbAccent)
            }
            .disabled(isUploading)
        } header: {
            HStack {
                Text(pack.name)
                Spacer()
                Button {
                    Task { await deletePack(id: pack.id) }
                } label: {
                    Text("删包")
                        .font(.caption2)
                        .foregroundStyle(Color.bbDanger)
                }
                .buttonStyle(.plain)
            }
        }
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            pickedItem = nil
            pendingPackId = pack.id
            Task { await addPicked(item, packId: pack.id) }
        }
    }

    // MARK: - 操作

    private func createPack(name: String) async {
        do {
            try await store.createPack(name: name)
        } catch APIError.unauthenticated {
            toast = BBToastMessage("登录已过期", isError: true)
        } catch {
            toast = BBToastMessage("没建上,稍后再试", isError: true)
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
            try await store.addSticker(packId: packId, data: data, filename: "贴纸.jpg", mimeType: "image/jpeg")
        } catch APIError.unauthenticated {
            toast = BBToastMessage("登录已过期", isError: true)
        } catch {
            toast = BBToastMessage("没加上,稍后再试", isError: true)
        }
    }

    private func updateTags(stickerId: String, tags: String) async {
        do {
            try await store.updateTags(stickerId: stickerId, tags: tags)
        } catch {
            toast = BBToastMessage("没改成,稍后再试", isError: true)
        }
    }

    private func deleteSticker(stickerId: String) async {
        do {
            try await store.deleteSticker(stickerId: stickerId)
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }

    private func deletePack(id: String) async {
        do {
            try await store.deletePack(id: id)
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }
}
