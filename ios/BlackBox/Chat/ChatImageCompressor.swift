import UIKit

/// B2 聊天图片上传前压缩:大图先 downscale 到长边 2048,再统一压成
/// jpeg 0.85(对齐头像做法,见 CharacterFormView)。解码失败返回 nil,
/// 调用方回退原始数据,不阻断发送。
enum ChatImageCompressor {
    /// 长边上限(像素)。
    static let maxLongEdge: CGFloat = 2048
    /// jpeg 压缩质量(与头像一致)。
    static let jpegQuality: CGFloat = 0.85

    struct Prepared: Equatable, Sendable {
        let data: Data
        let filename: String
        let mimeType: String
    }

    /// 压缩为 jpeg;`filename` 统一改成 .jpg 后缀。
    static func prepare(_ data: Data, filename: String = "图片") -> Prepared? {
        guard let image = UIImage(data: data) else { return nil }
        let size = image.size
        let longEdge = max(size.width, size.height)
        let source: UIImage
        if longEdge > maxLongEdge, longEdge > 0 {
            let scale = maxLongEdge / longEdge
            let target = CGSize(width: size.width * scale, height: size.height * scale)
            // preparingThumbnail 按像素重采样;失败则退回原图继续压 jpeg。
            source = image.preparingThumbnail(of: target) ?? image
        } else {
            source = image
        }
        guard let jpeg = source.jpegData(compressionQuality: jpegQuality) else { return nil }
        let stem = (filename as NSString).deletingPathExtension
        let normalizedName = stem.isEmpty ? filename : stem
        return Prepared(data: jpeg, filename: "\(normalizedName).jpg", mimeType: "image/jpeg")
    }
}
