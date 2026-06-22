use chrono::{TimeZone, Utc};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use uuid::Uuid;

use crate::media_asset::{MediaAssetCreateResponseContract, MediaAssetDeleteResponseContract};
use crate::restore_archive::restore_artifact_summary_ref_shape_ready;
use crate::{
    GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE,
    GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE,
    GeneratedImageRollbackVisibilityPrepareRequest,
    GeneratedImageRollbackVisibilityPrepareResponseContract,
    GeneratedImageUploadLinkVisibilityEvidenceContract,
    GeneratedImageUploadLinkVisibilityEvidenceRequest, GeneratedImageUploadMessageMediaLinkRequest,
    GeneratedImageUploadMessageMediaLinkResponseContract,
    MEDIA_UPLOAD_DELETE_ABSENCE_EVIDENCE_STOP_LINE,
    MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE, MediaFileVisibilityResponseContract,
    MediaUploadCreateRequest, MediaUploadCreateResponseContract,
    MediaUploadDeleteAbsenceEvidenceContract, MediaUploadDeleteAbsenceEvidenceRequest,
    MediaUploadDeleteRequest, MediaUploadDeleteResponseContract, MediaUploadError,
    MediaUploadWriteVisibilityEvidenceContract, MediaUploadWriteVisibilityEvidenceRequest,
    MessageMediaLinkResponseContract, UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
    UploadMediaGeneratedImageCleanupEvidenceContract,
    UploadMediaGeneratedImageCleanupEvidenceRequest,
    materialize_generated_image_rollback_visibility_prepare,
    materialize_generated_image_upload_link_visibility_evidence,
    materialize_media_upload_delete_absence_evidence,
    materialize_media_upload_write_visibility_evidence,
    materialize_upload_media_generated_image_cleanup_evidence,
    validate_media_upload_delete_request,
};

pub const MEDIA_GENERATED_IMAGE_STORAGE_READINESS_STOP_LINE: &str = "Media/generated-image storage readiness is Rust materialized current evidence only: it binds Rust public media route ownership for list/upload/file-serving/delete, media upload write/discover visibility, media upload delete absence evidence, generated-image upload plus MessageMedia link visibility, upload_media_generated_image cleanup-matrix evidence, rollback delete-shape prep, and current storage blocker refs, but it does not transfer generated-image runtime ownership, prove old Python generated-image stop-writing, prove old cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, flip route-owner manifest storage ownership, approve external storage sign-off, prove rollback discoverability after real handoff, broaden /api, complete Phase 5, or retire Python.";

const REQUIRED_MEDIA_GENERATED_IMAGE_DOMAINS: [&str; 2] =
    ["media_upload", "upload_media_generated_image"];

