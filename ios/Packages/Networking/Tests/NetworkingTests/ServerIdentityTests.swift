import Foundation
import XCTest
@testable import Networking

final class ServerIdentityTests: XCTestCase {
    func testEquivalentBaseURLsShareNamespace() throws {
        let urls = ["https://EXAMPLE.com", "https://example.com/", "https://example.com:443"]
        let keys = try urls.map { ServerIdentity.storageKey(for: try XCTUnwrap(URL(string: $0))) }
        XCTAssertEqual(Set(keys).count, 1)
    }

    func testSeparateServersAndDeploymentsNeverShareNamespace() throws {
        let urls = [
            "https://one.example", "https://two.example", "http://one.example",
            "https://one.example:8443", "https://one.example/deployment",
        ]
        let keys = try urls.map { ServerIdentity.storageKey(for: try XCTUnwrap(URL(string: $0))) }
        XCTAssertEqual(Set(keys).count, urls.count)
    }
}
