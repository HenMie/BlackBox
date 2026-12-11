import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class BackupRecoveryTests: XCTestCase {
    private func client() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [BackupURLProtocol.self]
        return BlackBoxClient(baseURL: URL(string: "https://backup.example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(), urlSession: URLSession(configuration: configuration))
    }
    private func defaults() -> UserDefaults {
        let name = "BackupRecoveryTests.\(UUID())"
        let defaults = UserDefaults(suiteName: name)!
        defaults.removePersistentDomain(forName: name)
        return defaults
    }
    func testJobRecordsAreIsolatedAndNetworkFailurePreservesRecovery() async {
        let scenario = BackupScenario()
        BackupURLProtocol.scenario = scenario
        let defaults = defaults()
        let first = BackupStore(client: client(), ownerUserId: "a", defaults: defaults, onSessionExpired: {})
        await first.load()
        await first.createBackup()
        first.stopPolling()
        XCTAssertEqual(defaults.dictionaryRepresentation().keys.filter { $0.hasPrefix("bb.activeDataJob.") }.count, 1)
        let second = BackupStore(client: client(), ownerUserId: "b", defaults: defaults, onSessionExpired: {})
        await second.load()
        XCTAssertNil(second.activeJob)
        XCTAssertEqual(scenario.statusCalls, 0)
        scenario.failStatus = true
        await first.load()
        XCTAssertEqual(defaults.dictionaryRepresentation().keys.filter { $0.hasPrefix("bb.activeDataJob.") }.count, 1)
        XCTAssertNotNil(first.toast)
        first.stopPolling()
        second.stopPolling()
    }
    func testReenteringTheSameStoreResumesItsExistingJob() async {
        let scenario = BackupScenario()
        BackupURLProtocol.scenario = scenario
        let store = BackupStore(client: client(), ownerUserId: "a", defaults: defaults(), onSessionExpired: {})
        await store.load()
        await store.createBackup()
        store.stopPolling()
        await store.load()
        XCTAssertEqual(scenario.statusCalls, 1)
        XCTAssertEqual(store.activeJob?.status, "running")
        store.stopPolling()
    }
    func testFailedExportDownloadCanRetryTheSameCompletedJob() async {
        let scenario = BackupScenario()
        scenario.failDownload = true
        BackupURLProtocol.scenario = scenario
        let defaults = defaults()
        let store = BackupStore(client: client(), ownerUserId: "a", defaults: defaults, onSessionExpired: {})
        await store.load()
        await store.startExport()
        store.stopPolling()
        await store.load()
        XCTAssertEqual(store.activeJob?.status, "completed")
        XCTAssertNotNil(store.activeJob?.errorMessage)
        XCTAssertNil(store.exportedFileURL)
        XCTAssertEqual(defaults.dictionaryRepresentation().keys.filter { $0.hasPrefix("bb.activeDataJob.") }.count, 1)
        scenario.failDownload = false
        await store.retryDownload()
        XCTAssertNotNil(store.exportedFileURL)
        XCTAssertEqual(scenario.exportStarts, 1)
        XCTAssertTrue(defaults.dictionaryRepresentation().keys.filter { $0.hasPrefix("bb.activeDataJob.") }.isEmpty)
        store.dismissExportedFile()
        store.stopPolling()
    }

    func testCloudRestoreCompletesAndTriggersDataReplacedHook() async {
        let scenario = BackupScenario()
        BackupURLProtocol.scenario = scenario
        var dataReplacedCalls = 0
        let store = BackupStore(
            client: client(),
            ownerUserId: "a",
            defaults: defaults(),
            onDataReplaced: { dataReplacedCalls += 1 },
            onSessionExpired: {}
        )
        await store.load()
        await store.restoreBackup(filename: "backup-2026-09-06.tar.gz")
        store.stopPolling()
        await store.load()
        XCTAssertEqual(scenario.restoreStarts, 1)
        XCTAssertEqual(dataReplacedCalls, 1)
        XCTAssertNil(store.activeJob)
        store.stopPolling()
    }

    func testImportArchiveTriggersDataReplacedHook() async throws {
        let scenario = BackupScenario()
        BackupURLProtocol.scenario = scenario
        var dataReplacedCalls = 0
        let store = BackupStore(
            client: client(),
            ownerUserId: "a",
            defaults: defaults(),
            onDataReplaced: { dataReplacedCalls += 1 },
            onSessionExpired: {}
        )
        let tempFile = FileManager.default.temporaryDirectory
            .appendingPathComponent("test-import-\(UUID().uuidString).tar.gz")
        try Data([0x1f, 0x8b, 0x08, 0x00]).write(to: tempFile)
        defer { try? FileManager.default.removeItem(at: tempFile) }

        await store.importArchive(from: tempFile)
        XCTAssertEqual(scenario.importCalls, 1)
        XCTAssertEqual(dataReplacedCalls, 1)
        XCTAssertFalse(store.isImporting)
        store.stopPolling()
    }

    func testSanitizeExportFilenameAndTemporaryURLStayInsideTempDir() {
        let tempDir = FileManager.default.temporaryDirectory.standardizedFileURL.resolvingSymlinksInPath()
        let unsafeInputs: [String?] = [
            "../evil.tar.gz",
            "..\\evil.tar.gz",
            "/etc/passwd",
            "..",
            ".",
            "",
            "   \n\t  ",
            nil,
            "evil\0name.tar.gz",
            "foo/bar/..",
            "foo/ .. /evil.tar.gz",
            ".hidden.tar.gz",
        ]

        for input in unsafeInputs {
            let safeName = BackupStore.sanitizeExportFilename(input)
            XCTAssertEqual(safeName, BackupStore.defaultExportFilename, "Unsafe input \(String(describing: input)) should fall back safely")
            XCTAssertFalse(safeName.contains("/"))
            XCTAssertFalse(safeName.contains("\\"))
            XCTAssertFalse(safeName.contains(".."))

            let url = BackupStore.temporaryExportURL(suggestedFilename: input, directory: tempDir)
            XCTAssertEqual(
                url.deletingLastPathComponent().standardizedFileURL.resolvingSymlinksInPath().path,
                tempDir.path,
                "Resolved export URL must remain strictly inside temporaryDirectory for input \(String(describing: input))"
            )
            XCTAssertEqual(url.lastPathComponent, BackupStore.defaultExportFilename)
        }

        let validName = BackupStore.sanitizeExportFilename("backup-2026-09-06.tar.gz")
        XCTAssertEqual(validName, "backup-2026-09-06.tar.gz")
        let validURL = BackupStore.temporaryExportURL(suggestedFilename: "backup-2026-09-06.tar.gz", directory: tempDir)
        XCTAssertEqual(validURL.deletingLastPathComponent().standardizedFileURL.resolvingSymlinksInPath().path, tempDir.path)
        XCTAssertEqual(validURL.lastPathComponent, "backup-2026-09-06.tar.gz")

        let nestedRelative = BackupStore.sanitizeExportFilename("exports/backup-2026-09-06.tar.gz")
        XCTAssertEqual(nestedRelative, "backup-2026-09-06.tar.gz")
    }

    func testDownloadPreviousExportSanitizesTraversalFilenameAndWritesInsideTempDir() async throws {
        let scenario = BackupScenario()
        BackupURLProtocol.scenario = scenario
        let store = BackupStore(client: client(), ownerUserId: "a", defaults: defaults(), onSessionExpired: {})
        let tempDir = FileManager.default.temporaryDirectory.standardizedFileURL.resolvingSymlinksInPath()

        await store.downloadPreviousExport(jobId: "export-job", suggestedFilename: "../evil.tar.gz")
        let traversalURL = try XCTUnwrap(store.exportedFileURL)
        XCTAssertEqual(
            traversalURL.deletingLastPathComponent().standardizedFileURL.resolvingSymlinksInPath().path,
            tempDir.path
        )
        XCTAssertNotEqual(traversalURL.lastPathComponent, "evil.tar.gz")
        XCTAssertFalse(traversalURL.lastPathComponent.contains(".."))
        XCTAssertTrue(FileManager.default.fileExists(atPath: traversalURL.path))
        store.dismissExportedFile()

        await store.downloadPreviousExport(jobId: "export-job", suggestedFilename: "/etc/passwd")
        let absURL = try XCTUnwrap(store.exportedFileURL)
        XCTAssertEqual(
            absURL.deletingLastPathComponent().standardizedFileURL.resolvingSymlinksInPath().path,
            tempDir.path
        )
        XCTAssertNotEqual(absURL.lastPathComponent, "passwd")
        store.dismissExportedFile()

        await store.downloadPreviousExport(jobId: "export-job", suggestedFilename: "valid-export.tar.gz")
        let validURL = try XCTUnwrap(store.exportedFileURL)
        XCTAssertEqual(
            validURL.deletingLastPathComponent().standardizedFileURL.resolvingSymlinksInPath().path,
            tempDir.path
        )
        XCTAssertEqual(validURL.lastPathComponent, "valid-export.tar.gz")
        store.dismissExportedFile()
        store.stopPolling()
    }
}

nonisolated private final class BackupScenario: @unchecked Sendable {
    private let lock = NSLock()
    private var statusCount = 0
    private var exportCount = 0
    private var restoreCount = 0
    private var importCount = 0
    private var statusFailure = false
    private var downloadFailure = false
    var failStatus: Bool {
        get { lock.withLock { statusFailure } }
        set { lock.withLock { statusFailure = newValue } }
    }
    var failDownload: Bool {
        get { lock.withLock { downloadFailure } }
        set { lock.withLock { downloadFailure = newValue } }
    }
    var statusCalls: Int { lock.withLock { statusCount } }
    var exportStarts: Int { lock.withLock { exportCount } }
    var restoreStarts: Int { lock.withLock { restoreCount } }
    var importCalls: Int { lock.withLock { importCount } }
    func response(_ request: URLRequest) -> (Int, String, Data) {
        lock.withLock {
            let path = request.url!.path
            var code = 200
            var json: String
            if path.hasSuffix("/backups") { json = #"{"backups":[]}"# }
            else if path.hasSuffix("/exports") { json = #"{"exports":[]}"# }
            else if path.hasSuffix("/backup") { json = #"{"job_id":"backup-job","status":"pending","message":"started","target_date":"2026-09-06"}"# }
            else if path.hasSuffix("/restore") {
                restoreCount += 1
                json = #"{"job_id":"restore-job","status":"pending","message":"started"}"#
            } else if path.hasSuffix("/import") {
                importCount += 1
                json = #"{"job_id":"import-job","status":"completed","message":"imported"}"#
            } else if path.hasSuffix("/export") {
                exportCount += 1
                json = #"{"job_id":"export-job","status":"pending","message":"started"}"#
            } else if path.hasSuffix("/download") {
                if !downloadFailure { return (200, "application/gzip", Data([0x1f,0x8b,0])) }
                code = 503
                json = #"{"code":"unavailable","message":"download unavailable","retryable":true}"#
            } else {
                statusCount += 1
                if statusFailure {
                    code = 503
                    json = #"{"code":"unavailable","message":"status unavailable","retryable":true}"#
                } else {
                    let kind = path.contains("export-job") ? "export"
                        : (path.contains("restore-job") ? "restore" : "backup")
                    let status = (kind == "export" || kind == "restore") ? "completed" : "running"
                    json = "{\"id\":\"\(kind)-job\",\"job_type\":\"\(kind)\",\"status\":\"\(status)\",\"created_at\":\"2026-09-06\",\"updated_at\":\"2026-09-06\"}"
                }
            }
            return (code, "application/json", Data(json.utf8))
        }
    }
}

nonisolated private final class BackupURLProtocol: URLProtocol {
    nonisolated(unsafe) static var scenario: BackupScenario?
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let (code, mime, data) = Self.scenario!.response(request)
        client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: code, httpVersion: nil, headerFields: ["Content-Type":mime])!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: data)
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
