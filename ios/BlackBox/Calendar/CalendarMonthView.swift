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

    @State private var diaryError: BBToastMessage?
    @State private var store: CalendarStore?
    @State private var selectedDate: String?
    @State private var creatingOnDate: String?
    @State private var editingTarget: CalendarItem?
    @State private var diaryTarget: DiaryEntrySummary?
    @State private var loadingDiary = false
    /// 页面错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    @State private var appeared = false

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 4), count: 7)

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("TA 的日历")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .onAppear { appeared = true }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        creatingOnDate = selectedDate ?? store?.todayString
                    } label: {
                        Image(systemName: "plus")
                    }
                    .accessibilityLabel("新建纪念日")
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
            }
            .onChange(of: appState.timezoneSelection) { _, selection in
                Task { await store?.updateTimeZone(selection.timeZone) }
            }
            .bbToast($diaryError)
            .navigationDestination(item: $diaryTarget) { entry in
                DiaryDetailView(
                    entry: entry, characterName: character.name, memoryEnabled: character.memoryEnabled,
                    onRetryMemorySync: { entryId in
                        do { return DiaryEntrySummary(try await appState.client.retryDiaryMemorySync(entryId: entryId)) }
                        catch Networking.APIError.unauthenticated { appState.noteSessionExpired(); return nil }
                        catch { return nil }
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
            ScrollView { monthGrid(skeleton: true) }
        case .failed:
            BBEmptyState(
                title: "日历没加载出来",
                message: "稍后再试",
                actionTitle: "重试"
            ) { Task { await store?.load() } }
        case .loaded:
            ScrollView {
                monthGrid(skeleton: false)
            }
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
                        dayCell(cell, today: today, skeleton: false)
                    }
                }
            }
            if loadingDiary {
                ProgressView().controlSize(.small).padding(.top, 8)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 暖白卡片落在纸面底上的发丝线勾边,与伙伴主页区块卡同一笔法。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 20)
        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
    }

    private var monthHeader: some View {
        HStack(spacing: 16) {
            Button {
                Task { await store?.moveMonth(-1) }
            } label: {
                Image(systemName: "chevron.left")
                    .font(.body)
                    .foregroundStyle(Color.bbSubtext)
            }
            .accessibilityLabel("上个月")
            Spacer()
            Text(CalendarGrid.title(year: store?.year ?? 2026, month: store?.month ?? 1))
                .font(.bbListTitle)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)
            Spacer()
            Button {
                Task { await store?.jumpToToday() }
            } label: {
                Text("今天")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
            }
            .accessibilityLabel("回到本月")
            Button {
                Task { await store?.moveMonth(1) }
            } label: {
                Image(systemName: "chevron.right")
                    .font(.body)
                    .foregroundStyle(Color.bbSubtext)
            }
            .accessibilityLabel("下个月")
        }
    }

    private var weekdayHeader: some View {
        HStack(spacing: 4) {
            ForEach(weekdaySymbols, id: \.self) { symbol in
                Text(symbol)
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity)
            }
        }
    }

    private var weekdaySymbols: [String] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = store?.timeZone ?? appState.timezoneSelection.timeZone
        var symbols = calendar.veryShortWeekdaySymbols
        if calendar.firstWeekday > 1 {
            let head = symbols.prefix(calendar.firstWeekday - 1)
            symbols.removeFirst(calendar.firstWeekday - 1)
            symbols.append(contentsOf: head)
        }
        return symbols
    }

    private func dayCell(_ cell: CalendarGrid.Cell, today: String, skeleton: Bool) -> some View {
        let date = CalendarGrid.dateString(year: store!.year, month: store!.month, day: cell.day)
        let isToday = cell.isInMonth && date == today
        let dayItems = cell.isInMonth ? store!.items(on: date) : []
        let hasDiary = cell.isInMonth && store!.hasDiary(on: date)
        let isSelected = selectedDate == date && cell.isInMonth

        return Button {
            guard cell.isInMonth else { return }
            selectedDate = isSelected ? nil : date
            handleTap(date: date, items: dayItems)
        } label: {
            VStack(spacing: 3) {
                Text("\(cell.day)")
                    .font(.bbCaption.monospacedDigit())
                    .foregroundStyle(cell.isInMonth ? Color.bbInk : Color.bbSubtext.opacity(0.4))
                    .frame(width: 28, height: 28)
                    .background {
                        // today:主色淡染圆标记(功能性状态,不占装饰性主色预算)。
                        if isToday {
                            Circle().fill(Color.bbAccentTint(for: colorScheme))
                        }
                    }
                    .overlay {
                        // 选中态:一圈主色圆环,与 today 淡染可叠加。
                        if isSelected {
                            Circle().stroke(Color.bbAccent, lineWidth: 1)
                        }
                    }
                // 标记行:纪念日 > 节日 > 日记,一格里最多显示两个点。
                HStack(spacing: 3) {
                    if dayItems.contains(where: { if case .anniversary = $0.kind { return true }; return false }) {
                        Circle().fill(Color.bbDanger).frame(width: 5, height: 5)
                    }
                    if dayItems.contains(where: { if case .festival = $0.kind { return true }; return false }) {
                        Circle().fill(Color.bbAccent).frame(width: 5, height: 5)
                    }
                    if hasDiary {
                        Circle().fill(Color.bbSubtext.opacity(0.7)).frame(width: 5, height: 5)
                    }
                }
                .frame(height: 5)
            }
            .frame(maxWidth: .infinity, minHeight: 44)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(cell.isInMonth ? "\(cell.day)日\(dayItems.isEmpty ? "" : ",\(dayItems.map(\.title).joined(separator: "、"))")" : "")
    }

    /// 点格动作:有纪念日 → 编辑(多个时取第一个,后续可扩展选择列表);
    /// 有日记 → 拉当天日记进详情;纯节日 → 无动作(标记已可见)。
    private func handleTap(date: String, items: [CalendarItem]) {
        if let anniversary = items.first(where: { if case .anniversary = $0.kind { return true }; return false }) {
            editingTarget = anniversary
            return
        }
        if store?.hasDiary(on: date) == true, loadingDiary == false {
            loadingDiary = true
            Task {
                defer { loadingDiary = false }
                do {
                    let list = try await appState.client.listDiaryEntries(
                        characterId: character.id, from: date, to: date
                    )
                    if let entry = list.entries.first {
                        diaryTarget = DiaryEntrySummary(entry)
                    } else { diaryError = BBToastMessage("当天日记已不存在，请刷新日历", isError: true) }
                } catch APIError.unauthenticated {
                    appState.noteSessionExpired()
                } catch {
                    diaryError = BBToastMessage("日记没有加载出来，请重试", isError: true)
                }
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

    @State private var title = ""
    @State private var note = ""
    @State private var date = Date.now
    @State private var isSaving = false
    @State private var isDeleting = false
    @State private var showDeleteConfirm = false
    @State private var isRetryingSync = false
    @State private var syncStatus: String?
    @State private var toast: BBToastMessage?

    private var editingId: String? {
        editing?.eventId
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    fieldCard(title: "标题") {
                        TextField("比如:在一起纪念日", text: $title)
                            .font(.bbMessage)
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
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    fieldCard(title: "备注") {
                        TextField("可选", text: $note, axis: .vertical)
                            .font(.bbMessage)
                            .lineLimit(1 ... 3)
                    }
                    if let editing {
                        syncCard(editing)
                    }
                    BBPrimaryButton(editing == nil ? "创建" : "保存", isLoading: isSaving, isDisabled: trimmedTitle.isEmpty) {
                        Task { await save() }
                    }
                    .padding(.top, 4)
                    if editing != nil {
                        Button(role: .destructive) {
                            showDeleteConfirm = true
                        } label: {
                            Text("删除纪念日")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbDanger)
                        }
                        .padding(.top, 2)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
            }
            .background(Color.bbBackground)
            .navigationTitle(editing == nil ? "新建纪念日" : "编辑纪念日")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("取消") { dismiss() }
                }
            }
            .onAppear(perform: fillInitial)
            .environment(\.calendar, pickerCalendar)
            .environment(\.timeZone, timeZone)
            .alert("删除纪念日?", isPresented: $showDeleteConfirm) {
                Button("删除", role: .destructive) {
                    Task { await remove() }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("TA 的记忆里对应的内容会尽力移除")
            }
            .bbToast($toast)
        }
    }

    private func fieldCard<Content: View>(title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            content()
                .padding(.horizontal, 10)
                .padding(.vertical, 8)
                .background(Color.bbBackground, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    /// 记忆同步状态卡(编辑态):failed 给「重试同步」。
    @ViewBuilder
    private func syncCard(_ item: CalendarItem) -> some View {
        let status = syncStatus ?? item.memorySyncStatus
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "brain")
                    .font(.footnote)
                    .foregroundStyle(Color.bbSubtext)
                Text("TA 的记忆同步")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Spacer()
                Text(Self.syncLabel(status))
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            if status == "failed" {
                Button {
                    Task { await retrySync() }
                } label: {
                    Text(isRetryingSync ? "重试中…" : "重试同步")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                }
                .buttonStyle(.plain)
                .disabled(isRetryingSync)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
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
                    note: noteText.isEmpty ? nil : noteText
                )
            } else {
                _ = try await appState.client.createAnniversary(
                    characterId: character.id,
                    title: trimmedTitle,
                    date: dateString,
                    note: noteText.isEmpty ? nil : noteText
                )
            }
            onSaved()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没保存上,稍后再试", isError: true)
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
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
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
            toast = BBToastMessage("重试没成功,稍后再试", isError: true)
        }
    }
}
