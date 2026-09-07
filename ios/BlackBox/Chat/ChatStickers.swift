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
            // 个人产品包数少,一次全拉详情(含包内贴纸)。
            var items: [PackItem] = []
            for pack in list {
                let detail = try await client.getStickerPack(id: pack.id)
                items.append(PackItem(
                    id: detail.id,
                    name: detail.name,
                    stickers: detail.stickers.map { sticker in
                        StickerItem(id: sticker.id, mediaId: sticker.mediaAssetId, tags: sticker.tags)
                    }
                ))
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

    // MARK: - 面板搜索(search 端点;无结果时 match 端点兜底推荐)

    /// 更新搜索词:空词退出搜索态;非空词防抖后跨包搜索,
    /// search 无结果时再用 match 找一张最佳匹配。代际递增丢弃迟到响应。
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
            if let error = store?.errorMessage { BBInlineError(error).padding(8) }
            switch store?.phase ?? .loading {
            case .loading:
                ProgressView()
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
        .overlay {
            RoundedRectangle(cornerRadius: 10, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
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
                    symbol: "face.smiling",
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
                symbol: "face.smiling",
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
    /// 单元高度(面板网格 78;管理列表 56;推荐条 40)。
    var height: CGFloat = 78

    @Environment(AvatarImageStore.self) private var mediaImages

    var body: some View {
        Group {
            if let image = mediaImages.image(forMediaId: mediaId) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFit()
            } else if mediaImages.failure(forMediaId: mediaId) != nil {
                Image(systemName: "exclamationmark.triangle")
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityLabel("贴纸图片加载失败")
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

/// 智能推荐条(输入栏上方):关键词匹配到贴纸时浮出,
/// 点缩略图即发送(不动草稿),× 关闭后同关键词不再打扰。
struct StickerSuggestionStrip: View {
    let sticker: StickerPickerStore.StickerItem
    var onPick: () -> Void
    var onDismiss: () -> Void

    var body: some View {
        HStack(spacing: 10) {
            Button(action: onPick) {
                HStack(spacing: 10) {
                    StickerGridCell(mediaId: sticker.mediaId, height: 40)
                        .frame(width: 40)
                    Text("发这张贴纸?")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("发送推荐的贴纸")
            Spacer(minLength: 8)
            Button(action: onDismiss) {
                Image(systemName: "xmark")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 28, height: 28)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("关闭贴纸推荐")
        }
        .padding(.leading, 10)
        .padding(.trailing, 8)
        .padding(.vertical, 5)
        .background(Color.bbCard, in: Capsule())
        .overlay {
            // 与 Toast / 时间胶囊同款发丝线,浮在输入栏上方的一小片纸。
            Capsule().stroke(Color.bbSeparator, lineWidth: 0.5)
        }
    }
}

// MARK: - 管理页

/// 贴纸管理:建包 / 改名 / 删包;包内加贴纸(相册选图,AI 打标)、改标签、删贴纸。
struct StickerManageView: View {
    let store: StickerPickerStore
    let onDone: () -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var showNewPack = false
    /// 改名中的包(输入弹层)。
    @State private var renamingPack: StickerPickerStore.PackItem?
    /// 待确认删除的包(二次确认,删除连带包内贴纸)。
    @State private var deletingPack: StickerPickerStore.PackItem?
    /// 改标签中的贴纸(输入弹层)。
    @State private var editingSticker: StickerPickerStore.StickerItem?
    @State private var pendingPackId: String?
    @State private var isUploading = false
    @State private var toast: BBToastMessage?

    var body: some View {
        NavigationStack {
            List {
                ForEach(store.packs) { pack in
                    packSection(pack)
                }
            }
            .listStyle(.insetGrouped)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
            .scrollContentBackground(.hidden)
            .bbPaperBackdrop()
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
                        showNewPack = true
                    } label: {
                        Image(systemName: "plus")
                    }
                    .accessibilityLabel("新建贴纸包")
                }
            }
            // 注意:管理页本身已在带 detents 的贴纸面板 sheet 内,
            // 嵌套 sheet + 键盘在真机上会卡死——输入流程一律用 fullScreenCover。
            .fullScreenCover(isPresented: $showNewPack) {
                TextInputSheet(
                    title: "新建贴纸包",
                    placeholder: "包名",
                    footnote: nil
                ) { name in
                    Task { await createPack(name: name) }
                }
            }
            .fullScreenCover(item: $renamingPack) { pack in
                TextInputSheet(
                    title: "贴纸包改名",
                    placeholder: "包名",
                    initial: pack.name,
                    footnote: nil
                ) { name in
                    Task { await renamePack(id: pack.id, name: name) }
                }
            }
            .fullScreenCover(item: $editingSticker) { sticker in
                TextInputSheet(
                    title: "改标签",
                    placeholder: "标签(空格分隔)",
                    initial: sticker.tags,
                    footnote: "标签用于搜索;AI 自动打标不准时可以改"
                ) { tags in
                    Task { await updateTags(stickerId: sticker.id, tags: tags) }
                }
            }
            .alert(
                "删除贴纸包?",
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
                Text("删除后,「\(pack.name)」里的 \(pack.stickers.count) 张贴纸会一并删除")
            }
            .bbToast($toast)
        }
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
                        VStack(alignment: .leading, spacing: 2) {
                            Text(sticker.tags.isEmpty ? "无标签" : sticker.tags)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbInk)
                                .lineLimit(1)
                            Text("点按改标签")
                                .font(.bbCaption)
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
            // 每包独立的加贴纸行(自己的 pickedItem 状态;此前共用一个 @State 挂 Section 上,
            // 多个包时每个 Section 的 onChange 都会触发,一张贴纸会被加进每个包。
            AddStickerRow(
                isUploading: isUploading,
                isPending: isUploading && pendingPackId == pack.id
            ) { item in
                pendingPackId = pack.id
                Task { await addPicked(item, packId: pack.id) }
            }
        } header: {
            HStack {
                Text(pack.name)
                Spacer()
                Button {
                    renamingPack = pack
                } label: {
                    Text("改名")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .buttonStyle(.plain)
                Button {
                    deletingPack = pack
                } label: {
                    Text("删包")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                }
                .buttonStyle(.plain)
            }
            .textCase(nil)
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

    private func renamePack(id: String, name: String) async {
        do {
            try await store.renamePack(id: id, name: name)
        } catch APIError.unauthenticated {
            toast = BBToastMessage("登录已过期", isError: true)
        } catch {
            toast = BBToastMessage("没改成,稍后再试", isError: true)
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

/// 加贴纸行(每包一行):持有自己的 pickedItem,选完回调所属包。
/// 独立状态的原因:此前所有包共用一个 @State 并把 onChange 挂在每个 Section 上,
/// 多包时一张贴纸会被加进每个包。
private struct AddStickerRow: View {
    let isUploading: Bool
    /// 本行正是进行中的上传(显示"正在添加…")。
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
        }
        .disabled(isUploading)
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            pickedItem = nil
            onPicked(item)
        }
    }
}

/// 单文本输入页(新建包 / 改名 / 改标签统一入口)。
/// 展示形式必须是 fullScreenCover:调用方在带 detents 的贴纸面板 sheet 内,
/// 嵌套 sheet(或 alert)带键盘在真机上会卡死。
private struct TextInputSheet: View {
    let title: String
    let placeholder: String
    let footnote: String?
    let onSave: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var text: String
    /// 键盘焦点(保存时先收键盘再收封面,避免键盘/动画/重渲染三方撞车)。
    @FocusState private var isFieldFocused: Bool

    init(
        title: String,
        placeholder: String,
        initial: String = "",
        footnote: String?,
        onSave: @escaping (String) -> Void
    ) {
        self.title = title
        self.placeholder = placeholder
        self.footnote = footnote
        self.onSave = onSave
        _text = State(initialValue: initial)
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField(placeholder, text: $text)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .focused($isFieldFocused)
                        .accessibilityLabel(title)
                } footer: {
                    if let footnote {
                        Text(footnote)
                    }
                }
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
                        guard !trimmed.isEmpty else { return }
                        // 顺序是修复的一部分:先收键盘,再收封面,等封面收完
                        // 再写数据——写数据会触发底层管理页列表重渲染,
                        // 与封面收起动画撞在同一个渲染事务里会死锁(真机)。
                        isFieldFocused = false
                        dismiss()
                        Task {
                            try? await Task.sleep(for: .milliseconds(350))
                            onSave(trimmed)
                        }
                    }
                    .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
        }
    }
}
