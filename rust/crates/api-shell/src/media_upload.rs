use std::path::Path;

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use uuid::Uuid;

use crate::media_asset::{
    MediaAssetCreateRequest, MediaAssetCreateResponseContract, MediaAssetDeleteRequest,
    MediaAssetDeleteResponseContract, MediaAssetError, create_media_asset, delete_media_asset,
    validate_media_asset_create_request, validate_media_asset_delete_request,
};
use crate::media_storage_path::{
    MediaFileDeleteRequest, MediaFileError, MediaFileVisibilityRequest,
    MediaFileVisibilityResponseContract, MediaFileWriteRequest, delete_media_file,
    media_filename_dangerous_extension, media_mime_type_allowed,
    media_relative_storage_path_is_safe, probe_media_file_visibility, sanitize_media_filename,
    write_media_file,
};
use crate::message_media::{
    MessageMediaError, MessageMediaLinkRequest, MessageMediaLinkResponseContract,
    link_message_media, validate_message_media_link_display_order,
};
use sqlx::PgPool;

const DEFAULT_ALLOWED_MIME_PREFIXES: &[&str] = &[
    "image/",
    "video/",
    "audio/",
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument",
    "text/plain",
];

pub fn default_media_upload_allowed_mime_prefixes() -> Vec<String> {
    DEFAULT_ALLOWED_MIME_PREFIXES
        .iter()
        .map(|prefix| (*prefix).to_string())
        .collect()
}

const PNG_SIGNATURE: &[u8; 8] = b"\x89PNG\r\n\x1a\n";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadCreateRequest {
    pub user_id: Uuid,
    pub filename: String,
    pub storage_path: String,
    pub mime_type: String,
    #[serde(default)]
    pub allowed_mime_prefixes: Vec<String>,
    pub file_size: i64,
    pub checksum: String,
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub content_bytes: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadCreateResponseContract {
    pub asset: MediaAssetCreateResponseContract,
    pub bytes_written: usize,
    pub rollback_on_db_failure: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadDeleteRequest {
    pub user_id: Uuid,
    pub asset_id: Uuid,
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadDeleteResponseContract {
    pub asset: MediaAssetDeleteResponseContract,
    pub file_deleted: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageUploadMessageMediaLinkRequest {
    pub upload: MediaUploadCreateRequest,
    pub message_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageUploadMessageMediaLinkResponseContract {
    pub upload: MediaUploadCreateResponseContract,
    pub link: MessageMediaLinkResponseContract,
    pub rollback_on_link_failure: bool,
}

#[derive(Debug)]
pub enum MediaUploadError {
    InvalidInput(String),
    File(MediaFileError),
    Asset(MediaAssetError),
    MessageMedia(MessageMediaError),
    AssetWithRollbackFailure {
        asset: MediaAssetError,
        rollback: MediaFileError,
    },
    FileVisibilityWithRollbackFailure {
        visibility: Box<MediaUploadError>,
        rollback: MediaFileError,
    },
    MessageMediaWithRollbackFailure {
        message_media: MessageMediaError,
        rollback: Box<MediaUploadError>,
    },
}

impl MediaUploadError {
    pub fn message(&self) -> String {
        match self {
            Self::InvalidInput(message) => message.clone(),
            Self::File(err) => err.message(),
            Self::Asset(err) => err.message(),
            Self::MessageMedia(err) => err.message(),
            Self::AssetWithRollbackFailure { asset, rollback } => format!(
                "{}; rollback failed after media file write: {}",
                asset.message(),
                rollback.message()
            ),
            Self::FileVisibilityWithRollbackFailure {
                visibility,
                rollback,
            } => format!(
                "{}; rollback failed after media file visibility check: {}",
                visibility.message(),
                rollback.message()
            ),
            Self::MessageMediaWithRollbackFailure {
                message_media,
                rollback,
            } => format!(
                "{}; rollback failed after generated-image media link: {}",
                message_media.message(),
                rollback.message()
            ),
        }
    }
}

impl std::fmt::Display for MediaUploadError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MediaUploadError {}

impl From<MediaFileError> for MediaUploadError {
    fn from(value: MediaFileError) -> Self {
        Self::File(value)
    }
}

impl From<MediaAssetError> for MediaUploadError {
    fn from(value: MediaAssetError) -> Self {
        Self::Asset(value)
    }
}

impl From<MessageMediaError> for MediaUploadError {
    fn from(value: MessageMediaError) -> Self {
        Self::MessageMedia(value)
    }
}

fn detect_media_mime_type_from_bytes(content_bytes: &[u8]) -> Option<&'static str> {
    if is_png_image_header(content_bytes) {
        return Some("image/png");
    }
    if is_jpeg_image_header(content_bytes) {
        return Some("image/jpeg");
    }
    if is_gif_image_header(content_bytes) {
        return Some("image/gif");
    }
    if is_webp_container_header(content_bytes) {
        return Some("image/webp");
    }
    if is_pdf_file_header(content_bytes) {
        return Some("application/pdf");
    }
    if let Some(mp4_mime_type) = detect_mp4_family_mime_type(content_bytes) {
        return Some(mp4_mime_type);
    }
    if is_webm_container_header(content_bytes) {
        return Some("video/webm");
    }
    if is_adts_aac_header(content_bytes) {
        return Some("audio/aac");
    }
    if is_id3v2_header(content_bytes) || is_mpeg_audio_frame_header(content_bytes) {
        return Some("audio/mpeg");
    }
    if is_wav_fmt_chunk_header(content_bytes) {
        return Some("audio/wav");
    }
    if is_ogg_page_header(content_bytes) {
        return Some("application/ogg");
    }
    if is_flac_stream_marker(content_bytes) {
        return Some("audio/flac");
    }
    None
}

fn is_png_image_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 33
        || !content_bytes.starts_with(PNG_SIGNATURE)
        || &content_bytes[12..16] != b"IHDR"
    {
        return false;
    }
    let ihdr_chunk_size = u32::from_be_bytes([
        content_bytes[8],
        content_bytes[9],
        content_bytes[10],
        content_bytes[11],
    ]);
    ihdr_chunk_size == 13
}

fn is_jpeg_image_header(content_bytes: &[u8]) -> bool {
    content_bytes.starts_with(b"\xff\xd8\xff")
        && detect_jpeg_dimensions_from_bytes(content_bytes).is_some()
}

fn is_gif_image_header(content_bytes: &[u8]) -> bool {
    content_bytes.len() >= 13
        && (content_bytes.starts_with(b"GIF87a") || content_bytes.starts_with(b"GIF89a"))
}

fn is_pdf_file_header(content_bytes: &[u8]) -> bool {
    content_bytes.len() >= 9
        && content_bytes.starts_with(b"%PDF-")
        && content_bytes[5].is_ascii_digit()
        && content_bytes[6] == b'.'
        && content_bytes[7].is_ascii_digit()
        && matches!(content_bytes[8], b'\r' | b'\n')
}

fn is_adts_aac_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 7 || content_bytes[0] != 0xff || (content_bytes[1] & 0xf0) != 0xf0 {
        return false;
    }
    let layer = (content_bytes[1] >> 1) & 0x03;
    let protection_absent = content_bytes[1] & 0x01 == 0x01;
    let profile = content_bytes[2] >> 6;
    let sampling_frequency_index = (content_bytes[2] >> 2) & 0x0f;
    if layer != 0 || profile == 0x03 || sampling_frequency_index == 0x0f {
        return false;
    }
    let header_len = if protection_absent { 7 } else { 9 };
    if content_bytes.len() < header_len {
        return false;
    }
    let frame_length = ((usize::from(content_bytes[3] & 0x03)) << 11)
        | (usize::from(content_bytes[4]) << 3)
        | usize::from((content_bytes[5] & 0xe0) >> 5);
    frame_length >= header_len && content_bytes.len() >= frame_length
}

fn is_id3v2_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 10 || !content_bytes.starts_with(b"ID3") {
        return false;
    }
    let major_version = content_bytes[3];
    let revision = content_bytes[4];
    let size_bytes = &content_bytes[6..10];
    if !(2..=4).contains(&major_version)
        || revision == 0xff
        || !size_bytes.iter().all(|byte| byte & 0x80 == 0)
    {
        return false;
    }
    let tag_size = size_bytes
        .iter()
        .fold(0usize, |size, byte| (size << 7) | usize::from(*byte));
    tag_size > 0 && content_bytes.len() >= 10 + tag_size
}

fn is_wav_fmt_chunk_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 20
        || !content_bytes.starts_with(b"RIFF")
        || &content_bytes[8..12] != b"WAVE"
        || &content_bytes[12..16] != b"fmt "
    {
        return false;
    }
    let chunk_size = u32::from_le_bytes([
        content_bytes[16],
        content_bytes[17],
        content_bytes[18],
        content_bytes[19],
    ]) as usize;
    let riff_size = u32::from_le_bytes([
        content_bytes[4],
        content_bytes[5],
        content_bytes[6],
        content_bytes[7],
    ]) as usize;
    let Some(fmt_chunk_end) = 12_usize.checked_add(chunk_size) else {
        return false;
    };
    let Some(riff_declared_end) = 8_usize.checked_add(riff_size) else {
        return false;
    };
    chunk_size >= 16
        && riff_size >= fmt_chunk_end
        && content_bytes.len() >= 20 + chunk_size
        && content_bytes.len() >= riff_declared_end
}

