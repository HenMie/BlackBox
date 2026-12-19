import SwiftUI
import PhotosUI
import UIKit
import DesignSystem
import Networking

/// 用户主动发一条双向动态：支持选择伙伴、正文（1...2000）与最多 9 张图片。
struct ComposeUserMomentSheet: View {
    let characters: [CharacterSummary]
    var initialCharacterId: String? = nil
    let onCreated: (Components.Schemas.MomentResponse) -> Void

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    struct SelectedPhoto: Identifiable {
        let id = UUID()
        let data: Data
        let uiImage: UIImage
        let filename: String
    }

    @State private var selectedCharacterId: String = ""
    @State private var text = ""
    @State private var pickerItems: [PhotosPickerItem] = []
    @State private var photos: [SelectedPhoto] = []
    @State private var uploadedAssetIds: [UUID: String] = [:]
    @State private var isLoadingPhotos = false
    @State private var isPosting = false
    @State private var errorMessage: String?
    @State private var confirmingDiscard = false
    @State private var didInitialize = false
    @FocusState private var contentFocused: Bool

    private var trimmedText: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasUnsavedChanges: Bool {
        !trimmedText.isEmpty || !photos.isEmpty
    }

    private var canSubmit: Bool {
        !isPosting && !isLoadingPhotos && !selectedCharacterId.isEmpty
            && MomentCommentValidation.isSubmittable(text)
    }

    private var remainingPhotoSlots: Int {
        max(0, MomentMediaValidation.maxCount - photos.count)
    }

