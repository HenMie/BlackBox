//! 用户推送通知(Bark 管道,三期)。
//!
//! 设计约束:
//! - 推送绝不阻断主流程:所有发送都是"尽力而为",失败仅打日志;
//!   挂点用 fire-and-forget(`tokio::spawn`)调用本模块的便捷函数。
//! - bark 配置自包含(本模块自己查 users 表),`AuthUser` 不携带 bark
//!   字段,避免波及全仓 31 处构造点。
//! - 安全校验对齐 provider 端点探测纪律:仅 https、拒绝 localhost /
//!   私网目标,防止服务端被当作 SSRF 探针。
//! - 后续购入 APNs 证书:在此加 `send_apns` 分支与 users.device_token
//!   列即可,调用方(事件便捷函数)签名不变。

use std::time::Duration;

use chrono::NaiveDate;
use sqlx::{PgPool, Row};
use uuid::Uuid;

/// Bark 地址长度上限(与 auth 侧校验一致)。
pub(crate) const BARK_URL_MAX_LEN: usize = 500;

/// Hardened Bark client timeouts (connect + request).
pub const BARK_CONNECT_TIMEOUT: Duration = Duration::from_secs(10);
pub const BARK_REQUEST_TIMEOUT: Duration = Duration::from_secs(15);

/// Hardened Bark HTTP client builder: disables redirects (SSRF defense)
/// and enforces explicit connect + request timeouts.
pub fn bark_http_client_builder() -> reqwest::ClientBuilder {
    reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        .connect_timeout(BARK_CONNECT_TIMEOUT)
        .timeout(BARK_REQUEST_TIMEOUT)
}

pub fn build_bark_http_client() -> Result<reqwest::Client, reqwest::Error> {
    bark_http_client_builder().build()
}

pub(crate) async fn post_bark_push(
    client: &reqwest::Client,
    base: &str,
    device_key: &str,
    title: &str,
    body: &str,
    deep_link: Option<&str>,
) -> Result<reqwest::StatusCode, reqwest::Error> {
    let payload = bark_push_payload(device_key, title, body, deep_link);
    let response = client
        .post(format!("{base}/push"))
        .json(&payload)
        .send()
        .await?;
    Ok(response.status())
}

/// 点击通知跳回 BlackBox 设置页的 Deep Link（用于测试推送）。
pub(crate) const SETTINGS_DEEP_LINK: &str = "blackbox://settings";

/// 生成聊天回复推送的 Deep Link：`blackbox://chat/{conversation_id}`。
pub(crate) fn chat_deep_link(conversation_id: Uuid) -> String {
    format!("blackbox://chat/{conversation_id}")
}

/// 生成日记推送的 Deep Link：`blackbox://diary/{character_id}[/{YYYY-MM-DD}]`。
pub(crate) fn diary_deep_link(character_id: Uuid, target_date: Option<NaiveDate>) -> String {
    match target_date {
        Some(date) => format!("blackbox://diary/{character_id}/{date}"),
        None => format!("blackbox://diary/{character_id}"),
    }
}

/// 生成动态 / 动态回复推送的 Deep Link：
/// `blackbox://moments?character_id={character_id}[&moment_id={moment_id}]`。
pub(crate) fn moment_deep_link(character_id: Uuid, moment_id: Option<Uuid>) -> String {
    match moment_id {
        Some(moment_id) => {
            format!("blackbox://moments?character_id={character_id}&moment_id={moment_id}")
        }
        None => format!("blackbox://moments?character_id={character_id}"),
    }
}

