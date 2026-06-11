use std::path::Path;

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use uuid::Uuid;

use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteObservationContract, CleanupPartialArtifactWriteObservationRequest,
    materialize_cleanup_partial_artifact_write_observation,
};
use crate::media_asset::{
    MediaAssetCreateRequest, MediaAssetCreateResponseContract, MediaAssetDeleteRequest,
    MediaAssetDeleteResponseContract, MediaAssetError, create_media_asset, delete_media_asset,
    validate_media_asset_create_request, validate_media_asset_delete_request,
};
use crate::media_storage_path::{
    MediaFileDeleteRequest, MediaFileError, MediaFileVisibilityRequest,
    MediaFileVisibilityResponseContract, MediaFileWriteRequest, MediaStoragePathMaterializeRequest,
    delete_media_file, materialize_media_storage_path, media_filename_dangerous_extension,
    media_mime_type_allowed, media_relative_storage_path_is_safe, probe_media_file_visibility,
    sanitize_media_filename, write_media_file,
};
use crate::message_media::{
    MessageMediaError, MessageMediaLinkRequest, MessageMediaLinkResponseContract,
    link_message_media, validate_message_media_link_display_order,
    validate_message_media_link_request,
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
pub struct MediaUploadDeleteAbsenceEvidenceRequest {
    pub delete_request: MediaUploadDeleteRequest,
    pub delete_response: MediaUploadDeleteResponseContract,
    pub visibility: MediaFileVisibilityResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadDeleteAbsenceEvidenceContract {
    pub storage_path: String,
    pub asset_deleted: bool,
    pub file_deleted: bool,
    pub visibility_absent: bool,
    pub delete_response_matches_request: bool,
    pub same_artifact_checked: bool,
    pub rust_delete_absence_evidence_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const MEDIA_UPLOAD_DELETE_ABSENCE_EVIDENCE_STOP_LINE: &str = "Media upload delete absence evidence is Rust candidate-delete evidence only: it binds one delete response to the same Rust-visible storage artifact absence after asset/file delete handling, but it does not transfer public media route ownership, prove old-owner stop-writing, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact handoff, broaden /api, complete Phase 5, or claim Python retirement.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadPublicRouteCandidateValidationContract {
    pub user_id: Uuid,
    pub storage_path: String,
    pub mime_type: String,
    pub public_route_candidate_valid: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadPublicRoutePrepareRequest {
    pub user_id: Uuid,
    pub filename: String,
    pub mime_type: String,
    #[serde(default)]
    pub allowed_mime_prefixes: Vec<String>,
    pub file_size: i64,
    #[serde(default)]
    pub checksum: Option<String>,
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub content_bytes: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadPublicRoutePrepareResponseContract {
    pub upload_request: MediaUploadCreateRequest,
    pub public_route_candidate_valid: bool,
    pub storage_path_materialized: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const MEDIA_UPLOAD_PUBLIC_ROUTE_PREPARE_STOP_LINE: &str = "Public media upload prepare is Rust-only route-family prep: it materializes a same-user storage path, validates byte/MIME/checksum/dimension metadata, and returns the internal upload composite request shape, but it does not parse multipart bodies, write files, write MediaAsset rows, move nginx/gateway ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadWriteVisibilityEvidenceRequest {
    pub upload: MediaUploadCreateRequest,
    pub upload_response: MediaUploadCreateResponseContract,
    pub visibility: MediaFileVisibilityResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadWriteVisibilityEvidenceContract {
    pub storage_path: String,
    pub content_checksum: String,
    pub bytes_written: usize,
    pub visible_byte_size: u64,
    pub write_response_matches_upload: bool,
    pub visibility_matches_write: bool,
    pub rust_write_evidence_ready: bool,
    pub rust_discover_or_serve_evidence_ready: bool,
    pub same_artifact_checked: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE: &str = "Media upload write visibility evidence is Rust candidate-write evidence only: it binds one upload create response to the same Rust-visible storage file, byte count, and content checksum, but it does not parse multipart bodies, transfer public media route ownership, transfer generated-image runtime ownership, prove old-owner stop-writing, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, or retire Python.";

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
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE: &str = "Generated-image upload plus MessageMedia link is Rust candidate-write prep only: it writes the upload composite, links the just-created MediaAsset to the message, and rolls back that asset/file if the link fails; it does not transfer generated-image runtime ownership, public media route ownership, storage/artifact handoff, broad /api cutover, or Python retirement.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageUploadLinkVisibilityEvidenceRequest {
    pub upload_link: GeneratedImageUploadMessageMediaLinkRequest,
    pub upload_link_response: GeneratedImageUploadMessageMediaLinkResponseContract,
    pub visibility: MediaFileVisibilityResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageUploadLinkVisibilityEvidenceContract {
    pub storage_path: String,
    pub content_checksum: String,
    pub media_asset_id: Uuid,
    pub message_media_id: Uuid,
    pub message_id: Uuid,
    pub bytes_written: usize,
    pub visible_byte_size: u64,
    pub upload_response_matches_request: bool,
    pub link_targets_created_asset: bool,
    pub visibility_matches_write: bool,
    pub rust_generated_image_write_evidence_ready: bool,
    pub rust_message_media_link_evidence_ready: bool,
    pub rust_discover_or_serve_evidence_ready: bool,
    pub same_artifact_checked: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE: &str = "Generated-image upload link visibility evidence is Rust candidate-write evidence only: it binds one generated-image upload composite response and MessageMedia link response to the same Rust-visible storage file, content checksum, and just-created MediaAsset, but it does not transfer generated-image runtime ownership, public media route ownership, prove old-owner stop-writing, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UploadMediaGeneratedImageCleanupEvidenceRequest {
    pub media_upload_evidence: MediaUploadWriteVisibilityEvidenceContract,
    pub generated_image_evidence: GeneratedImageUploadLinkVisibilityEvidenceContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UploadMediaGeneratedImageCleanupEvidenceContract {
    pub partial_observation: CleanupPartialArtifactWriteObservationContract,
    pub media_upload_storage_path: String,
    pub media_upload_visible_byte_size: u64,
    pub generated_image_storage_path: String,
    pub generated_image_media_asset_id: Uuid,
    pub generated_image_message_media_id: Uuid,
    pub generated_image_message_id: Uuid,
    pub generated_image_visible_byte_size: u64,
    pub media_upload_write_ready: bool,
    pub media_upload_discover_or_serve_ready: bool,
    pub generated_image_write_ready: bool,
    pub generated_image_message_media_link_ready: bool,
    pub generated_image_discover_or_serve_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE: &str = "Upload/media/generated-image cleanup evidence is Rust evidence-matrix prep only: it binds Rust media-upload and generated-image write/discover visibility evidence into the upload_media_generated_image artifact class while intentionally leaving old-owner stop-writing, old-cleaner disablement, rollback discoverability, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageRollbackVisibilityPrepareRequest {
    pub upload: MediaUploadCreateRequest,
    pub created_asset_id: Uuid,
    pub message_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GeneratedImageRollbackVisibilityPrepareResponseContract {
    pub rollback_delete_request: MediaUploadDeleteRequest,
    pub generated_image_upload_valid: bool,
    pub link_preflight_valid: bool,
    pub rollback_targets_just_created_asset: bool,
    pub rollback_visibility_candidate_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE: &str = "Generated-image rollback visibility prepare is Rust candidate-write evidence prep only: it validates the generated-image upload plus MessageMedia link preflight and materializes the delete request for the just-created MediaAsset/file after a link failure; it does not prove post-handoff rollback visibility, generated-image runtime ownership, old-owner stop-writing, cleanup handoff, storage/artifact handoff, broad /api cutover, or Python retirement.";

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

fn validate_media_upload_same_user_storage_path(
    user_id: Uuid,
    storage_path: &str,
) -> Result<(), MediaUploadError> {
    if !media_relative_storage_path_is_safe(storage_path) {
        return Err(MediaUploadError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    }
    let parts: Vec<&str> = storage_path.split('/').collect();
    let expected_user_id = user_id.to_string();
    let valid_shape = parts.len() == 5
        && parts[0] == "uploads"
        && parts[1] == expected_user_id.as_str()
        && parts[2].len() == 4
        && parts[2].chars().all(|ch| ch.is_ascii_digit())
        && parts[3].len() == 2
        && parts[3].chars().all(|ch| ch.is_ascii_digit())
        && parts[3]
            .parse::<u8>()
            .is_ok_and(|month| (1..=12).contains(&month))
        && !parts[4].trim().is_empty();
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

fn detect_image_dimensions_from_bytes(content_bytes: &[u8]) -> Option<(i32, i32)> {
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

pub fn validate_media_upload_public_route_candidate(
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

pub fn materialize_media_upload_public_route_candidate_validation(
    request: &MediaUploadCreateRequest,
) -> Result<MediaUploadPublicRouteCandidateValidationContract, MediaUploadError> {
    validate_media_upload_public_route_candidate(
        request.user_id,
        &request.storage_path,
        &request.mime_type,
        &request.allowed_mime_prefixes,
        &request.content_bytes,
    )?;
    Ok(MediaUploadPublicRouteCandidateValidationContract {
        user_id: request.user_id,
        storage_path: request.storage_path.clone(),
        mime_type: request.mime_type.clone(),
        public_route_candidate_valid: true,
    })
}

pub fn materialize_media_upload_public_route_prepare(
    request: &MediaUploadPublicRoutePrepareRequest,
) -> Result<MediaUploadPublicRoutePrepareResponseContract, MediaUploadError> {
    if request.user_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "media upload user_id is required".to_string(),
        ));
    }
    let checksum = match request.checksum.as_deref() {
        Some(checksum) => validate_media_upload_checksum(checksum, &request.content_bytes)?,
        None => compute_media_upload_sha256_hex(&request.content_bytes),
    };
    let mime_type =
        resolve_media_upload_public_route_mime_type(&request.mime_type, &request.content_bytes)?;
    let effective_allowed_mime_prefixes =
        resolve_allowed_mime_prefixes(&request.allowed_mime_prefixes);
    let storage_path = materialize_media_storage_path(&MediaStoragePathMaterializeRequest {
        user_id: request.user_id,
        filename: request.filename.clone(),
        detected_mime_type: Some(mime_type.clone()),
        allowed_mime_prefixes: effective_allowed_mime_prefixes,
    })
    .map_err(|err| MediaUploadError::InvalidInput(err.message()))?
    .storage_path;

    let (width, height) = match (request.width, request.height) {
        (None, None) => detect_image_dimensions_from_bytes(&request.content_bytes)
            .map(|(width, height)| (Some(width), Some(height)))
            .unwrap_or((None, None)),
        _ => (request.width, request.height),
    };

    let upload_request = MediaUploadCreateRequest {
        user_id: request.user_id,
        filename: request.filename.clone(),
        storage_path,
        mime_type,
        allowed_mime_prefixes: request.allowed_mime_prefixes.clone(),
        file_size: request.file_size,
        checksum,
        width,
        height,
        content_bytes: request.content_bytes.clone(),
    };

    validate_media_upload_create_request(&upload_request)?;
    Ok(MediaUploadPublicRoutePrepareResponseContract {
        upload_request,
        public_route_candidate_valid: true,
        storage_path_materialized: true,
        owner_boundary: "rust prep below Python-owned public upload route".to_string(),
        stop_line: MEDIA_UPLOAD_PUBLIC_ROUTE_PREPARE_STOP_LINE.to_string(),
    })
}

pub fn materialize_media_upload_write_visibility_evidence(
    request: &MediaUploadWriteVisibilityEvidenceRequest,
) -> Result<MediaUploadWriteVisibilityEvidenceContract, MediaUploadError> {
    let asset_request = validate_media_upload_create_request(&request.upload)?;
    let response_asset = &request.upload_response.asset;
    if response_asset.user_id != asset_request.user_id
        || response_asset.filename != asset_request.filename
        || response_asset.storage_path != asset_request.storage_path
        || response_asset.mime_type != asset_request.mime_type
        || response_asset.file_size != asset_request.file_size
        || response_asset.checksum != asset_request.checksum
        || response_asset.width != asset_request.width
        || response_asset.height != asset_request.height
    {
        return Err(MediaUploadError::InvalidInput(
            "media upload write visibility evidence must describe the same upload asset"
                .to_string(),
        ));
    }
    if request.upload_response.bytes_written != request.upload.content_bytes.len() {
        return Err(MediaUploadError::InvalidInput(
            "bytes_written must match content_bytes length".to_string(),
        ));
    }
    if !request.upload_response.rollback_on_db_failure {
        return Err(MediaUploadError::InvalidInput(
            "rollback_on_db_failure evidence is required".to_string(),
        ));
    }
    if request.visibility.storage_path != request.upload.storage_path {
        return Err(MediaUploadError::InvalidInput(
            "media upload visibility evidence must describe the same storage_path".to_string(),
        ));
    }
    let visible_byte_size = request.visibility.byte_size.ok_or_else(|| {
        MediaUploadError::InvalidInput("visible media byte_size is required".to_string())
    })?;
    if !request.visibility.exists
        || !request.visibility.is_file
        || visible_byte_size != request.upload_response.bytes_written as u64
    {
        return Err(MediaUploadError::InvalidInput(
            "media upload visibility evidence must show the same written file".to_string(),
        ));
    }

    Ok(MediaUploadWriteVisibilityEvidenceContract {
        storage_path: request.upload.storage_path.clone(),
        content_checksum: asset_request.checksum,
        bytes_written: request.upload_response.bytes_written,
        visible_byte_size,
        write_response_matches_upload: true,
        visibility_matches_write: true,
        rust_write_evidence_ready: true,
        rust_discover_or_serve_evidence_ready: true,
        same_artifact_checked: true,
        owner_boundary:
            "rust candidate-write media upload evidence below Python-owned public media route"
                .to_string(),
        stop_line: MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE.to_string(),
    })
}

pub fn materialize_media_upload_delete_absence_evidence(
    request: &MediaUploadDeleteAbsenceEvidenceRequest,
) -> Result<MediaUploadDeleteAbsenceEvidenceContract, MediaUploadError> {
    let asset_request = validate_media_upload_delete_request(&request.delete_request)?;
    let response_asset = &request.delete_response.asset;
    if response_asset.asset_id != asset_request.asset_id
        || response_asset.storage_path != asset_request.storage_path
    {
        return Err(MediaUploadError::InvalidInput(
            "media upload delete absence evidence must describe the same delete asset".to_string(),
        ));
    }
    if !response_asset.asset_deleted {
        return Err(MediaUploadError::InvalidInput(
            "media upload delete absence evidence requires deleted asset response".to_string(),
        ));
    }
    if request.visibility.storage_path != request.delete_request.storage_path {
        return Err(MediaUploadError::InvalidInput(
            "media upload delete absence evidence must describe the same storage_path".to_string(),
        ));
    }
    if request.visibility.exists
        || request.visibility.is_file
        || request.visibility.byte_size.is_some()
    {
        return Err(MediaUploadError::InvalidInput(
            "media upload delete absence evidence must show storage file absence".to_string(),
        ));
    }

    Ok(MediaUploadDeleteAbsenceEvidenceContract {
        storage_path: request.delete_request.storage_path.clone(),
        asset_deleted: true,
        file_deleted: request.delete_response.file_deleted,
        visibility_absent: true,
        delete_response_matches_request: true,
        same_artifact_checked: true,
        rust_delete_absence_evidence_ready: true,
        owner_boundary:
            "rust candidate-delete media upload evidence below Python-owned public media route"
                .to_string(),
        stop_line: MEDIA_UPLOAD_DELETE_ABSENCE_EVIDENCE_STOP_LINE.to_string(),
    })
}

pub fn materialize_generated_image_upload_link_visibility_evidence(
    request: &GeneratedImageUploadLinkVisibilityEvidenceRequest,
) -> Result<GeneratedImageUploadLinkVisibilityEvidenceContract, MediaUploadError> {
    validate_generated_image_upload_message_media_link_request(&request.upload_link)?;
    if !request.upload_link_response.rollback_on_link_failure {
        return Err(MediaUploadError::InvalidInput(
            "generated-image link visibility evidence requires rollback_on_link_failure"
                .to_string(),
        ));
    }
    if request.upload_link_response.stop_line != GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE
    {
        return Err(MediaUploadError::InvalidInput(
            "generated-image link visibility evidence stop_line mismatch".to_string(),
        ));
    }

    let upload_visibility = materialize_media_upload_write_visibility_evidence(
        &MediaUploadWriteVisibilityEvidenceRequest {
            upload: request.upload_link.upload.clone(),
            upload_response: request.upload_link_response.upload.clone(),
            visibility: request.visibility.clone(),
        },
    )?;

    let uploaded_asset = &request.upload_link_response.upload.asset;
    if uploaded_asset.id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "generated-image upload link evidence requires created asset id".to_string(),
        ));
    }
    let link = &request.upload_link_response.link;
    if link.id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "generated-image upload link evidence requires created message media id".to_string(),
        ));
    }
    if link.message_id != request.upload_link.message_id
        || link.media_asset_id != uploaded_asset.id
        || link.display_order != request.upload_link.display_order
    {
        return Err(MediaUploadError::InvalidInput(
            "generated-image link visibility evidence must target the just-created upload asset"
                .to_string(),
        ));
    }

    Ok(GeneratedImageUploadLinkVisibilityEvidenceContract {
        storage_path: upload_visibility.storage_path,
        content_checksum: upload_visibility.content_checksum,
        media_asset_id: uploaded_asset.id,
        message_media_id: link.id,
        message_id: link.message_id,
        bytes_written: upload_visibility.bytes_written,
        visible_byte_size: upload_visibility.visible_byte_size,
        upload_response_matches_request: true,
        link_targets_created_asset: true,
        visibility_matches_write: upload_visibility.visibility_matches_write,
        rust_generated_image_write_evidence_ready: true,
        rust_message_media_link_evidence_ready: true,
        rust_discover_or_serve_evidence_ready: upload_visibility
            .rust_discover_or_serve_evidence_ready,
        same_artifact_checked: upload_visibility.same_artifact_checked,
        owner_boundary:
            "rust candidate-write generated-image upload/link evidence below Python-owned runtime"
                .to_string(),
        stop_line: GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE.to_string(),
    })
}

pub fn materialize_upload_media_generated_image_cleanup_evidence(
    request: &UploadMediaGeneratedImageCleanupEvidenceRequest,
) -> Result<UploadMediaGeneratedImageCleanupEvidenceContract, MediaUploadError> {
    if !request.media_upload_evidence.rust_write_evidence_ready
        || !request
            .media_upload_evidence
            .rust_discover_or_serve_evidence_ready
        || !request.media_upload_evidence.same_artifact_checked
    {
        return Err(MediaUploadError::InvalidInput(
            "media upload cleanup evidence requires Rust write and discover evidence".to_string(),
        ));
    }
    if request.media_upload_evidence.stop_line != MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE {
        return Err(MediaUploadError::InvalidInput(
            "media upload cleanup evidence stop_line mismatch".to_string(),
        ));
    }
    if !request
        .generated_image_evidence
        .rust_generated_image_write_evidence_ready
        || !request
            .generated_image_evidence
            .rust_message_media_link_evidence_ready
        || !request
            .generated_image_evidence
            .rust_discover_or_serve_evidence_ready
        || !request.generated_image_evidence.same_artifact_checked
    {
        return Err(MediaUploadError::InvalidInput(
            "generated-image cleanup evidence requires Rust write, link, and discover evidence"
                .to_string(),
        ));
    }
    if request.generated_image_evidence.stop_line
        != GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE
    {
        return Err(MediaUploadError::InvalidInput(
            "generated-image cleanup evidence stop_line mismatch".to_string(),
        ));
    }
    if request.media_upload_evidence.storage_path == request.generated_image_evidence.storage_path {
        return Err(MediaUploadError::InvalidInput(
            "upload/media/generated-image cleanup evidence requires distinct media upload and generated-image storage paths"
                .to_string(),
        ));
    }

    let partial_observation = materialize_cleanup_partial_artifact_write_observation(
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: "upload_media_generated_image".to_string(),
            rust_write_evidence_ref: format!(
                "media_upload:{}:{};generated_image:{}:{}:{}",
                request.media_upload_evidence.storage_path,
                request.media_upload_evidence.content_checksum,
                request.generated_image_evidence.storage_path,
                request.generated_image_evidence.content_checksum,
                request.generated_image_evidence.media_asset_id
            ),
            rust_discover_or_serve_evidence_ref: format!(
                "media_upload_visible_bytes:{};generated_image_visible_bytes:{}",
                request.media_upload_evidence.visible_byte_size,
                request.generated_image_evidence.visible_byte_size
            ),
        },
    )
    .map_err(|message| MediaUploadError::InvalidInput(message.to_string()))?;

    Ok(UploadMediaGeneratedImageCleanupEvidenceContract {
        partial_observation,
        media_upload_storage_path: request.media_upload_evidence.storage_path.clone(),
        media_upload_visible_byte_size: request.media_upload_evidence.visible_byte_size,
        generated_image_storage_path: request.generated_image_evidence.storage_path.clone(),
        generated_image_media_asset_id: request.generated_image_evidence.media_asset_id,
        generated_image_message_media_id: request.generated_image_evidence.message_media_id,
        generated_image_message_id: request.generated_image_evidence.message_id,
        generated_image_visible_byte_size: request.generated_image_evidence.visible_byte_size,
        media_upload_write_ready: true,
        media_upload_discover_or_serve_ready: true,
        generated_image_write_ready: true,
        generated_image_message_media_link_ready: true,
        generated_image_discover_or_serve_ready: true,
        cleanup_handoff_ready: false,
        owner_boundary:
            "Rust upload/media/generated-image evidence below Python storage cleanup authority"
                .to_string(),
        stop_line: UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
    })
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
    validate_media_upload_public_route_candidate(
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

pub fn materialize_generated_image_rollback_visibility_prepare(
    request: &GeneratedImageRollbackVisibilityPrepareRequest,
) -> Result<GeneratedImageRollbackVisibilityPrepareResponseContract, MediaUploadError> {
    if request.created_asset_id.is_nil() {
        return Err(MediaUploadError::InvalidInput(
            "created_asset_id is required".to_string(),
        ));
    }
    validate_generated_image_upload_identity(&request.upload, request.message_id)?;
    validate_generated_image_upload_filename_and_mime(&request.upload)?;
    validate_media_upload_create_request(&request.upload)?;
    validate_message_media_link_request(&MessageMediaLinkRequest {
        user_id: request.upload.user_id,
        message_id: request.message_id,
        media_asset_id: request.created_asset_id,
        display_order: request.display_order,
    })
    .map_err(MediaUploadError::MessageMedia)?;

    let rollback_delete_request = MediaUploadDeleteRequest {
        user_id: request.upload.user_id,
        asset_id: request.created_asset_id,
        storage_path: request.upload.storage_path.clone(),
    };
    validate_media_upload_delete_request(&rollback_delete_request)?;

    Ok(GeneratedImageRollbackVisibilityPrepareResponseContract {
        rollback_delete_request,
        generated_image_upload_valid: true,
        link_preflight_valid: true,
        rollback_targets_just_created_asset: true,
        rollback_visibility_candidate_ready: true,
        owner_boundary:
            "rust candidate-write rollback prep below Python-owned generated-image runtime"
                .to_string(),
        stop_line: GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE.to_string(),
    })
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
    materialize_media_upload_delete_absence_evidence(&MediaUploadDeleteAbsenceEvidenceRequest {
        delete_request: rollback_request.clone(),
        delete_response: rollback.clone(),
        visibility,
    })
    .map(|_| ())
    .map_err(|_| {
        MediaUploadError::InvalidInput(
            "generated-image link rollback must delete the just-created media asset and file"
                .to_string(),
        )
    })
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
            owner_boundary: "rust candidate-write below Python-owned generated-image runtime"
                .to_string(),
            stop_line: GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE.to_string(),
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
    use std::fs;
    use std::path::Path;
    use std::time::Duration;

    use super::{
        GeneratedImageRollbackVisibilityPrepareRequest,
        GeneratedImageUploadLinkVisibilityEvidenceRequest,
        GeneratedImageUploadMessageMediaLinkRequest, MediaUploadCreateRequest,
        MediaUploadDeleteAbsenceEvidenceRequest, MediaUploadDeleteRequest,
        MediaUploadWriteVisibilityEvidenceRequest, UploadMediaGeneratedImageCleanupEvidenceRequest,
        compute_media_upload_sha256_hex, create_media_upload, delete_media_upload,
        ensure_generated_image_link_failure_rollback_completed,
        materialize_generated_image_rollback_visibility_prepare,
        materialize_generated_image_upload_link_visibility_evidence,
        materialize_media_upload_delete_absence_evidence,
        materialize_media_upload_delete_after_asset_response,
        materialize_media_upload_public_route_candidate_validation,
        materialize_media_upload_public_route_prepare,
        materialize_media_upload_write_visibility_evidence,
        materialize_upload_media_generated_image_cleanup_evidence,
        resolve_media_upload_public_route_mime_type,
        rollback_media_upload_file_after_asset_failure,
        validate_generated_image_upload_message_media_link_request,
        validate_media_upload_create_request,
        validate_media_upload_delete_file_visibility_preflight,
        validate_media_upload_delete_request, validate_media_upload_public_route_candidate,
        verify_media_upload_write_visibility_or_rollback,
    };
    use crate::media_asset::{
        MediaAssetCreateResponseContract, MediaAssetDeleteResponseContract, MediaAssetError,
    };
    use crate::media_storage_path::{
        MediaFileVisibilityResponseContract, MediaFileWriteRequest, write_media_file,
    };
    use crate::message_media::MessageMediaLinkResponseContract;
    use chrono::{TimeZone, Utc};
    use uuid::Uuid;

    fn valid_request() -> MediaUploadCreateRequest {
        let content_bytes = png_bytes_with_dimensions(1, 2);
        MediaUploadCreateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            filename: "photo.png".to_string(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png"
                .to_string(),
            mime_type: "image/png".to_string(),
            allowed_mime_prefixes: vec![
                "image/".to_string(),
                "video/".to_string(),
                "audio/".to_string(),
            ],
            file_size: content_bytes.len() as i64,
            checksum: compute_media_upload_sha256_hex(&content_bytes),
            width: Some(1),
            height: Some(2),
            content_bytes,
        }
    }

    fn refresh_checksum(request: &mut MediaUploadCreateRequest) {
        request.checksum = compute_media_upload_sha256_hex(&request.content_bytes);
    }

    fn png_bytes_with_dimensions(width: u32, height: u32) -> Vec<u8> {
        let mut content_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR".to_vec();
        content_bytes.extend_from_slice(&width.to_be_bytes());
        content_bytes.extend_from_slice(&height.to_be_bytes());
        content_bytes.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
        content_bytes
    }

    fn gif_bytes_with_dimensions(width: u16, height: u16) -> Vec<u8> {
        let mut content_bytes = b"GIF89a".to_vec();
        content_bytes.extend_from_slice(&width.to_le_bytes());
        content_bytes.extend_from_slice(&height.to_le_bytes());
        content_bytes.extend_from_slice(&[0, 0, 0]);
        content_bytes
    }

    fn jpeg_bytes_with_dimensions(width: u16, height: u16) -> Vec<u8> {
        let mut content_bytes = vec![
            0xff, 0xd8, 0xff, 0xe0, 0x00, 0x04, b'J', b'F', 0xff, 0xc0, 0x00, 0x0b, 0x08,
        ];
        content_bytes.extend_from_slice(&height.to_be_bytes());
        content_bytes.extend_from_slice(&width.to_be_bytes());
        content_bytes.extend_from_slice(&[0x01, 0x01, 0x11, 0x00]);
        content_bytes
    }

    fn riff_webp_chunk(chunk_type: &[u8; 4], payload: &[u8]) -> Vec<u8> {
        let chunk_size = u32::try_from(payload.len()).expect("test payload fits u32");
        let riff_size = 4_u32 + 4 + 4 + chunk_size;
        let mut content_bytes = b"RIFF".to_vec();
        content_bytes.extend_from_slice(&riff_size.to_le_bytes());
        content_bytes.extend_from_slice(b"WEBP");
        content_bytes.extend_from_slice(chunk_type);
        content_bytes.extend_from_slice(&chunk_size.to_le_bytes());
        content_bytes.extend_from_slice(payload);
        content_bytes
    }

    fn minimal_wav_fmt_chunk_bytes() -> Vec<u8> {
        let mut content_bytes = b"RIFF\x1c\x00\x00\x00WAVEfmt \x10\x00\x00\x00".to_vec();
        content_bytes.extend_from_slice(&1_u16.to_le_bytes());
        content_bytes.extend_from_slice(&1_u16.to_le_bytes());
        content_bytes.extend_from_slice(&8_000_u32.to_le_bytes());
        content_bytes.extend_from_slice(&16_000_u32.to_le_bytes());
        content_bytes.extend_from_slice(&2_u16.to_le_bytes());
        content_bytes.extend_from_slice(&16_u16.to_le_bytes());
        content_bytes
    }

    fn minimal_adts_aac_frame_bytes() -> Vec<u8> {
        b"\xff\xf1\x50\x80\x00\xff\xfc".to_vec()
    }

    fn minimal_mpeg_audio_frame_bytes() -> Vec<u8> {
        let mut content_bytes = b"\xff\xfb\x90\x64".to_vec();
        content_bytes.resize(417, 0);
        content_bytes
    }

    fn minimal_webm_ebml_bytes() -> Vec<u8> {
        b"\x1A\x45\xDF\xA3\x8b\x42\x86\x81\x01\x42\x82\x84webm".to_vec()
    }

    fn minimal_ftyp_box(brand: &[u8]) -> Vec<u8> {
        assert_eq!(brand.len(), 4);
        let mut content_bytes = 16_u32.to_be_bytes().to_vec();
        content_bytes.extend_from_slice(b"ftyp");
        content_bytes.extend_from_slice(brand);
        content_bytes.extend_from_slice(&0_u32.to_be_bytes());
        content_bytes
    }

    fn webp_vp8x_bytes_with_dimensions(width: u32, height: u32) -> Vec<u8> {
        let mut payload = vec![0; 10];
        let stored_width = width.checked_sub(1).expect("width must be positive");
        let stored_height = height.checked_sub(1).expect("height must be positive");
        payload[4] = (stored_width & 0xff) as u8;
        payload[5] = ((stored_width >> 8) & 0xff) as u8;
        payload[6] = ((stored_width >> 16) & 0xff) as u8;
        payload[7] = (stored_height & 0xff) as u8;
        payload[8] = ((stored_height >> 8) & 0xff) as u8;
        payload[9] = ((stored_height >> 16) & 0xff) as u8;
        riff_webp_chunk(b"VP8X", &payload)
    }

    fn webp_vp8_bytes_with_dimensions(width: u16, height: u16) -> Vec<u8> {
        let mut payload = vec![0; 10];
        payload[3..6].copy_from_slice(b"\x9d\x01\x2a");
        payload[6..8].copy_from_slice(&width.to_le_bytes());
        payload[8..10].copy_from_slice(&height.to_le_bytes());
        riff_webp_chunk(b"VP8 ", &payload)
    }

    fn webp_vp8l_bytes_with_dimensions(width: u32, height: u32) -> Vec<u8> {
        let stored_width = width.checked_sub(1).expect("width must be positive");
        let stored_height = height.checked_sub(1).expect("height must be positive");
        let mut payload = vec![0; 5];
        payload[0] = 0x2f;
        payload[1] = (stored_width & 0xff) as u8;
        payload[2] = ((stored_width >> 8) as u8 & 0x3f) | (((stored_height & 0x03) as u8) << 6);
        payload[3] = ((stored_height >> 2) & 0xff) as u8;
        payload[4] = ((stored_height >> 10) & 0xff) as u8;
        riff_webp_chunk(b"VP8L", &payload)
    }

    fn minimal_ogg_page_bytes() -> Vec<u8> {
        let mut content_bytes = b"OggS".to_vec();
        content_bytes.push(0);
        content_bytes.push(2);
        content_bytes.extend_from_slice(&[0; 20]);
        content_bytes.push(1);
        content_bytes.push(3);
        content_bytes.extend_from_slice(b"OpS");
        content_bytes
    }

    fn minimal_flac_streaminfo_bytes() -> Vec<u8> {
        let mut content_bytes = b"fLaC\x80\x00\x00\x22".to_vec();
        content_bytes.extend_from_slice(&[0; 34]);
        content_bytes
    }

    fn valid_delete_request() -> MediaUploadDeleteRequest {
        MediaUploadDeleteRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
        }
    }

    fn valid_delete_response(
        request: &MediaUploadDeleteRequest,
        file_deleted: bool,
    ) -> super::MediaUploadDeleteResponseContract {
        super::MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
            file_deleted,
        }
    }

    fn absent_visibility_response(
        request: &MediaUploadDeleteRequest,
    ) -> MediaFileVisibilityResponseContract {
        MediaFileVisibilityResponseContract {
            storage_path: request.storage_path.clone(),
            exists: false,
            is_file: false,
            byte_size: None,
        }
    }

    fn valid_generated_image_link_request() -> GeneratedImageUploadMessageMediaLinkRequest {
        let mut upload = valid_request();
        upload.filename = "generated_abcdef12.png".to_string();
        upload.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png"
                .to_string();
        upload.mime_type = "image/png".to_string();
        refresh_checksum(&mut upload);
        GeneratedImageUploadMessageMediaLinkRequest {
            upload,
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000789").unwrap(),
            display_order: 0,
        }
    }

    fn valid_upload_response(
        request: &MediaUploadCreateRequest,
        bytes_written: usize,
    ) -> super::MediaUploadCreateResponseContract {
        super::MediaUploadCreateResponseContract {
            asset: MediaAssetCreateResponseContract {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000000777").unwrap(),
                user_id: request.user_id,
                filename: request.filename.clone(),
                storage_path: request.storage_path.clone(),
                mime_type: request.mime_type.clone(),
                file_size: request.file_size,
                checksum: request.checksum.clone(),
                width: request.width,
                height: request.height,
                created_at: Utc
                    .with_ymd_and_hms(2026, 1, 1, 0, 0, 0)
                    .single()
                    .expect("valid test timestamp"),
            },
            bytes_written,
            rollback_on_db_failure: true,
        }
    }

    fn valid_visibility_response(
        request: &MediaUploadCreateRequest,
        byte_size: u64,
    ) -> MediaFileVisibilityResponseContract {
        MediaFileVisibilityResponseContract {
            storage_path: request.storage_path.clone(),
            exists: true,
            is_file: true,
            byte_size: Some(byte_size),
        }
    }

    fn storage_path_under(storage_root: &Path, storage_path: &str) -> std::path::PathBuf {
        storage_root.join(storage_path)
    }

    fn remove_temp_storage_root(storage_root: &Path) {
        if storage_root.exists() {
            fs::remove_dir_all(storage_root).expect("temp storage root should be removed");
        }
    }

    fn valid_generated_image_upload_link_response(
        request: &GeneratedImageUploadMessageMediaLinkRequest,
        bytes_written: usize,
    ) -> super::GeneratedImageUploadMessageMediaLinkResponseContract {
        let upload = valid_upload_response(&request.upload, bytes_written);
        let media_asset_id = upload.asset.id;
        super::GeneratedImageUploadMessageMediaLinkResponseContract {
            upload,
            link: MessageMediaLinkResponseContract {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000000888").unwrap(),
                message_id: request.message_id,
                media_asset_id,
                display_order: request.display_order,
                created_at: Utc
                    .with_ymd_and_hms(2026, 1, 1, 0, 0, 1)
                    .single()
                    .expect("valid test timestamp"),
            },
            rollback_on_link_failure: true,
            owner_boundary: "rust candidate-write below Python-owned generated-image runtime"
                .to_string(),
            stop_line: super::GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE.to_string(),
        }
    }

    #[test]
    fn validates_generated_image_upload_message_media_link_request() {
        validate_generated_image_upload_message_media_link_request(
            &valid_generated_image_link_request(),
        )
        .expect("generated-image upload link prep should validate");
    }

    #[test]
    fn rejects_generated_image_upload_link_filename_path_component() {
        let mut request = valid_generated_image_link_request();
        request.upload.filename = "nested/generated_abcdef12.png".to_string();

        let error = validate_generated_image_upload_message_media_link_request(&request)
            .expect_err("generated-image filename with path component should fail");

        assert_eq!(
            error.message(),
            "generated image filename must not contain path components"
        );
    }

    #[test]
    fn rejects_generated_image_upload_link_extension_mime_drift() {
        let mut request = valid_generated_image_link_request();
        request.upload.filename = "generated_abcdef12.jpg".to_string();
        request.upload.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.jpg"
                .to_string();

        let error = validate_generated_image_upload_message_media_link_request(&request)
            .expect_err("generated-image extension and MIME drift should fail");

        assert_eq!(
            error.message(),
            "generated image filename extension must match mime_type"
        );
    }

    #[test]
    fn rejects_generated_image_upload_link_negative_display_order() {
        let mut request = valid_generated_image_link_request();
        request.display_order = -1;

        let error = validate_generated_image_upload_message_media_link_request(&request)
            .expect_err("negative display order should fail before upload");

        assert_eq!(error.message(), "display_order must be non-negative");
    }

    #[test]
    fn rejects_generated_image_upload_link_nil_user_before_storage_or_db_write() {
        let mut request = valid_generated_image_link_request();
        request.upload.user_id = Uuid::nil();

        let error = validate_generated_image_upload_message_media_link_request(&request)
            .expect_err("nil generated-image user should fail before storage or db write");

        assert_eq!(
            error.message(),
            "generated image upload user_id is required"
        );
    }

    #[test]
    fn rejects_generated_image_upload_link_nil_message_before_storage_or_db_write() {
        let mut request = valid_generated_image_link_request();
        request.message_id = Uuid::nil();

        let error = validate_generated_image_upload_message_media_link_request(&request)
            .expect_err("nil generated-image message should fail before storage or db write");

        assert_eq!(error.message(), "generated image message_id is required");
    }

    #[test]
    fn materializes_generated_image_rollback_visibility_prepare_delete_shape() {
        let link_request = valid_generated_image_link_request();
        let created_asset_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let response = materialize_generated_image_rollback_visibility_prepare(
            &GeneratedImageRollbackVisibilityPrepareRequest {
                upload: link_request.upload.clone(),
                created_asset_id,
                message_id: link_request.message_id,
                display_order: link_request.display_order,
            },
        )
        .expect("rollback visibility prep should validate generated-image rollback shape");

        assert!(response.generated_image_upload_valid);
        assert!(response.link_preflight_valid);
        assert!(response.rollback_targets_just_created_asset);
        assert!(response.rollback_visibility_candidate_ready);
        assert_eq!(
            response.rollback_delete_request.user_id,
            link_request.upload.user_id
        );
        assert_eq!(response.rollback_delete_request.asset_id, created_asset_id);
        assert_eq!(
            response.rollback_delete_request.storage_path,
            link_request.upload.storage_path
        );
        assert!(
            response
                .owner_boundary
                .contains("candidate-write rollback prep")
        );
        assert!(
            response
                .stop_line
                .contains("does not prove post-handoff rollback visibility")
        );
        assert!(response.stop_line.contains("Python retirement"));
    }

    #[tokio::test]
    async fn create_media_upload_rolls_back_verified_file_when_asset_insert_errors() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-create-db-rollback-{}",
            Uuid::new_v4()
        ));
        let request = valid_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        let pool = sqlx::postgres::PgPoolOptions::new()
            .acquire_timeout(Duration::from_millis(100))
            .connect_lazy("postgresql://blackbox:blackbox@127.0.0.1:1/blackbox")
            .expect("lazy postgres pool should be constructible");

        let error = create_media_upload(&pool, &storage_root, &request)
            .await
            .expect_err("database insert should fail after Rust file write visibility check");

        assert!(error.message().contains("Media asset operation failed"));
        assert!(
            !full_path.exists(),
            "a failed MediaAsset insert must roll back the verified Rust media file"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn reports_incomplete_asset_failure_rollback_when_target_remains_visible() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-asset-rollback-incomplete-{}",
            Uuid::new_v4()
        ));
        let request = valid_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(&full_path).expect("directory at media path should be created");

        let error = rollback_media_upload_file_after_asset_failure(
            &storage_root,
            &request.storage_path,
            MediaAssetError::Database(sqlx::Error::PoolClosed),
        );

        assert!(
            error
                .message()
                .contains("rollback failed after media file write")
        );
        assert!(
            error
                .message()
                .contains("media file still exists after rollback")
        );
        assert!(
            full_path.is_dir(),
            "incomplete asset-insert rollback must leave the visible non-file target for explicit cleanup instead of treating rollback as success"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn verifies_media_upload_write_visibility_for_same_written_file() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-visibility-ok-{}",
            Uuid::new_v4()
        ));
        let request = valid_request();
        let file_response = write_media_file(
            &storage_root,
            &MediaFileWriteRequest {
                storage_path: request.storage_path.clone(),
                content_bytes: request.content_bytes.clone(),
            },
        )
        .expect("test media file should be written");

        let visibility = verify_media_upload_write_visibility_or_rollback(
            &storage_root,
            &request,
            file_response.bytes_written,
        )
        .expect("same Rust-written file should verify before asset insert");

        assert!(visibility.exists);
        assert!(visibility.is_file);
        assert_eq!(
            visibility.byte_size,
            Some(file_response.bytes_written as u64)
        );
        assert!(storage_path_under(&storage_root, &request.storage_path).exists());
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn rolls_back_media_upload_file_when_visibility_byte_count_mismatches() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-visibility-rollback-{}",
            Uuid::new_v4()
        ));
        let request = valid_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        let mut drifted_content = request.content_bytes.clone();
        drifted_content.push(0);
        fs::write(&full_path, drifted_content)
            .expect("drifted visible media file should be created");

        let error = verify_media_upload_write_visibility_or_rollback(
            &storage_root,
            &request,
            request.content_bytes.len(),
        )
        .expect_err("byte-count drift should fail visibility proof before asset insert");

        assert_eq!(
            error.message(),
            "media upload visibility evidence must show the same written file"
        );
        assert!(
            !full_path.exists(),
            "visibility failure must roll back the just-written media file before any MediaAsset insert"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn reports_incomplete_visibility_rollback_when_target_remains_visible() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-visibility-rollback-incomplete-{}",
            Uuid::new_v4()
        ));
        let request = valid_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(&full_path).expect("directory at media path should be created");

        let error = verify_media_upload_write_visibility_or_rollback(
            &storage_root,
            &request,
            request.content_bytes.len(),
        )
        .expect_err("non-file target should fail visibility proof and incomplete rollback");

        assert!(
            error
                .message()
                .contains("rollback failed after media file visibility check")
        );
        assert!(
            error
                .message()
                .contains("media file still exists after rollback")
        );
        assert!(
            full_path.is_dir(),
            "incomplete rollback must leave the visible non-file target for explicit cleanup instead of treating rollback as success"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn materializes_media_upload_write_visibility_evidence_for_same_written_file() {
        let request = valid_request();
        let bytes_written = request.content_bytes.len();
        let response = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: request.clone(),
                upload_response: valid_upload_response(&request, bytes_written),
                visibility: valid_visibility_response(&request, bytes_written as u64),
            },
        )
        .expect("same Rust-written file should produce visibility evidence");

        assert_eq!(response.storage_path, request.storage_path);
        assert_eq!(response.content_checksum, request.checksum);
        assert_eq!(response.bytes_written, bytes_written);
        assert_eq!(response.visible_byte_size, bytes_written as u64);
        assert!(response.write_response_matches_upload);
        assert!(response.visibility_matches_write);
        assert!(response.rust_write_evidence_ready);
        assert!(response.rust_discover_or_serve_evidence_ready);
        assert!(response.same_artifact_checked);
        assert!(response.owner_boundary.contains("candidate-write"));
        assert!(response.stop_line.contains("prove old-owner stop-writing"));
        assert!(response.stop_line.contains("storage/artifact ownership"));
    }

    #[test]
    fn materializes_generated_image_upload_link_visibility_evidence_for_same_written_file_and_link()
    {
        let request = valid_generated_image_link_request();
        let bytes_written = request.upload.content_bytes.len();
        let response = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: request.clone(),
                upload_link_response: valid_generated_image_upload_link_response(
                    &request,
                    bytes_written,
                ),
                visibility: valid_visibility_response(&request.upload, bytes_written as u64),
            },
        )
        .expect("same generated-image file and link should produce visibility evidence");

        assert_eq!(response.storage_path, request.upload.storage_path);
        assert_eq!(response.content_checksum, request.upload.checksum);
        assert_eq!(
            response.media_asset_id.to_string(),
            "00000000-0000-0000-0000-000000000777"
        );
        assert_eq!(
            response.message_media_id.to_string(),
            "00000000-0000-0000-0000-000000000888"
        );
        assert_eq!(response.message_id, request.message_id);
        assert_eq!(response.bytes_written, bytes_written);
        assert_eq!(response.visible_byte_size, bytes_written as u64);
        assert!(response.upload_response_matches_request);
        assert!(response.link_targets_created_asset);
        assert!(response.visibility_matches_write);
        assert!(response.rust_generated_image_write_evidence_ready);
        assert!(response.rust_message_media_link_evidence_ready);
        assert!(response.rust_discover_or_serve_evidence_ready);
        assert!(response.same_artifact_checked);
        assert!(response.owner_boundary.contains("candidate-write"));
        assert!(
            response
                .stop_line
                .contains("generated-image runtime ownership")
        );
        assert!(response.stop_line.contains("old-owner stop-writing"));
        assert!(response.stop_line.contains("storage/artifact ownership"));
    }

    #[test]
    fn materializes_upload_media_generated_image_cleanup_evidence_as_partial_matrix_entry() {
        let media_request = valid_request();
        let media_bytes_written = media_request.content_bytes.len();
        let media_upload_evidence = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: media_request.clone(),
                upload_response: valid_upload_response(&media_request, media_bytes_written),
                visibility: valid_visibility_response(&media_request, media_bytes_written as u64),
            },
        )
        .expect("media upload visibility evidence should materialize");

        let generated_request = valid_generated_image_link_request();
        let generated_bytes_written = generated_request.upload.content_bytes.len();
        let generated_image_evidence = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: generated_request.clone(),
                upload_link_response: valid_generated_image_upload_link_response(
                    &generated_request,
                    generated_bytes_written,
                ),
                visibility: valid_visibility_response(
                    &generated_request.upload,
                    generated_bytes_written as u64,
                ),
            },
        )
        .expect("generated-image visibility evidence should materialize");

        let cleanup_evidence = materialize_upload_media_generated_image_cleanup_evidence(
            &UploadMediaGeneratedImageCleanupEvidenceRequest {
                media_upload_evidence,
                generated_image_evidence,
            },
        )
        .expect("upload/media/generated-image cleanup evidence should materialize");

        assert!(cleanup_evidence.media_upload_write_ready);
        assert!(cleanup_evidence.media_upload_discover_or_serve_ready);
        assert!(cleanup_evidence.generated_image_write_ready);
        assert!(cleanup_evidence.generated_image_message_media_link_ready);
        assert!(cleanup_evidence.generated_image_discover_or_serve_ready);
        assert!(!cleanup_evidence.cleanup_handoff_ready);
        assert_eq!(
            cleanup_evidence
                .partial_observation
                .observation
                .artifact_class,
            "upload_media_generated_image"
        );
        assert!(
            cleanup_evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains("generated_image")
        );
        assert!(
            cleanup_evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains(&media_request.checksum)
        );
        assert!(
            cleanup_evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains(&generated_request.upload.checksum)
        );
        assert!(
            cleanup_evidence
                .partial_observation
                .observation
                .old_owner_stop_writing_evidence_ref
                .is_empty()
        );
        assert!(
            !cleanup_evidence
                .partial_observation
                .old_owner_stop_writing_ready
        );
        assert!(!cleanup_evidence.partial_observation.cleanup_handoff_ready);
        assert!(
            cleanup_evidence
                .owner_boundary
                .contains("Python storage cleanup authority")
        );
        assert!(
            cleanup_evidence
                .stop_line
                .contains("old-owner stop-writing")
        );
        assert!(cleanup_evidence.stop_line.contains("cleanup handoff"));
        assert!(
            cleanup_evidence
                .stop_line
                .contains("storage/artifact handoff")
        );
        assert!(cleanup_evidence.stop_line.contains("Python retirement"));
    }

    #[test]
    fn rejects_upload_media_generated_image_cleanup_evidence_with_stale_source_stop_lines() {
        let media_request = valid_request();
        let media_bytes_written = media_request.content_bytes.len();
        let media_upload_evidence = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: media_request.clone(),
                upload_response: valid_upload_response(&media_request, media_bytes_written),
                visibility: valid_visibility_response(&media_request, media_bytes_written as u64),
            },
        )
        .expect("media upload visibility evidence should materialize");

        let generated_request = valid_generated_image_link_request();
        let generated_bytes_written = generated_request.upload.content_bytes.len();
        let generated_image_evidence = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: generated_request.clone(),
                upload_link_response: valid_generated_image_upload_link_response(
                    &generated_request,
                    generated_bytes_written,
                ),
                visibility: valid_visibility_response(
                    &generated_request.upload,
                    generated_bytes_written as u64,
                ),
            },
        )
        .expect("generated-image visibility evidence should materialize");

        let mut stale_media_evidence = media_upload_evidence.clone();
        stale_media_evidence.stop_line = "media upload handoff complete".to_string();
        let stale_media_error = materialize_upload_media_generated_image_cleanup_evidence(
            &UploadMediaGeneratedImageCleanupEvidenceRequest {
                media_upload_evidence: stale_media_evidence,
                generated_image_evidence: generated_image_evidence.clone(),
            },
        )
        .expect_err("cleanup evidence must require the media upload non-handoff stop line");
        assert_eq!(
            stale_media_error.message(),
            "media upload cleanup evidence stop_line mismatch"
        );

        let mut stale_generated_evidence = generated_image_evidence;
        stale_generated_evidence.stop_line = "generated-image handoff complete".to_string();
        let stale_generated_error = materialize_upload_media_generated_image_cleanup_evidence(
            &UploadMediaGeneratedImageCleanupEvidenceRequest {
                media_upload_evidence,
                generated_image_evidence: stale_generated_evidence,
            },
        )
        .expect_err("cleanup evidence must require the generated-image non-handoff stop line");
        assert_eq!(
            stale_generated_error.message(),
            "generated-image cleanup evidence stop_line mismatch"
        );
    }

    #[test]
    fn rejects_upload_media_generated_image_cleanup_evidence_that_reuses_one_storage_artifact() {
        let media_request = valid_request();
        let media_bytes_written = media_request.content_bytes.len();
        let media_upload_evidence = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: media_request.clone(),
                upload_response: valid_upload_response(&media_request, media_bytes_written),
                visibility: valid_visibility_response(&media_request, media_bytes_written as u64),
            },
        )
        .expect("media upload visibility evidence should materialize");

        let generated_request = valid_generated_image_link_request();
        let generated_bytes_written = generated_request.upload.content_bytes.len();
        let mut generated_image_evidence =
            materialize_generated_image_upload_link_visibility_evidence(
                &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                    upload_link: generated_request.clone(),
                    upload_link_response: valid_generated_image_upload_link_response(
                        &generated_request,
                        generated_bytes_written,
                    ),
                    visibility: valid_visibility_response(
                        &generated_request.upload,
                        generated_bytes_written as u64,
                    ),
                },
            )
            .expect("generated-image visibility evidence should materialize");
        generated_image_evidence.storage_path = media_upload_evidence.storage_path.clone();

        let error = materialize_upload_media_generated_image_cleanup_evidence(
            &UploadMediaGeneratedImageCleanupEvidenceRequest {
                media_upload_evidence,
                generated_image_evidence,
            },
        )
        .expect_err("one storage artifact must not count as both media and generated-image proof");

        assert_eq!(
            error.message(),
            "upload/media/generated-image cleanup evidence requires distinct media upload and generated-image storage paths"
        );
    }

    #[test]
    fn rejects_upload_media_generated_image_cleanup_evidence_without_generated_image_discoverability()
     {
        let media_request = valid_request();
        let media_bytes_written = media_request.content_bytes.len();
        let media_upload_evidence = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: media_request.clone(),
                upload_response: valid_upload_response(&media_request, media_bytes_written),
                visibility: valid_visibility_response(&media_request, media_bytes_written as u64),
            },
        )
        .expect("media upload visibility evidence should materialize");

        let generated_request = valid_generated_image_link_request();
        let generated_bytes_written = generated_request.upload.content_bytes.len();
        let mut generated_image_evidence =
            materialize_generated_image_upload_link_visibility_evidence(
                &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                    upload_link: generated_request.clone(),
                    upload_link_response: valid_generated_image_upload_link_response(
                        &generated_request,
                        generated_bytes_written,
                    ),
                    visibility: valid_visibility_response(
                        &generated_request.upload,
                        generated_bytes_written as u64,
                    ),
                },
            )
            .expect("generated-image visibility evidence should materialize");
        generated_image_evidence.rust_discover_or_serve_evidence_ready = false;

        let error = materialize_upload_media_generated_image_cleanup_evidence(
            &UploadMediaGeneratedImageCleanupEvidenceRequest {
                media_upload_evidence,
                generated_image_evidence,
            },
        )
        .expect_err("missing generated-image discoverability should fail cleanup evidence");

        assert_eq!(
            error.message(),
            "generated-image cleanup evidence requires Rust write, link, and discover evidence"
        );
    }

    #[test]
    fn rejects_generated_image_upload_link_visibility_evidence_for_wrong_link_asset() {
        let request = valid_generated_image_link_request();
        let bytes_written = request.upload.content_bytes.len();
        let mut upload_link_response =
            valid_generated_image_upload_link_response(&request, bytes_written);
        upload_link_response.link.media_asset_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000999").unwrap();

        let error = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: request.clone(),
                upload_link_response,
                visibility: valid_visibility_response(&request.upload, bytes_written as u64),
            },
        )
        .expect_err("link to a different asset should fail generated-image evidence");

        assert_eq!(
            error.message(),
            "generated-image link visibility evidence must target the just-created upload asset"
        );
    }

    #[test]
    fn rejects_generated_image_upload_link_visibility_evidence_without_rollback_stop_line() {
        let request = valid_generated_image_link_request();
        let bytes_written = request.upload.content_bytes.len();
        let mut missing_rollback_response =
            valid_generated_image_upload_link_response(&request, bytes_written);
        missing_rollback_response.rollback_on_link_failure = false;

        let missing_rollback_error = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: request.clone(),
                upload_link_response: missing_rollback_response,
                visibility: valid_visibility_response(&request.upload, bytes_written as u64),
            },
        )
        .expect_err("generated-image evidence must require rollback-on-link-failure proof");
        assert_eq!(
            missing_rollback_error.message(),
            "generated-image link visibility evidence requires rollback_on_link_failure"
        );

        let mut stale_stop_line_response =
            valid_generated_image_upload_link_response(&request, bytes_written);
        stale_stop_line_response.stop_line = "generated-image handoff complete".to_string();

        let stale_stop_line_error = materialize_generated_image_upload_link_visibility_evidence(
            &GeneratedImageUploadLinkVisibilityEvidenceRequest {
                upload_link: request.clone(),
                upload_link_response: stale_stop_line_response,
                visibility: valid_visibility_response(&request.upload, bytes_written as u64),
            },
        )
        .expect_err("generated-image evidence must require the non-handoff response stop line");
        assert_eq!(
            stale_stop_line_error.message(),
            "generated-image link visibility evidence stop_line mismatch"
        );
    }

    #[test]
    fn rejects_media_upload_write_visibility_evidence_for_different_visible_file() {
        let request = valid_request();
        let bytes_written = request.content_bytes.len();
        let mut visibility = valid_visibility_response(&request, bytes_written as u64);
        visibility.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_other.png".to_string();

        let error = materialize_media_upload_write_visibility_evidence(
            &MediaUploadWriteVisibilityEvidenceRequest {
                upload: request.clone(),
                upload_response: valid_upload_response(&request, bytes_written),
                visibility,
            },
        )
        .expect_err("different visible file should fail the same-artifact evidence");

        assert_eq!(
            error.message(),
            "media upload visibility evidence must describe the same storage_path"
        );
    }

    #[test]
    fn rejects_generated_image_rollback_visibility_prepare_nil_asset_id() {
        let link_request = valid_generated_image_link_request();
        let error = materialize_generated_image_rollback_visibility_prepare(
            &GeneratedImageRollbackVisibilityPrepareRequest {
                upload: link_request.upload,
                created_asset_id: Uuid::nil(),
                message_id: link_request.message_id,
                display_order: link_request.display_order,
            },
        )
        .expect_err("nil asset id cannot target the just-created rollback asset");

        assert_eq!(error.message(), "created_asset_id is required");
    }

    #[test]
    fn rejects_generated_image_rollback_visibility_prepare_nil_message_id() {
        let link_request = valid_generated_image_link_request();
        let error = materialize_generated_image_rollback_visibility_prepare(
            &GeneratedImageRollbackVisibilityPrepareRequest {
                upload: link_request.upload,
                created_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
                message_id: Uuid::nil(),
                display_order: link_request.display_order,
            },
        )
        .expect_err("nil message_id cannot prepare generated-image rollback visibility");

        assert_eq!(error.message(), "generated image message_id is required");
    }

    #[test]
    fn materializes_public_route_prepare_into_upload_composite_request() {
        let request = valid_request();
        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename.clone(),
                mime_type: request.mime_type.clone(),
                allowed_mime_prefixes: request.allowed_mime_prefixes.clone(),
                file_size: request.file_size,
                checksum: None,
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes.clone(),
            },
        )
        .expect("prepare should produce a validated upload request");

        assert!(response.public_route_candidate_valid);
        assert!(response.storage_path_materialized);
        assert_eq!(response.upload_request.filename, request.filename);
        assert_eq!(response.upload_request.mime_type, request.mime_type);
        assert_eq!(response.upload_request.file_size, request.file_size);
        assert_eq!(response.upload_request.checksum, request.checksum);
        assert!(
            response
                .upload_request
                .storage_path
                .starts_with("uploads/00000000-0000-0000-0000-000000000123/")
        );
        assert!(response.upload_request.storage_path.ends_with("_photo.png"));
        assert!(
            response
                .stop_line
                .contains("does not parse multipart bodies")
        );
        assert!(
            response
                .stop_line
                .contains("transfer storage/artifact ownership")
        );
    }

    #[test]
    fn public_route_prepare_computes_checksum_when_client_omits_it() {
        let request = valid_request();
        let expected_checksum = compute_media_upload_sha256_hex(&request.content_bytes);
        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: None,
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect("prepare should compute checksum from content bytes");

        assert_eq!(response.upload_request.checksum, expected_checksum);
    }

    #[test]
    fn public_route_prepare_derives_detected_image_dimensions_when_client_omits_them() {
        let mut request = valid_request();
        request.content_bytes = png_bytes_with_dimensions(17, 19);
        request.file_size = request.content_bytes.len() as i64;
        request.width = None;
        request.height = None;

        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: None,
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect("prepare should derive dimensions from supported image bytes");

        assert_eq!(response.upload_request.width, Some(17));
        assert_eq!(response.upload_request.height, Some(19));
    }

    #[test]
    fn public_route_prepare_preserves_unpaired_dimension_rejection() {
        let mut request = valid_request();
        request.content_bytes = png_bytes_with_dimensions(17, 19);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(17);
        request.height = None;

        let error = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: None,
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect_err("prepare should not silently repair unpaired caller dimensions");

        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn public_route_prepare_rejects_checksum_mismatch_before_storage_or_db_write() {
        let request = valid_request();
        let error = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: Some("abc123".to_string()),
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect_err("checksum drift should fail during prepare");

        assert_eq!(error.message(), "checksum must match content_bytes sha256");
    }

    #[test]
    fn public_route_prepare_rejects_nil_user_before_storage_or_db_write() {
        let request = valid_request();
        let error = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: Uuid::nil(),
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: Some(request.checksum),
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect_err("nil public upload user should fail before storage or db write");

        assert_eq!(error.message(), "media upload user_id is required");
    }

    #[test]
    fn public_route_prepare_uses_default_allowlist_for_empty_prefixes() {
        let mut request = valid_request();
        request.allowed_mime_prefixes.clear();

        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: Some(request.checksum),
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect("empty prefixes should use the Rust default allowlist");

        assert!(response.public_route_candidate_valid);
        assert!(response.upload_request.allowed_mime_prefixes.is_empty());
    }

    #[test]
    fn public_route_prepare_resolves_octet_stream_from_content_bytes() {
        let mut request = valid_request();
        request.mime_type = "application/octet-stream".to_string();

        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: Some(request.checksum),
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect("prepare should resolve generic public upload MIME from bytes");

        assert_eq!(response.upload_request.mime_type, "image/png");
        assert!(response.public_route_candidate_valid);
    }

    #[test]
    fn public_route_prepare_uses_detected_common_signature_for_composite_request() {
        let mut request = valid_request();
        request.filename = "photo.jpg".to_string();
        request.mime_type = "image/jpeg".to_string();

        let response = materialize_media_upload_public_route_prepare(
            &super::MediaUploadPublicRoutePrepareRequest {
                user_id: request.user_id,
                filename: request.filename,
                mime_type: request.mime_type,
                allowed_mime_prefixes: request.allowed_mime_prefixes,
                file_size: request.file_size,
                checksum: Some(request.checksum),
                width: request.width,
                height: request.height,
                content_bytes: request.content_bytes,
            },
        )
        .expect("prepare should mirror public upload MIME resolution from bytes");

        assert_eq!(response.upload_request.filename, "photo.jpg");
        assert_eq!(response.upload_request.mime_type, "image/png");
        assert!(response.upload_request.storage_path.ends_with("_photo.jpg"));
        assert!(response.public_route_candidate_valid);
    }

    #[test]
    fn materializes_public_route_candidate_validation_without_asset_request() {
        let response = materialize_media_upload_public_route_candidate_validation(&valid_request())
            .expect("public-route candidate should validate");

        assert_eq!(response.user_id, valid_request().user_id);
        assert_eq!(response.storage_path, valid_request().storage_path);
        assert_eq!(response.mime_type, "image/png");
        assert!(response.public_route_candidate_valid);
    }

    #[test]
    fn materialize_public_route_candidate_validation_rejects_wrong_owner_path() {
        let mut request = valid_request();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000999/2026/04/photo.png".to_string();

        let error = materialize_media_upload_public_route_candidate_validation(&request)
            .expect_err("wrong owner path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn validates_media_upload_create_request() {
        let asset = validate_media_upload_create_request(&valid_request())
            .expect("request should be valid");

        assert_eq!(asset.filename, "photo.png");
        assert_eq!(asset.file_size, valid_request().file_size);
    }

    #[test]
    fn rejects_upload_create_nil_user_before_payload_validation() {
        let mut request = valid_request();
        request.user_id = Uuid::nil();
        request.checksum = "abc123".to_string();

        let error = validate_media_upload_create_request(&request)
            .expect_err("nil user should fail before checksum or DB validation");
        assert_eq!(error.message(), "media upload user_id is required");
    }

    #[test]
    fn rejects_content_length_mismatch() {
        let mut request = valid_request();
        request.content_bytes = vec![1, 2];

        let error = validate_media_upload_create_request(&request).expect_err("length should fail");
        assert_eq!(error.message(), "content_bytes length must match file_size");
    }

    #[test]
    fn rejects_checksum_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.checksum = "abc123".to_string();

        let error = validate_media_upload_create_request(&request)
            .expect_err("checksum mismatch should fail before file or db write");
        assert_eq!(error.message(), "checksum must match content_bytes sha256");
    }

    #[test]
    fn normalizes_checksum_case_and_surrounding_whitespace_from_python_sha256() {
        let mut request = valid_request();
        request.checksum = format!(
            "  {}  ",
            compute_media_upload_sha256_hex(&request.content_bytes).to_ascii_uppercase()
        );

        let asset =
            validate_media_upload_create_request(&request).expect("checksum should normalize");
        assert_eq!(
            asset.checksum,
            compute_media_upload_sha256_hex(&request.content_bytes)
        );
    }

    #[test]
    fn rejects_dangerous_filename_extension_before_composite_write() {
        let mut request = valid_request();
        request.filename = "some/path/evil.EXE".to_string();

        let error = validate_media_upload_create_request(&request)
            .expect_err("dangerous extension should fail before file or db write");
        assert_eq!(error.message(), "File type not allowed: .exe");
    }

    #[test]
    fn rejects_disallowed_mime_prefix_before_composite_write() {
        let mut request = valid_request();
        request.mime_type = "application/x-shellscript".to_string();
        request.content_bytes = b"shell payload".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("disallowed MIME prefix should fail before file or db write");
        assert_eq!(
            error.message(),
            "File type not allowed: application/x-shellscript"
        );
    }

    #[test]
    fn rejects_disallowed_mime_prefix_when_allowed_prefixes_are_empty() {
        let mut request = valid_request();
        request.allowed_mime_prefixes.clear();
        request.mime_type = "application/x-shellscript".to_string();
        request.content_bytes = b"shell payload".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("empty allowed prefixes should still use the Rust default allowlist");
        assert_eq!(
            error.message(),
            "File type not allowed: application/x-shellscript"
        );
    }

    #[test]
    fn rejects_disallowed_mime_prefix_when_allowed_prefixes_are_blank() {
        let mut request = valid_request();
        request.allowed_mime_prefixes = vec!["".to_string(), "   ".to_string()];
        request.mime_type = "application/x-shellscript".to_string();
        request.content_bytes = b"shell payload".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("blank allowed prefixes should not allow every MIME type");
        assert_eq!(
            error.message(),
            "File type not allowed: application/x-shellscript"
        );
    }

    #[test]
    fn accepts_matching_png_signature() {
        let mut request = valid_request();
        request.content_bytes = png_bytes_with_dimensions(1, 2);
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request).expect("matching png should pass");
    }

    #[test]
    fn rejects_png_signature_without_ihdr_when_claimed_as_png() {
        let mut request = valid_request();
        request.content_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x04IDAT".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("png magic without IHDR should not satisfy declared png");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_png_ihdr_with_wrong_chunk_size_when_claimed_as_png() {
        let mut request = valid_request();
        request.content_bytes =
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\x04IHDR\x00\x00\x00\x01\x00\x00\x00\x02".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("png IHDR with non-13 chunk size should not satisfy declared png");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_png_ihdr_without_data_tail_and_crc_when_claimed_as_png() {
        let mut request = valid_request();
        request.content_bytes =
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR\x00\x00\x00\x01\x00\x00\x00\x02".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("png IHDR without full data tail and CRC should not satisfy declared png");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn accepts_matching_avif_container_signature() {
        let mut request = valid_request();
        request.filename = "photo.avif".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.avif".to_string();
        request.mime_type = "image/avif".to_string();
        request.content_bytes = minimal_ftyp_box(b"avif");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request).expect("matching avif should pass");
    }

    #[test]
    fn accepts_detected_png_dimensions_before_composite_write() {
        let mut request = valid_request();
        request.content_bytes = png_bytes_with_dimensions(3, 4);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(3);
        request.height = Some(4);
        refresh_checksum(&mut request);

        let asset = validate_media_upload_create_request(&request)
            .expect("matching dimensions should pass");
        assert_eq!(asset.width, Some(3));
        assert_eq!(asset.height, Some(4));
    }

    #[test]
    fn rejects_detected_png_dimension_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.content_bytes = png_bytes_with_dimensions(3, 4);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(1);
        request.height = Some(2);
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("dimension drift should fail before file or db write");
        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn rejects_unpaired_image_metadata_before_composite_write() {
        let mut request = valid_request();
        request.mime_type = "audio/x-custom".to_string();
        request.content_bytes = b"custom-audio-payload".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(1);
        request.height = None;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("unpaired dimensions should fail before file or db write");
        assert_eq!(
            error.message(),
            "width and height must be provided together"
        );
    }

    #[test]
    fn rejects_detected_gif_dimension_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.mime_type = "image/gif".to_string();
        request.content_bytes = gif_bytes_with_dimensions(5, 6);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(5);
        request.height = Some(99);
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("gif dimension drift should fail before file or db write");
        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn rejects_gif_signature_without_logical_screen_descriptor_when_claimed_as_gif() {
        let mut request = valid_request();
        request.filename = "photo.gif".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.gif".to_string();
        request.mime_type = "image/gif".to_string();
        request.content_bytes = b"GIF89a".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("gif signature without logical screen descriptor should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_gif_logical_screen_without_descriptor_tail_when_claimed_as_gif() {
        let mut request = valid_request();
        request.filename = "photo.gif".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.gif".to_string();
        request.mime_type = "image/gif".to_string();
        request.content_bytes = b"GIF89a\x01\x00\x02\x00".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("gif logical screen without descriptor tail should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_pdf_signature_without_version_header_when_claimed_as_pdf() {
        let mut request = valid_request();
        request.filename = "document.pdf".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_document.pdf"
                .to_string();
        request.mime_type = "application/pdf".to_string();
        request.allowed_mime_prefixes = vec!["application/pdf".to_string()];
        request.content_bytes = b"%PDF-".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("pdf signature without version header should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_pdf_version_header_without_line_boundary_when_claimed_as_pdf() {
        let mut request = valid_request();
        request.filename = "document.pdf".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_document.pdf"
                .to_string();
        request.mime_type = "application/pdf".to_string();
        request.allowed_mime_prefixes = vec!["application/pdf".to_string()];
        request.content_bytes = b"%PDF-1.7".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("pdf version header without line boundary should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn accepts_detected_jpeg_dimensions_before_composite_write() {
        let mut request = valid_request();
        request.filename = "photo.jpg".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.jpg".to_string();
        request.mime_type = "image/jpeg".to_string();
        request.content_bytes = jpeg_bytes_with_dimensions(7, 8);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(7);
        request.height = Some(8);
        refresh_checksum(&mut request);

        let asset =
            validate_media_upload_create_request(&request).expect("jpeg dimensions should pass");
        assert_eq!(asset.width, Some(7));
        assert_eq!(asset.height, Some(8));
    }

    #[test]
    fn rejects_jpeg_soi_without_sof_when_claimed_as_jpeg() {
        let mut request = valid_request();
        request.filename = "photo.jpg".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.jpg".to_string();
        request.mime_type = "image/jpeg".to_string();
        request.content_bytes = b"\xff\xd8\xff\xe0\x00\x04JF".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("jpeg SOI without SOF should not satisfy declared jpeg");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_detected_jpeg_dimension_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.filename = "photo.jpg".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.jpg".to_string();
        request.mime_type = "image/jpeg".to_string();
        request.content_bytes = jpeg_bytes_with_dimensions(7, 8);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(7);
        request.height = Some(99);
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("jpeg dimension drift should fail before file or db write");
        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn accepts_detected_webp_vp8x_dimensions_before_composite_write() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = webp_vp8x_bytes_with_dimensions(9, 10);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(9);
        request.height = Some(10);
        refresh_checksum(&mut request);

        let asset =
            validate_media_upload_create_request(&request).expect("webp dimensions should pass");
        assert_eq!(asset.width, Some(9));
        assert_eq!(asset.height, Some(10));
    }

    #[test]
    fn accepts_matching_webp_container_chunk_signatures() {
        for (content_bytes, width, height) in [
            (webp_vp8x_bytes_with_dimensions(9, 10), 9, 10),
            (webp_vp8_bytes_with_dimensions(11, 12), 11, 12),
            (webp_vp8l_bytes_with_dimensions(13, 14), 13, 14),
        ] {
            let mut request = valid_request();
            request.filename = "photo.webp".to_string();
            request.storage_path =
                "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp"
                    .to_string();
            request.mime_type = "image/webp".to_string();
            request.content_bytes = content_bytes;
            request.file_size = request.content_bytes.len() as i64;
            request.width = Some(width);
            request.height = Some(height);
            refresh_checksum(&mut request);

            validate_media_upload_create_request(&request)
                .expect("known webp container chunk should pass");
        }
    }

    #[test]
    fn rejects_detected_webp_vp8_dimension_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = webp_vp8_bytes_with_dimensions(11, 12);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(11);
        request.height = Some(99);
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("webp vp8 dimension drift should fail before file or db write");
        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn rejects_detected_webp_vp8l_dimension_mismatch_before_composite_write() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = webp_vp8l_bytes_with_dimensions(13, 14);
        request.file_size = request.content_bytes.len() as i64;
        request.width = Some(13);
        request.height = Some(99);
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("webp vp8l dimension drift should fail before file or db write");
        assert_eq!(error.message(), "image dimensions must match content_bytes");
    }

    #[test]
    fn accepts_matching_common_video_and_audio_signatures() {
        for (mime_type, content_bytes) in [
            ("video/mp4", minimal_ftyp_box(b"mp42")),
            ("video/webm", minimal_webm_ebml_bytes()),
            (
                "audio/mpeg",
                b"ID3\x04\x00\x00\x00\x00\x00\x04TAG!".to_vec(),
            ),
            ("audio/mpeg", minimal_mpeg_audio_frame_bytes()),
            ("audio/wav", minimal_wav_fmt_chunk_bytes()),
            ("audio/flac", minimal_flac_streaminfo_bytes()),
            ("audio/aac", minimal_adts_aac_frame_bytes()),
            ("audio/mp4", minimal_ftyp_box(b"M4A ")),
        ] {
            let mut request = valid_request();
            request.mime_type = mime_type.to_string();
            request.content_bytes = content_bytes;
            request.file_size = request.content_bytes.len() as i64;
            refresh_checksum(&mut request);

            validate_media_upload_create_request(&request).expect("matching signature should pass");
        }
    }

    #[test]
    fn accepts_common_mp4_video_container_brands() {
        for brand in [b"mp41", b"mp42", b"isom", b"iso2", b"avc1", b"M4V "] {
            let mut request = valid_request();
            request.mime_type = "video/mp4".to_string();
            request.content_bytes = minimal_ftyp_box(brand);
            request.file_size = request.content_bytes.len() as i64;
            refresh_checksum(&mut request);

            validate_media_upload_create_request(&request)
                .expect("known mp4 video container brand should pass");
        }
    }

    #[test]
    fn accepts_matching_webm_container_doctype_signature() {
        let mut request = valid_request();
        request.mime_type = "video/webm".to_string();
        request.content_bytes = minimal_webm_ebml_bytes();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request)
            .expect("webm EBML DocType should pass for webm");
    }

    #[test]
    fn accepts_audio_wav_alias_for_wav_signature() {
        let mut request = valid_request();
        request.mime_type = "audio/x-wav".to_string();
        request.content_bytes = minimal_wav_fmt_chunk_bytes();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request)
            .expect("wav alias should pass for wav signature");
    }

    #[test]
    fn accepts_audio_flac_alias_for_flac_signature() {
        let mut request = valid_request();
        request.mime_type = "audio/x-flac".to_string();
        request.content_bytes = minimal_flac_streaminfo_bytes();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request)
            .expect("flac alias should pass for flac signature");
    }

    #[test]
    fn accepts_audio_m4a_alias_for_mp4_audio_container_signature() {
        let mut request = valid_request();
        request.mime_type = "audio/x-m4a".to_string();
        request.content_bytes = minimal_ftyp_box(b"M4A ");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request)
            .expect("m4a alias should pass for mp4 audio container signature");
    }

    #[test]
    fn rejects_aac_adts_signature_when_claimed_as_mpeg() {
        let mut request = valid_request();
        request.mime_type = "audio/mpeg".to_string();
        request.content_bytes = minimal_adts_aac_frame_bytes();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("aac adts signature should not pass as mpeg");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: audio/aac"
        );
    }

    #[test]
    fn rejects_aac_syncword_without_adts_frame_length_when_claimed_as_aac() {
        let mut request = valid_request();
        request.mime_type = "audio/aac".to_string();
        request.content_bytes = b"\xff\xf1\x50\x80\x00\x1f\xfc".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("aac syncword without valid ADTS frame length should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_id3_capture_pattern_without_v2_header_when_claimed_as_mpeg() {
        let mut request = valid_request();
        request.mime_type = "audio/mpeg".to_string();
        request.content_bytes = b"ID3".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("id3 capture pattern without v2 header should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_id3v2_header_without_declared_payload_when_claimed_as_mpeg() {
        let mut request = valid_request();
        request.mime_type = "audio/mpeg".to_string();
        request.content_bytes = b"ID3\x04\x00\x00\x00\x00\x00\x00".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("id3v2 header without declared payload should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_mpeg_frame_header_without_complete_frame_when_claimed_as_mpeg() {
        let mut request = valid_request();
        request.mime_type = "audio/mpeg".to_string();
        request.content_bytes = b"\xff\xfb\x90\x64".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("mpeg frame header without complete frame should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_wav_riff_wave_header_without_fmt_chunk_when_claimed_as_wav() {
        let mut request = valid_request();
        request.mime_type = "audio/wav".to_string();
        request.content_bytes = b"RIFF0000WAVE".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("wav RIFF/WAVE header without fmt chunk should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_wav_fmt_chunk_outside_declared_riff_size_when_claimed_as_wav() {
        let mut request = valid_request();
        request.mime_type = "audio/wav".to_string();
        request.content_bytes = minimal_wav_fmt_chunk_bytes();
        request.content_bytes[4..8].copy_from_slice(&20_u32.to_le_bytes());
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("wav fmt chunk outside the declared RIFF size should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_m4a_container_signature_when_claimed_as_video_mp4() {
        let mut request = valid_request();
        request.mime_type = "video/mp4".to_string();
        request.content_bytes = minimal_ftyp_box(b"M4A ");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("m4a container signature should not pass as video mp4");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: audio/mp4"
        );
    }

    #[test]
    fn rejects_avif_container_signature_when_claimed_as_video_mp4() {
        let mut request = valid_request();
        request.mime_type = "video/mp4".to_string();
        request.content_bytes = minimal_ftyp_box(b"avif");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("avif container signature should not pass as video mp4");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: image/avif"
        );
    }

    #[test]
    fn accepts_ogg_container_signature_for_audio_and_video_claims() {
        for mime_type in ["audio/ogg", "video/ogg"] {
            let mut request = valid_request();
            request.mime_type = mime_type.to_string();
            request.content_bytes = minimal_ogg_page_bytes();
            request.file_size = request.content_bytes.len() as i64;
            refresh_checksum(&mut request);

            validate_media_upload_create_request(&request).expect("ogg signature should pass");
        }
    }

    #[test]
    fn rejects_ogg_capture_pattern_without_page_header_when_claimed_as_ogg() {
        let mut request = valid_request();
        request.mime_type = "audio/ogg".to_string();
        request.content_bytes = b"OggS".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("ogg capture pattern without page header should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_ogg_page_with_missing_laced_payload_when_claimed_as_ogg() {
        let mut request = valid_request();
        request.mime_type = "audio/ogg".to_string();
        let mut content_bytes = b"OggS".to_vec();
        content_bytes.push(0);
        content_bytes.push(2);
        content_bytes.extend_from_slice(&[0; 20]);
        content_bytes.push(1);
        content_bytes.push(3);
        request.content_bytes = content_bytes;
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("ogg page without declared laced payload should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_flac_marker_without_metadata_block_header_when_claimed_as_flac() {
        let mut request = valid_request();
        request.mime_type = "audio/flac".to_string();
        request.content_bytes = b"fLaC".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("flac marker without metadata block header should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_flac_streaminfo_header_without_payload_when_claimed_as_flac() {
        let mut request = valid_request();
        request.mime_type = "audio/flac".to_string();
        request.content_bytes = b"fLaC\x80\x00\x00\x22".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("flac STREAMINFO header without declared payload should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn public_route_mime_resolution_uses_detected_common_signature() {
        let resolved = resolve_media_upload_public_route_mime_type(
            "image/jpeg",
            &png_bytes_with_dimensions(1, 2),
        )
        .expect("public upload should trust detected common signature");

        assert_eq!(resolved, "image/png");
    }

    #[test]
    fn public_route_mime_resolution_preserves_declared_ogg_alias() {
        for declared in ["audio/ogg", "video/ogg"] {
            let resolved =
                resolve_media_upload_public_route_mime_type(declared, &minimal_ogg_page_bytes())
                    .expect("ogg alias should stay in allowed audio/video lane");

            assert_eq!(resolved, declared);
        }
    }

    #[test]
    fn public_route_mime_resolution_rejects_known_declared_type_with_unknown_signature() {
        let error = resolve_media_upload_public_route_mime_type("image/png", b"not-a-png")
            .expect_err("declared common type with unknown signature should fail");

        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_detected_mime_type_mismatch() {
        let mut request = valid_request();
        request.content_bytes = b"%PDF-1.7\n".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        request.mime_type = "image/png".to_string();
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("mismatched content signature should fail");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: application/pdf"
        );
    }

    #[test]
    fn rejects_declared_common_mime_type_with_unknown_signature() {
        let mut request = valid_request();
        request.content_bytes = b"not-a-png".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        request.mime_type = "image/png".to_string();
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("unknown content signature for declared png should fail");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_unknown_webp_chunk_when_claimed_as_webp() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = riff_webp_chunk(b"ANIM", b"not-a-primary-webp-image-chunk");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("unknown webp chunk should not satisfy declared webp");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_webp_primary_chunk_without_declared_payload_when_claimed_as_webp() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = b"RIFF\x16\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("webp chunk size without payload should not satisfy declared webp");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_short_webp_primary_chunk_payload_when_claimed_as_webp() {
        let mut request = valid_request();
        request.filename = "photo.webp".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.webp".to_string();
        request.mime_type = "image/webp".to_string();
        request.content_bytes = b"RIFF\x0e\x00\x00\x00WEBPVP8L\x02\x00\x00\x00/\x00".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("short webp primary payload should not satisfy declared webp");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_declared_avif_mime_type_with_unknown_signature() {
        let mut request = valid_request();
        request.filename = "photo.avif".to_string();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.avif".to_string();
        request.content_bytes = b"not-an-avif".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        request.mime_type = "image/avif".to_string();
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("unknown content signature for declared avif should fail");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_declared_common_video_audio_mime_types_with_unknown_signatures() {
        for mime_type in [
            "video/mp4",
            "video/webm",
            "audio/mpeg",
            "audio/wav",
            "audio/flac",
            "audio/x-flac",
            "audio/aac",
            "audio/mp4",
            "audio/x-m4a",
            "audio/ogg",
            "video/ogg",
        ] {
            let mut request = valid_request();
            request.content_bytes = b"unknown-media-payload".to_vec();
            request.file_size = request.content_bytes.len() as i64;
            request.mime_type = mime_type.to_string();
            refresh_checksum(&mut request);

            let error = validate_media_upload_create_request(&request)
                .expect_err("unknown signature for declared common video/audio should fail");
            assert_eq!(
                error.message(),
                "content_bytes do not match mime_type: unknown signature"
            );
        }
    }

    #[test]
    fn rejects_unknown_ftyp_brand_when_claimed_as_video_mp4() {
        let mut request = valid_request();
        request.mime_type = "video/mp4".to_string();
        request.content_bytes = minimal_ftyp_box(b"zzzz");
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("unknown ftyp brand should not pass as mp4 video");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_ftyp_box_size_drift_when_claimed_as_video_mp4() {
        let mut request = valid_request();
        request.mime_type = "video/mp4".to_string();
        request.content_bytes = b"\x00\x00\x00\x18ftypmp42".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("ftyp box size drift should not pass as mp4 video");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_ebml_header_without_webm_doctype_when_claimed_as_webm() {
        let mut request = valid_request();
        request.mime_type = "video/webm".to_string();
        request.content_bytes = b"\x1A\x45\xDF\xA3\x84\x42\x86\x81\x01".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("generic EBML header should not pass as webm");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_webm_doctype_outside_declared_ebml_size_when_claimed_as_webm() {
        let mut request = valid_request();
        request.mime_type = "video/webm".to_string();
        request.content_bytes = b"\x1A\x45\xDF\xA3\x84\x42\x86\x81\x01\x42\x82\x84webm".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("webm DocType outside declared EBML payload should not pass");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn rejects_matroska_ebml_header_when_claimed_as_webm() {
        let mut request = valid_request();
        request.mime_type = "video/webm".to_string();
        request.content_bytes = b"\x1A\x45\xDF\xA3\x8b\x42\x82\x88matroska".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        refresh_checksum(&mut request);

        let error = validate_media_upload_create_request(&request)
            .expect_err("matroska EBML DocType should not pass as webm");
        assert_eq!(
            error.message(),
            "content_bytes do not match mime_type: unknown signature"
        );
    }

    #[test]
    fn allows_unrecognized_signature_for_uncovered_mime_type() {
        let mut request = valid_request();
        request.content_bytes = b"custom-audio-payload".to_vec();
        request.file_size = request.content_bytes.len() as i64;
        request.mime_type = "audio/x-custom".to_string();
        refresh_checksum(&mut request);

        validate_media_upload_create_request(&request)
            .expect("uncovered mime type remains Python-libmagic gated before Rust");
    }

    #[test]
    fn validates_public_route_candidate_upload_gate() {
        let user_id = valid_request().user_id;

        validate_media_upload_public_route_candidate(
            user_id,
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png",
            "image/png",
            &valid_request().allowed_mime_prefixes,
            &png_bytes_with_dimensions(1, 2),
        )
        .expect("public route candidate should pass");
    }

    #[test]
    fn public_route_candidate_uses_default_mime_allowlist_when_prefixes_are_empty() {
        let user_id = valid_request().user_id;

        let error = validate_media_upload_public_route_candidate(
            user_id,
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.sh",
            "application/x-shellscript",
            &[],
            b"shell payload",
        )
        .expect_err("empty allowlist should still reject disallowed MIME types");

        assert_eq!(
            error.message(),
            "File type not allowed: application/x-shellscript"
        );
    }

    #[test]
    fn public_route_candidate_rejects_cross_user_storage_path() {
        let user_id = valid_request().user_id;

        let error = validate_media_upload_public_route_candidate(
            user_id,
            "uploads/00000000-0000-0000-0000-000000000999/2026/04/photo.png",
            "image/png",
            &valid_request().allowed_mime_prefixes,
            &png_bytes_with_dimensions(1, 2),
        )
        .expect_err("cross-user path should fail");

        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn public_route_candidate_rejects_nil_user_before_same_user_path_gate() {
        let error = validate_media_upload_public_route_candidate(
            Uuid::nil(),
            "uploads/00000000-0000-0000-0000-000000000000/2026/04/photo.png",
            "image/png",
            &valid_request().allowed_mime_prefixes,
            &png_bytes_with_dimensions(1, 2),
        )
        .expect_err("nil user should fail before same-user path validation");

        assert_eq!(error.message(), "media upload user_id is required");
    }

    #[test]
    fn public_route_candidate_rejects_malformed_dated_storage_path_shape() {
        let user_id = valid_request().user_id;

        for storage_path in [
            "uploads/00000000-0000-0000-0000-000000000123/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/year/04/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/4/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/00/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/13/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/nested/photo.png",
        ] {
            let error = validate_media_upload_public_route_candidate(
                user_id,
                storage_path,
                "image/png",
                &valid_request().allowed_mime_prefixes,
                &png_bytes_with_dimensions(1, 2),
            )
            .expect_err("malformed storage path shape should fail");

            assert_eq!(error.message(), "Invalid storage path");
        }
    }

    #[test]
    fn rejects_unsafe_asset_storage_path() {
        let mut request = valid_request();
        request.storage_path = "uploads/../../secret.png".to_string();

        let error = validate_media_upload_create_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn rejects_upload_create_filename_storage_path_drift() {
        let mut request = valid_request();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_other.png".to_string();

        let error =
            validate_media_upload_create_request(&request).expect_err("path drift should fail");
        assert_eq!(
            error.message(),
            "storage_path filename does not match filename"
        );
    }

    #[test]
    fn rejects_upload_create_storage_path_without_uuid_filename_prefix() {
        let mut request = valid_request();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png".to_string();

        let error =
            validate_media_upload_create_request(&request).expect_err("raw filename should fail");
        assert_eq!(
            error.message(),
            "storage_path filename does not match filename"
        );
    }

    #[test]
    fn validates_media_upload_delete_file_visibility_preflight_for_missing_file() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-delete-missing-preflight-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();

        validate_media_upload_delete_file_visibility_preflight(&storage_root, &request)
            .expect("missing file should remain eligible for DB metadata cleanup");
        remove_temp_storage_root(&storage_root);
    }

    #[tokio::test]
    async fn delete_media_upload_rejects_symlink_leaf_before_asset_delete() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-delete-symlink-preflight-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        let target = storage_root.join("same-root-target.txt");
        fs::write(&target, b"must-not-be-followed").expect("target should be created");
        symlink(&target, &full_path).expect("same-root final symlink should be created");
        let pool = sqlx::postgres::PgPoolOptions::new()
            .acquire_timeout(Duration::from_millis(100))
            .connect_lazy("postgresql://blackbox:blackbox@127.0.0.1:1/blackbox")
            .expect("lazy postgres pool should be constructible");

        let error = delete_media_upload(&pool, &storage_root, &request)
            .await
            .expect_err("symlinked file leaf should fail before asset delete touches DB");

        assert_eq!(error.message(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&full_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "delete preflight must not remove or follow the symlink"
        );
        assert!(
            target.exists(),
            "delete preflight must not touch the symlink target"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn validates_media_upload_delete_request() {
        let asset = validate_media_upload_delete_request(&valid_delete_request())
            .expect("request should be valid");

        assert_eq!(asset.asset_id, valid_delete_request().asset_id);
        assert_eq!(asset.storage_path, valid_delete_request().storage_path);
    }

    #[test]
    fn validates_public_route_candidate_delete_gate() {
        validate_media_upload_delete_request(&valid_delete_request())
            .expect("same-user public-route candidate delete should pass");
    }

    #[test]
    fn public_route_candidate_delete_rejects_nil_user_before_same_user_path_gate() {
        let mut request = valid_delete_request();
        request.user_id = Uuid::nil();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000000/2026/04/photo.png".to_string();

        let error = validate_media_upload_delete_request(&request)
            .expect_err("nil user should fail before same-user delete path validation");
        assert_eq!(error.message(), "media upload user_id is required");
    }

    #[test]
    fn public_route_candidate_delete_rejects_cross_user_storage_path() {
        let mut request = valid_delete_request();
        request.storage_path =
            "uploads/00000000-0000-0000-0000-000000000999/2026/04/photo.png".to_string();

        let error = validate_media_upload_delete_request(&request)
            .expect_err("cross-user delete path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn public_route_candidate_delete_rejects_malformed_dated_storage_path_shape() {
        for storage_path in [
            "uploads/00000000-0000-0000-0000-000000000123/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/photo.png",
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/nested/photo.png",
        ] {
            let mut request = valid_delete_request();
            request.storage_path = storage_path.to_string();

            let error = validate_media_upload_delete_request(&request)
                .expect_err("malformed delete path shape should fail");
            assert_eq!(error.message(), "Invalid storage path");
        }
    }

    #[test]
    fn rejects_media_upload_delete_traversal_path() {
        let mut request = valid_delete_request();
        request.storage_path = "uploads/../../secret.png".to_string();

        let error = validate_media_upload_delete_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn materializes_media_upload_delete_absence_evidence_for_deleted_asset_and_absent_file() {
        let request = valid_delete_request();
        let evidence = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: valid_delete_response(&request, true),
                visibility: absent_visibility_response(&request),
            },
        )
        .expect("deleted asset plus absent storage file should produce delete evidence");

        assert_eq!(evidence.storage_path, request.storage_path);
        assert!(evidence.asset_deleted);
        assert!(evidence.file_deleted);
        assert!(evidence.visibility_absent);
        assert!(evidence.delete_response_matches_request);
        assert!(evidence.same_artifact_checked);
        assert!(evidence.rust_delete_absence_evidence_ready);
        assert!(evidence.owner_boundary.contains("candidate-delete"));
        assert!(evidence.stop_line.contains("public media route ownership"));
        assert!(evidence.stop_line.contains("old-owner stop-writing"));
        assert!(evidence.stop_line.contains("cleanup handoff"));
        assert!(evidence.stop_line.contains("storage/artifact handoff"));
        assert!(evidence.stop_line.contains("Python retirement"));
    }

    #[test]
    fn materializes_media_upload_delete_absence_evidence_when_file_was_already_absent() {
        let request = valid_delete_request();
        let evidence = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: valid_delete_response(&request, false),
                visibility: absent_visibility_response(&request),
            },
        )
        .expect("asset deletion plus verified absence should not require file_deleted=true");

        assert!(evidence.asset_deleted);
        assert!(!evidence.file_deleted);
        assert!(evidence.visibility_absent);
        assert!(evidence.rust_delete_absence_evidence_ready);
    }

    #[test]
    fn rejects_media_upload_delete_absence_evidence_for_response_storage_drift() {
        let request = valid_delete_request();
        let mut response = valid_delete_response(&request, true);
        response.asset.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/other.png".to_string();

        let error = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: response,
                visibility: absent_visibility_response(&request),
            },
        )
        .expect_err("delete absence evidence must reject mismatched response storage_path");

        assert_eq!(
            error.message(),
            "media upload delete absence evidence must describe the same delete asset"
        );
    }

    #[test]
    fn rejects_media_upload_delete_absence_evidence_for_visibility_storage_drift() {
        let request = valid_delete_request();
        let mut visibility = absent_visibility_response(&request);
        visibility.storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/other.png".to_string();

        let error = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: valid_delete_response(&request, true),
                visibility,
            },
        )
        .expect_err("delete absence evidence must reject visibility for another artifact");

        assert_eq!(
            error.message(),
            "media upload delete absence evidence must describe the same storage_path"
        );
    }

    #[test]
    fn rejects_media_upload_delete_absence_evidence_when_asset_delete_missed() {
        let request = valid_delete_request();
        let mut response = valid_delete_response(&request, false);
        response.asset.asset_deleted = false;

        let error = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: response,
                visibility: absent_visibility_response(&request),
            },
        )
        .expect_err("absence evidence must not turn an asset delete miss into readiness");

        assert_eq!(
            error.message(),
            "media upload delete absence evidence requires deleted asset response"
        );
    }

    #[test]
    fn rejects_media_upload_delete_absence_evidence_when_file_remains_visible() {
        let request = valid_delete_request();
        let visibility = MediaFileVisibilityResponseContract {
            storage_path: request.storage_path.clone(),
            exists: true,
            is_file: true,
            byte_size: Some(12),
        };

        let error = materialize_media_upload_delete_absence_evidence(
            &MediaUploadDeleteAbsenceEvidenceRequest {
                delete_request: request.clone(),
                delete_response: valid_delete_response(&request, true),
                visibility,
            },
        )
        .expect_err("absence evidence must reject a still-visible file after delete");

        assert_eq!(
            error.message(),
            "media upload delete absence evidence must show storage file absence"
        );
    }

    #[tokio::test]
    async fn delete_media_upload_preserves_file_when_asset_delete_errors() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-upload-delete-{}", Uuid::new_v4()));
        let request = valid_delete_request();
        let full_path = storage_root.join(&request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        fs::write(&full_path, b"still-visible").expect("existing media file should be created");
        let pool = sqlx::postgres::PgPoolOptions::new()
            .acquire_timeout(Duration::from_millis(100))
            .connect_lazy("postgresql://blackbox:blackbox@127.0.0.1:1/blackbox")
            .expect("lazy postgres pool should be constructible");

        let error = delete_media_upload(&pool, &storage_root, &request)
            .await
            .expect_err("database delete should fail before file deletion starts");

        assert!(error.message().contains("Media asset operation failed"));
        assert!(
            full_path.exists(),
            "a failed DB delete must not remove the file first and leave visible MediaAsset metadata orphaned"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn delete_media_upload_preserves_file_when_asset_delete_misses() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-delete-miss-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let full_path = storage_root.join(&request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        fs::write(&full_path, b"still-visible").expect("existing media file should be created");

        let response = materialize_media_upload_delete_after_asset_response(
            &storage_root,
            &request,
            MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: false,
            },
        )
        .expect("asset delete miss should not fail file deletion");

        assert_eq!(response.asset.asset_id, request.asset_id);
        assert!(!response.asset.asset_deleted);
        assert!(!response.file_deleted);
        assert!(
            full_path.exists(),
            "a DB delete miss must not remove a same-user storage_path that may belong to another visible asset"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn delete_media_upload_rejects_mismatched_asset_delete_response_before_file_delete() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-delete-response-mismatch-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        fs::write(&full_path, b"must-survive-mismatched-response")
            .expect("existing media file should be created");

        let error = materialize_media_upload_delete_after_asset_response(
            &storage_root,
            &request,
            MediaAssetDeleteResponseContract {
                asset_id: Uuid::new_v4(),
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
        )
        .expect_err("mismatched asset delete response must fail before file deletion");

        assert_eq!(
            error.message(),
            "media asset delete response must match media upload delete request"
        );
        assert!(
            full_path.exists(),
            "a mismatched asset-delete response must not authorize deleting the requested storage file"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn delete_media_upload_reports_visible_target_after_asset_delete() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-upload-delete-visible-after-asset-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(&full_path).expect("directory at media path should be created");

        let error = materialize_media_upload_delete_after_asset_response(
            &storage_root,
            &request,
            MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
        )
        .expect_err("visible non-file target after asset delete must not be treated as a successful file delete");

        assert!(
            error
                .message()
                .contains("media file still exists after asset delete")
        );
        assert!(
            full_path.is_dir(),
            "incomplete file delete after asset removal must leave the visible non-file target for explicit cleanup instead of reporting success"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn generated_image_link_failure_rollback_requires_asset_and_file_deletion() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-image-link-rollback-incomplete-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let response = super::MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: false,
            },
            file_deleted: false,
        };

        let error = ensure_generated_image_link_failure_rollback_completed(
            &storage_root,
            &request,
            &response,
        )
        .expect_err("generated-image rollback must not accept an asset delete miss");

        assert_eq!(
            error.message(),
            "generated-image link rollback must delete the just-created media asset and file"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn generated_image_link_failure_rollback_allows_already_absent_file_after_asset_delete() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-image-link-rollback-absent-file-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let response = super::MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
            file_deleted: false,
        };

        ensure_generated_image_link_failure_rollback_completed(&storage_root, &request, &response)
            .expect(
                "missing file plus deleted asset should be a complete generated-image rollback",
            );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn generated_image_link_failure_rollback_rejects_visible_file_even_when_reported_deleted() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-image-link-rollback-visible-file-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let full_path = storage_path_under(&storage_root, &request.storage_path);
        fs::create_dir_all(full_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        fs::write(&full_path, b"must-not-trust-delete-flag")
            .expect("visible media file should be created");
        let response = super::MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
            file_deleted: true,
        };

        let error = ensure_generated_image_link_failure_rollback_completed(
            &storage_root,
            &request,
            &response,
        )
        .expect_err(
            "generated-image rollback must prove disk absence even when file_deleted is true",
        );

        assert_eq!(
            error.message(),
            "generated-image link rollback must delete the just-created media asset and file"
        );
        assert!(
            full_path.exists(),
            "rollback completion verification must not hide a still-visible media file"
        );
        remove_temp_storage_root(&storage_root);
    }

    #[test]
    fn generated_image_link_failure_rollback_rejects_mismatched_delete_identity() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-image-link-rollback-mismatched-delete-{}",
            Uuid::new_v4()
        ));
        let request = valid_delete_request();
        let response = super::MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: Uuid::new_v4(),
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
            file_deleted: false,
        };

        let error = ensure_generated_image_link_failure_rollback_completed(
            &storage_root,
            &request,
            &response,
        )
        .expect_err("generated-image rollback must not trust a mismatched delete response");

        assert_eq!(
            error.message(),
            "generated-image link rollback must delete the just-created media asset and file"
        );
        remove_temp_storage_root(&storage_root);
    }
}
