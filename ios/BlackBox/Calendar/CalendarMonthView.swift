import SwiftUI
import Networking
import DesignSystem

/// 月历页(三期,发现页入口):7 列网格 + 月份切换;日期格三类标记 ——
/// 日记小点(有日记的日期)/ 节日标记(农历区分)/ 纪念日标记;点纪念日
/// 弹编辑,点有日记的日期进当天日记详情;右上 + 新建纪念日。
struct CalendarMonthView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @ScaledMetric(relativeTo: .caption) private var dayCircleSize: CGFloat = 28
    @ScaledMetric(relativeTo: .caption2) private var markerSize: CGFloat = 6

    @State private var toast: BBToastMessage?
    @State private var store: CalendarStore?
    @State private var selectedDate: String?
    @State private var creatingOnDate: String?
    @State private var editingTarget: CalendarItem?
    @State private var diaryTarget: DiaryEntrySummary?
    @State private var loadingDiary = false
    @State private var generatingDiaryDate: String?
    @State private var diaryGenerationTask: Task<Void, Never>?
    @State private var failedDiaryTask: Components.Schemas.SocialGenerationTask?
    @State private var showMonthPicker = false
    @State private var pickerYear = Calendar(identifier: .gregorian).component(.year, from: .now)
    @State private var pickerMonth = Calendar(identifier: .gregorian).component(.month, from: .now)
    /// 页面错落入场标记（首次出现时置真，减弱动效下瞬时到位）。
    @State private var appeared = false

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 4), count: 7)

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("\(character.name)的日历")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        creatingOnDate = selectedDate ?? store?.todayString
                    } label: {
                        Image(systemName: "plus")
                    }
                    .accessibilityLabel("新建纪念日")
                    .keyboardShortcut("n", modifiers: .command)
                }
            }
            .task {
                if store == nil {
                    store = CalendarStore(
                        client: appState.client,
                        characterId: character.id,
                        timeZone: appState.timezoneSelection.timeZone,
                        onSessionExpired: { appState.noteSessionExpired() }
                    )
                }
                await store?.load()
                if selectedDate == nil, let store, store.phase == .loaded {
                    selectedDate = store.todayString
                }
                await restoreActiveDiaryTaskIfNeeded()
            }
            .sensoryFeedback(.selection, trigger: selectedDate)
            .onChange(of: appState.timezoneSelection) { _, selection in
                Task {
                    await store?.updateTimeZone(selection.timeZone)
                    if let store {
                        selectedDate = CalendarGrid.defaultSelectedDate(
                            year: store.year,
                            month: store.month,
                            today: store.todayString
                        )
                    }
                }
            }
            .onDisappear {
                // Cancel local polling; durable SwiftDataSocialGenerationIntents resumes on re-appear.
                diaryGenerationTask?.cancel()
                diaryGenerationTask = nil
                generatingDiaryDate = nil
            }
            .bbToast($toast)
            .sheet(isPresented: $showMonthPicker) {
                NavigationStack {
                    let currentYear = Calendar(identifier: .gregorian).component(.year, from: .now)
                    let minYear = min(2020, min(pickerYear, currentYear) - 2)
                    let maxYear = max(currentYear + 2, pickerYear + 1)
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
                    .navigationTitle("选择日历月份")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(role: .close) { showMonthPicker = false }
                                .accessibilityLabel("取消")
                        }
                        ToolbarItem(placement: .topBarTrailing) {
                            Button("查看") {
                                showMonthPicker = false
                                if let store {
                                    let targetYear = pickerYear
                                    let targetMonth = pickerMonth
                                    selectedDate = CalendarGrid.defaultSelectedDate(
                                        year: targetYear,
                                        month: targetMonth,
                                        today: store.todayString
                                    )
                                    Task {
                                        await store.selectMonth(year: targetYear, month: targetMonth)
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
            .navigationDestination(item: $diaryTarget) { entry in
                DiaryDetailView(
                    entry: entry, characterId: character.id, characterName: character.name,
                    memoryEnabled: character.memoryEnabled, client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() },
                    onDelete: { _ in
                        store?.removeDiaryDate(entry.date)
                        toast = BBToastMessage("日记已删除")
                    }
                )
            }
            .sheet(item: $editingTarget) { item in
                AnniversaryFormView(
                    character: character,
                    editing: item,
                    timeZone: appState.timezoneSelection.timeZone,
                    onSaved: {
                        editingTarget = nil
                        Task { await store?.reload() }
                    },
                    onDeleted: {
                        editingTarget = nil
                        Task { await store?.reload() }
                    }
                )
            }
            .sheet(item: Binding(
                get: { creatingOnDate.map { DateSelectionTarget(date: $0) } },
                set: { if $0 == nil { creatingOnDate = nil } }
            )) { target in
                AnniversaryFormView(
                    character: character,
                    editing: nil,
                    timeZone: appState.timezoneSelection.timeZone,
                    initialDate: target.date,
                    onSaved: {
                        creatingOnDate = nil
                        Task { await store?.reload() }
                    },
                    onDeleted: { creatingOnDate = nil }
                )
            }
    }

    /// sheet(item:) 需要 Identifiable 的轻量包装。
    struct DateSelectionTarget: Identifiable {
        let date: String
        var id: String { date }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            ScrollView {
                monthGrid(skeleton: true)
                    .bbReadableWidth(760)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("正在加载日历")
        case .failed:
            ScrollView {
                BBEmptyState(
                    title: "日历没加载出来",
                    message: "稍后再试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                .containerRelativeFrame(.vertical)
            }
            .refreshable { await store?.load() }
        case .loaded:
            ScrollView {
                VStack(spacing: 16) {
                    if let error = store?.errorMessage {
                        HStack(spacing: 8) {
                            Image(systemName: "exclamationmark.triangle")
                                .foregroundStyle(Color.bbDanger)
                                .accessibilityHidden(true)
                            Text(error)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbDanger)
                                .fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 0)
                            Button("重试") {
                                Task { await store?.reload() }
                            }
                            .font(.bbCaption.weight(.semibold))
                            .foregroundStyle(Color.bbAccent)
                            .frame(minWidth: 44, minHeight: 44)
                        }
                        .padding(.horizontal, 12)
                        .padding(.vertical, 6)
                        .background(Color.bbDanger.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                        .padding(.horizontal, 16)
                        .padding(.top, 12)
                    }
                    if let failed = failedDiaryTask {
                        failedDiaryBanner(failed)
                            .padding(.horizontal, 16)
                            .padding(.top, 12)
                    }
                    monthGrid(skeleton: false)
                    if let store, !store.upcomingAnniversaries.isEmpty {
                        upcomingAnniversariesCard(store.upcomingAnniversaries)
                            .padding(.horizontal, 16)
                    }
                    if let store, let selectedDate, isDate(selectedDate, in: store) {
                        selectedDayCard(date: selectedDate, store: store)
                            .padding(.horizontal, 16)
                    }
                }
                .padding(.bottom, 24)
                .bbReadableWidth(760)
            }
            .refreshable { await store?.reload() }
            .onAppear { appeared = true }
        }
    }

    private func monthGrid(skeleton: Bool) -> some View {
        VStack(spacing: 14) {
            monthHeader
            weekdayHeader
            LazyVGrid(columns: columns, spacing: 6) {
                if skeleton {
                    ForEach(0 ..< 42, id: \.self) { _ in
                        RoundedRectangle(cornerRadius: 8, style: .continuous)
                            .fill(Color.bbSeparator.opacity(0.35))
                            .frame(height: 44)
                    }
                } else if let store {
                    let cells = CalendarGrid.cells(
                        year: store.year,
                        month: store.month,
                        timeZone: store.timeZone
                    )
                    let today = store.todayString
                    ForEach(Array(cells.enumerated()), id: \.offset) { _, cell in
                        dayCell(cell, today: today, store: store)
                    }
                }
            }
            Divider().overlay(Color.bbSeparator)
            legendRow
        }
        .padding(14)
        .frame(maxWidth: .infinity)
        .bbCardSurface(cornerRadius: 16)
        .padding(.horizontal, 16)
        .padding(.top, 20)
        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
    }

    private var legendRow: some View {
        HStack(spacing: 16) {
            HStack(spacing: 4) {
                Image(systemName: "heart.fill")
                    .resizable()
                    .scaledToFit()
                    .frame(width: max(8, markerSize), height: max(8, markerSize))
                    .foregroundStyle(Color.bbDanger)
                Text("纪念日")
            }
            HStack(spacing: 4) {
                Image(systemName: "star.fill")
                    .resizable()
                    .scaledToFit()
                    .frame(width: max(8, markerSize), height: max(8, markerSize))
                    .foregroundStyle(Color.bbAccent)
                Text("节日")
            }
            HStack(spacing: 4) {
                Circle()
                    .fill(Color.bbSubtext)
                    .frame(width: max(6, markerSize), height: max(6, markerSize))
                Text("日记")
            }
            Spacer(minLength: 0)
        }
        .font(.caption2)
        .foregroundStyle(Color.bbSubtext)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("图例：心形代表纪念日，星形代表节日，圆点代表有日记")
    }

    private var isViewingCurrentMonth: Bool {
        guard let store else { return true }
        let prefix = String(format: "%04d-%02d-", store.year, store.month)
        return store.todayString.hasPrefix(prefix)
    }

    private func upcomingAnniversariesCard(_ items: [UpcomingAnniversary]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label("即将到来", systemImage: "heart.circle")
                .font(.bbCaption.weight(.semibold))
                .foregroundStyle(Color.bbSubtext)
            VStack(spacing: 0) {
                ForEach(Array(items.prefix(3).enumerated()), id: \.element.id) { index, upcoming in
                    Button {
                        editingTarget = upcoming.item
                    } label: {
                        HStack(spacing: 10) {
                            Image(systemName: "heart.fill")
                                .font(.footnote)
                                .foregroundStyle(Color.bbDanger)
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(upcoming.title)
                                    .font(.bbMessage)
                                    .foregroundStyle(Color.bbInk)
                                    .fixedSize(horizontal: false, vertical: true)
                                Text(CalendarGrid.shortDisplayDate(upcoming.date, timeZone: store?.timeZone ?? appState.timezoneSelection.timeZone))
                                    .font(.bbCaption)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbSubtext)
                            }
                            Spacer(minLength: 8)
                            Text(upcoming.countdownText)
                                .font(.bbCaption.weight(.medium))
                                .monospacedDigit()
                                .foregroundStyle(upcoming.daysUntil == 0 ? Color.bbDanger : Color.bbAccent)
                                .padding(.horizontal, 8)
                                .padding(.vertical, 4)
                                .background(
                                    (upcoming.daysUntil == 0 ? Color.bbDanger : Color.bbAccent).opacity(0.1),
                                    in: Capsule()
                                )
                        }
                        .padding(.vertical, 8)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel("\(upcoming.title)，\(upcoming.countdownText)，\(CalendarGrid.displayDate(upcoming.date))")
                    if index < min(items.count, 3) - 1 {
                        Divider().overlay(Color.bbSeparator)
                    }
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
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

    private var monthHeader: some View {
        HStack(spacing: 4) {
            Button {
                Task {
                    guard let store else { return }
                    let next = CalendarGrid.adjacent(year: store.year, month: store.month, delta: -1)
                    selectedDate = CalendarGrid.defaultSelectedDate(
                        year: next.year,
                        month: next.month,
                        today: store.todayString
                    )
                    await store.moveMonth(-1)
                }
            } label: {
                Image(systemName: "chevron.left")
                    .font(.body)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("上个月")
            Spacer(minLength: 0)
            Button {
                if let store {
                    pickerYear = store.year
                    pickerMonth = store.month
                    showMonthPicker = true
                }
            } label: {
                HStack(spacing: 6) {
                    Text(CalendarGrid.title(year: store?.year ?? 2026, month: store?.month ?? 1))
                        .font(.bbListTitle)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbInk)
                    if store?.isRefreshing == true {
                        ProgressView()
                            .controlSize(.small)
                            .accessibilityHidden(true)
                    } else {
                        Image(systemName: "chevron.down")
                            .font(.caption)
                            .foregroundStyle(Color.bbSubtext)
                            .accessibilityHidden(true)
                    }
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("选择日历月份")
            .accessibilityValue(CalendarGrid.title(year: store?.year ?? 2026, month: store?.month ?? 1))
            .accessibilityAddTraits(.isHeader)
            Spacer(minLength: 0)
            if !isViewingCurrentMonth {
                Button {
                    Task {
                        guard let store else { return }
                        selectedDate = store.todayString
                        await store.jumpToToday()
                    }
                } label: {
                    Text("今天")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minWidth: 44, minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("回到本月")
            }
            Button {
                Task {
                    guard let store else { return }
                    let next = CalendarGrid.adjacent(year: store.year, month: store.month, delta: 1)
                    selectedDate = CalendarGrid.defaultSelectedDate(
                        year: next.year,
                        month: next.month,
                        today: store.todayString
                    )
                    await store.moveMonth(1)
                }
            } label: {
                Image(systemName: "chevron.right")
                    .font(.body)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("下个月")
        }
    }

    private var weekdayHeader: some View {
        HStack(spacing: 4) {
            ForEach(Array(weekdaySymbols.enumerated()), id: \.offset) { _, symbol in
                Text(symbol)
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity)
            }
        }
        .accessibilityHidden(true)
    }

    private var weekdaySymbols: [String] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = Locale(identifier: "zh_CN")
        calendar.firstWeekday = 1
        calendar.timeZone = store?.timeZone ?? appState.timezoneSelection.timeZone
        return calendar.veryShortWeekdaySymbols
    }

    @ViewBuilder
    private func dayCell(_ cell: CalendarGrid.Cell, today: String, store: CalendarStore) -> some View {
        if !cell.isInMonth {
            VStack(spacing: 3) {
                Text("\(cell.day)")
                    .font(.bbCaption.monospacedDigit())
                    .foregroundStyle(Color.bbSubtext.opacity(0.35))
                    .frame(minWidth: dayCircleSize, minHeight: dayCircleSize)
                Spacer().frame(height: markerSize)
            }
            .frame(maxWidth: .infinity, minHeight: 44)
            .accessibilityHidden(true)
        } else {
            let date = CalendarGrid.dateString(year: store.year, month: store.month, day: cell.day)
            let isToday = date == today
            let dayItems = store.items(on: date)
            let hasAnniversary = dayItems.contains(where: { if case .anniversary = $0.kind { return true }; return false })
            let hasFestival = dayItems.contains(where: { if case .festival = $0.kind { return true }; return false })
            let hasDiary = store.hasDiary(on: date)
            let isSelected = selectedDate == date

            Button {
                selectedDate = date
            } label: {
                VStack(spacing: 3) {
                    Text("\(cell.day)")
                        .font(.bbCaption.monospacedDigit())
                        .fontWeight(isToday || isSelected ? .semibold : .regular)
                        .foregroundStyle(Color.bbInk)
                        .padding(2)
                        .frame(minWidth: dayCircleSize, minHeight: dayCircleSize)
                        .background {
                            if isToday {
                                Circle().fill(Color.bbAccentTint(for: colorScheme))
                            }
                        }
                        .overlay {
                            if isSelected {
                                Circle().strokeBorder(Color.bbAccent, lineWidth: 1.5)
                            }
                        }
                    // 形状 + 颜色双通道标记:心形纪念日 / 星形节日 / 圆点日记。
                    HStack(spacing: 3) {
                        if hasAnniversary {
                            Image(systemName: "heart.fill")
                                .resizable()
                                .scaledToFit()
                                .frame(width: markerSize, height: markerSize)
                                .foregroundStyle(Color.bbDanger)
                        }
                        if hasFestival {
                            Image(systemName: "star.fill")
                                .resizable()
                                .scaledToFit()
                                .frame(width: markerSize, height: markerSize)
                                .foregroundStyle(Color.bbAccent)
                        }
                        if hasDiary {
                            Circle()
                                .fill(Color.bbSubtext)
                                .frame(width: max(5, markerSize - 1), height: max(5, markerSize - 1))
                        }
                    }
                    .frame(height: max(6, markerSize))
                }
                .frame(maxWidth: .infinity, minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(dayAccessibilityLabel(day: cell.day, isToday: isToday, items: dayItems, hasDiary: hasDiary))
            .accessibilityAddTraits(isSelected ? .isSelected : [])
            .accessibilityHint("点按查看当天记录")
        }
    }

    private func dayAccessibilityLabel(day: Int, isToday: Bool, items: [CalendarItem], hasDiary: Bool) -> String {
        var parts = ["\(day)日"]
        if isToday { parts.append("今天") }
        if !items.isEmpty { parts.append(items.map(\.title).joined(separator: "、")) }
        if hasDiary { parts.append("有日记") }
        return parts.joined(separator: "，")
    }

    private func isDate(_ date: String, in store: CalendarStore) -> Bool {
        let prefix = String(format: "%04d-%02d-", store.year, store.month)
        return date.hasPrefix(prefix)
    }

    /// 选中日详情卡：统一呈现当天的所有纪念日、节日与日记入口，避免多事件互相遮蔽。
    private func selectedDayCard(date: String, store: CalendarStore) -> some View {
        let items = store.items(on: date)
        let anniversaries = items.filter { if case .anniversary = $0.kind { return true }; return false }
        let festivals = items.filter { if case .festival = $0.kind { return true }; return false }
        let hasDiary = store.hasDiary(on: date)
        let isFuture = CalendarGrid.isFutureDate(date, today: store.todayString)
        let isEmptyDay = anniversaries.isEmpty && festivals.isEmpty && !hasDiary

        return VStack(alignment: .leading, spacing: 10) {
            Text(CalendarGrid.displayDate(date))
                .font(.bbListTitle)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)
                .accessibilityAddTraits(.isHeader)

            if isEmptyDay {
                Text("这一天还没有记录")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                VStack(alignment: .leading, spacing: 0) {
                    if !isFuture {
                        Divider().overlay(Color.bbSeparator)
                        writeDiaryRow(for: date)
                    }
                    Divider().overlay(Color.bbSeparator)
                    recordAnniversaryRow(for: date)
                }
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(anniversaries) { item in
                        Button {
                            editingTarget = item
                        } label: {
                            HStack(spacing: 10) {
                                Image(systemName: "heart.fill")
                                    .font(.footnote)
                                    .foregroundStyle(Color.bbDanger)
                                    .accessibilityHidden(true)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(item.title)
                                        .font(.bbMessage)
                                        .foregroundStyle(Color.bbInk)
                                    if let note = item.note, !note.isEmpty {
                                        Text(note)
                                            .font(.bbCaption)
                                            .foregroundStyle(Color.bbSubtext)
                                            .lineLimit(2)
                                    }
                                }
                                Spacer(minLength: 8)
                                Image(systemName: "chevron.right")
                                    .font(.caption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .accessibilityHidden(true)
                            }
                            .padding(.vertical, 8)
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        Divider().overlay(Color.bbSeparator)
                    }

                    ForEach(festivals) { item in
                        HStack(spacing: 10) {
                            Image(systemName: "star.fill")
                                .font(.footnote)
                                .foregroundStyle(Color.bbAccent)
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 2) {
                                HStack(spacing: 6) {
                                    Text(item.title)
                                        .font(.bbMessage)
                                        .foregroundStyle(Color.bbInk)
                                    if case let .festival(isLunar) = item.kind {
                                        Text(isLunar ? "农历" : "公历")
                                            .font(.caption2)
                                            .foregroundStyle(Color.bbSubtext)
                                    }
                                }
                                if let note = item.note, !note.isEmpty {
                                    Text(note)
                                        .font(.bbCaption)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                            }
                            Spacer(minLength: 0)
                        }
                        .padding(.vertical, 8)
                        .frame(minHeight: 44)
                        .accessibilityElement(children: .combine)
                        Divider().overlay(Color.bbSeparator)
                    }

                    if hasDiary {
                        Button {
                            openDiary(on: date)
                        } label: {
                            HStack(spacing: 10) {
                                Image(systemName: "book")
                                    .font(.footnote)
                                    .foregroundStyle(Color.bbAccent)
                                    .accessibilityHidden(true)
                                Text("阅读当天日记")
                                    .font(.bbMessage)
                                    .foregroundStyle(Color.bbInk)
                                Spacer(minLength: 8)
                                if loadingDiary {
                                    ProgressView()
                                        .controlSize(.small)
                                        .accessibilityLabel("正在打开日记")
                                } else {
                                    Image(systemName: "chevron.right")
                                        .font(.caption)
                                        .foregroundStyle(Color.bbSubtext)
                                        .accessibilityHidden(true)
                                }
                            }
                            .padding(.vertical, 8)
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(loadingDiary)
                    } else if !isFuture {
                        writeDiaryRow(for: date)
                    }
                    Divider().overlay(Color.bbSeparator)
                    recordAnniversaryRow(for: date)
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private func recordAnniversaryRow(for date: String) -> some View {
        Button {
            creatingOnDate = date
        } label: {
            HStack(spacing: 10) {
                Image(systemName: "heart")
                    .font(.footnote)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                Text("记下这个日子")
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbAccent)
                Spacer(minLength: 8)
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .padding(.vertical, 8)
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func writeDiaryRow(for date: String) -> some View {
        let isWritingThisDay = generatingDiaryDate == date
        let isBusy = generatingDiaryDate != nil
        return Button {
            startWritingDiary(on: date)
        } label: {
            HStack(spacing: 10) {
                if isWritingThisDay {
                    ProgressView()
                        .controlSize(.small)
                        .accessibilityHidden(true)
                } else {
                    Image(systemName: "square.and.pencil")
                        .font(.footnote)
                        .foregroundStyle(isBusy ? Color.bbSubtext : Color.bbAccent)
                        .accessibilityHidden(true)
                }
                Text(isWritingThisDay ? "TA 正在写这天日记…" : "让 TA 写这天日记")
                    .font(.bbMessage)
                    .foregroundStyle(isBusy && !isWritingThisDay ? Color.bbSubtext : Color.bbInk)
                Spacer(minLength: 8)
                if !isWritingThisDay {
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(Color.bbSubtext)
                        .accessibilityHidden(true)
                }
            }
            .padding(.vertical, 8)
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(isBusy)
    }

    private func retryFailedDiaryTask(_ task: Components.Schemas.SocialGenerationTask) async {
        failedDiaryTask = nil
        let targetDate = task.targetDate ?? store?.todayString ?? CalendarStore.dateString(
            for: .now,
            timeZone: appState.timezoneSelection.timeZone
        )
        generatingDiaryDate = targetDate
        diaryGenerationTask?.cancel()
        diaryGenerationTask = Task {
            defer {
                generatingDiaryDate = nil
                diaryGenerationTask = nil
            }
            do {
                let retried = try await appState.client.retrySocialTask(id: task.id)
                persistDiaryIntent(task: retried, dateString: targetDate)
                await pollDiaryTask(retried)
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

    private func startWritingDiary(on date: String) {
        let today = store?.todayString ?? CalendarStore.dateString(
            for: .now,
            timeZone: appState.timezoneSelection.timeZone
        )
        guard !CalendarGrid.isFutureDate(date, today: today) else {
            toast = BBToastMessage("不能为未来日期写日记", isError: true)
            return
        }
        guard generatingDiaryDate == nil else { return }
        generatingDiaryDate = date
        failedDiaryTask = nil
        diaryGenerationTask?.cancel()
        diaryGenerationTask = Task {
            defer {
                generatingDiaryDate = nil
                diaryGenerationTask = nil
            }
            do {
                do {
                    let existing = try await appState.client.diaryEntry(characterId: character.id, date: date)
                    guard !Task.isCancelled else { return }
                    await store?.reload()
                    guard !Task.isCancelled else { return }
                    diaryTarget = DiaryEntrySummary(existing)
                    return
                } catch APIError.http(let status, _, _, _) where status == 404 {
                    // 当天尚未写日记，继续发起写作任务。
                }

                let task = try await appState.client.generateDiary(
                    characterId: character.id,
                    date: date,
                    idempotencyKey: IdempotencyKey.make()
                )
                persistDiaryIntent(task: task, dateString: date)
                await pollDiaryTask(task)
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

    private func pollDiaryTask(_ initial: Components.Schemas.SocialGenerationTask) async {
        var task = initial
        do {
            while !Task.isCancelled, task.status == .queued || task.status == .running {
                try await Task.sleep(for: .seconds(2))
                guard !Task.isCancelled else { return }
                task = try await appState.client.socialTask(id: task.id)
                persistDiaryIntent(task: task, dateString: task.targetDate)
            }
            guard !Task.isCancelled else { return }
            switch task.status {
            case .completed:
                failedDiaryTask = nil
                await store?.reload()
                guard !Task.isCancelled else { return }
                toast = BBToastMessage("日记写好了")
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
        guard generatingDiaryDate == nil,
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
            generatingDiaryDate = targetDate
            diaryGenerationTask?.cancel()
            diaryGenerationTask = Task {
                defer {
                    generatingDiaryDate = nil
                    diaryGenerationTask = nil
                }
                await pollDiaryTask(active)
            }
        }
    }

    private func openDiary(on date: String) {
        guard !loadingDiary else { return }
        loadingDiary = true
        Task {
            defer { loadingDiary = false }
            do {
                let list = try await appState.client.listDiaryEntries(
                    characterId: character.id, from: date, to: date
                )
                if let entry = list.entries.first {
                    diaryTarget = DiaryEntrySummary(entry)
                } else { toast = BBToastMessage("当天日记已不存在，请刷新日历", isError: true) }
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch {
                toast = BBToastMessage("日记没有加载出来，请重试", isError: true)
            }
        }
    }
}

/// 新建 / 编辑纪念日(title + 日期 + 备注),编辑态带删除与记忆同步状态。
struct AnniversaryFormView: View {
    let character: CharacterSummary
    /// 编辑目标(nil = 新建);纪念日真实 UUID 保存在 CalendarItem.eventId。
    let editing: CalendarItem?
    let timeZone: TimeZone
    var initialDate: String?
    let onSaved: () -> Void
    let onDeleted: () -> Void

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    private enum Field: Hashable {
        case title
        case note
    }

    @State private var title = ""
    @State private var note = ""
    @State private var date = Date.now
    @State private var initialTitle = ""
    @State private var initialNote = ""
    @State private var initialDateString = ""
    @State private var didFillInitial = false
    @State private var isSaving = false
    @State private var isDeleting = false
    @State private var showDeleteConfirm = false
    @State private var confirmingDiscard = false
    @State private var isRetryingSync = false
    @State private var syncStatus: String?
    @State private var saveFeedbackCount = 0
    @State private var toast: BBToastMessage?
    @FocusState private var focusedField: Field?

    private var editingId: String? {
        editing?.eventId
    }

    private var hasChanges: Bool {
        guard didFillInitial else { return false }
        let currentDate = CalendarStore.dateString(for: date, timeZone: timeZone)
        return title != initialTitle || note != initialNote || currentDate != initialDateString
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    fieldCard(title: "标题") {
                        TextField("比如：在一起纪念日", text: $title)
                            .font(.bbMessage)
                            .accessibilityLabel("纪念日标题")
                            .focused($focusedField, equals: .title)
                            .submitLabel(.next)
                            .onSubmit { focusedField = .note }
                    }
                    VStack(alignment: .leading, spacing: 8) {
                        Text("日期")
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        DatePicker(
                            "日期",
                            selection: $date,
                            displayedComponents: .date
                        )
                        .datePickerStyle(.compact)
                        .labelsHidden()
                    }
                    .padding(14)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .bbCardSurface(cornerRadius: 16)
                    fieldCard(title: "备注") {
                        TextField("可选", text: $note, axis: .vertical)
                            .font(.bbMessage)
                            .accessibilityLabel("纪念日备注")
                            .focused($focusedField, equals: .note)
                            .lineLimit(1 ... 3)
                    }
                    if let editing, shouldShowSyncCard(editing) {
                        syncCard(editing)
                    }
                    BBPrimaryButton(editing == nil ? "创建" : "保存", isLoading: isSaving, isDisabled: trimmedTitle.isEmpty || isDeleting) {
                        Task { await save() }
                    }
                    .padding(.top, 4)
                    if editing != nil {
                        Button(role: .destructive) {
                            showDeleteConfirm = true
                        } label: {
                            Group {
                                if isDeleting {
                                    ProgressView()
                                        .accessibilityLabel("正在删除")
                                } else {
                                    Text("删除纪念日")
                                        .font(.bbCaption)
                                        .foregroundStyle(Color.bbDanger)
                                }
                            }
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .contentShape(Rectangle())
                        }
                        .disabled(isSaving || isDeleting)
                        .padding(.top, 2)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
                .bbReadableWidth(560)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(editing == nil ? "新建纪念日" : "编辑纪念日")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .accessibilityLabel("取消")
                    .disabled(isSaving || isDeleting)
                }
            }
            .onAppear(perform: fillInitial)
            .environment(\.calendar, pickerCalendar)
            .environment(\.timeZone, timeZone)
            .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃修改", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .alert("删除纪念日？", isPresented: $showDeleteConfirm) {
                Button("删除", role: .destructive) {
                    Task { await remove() }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("删除后，TA 也会淡忘这条纪念日记录")
            }
            .bbToast($toast)
            .sensoryFeedback(.success, trigger: saveFeedbackCount)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .interactiveDismissDisabled(hasChanges || isSaving || isDeleting)
    }

    private func fieldCard<Content: View>(title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            content()
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
                .background(
                    Color.bbBackground,
                    in: ConcentricRectangle(corners: .concentric(minimum: 10), isUniform: true)
                )
                .overlay {
                    ConcentricRectangle(corners: .concentric(minimum: 10), isUniform: true)
                        .stroke(Color.bbSeparator, lineWidth: 0.5)
                }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    /// 记忆同步状态卡（编辑态）：仅在失败 / 同步中 / 等待同步时展示，已完成时静默隐藏。
    private func shouldShowSyncCard(_ item: CalendarItem) -> Bool {
        let status = syncStatus ?? item.memorySyncStatus
        return status == "failed" || status == "processing" || status == "pending"
    }

    @ViewBuilder
    private func syncCard(_ item: CalendarItem) -> some View {
        let status = syncStatus ?? item.memorySyncStatus
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "brain")
                    .font(.footnote)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                Text("TA 的记忆同步")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Spacer()
                Text(Self.syncLabel(status))
                    .font(.bbCaption)
                    .foregroundStyle(status == "failed" ? Color.bbDanger : Color.bbSubtext)
            }
            if status == "failed" {
                Button {
                    Task { await retrySync() }
                } label: {
                    Text(isRetryingSync ? "重试中…" : "重试同步")
                        .font(.bbCaption)
                        .foregroundStyle(isRetryingSync ? Color.bbSubtext : Color.bbAccent)
                        .frame(minHeight: 44, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(isRetryingSync)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private static func syncLabel(_ status: String?) -> String {
        switch status {
        case "completed": "已同步"
        case "processing": "同步中"
        case "pending": "等待同步"
        case "failed": "同步失败"
        default: "—"
        }
    }

    // MARK: - 动作

    private var trimmedTitle: String {
        title.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var pickerCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        calendar.locale = Locale(identifier: "zh_CN")
        return calendar
    }

    private func fillInitial() {
        guard !didFillInitial else { return }
        if let editing {
            title = editing.title
            note = editing.note ?? ""
            if let parsed = CalendarStore.date(from: editing.date, timeZone: timeZone) {
                date = parsed
            }
            syncStatus = editing.memorySyncStatus
        } else if let initialDate, let parsed = CalendarStore.date(from: initialDate, timeZone: timeZone) {
            date = parsed
        }
        initialTitle = title
        initialNote = note
        initialDateString = CalendarStore.dateString(for: date, timeZone: timeZone)
        didFillInitial = true
    }

    private func save() async {
        guard !isSaving, !trimmedTitle.isEmpty else { return }
        isSaving = true
        defer { isSaving = false }
        let dateString = CalendarStore.dateString(for: date, timeZone: timeZone)
        let noteText = note.trimmingCharacters(in: .whitespacesAndNewlines)
        do {
            if let editingId {
                _ = try await appState.client.updateAnniversary(
                    characterId: character.id,
                    eventId: editingId,
                    title: trimmedTitle,
                    date: dateString,
                    note: noteText.isEmpty ? nil : noteText,
                    clearNote: noteText.isEmpty
                )
            } else {
                _ = try await appState.client.createAnniversary(
                    characterId: character.id,
                    title: trimmedTitle,
                    date: dateString,
                    note: noteText.isEmpty ? nil : noteText
                )
            }
            saveFeedbackCount += 1
            onSaved()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没保存上，稍后再试", isError: true)
        }
    }

    private func remove() async {
        guard let editingId, !isDeleting else { return }
        isDeleting = true
        defer { isDeleting = false }
        do {
            try await appState.client.deleteAnniversary(characterId: character.id, eventId: editingId)
            onDeleted()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    private func retrySync() async {
        guard let editingId, !isRetryingSync else { return }
        isRetryingSync = true
        defer { isRetryingSync = false }
        do {
            let updated = try await appState.client.retryAnniversaryMemorySync(
                characterId: character.id, eventId: editingId
            )
            syncStatus = updated.memorySyncStatus
            toast = BBToastMessage("已重新开始同步")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("重试没成功，稍后再试", isError: true)
        }
    }
}