fn detect_mp4_family_mime_type(content_bytes: &[u8]) -> Option<&'static str> {
    if content_bytes.len() < 16 || &content_bytes[4..8] != b"ftyp" {
        return None;
    }
    let box_size = u32::from_be_bytes([
        content_bytes[0],
        content_bytes[1],
        content_bytes[2],
        content_bytes[3],
    ]) as usize;
    if box_size < 16 || content_bytes.len() < box_size {
        return None;
    }
    match &content_bytes[8..12] {
        b"avif" => Some("image/avif"),
        b"M4A " | b"M4B " | b"M4P " => Some("audio/mp4"),
        brand if is_mp4_video_brand(brand) => Some("video/mp4"),
        _ => None,
    }
}

fn is_mp4_video_brand(brand: &[u8]) -> bool {
    matches!(
        brand,
        b"mp41" | b"mp42" | b"isom" | b"iso2" | b"avc1" | b"M4V "
    )
}

fn is_webm_container_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 5 || !content_bytes.starts_with(b"\x1A\x45\xDF\xA3") {
        return false;
    }
    let Some((size_len, ebml_payload_size)) = read_ebml_vint_size(&content_bytes[4..]) else {
        return false;
    };
    let ebml_payload_start = 4 + size_len;
    let Some(ebml_payload_end) = ebml_payload_start.checked_add(ebml_payload_size) else {
        return false;
    };
    if content_bytes.len() < ebml_payload_end {
        return false;
    }
    let scan_len = ebml_payload_size.min(512);
    let scan_end = ebml_payload_start + scan_len;
    content_bytes[ebml_payload_start..scan_end]
        .windows(7)
        .any(|window| window == b"\x42\x82\x84webm")
}

