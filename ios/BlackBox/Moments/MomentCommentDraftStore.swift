import Foundation
import SwiftData
import Persistence
import Networking

struct MomentCommentScope: Equatable, Codable {
    let server: String
    let userId: String
    let momentId: String
    let profileId: String

    var key: String {
        [server, userId, momentId, profileId]
            .map { Data($0.utf8).base64EncodedString() }.joined(separator: ".")
    }
}

struct PendingMomentComment: Equatable, Codable, Identifiable {
    let id: String
    let content: String
    let draftRevision: String
}

struct MomentCommentDraft: Equatable, Codable {
    let scope: MomentCommentScope
    var text: String
    var revision: String
    var pending: [PendingMomentComment]
}

@MainActor
protocol MomentCommentDraftPersisting {
    func load(scope: MomentCommentScope) throws -> MomentCommentDraft?
    func save(_ draft: MomentCommentDraft) throws
}

@MainActor
final class SwiftDataMomentCommentDrafts: MomentCommentDraftPersisting {
    private let container: ModelContainer

    init(container: ModelContainer) {
        self.container = container
    }

    func load(scope: MomentCommentScope) throws -> MomentCommentDraft? {
        let context = ModelContext(container)
        let key = scope.key
        let row = try context.fetch(FetchDescriptor<CachedMomentCommentDraft>(predicate: #Predicate { $0.id == key })).first
        guard let row else { return nil }
        let draft = try JSONDecoder().decode(MomentCommentDraft.self, from: row.payload)
        guard draft.scope == scope else { throw CocoaError(.coderReadCorrupt) }
        return draft
    }

    func save(_ draft: MomentCommentDraft) throws {
        let context = ModelContext(container)
        context.autosaveEnabled = false
        let data = try JSONEncoder().encode(draft)
        let key = draft.scope.key
        let row = try context.fetch(FetchDescriptor<CachedMomentCommentDraft>(predicate: #Predicate { $0.id == key })).first
        if let row { row.payload = data }
        else { context.insert(CachedMomentCommentDraft(id: key, payload: data)) }
        do { try context.save() }
        catch { context.rollback(); throw error }
    }
}

@Observable
@MainActor
final class MomentCommentDraftStore {
    private let scope: MomentCommentScope
    private let persistence: any MomentCommentDraftPersisting
    private let sendRequest: (MomentCommentScope, PendingMomentComment) async -> Bool
    private var value: MomentCommentDraft
    private var hasUnsavedChanges = false
    private(set) var isLoaded = false
    private(set) var storageError: String?
    private(set) var sendingIds: Set<String> = []
    private(set) var sendErrors: [String: String] = [:]

    var text: String { value.text }
    var pending: [PendingMomentComment] { value.pending }

    init(scope: MomentCommentScope, persistence: any MomentCommentDraftPersisting,
         sendRequest: @escaping (MomentCommentScope, PendingMomentComment) async -> Bool) {
        self.scope = scope
        self.persistence = persistence
        self.sendRequest = sendRequest
        value = MomentCommentDraft(scope: scope, text: "", revision: UUID().uuidString, pending: [])
        load()
    }

    func load() {
        guard sendingIds.isEmpty, !hasUnsavedChanges else { return }
        do {
            if let saved = try persistence.load(scope: scope) { value = saved }
            isLoaded = true
            storageError = nil
        } catch {
            isLoaded = false
            storageError = "本地评论草稿未读取，请重试"
        }
    }

    func edit(_ text: String) {
        guard isLoaded else { return }
        value.text = text
        value.revision = UUID().uuidString
        persist()
    }

    @discardableResult
    func persist() -> Bool {
        do { try persistence.save(value); hasUnsavedChanges = false; storageError = nil; return true }
        catch { hasUnsavedChanges = true; storageError = "评论草稿未保存，发送前请重试保存"; return false }
    }

    func send() async {
        guard isLoaded, MomentCommentValidation.isSubmittable(value.text) else { return }
        let content = value.text.trimmingCharacters(in: .whitespacesAndNewlines)
        let request: PendingMomentComment
        if let existing = value.pending.first(where: { $0.content == content && $0.draftRevision == value.revision }) {
            request = existing
        } else {
            request = PendingMomentComment(id: IdempotencyKey.make(), content: content, draftRevision: value.revision)
            value.pending.append(request)
        }
        await retry(request)
    }

    func retry(_ request: PendingMomentComment) async {
        guard isLoaded, value.pending.contains(request), !sendingIds.contains(request.id), persist() else { return }
        sendingIds.insert(request.id)
        sendErrors[request.id] = nil
        defer { sendingIds.remove(request.id) }
        guard await sendRequest(scope, request) else {
            sendErrors[request.id] = "发送结果未确认，可重试原评论"
            return
        }
        // Another page may have saved a newer draft while this request was in flight.
        if !hasUnsavedChanges {
            do {
                if let latest = try persistence.load(scope: scope) { value = latest }
            } catch {
                isLoaded = false
                storageError = "评论已确认，本地记录未读取，请重试读取"
                return
            }
        }
        value.pending.removeAll { $0.id == request.id }
        if value.revision == request.draftRevision { value.text = ""; value.revision = UUID().uuidString }
        persist()
    }
}
