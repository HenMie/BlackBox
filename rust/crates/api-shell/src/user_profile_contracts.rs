use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UserProfileCreateContract {
    pub username: String,
    pub avatar_url: Option<String>,
    pub persona: Option<String>,
    pub signature: Option<String>,
    pub birthday: Option<NaiveDate>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UserProfileResponseContract {
    pub id: Uuid,
    pub created_at: String,
    pub updated_at: String,
    pub username: String,
    pub avatar_url: Option<String>,
    pub persona: Option<String>,
    pub signature: Option<String>,
    pub birthday: Option<NaiveDate>,
    pub is_default: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UserProfileConstraintsContract {
    pub username_min_length: u32,
    pub username_max_length: u32,
    pub signature_max_length: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UserProfileDeleteGuardContracts {
    pub default_profile: String,
    pub last_profile: String,
    pub bound_conversation: String,
    pub not_found: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct UserProfileContracts {
    pub create_request: UserProfileCreateContract,
    pub update_clear_optional_fields_request: Value,
    pub list_response: Vec<UserProfileResponseContract>,
    pub detail_response: UserProfileResponseContract,
    pub set_default_response: UserProfileResponseContract,
    pub constraints: UserProfileConstraintsContract,
    pub delete_guards: UserProfileDeleteGuardContracts,
    pub stop_line: String,
}

pub fn user_profile_contracts() -> UserProfileContracts {
    let primary = UserProfileResponseContract {
        id: Uuid::parse_str("00000000-0000-0000-0000-000000000501").expect("valid fixture uuid"),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        username: "小夏".to_string(),
        avatar_url: Some("/uploads/profiles/xia.png".to_string()),
        persona: Some("温暖、可靠、喜欢夜间散步".to_string()),
        signature: Some("今天也要好好聊天".to_string()),
        birthday: Some(NaiveDate::from_ymd_opt(1998, 6, 1).expect("valid fixture date")),
        is_default: true,
    };
    let secondary = UserProfileResponseContract {
        id: Uuid::parse_str("00000000-0000-0000-0000-000000000502").expect("valid fixture uuid"),
        created_at: "2026-01-02T00:00:00Z".to_string(),
        updated_at: "2026-01-02T00:00:00Z".to_string(),
        username: "旅行模式".to_string(),
        avatar_url: None,
        persona: None,
        signature: None,
        birthday: None,
        is_default: false,
    };

    UserProfileContracts {
        create_request: UserProfileCreateContract {
            username: "小夏".to_string(),
            avatar_url: Some("/uploads/profiles/xia.png".to_string()),
            persona: Some("温暖、可靠、喜欢夜间散步".to_string()),
            signature: Some("今天也要好好聊天".to_string()),
            birthday: Some(NaiveDate::from_ymd_opt(1998, 6, 1).expect("valid fixture date")),
        },
        update_clear_optional_fields_request: json!({
            "avatar_url": null,
            "persona": null,
            "signature": null,
            "birthday": null
        }),
        list_response: vec![primary.clone(), secondary.clone()],
        detail_response: primary,
        set_default_response: UserProfileResponseContract {
            is_default: true,
            ..secondary
        },
        constraints: UserProfileConstraintsContract {
            username_min_length: 1,
            username_max_length: 100,
            signature_max_length: 500,
        },
        delete_guards: UserProfileDeleteGuardContracts {
            default_profile: "Cannot delete the default profile".to_string(),
            last_profile: "Cannot delete the last profile".to_string(),
            bound_conversation: "Cannot delete a profile bound to conversations".to_string(),
            not_found: "User profile not found".to_string(),
        },
        stop_line: "User-profile contracts document the Rust-owned route-family with no mounted Python user-profile rollback target: they do not prove broad /api cutover, non-user-profile Python router retirement, conversations/profile-binding semantics outside this route family, storage/artifact handoff, runtime/scheduler handoff, approval/review closure, or Python retirement.".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{UserProfileContracts, user_profile_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn user_profile_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("user_profile_contracts.json"))
            .expect("fixture should exist");
        let contracts: UserProfileContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(user_profile_contracts(), contracts);
    }

    #[test]
    fn user_profile_contracts_lock_constraints_and_delete_guards() {
        let contracts = user_profile_contracts();
        assert_eq!(contracts.constraints.username_min_length, 1);
        assert_eq!(contracts.constraints.username_max_length, 100);
        assert_eq!(contracts.constraints.signature_max_length, 500);
        assert_eq!(
            contracts.delete_guards.bound_conversation,
            "Cannot delete a profile bound to conversations"
        );
    }

    #[test]
    fn user_profile_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("user_profile_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "user profile contracts should stay object-shaped"
        );
    }
}
