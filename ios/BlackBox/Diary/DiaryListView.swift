import SwiftUI
import Networking
import DesignSystem

/// 按月份阅读日记，加载状态与错误归属到当前月份。
struct DiaryListView: View {
    let character: CharacterSummary
    /// Deep Link 传入的指定日期（`YYYY-MM-DD`），首次进入自动定位该月并打开详情。
    var initialDate: String? = nil

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: DiaryStore?
    @State private var detailTarget: DiaryEntrySummary?
    @State private var hasConsumedInitialDate = false
    @State private var showAutomation = false
    @State private var showDateSelection = false
    @State private var pickerYear = Calendar(identifier: .gregorian).component(.year, from: .now)
    @State private var pickerMonth = Calendar(identifier: .gregorian).component(.month, from: .now)
    @State private var showWriteDiarySheet = false
    @State private var writeDiaryDate = Date.now
    @State private var writingDiaryDate: String?
    @State private var writingTask: Task<Void, Never>?
    @State private var failedDiaryTask: Components.Schemas.SocialGenerationTask?
    @State private var searchText = ""
    @State private var toast: BBToastMessage?
    /// 页面错落入场标记（首次出现时置真，减弱动效下瞬时到位）。
    @State private var appeared = false

    private var zhCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = Locale(identifier: "zh_CN")
        calendar.timeZone = appState.timezoneSelection.timeZone
        return calendar
    }

    private var currentYearInSelectedTimeZone: Int {
        zhCalendar.component(.year, from: .now)
    }

    var body: some View {
        VStack(spacing: 0) {
            if let store {
                monthHeader(store)
            }
            if let writingDiaryDate {
                writingPill(for: writingDiaryDate)
                    .padding(.top, 12)
                    .padding(.horizontal, 16)
                    .transition(reduceMotion ? .opacity : .opacity.combined(with: .move(edge: .top)))
            }
            if let failed = failedDiaryTask {
                failedDiaryBanner(failed)
                    .padding(.top, 10)
                    .padding(.horizontal, 16)
            }
            content
        }
            .animation(reduceMotion ? nil : .easeOut(duration: 0.2), value: writingDiaryDate)
            .bbPaperBackdrop()
            .navigationTitle("\(character.name)的日记")
            .navigationBarTitleDisplayMode(.inline)
            .searchable(text: $searchText, prompt: "搜索日记")
            .onSubmit(of: .search) {
                Task { await store?.setSearchQuery(searchText) }
            }
            .task(id: searchText) {
                guard let store else { return }
                let trimmed = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
                guard trimmed != store.searchQuery else { return }
                if !trimmed.isEmpty {
                    try? await Task.sleep(for: .milliseconds(300))
                    guard !Task.isCancelled else { return }
                }
                await store.setSearchQuery(searchText)
            }
            // 二级页：push 进来时隐藏底部 Tab 栏（返回时 SwiftUI 自动恢复）。
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button {
                        writeDiaryDate = .now
                        showWriteDiarySheet = true
                    } label: {
                        Image(systemName: "square.and.pencil")
                    }
                    .disabled(writingDiaryDate != nil)
                    .accessibilityLabel("让 TA 写日记")

                    Button { showAutomation = true } label: {
                        Image(systemName: "calendar.badge.clock")
                    }
                    .accessibilityLabel("自动写日记与发动态")
                }
            }
            .sheet(isPresented: $showAutomation) {
                CharacterAutomationView(characterId: character.id, client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }) { _ in }
            }
            .sheet(isPresented: $showWriteDiarySheet) {
                NavigationStack {
                    ScrollView {
                        VStack(spacing: 16) {
                            DatePicker(
                                "日记日期",
                                selection: $writeDiaryDate,
                                in: ...Date.now,
                                displayedComponents: .date
                            )
                                .datePickerStyle(.graphical)
                                .environment(\.calendar, zhCalendar)
                                .environment(\.timeZone, appState.timezoneSelection.timeZone)
                            BBPrimaryButton("让 TA 写这一天", isLoading: writingDiaryDate != nil) {
                                let target = CalendarStore.dateString(
                                    for: writeDiaryDate,
                                    timeZone: appState.timezoneSelection.timeZone
                                )
                                showWriteDiarySheet = false
                                startWritingDiary(dateString: target)
                            }
                        }
                        .padding(20)
                        .bbReadableWidth(520)
                    }
                    .navigationTitle("让 TA 写日记")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(role: .close) { showWriteDiarySheet = false }
                                .accessibilityLabel("关闭")
                        }
                    }
                }
                .tint(Color.bbAccent)
                .presentationDetents([.medium, .large])
                .presentationSizing(.form)
            }
            .sheet(isPresented: $showDateSelection) {
                NavigationStack {
                    let currentYear = currentYearInSelectedTimeZone
                    let minYear = min(2020, min(pickerYear, currentYear) - 2)
                    let maxYear = max(currentYear + 1, pickerYear + 1)
                    let wheelRow = HStack(spacing: 0) {
                        Picker("年份", selection: $pickerYear) {
                            ForEach(minYear ... maxYear, id: \.self) { year in
                                Text("\(year)年")
                                    .monospacedDigit()
                                    .tag(year)
                            }
                        }
                        .pickerStyle(.wheel)
                        .accessibilityLabel("年份")
                        Picker("月份", selection: $pickerMonth) {
                            ForEach(1 ... 12, id: \.self) { month in
                                Text("\(month)月")
                                    .monospacedDigit()
                                    .tag(month)
                            }
                        }
                        .pickerStyle(.wheel)
                        .accessibilityLabel("月份")
                    }
                    .padding(.horizontal, 16)

                    ViewThatFits(in: .vertical) {
                        wheelRow
                        ScrollView {
                            wheelRow
                        }
                    }
                    .navigationTitle("选择日记月份")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(role: .close) { showDateSelection = false }
                                .accessibilityLabel("取消")
                        }
                        ToolbarItem(placement: .topBarTrailing) {
                            Button("查看") {
                                showDateSelection = false
                                if let store {
                                    let delta = (pickerYear - store.year) * 12 + (pickerMonth - store.month)
                                    if delta != 0 {
                                        Task { await store.moveMonth(delta) }
                                    }
                                }
                            }
                            .fontWeight(.semibold)
                            .foregroundStyle(Color.bbAccent)
                        }
                    }
                }
                .tint(Color.bbAccent)
                .presentationDetents([.medium, .large])
                .presentationSizing(.form)
            }
            .task(id: appState.timezoneSelection) { await prepareAndLoad() }
            .refreshable { await store?.load() }
            .onDisappear {
                // Cancel local polling; durable SwiftDataSocialGenerationIntents resumes on re-appear.
                writingTask?.cancel()
                writingTask = nil
                writingDiaryDate = nil
            }
            .bbToast($toast)
            .navigationDestination(item: $detailTarget) { entry in
                DiaryDetailView(
                    entry: entry,
                    characterId: character.id,
                    characterName: character.name,
                    memoryEnabled: character.memoryEnabled,
                    client: appState.client,
                    orderedEntries: store?.entries ?? [entry],
                    onSessionExpired: { appState.noteSessionExpired() },
                    onUpdate: { store?.noteUpdated($0) },
                    onDelete: { deletedId in
                        store?.removeEntry(id: deletedId)
                        toast = BBToastMessage("日记已删除")
                    },
                    onRegenerate: { target in
                        startWritingDiary(dateString: target.date, force: true)
                    }
                )
            }
    }

    private func writingPill(for dateString: String) -> some View {
        let displayDate = CalendarGrid.shortDisplayDate(
            dateString,
            timeZone: appState.timezoneSelection.timeZone
        )
        return HStack(spacing: 8) {
            ProgressView()
                .controlSize(.small)
                .accessibilityHidden(true)
            Text("TA 正在写 \(displayDate) 的日记…")
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(Color.bbCard, in: Capsule())
        .overlay {
            Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("TA 正在写 \(displayDate) 的日记")
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .failed:
            ScrollView {
                BBEmptyState(
                    title: "日记没加载出来",
                    message: "稍后再试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                .containerRelativeFrame(.vertical)
            }
        case .loaded:
            if let store, !store.entries.isEmpty {
                entryList(store)
            } else if let store, !store.searchQuery.isEmpty {
                ScrollView {
                    BBEmptyState(
                        symbol: "magnifyingglass",
                        title: "没有找到相关日记",
                        message: "换个关键词试试，或清除搜索查看本月全部日记",
                        actionTitle: "清除搜索"
                    ) {
                        searchText = ""
                        Task { await store.setSearchQuery("") }
                    }
                    .containerRelativeFrame(.vertical)
                }
            } else {
                ScrollView {
                    VStack(spacing: 0) {
                        switch store?.monthPosition ?? .current {
                        case .current:
                            BBEmptyState(
                                symbol: "book.closed",
                                title: "这个月还没有日记",
                                message: "让 TA 写下今天的心情吧"
                            )
                            BBPrimaryButton("让 TA 写今天", isLoading: writingDiaryDate != nil) {
                                let today = CalendarStore.dateString(
                                    for: .now,
                                    timeZone: appState.timezoneSelection.timeZone
                                )
                                startWritingDiary(dateString: today)
                            }
                            .padding(.horizontal, 32)
                            .bbReadableWidth(520)
                            .padding(.bottom, 72)
                        case .past:
                            BBEmptyState(
                                symbol: "book.closed",
                                title: "这个月还没有日记",
                                message: "选一天让 TA 补写这月的回忆吧"
                            )
                            BBPrimaryButton("让 TA 补写这月日记", isLoading: writingDiaryDate != nil) {
                                writeDiaryDate = store?.defaultWriteDate() ?? .now
                                showWriteDiarySheet = true
                            }
                            .padding(.horizontal, 32)
                            .bbReadableWidth(520)
                            .padding(.bottom, 72)
                        case .future:
                            BBEmptyState(
                                symbol: "calendar",
                                title: "这一月还没有到来",
                                message: "等时间到了再让 TA 写吧"
                            )
                        }
                    }
                    .containerRelativeFrame(.vertical)
                }
            }
        }
    }

    private func monthHeader(_ store: DiaryStore) -> some View {
        HStack(spacing: 8) {
            Button {
                Task { await store.moveMonth(-1) }
            } label: {
                Image(systemName: "chevron.left")
                    .frame(width: 44, height: 44)
            }
            .accessibilityLabel("上个月")
            Spacer(minLength: 0)
            Button {
                pickerYear = store.year
                pickerMonth = store.month
                showDateSelection = true
            } label: {
                Label(CalendarGrid.title(year: store.year, month: store.month), systemImage: "chevron.down")
                    .font(.bbListTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
                    .frame(minHeight: 44)
            }
            .accessibilityLabel("选择日记月份")
            .accessibilityValue(CalendarGrid.title(year: store.year, month: store.month))
            Spacer(minLength: 0)
            if !store.isViewingCurrentMonth {
                Button {
                    Task { await store.jumpToCurrentMonth() }
                } label: {
                    Text("本月")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minWidth: 44, minHeight: 44)
                        .contentShape(Rectangle())
                }
                .accessibilityLabel("回到本月")
            }
            Button {
                Task { await store.moveMonth(1) }
            } label: {
                Image(systemName: "chevron.right")
                    .frame(width: 44, height: 44)
            }
            .accessibilityLabel("下个月")
        }
        .buttonStyle(.plain)
        .foregroundStyle(Color.bbAccent)
        .padding(.horizontal, 12)
        .bbReadableWidth(760)
        .overlay(alignment: .bottom) {
            Divider().overlay(Color.bbSeparator)
        }
    }

    private var skeleton: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(0 ..< 3, id: \.self) { index in
                    VStack(alignment: .leading, spacing: 8) {
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(width: 110, height: 13)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 15)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator.opacity(0.6))
                            .frame(height: 15)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 12)
                    if index < 2 {
                        Divider().overlay(Color.bbSeparator)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载日记")
    }

    private func entryList(_ store: DiaryStore) -> some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                if let error = store.errorMessage {
                    Button {
                        Task { await store.load() }
                    } label: {
                        Label(error, systemImage: "exclamationmark.triangle")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbDanger)
                            .frame(minHeight: 44, alignment: .leading)
                    }
                    .buttonStyle(.plain)
                }
                ForEach(store.entries) { entry in
                    Button {
                        detailTarget = entry
                    } label: {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(entry.displayDate)
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                            Text(DiaryEntrySummary.previewSummary(entry.excerpt, maxCharacters: 96))
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbInk)
                                .fixedSize(horizontal: false, vertical: true)
                                .multilineTextAlignment(.leading)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                        .padding(.vertical, 12)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    if entry.id != store.entries.last?.id {
                        Divider().overlay(Color.bbSeparator)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
        .onAppear { appeared = true }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = DiaryStore(
                client: appState.client,
                characterId: character.id,
                diaryEnabled: character.diaryEnabled,
                memoryEnabled: character.memoryEnabled,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        if let initialDate, !hasConsumedInitialDate {
            hasConsumedInitialDate = true
            await reloadMonth(for: initialDate)
            if let loaded = store?.entries.first(where: { $0.date == initialDate }) {
                detailTarget = loaded
            } else if let fetched = try? await appState.client.diaryEntry(
                characterId: character.id,
                date: initialDate
            ) {
                detailTarget = DiaryEntrySummary(fetched)
            }
            return
        }
        await store?.load(timeZone: appState.timezoneSelection.timeZone)
        await restoreActiveDiaryTaskIfNeeded()
    }

    private func failedDiaryBanner(_ task: Components.Schemas.SocialGenerationTask) -> some View {
        HStack(spacing: 8) {
            Image(systemName: "exclamationmark.triangle")
                .foregroundStyle(Color.bbDanger)
                .accessibilityHidden(true)
            Text(SocialTaskCopy.errorMessage(message: task.errorMessage, code: task.errorCode))
                .font(.bbCaption)
                .foregroundStyle(Color.bbDanger)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if task.retryable {
                Button("重试") {
                    Task { await retryFailedDiaryTask(task) }
                }
                .font(.bbCaption.weight(.semibold))
                .foregroundStyle(Color.bbAccent)
                .frame(minWidth: 44, minHeight: 44)
            }
            Button {
                failedDiaryTask = nil
            } label: {
                Image(systemName: "xmark")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 44, height: 44)
            }
            .accessibilityLabel("关闭提示")
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 6)
        .background(Color.bbDanger.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }

    private func retryFailedDiaryTask(_ task: Components.Schemas.SocialGenerationTask) async {
        failedDiaryTask = nil
        writingDiaryDate = task.targetDate ?? CalendarStore.dateString(
            for: .now,
            timeZone: appState.timezoneSelection.timeZone
        )
        writingTask?.cancel()
        writingTask = Task {
            defer {
                writingDiaryDate = nil
                writingTask = nil
            }
            do {
                let retried = try await appState.client.retrySocialTask(id: task.id)
                persistDiaryIntent(task: retried, dateString: task.targetDate)
                await pollDiaryTask(retried, dateString: writingDiaryDate ?? "")
            } catch is CancellationError {
                return
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch {
                failedDiaryTask = task
                toast = BBToastMessage("重试没成功，稍后再试", isError: true)
            }
        }
    }

    private func startWritingDiary(dateString: String, force: Bool = false) {
        let today = CalendarStore.dateString(for: .now, timeZone: appState.timezoneSelection.timeZone)
        guard !CalendarGrid.isFutureDate(dateString, today: today) else {
            toast = BBToastMessage("不能为未来日期写日记", isError: true)
            return
        }
        guard writingDiaryDate == nil else { return }
        writingDiaryDate = dateString
        failedDiaryTask = nil
        writingTask?.cancel()
        writingTask = Task {
            defer {
                writingDiaryDate = nil
                writingTask = nil
            }
            do {
                if !force {
                    do {
                        let existing = try await appState.client.diaryEntry(characterId: character.id, date: dateString)
                        guard !Task.isCancelled else { return }
                        await reloadMonth(for: dateString)
                        guard !Task.isCancelled else { return }
                        detailTarget = DiaryEntrySummary(existing)
                        return
                    } catch APIError.http(let status, _, _, _) where status == 404 {
                        // 当天尚未写日记，继续发起写作任务。
                    }
                }

                let task: Components.Schemas.SocialGenerationTask
                if force {
                    task = try await appState.client.regenerateDiary(
                        characterId: character.id,
                        date: dateString,
                        idempotencyKey: IdempotencyKey.make()
                    )
                } else {
                    task = try await appState.client.generateDiary(
                        characterId: character.id,
                        date: dateString,
                        idempotencyKey: IdempotencyKey.make()
                    )
                }
                persistDiaryIntent(task: task, dateString: dateString)
                await pollDiaryTask(task, dateString: dateString)
            } catch is CancellationError {
                return
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch let error as APIError {
                toast = BBToastMessage(error.userFacingMessage, isError: true)
            } catch {
                toast = BBToastMessage("这次没写出来，稍后再试", isError: true)
            }
        }
    }

    private func pollDiaryTask(_ initial: Components.Schemas.SocialGenerationTask, dateString: String) async {
        var task = initial
        do {
            while !Task.isCancelled, task.status == .queued || task.status == .running {
                try await Task.sleep(for: .seconds(2))
                guard !Task.isCancelled else { return }
                task = try await appState.client.socialTask(id: task.id)
                persistDiaryIntent(task: task, dateString: dateString)
            }
            guard !Task.isCancelled else { return }
            switch task.status {
            case .completed:
                failedDiaryTask = nil
                await reloadMonth(for: dateString)
                guard !Task.isCancelled else { return }
                toast = BBToastMessage("日记写好了")
                if detailTarget == nil {
                    if let loaded = store?.entries.first(where: { $0.date == dateString }) {
                        detailTarget = loaded
                    } else if let fetched = try? await appState.client.diaryEntry(
                        characterId: character.id,
                        date: dateString
                    ) {
                        detailTarget = DiaryEntrySummary(fetched)
                    }
                }
            case .failed:
                failedDiaryTask = task
                let message = SocialTaskCopy.errorMessage(message: task.errorMessage, code: task.errorCode)
                toast = BBToastMessage(message, isError: true)
            case .skipped:
                toast = BBToastMessage("TA 这一天暂时没有写日记")
            case .uncertain:
                toast = BBToastMessage("写作状态暂未确认，下拉刷新看看")
            case .queued, .running:
                break
            }
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("写作状态暂时没刷出来，下拉刷新看看", isError: true)
        }
    }

    private func persistDiaryIntent(task: Components.Schemas.SocialGenerationTask, dateString: String?) {
        guard let container = appState.modelContainer, let userId = appState.identity.userId else { return }
        let scope = SocialGenerationScope(
            server: ServerIdentity.storageKey(for: appState.client.baseURL),
            userId: userId,
            characterId: character.id,
            kind: .diary
        )
        let persistence = SwiftDataSocialGenerationIntents(container: container)
        let existing = (try? persistence.load(scope: scope))?.first(where: { $0.task?.id == task.id })
        var intent = existing ?? SocialGenerationIntent(
            id: task.id,
            scope: scope,
            targetDate: dateString ?? task.targetDate,
            createdAt: task.createdAt,
            task: task
        )
        intent.task = task
        try? persistence.save(intent)
    }

    private func restoreActiveDiaryTaskIfNeeded() async {
        guard writingDiaryDate == nil,
              let container = appState.modelContainer,
              let userId = appState.identity.userId else { return }
        let scope = SocialGenerationScope(
            server: ServerIdentity.storageKey(for: appState.client.baseURL),
            userId: userId,
            characterId: character.id,
            kind: .diary
        )
        let persistence = SwiftDataSocialGenerationIntents(container: container)
        guard let intents = try? persistence.load(scope: scope) else { return }
        if let active = intents
            .compactMap(\.task)
            .filter({ $0.status == .queued || $0.status == .running })
            .sorted(by: { $0.createdAt > $1.createdAt })
            .first,
           let targetDate = active.targetDate {
            writingDiaryDate = targetDate
            writingTask?.cancel()
            writingTask = Task {
                defer {
                    writingDiaryDate = nil
                    writingTask = nil
                }
                await pollDiaryTask(active, dateString: targetDate)
            }
        }
    }

    private func reloadMonth(for dateString: String) async {
        guard let store else { return }
        let timeZone = appState.timezoneSelection.timeZone
        if let parsed = CalendarStore.date(from: dateString, timeZone: timeZone) {
            var calendar = Calendar(identifier: .gregorian)
            calendar.timeZone = timeZone
            let targetYear = calendar.component(.year, from: parsed)
            let targetMonth = calendar.component(.month, from: parsed)
            if targetYear != store.year || targetMonth != store.month {
                await store.selectMonth(containing: parsed)
                return
            }
        }
        await store.load()
    }
}

#Preview("浅色") {
    NavigationStack {
        DiaryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        DiaryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.dark)
}
