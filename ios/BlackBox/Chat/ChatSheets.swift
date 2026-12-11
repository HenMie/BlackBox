import SwiftUI
import UniformTypeIdentifiers
import Networking
import DesignSystem

/// P4 图片发送预览(相册选图后):看缩略 + 可配说明,保留系统玻璃弹层材质与未保存保护。
struct ImagePreviewSheet: View {
    let image: ChatStore.PendingImage
    let initialCaption: String
    var onSend: (String) -> Void
    var onCancel: () -> Void

    @State private var caption: String
    @FocusState private var isCaptionFocused: Bool

    init(
        image: ChatStore.PendingImage,
        initialCaption: String = "",
        onSend: @escaping (String) -> Void,
        onCancel: @escaping () -> Void
    ) {
        self.image = image
        self.initialCaption = initialCaption
        self.onSend = onSend
        self.onCancel = onCancel
        _caption = State(initialValue: initialCaption)
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                if let uiImage = UIImage(data: image.data) {
                    Image(uiImage: uiImage)
                        .resizable()
                        .scaledToFit()
                        .frame(maxHeight: 360)
                        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                        .padding(.horizontal)
                }
                TextField("添加说明…", text: $caption)
                    .focused($isCaptionFocused)
                    .submitLabel(.send)
                    .onSubmit { onSend(caption) }
                    .font(.bbMessage)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 12)
                    .frame(minHeight: 44)
                    .bbCardSurface(cornerRadius: 12)
                    .padding(.horizontal)
                Spacer()
            }
            .padding(.top, 16)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("发送图片")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close, action: onCancel)
                        .accessibilityLabel("取消")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        onSend(caption)
                    } label: {
                        Text("发送").fontWeight(.semibold)
                    }
                    .keyboardShortcut(.return, modifiers: .command)
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .interactiveDismissDisabled(
            caption.trimmingCharacters(in: .whitespacesAndNewlines)
                != initialCaption.trimmingCharacters(in: .whitespacesAndNewlines)
        )
    }
}

/// 图片全屏查看(P4 接收侧):支持双指缩放、下滑关闭与原生 Liquid Glass 关闭按钮。
struct FullscreenImageView: View {
    let image: ChatMessage.ImageRef
    var onDismiss: () -> Void

    @Environment(AvatarImageStore.self) private var avatarImages
    @State private var scale: CGFloat = 1
    @State private var lastScale: CGFloat = 1
    @State private var dragOffset: CGFloat = 0

    var body: some View {
        ZStack(alignment: .topTrailing) {
            Color.black
                .opacity(max(0.4, 1 - Double(abs(dragOffset)) / 360))
                .ignoresSafeArea()

            if let uiImage = avatarImages.image(forAvatarUrl: image.url) {
                Image(uiImage: uiImage)
                    .resizable()
                    .scaledToFit()
                    .scaleEffect(scale)
                    .offset(y: dragOffset)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .gesture(
                        MagnifyGesture()
                            .onChanged { value in
                                scale = min(max(lastScale * value.magnification, 1), 3.5)
                            }
                            .onEnded { _ in
                                lastScale = scale
                            }
                    )
                    .simultaneousGesture(
                        DragGesture(minimumDistance: 20)
                            .onChanged { value in
                                guard scale <= 1.05, abs(value.translation.height) > abs(value.translation.width) else { return }
                                dragOffset = value.translation.height
                            }
                            .onEnded { value in
                                if scale <= 1.05, abs(value.translation.height) > 100 {
                                    onDismiss()
                                } else {
                                    withAnimation(.spring(duration: 0.25)) { dragOffset = 0 }
                                }
                            }
                    )
                    .onTapGesture(count: 2) {
                        withAnimation(.spring(duration: 0.25)) {
                            scale = scale > 1.2 ? 1 : 2
                            lastScale = scale
                        }
                    }
            } else {
                ProgressView()
                    .tint(.white)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }

            Button(action: onDismiss) {
                Image(systemName: "xmark")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(.white)
                    .frame(width: 44, height: 44)
                    .bbFloatingGlassCapsule(interactive: true)
            }
            .buttonStyle(.plain)
            .padding(16)
            .accessibilityLabel("关闭")
        }
        .onTapGesture {
            if scale <= 1.05 { onDismiss() }
        }
    }
}

/// 编辑并重新生成(F7):就地改我的消息,配备未保存防误滑与放弃确认。
struct EditMessageSheet: View {
    let originalText: String
    var onSubmit: (String) -> Void
    var onCancel: () -> Void

