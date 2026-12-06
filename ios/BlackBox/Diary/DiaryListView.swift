import SwiftUI
import DesignSystem

/// 按月份阅读日记，加载状态与错误归属到当前月份。
struct DiaryListView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: DiaryStore?
    @State private var detailTarget: DiaryEntrySummary?
    @State private var showAutomation = false
    @State private var showDateSelection = false
    @State private var selectedDate = Date.now
    /// 页面错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    @State private var appeared = false

    var body: some View {
        VStack(spacing: 0) {
            if let store {
                monthHeader(store)
            }
            content
        }
            .bbPaperBackdrop()
            .navigationTitle("TA 的日记")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    NavigationLink {
                        DiaryGenerationView(character: character)
                    } label: { Image(systemName: "square.and.pencil") }
                    .accessibilityLabel("写这一天")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button { showAutomation = true } label: { Image(systemName: "calendar.badge.clock") }
                        .accessibilityLabel("自动日记与动态")
                }
            }
            .sheet(isPresented: $showAutomation) {
                CharacterAutomationView(characterId: character.id, client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }) { _ in }
            }
            .sheet(isPresented: $showDateSelection) {
                NavigationStack {
                    DatePicker("选择日期", selection: $selectedDate, displayedComponents: .date)
                        .datePickerStyle(.graphical)
                        .environment(\.timeZone, appState.timezoneSelection.timeZone)
                        .padding()
                        .navigationTitle("选择日记月份")
                        .navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) {
                                Button("取消", systemImage: "xmark") { showDateSelection = false }
                            }
                            ToolbarItem(placement: .topBarTrailing) {
                                Button("查看") {
                                    showDateSelection = false
                                    Task { await store?.selectMonth(containing: selectedDate) }
                                }
                                .fontWeight(.semibold)
                                .foregroundStyle(Color.bbAccent)
                            }
                        }
                }
                .presentationDetents([.medium, .large])
            }
            .onAppear { appeared = true }
            .task(id: appState.timezoneSelection) { await prepareAndLoad() }
            .refreshable { await store?.load() }
            .navigationDestination(item: $detailTarget) { entry in
                DiaryDetailView(
                    entry: entry,
                    characterId: character.id,
                    characterName: character.name,
                    memoryEnabled: character.memoryEnabled,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() },
                    onUpdate: { store?.noteUpdated($0) }
                )
            }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .failed:
            BBEmptyState(
                title: "日记没加载出来",
                message: "稍后再试",
                actionTitle: "重试"
            ) { Task { await store?.load() } }
        case .loaded:
            if store?.entries.isEmpty ?? true {
                BBEmptyState(symbol: "book.closed", title: "这个月还没有日记", message: "")
            } else {
                entryList(store!)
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
                var calendar = Calendar(identifier: .gregorian)
                calendar.timeZone = appState.timezoneSelection.timeZone
                selectedDate = calendar.date(from: DateComponents(year: store.year, month: store.month, day: 1))!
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
            Button {
                Task { await store.jumpToCurrentMonth() }
            } label: {
                Image(systemName: "calendar")
                    .frame(width: 44, height: 44)
            }
            .accessibilityLabel("回到本月")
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
        .frame(maxWidth: 760)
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
        }
        .accessibilityHidden(true)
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
            .frame(maxWidth: 760)
            .frame(maxWidth: .infinity)
        }
        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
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
        await store?.load(timeZone: appState.timezoneSelection.timeZone)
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
