#if DEBUG
import SwiftUI
import Networking

/// 临时调试界面，非正式 UI。
/// 仅用于验证 Networking 包链路：登录 / 自动 refresh / 对话列表 / SSE run。
/// 仅在 DEBUG 构建中编译，Prod 包不包含任何调试代码。
struct DebugView: View {
    @State private var viewModel = DebugViewModel()

    var body: some View {
        List {
            Section("账号(临时调试界面,非正式 UI)") {
                TextField("邮箱", text: $viewModel.email)
                    .textContentType(.emailAddress)
                    .keyboardType(.emailAddress)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                SecureField("密码", text: $viewModel.password)
                TextField("角色 ID(UUID,发消息用)", text: $viewModel.characterId)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                Button("登录") { Task { await viewModel.login() } }
                Button("注册并登录") { Task { await viewModel.register() } }
            }

            Section("会话状态") {
                LabeledContent("状态", value: viewModel.statusLine)
                LabeledContent("Access Token(前 8 位)", value: viewModel.accessTokenPreview)
                    .monospacedDigit()
                Button("刷新测试(强制过期后请求)") {
                    Task { await viewModel.refreshTest() }
                }
            }

            Section("会话") {
                LabeledContent("会话数", value: viewModel.conversationCount)
                    .monospacedDigit()
                Button("拉取会话列表") { Task { await viewModel.loadConversations() } }
                Button("发送测试消息(run SSE)") {
                    Task { await viewModel.sendTestMessage() }
                }
            }

            Section("SSE 事件") {
                ForEach(Array(viewModel.sseLines.enumerated()), id: \.offset) { _, line in
                    Text(line).font(.system(.caption, design: .monospaced))
                }
            }
        }
        .navigationTitle("BlackBox 调试")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
    }
}

@Observable
@MainActor
final class DebugViewModel {
    var email = ""
    var password = ""
    var characterId = ""
    var statusLine = "未登录"
    var accessTokenPreview = "-"
    var conversationCount = "-"
    var sseLines: [String] = []

    private let client: BlackBoxClient
    private var conversationId: String?

    init(configuration: AppConfiguration = .required()) {
        self.client = BlackBoxClient(baseURL: configuration.apiBaseURL)
        self.statusLine = "目标: \(configuration.apiBaseURL.absoluteString)"
    }

    private func refreshTokenPreview() async {
        if let token = await client.session.tokenStore.currentAccessToken {
            accessTokenPreview = String(token.prefix(8))
        } else {
            accessTokenPreview = "-"
        }
    }

    func login() async {
        statusLine = "登录中…"
        do {
            try await client.login(email: email, password: password)
            statusLine = "已登录"
        } catch {
            statusLine = "登录失败: \(error)"
        }
        await refreshTokenPreview()
    }

    func register() async {
        statusLine = "注册中…"
        do {
            _ = try await client.register(email: email, password: password, username: email)
            statusLine = "已注册并登录"
        } catch {
            statusLine = "注册失败: \(error)"
        }
        await refreshTokenPreview()
    }

    /// 强制让本地 access token 失效,再发请求验证 401 -> 自动 refresh -> 重放。
    func refreshTest() async {
        statusLine = "强制过期 access token…"
        await client.session.tokenStore.invalidateAccessTokenForTesting()
        await refreshTokenPreview()
        do {
            _ = try await client.me()
            statusLine = "自动 refresh 成功"
        } catch {
            statusLine = "自动 refresh 失败: \(error)"
        }
        await refreshTokenPreview()
    }

    func loadConversations() async {
        do {
            let page = try await client.listConversations()
            conversationCount = "\(page.items.count)(has_more=\(page.hasMore))"
        } catch {
            conversationCount = "失败: \(error)"
        }
    }

    func sendTestMessage() async {
        sseLines = []
        do {
            if conversationId == nil {
                guard !characterId.isEmpty else {
                    statusLine = "请先填角色 ID"
                    return
                }
                let conversation = try await client.createConversation(characterId: characterId, title: "调试会话")
                conversationId = conversation.id
            }
            guard let conversationId else { return }
            let stream = client.streamRun(conversationId: conversationId, text: "你好(调试)")
            for try await event in stream {
                sseLines.append("[\(event.eventId.map(String.init) ?? "-")] \(event.type)")
            }
            sseLines.append("— 流结束 —")
        } catch {
            sseLines.append("错误: \(error)")
        }
    }
}

#Preview {
    NavigationStack {
        DebugView()
    }
}
#endif