const MEDIA_GENERATED_IMAGE_STORAGE_NON_CLAIMS: [&str; 11] = [
    "It does not transfer generated-image runtime ownership.",
    "It does not prove old Python generated-image stop-writing.",
    "It does not prove old Python cleanup disablement.",
    "It does not prove cleanup handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage approval or sign-off.",
    "It does not prove rollback discoverability after real handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MediaGeneratedImageStorageReadinessMaterializeRequest {
    #[serde(default)]
    pub media_upload_evidence: Option<MediaUploadWriteVisibilityEvidenceContract>,
    #[serde(default)]
    pub media_upload_delete_absence_evidence: Option<MediaUploadDeleteAbsenceEvidenceContract>,
    #[serde(default)]
    pub generated_image_evidence: Option<GeneratedImageUploadLinkVisibilityEvidenceContract>,
    #[serde(default)]
    pub cleanup_evidence: Option<UploadMediaGeneratedImageCleanupEvidenceContract>,
    #[serde(default)]
    pub rollback_prepare: Option<GeneratedImageRollbackVisibilityPrepareResponseContract>,
    #[serde(default)]
    pub media_upload_ref: String,
    #[serde(default)]
    pub media_storage_path_ref: String,
    #[serde(default)]
    pub media_asset_ref: String,
    #[serde(default)]
    pub message_media_ref: String,
    #[serde(default)]
    pub public_media_route_ref: String,
    #[serde(default)]
    pub cleanup_handoff_current_ref: String,
    #[serde(default)]
    pub storage_artifact_handoff_current_ref: String,
    #[serde(default)]
    pub storage_artifact_blocker_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaGeneratedImageStorageReadinessChecks {
    pub media_upload_evidence_ready: bool,
    pub media_upload_delete_absence_evidence_ready: bool,
    pub generated_image_evidence_ready: bool,
    pub cleanup_evidence_ready: bool,
    pub rollback_prepare_ready: bool,
    pub rollback_targets_generated_image_artifact: bool,
    pub media_generated_image_refs_bound: bool,
    pub cleanup_and_storage_blocker_refs_bound: bool,
    pub old_owner_stop_writing_still_open: bool,
    pub cleanup_handoff_still_blocked: bool,
    pub storage_artifact_handoff_still_blocked: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaGeneratedImageStorageReadinessStopLine {
    pub media_generated_image_storage_readiness_truth_ready: bool,
    pub media_generated_image_storage_packet_ready: bool,
    pub media_upload_write_discover_ready: bool,
    pub media_upload_delete_absence_ready: bool,
    pub generated_image_write_link_discover_ready: bool,
    pub upload_media_generated_image_cleanup_evidence_ready: bool,
    pub generated_image_rollback_visibility_prepare_ready: bool,
    pub generated_image_runtime_owner_ready: bool,
    pub public_media_route_owner_ready: bool,
    pub old_python_media_generated_image_stop_writing_ready: bool,
    pub old_python_cleanup_disabled_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub phase5_decommission_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MediaGeneratedImageStorageReadinessSummary {
    pub summary_kind: String,
    pub media_upload_evidence: Option<MediaUploadWriteVisibilityEvidenceContract>,
    pub media_upload_delete_absence_evidence: Option<MediaUploadDeleteAbsenceEvidenceContract>,
    pub generated_image_evidence: Option<GeneratedImageUploadLinkVisibilityEvidenceContract>,
    pub cleanup_evidence: Option<UploadMediaGeneratedImageCleanupEvidenceContract>,
    pub rollback_prepare: Option<GeneratedImageRollbackVisibilityPrepareResponseContract>,
    pub required_media_generated_image_domains: Vec<String>,
    pub checks: MediaGeneratedImageStorageReadinessChecks,
    pub non_claims: Vec<String>,
    pub stop_line: MediaGeneratedImageStorageReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn media_generated_image_storage_required_domains() -> Vec<String> {
    REQUIRED_MEDIA_GENERATED_IMAGE_DOMAINS
        .iter()
        .map(|domain| (*domain).to_string())
        .collect()
}

pub fn media_generated_image_storage_non_claims() -> Vec<String> {
    MEDIA_GENERATED_IMAGE_STORAGE_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn has_material_evidence(value: &str) -> bool {
    has_evidence(value) && has_identity_material(value)
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    MEDIA_GENERATED_IMAGE_STORAGE_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn media_upload_evidence_ready(
    evidence: Option<&MediaUploadWriteVisibilityEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    has_material_evidence(&evidence.storage_path)
        && has_material_evidence(&evidence.content_checksum)
        && evidence.bytes_written > 0
        && evidence.visible_byte_size == evidence.bytes_written as u64
        && evidence.write_response_matches_upload
        && evidence.visibility_matches_write
        && evidence.rust_write_evidence_ready
        && evidence.rust_discover_or_serve_evidence_ready
        && evidence.same_artifact_checked
        && evidence.stop_line == MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE
}

fn media_upload_delete_absence_evidence_ready(
    evidence: Option<&MediaUploadDeleteAbsenceEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    has_material_evidence(&evidence.storage_path)
        && evidence.asset_deleted
        && evidence.visibility_absent
        && evidence.delete_response_matches_request
        && evidence.same_artifact_checked
        && evidence.rust_delete_absence_evidence_ready
        && evidence.stop_line == MEDIA_UPLOAD_DELETE_ABSENCE_EVIDENCE_STOP_LINE
}

fn generated_image_evidence_ready(
    evidence: Option<&GeneratedImageUploadLinkVisibilityEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    has_material_evidence(&evidence.storage_path)
        && has_material_evidence(&evidence.content_checksum)
        && !evidence.media_asset_id.is_nil()
        && !evidence.message_media_id.is_nil()
        && !evidence.message_id.is_nil()
        && evidence.bytes_written > 0
        && evidence.visible_byte_size == evidence.bytes_written as u64
        && evidence.upload_response_matches_request
        && evidence.link_targets_created_asset
        && evidence.visibility_matches_write
        && evidence.rust_generated_image_write_evidence_ready
        && evidence.rust_message_media_link_evidence_ready
        && evidence.rust_discover_or_serve_evidence_ready
        && evidence.same_artifact_checked
        && evidence.stop_line == GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE
}

fn delete_absence_binds_media_upload_evidence(
    media: Option<&MediaUploadWriteVisibilityEvidenceContract>,
    delete: Option<&MediaUploadDeleteAbsenceEvidenceContract>,
) -> bool {
    let Some(media) = media else {
        return false;
    };
    let Some(delete) = delete else {
        return false;
    };

    delete.storage_path == media.storage_path
}

fn partial_artifact_evidence_is_readiness_only(
    cleanup: &UploadMediaGeneratedImageCleanupEvidenceContract,
) -> bool {
    cleanup.partial_observation.observation.artifact_class == "upload_media_generated_image"
        && has_material_evidence(
            &cleanup
                .partial_observation
                .observation
                .rust_write_evidence_ref,
        )
        && has_material_evidence(
            &cleanup
                .partial_observation
                .observation
                .rust_discover_or_serve_evidence_ref,
        )
        && cleanup
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref
            .is_empty()
        && cleanup.partial_observation.rust_write_ready
        && cleanup.partial_observation.rust_discover_or_serve_ready
        && !cleanup.partial_observation.old_owner_stop_writing_ready
        && !cleanup.partial_observation.cleanup_handoff_ready
}

fn cleanup_evidence_ready(
    evidence: Option<&UploadMediaGeneratedImageCleanupEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    evidence.media_upload_write_ready
        && evidence.media_upload_discover_or_serve_ready
        && evidence.generated_image_write_ready
        && evidence.generated_image_message_media_link_ready
        && evidence.generated_image_discover_or_serve_ready
        && !evidence.cleanup_handoff_ready
        && evidence.stop_line == UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE
        && partial_artifact_evidence_is_readiness_only(evidence)
}

fn rollback_prepare_ready(
    rollback: Option<&GeneratedImageRollbackVisibilityPrepareResponseContract>,
) -> bool {
    let Some(rollback) = rollback else {
        return false;
    };

    rollback.generated_image_upload_valid
        && rollback.link_preflight_valid
        && rollback.rollback_targets_just_created_asset
        && rollback.rollback_visibility_candidate_ready
        && validate_media_upload_delete_request(&rollback.rollback_delete_request).is_ok()
        && !rollback.rollback_delete_request.asset_id.is_nil()
        && has_material_evidence(&rollback.rollback_delete_request.storage_path)
        && rollback.stop_line == GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE
}

fn rollback_targets_generated_image_artifact(
    generated: Option<&GeneratedImageUploadLinkVisibilityEvidenceContract>,
    rollback: Option<&GeneratedImageRollbackVisibilityPrepareResponseContract>,
) -> bool {
    let Some(generated) = generated else {
        return false;
    };
    let Some(rollback) = rollback else {
        return false;
    };

    rollback.rollback_delete_request.asset_id == generated.media_asset_id
        && rollback.rollback_delete_request.storage_path == generated.storage_path
        && rollback.rollback_targets_just_created_asset
}

fn cleanup_binds_media_generated_image_evidence(
    media: Option<&MediaUploadWriteVisibilityEvidenceContract>,
    generated: Option<&GeneratedImageUploadLinkVisibilityEvidenceContract>,
    cleanup: Option<&UploadMediaGeneratedImageCleanupEvidenceContract>,
) -> bool {
    let Some(media) = media else {
        return false;
    };
    let Some(generated) = generated else {
        return false;
    };
    let Some(cleanup) = cleanup else {
        return false;
    };

    cleanup.media_upload_storage_path == media.storage_path
        && cleanup.media_upload_visible_byte_size == media.visible_byte_size
        && cleanup.generated_image_storage_path == generated.storage_path
        && cleanup.generated_image_media_asset_id == generated.media_asset_id
        && cleanup.generated_image_message_media_id == generated.message_media_id
        && cleanup.generated_image_message_id == generated.message_id
        && cleanup.generated_image_visible_byte_size == generated.visible_byte_size
        && cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref
            .contains(&media.storage_path)
        && cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref
            .contains(&media.content_checksum)
        && cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref
            .contains(&generated.storage_path)
        && cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref
            .contains(&generated.content_checksum)
        && cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref
            .contains(&generated.media_asset_id.to_string())
        && cleanup
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref
            .contains(&media.visible_byte_size.to_string())
        && cleanup
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref
            .contains(&generated.visible_byte_size.to_string())
}

fn old_owner_stop_writing_still_open(
    cleanup: Option<&UploadMediaGeneratedImageCleanupEvidenceContract>,
) -> bool {
    let Some(cleanup) = cleanup else {
        return true;
    };

    !cleanup.partial_observation.old_owner_stop_writing_ready
        && cleanup
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref
            .is_empty()
}

fn cleanup_handoff_still_blocked(
    cleanup: Option<&UploadMediaGeneratedImageCleanupEvidenceContract>,
) -> bool {
    let Some(cleanup) = cleanup else {
        return true;
    };

    !cleanup.cleanup_handoff_ready && !cleanup.partial_observation.cleanup_handoff_ready
}

fn png_bytes_with_dimensions(width: u32, height: u32) -> Vec<u8> {
    let mut content_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR".to_vec();
    content_bytes.extend_from_slice(&width.to_be_bytes());
    content_bytes.extend_from_slice(&height.to_be_bytes());
    content_bytes.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
    content_bytes
}

fn compute_sha256_hex(content_bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(content_bytes))
}

fn sample_user_id() -> Uuid {
    Uuid::parse_str("00000000-0000-0000-0000-000000000123").expect("sample UUID should parse")
}

fn current_media_upload_request() -> MediaUploadCreateRequest {
    let content_bytes = png_bytes_with_dimensions(1, 2);
    MediaUploadCreateRequest {
        user_id: sample_user_id(),
        filename: "photo.png".to_string(),
        storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png"
            .to_string(),
        mime_type: "image/png".to_string(),
        allowed_mime_prefixes: vec!["image/".to_string()],
        file_size: content_bytes.len() as i64,
        checksum: compute_sha256_hex(&content_bytes),
        width: Some(1),
        height: Some(2),
        content_bytes,
    }
}

fn current_generated_image_upload_link_request() -> GeneratedImageUploadMessageMediaLinkRequest {
    let content_bytes = png_bytes_with_dimensions(1, 2);
    GeneratedImageUploadMessageMediaLinkRequest {
        upload: MediaUploadCreateRequest {
            user_id: sample_user_id(),
            filename: "generated_abcdef12.png".to_string(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png"
                .to_string(),
            mime_type: "image/png".to_string(),
            allowed_mime_prefixes: vec!["image/".to_string()],
            file_size: content_bytes.len() as i64,
            checksum: compute_sha256_hex(&content_bytes),
            width: Some(1),
            height: Some(2),
            content_bytes,
        },
        message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000789")
            .expect("sample UUID should parse"),
        display_order: 0,
    }
}

fn upload_response(
    request: &MediaUploadCreateRequest,
    asset_id: Uuid,
    created_second: u32,
) -> MediaUploadCreateResponseContract {
    MediaUploadCreateResponseContract {
        asset: MediaAssetCreateResponseContract {
            id: asset_id,
            user_id: request.user_id,
            filename: request.filename.clone(),
            storage_path: request.storage_path.clone(),
            mime_type: request.mime_type.clone(),
            file_size: request.file_size,
            checksum: request.checksum.clone(),
            width: request.width,
            height: request.height,
            created_at: Utc
                .with_ymd_and_hms(2026, 1, 1, 0, 0, created_second)
                .single()
                .expect("valid sample timestamp"),
        },
        bytes_written: request.content_bytes.len(),
        rollback_on_db_failure: true,
    }
}

fn visibility_response(request: &MediaUploadCreateRequest) -> MediaFileVisibilityResponseContract {
    MediaFileVisibilityResponseContract {
        storage_path: request.storage_path.clone(),
        exists: true,
        is_file: true,
        byte_size: Some(request.content_bytes.len() as u64),
    }
}

fn current_media_upload_delete_request() -> MediaUploadDeleteRequest {
    let request = current_media_upload_request();
    MediaUploadDeleteRequest {
        user_id: request.user_id,
        asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456")
            .expect("sample UUID should parse"),
        storage_path: request.storage_path,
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

fn generated_image_upload_link_response(
    request: &GeneratedImageUploadMessageMediaLinkRequest,
) -> GeneratedImageUploadMessageMediaLinkResponseContract {
    let upload = upload_response(
        &request.upload,
        Uuid::parse_str("00000000-0000-0000-0000-000000000777").expect("sample UUID should parse"),
        0,
    );
    let media_asset_id = upload.asset.id;
    GeneratedImageUploadMessageMediaLinkResponseContract {
        upload,
        link: MessageMediaLinkResponseContract {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                .expect("sample UUID should parse"),
            message_id: request.message_id,
            media_asset_id,
            display_order: request.display_order,
            created_at: Utc
                .with_ymd_and_hms(2026, 1, 1, 0, 0, 1)
                .single()
                .expect("valid sample timestamp"),
        },
        rollback_on_link_failure: true,
        owner_boundary: "rust candidate-write below Python-owned generated-image runtime"
            .to_string(),
        stop_line: crate::GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE.to_string(),
    }
}

pub fn current_media_upload_write_visibility_evidence()
-> Result<MediaUploadWriteVisibilityEvidenceContract, MediaUploadError> {
    let request = current_media_upload_request();
    materialize_media_upload_write_visibility_evidence(&MediaUploadWriteVisibilityEvidenceRequest {
        upload: request.clone(),
        upload_response: upload_response(
            &request,
            Uuid::parse_str("00000000-0000-0000-0000-000000000456")
                .expect("sample UUID should parse"),
            0,
        ),
        visibility: visibility_response(&request),
    })
}

pub fn current_media_upload_delete_absence_evidence()
-> Result<MediaUploadDeleteAbsenceEvidenceContract, MediaUploadError> {
    let request = current_media_upload_delete_request();
    materialize_media_upload_delete_absence_evidence(&MediaUploadDeleteAbsenceEvidenceRequest {
        delete_request: request.clone(),
        delete_response: MediaUploadDeleteResponseContract {
            asset: MediaAssetDeleteResponseContract {
                asset_id: request.asset_id,
                storage_path: request.storage_path.clone(),
                asset_deleted: true,
            },
            file_deleted: true,
        },
        visibility: absent_visibility_response(&request),
    })
}

pub fn current_generated_image_upload_link_visibility_evidence()
-> Result<GeneratedImageUploadLinkVisibilityEvidenceContract, MediaUploadError> {
    let request = current_generated_image_upload_link_request();
    materialize_generated_image_upload_link_visibility_evidence(
        &GeneratedImageUploadLinkVisibilityEvidenceRequest {
            upload_link: request.clone(),
            upload_link_response: generated_image_upload_link_response(&request),
            visibility: visibility_response(&request.upload),
        },
    )
}

pub fn current_upload_media_generated_image_cleanup_evidence()
-> Result<UploadMediaGeneratedImageCleanupEvidenceContract, MediaUploadError> {
    materialize_upload_media_generated_image_cleanup_evidence(
        &UploadMediaGeneratedImageCleanupEvidenceRequest {
            media_upload_evidence: current_media_upload_write_visibility_evidence()?,
            generated_image_evidence: current_generated_image_upload_link_visibility_evidence()?,
        },
    )
}

pub fn current_generated_image_rollback_visibility_prepare()
-> Result<GeneratedImageRollbackVisibilityPrepareResponseContract, MediaUploadError> {
    let request = current_generated_image_upload_link_request();
    materialize_generated_image_rollback_visibility_prepare(
        &GeneratedImageRollbackVisibilityPrepareRequest {
            upload: request.upload,
            created_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                .expect("sample UUID should parse"),
            message_id: request.message_id,
            display_order: request.display_order,
        },
    )
}

pub fn materialize_media_generated_image_storage_readiness_summary(
    request: MediaGeneratedImageStorageReadinessMaterializeRequest,
) -> MediaGeneratedImageStorageReadinessSummary {
    let non_claims = media_generated_image_storage_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let media = request.media_upload_evidence.as_ref();
    let delete_absence = request.media_upload_delete_absence_evidence.as_ref();
    let generated = request.generated_image_evidence.as_ref();
    let cleanup = request.cleanup_evidence.as_ref();
    let rollback = request.rollback_prepare.as_ref();

    let media_upload_evidence_ready = media_upload_evidence_ready(media) && nonclaims_preserved;
    let media_upload_delete_absence_evidence_ready =
        media_upload_delete_absence_evidence_ready(delete_absence)
            && delete_absence_binds_media_upload_evidence(media, delete_absence)
            && nonclaims_preserved;
    let generated_image_evidence_ready =
        generated_image_evidence_ready(generated) && nonclaims_preserved;
    let cleanup_evidence_ready = cleanup_evidence_ready(cleanup)
        && cleanup_binds_media_generated_image_evidence(media, generated, cleanup)
        && nonclaims_preserved;
    let rollback_targets_generated_image_artifact =
        rollback_targets_generated_image_artifact(generated, rollback) && nonclaims_preserved;
    let rollback_prepare_ready = rollback_prepare_ready(rollback)
        && rollback_targets_generated_image_artifact
        && nonclaims_preserved;
    let media_generated_image_refs_bound = has_material_evidence(&request.media_upload_ref)
        && has_material_evidence(&request.media_storage_path_ref)
        && has_material_evidence(&request.media_asset_ref)
        && has_material_evidence(&request.message_media_ref)
        && has_material_evidence(&request.public_media_route_ref)
        && nonclaims_preserved;
    let cleanup_and_storage_blocker_refs_bound =
        restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.storage_artifact_handoff_current_ref,
            )
            && restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)
            && nonclaims_preserved;
    let old_owner_stop_writing_still_open =
        old_owner_stop_writing_still_open(cleanup) && nonclaims_preserved;
    let cleanup_handoff_still_blocked =
        cleanup_handoff_still_blocked(cleanup) && nonclaims_preserved;
    let storage_artifact_handoff_still_blocked = cleanup_handoff_still_blocked
        && cleanup_and_storage_blocker_refs_bound
        && nonclaims_preserved;
    let media_generated_image_storage_packet_ready = media_upload_evidence_ready
        && media_upload_delete_absence_evidence_ready
        && generated_image_evidence_ready
        && cleanup_evidence_ready
        && rollback_prepare_ready
        && media_generated_image_refs_bound
        && cleanup_and_storage_blocker_refs_bound
        && old_owner_stop_writing_still_open
        && cleanup_handoff_still_blocked
        && storage_artifact_handoff_still_blocked
        && nonclaims_preserved;

    let conclusion = if media_generated_image_storage_packet_ready {
        "Media/generated-image storage readiness is Rust-bound as current media route/storage evidence: Rust public media route ownership for list/upload/file-serving/delete, media upload write/discover, media upload delete absence, generated-image upload plus MessageMedia link visibility, cleanup-matrix evidence, rollback delete-shape prep, and storage blocker refs are current, while generated-image runtime ownership, old Python generated-image stop-writing, old cleaner disablement, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, external sign-off, rollback after real handoff, broad /api cutover, Phase 5 decommission, and Python retirement remain false."
    } else {
        "Media/generated-image storage readiness is pending current media/generated-image write/delete evidence, rollback prep, storage refs, or non-claim preservation; no media/generated-image storage authority transfer is claimed."
    };

    MediaGeneratedImageStorageReadinessSummary {
        summary_kind: "media_generated_image_storage_readiness".to_string(),
        media_upload_evidence: request.media_upload_evidence,
        media_upload_delete_absence_evidence: request.media_upload_delete_absence_evidence,
        generated_image_evidence: request.generated_image_evidence,
        cleanup_evidence: request.cleanup_evidence,
        rollback_prepare: request.rollback_prepare,
        required_media_generated_image_domains: media_generated_image_storage_required_domains(),
        checks: MediaGeneratedImageStorageReadinessChecks {
            media_upload_evidence_ready,
            media_upload_delete_absence_evidence_ready,
            generated_image_evidence_ready,
            cleanup_evidence_ready,
            rollback_prepare_ready,
            rollback_targets_generated_image_artifact,
            media_generated_image_refs_bound,
            cleanup_and_storage_blocker_refs_bound,
            old_owner_stop_writing_still_open,
            cleanup_handoff_still_blocked,
            storage_artifact_handoff_still_blocked,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: MediaGeneratedImageStorageReadinessStopLine {
            media_generated_image_storage_readiness_truth_ready: true,
            media_generated_image_storage_packet_ready,
            media_upload_write_discover_ready: media_upload_evidence_ready,
            media_upload_delete_absence_ready: media_upload_delete_absence_evidence_ready,
            generated_image_write_link_discover_ready: generated_image_evidence_ready,
            upload_media_generated_image_cleanup_evidence_ready: cleanup_evidence_ready,
            generated_image_rollback_visibility_prepare_ready: rollback_prepare_ready,
            generated_image_runtime_owner_ready: false,
            public_media_route_owner_ready: media_generated_image_refs_bound,
            old_python_media_generated_image_stop_writing_ready: false,
            old_python_cleanup_disabled_ready: false,
            cleanup_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            external_storage_signoff_verdict_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            phase5_decommission_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Media/generated-image storage readiness includes current Rust public media route ownership but remains below generated-image runtime ownership, old Python generated-image stop-writing, old cleanup disablement, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, external sign-off, broad /api, Phase 5 decommission, and Python retirement authority".to_string(),
        materializer_stop_line: MEDIA_GENERATED_IMAGE_STORAGE_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEDIA_GENERATED_IMAGE_STORAGE_READINESS_STOP_LINE,
        MediaGeneratedImageStorageReadinessMaterializeRequest,
        current_generated_image_rollback_visibility_prepare,
        current_generated_image_upload_link_visibility_evidence,
        current_media_upload_delete_absence_evidence,
        current_media_upload_write_visibility_evidence,
        current_upload_media_generated_image_cleanup_evidence,
        materialize_media_generated_image_storage_readiness_summary,
    };

    fn current_request() -> MediaGeneratedImageStorageReadinessMaterializeRequest {
        MediaGeneratedImageStorageReadinessMaterializeRequest {
            media_upload_evidence: Some(
                current_media_upload_write_visibility_evidence()
                    .expect("media upload evidence should materialize"),
            ),
            media_upload_delete_absence_evidence: Some(
                current_media_upload_delete_absence_evidence()
                    .expect("media upload delete absence evidence should materialize"),
            ),
            generated_image_evidence: Some(
                current_generated_image_upload_link_visibility_evidence()
                    .expect("generated-image evidence should materialize"),
            ),
            cleanup_evidence: Some(
                current_upload_media_generated_image_cleanup_evidence()
                    .expect("cleanup evidence should materialize"),
            ),
            rollback_prepare: Some(
                current_generated_image_rollback_visibility_prepare()
                    .expect("rollback prep should materialize"),
            ),
            media_upload_ref: "rust/crates/api-shell/src/media_upload.rs".to_string(),
            media_storage_path_ref: "rust/crates/api-shell/src/media_storage_path.rs".to_string(),
            media_asset_ref: "rust/crates/api-shell/src/media_asset.rs".to_string(),
            message_media_ref: "rust/crates/api-shell/src/message_media.rs".to_string(),
            public_media_route_ref: "rust/crates/api-shell/src/public_api/media.rs".to_string(),
            cleanup_handoff_current_ref: ".omx/artifacts/cleanup-handoff-current/summary.json"
                .to_string(),
            storage_artifact_handoff_current_ref:
                ".omx/artifacts/storage-artifact-handoff-current/summary.json".to_string(),
            storage_artifact_blocker_ref: ".omx/artifacts/storage-artifact-blocker/summary.json"
                .to_string(),
        }
    }

    #[test]
    fn materializes_current_media_generated_image_storage_readiness_without_handoff_claims() {
        let summary =
            materialize_media_generated_image_storage_readiness_summary(current_request());

        assert_eq!(
            summary.summary_kind,
            "media_generated_image_storage_readiness"
        );
        assert_eq!(summary.required_media_generated_image_domains.len(), 2);
        assert!(summary.checks.media_upload_evidence_ready);
        assert!(summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(summary.checks.cleanup_evidence_ready);
        assert!(summary.checks.rollback_prepare_ready);
        assert!(summary.checks.rollback_targets_generated_image_artifact);
        assert!(summary.checks.media_generated_image_refs_bound);
        assert!(summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.checks.storage_artifact_handoff_still_blocked);
        assert!(summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(summary.stop_line.media_upload_write_discover_ready);
        assert!(summary.stop_line.media_upload_delete_absence_ready);
        assert!(summary.stop_line.generated_image_write_link_discover_ready);
        assert!(
            summary
                .stop_line
                .upload_media_generated_image_cleanup_evidence_ready
        );
        assert!(
            summary
                .stop_line
                .generated_image_rollback_visibility_prepare_ready
        );
        assert!(!summary.stop_line.generated_image_runtime_owner_ready);
        assert!(summary.stop_line.public_media_route_owner_ready);
        assert!(
            !summary
                .stop_line
                .old_python_media_generated_image_stop_writing_ready
        );
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            MEDIA_GENERATED_IMAGE_STORAGE_READINESS_STOP_LINE
        );
        assert!(
            summary
                .conclusion
                .contains("Rust-bound as current media route/storage evidence")
        );
    }

    #[test]
    fn missing_refs_keep_packet_pending_without_handoff_claims() {
        let summary = materialize_media_generated_image_storage_readiness_summary(
            MediaGeneratedImageStorageReadinessMaterializeRequest {
                media_upload_evidence: Some(
                    current_media_upload_write_visibility_evidence()
                        .expect("media upload evidence should materialize"),
                ),
                media_upload_delete_absence_evidence: Some(
                    current_media_upload_delete_absence_evidence()
                        .expect("media upload delete absence evidence should materialize"),
                ),
                generated_image_evidence: Some(
                    current_generated_image_upload_link_visibility_evidence()
                        .expect("generated-image evidence should materialize"),
                ),
                cleanup_evidence: Some(
                    current_upload_media_generated_image_cleanup_evidence()
                        .expect("cleanup evidence should materialize"),
                ),
                rollback_prepare: Some(
                    current_generated_image_rollback_visibility_prepare()
                        .expect("rollback prep should materialize"),
                ),
                media_upload_ref: String::new(),
                media_storage_path_ref: String::new(),
                media_asset_ref: String::new(),
                message_media_ref: String::new(),
                public_media_route_ref: String::new(),
                cleanup_handoff_current_ref: String::new(),
                storage_artifact_handoff_current_ref: String::new(),
                storage_artifact_blocker_ref: String::new(),
            },
        );

        assert!(summary.checks.media_upload_evidence_ready);
        assert!(summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(summary.checks.cleanup_evidence_ready);
        assert!(summary.checks.rollback_prepare_ready);
        assert!(!summary.checks.media_generated_image_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_media_delete_absence_evidence_that_targets_different_upload_artifact() {
        let mut request = current_request();
        request
            .media_upload_delete_absence_evidence
            .as_mut()
            .expect("media upload delete absence evidence should be present")
            .storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/other-delete.png".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(summary.checks.media_upload_evidence_ready);
        assert!(!summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(summary.checks.cleanup_evidence_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.media_upload_delete_absence_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_media_delete_absence_evidence_with_stale_handoff_stop_line() {
        let mut request = current_request();
        request
            .media_upload_delete_absence_evidence
            .as_mut()
            .expect("media upload delete absence evidence should be present")
            .stop_line = "media upload delete handoff complete".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(summary.checks.media_upload_evidence_ready);
        assert!(!summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.media_upload_delete_absence_ready);
        assert!(summary.stop_line.public_media_route_owner_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_drift_into_cleanup_or_old_owner_claims() {
        let mut request = current_request();
        let cleanup = request
            .cleanup_evidence
            .as_mut()
            .expect("cleanup evidence should be present");
        cleanup.cleanup_handoff_ready = true;
        cleanup.partial_observation.cleanup_handoff_ready = true;
        cleanup.partial_observation.old_owner_stop_writing_ready = true;
        cleanup
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref = "python-media-stop-writing-proof".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(!summary.checks.cleanup_evidence_ready);
        assert!(!summary.checks.old_owner_stop_writing_still_open);
        assert!(!summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_generated_image_without_message_media_link_evidence() {
        let mut request = current_request();
        request
            .generated_image_evidence
            .as_mut()
            .expect("generated-image evidence should be present")
            .rust_message_media_link_evidence_ready = false;

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(!summary.checks.generated_image_evidence_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_cleanup_evidence_that_targets_different_media_or_generated_artifact() {
        let mut request = current_request();
        let cleanup = request
            .cleanup_evidence
            .as_mut()
            .expect("cleanup evidence should be present");
        cleanup.media_upload_storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/other-media.png".to_string();
        cleanup.generated_image_media_asset_id =
            uuid::Uuid::parse_str("00000000-0000-0000-0000-000000000999")
                .expect("uuid should parse");

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(!summary.checks.cleanup_evidence_ready);
        assert!(summary.checks.media_upload_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_rollback_prepare_that_targets_a_different_artifact() {
        let mut request = current_request();
        request
            .rollback_prepare
            .as_mut()
            .expect("rollback prep should be present")
            .rollback_delete_request
            .storage_path =
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/other.png".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(!summary.checks.rollback_targets_generated_image_artifact);
        assert!(!summary.checks.rollback_prepare_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_rollback_prepare_with_tampered_delete_identity() {
        let mut request = current_request();
        request
            .rollback_prepare
            .as_mut()
            .expect("rollback prep should be present")
            .rollback_delete_request
            .user_id = uuid::Uuid::nil();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(summary.checks.rollback_targets_generated_image_artifact);
        assert!(!summary.checks.rollback_prepare_ready);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_separator_only_media_generated_image_refs_as_hollow_evidence() {
        let mut request = current_request();
        request
            .media_upload_evidence
            .as_mut()
            .expect("media upload evidence should be present")
            .storage_path = "///---".to_string();
        request
            .generated_image_evidence
            .as_mut()
            .expect("generated-image evidence should be present")
            .storage_path = ":::/".to_string();
        let cleanup = request
            .cleanup_evidence
            .as_mut()
            .expect("cleanup evidence should be present");
        cleanup
            .partial_observation
            .observation
            .rust_write_evidence_ref = ":::/---".to_string();
        cleanup
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref = "///---".to_string();
        request
            .rollback_prepare
            .as_mut()
            .expect("rollback prep should be present")
            .rollback_delete_request
            .storage_path = "---///".to_string();
        request.media_upload_ref = "///".to_string();
        request.media_storage_path_ref = "::".to_string();
        request.media_asset_ref = "---".to_string();
        request.message_media_ref = "   /  ".to_string();
        request.public_media_route_ref = "...".to_string();
        request.cleanup_handoff_current_ref = "---".to_string();
        request.storage_artifact_handoff_current_ref = "///".to_string();
        request.storage_artifact_blocker_ref = "   :   ".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(!summary.checks.media_upload_evidence_ready);
        assert!(!summary.checks.generated_image_evidence_ready);
        assert!(!summary.checks.cleanup_evidence_ready);
        assert!(!summary.checks.rollback_prepare_ready);
        assert!(!summary.checks.media_generated_image_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_docs_path_cleanup_storage_blocker_refs_as_media_evidence() {
        let mut request = current_request();
        request.cleanup_handoff_current_ref =
            "docs/backend-rust/cleanup-handoff-current.md".to_string();
        request.storage_artifact_handoff_current_ref =
            "docs/backend-rust/storage-artifact-handoff-current.md".to_string();
        request.storage_artifact_blocker_ref =
            "docs/backend-rust/storage-artifact-blocker.md".to_string();

        let summary = materialize_media_generated_image_storage_readiness_summary(request);

        assert!(summary.checks.media_upload_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(summary.checks.cleanup_evidence_ready);
        assert!(summary.checks.rollback_prepare_ready);
        assert!(summary.checks.media_generated_image_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.checks.storage_artifact_handoff_still_blocked);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.generated_image_runtime_owner_ready);
        assert!(summary.stop_line.public_media_route_owner_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
