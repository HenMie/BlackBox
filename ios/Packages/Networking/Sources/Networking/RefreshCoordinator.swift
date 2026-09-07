import Foundation

/// 串行化刷新协调器。
///
/// 后端 refresh token 一次性使用、零重放窗口(见 openapi-mvp.md 第 3 节),
/// 并发 401 必须只触发一次 refresh。本 actor 保证同一时刻只有一个
/// refresh 请求在飞,其余调用者等待同一个任务的结果。
actor RefreshCoordinator {
    private var inFlight: [UInt64: Task<TokenPair, Error>] = [:]

    /// `perform` 由调用方注入,负责真正调用 /auth/refresh 并持久化新 token 对。
    func refresh(
        sessionGeneration: UInt64,
        perform: @escaping @Sendable () async throws -> TokenPair
    ) async throws -> TokenPair {
        if let task = inFlight[sessionGeneration] {
            return try await task.value
        }
        let task = Task { try await perform() }
        inFlight[sessionGeneration] = task
        defer { inFlight.removeValue(forKey: sessionGeneration) }
        return try await task.value
    }
}
