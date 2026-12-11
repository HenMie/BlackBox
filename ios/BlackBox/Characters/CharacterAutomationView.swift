import SwiftUI
import Networking
import DesignSystem

struct CharacterAutomationView: View {
    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss
    @State private var store: CharacterAutomationStore
    @State private var confirmingDiscard = false
    @State private var showScheduleLogs = false
    @State private var savedFeedbackCount = 0
    private let onSaved: (CharacterSummary) -> Void

    private struct ProbabilityPreset: Identifiable {
        let title: String
        let value: Double
        var id: String { title }
    }

    private static let presetIntervals = [30, 60, 120, 240]
    private static let probabilityPresets: [ProbabilityPreset] = [
        ProbabilityPreset(title: "偶尔", value: 0.15),
        ProbabilityPreset(title: "适中", value: 0.35),
        ProbabilityPreset(title: "活跃", value: 0.60),
    ]

    private var canSave: Bool {
        store.isLoaded && store.diary != nil && store.moment != nil && !store.isSaving
    }

    init(characterId: String, client: any CharacterAutomationTransporting,
         onSessionExpired: @escaping () -> Void, onSaved: @escaping (CharacterSummary) -> Void) {
        _store = State(initialValue: CharacterAutomationStore(characterId: characterId, client: client, onSessionExpired: onSessionExpired))
        self.onSaved = onSaved
    }

