import SwiftUI
import Networking
import DesignSystem

struct SocialNotificationView: View {
    let taskId: String
    @Environment(AppState.self) private var appState

    var body: some View {
        if let userId = appState.identity.userId {
            let server = appState.client.baseURL.absoluteString
            SocialNotificationContent(taskId: taskId, client: appState.client, onSessionExpired: {
                guard appState.identity.userId == userId,
                      appState.client.baseURL.absoluteString == server else { return }
                appState.noteSessionExpired()
            })
            .id("\(server)|\(userId)|\(taskId)")
        }
    }
}

private struct SocialNotificationContent: View {
    @State private var store: SocialNotificationStore
    @Environment(\.scenePhase) private var scenePhase

    init(taskId: String, client: any SocialNotificationClient, onSessionExpired: @escaping () -> Void) {
        _store = State(initialValue: SocialNotificationStore(taskId: taskId, client: client, onSessionExpired: onSessionExpired))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .top, spacing: 8) {
                Label(store.errorMessage ?? statusText, systemImage: statusSymbol)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
                if store.errorMessage != nil {
                    Button { store.requestRefresh() } label: {
                        Image(systemName: "arrow.clockwise").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel("刷新通知状态")
                } else if store.canRetry || store.isRetrying {
                    Button { Task { await store.retry() } } label: {
                        ZStack {
                            if store.isRetrying { ProgressView() }
                            else { Image(systemName: "arrow.clockwise") }
                        }.frame(width: 44, height: 44)
                    }
                    .disabled(store.isRetrying)
                    .accessibilityLabel("重新发送通知")
                }
            }
            if store.delivery?.status == "failed", let message = store.delivery?.errorMessage {
                Text(message).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
            }
        }
        .font(.bbCaption)
        .foregroundStyle(store.errorMessage == nil ? Color.bbSubtext : Color.bbDanger)
        .buttonStyle(.plain)
        .accessibilityElement(children: .contain)
        .task(id: "\(scenePhase)-\(store.revision)") {
            guard scenePhase == .active else { store.invalidate(); return }
            repeat {
                await store.refresh()
                guard !Task.isCancelled, store.isPending, store.errorMessage == nil else { return }
                do { try await Task.sleep(for: .seconds(2)) }
                catch { return }
            } while !Task.isCancelled
        }
        .onDisappear { store.invalidate() }
    }

    private var statusText: String {
        guard store.isLoaded else { return "正在查询通知状态" }
        guard let delivery = store.delivery else { return "本次没有通知记录" }
        switch delivery.status {
        case "disabled": return "本次未启用通知"
        case "pending": return "通知等待发送"
        case "processing": return "通知正在发送"
        case "sent": return "通知已提交 Bark"
        case "failed": return "通知发送失败"
        case "uncertain": return "通知可能已送达，结果待核实"
        default: return "通知状态无法识别"
        }
    }

    private var statusSymbol: String {
        if store.errorMessage != nil { return "exclamationmark.triangle" }
        switch store.delivery?.status {
        case "sent": return "bell.badge"
        case "disabled": return "bell.slash"
        case "failed": return "exclamationmark.circle"
        case "uncertain": return "questionmark.circle"
        default: return "bell"
        }
    }
}
