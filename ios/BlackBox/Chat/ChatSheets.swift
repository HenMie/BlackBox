import SwiftUI
import Photos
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

enum FullscreenImageLoadState: Equatable, Sendable {
    case loaded
    case loading
    case failed(canRetry: Bool)

    static func normalizedMediaId(_ raw: String?) -> String? {
        guard let trimmed = raw?.trimmingCharacters(in: .whitespacesAndNewlines),
              !trimmed.isEmpty else { return nil }
        return trimmed
    }

    static func resolve(
        hasImage: Bool,
        mediaId: String?,
        isLoading: Bool,
        hasFailure: Bool
    ) -> Self {
        if hasImage { return .loaded }
        guard normalizedMediaId(mediaId) != nil else { return .failed(canRetry: false) }
        if !isLoading && hasFailure { return .failed(canRetry: true) }
        return .loading
    }
}

struct FullscreenImagePresentation: Equatable, Sendable {
    let backdropOpacity: Double
    let usesOpaqueHighContrastChrome: Bool
    let usesSpringAnimation: Bool

    static func resolve(
        dragOffset: CGFloat,
        scale: CGFloat = 1,
        reduceTransparency: Bool,
        reduceMotion: Bool
    ) -> Self {
        let effectiveOffset = scale > 1.05 ? 0 : dragOffset
        return Self(
            backdropOpacity: reduceTransparency ? 1.0 : max(0.4, 1 - Double(abs(effectiveOffset)) / 360),
            usesOpaqueHighContrastChrome: reduceTransparency,
            usesSpringAnimation: !reduceMotion
        )
    }
}

/// 全屏图片缩放后的拖拽边界钳制（纯函数，便于单测）。
struct FullscreenImagePanMath: Equatable, Sendable {
    static func clampedOffset(
        _ proposed: CGSize,
        containerSize: CGSize,
        imageSize: CGSize,
        scale: CGFloat
    ) -> CGSize {
        guard scale > 1.05,
              containerSize.width > 0, containerSize.height > 0,
              imageSize.width > 0, imageSize.height > 0 else {
            return .zero
        }
        let imageAspect = imageSize.width / imageSize.height
        let containerAspect = containerSize.width / containerSize.height
        let fittedWidth: CGFloat
        let fittedHeight: CGFloat
        if imageAspect > containerAspect {
            fittedWidth = containerSize.width
            fittedHeight = containerSize.width / imageAspect
        } else {
            fittedHeight = containerSize.height
            fittedWidth = containerSize.height * imageAspect
        }
        let maxX = max(0, (fittedWidth * scale - containerSize.width) / 2)
        let maxY = max(0, (fittedHeight * scale - containerSize.height) / 2)
        return CGSize(
            width: min(max(proposed.width, -maxX), maxX),
            height: min(max(proposed.height, -maxY), maxY)
        )
    }
}

/// 图片全屏查看(P4 接收侧):支持双指缩放、放大拖拽漫游、下滑关闭、
/// 原生 Liquid Glass 控件（分享/保存/关闭）及失败重试；
/// 适配「降低透明度」高对比度实色控件与「减弱动态效果」。
struct FullscreenImageView: View {
    let image: ChatMessage.ImageRef
    var onDismiss: () -> Void

    @Environment(AvatarImageStore.self) private var avatarImages
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var scale: CGFloat = 1
    @State private var lastScale: CGFloat = 1
    @State private var dragOffset: CGFloat = 0
    @State private var panOffset: CGSize = .zero
    @State private var lastPanOffset: CGSize = .zero
    @State private var isMagnifying = false
    @State private var isSavingPhoto = false
    @State private var saveToast: BBToastMessage?

    private var resolvedMediaId: String? {
        FullscreenImageLoadState.normalizedMediaId(image.mediaId)
            ?? FullscreenImageLoadState.normalizedMediaId(AvatarImageStore.mediaId(from: image.url))
    }