fn read_ebml_vint_size(bytes: &[u8]) -> Option<(usize, usize)> {
    let first = *bytes.first()?;
    let leading_zeros = usize::try_from(first.leading_zeros()).ok()?;
    if leading_zeros >= 8 {
        return None;
    }
    let width = leading_zeros + 1;
    if bytes.len() < width {
        return None;
    }
    let marker_mask = 1_u8 << (8 - width);
    let mut value = usize::from(first & !marker_mask);
    for byte in &bytes[1..width] {
        value = (value << 8) | usize::from(*byte);
    }
    let max_value = 1_usize.checked_shl((7 * width) as u32)?.checked_sub(1)?;
    if value == max_value {
        return None;
    }
    Some((width, value))
}

fn is_webp_container_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 20
        || !content_bytes.starts_with(b"RIFF")
        || &content_bytes[8..12] != b"WEBP"
    {
        return false;
    }
    let riff_size = u32::from_le_bytes([
        content_bytes[4],
        content_bytes[5],
        content_bytes[6],
        content_bytes[7],
    ]) as usize;
    if riff_size < 12 || content_bytes.len() < 8 + riff_size {
        return false;
    }
    let chunk_size = u32::from_le_bytes([
        content_bytes[16],
        content_bytes[17],
        content_bytes[18],
        content_bytes[19],
    ]) as usize;
    if content_bytes.len() < 20 + chunk_size {
        return false;
    }
    match &content_bytes[12..16] {
        b"VP8X" => chunk_size >= 10,
        b"VP8 " => chunk_size >= 10 && &content_bytes[23..26] == b"\x9d\x01\x2a",
        b"VP8L" => chunk_size >= 5 && content_bytes[20] == 0x2f,
        _ => false,
    }
}

fn is_ogg_page_header(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 27 || !content_bytes.starts_with(b"OggS") || content_bytes[4] != 0 {
        return false;
    }
    let page_segments = usize::from(content_bytes[26]);
    let segment_table_end = 27 + page_segments;
    if content_bytes.len() < segment_table_end {
        return false;
    }
    let payload_len: usize = content_bytes[27..segment_table_end]
        .iter()
        .map(|segment_len| usize::from(*segment_len))
        .sum();
    content_bytes.len() >= segment_table_end + payload_len
}

fn is_flac_stream_marker(content_bytes: &[u8]) -> bool {
    if content_bytes.len() < 42 || !content_bytes.starts_with(b"fLaC") {
        return false;
    }
    let flac_metadata_block_type = content_bytes[4] & 0x7f;
    let flac_metadata_block_len = ((usize::from(content_bytes[5])) << 16)
        | ((usize::from(content_bytes[6])) << 8)
        | usize::from(content_bytes[7]);
    flac_metadata_block_type == 0
        && flac_metadata_block_len == 34
        && content_bytes.len() >= 8 + flac_metadata_block_len
}

fn is_mpeg_audio_frame_header(content_bytes: &[u8]) -> bool {
    let [first, second, third, _fourth, ..] = content_bytes else {
        return false;
    };
    if *first != 0xff || (*second & 0xe0) != 0xe0 {
        return false;
    }
    let mpeg_version = (*second >> 3) & 0x03;
    let layer = (*second >> 1) & 0x03;
    let bitrate_index = (*third >> 4) & 0x0f;
    let sample_rate_index = (*third >> 2) & 0x03;
    if mpeg_version == 0x01
        || layer == 0x00
        || bitrate_index == 0x00
        || bitrate_index == 0x0f
        || sample_rate_index == 0x03
    {
        return false;
    }
    let Some(bitrate_kbps) = mpeg_audio_bitrate_kbps(mpeg_version, layer, bitrate_index) else {
        return false;
    };
    let Some(sample_rate_hz) = mpeg_audio_sample_rate_hz(mpeg_version, sample_rate_index) else {
        return false;
    };
    let bitrate_bps = usize::from(bitrate_kbps) * 1000;
    let padding = usize::from((*third >> 1) & 0x01);
    let frame_length = match layer {
        0x03 => ((12 * bitrate_bps / sample_rate_hz) + padding) * 4,
        0x02 => (144 * bitrate_bps / sample_rate_hz) + padding,
        0x01 if mpeg_version == 0x03 => (144 * bitrate_bps / sample_rate_hz) + padding,
        0x01 => (72 * bitrate_bps / sample_rate_hz) + padding,
        _ => return false,
    };
    frame_length >= 4 && content_bytes.len() >= frame_length
}

fn mpeg_audio_bitrate_kbps(mpeg_version: u8, layer: u8, bitrate_index: u8) -> Option<u16> {
    let table_index = usize::from(bitrate_index.checked_sub(1)?);
    match (mpeg_version == 0x03, layer) {
        (true, 0x03) => Some(
            [
                32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448,
            ][table_index],
        ),
        (true, 0x02) => Some(
            [
                32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384,
            ][table_index],
        ),
        (true, 0x01) => Some(
            [
                32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320,
            ][table_index],
        ),
        (false, 0x03) => Some(
            [
                32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256,
            ][table_index],
        ),
        (false, 0x02 | 0x01) => {
            Some([8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160][table_index])
        }
        _ => None,
    }
}