/// 拆分并校验 bark_url:必须是 `https://host[:port]/<device_key>` 形式,
/// host 拒绝 localhost / 回环 / 私网段。返回 (base_url, device_key),
/// base_url 不带尾斜杠。纯函数,单测覆盖。
pub(crate) fn split_bark_url(url: &str) -> Result<(String, String), String> {
    let url = url.trim();
    if url.is_empty() || url.len() > BARK_URL_MAX_LEN {
        return Err("bark url must be 1-500 characters".to_string());
    }
    let parsed = reqwest::Url::parse(url).map_err(|_| "bark url is invalid".to_string())?;
    blackbox_provider_gateway::validate_custom_base_url(url)
        .map_err(|_| "bark url must use public HTTPS without embedded credentials".to_string())?;
    let host = parsed
        .host_str()
        .ok_or_else(|| "bark url has no host".to_string())?
        .trim_end_matches('.');
    let key = parsed.path().trim_start_matches('/').trim_end_matches('/');
    if key.is_empty()
        || key.contains('/')
        || parsed.query().is_some()
        || parsed.fragment().is_some()
    {
        return Err("bark url path must be a single device key".to_string());
    }
    if host.ends_with(".localhost") || host.ends_with(".local") {
        return Err("bark url must not target localhost or private networks".to_string());
    }
    if let Ok(std::net::IpAddr::V6(ip)) = host.trim_matches(['[', ']']).parse::<std::net::IpAddr>()
        && let Some(ip) = ip.to_ipv4_mapped()
    {
        blackbox_provider_gateway::validate_custom_base_url(&format!("https://{ip}"))
            .map_err(|_| "bark url must not target private networks".to_string())?;
    }
    Ok((parsed.origin().ascii_serialization(), key.to_string()))
}

/// POST {base}/push 的请求体(Bark 官方 JSON 接口)。
/// 当提供非空 `deep_link` 时写入 `"url"` 字段，点击 Bark 推送可直接唤起 BlackBox 对应页面。
pub(crate) fn bark_push_payload(
    device_key: &str,
    title: &str,
    body: &str,
    deep_link: Option<&str>,
) -> serde_json::Value {
    let mut payload = serde_json::json!({
        "device_key": device_key,
        "title": title,
        "body": body,
        "group": "BlackBox",
    });
    if let Some(url) = deep_link.map(str::trim).filter(|value| !value.is_empty())
        && let Some(object) = payload.as_object_mut()
    {
        object.insert(
            "url".to_string(),
            serde_json::Value::String(url.to_string()),
        );
    }
    payload
}

/// 正文摘录:去空白后取前 60 个字符(用户拍板:带伙伴名 + 前 60 字)。
pub(crate) fn excerpt(content: &str, limit: usize) -> String {
    let trimmed = content.trim();
    let chars: Vec<char> = trimmed.chars().collect();
    if chars.len() <= limit {
        trimmed.to_string()
    } else {
        chars[..limit].iter().collect()
    }
}

/// 加载用户 bark 配置;未配置(url 空)返回 None。
async fn load_bark(pool: &PgPool, user_id: Uuid) -> Option<(String, bool, bool)> {
    let row =
        sqlx::query("SELECT bark_url, bark_enabled, bark_notify_chat FROM users WHERE id = $1")
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .ok()
            .flatten()?;
    let url: Option<String> = row.get("bark_url");
    Some((
        url?,
        row.get::<bool, _>("bark_enabled"),
        row.get::<bool, _>("bark_notify_chat"),
    ))
}

/// 尽力而为发送(bark 未启用 / URL 未配置直接返回;网络失败仅打日志)。
pub(crate) async fn send_bark_best_effort(
    pool: &PgPool,
    user_id: Uuid,
    title: &str,
    body: &str,
    deep_link: Option<&str>,
) {
    let Some((url, enabled, _)) = load_bark(pool, user_id).await else {
        return;
    };
    if !enabled {
        return;
    }
    let (base, device_key) = match split_bark_url(&url) {
        Ok(parts) => parts,
        Err(error) => {
            eprintln!("bark push skipped (invalid url): {error}");
            return;
        }
    };
    let client = match build_bark_http_client() {
        Ok(client) => client,
        Err(error) => {
            eprintln!(
                "bark push failed: client unavailable: {}",
                error.without_url()
            );
            return;
        }
    };
    match post_bark_push(&client, &base, &device_key, title, body, deep_link).await {
        Ok(status) if status.is_success() => {}
        Ok(status) => {
            eprintln!("bark push failed: http {status} from {base}");
        }
        Err(error) => {
            eprintln!("bark push failed: {}", error.without_url());
        }
    }
}

// ─── 事件便捷函数(挂点一行调用;内部 fire-and-forget 由调用方 spawn)───

