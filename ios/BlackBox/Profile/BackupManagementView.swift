import SwiftUI
import UIKit
import UniformTypeIdentifiers
import Networking
import DesignSystem

/// 数据备份页：服务端快照备份与恢复、全量导出与历史重新下载、本机归档导入。
/// 恢复与覆盖导入均采用两步确认，完成后自动清理本机缓存并同步账号状态。
struct BackupManagementView: View {
    @State private var store: BackupStore
    @State private var restoreStep1Target: Components.Schemas.BackupInfoContract?
    @State private var restoreStep2Target: Components.Schemas.BackupInfoContract?
    @State private var showArchivePicker = false
    @State private var importStep1URL: URL?
    @State private var importStep2URL: URL?

    init(store: BackupStore) {
        _store = State(initialValue: store)
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("数据备份")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .task { await store.load() }
            .refreshable { await store.load() }
            .onDisappear { store.stopPolling() }
            .sheet(item: Binding(
                get: { store.exportedFileURL.map(SharedFile.init) },
                set: { if $0 == nil { store.dismissExportedFile() } }
            )) { file in
                ShareSheet(items: [file.url])
            }
            .fileImporter(
                isPresented: $showArchivePicker,
                allowedContentTypes: Self.importContentTypes,
                allowsMultipleSelection: false
            ) { result in
                switch result {
                case let .success(urls):
                    if let first = urls.first {
                        importStep1URL = first
                    }
                case let .failure(error):
                    if (error as NSError).code != NSUserCancelledError {
                        store.toast = BBToastMessage("无法打开所选文件，请重试", isError: true)
                    }
                }
            }
            // 云端恢复：第一步确认
            .alert(
                "从备份恢复数据？",
                isPresented: Binding(
                    get: { restoreStep1Target != nil },
                    set: { if !$0 { restoreStep1Target = nil } }
                ),
                presenting: restoreStep1Target
            ) { backup in
                Button("继续恢复", role: .destructive) {
                    restoreStep1Target = nil
                    restoreStep2Target = backup
                }
                Button("取消", role: .cancel) { restoreStep1Target = nil }
            } message: { backup in
                Text("将使用 \(backup.date) 的备份覆盖当前账号的全部对话、伙伴、日记、动态、记忆与身份资料。")
            }
            // 云端恢复：第二步最终确认
            .alert(
                "最后确认：覆盖当前数据",
                isPresented: Binding(
                    get: { restoreStep2Target != nil },
                    set: { if !$0 { restoreStep2Target = nil } }
                ),
                presenting: restoreStep2Target
            ) { backup in
                Button("确认覆盖恢复", role: .destructive) {
                    let filename = backup.filename
                    restoreStep2Target = nil
                    Task { await store.restoreBackup(filename: filename) }
                }
                Button("取消", role: .cancel) { restoreStep2Target = nil }
            } message: { backup in
                Text("恢复开始后当前未备份的数据将被永久替换，无法撤销。确定从「\(backup.filename)」恢复吗？")
            }
            // 本机导入：第一步确认
            .alert(
                "从本机归档导入数据？",
                isPresented: Binding(
                    get: { importStep1URL != nil },
                    set: { if !$0 { importStep1URL = nil } }
                ),
                presenting: importStep1URL
            ) { fileURL in
                Button("继续导入", role: .destructive) {
                    importStep1URL = nil
                    importStep2URL = fileURL
                }
                Button("取消", role: .cancel) { importStep1URL = nil }
            } message: { fileURL in
                Text("将上传「\(fileURL.lastPathComponent)」并用其中的数据整体替换当前账号的所有数据。")
            }
            // 本机导入：第二步最终确认
            .alert(
                "最后确认：覆盖导入归档",
                isPresented: Binding(
                    get: { importStep2URL != nil },
                    set: { if !$0 { importStep2URL = nil } }
                ),
                presenting: importStep2URL
            ) { fileURL in
                Button("确认覆盖导入", role: .destructive) {
                    let url = fileURL
                    importStep2URL = nil
                    Task { await store.importArchive(from: url) }
                }
                Button("取消", role: .cancel) { importStep2URL = nil }
            } message: { _ in
                Text("导入会永久覆盖当前账号的全部对话、伙伴、记忆与设置，操作不可撤销。")
            }
            .bbToast(Binding(
                get: { store.toast },
                set: { store.toast = $0 }
            ))
    }

