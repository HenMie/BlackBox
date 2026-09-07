import SwiftUI
import UIKit
import DesignSystem

/// A3 备份管理页(完整闭环):备份列表 + [创建备份] / [导出数据] → 2s 轮询进度
/// → 完成 toast,导出完成后系统分享 sheet(存文件 / AirDrop)。
/// 三态:骨架 / 失败重试 / 空态("还没有备份")。
///
/// 安全决策:**不做 restore/import 的 UI**。恢复数据是用归档整体替换当前数据的
/// 破坏性操作,手机上只读展示 + 导出,恢复留在 Web 端(见 BackupStore 头注)。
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
        .accessibilityHidden(true)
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
                    Button("重试下载") { Task { await store.retryDownload() } }
                } else if job.status == "failed" {
                    BBInlineError("\(job.kind == .backup ? "备份" : "导出")没成功:\(job.errorMessage ?? "未知原因")")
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
            if store.backups.isEmpty {
                Text("还没有备份")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 12)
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
                            }
                            Spacer()
                            Text(backup.sizeHuman)
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                        .padding(.vertical, 10)
                        if backup.filename != store.backups.last?.filename {
                            BBRowDivider()
                        }
                    }
                }
            }
            BBPrimaryButton(
                "创建备份",
                isLoading: store.activeJob?.kind == .backup && store.activeJob?.isRunning == true
            ) {
                Task { await store.createBackup() }
            }
            .disabled(store.activeJob?.isRunning == true || store.isStartingJob)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 暖白卡片落在纸面上的发丝线,与 TA 气泡同一笔法(勾边与阴影二选一)。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
    }

    // MARK: - 导出

    private var exportSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("导出")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            Text("导出全部数据为 .tar.gz 归档,完成后可以存到文件或 AirDrop。")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            BBPrimaryButton(
                "导出数据",
                isLoading: store.activeJob?.kind == .export && store.activeJob?.isRunning == true
            ) {
                Task { await store.startExport() }
            }
            .disabled(store.activeJob?.isRunning == true || store.isStartingJob)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 与备份区块同一笔法的发丝线。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
    }

    /// 破坏性操作的安全提示(手机端刻意不做恢复 UI)。
    private var restoreNote: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Image(systemName: "info.circle")
                .font(.footnote)
            Text("恢复备份会整体替换当前数据,是破坏性操作,请在网页端进行。")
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