fn mpeg_audio_sample_rate_hz(mpeg_version: u8, sample_rate_index: u8) -> Option<usize> {
    let table_index = usize::from(sample_rate_index);
    match mpeg_version {
        0x03 => Some([44_100, 48_000, 32_000][table_index]),
        0x02 => Some([22_050, 24_000, 16_000][table_index]),
        0x00 => Some([11_025, 12_000, 8_000][table_index]),
        _ => None,
    }
}

pub(crate) fn validate_media_upload_same_user_storage_path(
    user_id: Uuid,
    storage_path: &str,
) -> Result<(), MediaUploadError> {
    if user_id.is_nil()
        || storage_path.is_empty()
        || storage_path.trim() != storage_path
        || storage_path.contains('\\')
        || storage_path.chars().any(char::is_control)
        || !media_relative_storage_path_is_safe(storage_path)
    {
        return Err(MediaUploadError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    }
    let parts: Vec<&str> = storage_path.split('/').collect();
    let expected_user_id = user_id.to_string();
    let valid_shape = parts.len() == 5
        && !parts.iter().any(|segment| matches!(*segment, "." | ".."))
        && parts[0] == "uploads"
        && parts[1] == expected_user_id.as_str()
        && parts[2].len() == 4
        && parts[2].chars().all(|ch| ch.is_ascii_digit())
        && parts[3].len() == 2
        && parts[3].chars().all(|ch| ch.is_ascii_digit())
        && parts[3]
            .parse::<u8>()
            .is_ok_and(|month| (1..=12).contains(&month))
        && !parts[4].is_empty()
        && parts[4].trim() == parts[4];
    if !valid_shape {
        return Err(MediaUploadError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    }
    Ok(())
}

fn validate_media_upload_filename_matches_storage_path(
    filename: &str,
    storage_path: &str,
) -> Result<(), MediaUploadError> {
    let Some(storage_filename) = storage_path.rsplit('/').next() else {
        return Err(MediaUploadError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    };
    let expected_suffix = format!("_{}", sanitize_media_filename(filename));
    let Some(prefix) = storage_filename.strip_suffix(&expected_suffix) else {
        return Err(MediaUploadError::InvalidInput(
            "storage_path filename does not match filename".to_string(),
        ));
    };
    if prefix.len() != 8 || !prefix.chars().all(|ch| ch.is_ascii_hexdigit()) {
        return Err(MediaUploadError::InvalidInput(
            "storage_path filename does not match filename".to_string(),
        ));
    }
    Ok(())
}

fn generated_image_filename_extension(filename: &str) -> Option<String> {
    let filename = sanitize_media_filename(filename);
    let suffix = filename.strip_prefix("generated_")?;
    let (hex, extension) = suffix.rsplit_once('.')?;
    if hex.len() == 8 && hex.chars().all(|ch| ch.is_ascii_hexdigit()) {
        Some(extension.to_string())
    } else {
        None
    }
}

fn validate_generated_image_upload_filename_and_mime(
    request: &MediaUploadCreateRequest,
) -> Result<(), MediaUploadError> {
    if sanitize_media_filename(&request.filename) != request.filename {
        return Err(MediaUploadError::InvalidInput(
            "generated image filename must not contain path components".to_string(),
        ));
    }
    let Some(extension) = generated_image_filename_extension(&request.filename) else {
        return Err(MediaUploadError::InvalidInput(
            "generated image filename must match generated_<8 hex>.(png|jpg)".to_string(),
        ));
    };
    let expected_mime = match extension.as_str() {
        "png" => "image/png",
        "jpg" => "image/jpeg",
        _ => {
            return Err(MediaUploadError::InvalidInput(
                "generated image filename must match generated_<8 hex>.(png|jpg)".to_string(),
            ));
        }
    };
    if request.mime_type != expected_mime {
        return Err(MediaUploadError::InvalidInput(
            "generated image filename extension must match mime_type".to_string(),
        ));
    }
    Ok(())
}

fn validate_generated_image_upload_identity(
    request: &MediaUploadCreateRequest,
    message_id: Uuid,
) -> Result<(), MediaUploadError> {
    if request.user_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "generated image upload user_id is required".to_string(),
        ));
    }
    if message_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "generated image message_id is required".to_string(),
        ));
    }
    Ok(())
}

fn declared_mime_type_matches_detected(declared: &str, detected: &str) -> bool {
    declared == detected
        || matches!(
            (declared, detected),
            ("audio/x-wav" | "audio/wave" | "audio/vnd.wave", "audio/wav")
                | ("audio/x-flac", "audio/flac")
                | ("audio/x-m4a", "audio/mp4")
                | ("audio/ogg" | "video/ogg", "application/ogg")
        )
}

fn declared_mime_type_requires_known_signature(mime_type: &str) -> bool {
    matches!(
        mime_type,
        "image/png"
            | "image/jpeg"
            | "image/gif"
            | "image/webp"
            | "image/avif"
            | "application/pdf"
            | "video/mp4"
            | "video/webm"
            | "audio/mpeg"
            | "audio/aac"
            | "audio/mp4"
            | "audio/x-m4a"
            | "audio/wav"
            | "audio/x-wav"
            | "audio/wave"
            | "audio/vnd.wave"
            | "audio/ogg"
            | "audio/flac"
            | "audio/x-flac"
            | "video/ogg"
            | "application/ogg"
    )
}

fn preserve_declared_ogg_alias(declared: &str, detected: &str) -> bool {
    matches!(
        (declared, detected),
        ("audio/ogg" | "video/ogg", "application/ogg")
    )
}

