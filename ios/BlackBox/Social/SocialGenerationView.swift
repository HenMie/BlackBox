import SwiftUI
import Networking
import DesignSystem

struct SocialGenerationView: View {
    let characterId: String
    let kind: Components.Schemas.SocialTaskKind
    var onCompleted: () async -> Void = {}
    var onOpenDiary: (DiaryEntrySummary) -> Void = { _ in }
    var onOpenMoment: () -> Void = {}
    @Environment(AppState.self) private var appState

    var body: some View {
        if let userId = appState.identity.userId, let container = appState.modelContainer {
            let scope = SocialGenerationScope(server: appState.client.baseURL.absoluteString, userId: userId,
                                              characterId: characterId, kind: kind)
            SocialGenerationContent(scope: scope, client: appState.client,
                persistence: SwiftDataSocialGenerationIntents(container: container),
                onSessionExpired: {
                    guard appState.identity.userId == scope.userId,
                          appState.client.baseURL.absoluteString == scope.server else { return }
                    appState.noteSessionExpired()
                }, onCompleted: onCompleted, onOpenDiary: onOpenDiary, onOpenMoment: onOpenMoment)
                .id(scope.key)
        } else {
            Label("本地生成记录暂不可用", systemImage: "exclamationmark.triangle")
                .font(.bbCaption).foregroundStyle(Color.bbDanger)
        }
    }
}

private struct SocialGenerationContent: View {
    @State private var store: SocialGenerationStore
    let onCompleted: () async -> Void
    let onOpenDiary: (DiaryEntrySummary) -> Void
    let onOpenMoment: () -> Void
    @Environment(AppState.self) private var appState
    @Environment(\.scenePhase) private var scenePhase
    @State private var selectedDate = Date.now
    @State private var showHistory = false
    @State private var seenCompleted: Set<String> = []

    init(scope: SocialGenerationScope, client: any SocialGenerationClient,
         persistence: any SocialGenerationPersisting, onSessionExpired: @escaping () -> Void,
         onCompleted: @escaping () async -> Void, onOpenDiary: @escaping (DiaryEntrySummary) -> Void,
         onOpenMoment: @escaping () -> Void) {
        _store = State(initialValue: SocialGenerationStore(scope: scope, client: client,
            persistence: persistence, onSessionExpired: onSessionExpired))
        self.onCompleted = onCompleted
        self.onOpenDiary = onOpenDiary
        self.onOpenMoment = onOpenMoment
    }