    private var selectedCharacterName: String {
        characters.first(where: { $0.id == selectedCharacterId })?.name ?? "伙伴"
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let errorMessage {
                        BBInlineError(errorMessage)
                    }
                    partnerSelectorCard
                    composerCard
                    photosCard
                    BBPrimaryButton("发布动态", isLoading: isPosting, isDisabled: !canSubmit) {
                        Task { await publish() }
                    }
                    .padding(.top, 4)
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
                .bbReadableWidth(560)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("发一条动态")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasUnsavedChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .disabled(isPosting)
                    .accessibilityLabel("关闭")
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("发布") {
                        Task { await publish() }
                    }
                    .fontWeight(.semibold)
                    .disabled(!canSubmit)
                }
            }
            .onAppear {
                guard !didInitialize else { return }
                didInitialize = true
                if let initialCharacterId,
                   characters.contains(where: { $0.id == initialCharacterId }) {
                    selectedCharacterId = initialCharacterId
                } else {
                    selectedCharacterId = characters.first?.id ?? ""
                }
                contentFocused = true
            }
            .onChange(of: pickerItems) { _, newItems in
                guard !newItems.isEmpty else { return }
                Task { await loadPickedPhotos(newItems) }
            }
            .confirmationDialog("放弃这条动态草稿？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
        .interactiveDismissDisabled(hasUnsavedChanges || isPosting)
    }

    private var partnerSelectorCard: some View {
        HStack(spacing: 10) {
            Image(systemName: "person.2")
                .font(.footnote)
                .foregroundStyle(Color.bbSubtext)
                .accessibilityHidden(true)
            Text("分享给")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            Spacer(minLength: 0)
            if characters.count > 1 {
                Picker("分享给", selection: $selectedCharacterId) {
                    ForEach(characters) { character in
                        Text(character.name).tag(character.id)
                    }
                }
                .labelsHidden()
                .pickerStyle(.menu)
                .disabled(isPosting)
                .accessibilityLabel("选择要分享的伙伴")
            } else {
                Text(selectedCharacterName)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .frame(minHeight: 44)
        .bbCardSurface(cornerRadius: 16)
    }

    private var composerCard: some View {
        let count = trimmedText.count
        let maxLen = MomentCommentValidation.maxLength
        return VStack(alignment: .leading, spacing: 8) {
            TextField("分享此刻的心情、见闻或小事…", text: $text, axis: .vertical)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .lineLimit(4 ... 10)
                .focused($contentFocused)
                .disabled(isPosting)
                .accessibilityLabel("动态正文")
            if count > 1800 {
                HStack {
                    Spacer()
                    Text(count > maxLen ? "已超出上限（\(count)/\(maxLen)）" : "\(count)/\(maxLen)")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(count > maxLen ? Color.bbDanger : Color.bbSubtext)
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private var photosCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label("照片", systemImage: "photo.on.rectangle")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Spacer()
                Text("\(photos.count)/\(MomentMediaValidation.maxCount)")
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }

            let columns = Array(repeating: GridItem(.flexible(), spacing: 8), count: 3)
            LazyVGrid(columns: columns, spacing: 8) {
                ForEach(photos) { photo in
                    ZStack(alignment: .topTrailing) {
                        Image(uiImage: photo.uiImage)
                            .resizable()
                            .scaledToFill()
                            .frame(minWidth: 0, maxWidth: .infinity)
                            .aspectRatio(1, contentMode: .fill)
                            .clipShape(ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true))
                            .overlay {
                                ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                                    .stroke(Color.bbSeparator, lineWidth: 0.5)
                            }
                        Button {
                            photos.removeAll { $0.id == photo.id }
                            uploadedAssetIds.removeValue(forKey: photo.id)
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .font(.title3)
                                .foregroundStyle(.white, Color.bbInk.opacity(0.7))
                                .frame(width: 44, height: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(isPosting)
                        .accessibilityLabel("移除这张照片")
                    }
                }
                if remainingPhotoSlots > 0 {
                    let loadingPhotos = isLoadingPhotos
                    PhotosPicker(
                        selection: $pickerItems,
                        maxSelectionCount: remainingPhotoSlots,
                        matching: .images
                    ) {
                        VStack(spacing: 4) {
                            if loadingPhotos {
                                ProgressView()
                                    .controlSize(.small)
                            } else {
                                Image(systemName: "plus")
                                    .font(.title3)
                                    .foregroundStyle(Color.bbSubtext)
                                Text("添加")
                                    .font(.caption2)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                        }
                        .frame(maxWidth: .infinity)
                        .aspectRatio(1, contentMode: .fit)
                        .background(
                            Color.bbBackground,
                            in: ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                        )
                        .overlay {
                            ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                                .stroke(Color.bbSeparator, lineWidth: 0.5)
                        }
                    }
                    .disabled(isPosting || isLoadingPhotos)
                    .accessibilityLabel("添加照片")
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private func loadPickedPhotos(_ items: [PhotosPickerItem]) async {
        isLoadingPhotos = true
        defer {
            isLoadingPhotos = false
            pickerItems = []
        }
        errorMessage = nil
        for item in items {
            guard photos.count < MomentMediaValidation.maxCount else { break }
            guard let raw = try? await item.loadTransferable(type: Data.self),
                  let image = UIImage(data: raw) else {
                errorMessage = "有照片没读取成功，换一张试试"
                continue
            }
            let encoded = image.jpegData(compressionQuality: 0.85) ?? raw
            photos.append(SelectedPhoto(
                data: encoded,
                uiImage: image,
                filename: "moment-\(UUID().uuidString.lowercased()).jpg"
            ))
        }
    }

    private func publish() async {
        guard canSubmit else { return }
        isPosting = true
        errorMessage = nil
        defer { isPosting = false }
        do {
            var uploadedIds: [String] = []
            for photo in photos {
                if let cachedId = uploadedAssetIds[photo.id] {
                    uploadedIds.append(cachedId)
                } else {
                    let asset = try await appState.client.uploadFile(
                        data: photo.data,
                        filename: photo.filename
                    )
                    uploadedAssetIds[photo.id] = asset.id
                    uploadedIds.append(asset.id)
                }
            }
            let created = try await appState.client.createUserMoment(
                characterId: selectedCharacterId,
                content: trimmedText,
                mediaAssetIds: uploadedIds.isEmpty ? nil : uploadedIds,
                userProfileId: appState.identity.current?.id
            )
            onCreated(created)
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            errorMessage = error.userFacingMessage
        } catch {
            errorMessage = "动态没发出去，稍后再试"
        }
    }
}
