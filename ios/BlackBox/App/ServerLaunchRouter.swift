import Foundation

/// 启动分流输入:构建配置默认地址 + 用户已保存地址 + 车道是否要求首次确认。
struct ServerLaunchInputs: Equatable, Sendable {
    /// 已保存地址的分类(非法值必须显式暴露)。
    var saved: ServerEndpointStore.SavedEndpoint
    /// 构建配置(Info.plist / xcconfig)里的默认地址;可为空,附原因。
    var bakedIn: AppConfiguration.DefaultEndpoint
    /// 是否已在独立设置页确认过服务器地址。
    var hasCompletedSetup: Bool
    /// Prod 首次启动必须显式确认服务器地址;Dev 直接沿用构建地址进登录页。
    var requiresExplicitSetup: Bool
}

/// 独立服务器设置页的进入上下文(Prod 首次启动 / 无可用默认地址 /
/// 保存值非法后的重新设置都走这里)。
struct ServerSetupContext: Equatable, Sendable {
    /// 上次保存但非法的原文与原因:进页即暴露并可就地修正。
    var invalidSaved: InvalidSavedValue?
    /// 构建配置里的默认地址(有则可一键恢复默认)。
    var defaultURL: URL?
    /// 构建配置没有可用默认地址时的原因(说明为何必须手填)。
    var defaultIssue: AppConfiguration.ConfigurationError?

    struct InvalidSavedValue: Equatable, Sendable {
        var raw: String
        var error: AppConfiguration.ConfigurationError
    }
}

/// 启动分流:决定用哪个服务器地址、是否先走独立设置页。
///
/// 纯逻辑,与 SwiftUI / UserDefaults 无关(BlackBoxTests 覆盖 Prod 无默认地址、
/// 首次确认、保存值非法等分支)。两条硬约束:
/// - 已保存地址非法 → 显式报错,绝不静默回退到其他地址(IOS-07);
/// - 没有可用默认地址 → 必须让用户填,不能拿 localhost 兜底。
enum ServerLaunchRouter {
    enum Decision: Equatable, Sendable {
        /// 地址确定:用该地址创建 AppState。
        case useServer(URL)
        /// 先显示独立服务器设置页,用户保存后才创建 AppState。
        case showSetup(ServerSetupContext)
        /// 已保存地址非法:错误页 + 重新设置 / 恢复默认两条路径。
        case savedEndpointInvalid(raw: String, error: AppConfiguration.ConfigurationError)
    }

    /// Prod 首次启动必须显式确认服务器地址。
    ///
    /// 地址是全部凭据与数据的信任锚:构建内置的默认地址也要用户按一次「继续」确认,
    /// 这样 Prod 不会出现"用户以为连的是自己的服务器,实际连的是构建里写死的地址"的
    /// 情况(设置页已预填默认地址,确认成本是一次点击)。Dev 保持原行为:
    /// 直接用 xcconfig 里的本地地址进登录页。
    static var requiresExplicitSetup: Bool {
        #if DEBUG
        false
        #else
        true
        #endif
    }

    static func decide(_ inputs: ServerLaunchInputs) -> Decision {
        switch inputs.saved {
        case let .invalid(raw, error):
            return .savedEndpointInvalid(raw: raw, error: error)
        case let .valid(url):
            return .useServer(url)
        case .none:
            break
        }

        guard let bakedInURL = inputs.bakedIn.url else {
            // 缺失 / 未展开 / 非法的构建地址:转独立设置页,不用 localhost 兜底。
            return .showSetup(ServerSetupContext(
                invalidSaved: nil,
                defaultURL: nil,
                defaultIssue: inputs.bakedIn.issue
            ))
        }

        if inputs.requiresExplicitSetup && !inputs.hasCompletedSetup {
            return .showSetup(ServerSetupContext(
                invalidSaved: nil,
                defaultURL: bakedInURL,
                defaultIssue: nil
            ))
        }

        return .useServer(bakedInURL)
    }
}
