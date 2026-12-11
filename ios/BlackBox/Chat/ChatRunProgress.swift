import Foundation
import Networking

/// A body snapshot and its replay cursor are saved together. Replay can start
/// from event 1 without duplicating text already displayed before a restart.
struct ChatRunProgress: Codable, Equatable, Sendable {
    var text = ""
    var reasoning: String?
    var lastEventId = 0
    var recallCount = 0
    var promptInspect: PromptInspectSummary?
    var promptTokens: Int?
    var completionTokens: Int?
    var usageStatus: String?
    var error: String?
    var terminalStatus: String?
    var finishReason: String?
}
