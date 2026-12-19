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
            let scope = SocialGenerationScope(server: ServerIdentity.storageKey(for: appState.client.baseURL), userId: userId,
                                              characterId: characterId, kind: kind)
            SocialGenerationContent(scope: scope, client: appState.client,
                persistence: SwiftDataSocialGenerationIntents(container: container),
                onSessionExpired: {
                    guard appState.identity.userId == scope.userId,
                          ServerIdentity.storageKey(for: appState.client.baseURL) == scope.server else { return }
                    appState.noteSessionExpired()
                }, onCompleted: onCompleted, onOpenDiary: onOpenDiary, onOpenMoment: onOpenMoment)
                .id(scope.key)
        } else {
            Label("暂时无法记录状态", systemImage: "exclamationmark.triangle")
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
    @State private var showDateSheet = false
    @State private var showHistory = false
    @State private var seenCompleted: Set<String> = []
    @State private var didSeedCompleted = false
    @State private var sessionTaskIds: Set<String> = []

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
        appState.identity.userId == store.scope.userId
            && ServerIdentity.storageKey(for: appState.client.baseURL) == store.scope.server
    }

    private var isSubmitDisabled: Bool {
        !store.isLoaded || store.isSubmitting || (store.scope.kind == .moment && store.hasActiveTasks)
    }

    private var hasRecords: Bool {
        !store.tasks.isEmpty || !store.pending.isEmpty
    }

    /// 仅在当前进行中、失败、待核实，或本会话刚刚完成/跳过时行内展示，
    /// 不把历史「已完成」任务永久滞留在伙伴主页中。
    private var inlineTask: Components.Schemas.SocialGenerationTask? {
        guard let latest = store.tasks.first else { return nil }
        switch latest.status {
        case .queued, .running, .failed, .uncertain:
            return latest
        case .completed, .skipped:
            return sessionTaskIds.contains(latest.id) ? latest : nil
        }
    }

    private var zhCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = Locale(identifier: "zh_CN")
        calendar.timeZone = appState.timezoneSelection.timeZone
        return calendar
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Button {
                    if store.scope.kind == .diary {
                        selectedDate = .now
                        showDateSheet = true
                    } else {
                        Task { await triggerMoment() }
                    }
                } label: {
                    Label(store.scope.kind == .diary ? "让 TA 写日记" : "让 TA 发一条", systemImage: "square.and.pencil")
                        .frame(minHeight: 44)
                        .foregroundStyle(isSubmitDisabled ? Color.bbSubtext : Color.bbAccent)
                        .contentShape(Rectangle())
                }
                .disabled(isSubmitDisabled)
                Spacer(minLength: 8)
                if store.isSubmitting {
                    ProgressView()
                        .controlSize(.small)
                        .frame(width: 24, height: 24)
                        .accessibilityLabel("正在提交")
                }
                if hasRecords {
                    Button { showHistory = true } label: {
                        Image(systemName: "clock.arrow.circlepath")
                            .frame(width: 44, height: 44)
                            .foregroundStyle(Color.bbSubtext)
                            .contentShape(Rectangle())
                    }
                    .accessibilityLabel("记录")
                }
            }
            .buttonStyle(.plain)
            .font(.bbCaption)
            errors
            ForEach(store.pending) { intent in pendingRow(intent) }
            if let latest = inlineTask { taskRow(latest, showNotification: false) }
        }
        .task(id: "\(scenePhase)-\(store.revision)") { await observe() }
        .onChange(of: store.openedDiary) { _, entry in
            guard isCurrentScope, let entry else { return }
            onOpenDiary(entry)
        }
        .sheet(isPresented: $showDateSheet) {
            NavigationStack {
                ScrollView {
                    VStack(spacing: 16) {
                        DatePicker("日记日期", selection: $selectedDate, displayedComponents: .date)
                            .datePickerStyle(.graphical)
                            .environment(\.calendar, zhCalendar)
                            .environment(\.timeZone, appState.timezoneSelection.timeZone)
                        BBPrimaryButton("开始写", isLoading: store.isSubmitting, isDisabled: isSubmitDisabled) {
                            let target = dateString
                            showDateSheet = false
                            Task { await triggerDiary(date: target) }
                        }
                    }
                    .padding(20)
                    .bbReadableWidth(520)
                }
                .navigationTitle("让 TA 写日记")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { showDateSheet = false }
                            .accessibilityLabel("关闭")
                    }
                }
            }
            .tint(Color.bbAccent)
            .presentationDetents([.medium, .large])
            .presentationSizing(.form)
        }
        .sheet(isPresented: $showHistory) {
            NavigationStack {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 12) {
                        errors
                        ForEach(store.pending) { intent in
                            pendingRow(intent)
                                .padding(14)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .bbCardSurface(cornerRadius: 16)
                        }
                        ForEach(store.tasks, id: \.id) { task in
                            taskRow(task, showNotification: true)
                                .padding(14)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .bbCardSurface(cornerRadius: 16)
                        }
                        if store.tasks.isEmpty && store.pending.isEmpty {
                            Text("还没有记录")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                                .frame(maxWidth: .infinity, alignment: .center)
                                .padding(.vertical, 32)
                        }
                        if store.hasMore {
                            Button("加载更早的记录") { Task { await store.loadMore() } }
                                .font(.bbCaption)
                                .foregroundStyle(store.isLoadingMore ? Color.bbSubtext : Color.bbAccent)
                                .frame(minHeight: 44)
                                .disabled(store.isLoadingMore)
                        }
                    }
                    .padding(20)
                    .bbReadableWidth(760)
                }
                .refreshable { await store.refresh() }
                .navigationTitle("记录")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { showHistory = false }
                            .accessibilityLabel("完成")
                    }
                }
            }
            .tint(Color.bbAccent)
            .presentationDetents([.medium, .large])
            .presentationSizing(.form)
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
            Label("\(formattedTaskDatePrefix(intent.targetDate))请求状态未确认", systemImage: "questionmark.circle")
                .monospacedDigit()
            Button("再试一次") {
                Task {
                    guard isCurrentScope else { return }
                    let beforeIds = Set(store.tasks.map(\.id))
                    await store.resend(intent)
                    trackSessionTasks(excluding: beforeIds)
                }
            }
            .foregroundStyle((store.isSubmitting || !store.isLoaded) ? Color.bbSubtext : Color.bbAccent)
            .frame(minHeight: 44)
            .disabled(store.isSubmitting || !store.isLoaded)
        }.font(.bbCaption).foregroundStyle(Color.bbSubtext)
    }

    private func taskRow(_ task: Components.Schemas.SocialGenerationTask, showNotification: Bool) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Label(statusText(task), systemImage: statusSymbol(task.status))
                .monospacedDigit()
                .foregroundStyle(task.status == .failed ? Color.bbDanger : Color.bbSubtext)
            if let message = task.errorMessage {
                Text(SocialTaskCopy.errorMessage(message: message, code: task.errorCode))
                    .foregroundStyle(Color.bbSubtext)
                    .textSelection(.enabled)
            }
            if task.status == .failed, task.retryable {
                Button("再试一次") {
                    Task {
                        guard isCurrentScope else { return }
                        sessionTaskIds.insert(task.id)
                        await store.retry(task)
                    }
                }
                .foregroundStyle(store.isSubmitting ? Color.bbSubtext : Color.bbAccent)
                .frame(minHeight: 44)
                .disabled(store.isSubmitting)
            }
            if task.resultId != nil {
                Button(store.scope.kind == .diary ? "阅读日记" : "查看动态") {
                    showHistory = false
                    if let date = task.targetDate, store.scope.kind == .diary {
                        Task { if isCurrentScope { await store.openDiary(date: date) } }
                    } else { onOpenMoment() }
                }
                .foregroundStyle(Color.bbAccent)
                .frame(minHeight: 44)
            }
            if showNotification, task.status == .completed {
                SocialNotificationView(taskId: task.id)
            }
        }.font(.bbCaption).buttonStyle(.plain)
    }

    private func triggerDiary(date: String) async {
        guard isCurrentScope else { return }
        let beforeIds = Set(store.tasks.map(\.id))
        await store.writeDiary(date: date)
        trackSessionTasks(excluding: beforeIds)
    }

    private func triggerMoment() async {
        guard isCurrentScope else { return }
        let beforeIds = Set(store.tasks.map(\.id))
        await store.submit()
        trackSessionTasks(excluding: beforeIds)
    }

    private func trackSessionTasks(excluding previousIds: Set<String>) {
        for task in store.tasks where !previousIds.contains(task.id) || task.status == .queued || task.status == .running {
            sessionTaskIds.insert(task.id)
        }
    }

    private var dateString: String {
        CalendarStore.dateString(for: selectedDate, timeZone: appState.timezoneSelection.timeZone)
    }

    private func formattedTaskDatePrefix(_ targetDate: String?) -> String {
        guard let targetDate, !targetDate.isEmpty else { return "" }
        let formatted = CalendarGrid.shortDisplayDate(targetDate, timeZone: appState.timezoneSelection.timeZone)
        return "\(formatted) · "
    }

    private func statusText(_ task: Components.Schemas.SocialGenerationTask) -> String {
        let status: String
        switch task.status {
        case .queued: status = "等待开始"
        case .running: status = "TA 正在写…"
        case .completed: status = "已完成"
        case .failed: status = "这次没写出来"
        case .skipped: status = "这次没有生成"
        case .uncertain: status = "结果暂未确认"
        }
        return formattedTaskDatePrefix(task.targetDate) + status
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

    private func observe() async {
        guard scenePhase == .active, isCurrentScope else { return }
        store.loadLocal()
        repeat {
            await store.refresh()
            guard !Task.isCancelled, isCurrentScope else { return }
            for task in store.tasks where task.status == .queued || task.status == .running {
                sessionTaskIds.insert(task.id)
            }
            let completed = Set(store.tasks.filter { $0.status == .completed }.map(\.id))
            if !didSeedCompleted {
                seenCompleted = completed.subtracting(sessionTaskIds)
                didSeedCompleted = true
            }
            let newlyCompleted = completed.subtracting(seenCompleted)
            if !newlyCompleted.isEmpty {
                seenCompleted.formUnion(newlyCompleted)
                sessionTaskIds.formUnion(newlyCompleted)
                await onCompleted()
            }
            guard store.hasActiveTasks, store.errorMessage == nil else { return }
            do { try await Task.sleep(for: .seconds(2)) }
            catch { return }
        } while !Task.isCancelled
    }
}