/// 聊天回复完成:仅在用户开了「聊天回复也推送」子开关时发送。
/// `character_name` 由调用方传入(聊天上下文里已有,免二次查询)。
pub(crate) fn spawn_notify_chat_reply(
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Uuid,
    character_name: &str,
    content: &str,
) {
    let pool = pool.clone();
    let character_name = character_name.to_string();
    let content = content.to_string();
    let deep_link = chat_deep_link(conversation_id);
    tokio::spawn(async move {
        let Some((_, enabled, notify_chat)) = load_bark(&pool, user_id).await else {
            return;
        };
        if !enabled || !notify_chat {
            return;
        }
        send_bark_best_effort(
            &pool,
            user_id,
            &format!("{character_name} 回复了你"),
            &excerpt(&content, 60),
            Some(&deep_link),
        )
        .await;
    });
}

#[cfg(test)]
mod tests {
    use chrono::NaiveDate;
    use uuid::Uuid;

    use super::{
        BARK_URL_MAX_LEN, bark_push_payload, chat_deep_link, diary_deep_link, excerpt,
        moment_deep_link, split_bark_url,
    };

    #[test]
    fn split_accepts_public_https_with_key() {
        let (base, key) = split_bark_url("https://api.day.app/abcdef123").expect("valid url");
        assert_eq!(base, "https://api.day.app");
        assert_eq!(key, "abcdef123");
        // 尾斜杠宽容。
        let (base, key) = split_bark_url("https://push.example.com/key/").expect("valid url");
        assert_eq!(base, "https://push.example.com");
        assert_eq!(key, "key");
        // 自建服务带端口。
        let (base, _) = split_bark_url("https://bark.example.com:8443/mykey").expect("valid url");
        assert_eq!(base, "https://bark.example.com:8443");
    }

    #[test]
    fn split_rejects_bad_shapes() {
        assert!(split_bark_url("").is_err());
        assert!(
            split_bark_url("http://api.day.app/key").is_err(),
            "必须 https"
        );
        assert!(
            split_bark_url("https://api.day.app").is_err(),
            "缺 device key"
        );
        assert!(split_bark_url("https://api.day.app/").is_err());
        assert!(split_bark_url("https://name:password@api.day.app/key").is_err());
        assert!(split_bark_url("https://api.day.app/key?other=1").is_err());
        assert!(split_bark_url("https://api.day.app/key#other").is_err());
        assert!(
            split_bark_url("https://api.day.app/a/b").is_err(),
            "key 不能含路径"
        );
        assert!(
            split_bark_url(&format!(
                "https://api.day.app/{}",
                "x".repeat(BARK_URL_MAX_LEN)
            ))
            .is_err()
        );
    }

    #[test]
    fn split_rejects_local_and_private_targets() {
        assert!(split_bark_url("https://localhost/key").is_err());
        assert!(split_bark_url("https://127.0.0.1/key").is_err());
        assert!(split_bark_url("https://127.5.6.7/key").is_err());
        assert!(split_bark_url("https://10.1.2.3/key").is_err());
        assert!(split_bark_url("https://192.168.1.4/key").is_err());
        assert!(split_bark_url("https://172.16.0.9/key").is_err());
        assert!(split_bark_url("https://172.31.255.1/key").is_err());
        assert!(split_bark_url("https://169.254.1.1/key").is_err());
        assert!(split_bark_url("https://intranet.local/key").is_err());
        assert!(split_bark_url("https://intranet.local./key").is_err());
        assert!(split_bark_url("https://[::1]/key").is_err());
        assert!(split_bark_url("https://[fc00::1]/key").is_err());
        assert!(split_bark_url("https://[::ffff:127.0.0.1]/key").is_err());
        assert!(split_bark_url("https://127.1/key").is_err());
        // 公网 172 段之外(172.32.x)应放行。
        assert!(split_bark_url("https://172.32.0.1/key").is_ok());
    }

    #[test]
    fn payload_carries_group_and_key() {
        let payload = bark_push_payload("k1", "标题", "正文", None);
        assert_eq!(payload["device_key"], "k1");
        assert_eq!(payload["title"], "标题");
        assert_eq!(payload["body"], "正文");
        assert_eq!(payload["group"], "BlackBox");
        assert!(payload.get("url").is_none());
    }