pub fn resolve_media_upload_public_route_mime_type(
    declared_mime_type: &str,
    content_bytes: &[u8],
) -> Result<String, MediaUploadError> {
    let declared_mime_type = declared_mime_type.trim();
    let declared_mime_type = if declared_mime_type.is_empty() {
        "application/octet-stream"
    } else {
        declared_mime_type
    };

    match detect_media_mime_type_from_bytes(content_bytes) {
        Some(detected_mime_type)
            if preserve_declared_ogg_alias(declared_mime_type, detected_mime_type) =>
        {
            Ok(declared_mime_type.to_string())
        }
        Some(detected_mime_type) => Ok(detected_mime_type.to_string()),
        None if declared_mime_type_requires_known_signature(declared_mime_type) => {
            Err(MediaUploadError::InvalidInput(
                "content_bytes do not match mime_type: unknown signature".to_string(),
            ))
        }
        None => Ok(declared_mime_type.to_string()),
    }
}

pub fn detect_image_dimensions_from_bytes(content_bytes: &[u8]) -> Option<(i32, i32)> {
    if is_png_image_header(content_bytes) {
        let width = u32::from_be_bytes(content_bytes[16..20].try_into().ok()?);
        let height = u32::from_be_bytes(content_bytes[20..24].try_into().ok()?);
        return i32::try_from(width).ok().zip(i32::try_from(height).ok());
    }
    if is_gif_image_header(content_bytes) {
        let width = u16::from_le_bytes(content_bytes[6..8].try_into().ok()?);
        let height = u16::from_le_bytes(content_bytes[8..10].try_into().ok()?);
        return Some((i32::from(width), i32::from(height)));
    }
    if content_bytes.len() >= 16
        && content_bytes.starts_with(b"RIFF")
        && &content_bytes[8..12] == b"WEBP"
    {
        return detect_webp_dimensions_from_bytes(content_bytes);
    }
    if content_bytes.len() >= 4 && content_bytes.starts_with(b"\xff\xd8") {
        return detect_jpeg_dimensions_from_bytes(content_bytes);
    }
    None
}

fn read_webp_u24_le(bytes: &[u8]) -> Option<u32> {
    Some(
        u32::from(bytes.first().copied()?)
            | (u32::from(bytes.get(1).copied()?) << 8)
            | (u32::from(bytes.get(2).copied()?) << 16),
    )
}

fn detect_webp_dimensions_from_bytes(content_bytes: &[u8]) -> Option<(i32, i32)> {
    let chunk_type = content_bytes.get(12..16)?;
    match chunk_type {
        b"VP8X" if content_bytes.len() >= 30 => {
            let width = read_webp_u24_le(&content_bytes[24..27])? + 1;
            let height = read_webp_u24_le(&content_bytes[27..30])? + 1;
            i32::try_from(width).ok().zip(i32::try_from(height).ok())
        }
        b"VP8 " if content_bytes.len() >= 30 && &content_bytes[23..26] == b"\x9d\x01\x2a" => {
            let width = u16::from_le_bytes(content_bytes[26..28].try_into().ok()?) & 0x3fff;
            let height = u16::from_le_bytes(content_bytes[28..30].try_into().ok()?) & 0x3fff;
            Some((i32::from(width), i32::from(height)))
        }
        b"VP8L" if content_bytes.len() >= 25 && content_bytes[20] == 0x2f => {
            let b1 = u32::from(content_bytes[21]);
            let b2 = u32::from(content_bytes[22]);
            let b3 = u32::from(content_bytes[23]);
            let b4 = u32::from(content_bytes[24]);
            let width = 1 + (((b2 & 0x3f) << 8) | b1);
            let height = 1 + ((b4 << 10) | (b3 << 2) | ((b2 & 0xc0) >> 6));
            i32::try_from(width).ok().zip(i32::try_from(height).ok())
        }
        _ => None,
    }
}

fn jpeg_sof_marker_carries_dimensions(marker: u8) -> bool {
    matches!(
        marker,
        0xc0 | 0xc1 | 0xc2 | 0xc3 | 0xc5 | 0xc6 | 0xc7 | 0xc9 | 0xca | 0xcb | 0xcd | 0xce | 0xcf
    )
}

fn detect_jpeg_dimensions_from_bytes(content_bytes: &[u8]) -> Option<(i32, i32)> {
    let mut index = 2;
    while index + 4 <= content_bytes.len() {
        if content_bytes[index] != 0xff {
            return None;
        }
        while index < content_bytes.len() && content_bytes[index] == 0xff {
            index += 1;
        }
        if index >= content_bytes.len() {
            return None;
        }
        let marker = content_bytes[index];
        index += 1;
        if marker == 0xd9 || marker == 0xda {
            return None;
        }
        if marker == 0x01 || (0xd0..=0xd7).contains(&marker) {
            continue;
        }
        if index + 2 > content_bytes.len() {
            return None;
        }
        let segment_length = usize::from(u16::from_be_bytes(
            content_bytes[index..index + 2].try_into().ok()?,
        ));
        if segment_length < 2 || index + segment_length > content_bytes.len() {
            return None;
        }
        if jpeg_sof_marker_carries_dimensions(marker) {
            if segment_length < 7 {
                return None;
            }
            let height = u16::from_be_bytes(content_bytes[index + 3..index + 5].try_into().ok()?);
            let width = u16::from_be_bytes(content_bytes[index + 5..index + 7].try_into().ok()?);
            return Some((i32::from(width), i32::from(height)));
        }
        index += segment_length;
    }
    None
}

