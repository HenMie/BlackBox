import Foundation
import XCTest
@testable import Networking

/// 三期契约真链路回归。
///
/// 测试只在本地后端可达且允许公开注册时运行;不会把 Bark 请求发往真实
/// 网关,也不依赖模型生成。每个用例使用随机账号,并清理自己创建的角色/贴纸包。
final class Phase3IntegrationTests: XCTestCase {
    private var baseURL: URL {
        if let value = ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"],
           let url = URL(string: value) {
            return url
        }
        return URL(string: "http://127.0.0.1:8080")!
    }

    func testTimezoneAndBarkSettingsRoundTripWithoutExternalPush() async throws {
        let client = try await makeAuthenticatedClient(prefix: "phase3-settings")
        defer { Task { try? await client.logout() } }

        do {
            _ = try await client.updateMe(barkUrl: "http://127.0.0.1/device-key")
            XCTFail("非 HTTPS Bark 地址应返回 422")
        } catch let error as APIError {
            assertHTTPStatus(error, equals: 422)
        }

        let deviceKey = UUID().uuidString.lowercased()
        let configured = try await client.updateMe(
            timezone: "Asia/Tokyo",
            barkUrl: "https://example.invalid/\(deviceKey)",
            barkEnabled: false,
            barkNotifyChat: false
        )
        XCTAssertEqual(configured.timezone, "Asia/Tokyo")
        XCTAssertEqual(configured.barkUrl, "https://example.invalid/\(deviceKey)")
        XCTAssertFalse(configured.barkEnabled)
        XCTAssertFalse(configured.barkNotifyChat)

        let reread = try await client.me()
        XCTAssertEqual(reread.timezone, "Asia/Tokyo")
        XCTAssertEqual(reread.barkUrl, configured.barkUrl)
        XCTAssertFalse(reread.barkEnabled)
        XCTAssertFalse(reread.barkNotifyChat)

        do {
            try await client.testBark()
            XCTFail("停用 Bark 时不应发送测试推送")
        } catch let error as APIError {
            assertHTTPStatus(error, equals: 409)
        }

        // 部分更新不应清空已经保存的 Bark 配置。
        let partial = try await client.updateMe(timezone: "UTC")
        XCTAssertEqual(partial.timezone, "UTC")
        XCTAssertEqual(partial.barkUrl, configured.barkUrl)
        XCTAssertFalse(partial.barkEnabled)
    }

    func testStickerUploadPackAndStickerCRUD() async throws {
        let client = try await makeAuthenticatedClient(prefix: "phase3-stickers")
        defer { Task { try? await client.logout() } }

        var packId: String?
        do {
            let uploaded = try await client.uploadFile(
                data: Self.onePixelPNG,
                filename: "phase3-sticker-\(UUID().uuidString).png"
            )
            XCTAssertEqual(uploaded.mimeType, "image/png")

            let pack = try await client.createStickerPack(name: "三期集成包")
            packId = pack.id
            let packs = try await client.listStickerPacks()
            XCTAssertTrue(packs.contains { $0.id == pack.id })

            let sticker = try await client.addSticker(
                packId: pack.id,
                mediaAssetId: uploaded.id,
                tags: "开心 测试"
            )
            XCTAssertEqual(sticker.packId, pack.id)
            XCTAssertEqual(sticker.mediaAssetId, uploaded.id)
            XCTAssertEqual(sticker.tags, "开心 测试")

            let withSticker = try await client.getStickerPack(id: pack.id)
            XCTAssertEqual(withSticker.stickers.map(\.id), [sticker.id])

            let retagged = try await client.updateStickerTags(id: sticker.id, tags: "开心 已更新")
            XCTAssertEqual(retagged.tags, "开心 已更新")
            let retaggedPack = try await client.getStickerPack(id: pack.id)
            XCTAssertEqual(retaggedPack.stickers.first?.tags, "开心 已更新")

            try await client.deleteSticker(id: sticker.id)
            let emptyPack = try await client.getStickerPack(id: pack.id)
            XCTAssertTrue(emptyPack.stickers.isEmpty)
            try await client.deleteStickerPack(id: pack.id)
            packId = nil
            do {
                _ = try await client.getStickerPack(id: pack.id)
                XCTFail("已删除的贴纸包应返回 404")
            } catch let error as APIError {
                assertHTTPStatus(error, equals: 404)
            }
        } catch {
            if let packId {
                try? await client.deleteStickerPack(id: packId)
            }
            throw error
        }
    }

