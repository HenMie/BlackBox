import SwiftUI
import Networking
import DesignSystem

struct CharacterAutomationView: View {
    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss
    @State private var store: CharacterAutomationStore
    @State private var confirmingDiscard = false
    private let onSaved: (CharacterSummary) -> Void

    init(characterId: String, client: any CharacterAutomationTransporting,
         onSessionExpired: @escaping () -> Void, onSaved: @escaping (CharacterSummary) -> Void) {
        _store = State(initialValue: CharacterAutomationStore(characterId: characterId, client: client, onSessionExpired: onSessionExpired))
        self.onSaved = onSaved
    }

    var body: some View {
        NavigationStack {
            Form {
                if let error = store.loadError {
                    Section { Label(error, systemImage: "exclamationmark.triangle"); Button("重试") { Task { await store.load() } } }
                } else if !store.isLoaded {
                    ProgressView("正在读取设置")
                } else {
                    Section {
                        LabeledContent("时区", value: appState.timezoneSelection.timeZone.identifier)
                        if appState.isTimezoneSyncPending {
                            Label("时区尚未同步到服务器", systemImage: "exclamationmark.triangle")
                                .font(.footnote).foregroundStyle(Color.bbDanger)
                        }
                    }
                    if let error = store.ruleError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                            Button("重新填写") { store.resetRules() }
                        }
                    }
                    if store.diary != nil, store.moment != nil {
                        diarySection
                        momentSection
                    }
                    if let error = store.saveError {
                        Section { Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger) }
                    }
                    if let error = store.templateError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                            Button("重试加载模板") { Task { await store.loadTemplates() } }
                        }
                    }
                    Section {
                        NavigationLink("管理日记与动态模板") {
                            PromptTemplateListView(store: PromptTemplateListStore(client: appState.client, onSessionExpired: { appState.noteSessionExpired() }))
                                .onDisappear { Task { await store.loadTemplates() } }
                        }
                    }
                    scheduleSection
                }
            }
            .foregroundStyle(Color.bbInk, Color.bbSubtext)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
            .scrollContentBackground(.hidden)
            .scrollEdgeEffectHidden(true, for: .top)
            .contentMargins(.top, 30, for: .scrollContent)
            .background(Color.bbBackground.ignoresSafeArea())
            .toolbarBackground(Color.bbBackground, for: .navigationBar)
            .toolbarBackground(.visible, for: .navigationBar)
            .disabled(store.isSaving)
            .environment(\.timeZone, appState.timezoneSelection.timeZone)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("自动日记与动态")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button {
                        if store.hasChanges { confirmingDiscard = true } else { dismiss() }
                    } label: { Image(systemName: "xmark") }
                    .accessibilityLabel("取消")
                    .disabled(store.isSaving)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { if let updated = await store.save() { onSaved(updated); dismiss() } }
                    } label: {
                        if store.isSaving { ProgressView() } else { Text("保存").fontWeight(.semibold) }
                    }
                    .foregroundStyle(Color.bbAccent)
                    .disabled(!store.isLoaded || store.diary == nil || store.moment == nil || store.isSaving)
                }
            }
            .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃修改", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .task { if !store.isLoaded { await store.load() } }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.page)
        .interactiveDismissDisabled(store.hasChanges || store.isSaving)
    }

    private var diarySection: some View {
        Section {
            templatePicker(scope: "diary", selection: $store.diaryTemplate)
            Toggle("自动写日记", isOn: $store.diaryEnabled)
            if store.diaryEnabled {
                clockPicker("写日记时间", minute: Binding(get: { store.diary!.time.minute }, set: { store.diary!.time.minute = $0 }))
            }
        } header: {
            HStack {
                Text("日记").foregroundStyle(Color.bbSubtext)
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .contain)
        }
    }

    private var momentSection: some View {
        Section {
            templatePicker(scope: "moment", selection: $store.momentTemplate)
            Toggle("自动发动态", isOn: $store.momentEnabled)
            if store.momentEnabled {
                Picker("发布方式", selection: Binding(get: { store.moment!.mode }, set: { store.selectMode($0) })) {
                    ForEach(MomentAutomationRule.Mode.allCases, id: \.self) { Text($0.title).tag($0) }
                }
                Stepper(value: Binding(get: { store.moment!.daily_max_posts }, set: { store.moment!.daily_max_posts = $0 }), in: 1...Int.max) {
                    Text("每日自动额度：\(store.moment!.daily_max_posts)")
                }
                switch store.moment!.mode {
                case .fixedTime:
                    clockPicker("发布时间", minute: Binding(get: { store.moment!.fixed_time!.time.minute }, set: { store.moment!.fixed_time!.time.minute = $0 }))
                case .probability:
                    Stepper(value: Binding(get: { store.moment!.probability!.interval_minutes }, set: { store.moment!.probability!.interval_minutes = $0 }), in: 1...1440) {
                        Text("判定间隔：\(store.moment!.probability!.interval_minutes) 分钟")
                    }
                    LabeledContent("每次概率", value: store.moment!.probability!.probability.formatted(.percent.precision(.fractionLength(0))))
                    Slider(value: Binding(get: { store.moment!.probability!.probability }, set: { store.moment!.probability!.probability = $0 }), in: 0...1, step: 0.01)
                        .accessibilityLabel("每次发布概率")
                case .randomWindow:
                    clockPicker("开始时间", minute: Binding(get: { store.moment!.random_window!.start_time.minute }, set: { store.moment!.random_window!.start_time.minute = $0 }))
                    clockPicker("结束时间", minute: Binding(get: { store.moment!.random_window!.end_time.minute }, set: { store.moment!.random_window!.end_time.minute = $0 }))
                    Stepper(value: Binding(get: { store.moment!.random_window!.posts_per_day }, set: { store.moment!.random_window!.posts_per_day = $0 }), in: 1...Int.max) {
                        Text("每日期望条数：\(store.moment!.random_window!.posts_per_day)")
                    }
                }
            }
            if let error = store.moment?.validationError {
                Label(error, systemImage: "exclamationmark.triangle").font(.footnote).foregroundStyle(Color.bbDanger)
            }
        } header: {
            HStack {
                Text("动态").foregroundStyle(Color.bbSubtext)
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .contain)
        }
    }

    private func templatePicker(scope: String, selection: Binding<AutomationTemplateSelection>) -> some View {
        Picker("表达模板", selection: selection) {
            Text("跟随默认设置").tag(AutomationTemplateSelection.serverDefault)
            if case .existingScheme = selection.wrappedValue {
                Text("沿用已绑定方案").tag(selection.wrappedValue)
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
        let zone = TimeZone(secondsFromGMT: 0)!
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let date = Binding<Date>(get: {
            calendar.date(from: DateComponents(year: 2001, month: 1, day: 1, hour: minute.wrappedValue / 60, minute: minute.wrappedValue % 60))!
        }, set: {
            minute.wrappedValue = calendar.component(.hour, from: $0) * 60 + calendar.component(.minute, from: $0)
        })
        return DatePicker(title, selection: date, displayedComponents: .hourAndMinute)
            .environment(\.timeZone, zone)
            .environment(\.calendar, calendar)
    }

    private var scheduleSection: some View {
        Section {
            if let error = store.scheduleError {
                Label(error, systemImage: "exclamationmark.triangle")
                Button("刷新状态") { Task { await store.loadSchedules() } }
            } else if store.schedules.isEmpty {
                HStack(spacing: 8) {
                    Image(systemName: "clock")
                        .foregroundStyle(Color.bbSubtext)
                        .accessibilityHidden(true)
                    Text("暂无调度记录").foregroundStyle(Color.bbSubtext)
                    Spacer(minLength: 0)
                }
                .accessibilityElement(children: .contain)
            }
            ForEach(store.schedules, id: \.kind) { state in
                VStack(alignment: .leading, spacing: 4) {
                    Text(state.kind == .diary ? "日记" : "动态")
                    Text(scheduleLabel(state.decision)).font(.subheadline).foregroundStyle(state.errorCode == nil ? Color.bbSubtext : Color.bbDanger)
                    Text(state.checkedAt, format: .dateTime.month().day().hour().minute()).font(.caption).foregroundStyle(Color.bbSubtext)
                }
            }
        } header: {
            HStack {
                Text("最近调度").foregroundStyle(Color.bbSubtext)
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .contain)
        }
    }

    private func scheduleLabel(_ value: String) -> String {
        switch value {
        case "created": "已提交生成任务"
        case "duplicate": "本日或当前时段已处理"
        case "not_due": "尚未到时间"
        case "not_selected": "本次未随机选中"
        case "quota_reached": "已达到自动额度"
        case "disabled": "自动生成已关闭"
        case "invalid_configuration": "规则或时区无效，请检查设置"
        default: "调度状态无法识别"
        }
    }
}
