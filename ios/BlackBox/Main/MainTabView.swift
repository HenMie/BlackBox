import SwiftUI
import DesignSystem

/// 主界面骨架:4 Tab(对话 / 伙伴 / 发现 / 我的),SF Symbols regular 字重。
/// 对齐 iOS 26/27 HIG:iPhone 底部悬浮 Liquid Glass Tab 栏随滚动自动收拢,
/// iPad 支持悬浮顶栏与侧栏自适应切换(.sidebarAdaptable)。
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
            .badge(appState.momentsHasNew ? Text("新") : nil)
            Tab("我的", systemImage: "person.crop.circle", value: .profile) {
                ProfileHomeView()
            }
        }
        .tabViewStyle(.sidebarAdaptable)
        .tabBarMinimizeBehavior(.onScrollDown)
        .tint(Color.bbAccent)
        .onChange(of: appState.pendingDeepLink) { _, link in
            if let link {
                appState.selectedTab = link.targetTab
            }
        }
        .onAppear {
            if let link = appState.pendingDeepLink {
                appState.selectedTab = link.targetTab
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