    @State private var text: String
    @State private var confirmingDiscard = false
    @FocusState private var isFocused: Bool

    init(originalText: String, onSubmit: @escaping (String) -> Void, onCancel: @escaping () -> Void) {
        self.originalText = originalText
        self.onSubmit = onSubmit
        self.onCancel = onCancel
        _text = State(initialValue: originalText)
    }

    private var trimmedText: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasChanges: Bool {
        trimmedText != originalText.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var canSubmit: Bool {
        hasChanges && !trimmedText.isEmpty
    }

    var body: some View {
        NavigationStack {
            TextEditor(text: $text)
                .focused($isFocused)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .padding(10)
                .scrollContentBackground(.hidden)
                .bbCardSurface(cornerRadius: 16)
                .padding(16)
                .accessibilityLabel("编辑消息内容")
                .navigationTitle("编辑重发")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) {
                            if hasChanges { confirmingDiscard = true } else { onCancel() }
                        }
                        .accessibilityLabel("取消")
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            onSubmit(text)
                        } label: {
                            Text("发送").fontWeight(.semibold)
                        }
                        .disabled(!canSubmit)
                        .keyboardShortcut(.return, modifiers: .command)
                    }
                }
                .confirmationDialog("放弃对这条消息的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                    Button("放弃修改", role: .destructive, action: onCancel)
                    Button("继续编辑", role: .cancel) {}
                }
                .onAppear { isFocused = true }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .interactiveDismissDisabled(hasChanges)
    }
}

