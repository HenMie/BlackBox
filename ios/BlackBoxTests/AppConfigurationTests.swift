import XCTest
@testable import BlackBox

final class AppConfigurationTests: XCTestCase {
    func testAcceptsHTTPSProductionURL() throws {
        let configuration = try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "https://api.example.com/base",
            "ALLOW_INSECURE_LOCAL_API": false,
        ])

        XCTAssertEqual(configuration.apiBaseURL.absoluteString, "https://api.example.com/base")
    }

    func testAcceptsExplicitlyEnabledLoopbackHTTPURL() throws {
        let configuration = try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "http://127.0.0.1:8080",
            "ALLOW_INSECURE_LOCAL_API": true,
        ])

        XCTAssertEqual(configuration.apiBaseURL.absoluteString, "http://127.0.0.1:8080")
    }

    func testRejectsMissingAndUnresolvedURL() {
        XCTAssertThrowsError(try AppConfiguration(infoDictionary: [:])) { error in
            XCTAssertEqual(error as? AppConfiguration.ConfigurationError, .missingAPIBaseURL)
        }
        XCTAssertThrowsError(try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "$(API_BASE_URL)",
        ])) { error in
            XCTAssertEqual(
                error as? AppConfiguration.ConfigurationError,
                .unresolvedAPIBaseURL("$(API_BASE_URL)")
            )
        }
    }

    func testRejectsEmbeddedCredentials() {
        XCTAssertThrowsError(try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "https://user:password@example.com",
        ])) { error in
            XCTAssertEqual(
                error as? AppConfiguration.ConfigurationError,
                .embeddedCredentialsNotAllowed
            )
        }
    }

    func testRejectsNonLoopbackHTTPURLEvenWhenEnabled() {
        XCTAssertThrowsError(try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "http://api.example.com",
            "ALLOW_INSECURE_LOCAL_API": true,
        ])) { error in
            XCTAssertEqual(
                error as? AppConfiguration.ConfigurationError,
                .insecureAPIBaseURLNotAllowed
            )
        }
    }

    func testRejectsLoopbackHTTPWhenNotExplicitlyEnabled() {
        XCTAssertThrowsError(try AppConfiguration(infoDictionary: [
            "API_BASE_URL": "http://127.0.0.1:8080",
            "ALLOW_INSECURE_LOCAL_API": false,
        ])) { error in
            XCTAssertEqual(
                error as? AppConfiguration.ConfigurationError,
                .insecureAPIBaseURLNotAllowed
            )
        }
    }

    func testRejectsURLWithQueryOrFragment() {
        for value in ["https://api.example.com?debug=1", "https://api.example.com#debug"] {
            XCTAssertThrowsError(try AppConfiguration(infoDictionary: ["API_BASE_URL": value])) { error in
                XCTAssertEqual(
                    error as? AppConfiguration.ConfigurationError,
                    .invalidAPIBaseURL(value)
                )
            }
        }
    }
}
