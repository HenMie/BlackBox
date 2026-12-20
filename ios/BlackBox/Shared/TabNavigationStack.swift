import SwiftUI
import UIKit

/// 主 Tab 底部栏显隐策略的纯状态判定，便于单测验证推入、返回与取消手势的转换。
enum TabBarVisibilityPolicy {
    /// 当根栈处于子页且尚未进入「已确认返回主页」阶段时隐藏 Tab 栏。
    static func resolvedVisibility(
        hasPushedDestination: Bool,
        isCommittingReturnToRoot: Bool
    ) -> Visibility {
        (hasPushedDestination && !isCommittingReturnToRoot) ? .hidden : .visible
    }
}

/// 主 Tab 专用 `NavigationStack`：
/// 在 `NavigationStack` 层统一管理 `.toolbarVisibility(_:for: .tabBar)`，
/// 避免在各子页内分散挂 `.toolbar(.hidden, for: .tabBar)` 导致 iOS 26 返回主页时
/// 必须等待子页 HostingController 销毁（500~650ms）后底部 Tab 栏才延迟弹出。
///
/// 同时通过轻量 `UINavigationController.transitionCoordinator` 监听根页回场：
/// - 点击返回键或代码返回：转场起点即与导航动画同步显现 Tab 栏；
/// - 侧滑手势返回：拖拽中保持隐藏（中途取消不闪烁），松手确认返回瞬间同步显现。
struct BBTabNavigationStack<Root: View>: View {
    let hidesTabBar: Bool
    @ViewBuilder let root: () -> Root

    @State private var isCommittingReturnToRoot = false

    private var effectiveTabBarVisibility: Visibility {
        TabBarVisibilityPolicy.resolvedVisibility(
            hasPushedDestination: hidesTabBar,
            isCommittingReturnToRoot: isCommittingReturnToRoot
        )
    }

    var body: some View {
        NavigationStack {
            root()
                .background {
                    TabBarRootTransitionObserver(
                        hidesTabBar: hidesTabBar,
                        onCommitReturnToRoot: {
                            if hidesTabBar && !isCommittingReturnToRoot {
                                isCommittingReturnToRoot = true
                            }
                        },
                        onResetReturnToRoot: {
                            if isCommittingReturnToRoot {
                                isCommittingReturnToRoot = false
                            }
                        }
                    )
                    .frame(width: 0, height: 0)
                    .allowsHitTesting(false)
                    .accessibilityHidden(true)
                }
        }
        .toolbarVisibility(effectiveTabBarVisibility, for: .tabBar)
        .onChange(of: hidesTabBar) { _, _ in
            isCommittingReturnToRoot = false
        }
    }
}

private struct TabBarRootTransitionObserver: UIViewControllerRepresentable {
    let hidesTabBar: Bool
    let onCommitReturnToRoot: @MainActor () -> Void
    let onResetReturnToRoot: @MainActor () -> Void

    func makeUIViewController(context: Context) -> ObserverViewController {
        let controller = ObserverViewController()
        controller.hidesTabBar = hidesTabBar
        controller.onCommitReturnToRoot = onCommitReturnToRoot
        controller.onResetReturnToRoot = onResetReturnToRoot
        return controller
    }

    func updateUIViewController(_ uiViewController: ObserverViewController, context: Context) {
        uiViewController.hidesTabBar = hidesTabBar
        uiViewController.onCommitReturnToRoot = onCommitReturnToRoot
        uiViewController.onResetReturnToRoot = onResetReturnToRoot
    }

    final class ObserverViewController: UIViewController {
        var hidesTabBar = false
        var onCommitReturnToRoot: (@MainActor () -> Void)?
        var onResetReturnToRoot: (@MainActor () -> Void)?
        private var transitionToken: UInt64 = 0

        override func loadView() {
            let emptyView = UIView(frame: .zero)
            emptyView.isUserInteractionEnabled = false
            emptyView.backgroundColor = .clear
            emptyView.isHidden = true
            emptyView.isAccessibilityElement = false
            emptyView.accessibilityElementsHidden = true
            view = emptyView
        }

        override func viewWillAppear(_ animated: Bool) {
            super.viewWillAppear(animated)
            observeReturnToRootIfNeeded()
        }

        override func viewWillDisappear(_ animated: Bool) {
            super.viewWillDisappear(animated)
            guard let nav = navigationController,
                  let coordinator = nav.transitionCoordinator,
                  let rootNavChild = directNavigationChild(in: nav),
                  coordinator.viewController(forKey: .from) === rootNavChild else {
                return
            }
            transitionToken &+= 1
            let token = transitionToken
            DispatchQueue.main.async { [weak self] in
                guard let self, self.transitionToken == token else { return }
                self.onResetReturnToRoot?()
            }
        }

        private func observeReturnToRootIfNeeded() {
            guard hidesTabBar,
                  let nav = navigationController,
                  let coordinator = nav.transitionCoordinator,
                  let rootNavChild = directNavigationChild(in: nav),
                  coordinator.viewController(forKey: .to) === rootNavChild else {
                return
            }

            transitionToken &+= 1
            let token = transitionToken

            if !coordinator.isInteractive {
                DispatchQueue.main.async { [weak self] in
                    guard let self, self.transitionToken == token else { return }
                    self.onCommitReturnToRoot?()
                }
            } else {
                coordinator.notifyWhenInteractionChanges { [weak self] context in
                    guard let self, self.transitionToken == token else { return }
                    if !context.isCancelled {
                        DispatchQueue.main.async { [weak self] in
                            guard let self, self.transitionToken == token else { return }
                            self.onCommitReturnToRoot?()
                        }
                    }
                }
            }

            coordinator.animate(alongsideTransition: nil) { [weak self] context in
                guard let self, self.transitionToken == token else { return }
                if context.isCancelled {
                    DispatchQueue.main.async { [weak self] in
                        guard let self, self.transitionToken == token else { return }
                        self.onResetReturnToRoot?()
                    }
                }
            }
        }

        private func directNavigationChild(in nav: UINavigationController) -> UIViewController? {
            var cursor: UIViewController? = self
            while let current = cursor {
                if current.parent === nav {
                    return current
                }
                cursor = current.parent
            }
            return nil
        }
    }
}
