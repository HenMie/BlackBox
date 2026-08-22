import SwiftUI
import DesignSystem

/// 主界面骨架:4 Tab(对话 / 伙伴 / 发现 / 我的),SF Symbols regular 字重。
/// 对话 = 会话列表(P3),伙伴 = 伙伴列表(P5/P6),发现 = 功能聚合入口
/// (动态 / 日记 / 后续新功能),我的 = P9 资料卡 + 设置入口。
struct MainTabView: View {
    @Environment(AppState.self) private var appState

    var body: some View {
        @Bindable var appState = appState
        TabView(selection: $appState.selectedTab) {
            Tab("对话", systemImage: "bubble.left.and.bubble.right", value: .conversations) {
                ConversationListView()
            }
            Tab("伙伴", systemImage: "person.2", value: .characters) {
                CharacterListView()
            }
            Tab("发现", systemImage: "safari", value: .discover) {
                DiscoverView()
            }
            .badge(appState.momentsHasNew ? Text("•") : nil)
            Tab("我的", systemImage: "person.crop.circle", value: .profile) {
                ProfileHomeView()
            }
        }
        .tint(Color.bbAccent)
        .onChange(of: appState.selectedTab) { _, tab in
            if tab == .discover {
                // 进发现页即视为已读(动态行红点 + Tab badge 一起熄灭)。
                appState.markMomentsSeen()
            }
        }
    }
}

#Preview("浅色") {
    MainTabView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    MainTabView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