    var body: some View {
        let presentation = FullscreenImagePresentation.resolve(
            dragOffset: dragOffset,
            scale: scale,
            reduceTransparency: reduceTransparency,
            reduceMotion: reduceMotion
        )
        let mediaId = resolvedMediaId
        let uiImage = mediaId.flatMap { avatarImages.image(forMediaId: $0) }
        let isLoading = mediaId.map { avatarImages.isLoading(mediaId: $0) } ?? false
        let hasFailure = mediaId.map { avatarImages.failure(forMediaId: $0) != nil } ?? false
        let loadState = FullscreenImageLoadState.resolve(
            hasImage: uiImage != nil,
            mediaId: mediaId,
            isLoading: isLoading,
            hasFailure: hasFailure
        )

        ZStack {
            Color.black
                .opacity(presentation.backdropOpacity)
                .ignoresSafeArea()
                .contentShape(Rectangle())
                .onTapGesture {
                    if scale <= 1.05 { onDismiss() }
                }

            switch loadState {
            case .loaded:
                if let uiImage {
                    GeometryReader { geometry in
                        let containerSize = geometry.size
                        Image(uiImage: uiImage)
                            .resizable()
                            .scaledToFit()
                            .scaleEffect(scale)
                            .offset(
                                x: panOffset.width,
                                y: scale > 1.05 ? panOffset.height : dragOffset
                            )
                            .frame(width: containerSize.width, height: containerSize.height)
                            .contentShape(Rectangle())
                            .onTapGesture(count: 2) {
                                let targetScale: CGFloat = scale > 1.2 ? 1 : 2
                                if presentation.usesSpringAnimation {
                                    withAnimation(.spring(duration: 0.25)) {
                                        scale = targetScale
                                        lastScale = targetScale
                                        dragOffset = 0
                                        panOffset = .zero
                                        lastPanOffset = .zero
                                    }
                                } else {
                                    scale = targetScale
                                    lastScale = targetScale
                                    dragOffset = 0
                                    panOffset = .zero
                                    lastPanOffset = .zero
                                }
                            }
                            .onTapGesture {
                                if scale <= 1.05 { onDismiss() }
                            }
                            .gesture(
                                MagnifyGesture()
                                    .onChanged { value in
                                        isMagnifying = true
                                        dragOffset = 0
                                        let nextScale = min(max(lastScale * value.magnification, 1), 3.5)
                                        scale = nextScale
                                        panOffset = FullscreenImagePanMath.clampedOffset(
                                            lastPanOffset,
                                            containerSize: containerSize,
                                            imageSize: uiImage.size,
                                            scale: nextScale
                                        )
                                    }
                                    .onEnded { _ in
                                        isMagnifying = false
                                        lastScale = scale
                                        dragOffset = 0
                                        if scale <= 1.05 {
                                            let reset = {
                                                scale = 1
                                                lastScale = 1
                                                panOffset = .zero
                                                lastPanOffset = .zero
                                            }
                                            if presentation.usesSpringAnimation {
                                                withAnimation(.spring(duration: 0.25), reset)
                                            } else {
                                                reset()
                                            }
                                        } else {
                                            let clamped = FullscreenImagePanMath.clampedOffset(
                                                panOffset,
                                                containerSize: containerSize,
                                                imageSize: uiImage.size,
                                                scale: scale
                                            )
                                            panOffset = clamped
                                            lastPanOffset = clamped
                                        }
                                    }
                            )
                            .simultaneousGesture(
                                DragGesture(minimumDistance: 12)
                                    .onChanged { value in
                                        guard !isMagnifying else { return }
                                        if scale > 1.05 {
                                            dragOffset = 0
                                            let proposed = CGSize(
                                                width: lastPanOffset.width + value.translation.width,
                                                height: lastPanOffset.height + value.translation.height
                                            )
                                            panOffset = FullscreenImagePanMath.clampedOffset(
                                                proposed,
                                                containerSize: containerSize,
                                                imageSize: uiImage.size,
                                                scale: scale
                                            )
                                        } else if abs(value.translation.height) > abs(value.translation.width) {
                                            dragOffset = value.translation.height
                                        }
                                    }
                                    .onEnded { value in
                                        guard !isMagnifying else {
                                            dragOffset = 0
                                            return
                                        }
                                        if scale > 1.05 {
                                            dragOffset = 0
                                            lastPanOffset = panOffset
                                        } else if abs(value.translation.height) > 100 {
                                            onDismiss()
                                        } else if presentation.usesSpringAnimation {
                                            withAnimation(.spring(duration: 0.25)) { dragOffset = 0 }
                                        } else {
                                            dragOffset = 0
                                        }
                                    }
                            )
                    }
                }
            case .loading:
                ProgressView()
                    .tint(.white)
                    .accessibilityLabel("正在加载图片")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case let .failed(canRetry):
                VStack(spacing: 14) {
                    Image(systemName: "photo.badge.exclamationmark")
                        .font(.largeTitle)
                        .foregroundStyle(.white.opacity(0.85))
                        .accessibilityHidden(true)
                    Text("图片没加载出来")
                        .font(.bbListTitle)
                        .foregroundStyle(.white)
                        .fixedSize(horizontal: false, vertical: true)
                    Text(canRetry ? "网络波动或图片暂不可用，请重试" : "当前图片地址暂无法预览")
                        .font(.bbCaption)
                        .foregroundStyle(.white.opacity(0.8))
                        .multilineTextAlignment(.center)
                        .fixedSize(horizontal: false, vertical: true)
                    if canRetry, let mediaId {
                        Button {
                            avatarImages.retry(mediaId: mediaId)
                        } label: {
                            Label("重新加载", systemImage: "arrow.clockwise")
                                .font(.bbListTitle)
                                .foregroundStyle(.white)
                                .padding(.horizontal, 20)
                                .frame(minWidth: 44, minHeight: 44)
                                .modifier(FullscreenChromeCapsuleModifier(opaque: presentation.usesOpaqueHighContrastChrome))
                        }
                        .buttonStyle(.plain)
                        .padding(.top, 4)
                    }
                }
                .padding(32)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }

            VStack {
                HStack {
                    Spacer()
                    Button(action: onDismiss) {
                        Image(systemName: "xmark")
                            .font(.body.weight(.semibold))
                            .foregroundStyle(.white)
                            .frame(width: 44, height: 44)
                            .modifier(FullscreenChromeCapsuleModifier(opaque: presentation.usesOpaqueHighContrastChrome))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("关闭")
                }
                .padding(16)

                Spacer()

                if case .loaded = loadState, let uiImage {
                    HStack(spacing: 12) {
                        ShareLink(
                            item: Image(uiImage: uiImage),
                            preview: SharePreview("图片", image: Image(uiImage: uiImage))
                        ) {
                            Label("分享", systemImage: "square.and.arrow.up")
                                .font(.bbCaption.weight(.medium))
                                .foregroundStyle(.white)
                                .padding(.horizontal, 18)
                                .frame(minWidth: 44, minHeight: 44)
                                .contentShape(Capsule())
                                .modifier(FullscreenChromeCapsuleModifier(opaque: presentation.usesOpaqueHighContrastChrome))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("分享图片")

                        Button {
                            Task { await saveToPhotoLibrary(uiImage) }
                        } label: {
                            Group {
                                if isSavingPhoto {
                                    ProgressView()
                                        .controlSize(.small)
                                        .tint(.white)
                                } else {
                                    Label("保存相册", systemImage: "square.and.arrow.down")
                                        .font(.bbCaption.weight(.medium))
                                        .foregroundStyle(.white)
                                }
                            }
                            .padding(.horizontal, 18)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Capsule())
                            .modifier(FullscreenChromeCapsuleModifier(opaque: presentation.usesOpaqueHighContrastChrome))
                        }
                        .buttonStyle(.plain)
                        .disabled(isSavingPhoto)
                        .accessibilityLabel("保存到相册")
                    }
                    .padding(.bottom, 24)
                }
            }
        }
        .bbToast($saveToast)
    }

    private func saveToPhotoLibrary(_ uiImage: UIImage) async {
        guard !isSavingPhoto else { return }
        // 若宿主 Info.plist 尚未配置 NSPhotoLibraryAddUsageDescription，直接提示用户改用分享保存，避免系统 TCC 强杀。
        guard let usageDescription = Bundle.main.object(forInfoDictionaryKey: "NSPhotoLibraryAddUsageDescription") as? String,
              !usageDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            saveToast = BBToastMessage("当前版本未开启相册写入权限，可用「分享」保存", isError: true)
            return
        }
        isSavingPhoto = true
        defer { isSavingPhoto = false }
        let status = await PHPhotoLibrary.requestAuthorization(for: .addOnly)
        guard status == .authorized || status == .limited else {
            saveToast = BBToastMessage("没有相册写入权限，请在系统设置中开启", isError: true)
            return
        }
        do {
            try await PHPhotoLibrary.shared().performChanges {
                PHAssetChangeRequest.creationRequestForAsset(from: uiImage)
            }
            saveToast = BBToastMessage("已保存到相册")
        } catch {
            saveToast = BBToastMessage("保存失败，请稍后再试", isError: true)
        }
    }
}