fn validate_detected_image_dimensions(
    declared_width: Option<i32>,
    declared_height: Option<i32>,
    content_bytes: &[u8],
) -> Result<(), MediaUploadError> {
    let Some((detected_width, detected_height)) = detect_image_dimensions_from_bytes(content_bytes)
    else {
        return Ok(());
    };
    if declared_width != Some(detected_width) || declared_height != Some(detected_height) {
        return Err(MediaUploadError::InvalidInput(
            "image dimensions must match content_bytes".to_string(),
        ));
    }
    Ok(())
}

fn resolve_allowed_mime_prefixes(allowed_mime_prefixes: &[String]) -> Vec<String> {
    if allowed_mime_prefixes.is_empty() {
        DEFAULT_ALLOWED_MIME_PREFIXES
            .iter()
            .map(|prefix| prefix.to_string())
            .collect()
    } else {
        allowed_mime_prefixes.to_vec()
    }
}

fn compute_media_upload_sha256_hex(content_bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(content_bytes))
}

fn validate_media_upload_checksum(
    declared_checksum: &str,
    content_bytes: &[u8],
) -> Result<String, MediaUploadError> {
    let normalized_checksum = declared_checksum.trim().to_ascii_lowercase();
    if normalized_checksum.is_empty() {
        return Err(MediaUploadError::InvalidInput(
            "checksum is required".to_string(),
        ));
    }
    let computed_checksum = compute_media_upload_sha256_hex(content_bytes);
    if normalized_checksum != computed_checksum {
        return Err(MediaUploadError::InvalidInput(
            "checksum must match content_bytes sha256".to_string(),
        ));
    }
    Ok(computed_checksum)
}

pub fn validate_media_upload_content(
    user_id: Uuid,
    storage_path: &str,
    mime_type: &str,
    allowed_mime_prefixes: &[String],
    content_bytes: &[u8],
) -> Result<(), MediaUploadError> {
    if user_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "media upload user_id is required".to_string(),
        ));
    }
    validate_media_upload_same_user_storage_path(user_id, storage_path)?;
    let effective_allowed_mime_prefixes = resolve_allowed_mime_prefixes(allowed_mime_prefixes);
    if !media_mime_type_allowed(mime_type, &effective_allowed_mime_prefixes) {
        return Err(MediaUploadError::InvalidInput(format!(
            "File type not allowed: {mime_type}"
        )));
    }
    match detect_media_mime_type_from_bytes(content_bytes) {
        Some(detected_mime_type)
            if !declared_mime_type_matches_detected(mime_type, detected_mime_type) =>
        {
            Err(MediaUploadError::InvalidInput(format!(
                "content_bytes do not match mime_type: {detected_mime_type}"
            )))
        }
        Some(_) => Ok(()),
        None if declared_mime_type_requires_known_signature(mime_type) => {
            Err(MediaUploadError::InvalidInput(
                "content_bytes do not match mime_type: unknown signature".to_string(),
            ))
        }
        None => Ok(()),
    }
}

pub fn validate_media_upload_create_request(
    request: &MediaUploadCreateRequest,
) -> Result<MediaAssetCreateRequest, MediaUploadError> {
    if request.user_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "media upload user_id is required".to_string(),
        ));
    }
    if let Some(extension) = media_filename_dangerous_extension(&request.filename) {
        return Err(MediaUploadError::InvalidInput(format!(
            "File type not allowed: {extension}"
        )));
    }
    if request.file_size < 0 {
        return Err(MediaUploadError::InvalidInput(
            "file_size must be non-negative".to_string(),
        ));
    }
    if request.content_bytes.len() as i64 != request.file_size {
        return Err(MediaUploadError::InvalidInput(
            "content_bytes length must match file_size".to_string(),
        ));
    }
    let checksum = validate_media_upload_checksum(&request.checksum, &request.content_bytes)?;
    let effective_allowed_mime_prefixes =
        resolve_allowed_mime_prefixes(&request.allowed_mime_prefixes);
    if !media_mime_type_allowed(&request.mime_type, &effective_allowed_mime_prefixes) {
        return Err(MediaUploadError::InvalidInput(format!(
            "File type not allowed: {}",
            request.mime_type
        )));
    }
    validate_media_upload_content(
        request.user_id,
        &request.storage_path,
        &request.mime_type,
        &request.allowed_mime_prefixes,
        &request.content_bytes,
    )?;
    validate_detected_image_dimensions(request.width, request.height, &request.content_bytes)?;
    validate_media_upload_filename_matches_storage_path(&request.filename, &request.storage_path)?;

    let asset_request = MediaAssetCreateRequest {
        user_id: request.user_id,
        filename: request.filename.clone(),
        storage_path: request.storage_path.clone(),
        mime_type: request.mime_type.clone(),
        file_size: request.file_size,
        checksum,
        width: request.width,
        height: request.height,
    };
    validate_media_asset_create_request(&asset_request).map_err(MediaUploadError::Asset)?;
    Ok(asset_request)
}

pub fn validate_media_upload_delete_request(
    request: &MediaUploadDeleteRequest,
) -> Result<MediaAssetDeleteRequest, MediaUploadError> {
    if request.user_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "media upload user_id is required".to_string(),
        ));
    }
    validate_media_upload_same_user_storage_path(request.user_id, &request.storage_path)?;
    let asset_request = MediaAssetDeleteRequest {
        user_id: request.user_id,
        asset_id: request.asset_id,
        storage_path: request.storage_path.clone(),
    };
    validate_media_asset_delete_request(&asset_request).map_err(MediaUploadError::Asset)?;
    Ok(asset_request)
}