/// 长按"查看详情"(保留原生玻璃 Sheet + 显式关闭按钮 + 等宽数字)。
struct MessageDetailSheet: View {
    var isMine: Bool = false
    let promptInspect: PromptInspectSummary?
    let tokenUsage: (prompt: Int, completion: Int)?
    var promptContext: ConversationPromptStore? = nil

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                if let promptInspect, promptInspect.model != nil || promptInspect.provider != nil {
                    Section("模型") {
                        if let model = promptInspect.model {
                            LabeledContent("模型", value: model)
                                .listRowBackground(Color.bbCard)
                                .listRowSeparatorTint(Color.bbSeparator)
                        }
                        if let provider = promptInspect.provider {
                            LabeledContent("提供方", value: provider)
                                .listRowBackground(Color.bbCard)
                                .listRowSeparatorTint(Color.bbSeparator)
                        }
                        if let baseURL = promptInspect.baseURL {
                            LabeledContent("地址", value: baseURL)
                                .listRowBackground(Color.bbCard)
                                .listRowSeparatorTint(Color.bbSeparator)
                        }
                    }
                }
                if let tokenUsage {
                    Section("本次消耗") {
                        LabeledContent("输入") {
                            Text("\(tokenUsage.prompt) Token").monospacedDigit()
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)

                        LabeledContent("输出") {
                            Text("\(tokenUsage.completion) Token").monospacedDigit()
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)

                        LabeledContent("合计") {
                            Text("\(tokenUsage.prompt + tokenUsage.completion) Token").monospacedDigit()
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                } else if let estimate = promptInspect?.totalTokenEstimate {
                    Section("消耗") {
                        LabeledContent("上下文估算") {
                            Text("\(estimate) Token").monospacedDigit()
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                }
                if let promptContext {
                    promptSection(promptContext)
                }
                if promptInspect == nil, tokenUsage == nil, promptContext == nil {
                    Text("这条消息没有留下详情信息。")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .listRowBackground(Color.bbCard)
                }
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .navigationTitle("消息详情")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("关闭")
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .task { await promptContext?.loadIfNeeded() }
    }

    @ViewBuilder
    private func promptSection(_ store: ConversationPromptStore) -> some View {
        Section {
            switch store.phase {
            case .idle, .loading:
                ForEach(0 ..< 3, id: \.self) { _ in
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(height: 15)
                        .listRowBackground(Color.bbCard)
                }
            case .failed:
                Button {
                    Task { await store.load() }
                } label: {
                    Label("设定没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                }
                .buttonStyle(.plain)
                .listRowBackground(Color.bbCard)
            case .loaded:
                if store.templateName.isEmpty {
                    Text("没有找到可用的模板")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .listRowBackground(Color.bbCard)
                } else {
                    ForEach(store.blocks) { block in
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 6) {
                                Text(block.title)
                                    .font(.bbCaption.weight(.medium))
                                    .foregroundStyle(block.enabled ? Color.bbInk : Color.bbSubtext)
                                if !block.enabled {
                                    Text("已停用")
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                Spacer()
                            }
                            if !block.contentExcerpt.isEmpty {
                                Text(block.contentExcerpt)
                                    .font(.caption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(2)
                            }
                        }
                        .padding(.vertical, 2)
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                    if let totalChars = store.totalChars {
                        Text("合计约 \(totalChars) 字符")
                            .font(.caption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                    }
                    if tokenUsage == nil,
                       promptInspect?.totalTokenEstimate == nil,
                       let estimate = store.tokenEstimate {
                        Text("上下文估算 \(estimate) Token")
                            .font(.caption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                    }
                }
            }
        } header: {
            Text(store.templateName.isEmpty
                 ? "本次对话的表达模板"
                 : "本次对话的表达模板 · \(store.templateName)\(store.isDefaultTemplate ? "（默认）" : "")")
        }
    }
}

/// ✦ 记忆召回明细(保留原生 Liquid Glass 半屏材质 + 显式关闭按钮 + 直达全部记忆)。
struct MemoryRecallSheet: View {
    let count: Int
    var onOpenMemories: (() -> Void)? = nil
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                Text("✦")
                    .font(.largeTitle)
                    .foregroundStyle(Color.bbAccent.opacity(0.6))
                    .accessibilityHidden(true)
                Text("TA 想起了 \(count) 条记忆")
                    .font(.bbListTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
                Text("这些记忆来自你们之前的对话，帮助 TA 记住你的点滴。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 32)
                if let onOpenMemories {
                    BBPrimaryButton("查看 TA 的全部记忆") {
                        onOpenMemories()
                        dismiss()
                    }
                    .padding(.horizontal, 32)
                    .padding(.top, 8)
                    .bbReadableWidth(420)
                }
                Spacer()
            }
            .padding(.top, 36)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .navigationTitle("TA 的记忆")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("关闭")
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
    }
}

/// 重命名当前对话（留空保存可恢复默认称呼）。
struct RenameConversationSheet: View {
    let initialTitle: String?
    let characterName: String
    var onSave: (String) async -> String?

    @Environment(\.dismiss) private var dismiss
    @State private var title: String
    @State private var isSaving = false
    @State private var errorMessage: String?
    @FocusState private var isFocused: Bool

    init(
        initialTitle: String?,
        characterName: String,
        onSave: @escaping (String) async -> String?
    ) {
        self.initialTitle = initialTitle
        self.characterName = characterName
        self.onSave = onSave
        _title = State(initialValue: initialTitle ?? "")
    }

    private var trimmedTitle: String {
        title.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasChanges: Bool {
        trimmedTitle != (initialTitle ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    }

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                Text("给这段对话起一个标题；留空保存将恢复默认显示「\(characterName)」。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)

                TextField("对话标题（可选）", text: $title)
                    .focused($isFocused)
                    .submitLabel(.done)
                    .onSubmit {
                        if hasChanges && !isSaving { Task { await submit() } }
                    }
                    .disabled(isSaving)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbInk)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 12)
                    .frame(minHeight: 48)
                    .bbCardSurface(cornerRadius: 12)

                if let errorMessage {
                    BBInlineError(errorMessage)
                }

                Spacer()
            }
            .padding(20)
            .navigationTitle("重命名对话")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .disabled(isSaving)
                        .accessibilityLabel("取消")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { await submit() }
                    } label: {
                        if isSaving {
                            ProgressView().controlSize(.small)
                        } else {
                            Text("保存").fontWeight(.semibold)
                        }
                    }
                    .disabled(!hasChanges || isSaving)
                }
            }
            .onAppear { isFocused = true }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium])
        .interactiveDismissDisabled(isSaving || hasChanges)
    }

    private func submit() async {
        guard !isSaving, hasChanges else { return }
        isSaving = true
        errorMessage = nil
        defer { isSaving = false }
        if let error = await onSave(trimmedTitle) {
            errorMessage = error
        } else {
            dismiss()
        }
    }
}

/// 从本地文件导入历史聊天记录（支持 SillyTavern `.jsonl` 与 LobeHub `.json`）。
struct ChatImportSheet: View {
    enum Format: String, CaseIterable, Identifiable {
        case sillytavern
        case lobehub

        var id: String { rawValue }

        var title: String {
            switch self {
            case .sillytavern: "SillyTavern (.jsonl)"
            case .lobehub: "LobeHub (.json)"
            }
        }

        var expectedExtension: String {
            switch self {
            case .sillytavern: "jsonl"
            case .lobehub: "json"
            }
        }

        var helperText: String {
            switch self {
            case .sillytavern: "选择 SillyTavern 导出的 .jsonl 聊天记录文件，导入后会追加到当前对话中。"
            case .lobehub: "选择 LobeHub 导出的 .json 聊天记录文件，导入后会追加到当前对话中。"
            }
        }
    }

    var onImport: (String, Data, String) async -> String?

    @Environment(\.dismiss) private var dismiss
    @State private var format: Format = .sillytavern
    @State private var showFilePicker = false
    @State private var isImporting = false
    @State private var errorMessage: String?

    private static var supportedTypes: [UTType] {
        var types: [UTType] = [.json, .plainText, .data]
        if let jsonl = UTType(filenameExtension: "jsonl") {
            types.insert(jsonl, at: 0)
        }
        return types
    }

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 8) {
                    Text("导入格式")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    Picker("导入格式", selection: $format) {
                        ForEach(Format.allCases) { item in
                            Text(item.title).tag(item)
                        }
                    }
                    .pickerStyle(.segmented)
                    .disabled(isImporting)
                }

                Text(format.helperText)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)

