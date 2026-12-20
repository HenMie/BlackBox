import XCTest
import SwiftUI
import UIKit
@testable import BlackBox

@MainActor
final class TabNavigationStackTests: XCTestCase {
    func testVisibilityPolicyTransitions() {
        XCTAssertEqual(
            TabBarVisibilityPolicy.resolvedVisibility(
                hasPushedDestination: false,
                isCommittingReturnToRoot: false
            ),
            .visible
        )
        XCTAssertEqual(
            TabBarVisibilityPolicy.resolvedVisibility(
                hasPushedDestination: true,
                isCommittingReturnToRoot: false
            ),
            .hidden
        )
        XCTAssertEqual(
            TabBarVisibilityPolicy.resolvedVisibility(
                hasPushedDestination: true,
                isCommittingReturnToRoot: true
            ),
            .visible
        )
        XCTAssertEqual(
            TabBarVisibilityPolicy.resolvedVisibility(
                hasPushedDestination: false,
                isCommittingReturnToRoot: true
            ),
            .visible
        )
    }

    @Observable
    final class HarnessModel {
        var selectedTab = 0
        var pushLevel1 = false
        var pushLevel2 = false
    }

    struct HarnessView: View {
        @Bindable var model: HarnessModel

        var body: some View {
            TabView(selection: $model.selectedTab) {
                Tab("对话", systemImage: "bubble.left.and.bubble.right", value: 0) {
                    BBTabNavigationStack(hidesTabBar: model.pushLevel1) {
                        ScrollView {
                            Text("Home")
                                .frame(maxWidth: .infinity, minHeight: 600)
                        }
                        .navigationTitle("对话")
                        .navigationDestination(isPresented: $model.pushLevel1) {
                            Text("Level 1")
                                .navigationTitle("Level 1")
                                .navigationDestination(isPresented: $model.pushLevel2) {
                                    Text("Level 2")
                                        .navigationTitle("Level 2")
                                }
                        }
                    }
                }
                Tab("我的", systemImage: "person.crop.circle", value: 1) {
                    BBTabNavigationStack(hidesTabBar: false) {
                        Text("Profile")
                            .navigationTitle("我的")
                    }
                }
            }
            .tabViewStyle(.sidebarAdaptable)
            .tabBarMinimizeBehavior(.onScrollDown)
        }
    }

    func testTabBarRestoresImmediatelyOnPopAndStaysHiddenAcrossNestedLevels() throws {
        let model = HarnessModel()
        let (window, host) = try mount(HarnessView(model: model))
        defer {
            window.isHidden = true
            window.rootViewController = nil
        }

        let tbc = try XCTUnwrap(findViewController(UITabBarController.self, in: host))
        let nav = try XCTUnwrap(findViewController(UINavigationController.self, in: tbc))

        XCTAssertFalse(tbc.isTabBarHidden, "根页初始应显示 Tab 栏")

        // Push Level 1 -> Tab 栏隐藏
        model.pushLevel1 = true
        waitRunLoop(0.35)
        XCTAssertEqual(nav.viewControllers.count, 2)
        XCTAssertTrue(tbc.isTabBarHidden, "进入二级页应隐藏 Tab 栏")

        // Push Level 2 -> Tab 栏继续保持隐藏
        model.pushLevel2 = true
        waitRunLoop(0.35)
        XCTAssertEqual(nav.viewControllers.count, 3)
        XCTAssertTrue(tbc.isTabBarHidden, "进入三级页应保持隐藏 Tab 栏")

        // Pop Level 2 -> Level 1 -> Tab 栏仍保持隐藏，不提前闪现
        _ = nav.popViewController(animated: true)
        waitRunLoop(0.15)
        XCTAssertTrue(tbc.isTabBarHidden, "从三级页返回二级页时 Tab 栏不应闪现")
        waitRunLoop(0.45)
        XCTAssertEqual(nav.viewControllers.count, 2)
        XCTAssertTrue(tbc.isTabBarHidden)

        // Pop Level 1 -> Root -> Tab 栏须在转场起点（<= 100ms）即开始显现，不能等到 500~650ms 后
        _ = nav.popViewController(animated: true)
        waitRunLoop(0.10)
        XCTAssertFalse(
            tbc.isTabBarHidden,
            "返回主页时 Tab 栏应在转场起始阶段立即恢复，避免等待子页销毁造成的明显延迟"
        )
        waitRunLoop(0.45)
        XCTAssertEqual(nav.viewControllers.count, 1)
        XCTAssertFalse(tbc.isTabBarHidden)

        // 再次推入二级页 -> 确认前一次返回状态已正确复位，Tab 栏能再次正常隐藏
        model.pushLevel1 = true
        waitRunLoop(0.35)
        XCTAssertEqual(nav.viewControllers.count, 2)
        XCTAssertTrue(tbc.isTabBarHidden, "返回主页后再次进入二级页应正常隐藏 Tab 栏")

        // 切到根态的另一个 Tab -> Tab 栏立即恢复；切回仍处于二级页的原 Tab -> 重新隐藏
        model.selectedTab = 1
        waitRunLoop(0.20)
        XCTAssertFalse(tbc.isTabBarHidden, "切换到停留在根页的其他 Tab 时应显示 Tab 栏")

        model.selectedTab = 0
        waitRunLoop(0.20)
        XCTAssertTrue(tbc.isTabBarHidden, "切回仍停留在子页的 Tab 时应继续隐藏 Tab 栏")
    }

    private func mount<V: View>(_ view: V) throws -> (UIWindow, UIHostingController<V>) {
        let scene = try XCTUnwrap(
            UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first,
            "测试宿主应存在可用的 UIWindowScene"
        )
        let window = UIWindow(windowScene: scene)
        window.frame = scene.screen.bounds
        let host = UIHostingController(rootView: view)
        window.rootViewController = host
        window.makeKeyAndVisible()
        window.layoutIfNeeded()
        waitRunLoop(0.30)
        return (window, host)
    }

    private func findViewController<T: UIViewController>(
        _ type: T.Type,
        in root: UIViewController?
    ) -> T? {
        guard let root else { return nil }
        if let match = root as? T { return match }
        for child in root.children {
            if let match = findViewController(type, in: child) {
                return match
            }
        }
        return nil
    }

    private func waitRunLoop(_ seconds: TimeInterval) {
        RunLoop.main.run(until: Date().addingTimeInterval(seconds))
    }
}