/// 全屏暗底上的悬浮控件容器：降低透明度时提供深灰实色底与白描边（避免浅色模式白底白字），
/// 常规模式下强制暗色玻璃以确保在纯黑全屏背景上清晰可读。
private struct FullscreenChromeCapsuleModifier: ViewModifier {
    let opaque: Bool

    func body(content: Content) -> some View {
        if opaque {
            content
                .background(Color(white: 0.16), in: Capsule())
                .overlay {
                    Capsule()
                        .strokeBorder(Color.white.opacity(0.32), lineWidth: 1)
                }
        } else {
            content
                .bbFloatingGlassCapsule(interactive: true)
                .environment(\.colorScheme, .dark)
        }
    }
}

/// 编辑消息弹层(F7 编辑重发 / Gen 16 仅修正文本),配备未保存防误滑与放弃确认。
struct EditMessageSheet: View {
    let originalText: String
    var title: String = "编辑重发"
    var submitTitle: String = "发送"
    var accessibilityTitle: String = "编辑消息内容"
    var onSubmit: (String) -> Void
    var onCancel: () -> Void

    @State private var text: String
    @State private var confirmingDiscard = false
    @FocusState private var isFocused: Bool

    init(
        originalText: String,
        title: String = "编辑重发",
        submitTitle: String = "发送",
        accessibilityTitle: String = "编辑消息内容",
        onSubmit: @escaping (String) -> Void,
        onCancel: @escaping () -> Void
    ) {
        self.originalText = originalText
        self.title = title
        self.submitTitle = submitTitle
        self.accessibilityTitle = accessibilityTitle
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
                .accessibilityLabel(accessibilityTitle)
                .navigationTitle(title)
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
                            Text(submitTitle).fontWeight(.semibold)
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
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text("给这段对话起一个标题；留空保存将恢复默认显示「\(characterName)」。")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .fixedSize(horizontal: false, vertical: true)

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
                }
                .padding(20)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollDismissesKeyboard(.interactively)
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
        .presentationDetents([.medium, .large])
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
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("导入格式")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .fixedSize(horizontal: false, vertical: true)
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
                        .fixedSize(horizontal: false, vertical: true)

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
                }
                .padding(20)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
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
        .presentationDetents([.medium, .large])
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
