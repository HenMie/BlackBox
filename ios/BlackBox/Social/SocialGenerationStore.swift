import Foundation
import Networking
import Persistence
import SwiftData

struct SocialGenerationScope: Codable, Equatable {
    let server: String
    let userId: String
    let characterId: String
    let kind: Components.Schemas.SocialTaskKind

    var key: String {
        [server, userId, characterId, kind.rawValue]
            .map { Data($0.utf8).base64EncodedString() }.joined(separator: ".")
    }
}

struct SocialGenerationIntent: Codable, Equatable, Identifiable {
    let id: String
    let scope: SocialGenerationScope
    let targetDate: String?
    let createdAt: Date
    var task: Components.Schemas.SocialGenerationTask?
}

@MainActor
protocol SocialGenerationPersisting {
    func load(scope: SocialGenerationScope) throws -> [SocialGenerationIntent]
    func save(_ intent: SocialGenerationIntent) throws
}

@MainActor
final class SwiftDataSocialGenerationIntents: SocialGenerationPersisting {
    private let container: ModelContainer
    init(container: ModelContainer) { self.container = container }

    func load(scope: SocialGenerationScope) throws -> [SocialGenerationIntent] {
        let context = ModelContext(container)
        let key = scope.key
        return try context.fetch(FetchDescriptor<CachedSocialGenerationIntent>(predicate: #Predicate { $0.scopeKey == key })).map { row in
            let intent = try JSONDecoder().decode(SocialGenerationIntent.self, from: row.payload)
            guard intent.scope == scope, row.id == scope.key + "." + intent.id else { throw CocoaError(.coderReadCorrupt) }
            return intent
        }
    }

    func save(_ intent: SocialGenerationIntent) throws {
        let context = ModelContext(container)
        context.autosaveEnabled = false
        let key = intent.scope.key + "." + intent.id
        let data = try JSONEncoder().encode(intent)
        if let row = try context.fetch(FetchDescriptor<CachedSocialGenerationIntent>(predicate: #Predicate { $0.id == key })).first {
            row.payload = data
        } else {
            context.insert(CachedSocialGenerationIntent(id: key, scopeKey: intent.scope.key, payload: data))
        }
        do { try context.save() }
        catch { context.rollback(); throw error }
    }
}

protocol SocialGenerationClient: Sendable {
    func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse
    func generateDiary(characterId: String, date: String, idempotencyKey: String) async throws -> Components.Schemas.SocialGenerationTask
    func generateMoment(characterId: String, triggerType: String, idempotencyKey: String) async throws -> Components.Schemas.SocialGenerationTask
    func socialTasks(characterId: String?, kind: Components.Schemas.SocialTaskKind?, cursor: String?) async throws -> Components.Schemas.SocialTaskPage
    func socialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask
    func retrySocialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask
}

extension BlackBoxClient: SocialGenerationClient {}

/// 社交写作任务（日记 / 动态）面向用户的统一错误文案映射。
enum SocialTaskCopy {
    static func errorMessage(message: String?, code: String?) -> String {
        switch code {
        case "provider_result_unknown":
            return "结果暂未确认，稍后刷新看看"
        case "task_model_unavailable", "task_model_configuration_failed":
            return "当前模型暂时不可用，请去设置里重新选择后再试。"
        case "provider_http_error":
            return "服务暂时开小差了，请稍后再试。"
        default:
            guard let message else { return "这次没写出来，稍后再试" }
            let trimmed = message.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty
                || trimmed.localizedCaseInsensitiveContains("provider request")
                || trimmed.hasPrefix("HTTP ") {
                return "服务暂时开小差了，请稍后再试。"
            }
            return trimmed
        }
    }
}

@Observable
@MainActor
final class SocialGenerationStore {
    let scope: SocialGenerationScope
    private let client: any SocialGenerationClient
    private let persistence: any SocialGenerationPersisting
    private let onSessionExpired: () -> Void
    private var intents: [SocialGenerationIntent] = []
    private var remoteTasks: [String: Components.Schemas.SocialGenerationTask] = [:]
    private var generation = 0
    private var nextCursor: String?
    private(set) var isLoaded = false
    private(set) var isSubmitting = false
    private(set) var isLoadingMore = false
    private(set) var hasMore = false
    private(set) var errorMessage: String?
    private(set) var storageError: String?
    private(set) var revision = 0
    private(set) var openedDiary: DiaryEntrySummary?

    var pending: [SocialGenerationIntent] { intents.filter { $0.task == nil }.sorted { $0.createdAt > $1.createdAt } }
    var tasks: [Components.Schemas.SocialGenerationTask] {
        var values = Dictionary(intents.compactMap(\.task).map { ($0.id, $0) }, uniquingKeysWith: { a, b in a.updatedAt > b.updatedAt ? a : b })
        for (id, task) in remoteTasks { values[id] = task }
        return values.values.sorted { $0.createdAt == $1.createdAt ? $0.id > $1.id : $0.createdAt > $1.createdAt }
    }
    var hasActiveTasks: Bool { tasks.contains { $0.status == .queued || $0.status == .running } }

    init(scope: SocialGenerationScope, client: any SocialGenerationClient,
         persistence: any SocialGenerationPersisting, onSessionExpired: @escaping () -> Void) {
        self.scope = scope
        self.client = client
        self.persistence = persistence
        self.onSessionExpired = onSessionExpired
    }

    func loadLocal() {
        guard !isSubmitting else { return }
        do { intents = try persistence.load(scope: scope); isLoaded = true; storageError = nil }
        catch { isLoaded = false; storageError = "记录没读出来，请重试" }
    }

    func submit(targetDate: String? = nil) async {
        guard isLoaded, !isSubmitting else { return }
        if tasks.contains(where: { $0.targetDate == targetDate && ($0.status == .queued || $0.status == .running) }) {
            revision += 1
            return
        }
        // Reuse an unconfirmed request for the same date or manual moment action.
        let intent = pending.first { $0.targetDate == targetDate } ?? SocialGenerationIntent(
            id: IdempotencyKey.make(), scope: scope, targetDate: targetDate, createdAt: .now
        )
        await resend(intent)
    }

    func writeDiary(date: String) async {
        guard isLoaded, !isSubmitting else { return }
        isSubmitting = true
        errorMessage = nil
        openedDiary = nil
        do {
            openedDiary = DiaryEntrySummary(try await client.diaryEntry(characterId: scope.characterId, date: date))
            isSubmitting = false
        } catch APIError.http(let status, _, _, _) where status == 404 {
            isSubmitting = false
            await submit(targetDate: date)
        } catch APIError.unauthenticated { isSubmitting = false; onSessionExpired() }
        catch { isSubmitting = false; errorMessage = "这一天的日记没读出来，请重试" }
    }

    func openDiary(date: String) async {
        guard !isSubmitting else { return }
        isSubmitting = true
        openedDiary = nil
        defer { isSubmitting = false }
        do {
            openedDiary = DiaryEntrySummary(try await client.diaryEntry(characterId: scope.characterId, date: date))
            errorMessage = nil
        } catch APIError.unauthenticated { onSessionExpired() }
        catch { errorMessage = "日记正文没读出来，请重试" }
    }

    func resend(_ intent: SocialGenerationIntent) async {
        guard isLoaded, !isSubmitting, intent.scope == scope else { return }
        guard scope.kind == .moment || (scope.kind == .diary && intent.targetDate != nil) else {
            errorMessage = "请选择日记日期"
            return
        }
        guard persist(intent) else { return }
        isSubmitting = true
        generation += 1
        errorMessage = nil
        defer { isSubmitting = false; revision += 1 }
        do {
            let task: Components.Schemas.SocialGenerationTask
            if scope.kind == .diary, let date = intent.targetDate {
                task = try await client.generateDiary(characterId: scope.characterId, date: date, idempotencyKey: intent.id)
            } else {
                task = try await client.generateMoment(characterId: scope.characterId, triggerType: "manual", idempotencyKey: intent.id)
            }
            try accept(task)
            var confirmed = intent
            confirmed.task = task
            persist(confirmed)
        } catch APIError.unauthenticated { onSessionExpired() }
        catch { errorMessage = "请求状态未确认，可以再试一次" }
    }

    func retry(_ task: Components.Schemas.SocialGenerationTask) async {
        guard task.characterId == scope.characterId, task.kind == scope.kind,
              task.status == .failed, task.retryable, !isSubmitting else { return }
        isSubmitting = true
        generation += 1
        errorMessage = nil
        defer { isSubmitting = false; revision += 1 }
        do { try accept(try await client.retrySocialTask(id: task.id)) }
        catch APIError.unauthenticated { onSessionExpired() }
        catch { errorMessage = "重试状态未确认，稍后刷新看看" }
    }

    func refresh() async {
        guard !isSubmitting else { return }
        generation += 1
        let expected = generation
        do {
            let page = try await client.socialTasks(characterId: scope.characterId, kind: scope.kind, cursor: nil)
            guard expected == generation, !Task.isCancelled else { return }
            for task in page.items { try accept(task) }
            if nextCursor == nil { nextCursor = page.nextCursor; hasMore = page.hasMore }
            // A manually submitted task can be older than the first history page.
            let pageIds = Set(page.items.map(\.id))
            for task in tasks where !pageIds.contains(task.id) && (task.status == .queued || task.status == .running) {
                let current = try await client.socialTask(id: task.id)
                guard expected == generation, !Task.isCancelled else { return }
                try accept(current)
            }
            errorMessage = nil
        } catch is CancellationError { return }
        catch APIError.unauthenticated { if expected == generation, !Task.isCancelled { onSessionExpired() } }
        catch { if expected == generation, !Task.isCancelled { errorMessage = "状态没刷出来，请重试" } }
    }

    func loadMore() async {
        guard hasMore, let cursor = nextCursor, !isLoadingMore, !isSubmitting else { return }
        isLoadingMore = true
        let expected = generation
        defer { isLoadingMore = false }
        do {
            let page = try await client.socialTasks(characterId: scope.characterId, kind: scope.kind, cursor: cursor)
            guard expected == generation, !Task.isCancelled else { return }
            for task in page.items { try accept(task) }
            nextCursor = page.nextCursor
            hasMore = page.hasMore
            revision += 1
        } catch APIError.unauthenticated { if expected == generation, !Task.isCancelled { onSessionExpired() } }
        catch { if expected == generation, !Task.isCancelled { errorMessage = "更早的记录没加载出来，请重试" } }
    }

    func restartObservation() { revision += 1 }

    private func accept(_ task: Components.Schemas.SocialGenerationTask) throws {
        guard task.characterId == scope.characterId, task.kind == scope.kind else { throw CocoaError(.coderReadCorrupt) }
        if let current = remoteTasks[task.id], current.updatedAt > task.updatedAt { return }
        remoteTasks[task.id] = task
        for intent in intents where intent.task?.id == task.id {
            var updated = intent
            updated.task = task
            persist(updated)
        }
    }

    @discardableResult
    private func persist(_ intent: SocialGenerationIntent) -> Bool {
        do {
            try persistence.save(intent)
            intents.removeAll { $0.id == intent.id }
            intents.append(intent)
            storageError = nil
            return true
        } catch {
            storageError = "记录没保存上，请重试"
            return false
        }
    }
}