    private static var importContentTypes: [UTType] {
        var types: [UTType] = [.gzip, .archive, .data]
        if let tgz = UTType(filenameExtension: "tgz") {
            types.append(tgz)
        }
        return types
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            skeleton
        case .failed:
            BBEmptyState(
                title: "没加载出来",
                message: "稍后再试",
                actionTitle: "重试"
            ) { Task { await store.load() } }
        case .loaded:
            loaded
        }
    }

    private var skeleton: some View {
        VStack(spacing: 12) {
            ForEach(0 ..< 3, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 64)
            }
            Spacer()
        }
        .padding(.horizontal, 16)
        .padding(.top, 20)
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载备份记录")
    }

    private var loaded: some View {
        ScrollView {
            VStack(spacing: 20) {
                jobStatusCard
                backupSection
                exportSection
                importSection
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
    }

    // MARK: - 进行中的 job

    @ViewBuilder
    private var jobStatusCard: some View {
        if store.isImporting {
            HStack(spacing: 10) {
                ProgressView().controlSize(.small)
                Text("正在上传并导入归档，请保持应用在前台…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .bbCardSurface(cornerRadius: 14)
        } else if let job = store.activeJob {
            VStack(alignment: .leading, spacing: 8) {
                if job.isRunning {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text(runningLabel(for: job.kind))
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                } else if job.kind == .export, job.status == "completed", let error = job.errorMessage {
                    BBInlineError(error)
                    Button {
                        Task { await store.retryDownload() }
                    } label: {
                        Text("重试下载")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbAccent)
                            .frame(minHeight: 44, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                } else if job.status == "failed" {
                    BBInlineError("\(kindTitle(for: job.kind))没成功：\(job.errorMessage ?? "请稍后再试")")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func runningLabel(for kind: BackupStore.ActiveJob.Kind) -> String {
        switch kind {
        case .backup: "正在备份…"
        case .export: "正在导出…"
        case .restore: "正在恢复数据，恢复期间请勿进行写入操作…"
        }
    }

    private func kindTitle(for kind: BackupStore.ActiveJob.Kind) -> String {
        switch kind {
        case .backup: "备份"
        case .export: "导出"
        case .restore: "恢复"
        }
    }

    // MARK: - 备份列表与云端恢复

    private var backupSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("云端备份")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)
            Text("在服务器保存快照，可随时一键覆盖恢复")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            if store.backups.isEmpty {
                Text("还没有备份")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 8)
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(store.backups, id: \.filename) { backup in
                        HStack(spacing: 10) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(backup.date)
                                    .font(.bbMessage)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbInk)
                                Text("\(backup.sizeHuman) · \(backup.filename)")
                                    .font(.bbCaption)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(1)
                                    .truncationMode(.middle)
                            }
                            Spacer(minLength: 8)
                            Button {
                                restoreStep1Target = backup
                            } label: {
                                Text("恢复")
                                    .font(.bbCaption.weight(.medium))
                                    .foregroundStyle(store.isBusy ? Color.bbSubtext : Color.bbAccent)
                                    .padding(.horizontal, 12)
                                    .frame(minHeight: 44)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .disabled(store.isBusy)
                            .accessibilityLabel("从 \(backup.date) 的备份恢复")
                        }
                        .padding(.vertical, 6)
                        if backup.filename != store.backups.last?.filename {
                            Divider()
                                .overlay(Color.bbSeparator)
                        }
                    }
                }
            }
            BBPrimaryButton(
                "立即备份",
                isLoading: store.activeJob?.kind == .backup && store.activeJob?.isRunning == true,
                isDisabled: store.isBusy
            ) {
                Task { await store.createBackup() }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    // MARK: - 导出与导出历史

    private var exportSection: some View {
        let isExportLoading = store.activeJob?.kind == .export && store.activeJob?.isRunning == true
        let isExportDisabled = store.isBusy
        let showsDisabledSurface = isExportDisabled && !isExportLoading

        return VStack(alignment: .leading, spacing: 10) {
            Text("导出")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)
            Text("打包全部数据保存为 .tar.gz 到本机或隔空投送")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            Button {
                Task { await store.startExport() }
            } label: {
                ZStack {
                    Text("导出到本机")
                        .font(.headline)
                        .multilineTextAlignment(.center)
                        .fixedSize(horizontal: false, vertical: true)
                        .opacity(isExportLoading ? 0 : 1)
                    if isExportLoading {
                        ProgressView()
                            .tint(Color.bbAccent)
                    }
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 12)
                .frame(maxWidth: .infinity, minHeight: 48)
                .foregroundStyle(showsDisabledSurface ? Color.bbSubtext : Color.bbAccent)
                .background(showsDisabledSurface ? Color.bbSeparator.opacity(0.4) : Color.bbBackground, in: Capsule())
                .overlay {
                    Capsule()
                        .strokeBorder(showsDisabledSurface ? Color.bbSeparator : Color.bbAccent, lineWidth: 1)
                }
            }
            .buttonStyle(.plain)
            .disabled(isExportDisabled || isExportLoading)
            .accessibilityLabel("导出到本机")
            .accessibilityHint(isExportLoading ? "正在导出" : "")

            if !store.exports.isEmpty {
                Divider()
                    .overlay(Color.bbSeparator)
                    .padding(.top, 4)
                Text("最近导出")
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbSubtext)
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(store.exports.prefix(5), id: \.jobId) { item in
                        exportHistoryRow(item)
                        if item.jobId != store.exports.prefix(5).last?.jobId {
                            Divider()
                                .overlay(Color.bbSeparator)
                        }
                    }
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private func exportHistoryRow(_ item: Components.Schemas.ExportHistoryRecordContract) -> some View {
        let isDownloadingThis = store.downloadingExportJobId == item.jobId
        return HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.filename ?? "导出记录")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbInk)
                    .lineLimit(1)
                    .truncationMode(.middle)
                HStack(spacing: 6) {
                    Text(exportStatusLabel(item.status))
                    if let bytes = item.sizeBytes, bytes > 0 {
                        Text("· \(ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file))")
                    }
                }
                .font(.caption2)
                .monospacedDigit()
                .foregroundStyle(item.status == "failed" ? Color.bbDanger : Color.bbSubtext)
            }
            Spacer(minLength: 8)
            if item.downloadReady {
                Button {
                    Task {
                        await store.downloadPreviousExport(
                            jobId: item.jobId,
                            suggestedFilename: item.filename
                        )
                    }
                } label: {
                    if isDownloadingThis {
                        ProgressView().controlSize(.small)
                            .frame(minWidth: 44, minHeight: 44)
                    } else {
                        Label("下载", systemImage: "square.and.arrow.down")
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                            .padding(.horizontal, 8)
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                }
                .buttonStyle(.plain)
                .disabled(store.downloadingExportJobId != nil)
            }
        }
        .padding(.vertical, 4)
    }

    private func exportStatusLabel(_ status: String) -> String {
        switch status {
        case "completed": "已完成"
        case "pending", "running": "处理中"
        case "failed": "失败"
        default: status
        }
    }

    // MARK: - 从本机归档导入

    private var importSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("从本机导入")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)
            Text("选择之前导出的 .tar.gz 归档文件，覆盖恢复当前账号的全部数据")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            Button {
                showArchivePicker = true
            } label: {
                HStack(spacing: 8) {
                    Image(systemName: "square.and.arrow.up")
                        .accessibilityHidden(true)
                    Text(store.isImporting ? "正在导入…" : "选择备份文件导入")
                        .font(.headline)
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 12)
                .frame(maxWidth: .infinity, minHeight: 48)
                .foregroundStyle(store.isBusy ? Color.bbSubtext : Color.bbInk)
                .background(Color.bbBackground, in: Capsule())
                .overlay {
                    Capsule()
                        .strokeBorder(Color.bbSeparator, lineWidth: 1)
                }
            }
            .buttonStyle(.plain)
            .disabled(store.isBusy)
            .accessibilityLabel("选择备份文件导入")
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }
}

/// 系统分享 sheet（存文件 / AirDrop / 拷贝到别的 app）。
private struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}

/// sheet item 化包装（URL 本身 Identifiable 语义不够稳）。
private struct SharedFile: Identifiable {
    let url: URL
    var id: String { url.absoluteString }
}

#Preview("浅色") {
    NavigationStack {
        BackupManagementView(store: BackupStore(
            client: AppState().client, ownerUserId: "preview",
            onSessionExpired: {}
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        BackupManagementView(store: BackupStore(
            client: AppState().client, ownerUserId: "preview",
            onSessionExpired: {}
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.dark)
}
