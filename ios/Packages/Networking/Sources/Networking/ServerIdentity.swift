import CryptoKit
import Foundation

/// 认证和本地数据共用的服务器命名空间；包含 base path，避免同源不同部署串数据。
public enum ServerIdentity {
    public static func storageKey(for url: URL) -> String {
        var components = URLComponents(url: url, resolvingAgainstBaseURL: false)!
        components.scheme = components.scheme?.lowercased()
        components.host = components.host?.lowercased()
        if (components.scheme == "https" && components.port == 443)
            || (components.scheme == "http" && components.port == 80) {
            components.port = nil
        }
        while components.path.hasSuffix("/") {
            components.path.removeLast()
        }
        return SHA256.hash(data: Data(components.string!.utf8))
            .map { String(format: "%02x", $0) }.joined()
    }
}
