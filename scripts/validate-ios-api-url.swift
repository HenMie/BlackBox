import Foundation
import Darwin

@main
enum ValidateIOSAPIURL {
    static func main() {
        guard CommandLine.arguments.count == 2 else {
            fail("Expected exactly one API URL argument")
        }

        do {
            _ = try AppConfiguration(infoDictionary: [
                "API_BASE_URL": CommandLine.arguments[1],
                "ALLOW_INSECURE_LOCAL_API": false,
            ])
        } catch {
            fail(error.localizedDescription)
        }
    }

    private static func fail(_ message: String) -> Never {
        FileHandle.standardError.write(Data("Invalid iOS API URL: \(message)\n".utf8))
        Darwin.exit(EXIT_FAILURE)
    }
}