    private var isCurrentScope: Bool {
        appState.identity.userId == store.scope.userId && appState.client.baseURL.absoluteString == store.scope.server
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if store.scope.kind == .diary {
                DatePicker("日记日期", selection: $selectedDate, displayedComponents: .date)
                    .environment(\.timeZone, appState.timezoneSelection.timeZone)
            }
            HStack {
                Button {
                    Task {
                        guard isCurrentScope else { return }
                        if store.scope.kind == .diary { await store.writeDiary(date: dateString) }
                        else { await store.submit() }
                    }
                } label: {
                    Label(store.scope.kind == .diary ? "写这一天" : "让 TA 发一条", systemImage: "square.and.pencil")
                        .frame(minHeight: 44)
                }
                .disabled(!store.isLoaded || store.isSubmitting || (store.scope.kind == .moment && store.hasActiveTasks))
                Spacer(minLength: 8)
                if store.isSubmitting { ProgressView().frame(width: 24, height: 24) }
                Button { showHistory = true } label: {
                    Image(systemName: "clock.arrow.circlepath").frame(width: 44, height: 44)
                }
                .accessibilityLabel("生成记录")
            }
            .buttonStyle(.plain)
            .foregroundStyle(Color.bbAccent)
            .font(.bbCaption)
            errors
            ForEach(store.pending) { intent in pendingRow(intent) }
            if let latest = store.tasks.first { taskRow(latest) }
        }
        .task(id: "\(scenePhase)-\(store.revision)") { await observe() }
        .onChange(of: store.openedDiary) { _, entry in
            guard isCurrentScope, let entry else { return }
            onOpenDiary(entry)
        }
        .sheet(isPresented: $showHistory) {
            NavigationStack {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 16) {
                        errors
                        ForEach(store.pending) { intent in pendingRow(intent) }
                        ForEach(store.tasks, id: \.id) { task in taskRow(task) }
                        if store.tasks.isEmpty && store.pending.isEmpty {
                            Text("还没有生成记录").foregroundStyle(Color.bbSubtext)
                        }
                        if store.hasMore {
                            Button("加载更早的记录") { Task { await store.loadMore() } }
                                .frame(minHeight: 44).disabled(store.isLoadingMore)
                        }
                    }
                    .padding(20).frame(maxWidth: 760).frame(maxWidth: .infinity)
                }
                .navigationTitle("生成记录")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) { Button("完成") { showHistory = false } }
                }
            }
        }
    }

    @ViewBuilder private var errors: some View {
        if let error = store.storageError {
            Button { store.loadLocal() } label: {
                Label(error, systemImage: "exclamationmark.triangle").frame(minHeight: 44)
            }.foregroundStyle(Color.bbDanger).font(.bbCaption)
        }
        if let error = store.errorMessage {
            Button { store.restartObservation() } label: {
                Label(error, systemImage: "arrow.clockwise").frame(minHeight: 44)
            }.foregroundStyle(Color.bbDanger).font(.bbCaption)
        }
    }

    private func pendingRow(_ intent: SocialGenerationIntent) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Label("\(intent.targetDate.map { $0 + " · " } ?? "")提交结果未确认", systemImage: "questionmark.circle")
            Button("重试原请求") { Task { if isCurrentScope { await store.resend(intent) } } }
                .frame(minHeight: 44).disabled(store.isSubmitting || !store.isLoaded)
        }.font(.bbCaption).foregroundStyle(Color.bbSubtext)
    }

    private func taskRow(_ task: Components.Schemas.SocialGenerationTask) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Label(statusText(task), systemImage: statusSymbol(task.status))
                .foregroundStyle(task.status == .failed ? Color.bbDanger : Color.bbSubtext)
            if let message = task.errorMessage {
                Text(taskDisplayError(message: message, code: task.errorCode))
                    .foregroundStyle(Color.bbSubtext)
                    .textSelection(.enabled)
            }
            if task.status == .failed, task.retryable {
                Button("重试生成") { Task { if isCurrentScope { await store.retry(task) } } }
                    .frame(minHeight: 44).disabled(store.isSubmitting)
            }
            if task.resultId != nil {
                Button(store.scope.kind == .diary ? "阅读日记" : "查看动态") {
                    showHistory = false
                    if let date = task.targetDate, store.scope.kind == .diary {
                        Task { if isCurrentScope { await store.openDiary(date: date) } }
                    } else { onOpenMoment() }
                }.frame(minHeight: 44)
            }
            if showHistory, task.status == .completed {
                SocialNotificationView(taskId: task.id)
            }
        }.font(.bbCaption).buttonStyle(.plain).foregroundStyle(Color.bbAccent)
    }

    private var dateString: String {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = appState.timezoneSelection.timeZone
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter.string(from: selectedDate)
    }

    private func statusText(_ task: Components.Schemas.SocialGenerationTask) -> String {
        let status: String
        switch task.status {
        case .queued: status = "已排队"
        case .running: status = "TA 正在写"
        case .completed: status = "已完成"
        case .failed: status = "生成失败"
        case .skipped: status = "已跳过"
        case .uncertain: status = "生成结果待核实"
        }
        return (task.targetDate.map { $0 + " · " } ?? "") + status
    }

    private func statusSymbol(_ status: Components.Schemas.SocialTaskStatus) -> String {
        switch status {
        case .queued: "clock"
        case .running: "pencil.line"
        case .completed: "checkmark.circle"
        case .failed: "exclamationmark.circle"
        case .skipped: "minus.circle"
        case .uncertain: "questionmark.circle"
        }
    }

    private func taskDisplayError(message: String, code: String?) -> String {
        switch code {
        case "provider_result_unknown":
            return "模型请求结果暂未确认，请稍后刷新任务状态。"
        case "task_model_unavailable", "task_model_configuration_failed":
            return "当前任务模型不可用，请在设置中选择有效模型后重试。"
        case "provider_http_error":
            return "模型服务暂时不可用，请稍后重试。"
        default:
            return message.localizedCaseInsensitiveContains("provider request")
                ? "模型服务暂时不可用，请稍后重试。"
                : message
        }
    }

    private func observe() async {
        guard scenePhase == .active, isCurrentScope else { return }
        store.loadLocal()
        repeat {
            await store.refresh()
            guard !Task.isCancelled, isCurrentScope else { return }
            let completed = Set(store.tasks.filter { $0.status == .completed }.map(\.id))
            if !completed.subtracting(seenCompleted).isEmpty {
                seenCompleted.formUnion(completed)
                await onCompleted()
            }
            guard store.hasActiveTasks, store.errorMessage == nil else { return }
            do { try await Task.sleep(for: .seconds(2)) }
            catch { return }
        } while !Task.isCancelled
    }
}
