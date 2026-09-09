import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class CharacterAutomationTests: XCTestCase {
    private func character(moment: [String: Any]? = nil, diary: [String: Any] = ["time":"23:00"]) throws -> Components.Schemas.CharacterResponse {
        let raw: [String: Any] = ["id":"character", "name":"伙伴", "created_at":"2026-09-08T00:00:00Z", "updated_at":"2026-09-08T00:00:00Z",
            "is_default":true, "memory_enabled":true, "diary_enabled":true, "moment_enabled":false, "festivals_enabled":true,
            "diary_auto_rule":diary, "moment_auto_rule":moment ?? ["mode":"fixed_time", "daily_max_posts":3, "fixed_time":["time":"21:15"]]]
        let decoder = JSONDecoder(); decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(Components.Schemas.CharacterResponse.self, from: JSONSerialization.data(withJSONObject: raw))
    }

    func testClockCodecRejectsInvalidValuesAndPreservesWallTime() throws {
        for value in ["9:00", "24:00", "12:60", "12:３0", "12:00:00"] {
            XCTAssertThrowsError(try JSONDecoder().decode(AutomationClockTime.self, from: JSONEncoder().encode(value)))
        }
        let clock = try JSONDecoder().decode(AutomationClockTime.self, from: Data("\"23:45\"".utf8))
        XCTAssertEqual(clock.minute, 1425)
        XCTAssertEqual(String(data: try JSONEncoder().encode(clock), encoding: .utf8), "\"23:45\"")
    }

    func testGeneratedAutomationRequestEncodesExplicitNullBindings() throws {
        let raw = Data(#"{"diary_enabled":false,"diary_auto_rule":{"time":"23:00"},"moment_enabled":false,"moment_auto_rule":{"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"20:00"}},"diary_template_id":null,"moment_template_id":null,"diary_scheme_id":null,"moment_scheme_id":null}"#.utf8)
        let request = try JSONDecoder().decode(Components.Schemas.CharacterAutomationRequest.self, from: raw)
        let encoded = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        for key in ["diary_template_id", "moment_template_id", "diary_scheme_id", "moment_scheme_id"] {
            XCTAssertTrue(encoded[key] is NSNull, "Required nullable binding must be sent: \(key)")
        }
    }

    func testLoadAndSaveKeepInactiveSettingsAndEncodeSelectedMode() async throws {
        let client = AutomationClient(character: try character())
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        XCTAssertFalse(store.hasChanges)
        XCTAssertEqual(store.diary?.time.minute, 1380)
        XCTAssertEqual(store.moment?.fixed_time?.time.minute, 1275)
        store.selectMode(.probability)
        store.moment?.probability?.interval_minutes = 45
        store.moment?.probability?.probability = 0.75
        store.momentEnabled = true
        store.diaryEnabled = false
        XCTAssertTrue(store.hasChanges)
        let result = await store.save()
        XCTAssertNotNil(result)
        let requests = await client.saved
        let saved = try XCTUnwrap(requests.first)
        XCTAssertFalse(saved.diaryEnabled)
        XCTAssertTrue(saved.momentEnabled)
        let moment = try JSONDecoder().decode(MomentAutomationRule.self, from: saved.moment)
        XCTAssertEqual(moment.mode, .probability)
        XCTAssertEqual(moment.probability?.interval_minutes, 45)
        XCTAssertEqual(moment.probability?.probability, 0.75)
        XCTAssertEqual(moment.fixed_time?.time.minute, 1275)
        let diary = try JSONDecoder().decode(DiaryAutomationRule.self, from: saved.diary)
        XCTAssertEqual(diary.time.minute, 1380)
    }

    func testInvalidPersistedRuleRequiresExplicitReset() async throws {
        let client = AutomationClient(character: try character(moment: ["mode":"fixed_time", "daily_max_posts":1, "fixed_time":["time":"20:00"], "unknown":true]))
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        XCTAssertNotNil(store.ruleError)
        XCTAssertNil(store.moment)
        XCTAssertNil(store.diary)
        XCTAssertFalse(store.hasChanges)
        XCTAssertTrue(store.diaryEnabled)
        let blocked = await store.save()
        XCTAssertNil(blocked)
        store.resetRules()
        XCTAssertNil(store.ruleError)
        XCTAssertTrue(store.hasChanges)
        XCTAssertEqual(store.moment, .initial)
    }

    func testMalformedDiaryTimeIsNotReplacedWithDefault() async throws {
        let client = AutomationClient(character: try character(diary: ["time":"24:00"]))
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        XCTAssertNotNil(store.ruleError)
        XCTAssertNil(store.diary)
    }

    func testInvalidExpectedCountIsNotClampedAndCannotBeSaved() async throws {
        let client = AutomationClient(character: try character())
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        store.selectMode(.randomWindow)
        store.moment?.random_window?.posts_per_day = 4
        let result = await store.save()
        XCTAssertNil(result)
        XCTAssertEqual(store.moment?.random_window?.posts_per_day, 4)
        XCTAssertNotNil(store.saveError)
        let saved = await client.saved
        XCTAssertTrue(saved.isEmpty)
    }

    func testFailedSaveKeepsInputsAndSchedulingFailureDoesNotHideSettings() async throws {
        let client = AutomationClient(character: try character(), failSave: true, failSchedule: true)
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        XCTAssertTrue(store.isLoaded)
        XCTAssertNotNil(store.scheduleError)
        store.diary?.time.minute = 1345
        store.selectMode(.randomWindow)
        let before = store.moment
        let result = await store.save()
        XCTAssertNil(result)
        XCTAssertNotNil(store.saveError)
        XCTAssertEqual(store.diary?.time.minute, 1345)
        XCTAssertEqual(store.moment, before)
        XCTAssertTrue(store.hasChanges)
        XCTAssertFalse(store.isSaving)
    }

    func testExistingSchemeIsPreservedUntilUserChangesTemplateBinding() async throws {
        var response = try character()
        response.diarySchemeId = "diary-scheme"
        response.diaryTemplateId = "old-template"
        response.momentTemplateId = "moment-template"
        let client = AutomationClient(character: response)
        let store = CharacterAutomationStore(characterId: "character", client: client, onSessionExpired: {})
        await store.load()
        _ = await store.save()
        let initial = await client.saved
        XCTAssertEqual(initial.first?.diaryScheme, "diary-scheme")
        XCTAssertEqual(initial.first?.diaryTemplate, "old-template")
        XCTAssertEqual(initial.first?.momentTemplate, "moment-template")
        store.diaryTemplate = .template("new-template")
        store.momentTemplate = .serverDefault
        XCTAssertTrue(store.hasChanges)
        _ = await store.save()
        let updated = await client.saved
        XCTAssertEqual(updated.last?.diaryTemplate, "new-template")
        XCTAssertNil(updated.last?.diaryScheme)
        XCTAssertNil(updated.last?.momentTemplate)
        XCTAssertNil(updated.last?.momentScheme)
    }
}

private actor AutomationClient: CharacterAutomationTransporting {
    struct Saved: Sendable {
        let diaryEnabled: Bool
        let momentEnabled: Bool
        let diary: Data
        let moment: Data
        let diaryTemplate: String?
        let momentTemplate: String?
        let diaryScheme: String?
        let momentScheme: String?
    }
    let character: Components.Schemas.CharacterResponse
    let failSave: Bool
    let failSchedule: Bool
    private(set) var saved: [Saved] = []
    init(character: Components.Schemas.CharacterResponse, failSave: Bool = false, failSchedule: Bool = false) {
        self.character = character; self.failSave = failSave; self.failSchedule = failSchedule
    }
    func getCharacter(id: String) async throws -> Components.Schemas.CharacterResponse { character }
    func socialSchedules(characterId: String) async throws -> [Components.Schemas.ScheduleState] {
        if failSchedule { throw URLError(.notConnectedToInternet) }
        return []
    }
    func listPromptTemplates(scope: String?, characterId: String?) async throws -> [Components.Schemas.PromptTemplateResponse] { [] }
    func updateCharacterAutomation(id: String, diaryEnabled: Bool, diaryRule: Data, momentEnabled: Bool, momentRule: Data,
                                   diaryTemplateId: String?, momentTemplateId: String?, diarySchemeId: String?, momentSchemeId: String?) async throws -> Components.Schemas.CharacterResponse {
        saved.append(Saved(diaryEnabled: diaryEnabled, momentEnabled: momentEnabled, diary: diaryRule, moment: momentRule,
                           diaryTemplate: diaryTemplateId, momentTemplate: momentTemplateId, diaryScheme: diarySchemeId, momentScheme: momentSchemeId))
        if failSave { throw APIError.http(statusCode: 422, code: "invalid_auto_rule", message: "invalid", retryable: false) }
        return character
    }
}