pub fn validate_generated_image_upload_message_media_link_request(
    request: &GeneratedImageUploadMessageMediaLinkRequest,
) -> Result<(), MediaUploadError> {
    validate_generated_image_upload_identity(&request.upload, request.message_id)?;
    validate_generated_image_upload_filename_and_mime(&request.upload)?;
    validate_media_upload_create_request(&request.upload)?;
    validate_message_media_link_display_order(request.display_order)
        .map_err(MediaUploadError::MessageMedia)?;
    Ok(())
}

fn validate_media_upload_written_file_visibility(
    storage_root: &Path,
    storage_path: &str,
    bytes_written: usize,
) -> Result<MediaFileVisibilityResponseContract, MediaUploadError> {
    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: storage_path.to_string(),
        },
    )?;
    let visible_byte_size = visibility.byte_size.ok_or_else(|| {
        MediaUploadError::InvalidInput("visible media byte_size is required".to_string())
    })?;
    if !visibility.exists || !visibility.is_file || visible_byte_size != bytes_written as u64 {
        return Err(MediaUploadError::InvalidInput(
            "media upload visibility evidence must show the same written file".to_string(),
        ));
    }
    Ok(visibility)
}

fn rollback_media_upload_file_after_visibility_failure(
    storage_root: &Path,
    storage_path: &str,
    visibility_error: MediaUploadError,
) -> MediaUploadError {
    match rollback_media_upload_file_or_error(storage_root, storage_path) {
        Ok(()) => visibility_error,
        Err(rollback) => MediaUploadError::FileVisibilityWithRollbackFailure {
            visibility: Box::new(visibility_error),
            rollback,
        },
    }
}

fn delete_media_upload_file_with_absence_check(
    storage_root: &Path,
    storage_path: &str,
    visible_error_message: &'static str,
) -> Result<bool, MediaFileError> {
    let response = delete_media_file(
        storage_root,
        &MediaFileDeleteRequest {
            storage_path: storage_path.to_string(),
        },
    )?;
    if response.deleted {
        return Ok(true);
    }

    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: storage_path.to_string(),
        },
    )?;
    if !visibility.exists {
        return Ok(false);
    }

    Err(MediaFileError::Io(std::io::Error::other(
        visible_error_message,
    )))
}

fn rollback_media_upload_file_or_error(
    storage_root: &Path,
    storage_path: &str,
) -> Result<(), MediaFileError> {
    delete_media_upload_file_with_absence_check(
        storage_root,
        storage_path,
        "media file still exists after rollback",
    )
    .map(|_| ())
}

fn rollback_media_upload_file_after_asset_failure(
    storage_root: &Path,
    storage_path: &str,
    asset_error: MediaAssetError,
) -> MediaUploadError {
    match rollback_media_upload_file_or_error(storage_root, storage_path) {
        Ok(()) => MediaUploadError::Asset(asset_error),
        Err(rollback) => MediaUploadError::AssetWithRollbackFailure {
            asset: asset_error,
            rollback,
        },
    }
}

fn verify_media_upload_write_visibility_or_rollback(
    storage_root: &Path,
    request: &MediaUploadCreateRequest,
    bytes_written: usize,
) -> Result<MediaFileVisibilityResponseContract, MediaUploadError> {
    validate_media_upload_written_file_visibility(
        storage_root,
        &request.storage_path,
        bytes_written,
    )
    .map_err(|visibility_error| {
        rollback_media_upload_file_after_visibility_failure(
            storage_root,
            &request.storage_path,
            visibility_error,
        )
    })
}

pub async fn create_media_upload(
    pool: &PgPool,
    storage_root: &Path,
    request: &MediaUploadCreateRequest,
) -> Result<MediaUploadCreateResponseContract, MediaUploadError> {
    let asset_request = validate_media_upload_create_request(request)?;
    let file_response = write_media_file(
        storage_root,
        &MediaFileWriteRequest {
            storage_path: request.storage_path.clone(),
            content_bytes: request.content_bytes.clone(),
        },
    )?;
    verify_media_upload_write_visibility_or_rollback(
        storage_root,
        request,
        file_response.bytes_written,
    )?;

    match create_media_asset(pool, &asset_request).await {
        Ok(asset) => Ok(MediaUploadCreateResponseContract {
            asset,
            bytes_written: file_response.bytes_written,
            rollback_on_db_failure: true,
        }),
        Err(asset_error) => Err(rollback_media_upload_file_after_asset_failure(
            storage_root,
            &request.storage_path,
            asset_error,
        )),
    }
}

fn validate_media_upload_delete_file_visibility_preflight(
    storage_root: &Path,
    request: &MediaUploadDeleteRequest,
) -> Result<(), MediaUploadError> {
    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: request.storage_path.clone(),
        },
    )?;
    if visibility.exists && !visibility.is_file {
        return Err(MediaUploadError::InvalidInput(
            "media upload delete target must be missing or a regular file".to_string(),
        ));
    }
    Ok(())
}

pub async fn delete_media_upload(
    pool: &PgPool,
    storage_root: &Path,
    request: &MediaUploadDeleteRequest,
) -> Result<MediaUploadDeleteResponseContract, MediaUploadError> {
    let asset_request = validate_media_upload_delete_request(request)?;
    validate_media_upload_delete_file_visibility_preflight(storage_root, request)?;
    let asset_response = delete_media_asset(pool, &asset_request).await?;
    materialize_media_upload_delete_after_asset_response(storage_root, request, asset_response)
}

