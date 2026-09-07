import XCTest
@testable import BlackBox

/// DEBUG 自定义服务器地址(CustomServerStore)的校验规则:
/// https 任意地址放行;http 仅回环 / 私网(局域网 IP、Tailscale CGNAT、.local)。
final class CustomServerStoreTests: XCTestCase {

    override func setUp() {
        super.setUp()
        CustomServerStore.clear()
    }

    override func tearDown() {
        CustomServerStore.clear()
        super.tearDown()
    }

    func testValidateAcceptsHTTPSAnyHost() throws {
        let url = try CustomServerStore.validate("https://mac.tail28ec45.ts.net")
        XCTAssertEqual(url.absoluteString, "https://mac.tail28ec45.ts.net")
    }

    func testValidateAcceptsPrivateNetworkHTTP() throws {
        for raw in [
            "http://192.168.6.205:8080",
            "http://10.0.0.8:8080",
            "http://172.16.1.2:8080",
            "http://100.75.230.27:8080", // Tailscale CGNAT
            "http://mac-mini.local:8080",
        ] {
            XCTAssertNoThrow(try CustomServerStore.validate(raw), raw)
        }
    }

    func testValidateRejectsPublicHTTP() {
        XCTAssertThrowsError(try CustomServerStore.validate("http://api.example.com"))
    }

    func testValidateRejectsGarbageAndCredentials() {
        XCTAssertThrowsError(try CustomServerStore.validate("not-a-url"))
        XCTAssertThrowsError(try CustomServerStore.validate("https://user:pw@example.com"))
    }

    func testSaveThenEffectivePrefersCustom() throws {
        let fallback = try XCTUnwrap(URL(string: "http://127.0.0.1:8080"))
        let custom = try CustomServerStore.validate("https://mac.tail28ec45.ts.net")

        CustomServerStore.save(custom)

        XCTAssertEqual(try CustomServerStore.saved, custom)
        #if DEBUG
        XCTAssertEqual(try CustomServerStore.effectiveBaseURL(fallback: fallback), custom)
        #else
        XCTAssertEqual(try CustomServerStore.effectiveBaseURL(fallback: fallback), fallback)
        #endif

        CustomServerStore.clear()
        XCTAssertNil(try CustomServerStore.saved)
        XCTAssertEqual(try CustomServerStore.effectiveBaseURL(fallback: fallback), fallback)
    }

    func testInvalidSavedValueSurfacesConfigurationError() throws {
        let fallback = try XCTUnwrap(URL(string: "http://127.0.0.1:8080"))
        UserDefaults.standard.set("http://api.example.com", forKey: CustomServerStore.storageKey)

        XCTAssertThrowsError(try CustomServerStore.saved)
        #if DEBUG
        XCTAssertThrowsError(try CustomServerStore.effectiveBaseURL(fallback: fallback))
        #else
        XCTAssertEqual(try CustomServerStore.effectiveBaseURL(fallback: fallback), fallback)
        #endif
    }

    func testMalformedPrivateLookingHostIsRejected() {
        for raw in ["http://10.words.0.0.8", "http://10.999.0.1", "http://192.168.-1.2"] {
            XCTAssertThrowsError(try CustomServerStore.validate(raw), raw)
        }
    }
}
