import SwiftUI

/// 头像(设计基调 §6):有图显示图,无图 = 首字(墨灰,满足 WCAG AA 对比度) + 主色淡染底(15%,深色 20%)。
public struct BBAvatar: View {
    let url: URL?
    let name: String
    let size: CGFloat

    @Environment(\.colorScheme) private var colorScheme

    public init(url: URL? = nil, name: String, size: CGFloat = 44) {
        self.url = url
        self.name = name
        self.size = size
    }

    public var body: some View {
        Group {
            if let url {
                AsyncImage(url: url) { phase in
                    switch phase {
                    case let .success(image):
                        image.resizable().scaledToFill()
                    default:
                        fallback
                    }
                }
            } else {
                fallback
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
        .accessibilityLabel(name)
    }

    private var fallback: some View {
        ZStack {
            Circle().fill(Color.bbAccentTint(for: colorScheme))
            Text(initial)
                .font(.system(size: size * 0.42, weight: .medium))
                .foregroundStyle(Color.bbInk)
        }
    }

    private var initial: String {
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? "✦" : String(trimmed.prefix(1)).uppercased()
    }
}

#Preview("浅色") {
    HStack(spacing: 16) {
        BBAvatar(name: "小满")
        BBAvatar(url: URL(string: "https://example.com/avatar.png"), name: "Ada", size: 56)
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    HStack(spacing: 16) {
        BBAvatar(name: "小满")
        BBAvatar(url: URL(string: "https://example.com/avatar.png"), name: "Ada", size: 56)
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
