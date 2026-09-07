import SwiftUI
import DesignSystem
import Networking

/// Bark 推送配置页(三期):地址 + 主开关 + 「聊天回复也推送」子开关 +
/// 测试推送。Bark 是用户自配的第三方推送管道(app / 自建服务),后续购入
/// APNs 证书时服务端切换管道、此页语义不变。
struct BarkSettingsView: View {
    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var url = ""
    @State private var enabled = false
    @State private var notifyChat = true
    @State private var isLoaded = false
    @State private var isSaving = false
    @State private var isTesting = false
    @State private var hasEditedUrl = false
    @State private var toast: BBToastMessage?

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                formCard
                testCard
                privacyNote
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
        .bbPaperBackdrop()
        .navigationTitle("Bark 推送")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .task { await load() }
        .refreshable { await load() }
        .bbToast($toast)
    }

    // MARK: - 表单

    private var formCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 6) {
                Text("推送地址")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                TextField("https://api.day.app/YourKey", text: $url, axis: .vertical)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .font(.bbMessage)
                    .lineLimit(1 ... 3)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 8)
                    .background(Color.bbBackground, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                if hasEditedUrl, !trimmedUrl.isEmpty, !isUrlPlausible {
                    Text("地址需要是 https 开头、结尾带设备 Key 的完整链接")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                }
                Text("在 Bark app 里复制推送链接粘贴到这里;自建服务粘贴自己的地址。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }

            Toggle(isOn: $enabled) {
                rowLabel("启用推送", systemImage: "bell")
            }
            .tint(Color.bbAccent)

            Toggle(isOn: $notifyChat) {
                VStack(alignment: .leading, spacing: 2) {
                    rowLabel("聊天回复也推送", systemImage: "bubble.left")
                    Text("TA 的回复完成时也收到通知;嫌吵可以单独关掉")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .tint(Color.bbAccent)
            .disabled(!enabled)

            BBPrimaryButton("保存", isLoading: isSaving, isDisabled: !canSave) {
                Task { await save() }
            }
            .padding(.top, 4)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 暖白卡片落在纸面上的发丝线,与 TA 气泡同一笔法(勾边与阴影二选一)。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
    }

    private var testCard: some View {
        VStack(alignment: .leading, spacing: 8) {
            BBPrimaryButton("发条测试推送", isLoading: isTesting, isDisabled: !enabled || !trimmedUrl.isEmpty && !isUrlPlausible) {
                Task { await sendTest() }
            }
            Text("保存后先测一条,确认 Bark 那头能收到再离开。")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 与表单卡同一笔法的发丝线。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
    }

    /// 隐私提示:官方 Bark 服务器会经手推送正文(标题 + 前 60 字摘录)。
    private var privacyNote: some View {
        HStack(alignment: .top, spacing: 6) {
            Image(systemName: "lock.shield")
                .font(.footnote)
                .foregroundStyle(Color.bbSubtext)
            Text("通知内容为「伙伴名 + 事件 + 前 60 字摘录」,经由 Bark 服务器转发;介意可自建 Bark 服务。")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
        }
        .padding(.horizontal, 4)
    }

    private func rowLabel(_ title: String, systemImage: String) -> some View {
        HStack(spacing: 10) {
            Image(systemName: systemImage)
                .foregroundStyle(Color.bbSubtext)
                .frame(width: 20)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
        }
    }

    // MARK: - 状态与动作

    private var trimmedUrl: String {
        url.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// 本地粗校验(https + 非 localhost),完整校验在服务端。
    private var isUrlPlausible: Bool {
        trimmedUrl.hasPrefix("https://")
            && trimmedUrl.dropFirst("https://".count).contains("/")
            && !trimmedUrl.contains("localhost")
            && !trimmedUrl.contains("127.0.0.1")
    }

    private var canSave: Bool {
        isLoaded && !isSaving && (trimmedUrl.isEmpty || isUrlPlausible)
    }

    private func load() async {
        do {
            let me = try await appState.client.me()
            url = me.barkUrl ?? ""
            enabled = me.barkEnabled
            notifyChat = me.barkNotifyChat
            isLoaded = true
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("配置没加载出来,请重新加载后再保存", isError: true)
            isLoaded = false
        }
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        defer { isSaving = false }
        do {
            _ = try await appState.client.updateMe(
                barkUrl: trimmedUrl.isEmpty ? nil : trimmedUrl,
                barkEnabled: enabled && !trimmedUrl.isEmpty,
                barkNotifyChat: notifyChat
            )
            toast = BBToastMessage("已保存")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            toast = BBToastMessage(Self.saveErrorMessage(for: error), isError: true)
        } catch {
            toast = BBToastMessage("没保存上,稍后再试", isError: true)
        }
    }

    private func sendTest() async {
        guard !isTesting else { return }
        isTesting = true
        defer { isTesting = false }
        do {
            try await appState.client.testBark()
            toast = BBToastMessage("已发送,去 Bark 看看")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            toast = BBToastMessage(Self.testErrorMessage(for: error), isError: true)
        } catch {
            toast = BBToastMessage("没发出去,稍后再试", isError: true)
        }
    }

    /// 错误文案映射:409(未配置/停用)/ 422(地址不合法)/ 5xx(网关不通)。
    private static func saveErrorMessage(for error: APIError) -> String {
        if case let .http(statusCode, _, _, _) = error, statusCode == 422 {
            return "地址不合法:需要 https 且不能指向内网"
        }
        return "没保存上,稍后再试"
    }

    private static func testErrorMessage(for error: APIError) -> String {
        guard case let .http(statusCode, _, message, _) = error else {
            return "没发出去,稍后再试"
        }
        switch statusCode {
        case 409: return "先保存并启用推送,再测试"
        case 422: return "地址不合法,检查后重新保存"
        default: return "Bark 那头没通:\(message)"
        }
    }
}