fn ensure_generated_image_link_failure_rollback_completed(
    storage_root: &Path,
    rollback_request: &MediaUploadDeleteRequest,
    rollback: &MediaUploadDeleteResponseContract,
) -> Result<(), MediaUploadError> {
    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: rollback_request.storage_path.clone(),
        },
    )?;
    let delete_matches = rollback.asset.asset_id == rollback_request.asset_id
        && rollback.asset.storage_path == rollback_request.storage_path
        && rollback.asset.asset_deleted;
    let file_absent = !visibility.exists && !visibility.is_file && visibility.byte_size.is_none();
    if delete_matches && file_absent {
        Ok(())
    } else {
        Err(MediaUploadError::InvalidInput(
            "generated-image link rollback must delete the just-created media asset and file"
                .to_string(),
        ))
    }
}

pub async fn create_generated_image_upload_and_link_message_media(
    pool: &PgPool,
    storage_root: &Path,
    request: &GeneratedImageUploadMessageMediaLinkRequest,
) -> Result<GeneratedImageUploadMessageMediaLinkResponseContract, MediaUploadError> {
    validate_generated_image_upload_message_media_link_request(request)?;
    let upload = create_media_upload(pool, storage_root, &request.upload).await?;
    let link_request = MessageMediaLinkRequest {
        user_id: request.upload.user_id,
        message_id: request.message_id,
        media_asset_id: upload.asset.id,
        display_order: request.display_order,
    };

    match link_message_media(pool, &link_request).await {
        Ok(link) => Ok(GeneratedImageUploadMessageMediaLinkResponseContract {
            upload,
            link,
            rollback_on_link_failure: true,
        }),
        Err(message_media) => {
            let rollback_request = MediaUploadDeleteRequest {
                user_id: request.upload.user_id,
                asset_id: upload.asset.id,
                storage_path: upload.asset.storage_path.clone(),
            };
            let rollback = delete_media_upload(pool, storage_root, &rollback_request).await;
            match rollback {
                Ok(rollback) => {
                    match ensure_generated_image_link_failure_rollback_completed(
                        storage_root,
                        &rollback_request,
                        &rollback,
                    ) {
                        Ok(()) => Err(MediaUploadError::MessageMedia(message_media)),
                        Err(rollback) => Err(MediaUploadError::MessageMediaWithRollbackFailure {
                            message_media,
                            rollback: Box::new(rollback),
                        }),
                    }
                }
                Err(rollback) => Err(MediaUploadError::MessageMediaWithRollbackFailure {
                    message_media,
                    rollback: Box::new(rollback),
                }),
            }
        }
    }
}

fn materialize_media_upload_delete_after_asset_response(
    storage_root: &Path,
    request: &MediaUploadDeleteRequest,
    asset_response: MediaAssetDeleteResponseContract,
) -> Result<MediaUploadDeleteResponseContract, MediaUploadError> {
    if asset_response.asset_id != request.asset_id
        || asset_response.storage_path != request.storage_path
    {
        return Err(MediaUploadError::InvalidInput(
            "media asset delete response must match media upload delete request".to_string(),
        ));
    }

    if !asset_response.asset_deleted {
        return Ok(MediaUploadDeleteResponseContract {
            asset: asset_response,
            file_deleted: false,
        });
    }

    let file_deleted = delete_media_upload_file_with_absence_check(
        storage_root,
        &request.storage_path,
        "media file still exists after asset delete",
    )?;

    Ok(MediaUploadDeleteResponseContract {
        asset: asset_response,
        file_deleted,
    })
}

#[cfg(test)]
mod tests {
    use uuid::Uuid;

    use super::{
        MediaUploadDeleteRequest, validate_media_upload_delete_request,
        validate_media_upload_same_user_storage_path,
    };

    #[test]
    fn same_user_storage_key_validator_enforces_strict_confinement() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000741").expect("uuid");
        let other_id = Uuid::parse_str("00000000-0000-0000-0000-000000000742").expect("uuid");
        let asset_id = Uuid::parse_str("00000000-0000-0000-0000-000000000743").expect("uuid");

        let valid = format!("uploads/{user_id}/2026/04/abcd1234_photo.png");
        validate_media_upload_same_user_storage_path(user_id, &valid)
            .expect("valid owned upload path should pass");

        assert!(
            validate_media_upload_same_user_storage_path(
                Uuid::nil(),
                &format!("uploads/{}/2026/04/abcd1234_photo.png", Uuid::nil())
            )
            .is_err(),
            "nil user_id must be rejected"
        );

        let rejected = [
            format!("uploads/{other_id}/2026/04/abcd1234_photo.png"),
            format!("uploads/{user_id}/2026/04/..\\secret.png"),
            format!("uploads/{user_id}/2026/04/bad\0name.png"),
            format!("uploads/{user_id}/2026/04/bad\nname.png"),
            format!("uploads/{user_id}/2026/04/bad\u{0085}name.png"),
            format!("uploads/{user_id}/2026/04/."),
            format!("uploads/{user_id}/2026/04/.."),
            format!(" uploads/{user_id}/2026/04/abcd1234_photo.png"),
            format!("uploads/{user_id}/2026/04/abcd1234_photo.png "),
            format!("uploads/{user_id}/2026/04/ abcd1234_photo.png"),
        ];
        for path in rejected {
            assert!(
                validate_media_upload_same_user_storage_path(user_id, &path).is_err(),
                "validator must reject {path:?}"
            );
            assert!(
                validate_media_upload_delete_request(&MediaUploadDeleteRequest {
                    user_id,
                    asset_id,
                    storage_path: path.clone(),
                })
                .is_err(),
                "delete request must inherit strict rejection for {path:?}"
            );
        }
    }
}
