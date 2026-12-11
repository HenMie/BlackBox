import Foundation
import Networking
import DesignSystem

/// A3 数据备份、导出、云端恢复与本机归档导入的数据层（完整自助闭环）。
///
/// 轮询生命周期：进行中的 job（id + 类型）持久化到 UserDefaults，
/// 离开页面再进来时若 job 仍未完结则继续轮询；页面消失停轮询（job 在服务端继续跑）。
/// 恢复或导入完成后回调 `onDataReplaced`，清空本机 SwiftData 缓存并刷新账号状态。
@Observable
@MainActor
final class BackupStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    /// 在飞 / 未完结的异步 job（备份、导出或云端恢复）。
    struct ActiveJob: Equatable {
        enum Kind: String, Codable {
            case backup
            case export
            case restore
        }

        let id: String
        let kind: Kind
        /// pending / running / completed / failed。
        var status: String
        /// failed 时的原因（行内展示）。
        var errorMessage: String?

        var isRunning: Bool { status == "pending" || status == "running" }
    }

    static let defaultExportFilename = "blackbox-backup.tar.gz"
    private static let maxImportBytes = 500 << 20

    private enum ArchiveReadError: Error {
        case tooLarge
        case empty
    }

    private let client: BlackBoxClient
    private let defaults: UserDefaults
    private let onSessionExpired: () -> Void
    private let onDataReplaced: (() async -> Void)?
    private let persistedJobKey: String
    private let timeZone: TimeZone
    private var lifecycle = 0
    private var isVisible = false
    private(set) var isStartingJob = false
    private(set) var isImporting = false
    private(set) var downloadingExportJobId: String?
    private var isFinalizing = false
    private var hasShownPollError = false

    private(set) var phase: Phase = .loading
    private(set) var backups: [Components.Schemas.BackupInfoContract] = []
    private(set) var exports: [Components.Schemas.ExportHistoryRecordContract] = []
    private(set) var activeJob: ActiveJob?
    /// 导出完成并下载落盘后的临时文件 URL（视图据此弹出系统分享 sheet）。
    private(set) var exportedFileURL: URL?
    var toast: BBToastMessage?

    private var pollTask: Task<Void, Never>?

    var isBusy: Bool {
        activeJob?.isRunning == true || isStartingJob || isImporting || isFinalizing
    }

    init(
        client: BlackBoxClient,
        ownerUserId: String,
        timeZone: TimeZone = .current,
        defaults: UserDefaults = .standard,
        onDataReplaced: (() async -> Void)? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.persistedJobKey = "bb.activeDataJob.\(ServerIdentity.storageKey(for: client.baseURL)).\(ownerUserId)"
        self.timeZone = timeZone
        self.defaults = defaults
        self.onDataReplaced = onDataReplaced
        self.onSessionExpired = onSessionExpired
    }

    // MARK: - 加载

    func load() async {
        isVisible = true
        let generation = lifecycle
        do {
            let loaded = try await client.listBackups()
            guard generation == lifecycle else { return }
            backups = loaded
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
            return
        } catch {
            phase = backups.isEmpty ? .failed : .loaded
        }
        guard generation == lifecycle else { return }
        if let history = try? await client.listExportHistory(), generation == lifecycle {
            exports = history
        }
        guard generation == lifecycle else { return }
        await resumeUnfinishedJobIfNeeded()
    }

    /// 进入页面：上次离开时未完结的 job 继续轮询（已完结的补收尾）。
    private func resumeUnfinishedJobIfNeeded() async {
        do {
            guard let stored = try activeJob ?? loadPersistedJob() else { return }
            let generation = lifecycle
            let status = try await client.dataJobStatus(jobId: stored.id)
            guard generation == lifecycle, isVisible else { return }
            activeJob = ActiveJob(
                id: stored.id,
                kind: stored.kind,
                status: status.status,
                errorMessage: status.errorMessage
            )
            if status.status == "completed" {
                await finalizeCompletedJob()
            } else if status.status == "failed" {
                clearPersistedJob()
            } else {
                startPolling()
            }
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("任务状态暂时无法确认，请下拉刷新重试", isError: true)
        }
    }

    // MARK: - 创建备份

    func createBackup() async {
        guard !isBusy else { return }
        isStartingJob = true
        defer { isStartingJob = false }
        do {
            let response = try await client.startBackup(targetDate: CalendarStore.dateString(for: .now, timeZone: timeZone))
            activeJob = ActiveJob(id: response.jobId, kind: .backup, status: response.status)
            persistJob()
            startPolling()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let APIError.http(statusCode, _, _, _) where statusCode == 409 {
            toast = BBToastMessage("已有任务正在进行，请等它结束再试", isError: true)
        } catch {
            toast = BBToastMessage("备份没启动成功，稍后再试", isError: true)
        }
    }

    // MARK: - 云端恢复

    func restoreBackup(filename: String) async {
        guard !isBusy else { return }
        isStartingJob = true
        defer { isStartingJob = false }
        do {
            let response = try await client.restoreBackup(filename: filename)
            activeJob = ActiveJob(id: response.jobId, kind: .restore, status: response.status)
            persistJob()
            startPolling()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let APIError.http(statusCode, _, _, _) where statusCode == 409 {
            toast = BBToastMessage("已有恢复或数据任务正在进行，请稍后再试", isError: true)
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
        } catch {
            toast = BBToastMessage("恢复没启动成功，稍后再试", isError: true)
        }
    }

    // MARK: - 导出 + 分享 + 历史重新下载

    func startExport() async {
        guard !isBusy else { return }
        isStartingJob = true
        defer { isStartingJob = false }
        exportedFileURL = nil
        do {
            let response = try await client.startExport()
            activeJob = ActiveJob(id: response.jobId, kind: .export, status: response.status)
            persistJob()
            startPolling()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let APIError.http(statusCode, _, _, _) where statusCode == 409 {
            toast = BBToastMessage("已有任务正在进行，请等它结束再试", isError: true)
        } catch {
            toast = BBToastMessage("导出没启动成功，稍后再试", isError: true)
        }
    }

    func downloadPreviousExport(jobId: String, suggestedFilename: String?) async {
        guard downloadingExportJobId == nil else { return }
        downloadingExportJobId = jobId
        defer { downloadingExportJobId = nil }
        do {
            let data = try await client.downloadExport(jobId: jobId)
            let fallbackName = "黑匣子备份-\(CalendarStore.dateString(for: .now, timeZone: timeZone)).tar.gz"
            let url = Self.temporaryExportURL(suggestedFilename: suggestedFilename, fallback: fallbackName)
            try await Self.writeExportData(data, to: url)
            exportedFileURL = url
            toast = BBToastMessage("导出文件已就绪，可以保存或分享了")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
        } catch {
            toast = BBToastMessage("导出文件下载失败，请稍后再试", isError: true)
        }
    }

    // MARK: - 本机归档覆盖导入

    func importArchive(from fileURL: URL) async {
        guard !isBusy else { return }
        isImporting = true
        defer { isImporting = false }

        let filename = fileURL.lastPathComponent
        let lowerName = filename.lowercased()
        guard lowerName.hasSuffix(".tar.gz") || lowerName.hasSuffix(".tgz") else {
            toast = BBToastMessage("请选择 .tar.gz 或 .tgz 格式的黑匣子备份文件", isError: true)
            return
        }

        do {
            let data = try await Self.readArchiveData(from: fileURL, maxBytes: Self.maxImportBytes)
            _ = try await client.importDataArchive(data: data, filename: filename, mode: "replace")
            await onDataReplaced?()
            await refreshListsSilently()
            toast = BBToastMessage("数据已导入完成")
        } catch ArchiveReadError.tooLarge {
            toast = BBToastMessage("备份文件超过 500MB 上限，无法导入", isError: true)
        } catch ArchiveReadError.empty {
            toast = BBToastMessage("备份文件为空，无法导入", isError: true)
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
        } catch {
            toast = BBToastMessage("导入没成功，请检查文件是否完整后重试", isError: true)
        }
    }

    static func sanitizeExportFilename(
        _ suggestedFilename: String?,
        fallback: String = defaultExportFilename
    ) -> String {
        let safeFallback = sanitizeSingleFilename(fallback) ?? defaultExportFilename
        guard let suggestedFilename else { return safeFallback }
        return sanitizeSingleFilename(suggestedFilename) ?? safeFallback
    }

    static func temporaryExportURL(
        suggestedFilename: String?,
        fallback: String = defaultExportFilename,
        directory: URL = FileManager.default.temporaryDirectory
    ) -> URL {
        let baseDir = directory.standardizedFileURL.resolvingSymlinksInPath()
        let safeName = sanitizeExportFilename(suggestedFilename, fallback: fallback)
        let candidate = baseDir.appendingPathComponent(safeName, isDirectory: false).standardizedFileURL
        if candidate.deletingLastPathComponent().standardizedFileURL.path == baseDir.path {
            return candidate
        }
        let safeFallback = sanitizeSingleFilename(fallback) ?? defaultExportFilename
        return baseDir.appendingPathComponent(safeFallback, isDirectory: false).standardizedFileURL
    }

    private static func sanitizeSingleFilename(_ raw: String) -> String? {
        guard !raw.contains("\0") else { return nil }
        let withoutControls = String(raw.unicodeScalars.filter { !CharacterSet.controlCharacters.contains($0) })
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !withoutControls.isEmpty else { return nil }
        let normalized = withoutControls.replacingOccurrences(of: "\\", with: "/")
        guard !normalized.hasPrefix("/"), !normalized.hasSuffix("/") else { return nil }
        let components = normalized
            .split(separator: "/", omittingEmptySubsequences: false)
            .map { String($0).trimmingCharacters(in: .whitespacesAndNewlines) }
        guard !components.contains("..") else { return nil }
        guard let basename = components.last else { return nil }
        guard !basename.isEmpty,
              basename != ".",
              basename != "..",
              !basename.contains(".."),
              !basename.contains("/"),
              !basename.contains("\\"),
              !basename.hasPrefix(".") else {
            return nil
        }
        return basename
    }

    private nonisolated static func writeExportData(_ data: Data, to url: URL) async throws {
        try await Task.detached(priority: .userInitiated) {
            try data.write(to: url, options: .atomic)
        }.value
    }

    private nonisolated static func readArchiveData(from fileURL: URL, maxBytes: Int) async throws -> Data {
        try await Task.detached(priority: .userInitiated) {
            let didAccess = fileURL.startAccessingSecurityScopedResource()
            defer {
                if didAccess {
                    fileURL.stopAccessingSecurityScopedResource()
                }
            }
            let values = try fileURL.resourceValues(forKeys: [.fileSizeKey])
            if let fileSize = values.fileSize, fileSize > maxBytes {
                throw ArchiveReadError.tooLarge
            }
            let data = try Data(contentsOf: fileURL)
            if data.count > maxBytes {
                throw ArchiveReadError.tooLarge
            }
            guard !data.isEmpty else {
                throw ArchiveReadError.empty
            }
            return data
        }.value
    }

    // MARK: - 轮询（2s，页面消失停）

    private func startPolling() {
        guard isVisible else { return }
        hasShownPollError = false
        pollTask?.cancel()
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(2))
                guard let self, !Task.isCancelled else { return }
                await self.pollOnce()
                if self.activeJob?.isRunning != true { return }
            }
        }
    }

    /// 页面消失：停轮询（任务在服务端继续运行，下次进入接着追踪）。
    func stopPolling() {
        isVisible = false
        lifecycle &+= 1
        pollTask?.cancel()
        pollTask = nil
    }

    private func pollOnce() async {
        guard var job = activeJob else { return }
        let generation = lifecycle
        do {
            let status = try await client.dataJobStatus(jobId: job.id)
            guard generation == lifecycle, isVisible, activeJob?.id == job.id else { return }
            hasShownPollError = false
            job.status = status.status
            job.errorMessage = status.errorMessage
            activeJob = job
            if status.status == "completed" {
                await finalizeCompletedJob()
            } else if status.status == "failed" {
                clearPersistedJob()
            }
        } catch APIError.unauthenticated {
            stopPolling()
            onSessionExpired()
        } catch {
            guard generation == lifecycle else { return }
            if !hasShownPollError {
                hasShownPollError = true
                toast = BBToastMessage("暂时无法更新进度，正在继续重试", isError: true)
            }
        }
    }

    /// completed 收尾：备份 → toast + 刷新列表；恢复 → 清本地缓存 + 刷新；导出 → 下载落盘 → 弹分享。
    private func finalizeCompletedJob() async {
        guard let job = activeJob, !isFinalizing else { return }
        isFinalizing = true
        defer { isFinalizing = false }
        switch job.kind {
        case .backup:
            clearPersistedJob()
            activeJob = nil
            toast = BBToastMessage("备份已完成")
            do {
                backups = try await client.listBackups()
            } catch APIError.unauthenticated {
                onSessionExpired()
            } catch {
                toast = BBToastMessage("备份已完成，列表刷新失败，请重新加载", isError: true)
            }
        case .restore:
            clearPersistedJob()
            activeJob = nil
            await onDataReplaced?()
            await refreshListsSilently()
            toast = BBToastMessage("数据已从备份恢复完成")
        case .export:
            do {
                let data = try await client.downloadExport(jobId: job.id)
                let dateStamp = CalendarStore.dateString(for: .now, timeZone: timeZone)
                let fallbackName = "黑匣子备份-\(dateStamp).tar.gz"
                let url = Self.temporaryExportURL(suggestedFilename: nil, fallback: fallbackName)
                try await Self.writeExportData(data, to: url)
                clearPersistedJob()
                exportedFileURL = url
                activeJob = nil
                toast = BBToastMessage("导出完成，可以保存或分享了")
                if let history = try? await client.listExportHistory() {
                    exports = history
                }
            } catch APIError.unauthenticated {
                activeJob = nil
                onSessionExpired()
            } catch {
                activeJob = ActiveJob(
                    id: job.id, kind: .export, status: "completed",
                    errorMessage: "导出已完成，但文件下载失败，请重试下载"
                )
                toast = BBToastMessage("导出文件下载失败，请重试下载", isError: true)
            }
        }
    }

    private func refreshListsSilently() async {
        if let loadedBackups = try? await client.listBackups() {
            backups = loadedBackups
        }
        if let loadedExports = try? await client.listExportHistory() {
            exports = loadedExports
        }
    }

    // MARK: - job 持久化（跨页面进出续追）

    private struct PersistedJob: Codable {
        let id: String
        let kind: ActiveJob.Kind
    }

    private func persistJob() {
        guard let activeJob else { return }
        if let data = try? JSONEncoder().encode(PersistedJob(id: activeJob.id, kind: activeJob.kind)) {
            defaults.set(data, forKey: persistedJobKey)
        }
    }

    private func loadPersistedJob() throws -> ActiveJob? {
        guard let data = defaults.data(forKey: persistedJobKey) else { return nil }
        let stored = try JSONDecoder().decode(PersistedJob.self, from: data)
        return ActiveJob(id: stored.id, kind: stored.kind, status: "pending")
    }

    private func clearPersistedJob() { defaults.removeObject(forKey: persistedJobKey) }

    func retryDownload() async { await finalizeCompletedJob() }

    func dismissExportedFile() {
        guard let url = exportedFileURL else { return }
        exportedFileURL = nil
        try? FileManager.default.removeItem(at: url)
    }
}