                if let errorMessage {
                    BBInlineError(errorMessage)
                }

                BBPrimaryButton(
                    isImporting ? "正在导入…" : "选择文件并导入",
                    isLoading: isImporting,
                    isDisabled: isImporting
                ) {
                    errorMessage = nil
                    showFilePicker = true
                }

                Spacer()
            }
            .padding(20)
            .navigationTitle("导入聊天记录")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .disabled(isImporting)
                        .accessibilityLabel("关闭")
                }
            }
            .fileImporter(
                isPresented: $showFilePicker,
                allowedContentTypes: Self.supportedTypes,
                allowsMultipleSelection: false
            ) { result in
                handlePickedFile(result)
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium])
        .interactiveDismissDisabled(isImporting)
    }

    private static let maxImportBytes = 50 << 20

    private enum ImportFileError: Error {
        case tooLarge
        case empty
    }

    private nonisolated static func readPickedFileData(from url: URL, maxBytes: Int) async throws -> Data {
        try await Task.detached(priority: .userInitiated) {
            let accessed = url.startAccessingSecurityScopedResource()
            defer {
                if accessed { url.stopAccessingSecurityScopedResource() }
            }
            if let fileSize = try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize,
               fileSize > maxBytes {
                throw ImportFileError.tooLarge
            }
            let data = try Data(contentsOf: url)
            if data.count > maxBytes {
                throw ImportFileError.tooLarge
            }
            guard !data.isEmpty else {
                throw ImportFileError.empty
            }
            return data
        }.value
    }

    private func handlePickedFile(_ result: Result<[URL], any Error>) {
        guard !isImporting else { return }
        switch result {
        case let .success(urls):
            guard let url = urls.first else { return }
            let ext = url.pathExtension.lowercased()
            if ext != format.expectedExtension {
                errorMessage = "请选择 .\(format.expectedExtension) 格式的文件"
                return
            }
            let selectedFormat = format.rawValue
            let filename = url.lastPathComponent
            isImporting = true
            errorMessage = nil
            Task {
                defer { isImporting = false }
                let data: Data
                do {
                    data = try await Self.readPickedFileData(from: url, maxBytes: Self.maxImportBytes)
                } catch ImportFileError.tooLarge {
                    errorMessage = "所选文件超过 50MB 上限，无法导入"
                    return
                } catch ImportFileError.empty {
                    errorMessage = "所选文件为空，请重新选择"
                    return
                } catch {
                    errorMessage = "无法读取所选文件，请重试"
                    return
                }
                if let error = await onImport(selectedFormat, data, filename) {
                    errorMessage = error
                } else {
                    dismiss()
                }
            }
        case let .failure(error):
            if (error as NSError).code != NSUserCancelledError {
                errorMessage = "未选择文件，请重试"
            }
        }
    }
}

#Preview("浅色") {
    MessageDetailSheet(
        isMine: false,
        promptInspect: PromptInspectSummary(provider: "openai", model: "gpt-5.6-terra", baseURL: nil, totalTokenEstimate: 1024),
        tokenUsage: (prompt: 980, completion: 128)
    )
    .preferredColorScheme(.light)
}

#Preview("深色") {
    MemoryRecallSheet(count: 2)
        .preferredColorScheme(.dark)
}
