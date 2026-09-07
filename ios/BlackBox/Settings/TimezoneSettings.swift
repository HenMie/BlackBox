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

    /// 日历和日期表单共用的有效 IANA 时区。
    var timeZone: TimeZone {
        guard let value = TimeZone(identifier: identifier) else {
            preconditionFailure("Invalid IANA time zone: \(identifier)")
        }
        return value
    }

    /// 设置行的 value 文案。
    var displayTitle: String {
        switch self {
        case .system: "跟随系统"
        case .custom(let value): CommonTimezones.title(for: value)
        }
    }
}

/// 常用时区短名单:「跟随系统」覆盖绝大多数场景,全量 IANA 列表是噪音。
enum CommonTimezones {
    static let identifiers = [
        "Asia/Shanghai",
        "Asia/Hong_Kong",
        "Asia/Taipei",
        "Asia/Tokyo",
        "Asia/Singapore",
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
        "Asia/Singapore": "新加坡时间",
        "Europe/London": "英国时间",
        "Europe/Paris": "欧洲中部时间",
        "America/New_York": "美国东部时间",
        "America/Los_Angeles": "美国西部时间",
        "Australia/Sydney": "澳大利亚东部时间",
        "UTC": "协调世界时",
    ]

    /// 展示名:常用名单里的给中文名,否则回退 IANA 标识符。
    static func title(for identifier: String) -> String {
        titles[identifier] ?? identifier
    }
}

/// 时区选择页:跟随系统(首行,显示设备当前时区)+ 常用时区单选。
/// 选中即保存本地偏好并同步服务端,返回设置页。
struct TimezonePickerView: View {
    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var selection: TimezoneSelection = .system
    @State private var isSaving = false
    @State private var toast: BBToastMessage?

    var body: some View {
        List {
            Section {
                Button {
                    choose(.system)
                } label: {
                    row(
                        title: "跟随系统",
                        detail: TimeZone.current.identifier,
                        isSelected: selection == .system
                    )
                }
                .buttonStyle(.plain)
            }
            Section("常用时区") {
                ForEach(CommonTimezones.identifiers, id: \.self) { identifier in
                    Button {
                        choose(.custom(identifier))
                    } label: {
                        row(
                            title: CommonTimezones.title(for: identifier),
                            detail: identifier,
                            isSelected: selection == .custom(identifier)
                        )
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .navigationTitle("时区")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .onAppear { selection = TimezoneSelection.load() }
        .bbToast($toast)
    }

    private func row(title: String, detail: String, isSelected: Bool) -> some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Text(detail)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            Spacer()
            if isSelected {
                Image(systemName: "checkmark")
                    .font(.footnote)
                    .foregroundStyle(Color.bbAccent)
            }
        }
        .padding(.vertical, 2)
        .contentShape(Rectangle())
    }

    private func choose(_ target: TimezoneSelection) {
        guard !isSaving, target != selection else { return }
        selection = target
        isSaving = true
        Task {
            defer { isSaving = false }
            do {
                try await appState.updateTimezoneSelection(target)
                dismiss()
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch {
                // 服务端没同步成功:本地偏好已保存,启动时会重试同步。
                toast = BBToastMessage("时区先记下了,联网后自动同步", isError: true)
                dismiss()
            }
        }
    }
}