    func testCalendarMonthValidationAndAnniversaryCRUD() async throws {
        let client = try await makeAuthenticatedClient(prefix: "phase3-calendar")
        defer { Task { try? await client.logout() } }

        let character = try await client.createCharacter(name: "三期日历集成角色")
        do {
            // 关闭记忆，让 CRUD 不依赖 Hindsight/异步 worker。
            let memoryOff = try await client.updateCharacter(id: character.id, memoryEnabled: false)
            XCTAssertFalse(memoryOff.memoryEnabled)

            for invalidMonth in [Int32(0), Int32(13)] {
                do {
                    _ = try await client.calendarMonth(
                        characterId: character.id,
                        year: 2026,
                        month: invalidMonth
                    )
                    XCTFail("month \(invalidMonth) 应返回 422")
                } catch let error as APIError {
                    assertHTTPStatus(error, equals: 422)
                }
            }

            let initial = try await client.calendarMonth(
                characterId: character.id,
                year: 2026,
                month: 8
            )
            XCTAssertEqual(initial.year, 2026)
            XCTAssertEqual(initial.month, 8)

            let created = try await client.createAnniversary(
                characterId: character.id,
                title: "三期相识日",
                date: "2026-08-14",
                note: "初始备注"
            )
            XCTAssertEqual(created.title, "三期相识日")
            XCTAssertEqual(created.date, "2026-08-14")

            let listed = try await client.calendarMonth(
                characterId: character.id,
                year: 2026,
                month: 8
            )
            let listedItem = try XCTUnwrap(
                listed.items.first {
                    $0._type == "anniversary" && $0.code == "anniversary:\(created.id)"
                }
            )
            XCTAssertEqual(listedItem.date, "2026-08-14")

            let updated = try await client.updateAnniversary(
                characterId: character.id,
                eventId: created.id,
                title: "三期相识日(已改)",
                date: "2026-08-15",
                note: "更新备注"
            )
            XCTAssertEqual(updated.title, "三期相识日(已改)")
            XCTAssertEqual(updated.date, "2026-08-15")
            XCTAssertEqual(updated.note, "更新备注")

            let updatedMonth = try await client.calendarMonth(
                characterId: character.id,
                year: 2026,
                month: 8
            )
            XCTAssertTrue(updatedMonth.items.contains {
                $0._type == "anniversary" &&
                $0.code == "anniversary:\(created.id)" &&
                $0.date == "2026-08-15"
            })

            try await client.deleteAnniversary(characterId: character.id, eventId: created.id)
            let afterDelete = try await client.calendarMonth(
                characterId: character.id,
                year: 2026,
                month: 8
            )
            XCTAssertFalse(afterDelete.items.contains { $0.code == "anniversary:\(created.id)" })
        } catch {
            try? await client.deleteCharacter(id: character.id)
            throw error
        }
        try await client.deleteCharacter(id: character.id)
    }

    private func makeAuthenticatedClient(prefix: String) async throws -> BlackBoxClient {
        let client = BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: .ephemeral)
        )
        let registration: Components.Schemas.RegistrationStatusResponse
        do {
            registration = try await client.registerStatus()
        } catch {
            throw XCTSkip("后端不可达(\(baseURL)): \(error.localizedDescription),跳过三期集成测试")
        }
        guard registration.allowPublicRegistration else {
            throw XCTSkip("后端关闭公开注册,跳过三期集成测试")
        }
        let suffix = UUID().uuidString.replacingOccurrences(of: "-", with: "").prefix(12).lowercased()
        do {
            try await client.register(
                email: "\(prefix)-\(suffix)@example.com",
                password: "phase3-pass-\(suffix)",
                username: "\(prefix)-\(suffix)"
            )
        } catch {
            try? await client.logout()
            throw error
        }
        return client
    }

    private func assertHTTPStatus(_ error: APIError, equals expected: Int, file: StaticString = #filePath, line: UInt = #line) {
        guard case let .http(statusCode, _, _, _) = error else {
            XCTFail("期望 HTTP \(expected),实际: \(error)", file: file, line: line)
            return
        }
        XCTAssertEqual(statusCode, expected, file: file, line: line)
    }

    private static let onePixelPNG = Data(base64Encoded: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")!
}
