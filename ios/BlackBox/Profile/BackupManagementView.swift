import SwiftUI
import UIKit
import DesignSystem

/// 数据备份页：备份列表 + 单主按钮「立即备份」/ 次级描边按钮「导出到本机」→ 2s 轮询进度
/// → 完成提示，导出完成后系统分享 sheet（存文件 / 隔空投送）。
/// 安全决策：手机端不做破坏性恢复 UI，如需恢复请联系服务器管理员。
struct BackupManagementView: View {
    @State private var store: BackupStore

    init(store: BackupStore) {
        _store = State(initialValue: store)
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("数据备份")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .task { await store.load() }
            .refreshable { await store.load() }
            // 页面消失停轮询;job 在服务端继续跑,下次进来接着追。
            .onDisappear { store.stopPolling() }
            .sheet(item: Binding(
                get: { store.exportedFileURL.map(SharedFile.init) },
                set: { if $0 == nil { store.dismissExportedFile() } }
            )) { file in
                ShareSheet(items: [file.url])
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
            ForEach(0 ..< 2, id: \.self) { _ in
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
                restoreNote
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
    }

    // MARK: - 进行中的 job

    @ViewBuilder
    private var jobStatusCard: some View {
        if let job = store.activeJob {
            VStack(alignment: .leading, spacing: 8) {
                if job.isRunning {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text(job.kind == .backup ? "正在备份…" : "正在导出…")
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
                    BBInlineError("\(job.kind == .backup ? "备份" : "导出")没成功：\(job.errorMessage ?? "请稍后再试")")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - 备份列表

    private var backupSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("备份")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)
            Text("在服务器保存一份快照")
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
                        HStack {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(backup.date)
                                    .font(.bbMessage)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbInk)
                                Text(backup.filename)
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(1)
                                    .truncationMode(.middle)
                            }
                            Spacer(minLength: 8)
                            Text(backup.sizeHuman)
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                        .padding(.vertical, 10)
                        .accessibilityElement(children: .combine)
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
                isDisabled: store.activeJob?.isRunning == true || store.isStartingJob
            ) {
                Task { await store.createBackup() }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    // MARK: - 导出

    private var exportSection: some View {
        let isExportLoading = store.activeJob?.kind == .export && store.activeJob?.isRunning == true
        let isExportDisabled = store.activeJob?.isRunning == true || store.isStartingJob
        let showsDisabledSurface = isExportDisabled && !isExportLoading

        return VStack(alignment: .leading, spacing: 10) {
            Text("导出")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)
            Text("打包全部数据保存到本机或隔空投送")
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
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    /// 恢复说明（手机端刻意不做破坏性恢复 UI）。
    private var restoreNote: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Image(systemName: "info.circle")
                .font(.footnote)
                .accessibilityHidden(true)
            Text("备份已保存在服务器；如需从备份恢复数据，请联系服务器管理员处理。")
                .font(.bbCaption)
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(Color.bbSubtext)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// 系统分享 sheet(存文件 / AirDrop / 拷贝到别的 app)。
private struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}

/// sheet item 化包装(URL 本身 Identifiable 语义不够稳)。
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
