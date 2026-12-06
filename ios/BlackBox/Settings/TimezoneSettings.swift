import Foundation
import SwiftUI
import DesignSystem
import Networking

/// 时区偏好(三期):跟随系统(默认)或手动选定时区,选中值同步到服务端
/// users.timezone —— 动态自动发布的定点/日界、日记日界都按它对齐。
/// 纯逻辑部分(TimezoneSelection / 常用名单)供 BlackBoxTests 单测。
enum TimezoneSelection: Equatable {
    static let modeStorageKey = "bb.timezoneMode" // "system" | "custom"
    static let valueStorageKey = "bb.timezoneValue"

    case system
    case custom(String)

    static func load(defaults: UserDefaults = .standard) -> TimezoneSelection {
        guard defaults.string(forKey: modeStorageKey) == "custom",
              let value = defaults.string(forKey: valueStorageKey),
              !value.isEmpty
        else { return .system }
        return .custom(value)
    }

    func persist(defaults: UserDefaults = .standard) {
        switch self {
        case .system:
            defaults.set("system", forKey: Self.modeStorageKey)
            defaults.removeObject(forKey: Self.valueStorageKey)
        case .custom(let value):
            defaults.set("custom", forKey: Self.modeStorageKey)
            defaults.set(value, forKey: Self.valueStorageKey)
        }
    }

    /// 实际生效的 IANA 标识符(跟随系统 = 设备当前时区)。
    var identifier: String {
        switch self {
        case .system: TimeZone.current.identifier
        case .custom(let value): value
        }
    }

    /// 日历和日期表单共用的有效 IANA 时区（非法值安全回落设备当前时区）。
    var timeZone: TimeZone {
        TimeZone(identifier: identifier) ?? .current
    }

    /// 设置行的 value 文案。
    var displayTitle: String {
        switch self {
        case .system: "跟随系统"
        case .custom(let value): CommonTimezones.title(for: value)
        }
    }
}

/// 常用时区短名单：「跟随系统」覆盖绝大多数场景，附带常见跨境与东亚时区。
enum CommonTimezones {
    static let identifiers = [
        "Asia/Shanghai",
        "Asia/Hong_Kong",
        "Asia/Taipei",
        "Asia/Tokyo",
        "Asia/Seoul",
        "Asia/Singapore",
        "Asia/Bangkok",
        "Europe/London",
        "Europe/Paris",
        "America/New_York",
        "America/Los_Angeles",
        "Australia/Sydney",
        "UTC",
    ]

    private static let titles: [String: String] = [
        "Asia/Shanghai": "中国标准时间",
        "Asia/Hong_Kong": "香港时间",
        "Asia/Taipei": "台北时间",
        "Asia/Tokyo": "日本时间",
        "Asia/Seoul": "首尔时间",
        "Asia/Singapore": "新加坡时间",
        "Asia/Bangkok": "曼谷时间",
        "Europe/London": "英国时间",
        "Europe/Paris": "欧洲中部时间",
        "America/New_York": "美国东部时间",
        "America/Los_Angeles": "美国西部时间",
        "Australia/Sydney": "澳大利亚东部时间",
        "UTC": "协调世界时",
    ]

    /// 展示名：常用名单里的给中文名，否则回退 IANA 标识符。
    static func title(for identifier: String) -> String {
        titles[identifier] ?? identifier
    }

    /// 人类可读的 UTC 偏移副标题（如 "UTC+8"、"UTC+0"、"UTC-5"）。
    static func subtitle(for identifier: String) -> String {
        guard let tz = TimeZone(identifier: identifier) else { return identifier }
        let seconds = tz.secondsFromGMT()
        let hours = seconds / 3600
        let minutes = abs((seconds % 3600) / 60)
        if minutes == 0 {
            return hours >= 0 ? "UTC+\(hours)" : "UTC\(hours)"
        }
        return String(format: "UTC%+d:%02d", hours, minutes)
    }
}

/// 时区选择页：跟随系统（首行）+ 常用时区单选，支持搜索与行内保存进度。
/// 选中即保存本地偏好并同步服务端，返回设置页；若联网同步失败通过回调交由设置页展示中性提示。
struct TimezonePickerView: View {
    var onSyncWarning: ((String) -> Void)? = nil

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var selection: TimezoneSelection = .system
    @State private var savingSelection: TimezoneSelection?
    @State private var searchText = ""

    private var isSaving: Bool { savingSelection != nil }

    private var trimmedSearch: String {
        searchText.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var showsSystemRow: Bool {
        guard !trimmedSearch.isEmpty else { return true }
        let systemDetail = CommonTimezones.subtitle(for: TimeZone.current.identifier)
        return "跟随系统".localizedCaseInsensitiveContains(trimmedSearch)
            || systemDetail.localizedCaseInsensitiveContains(trimmedSearch)
    }

    private var filteredIdentifiers: [String] {
        guard !trimmedSearch.isEmpty else { return CommonTimezones.identifiers }
        return CommonTimezones.identifiers.filter { identifier in
            CommonTimezones.title(for: identifier).localizedCaseInsensitiveContains(trimmedSearch)
                || CommonTimezones.subtitle(for: identifier).localizedCaseInsensitiveContains(trimmedSearch)
                || identifier.localizedCaseInsensitiveContains(trimmedSearch)
        }
    }

    var body: some View {
        List {
            if showsSystemRow {
                Section {
                    Button {
                        choose(.system)
                    } label: {
                        row(
                            title: "跟随系统",
                            detail: CommonTimezones.subtitle(for: TimeZone.current.identifier),
                            isSelected: selection == .system,
                            isRowSaving: savingSelection == .system
                        )
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(selection == .system ? .isSelected : [])
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                }
            }

            if !filteredIdentifiers.isEmpty {
                Section("常用时区") {
                    ForEach(filteredIdentifiers, id: \.self) { identifier in
                        let target = TimezoneSelection.custom(identifier)
                        let isSelected = selection == target
                        Button {
                            choose(target)
                        } label: {
                            row(
                                title: CommonTimezones.title(for: identifier),
                                detail: CommonTimezones.subtitle(for: identifier),
                                isSelected: isSelected,
                                isRowSaving: savingSelection == target
                            )
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(isSelected ? .isSelected : [])
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    }
                }
            } else if !showsSystemRow {
                Section {
                    Text("没有找到匹配的时区")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .center)
                }
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .searchable(text: $searchText, prompt: "搜索时区")
        .disabled(isSaving)
        .navigationTitle("时区")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .onAppear { selection = TimezoneSelection.load() }
        .sensoryFeedback(.selection, trigger: selection)
    }

    private func row(title: String, detail: String, isSelected: Bool, isRowSaving: Bool) -> some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Text(detail)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            Spacer()
            if isRowSaving {
                ProgressView()
                    .controlSize(.small)
                    .accessibilityLabel("正在保存")
            } else if isSelected {
                Image(systemName: "checkmark")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(Color.bbAccent)
                    .accessibilityHidden(true)
            }
        }
        .padding(.vertical, 4)
        .frame(minHeight: 44)
        .contentShape(Rectangle())
    }

    private func choose(_ target: TimezoneSelection) {
        guard !isSaving, target != selection else { return }
        selection = target
        savingSelection = target
        Task {
            defer { savingSelection = nil }
            do {
                try await appState.updateTimezoneSelection(target)
                dismiss()
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch {
                // 服务端没同步成功：本地偏好已保存，联网后会重试同步，交由设置页展示中性提示。
                onSyncWarning?("时区已记下，联网后自动同步")
                dismiss()
            }
        }
    }
}