    var body: some View {
        NavigationStack {
            Form {
                if let error = store.loadError {
                    Section {
                        Label(error, systemImage: "exclamationmark.triangle")
                        Button("重试") { Task { await store.load() } }
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                } else if !store.isLoaded {
                    Section {
                        ProgressView("正在读取设置")
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                } else {
                    Section {
                        NavigationLink {
                            TimezonePickerView()
                        } label: {
                            HStack {
                                Text("时区")
                                    .foregroundStyle(Color.bbInk)
                                Spacer()
                                Text(appState.timezoneSelection.displayTitle)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                        }
                        if appState.isTimezoneSyncPending {
                            Label("时区尚未同步到服务器", systemImage: "exclamationmark.triangle")
                                .font(.footnote).foregroundStyle(Color.bbDanger)
                        }
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                    if let error = store.ruleError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                            Button("重新填写") { store.resetRules() }
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                    if let diary = store.diary, let moment = store.moment {
                        diarySection(diary: diary)
                        momentSection(moment: moment)
                    }
                    if let error = store.saveError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                    if let error = store.templateError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                            Button("重试加载模板") { Task { await store.loadTemplates() } }
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                    Section {
                        NavigationLink("管理日记与动态模板") {
                            PromptTemplateListView(store: PromptTemplateListStore(
                                client: appState.client,
                                initialScope: "diary",
                                onSessionExpired: { appState.noteSessionExpired() }
                            ))
                            .onDisappear { Task { await store.loadTemplates() } }
                        }
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                    scheduleSection
                }
            }
            .foregroundStyle(Color.bbInk, Color.bbSubtext)
            .scrollContentBackground(.hidden)
            .background(Color.bbBackground.ignoresSafeArea())
            .disabled(store.isSaving)
            .environment(\.timeZone, appState.timezoneSelection.timeZone)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("自动写日记与发动态")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if store.hasChanges { confirmingDiscard = true } else { dismiss() }
                    }
                    .accessibilityLabel("取消")
                    .disabled(store.isSaving)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task {
                            if let updated = await store.save() {
                                savedFeedbackCount += 1
                                onSaved(updated)
                                dismiss()
                            }
                        }
                    } label: {
                        if store.isSaving {
                            ProgressView()
                                .accessibilityLabel("正在保存")
                        } else {
                            Text("保存").fontWeight(.semibold)
                        }
                    }
                    .foregroundStyle(canSave ? Color.bbAccent : Color.bbSubtext)
                    .disabled(!canSave)
                    .keyboardShortcut("s", modifiers: .command)
                }
            }
            .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃修改", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .sensoryFeedback(.success, trigger: savedFeedbackCount)
            .task { if !store.isLoaded { await store.load() } }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.page)
        .interactiveDismissDisabled(store.hasChanges || store.isSaving)
    }

    private func diarySection(diary: DiaryAutomationRule) -> some View {
        Section {
            Toggle("自动写日记", isOn: $store.diaryEnabled)
            if store.diaryEnabled {
                clockPicker(
                    "写日记时间",
                    minute: Binding(
                        get: { store.diary?.time.minute ?? diary.time.minute },
                        set: { store.diary?.time.minute = $0 }
                    )
                )
            }
            templatePicker(scope: "diary", selection: $store.diaryTemplate)
        } header: {
            HStack {
                Text("日记").foregroundStyle(Color.bbSubtext)
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .contain)
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
    }

    private func momentSection(moment: MomentAutomationRule) -> some View {
        Section {
            Toggle("自动发动态", isOn: $store.momentEnabled)
            if store.momentEnabled {
                Picker("发布方式", selection: Binding(get: { store.moment?.mode ?? moment.mode }, set: { store.selectMode($0) })) {
                    ForEach(MomentAutomationRule.Mode.allCases, id: \.self) { Text($0.title).tag($0) }
                }
                switch moment.mode {
                case .fixedTime:
                    if let fixedTime = moment.fixed_time {
                        clockPicker(
                            "发布时间",
                            minute: Binding(
                                get: { store.moment?.fixed_time?.time.minute ?? fixedTime.time.minute },
                                set: { store.moment?.fixed_time?.time.minute = $0 }
                            )
                        )
                    }
                case .probability:
                    if let probability = moment.probability {
                        probabilityControls(moment: moment, probability: probability)
                    }
                case .randomWindow:
                    if let randomWindow = moment.random_window {
                        clockPicker(
                            "开始时间",
                            minute: Binding(
                                get: { store.moment?.random_window?.start_time.minute ?? randomWindow.start_time.minute },
                                set: { store.moment?.random_window?.start_time.minute = $0 }
                            )
                        )
                        clockPicker(
                            "结束时间",
                            minute: Binding(
                                get: { store.moment?.random_window?.end_time.minute ?? randomWindow.end_time.minute },
                                set: { store.moment?.random_window?.end_time.minute = $0 }
                            )
                        )
                        Stepper(
                            value: Binding(
                                get: { store.moment?.random_window?.posts_per_day ?? randomWindow.posts_per_day },
                                set: { store.setRandomWindowDailyCount($0) }
                            ),
                            in: 1...99
                        ) {
                            Text("每天最多发 \(randomWindow.posts_per_day) 条")
                                .monospacedDigit()
                        }
                    }
                }
            }
            templatePicker(scope: "moment", selection: $store.momentTemplate)
            if let error = moment.validationError {
                Label(error, systemImage: "exclamationmark.triangle").font(.footnote).foregroundStyle(Color.bbDanger)
            }
        } header: {
            HStack {
                Text("动态").foregroundStyle(Color.bbSubtext)
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .contain)
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
    }

    @ViewBuilder
    private func probabilityControls(
        moment: MomentAutomationRule,
        probability: MomentAutomationRule.Probability
    ) -> some View {
        let currentInterval = probability.interval_minutes
        let currentProbability = probability.probability

        Picker(
            "检查间隔",
            selection: Binding(
                get: { store.moment?.probability?.interval_minutes ?? currentInterval },
                set: { store.moment?.probability?.interval_minutes = $0 }
            )
        ) {
            ForEach(intervalOptions(including: currentInterval), id: \.self) { minutes in
                Text(intervalLabel(minutes)).tag(minutes)
            }
        }

        Stepper(
            value: Binding(
                get: { store.moment?.daily_max_posts ?? moment.daily_max_posts },
                set: { store.setProbabilityDailyMaxPosts($0) }
            ),
            in: 1...99
        ) {
            Text("每日上限：\(moment.daily_max_posts) 条")
                .monospacedDigit()
        }

        VStack(alignment: .leading, spacing: 10) {
            LabeledContent("发布频率", value: currentProbability.formatted(.percent.precision(.fractionLength(0))))
                .monospacedDigit()

            HStack(spacing: 8) {
                ForEach(Self.probabilityPresets) { preset in
                    let isSelected = abs(currentProbability - preset.value) < 0.005
                    Button {
                        store.moment?.probability?.probability = preset.value
                    } label: {
                        HStack(spacing: 4) {
                            if isSelected {
                                Image(systemName: "checkmark")
                                    .font(.caption2.weight(.semibold))
                                    .foregroundStyle(Color.bbAccent)
                                    .accessibilityHidden(true)
                            }
                            Text("\(preset.title) \(Int((preset.value * 100).rounded()))%")
                                .font(.bbCaption)
                                .monospacedDigit()
                                .foregroundStyle(isSelected ? Color.bbInk : Color.bbSubtext)
                                .lineLimit(1)
                                .minimumScaleFactor(0.85)
                        }
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .padding(.horizontal, 6)
                        .background(
                            isSelected ? Color.bbCard : Color.bbBackground,
                            in: RoundedRectangle(cornerRadius: 10, style: .continuous)
                        )
                        .overlay {
                            RoundedRectangle(cornerRadius: 10, style: .continuous)
                                .strokeBorder(isSelected ? Color.bbAccent : Color.bbSeparator, lineWidth: isSelected ? 1.5 : 0.5)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.borderless)
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }

            Slider(
                value: Binding(
                    get: { store.moment?.probability?.probability ?? currentProbability },
                    set: { store.moment?.probability?.probability = $0 }
                ),
                in: 0...1,
                step: 0.01
            )
            .accessibilityLabel("发布频率")
        }
        .padding(.vertical, 4)
    }

    private func intervalOptions(including current: Int) -> [Int] {
        if Self.presetIntervals.contains(current) {
            return Self.presetIntervals
        }
        return (Self.presetIntervals + [current]).sorted()
    }

    private func intervalLabel(_ minutes: Int) -> String {
        if minutes % 60 == 0 {
            return "\(minutes / 60) 小时"
        }
        return "\(minutes) 分钟"
    }

    private func templatePicker(scope: String, selection: Binding<AutomationTemplateSelection>) -> some View {
        Picker("表达模板", selection: selection) {
            Text("跟随默认设置").tag(AutomationTemplateSelection.serverDefault)
            if case .existingScheme = selection.wrappedValue {
                Text("沿用现有配置").tag(selection.wrappedValue)
            }
            if case let .template(id) = selection.wrappedValue, !store.templates.contains(where: { $0.id == id && $0.scope == scope }) {
                Text("当前模板（未加载）").tag(selection.wrappedValue)
            }
            ForEach(store.templates.filter { $0.scope == scope }, id: \.id) { template in
                Text(template.name).tag(AutomationTemplateSelection.template(template.id))
            }
        }
        .pickerStyle(.navigationLink)
    }

    private func clockPicker(_ title: String, minute: Binding<Int>) -> some View {
        let zone = TimeZone.gmt
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let fallbackDate = Date(timeIntervalSinceReferenceDate: 0)
        let date = Binding<Date>(get: {
            calendar.date(from: DateComponents(year: 2001, month: 1, day: 1, hour: minute.wrappedValue / 60, minute: minute.wrappedValue % 60)) ?? fallbackDate
        }, set: {
            minute.wrappedValue = calendar.component(.hour, from: $0) * 60 + calendar.component(.minute, from: $0)
        })
        return DatePicker(title, selection: date, displayedComponents: .hourAndMinute)
            .environment(\.timeZone, zone)
            .environment(\.calendar, calendar)
    }

    private var scheduleSection: some View {
        Section {
            DisclosureGroup("运行记录", isExpanded: $showScheduleLogs) {
                if let error = store.scheduleError {
                    Label(error, systemImage: "exclamationmark.triangle")
                        .foregroundStyle(Color.bbDanger)
                    Button("刷新状态") { Task { await store.loadSchedules() } }
                } else if store.schedules.isEmpty {
                    HStack(spacing: 8) {
                        Image(systemName: "clock")
                            .foregroundStyle(Color.bbSubtext)
                            .accessibilityHidden(true)
                        Text("暂无运行记录").foregroundStyle(Color.bbSubtext)
                        Spacer(minLength: 0)
                    }
                    .accessibilityElement(children: .contain)
                } else {
                    ForEach(store.schedules, id: \.kind) { state in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(state.kind == .diary ? "日记" : "动态")
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbInk)
                            if state.errorCode != nil {
                                Label(scheduleLabel(state.decision), systemImage: "exclamationmark.triangle")
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbDanger)
                            } else {
                                Text(scheduleLabel(state.decision))
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                            Text(state.checkedAt, format: .dateTime.month().day().hour().minute())
                                .font(.caption)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                        .padding(.vertical, 2)
                    }
                }
            }
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
    }

    private func scheduleLabel(_ value: String) -> String {
        switch value {
        case "created": "已安排写作"
        case "duplicate": "今天已处理过"
        case "not_due": "还没到设定时间"
        case "not_selected": "本次未随机触发"
        case "quota_reached": "已达今日上限"
        case "disabled": "自动生成已关闭"
        case "invalid_configuration": "时间或时区设置异常，请检查"
        default: "状态暂不可用"
        }
    }
}