    #[test]
    fn payload_includes_non_blank_deep_link_url() {
        let with_url = bark_push_payload("k1", "标题", "正文", Some(" blackbox://settings "));
        assert_eq!(with_url["url"], "blackbox://settings");

        let blank_url = bark_push_payload("k1", "标题", "正文", Some("   "));
        assert!(blank_url.get("url").is_none());
    }

    #[test]
    fn deep_link_builders_format_expected_routes() {
        let cid = Uuid::parse_str("11111111-2222-3333-4444-555555555555").unwrap();
        let mid = Uuid::parse_str("66666666-7777-8888-9999-aaaaaaaaaaaa").unwrap();
        let date = NaiveDate::from_ymd_opt(2026, 12, 7).unwrap();

        assert_eq!(
            chat_deep_link(cid),
            "blackbox://chat/11111111-2222-3333-4444-555555555555"
        );
        assert_eq!(
            diary_deep_link(cid, Some(date)),
            "blackbox://diary/11111111-2222-3333-4444-555555555555/2026-12-07"
        );
        assert_eq!(
            diary_deep_link(cid, None),
            "blackbox://diary/11111111-2222-3333-4444-555555555555"
        );
        assert_eq!(
            moment_deep_link(cid, Some(mid)),
            "blackbox://moments?character_id=11111111-2222-3333-4444-555555555555&moment_id=66666666-7777-8888-9999-aaaaaaaaaaaa"
        );
        assert_eq!(
            moment_deep_link(cid, None),
            "blackbox://moments?character_id=11111111-2222-3333-4444-555555555555"
        );
    }

    #[test]
    fn excerpt_trims_to_char_limit() {
        assert_eq!(excerpt("  hello  ", 60), "hello");
        let long = "字".repeat(80);
        assert_eq!(excerpt(&long, 60).chars().count(), 60);
        assert_eq!(excerpt("短句", 60), "短句");
    }

    #[tokio::test]
    async fn bark_push_client_does_not_follow_redirects() {
        use std::sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        };

        use axum::{
            Router,
            http::{HeaderValue, StatusCode, header},
            response::IntoResponse,
            routing::any,
        };
        use tokio::net::TcpListener;

        let target_hits = Arc::new(AtomicUsize::new(0));
        let target_hits_for_route = Arc::clone(&target_hits);
        let target_router = Router::new().fallback(any(move || {
            let hits = Arc::clone(&target_hits_for_route);
            async move {
                hits.fetch_add(1, Ordering::SeqCst);
                StatusCode::OK
            }
        }));
        let target_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind target server");
        let target_addr = target_listener.local_addr().expect("target addr");
        let target_task = tokio::spawn(async move {
            let _ = axum::serve(target_listener, target_router).await;
        });

        let redirect_location = format!("http://{target_addr}/internal");
        let redirect_router = Router::new().fallback(any(move || {
            let location = redirect_location.clone();
            async move {
                (
                    StatusCode::TEMPORARY_REDIRECT,
                    [(
                        header::LOCATION,
                        HeaderValue::from_str(&location).expect("valid location header"),
                    )],
                )
                    .into_response()
            }
        }));
        let redirect_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind redirect server");
        let redirect_addr = redirect_listener.local_addr().expect("redirect addr");
        let redirect_task = tokio::spawn(async move {
            let _ = axum::serve(redirect_listener, redirect_router).await;
        });

        let client = super::bark_http_client_builder()
            .no_proxy()
            .build()
            .expect("hardened bark client");
        let status = super::post_bark_push(
            &client,
            &format!("http://{redirect_addr}"),
            "device-key",
            "title",
            "body",
            None,
        )
        .await
        .expect("redirect response should return without following");

        redirect_task.abort();
        target_task.abort();

        assert_eq!(status, reqwest::StatusCode::TEMPORARY_REDIRECT);
        assert_eq!(
            target_hits.load(Ordering::SeqCst),
            0,
            "hardened Bark client must never follow redirects to internal targets"
        );
    }
}
