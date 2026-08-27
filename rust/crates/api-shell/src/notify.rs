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

use sqlx::{PgPool, Row};
use uuid::Uuid;

/// Bark 地址长度上限(与 auth 侧校验一致)。
pub(crate) const BARK_URL_MAX_LEN: usize = 500;

/// 拆分并校验 bark_url:必须是 `https://host[:port]/<device_key>` 形式,
/// host 拒绝 localhost / 回环 / 私网段。返回 (base_url, device_key),
/// base_url 不带尾斜杠。纯函数,单测覆盖。
pub(crate) fn split_bark_url(url: &str) -> Result<(String, String), String> {
    let url = url.trim();
    if url.is_empty() || url.len() > BARK_URL_MAX_LEN {
        return Err("bark url must be 1-500 characters".to_string());
    }
    let (scheme, rest) = url
        .split_once("://")
        .ok_or_else(|| "bark url must start with https://".to_string())?;
    if scheme != "https" {
        return Err("bark url must use https".to_string());
    }
    let (host_port, key) = rest
        .split_once('/')
        .ok_or_else(|| "bark url must include a device key path".to_string())?;
    let key = key.trim_end_matches('/');
    if key.is_empty() || key.contains('/') {
        return Err("bark url path must be a single device key".to_string());
    }
    let host = host_port.split(':').next().unwrap_or("").to_lowercase();
    if is_private_or_local_host(&host) {
        return Err("bark url must not target localhost or private networks".to_string());
    }
    Ok((format!("https://{host_port}"), key.to_string()))
}

/// localhost / 回环 / 内网段判定(字符串级,够用且无 DNS 依赖)。
fn is_private_or_local_host(host: &str) -> bool {
    if host.is_empty()
        || host == "localhost"
        || host.ends_with(".localhost")
        || host.ends_with(".local")
    {
        return true;
    }
    if host.starts_with("127.")
        || host.starts_with("10.")
        || host.starts_with("192.168.")
        || host.starts_with("169.254.")
    {
        return true;
    }
    if let Some(rest) = host.strip_prefix("172.")
        && let Some(second) = rest.split('.').next().and_then(|v| v.parse::<u8>().ok())
        && (16..=31).contains(&second)
    {
        return true;
    }
    host == "::1" || host == "[::1]"
}

/// POST {base}/push 的请求体(Bark 官方 JSON 接口)。
pub(crate) fn bark_push_payload(device_key: &str, title: &str, body: &str) -> serde_json::Value {
    serde_json::json!({
        "device_key": device_key,
        "title": title,
        "body": body,
        "group": "BlackBox",
    })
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
pub(crate) async fn send_bark_best_effort(pool: &PgPool, user_id: Uuid, title: &str, body: &str) {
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
    let payload = bark_push_payload(&device_key, title, body);
    let result = reqwest::Client::new()
        .post(format!("{base}/push"))
        .json(&payload)
        .send()
        .await;
    match result {
        Ok(response) if response.status().is_success() => {}
        Ok(response) => {
            eprintln!("bark push failed: http {} from {base}", response.status());
        }
        Err(error) => {
            eprintln!("bark push failed: {error}");
        }
    }
}

// ─── 事件便捷函数(挂点一行调用;内部 fire-and-forget 由调用方 spawn)───

async fn character_name(pool: &PgPool, character_id: Uuid) -> String {
    sqlx::query_scalar::<_, String>("SELECT name FROM ai_characters WHERE id = $1")
        .bind(character_id)
        .fetch_optional(pool)
        .await
        .ok()
        .flatten()
        .unwrap_or_else(|| "TA".to_string())
}

/// TA 自动发布了动态(手动催更不推——用户就在屏幕前等)。
pub(crate) fn spawn_notify_moment_published(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    content: &str,
) {
    let pool = pool.clone();
    let content = content.to_string();
    tokio::spawn(async move {
        let name = character_name(&pool, character_id).await;
        send_bark_best_effort(
            &pool,
            user_id,
            &format!("{name} 发了一条新动态"),
            &excerpt(&content, 60),
        )
        .await;
    });
}

/// TA 回复了用户的动态评论。
pub(crate) fn spawn_notify_moment_reply(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    content: &str,
) {
    let pool = pool.clone();
    let content = content.to_string();
    tokio::spawn(async move {
        let name = character_name(&pool, character_id).await;
        send_bark_best_effort(
            &pool,
            user_id,
            &format!("{name} 回复了你的评论"),
            &excerpt(&content, 60),
        )
        .await;
    });
}

/// TA 写好了日记。
pub(crate) fn spawn_notify_diary_written(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    content: &str,
) {
    let pool = pool.clone();
    let content = content.to_string();
    tokio::spawn(async move {
        let name = character_name(&pool, character_id).await;
        send_bark_best_effort(
            &pool,
            user_id,
            &format!("{name} 写好了今天的日记"),
            &excerpt(&content, 60),
        )
        .await;
    });
}

/// 聊天回复完成:仅在用户开了「聊天回复也推送」子开关时发送。
/// `character_name` 由调用方传入(聊天上下文里已有,免二次查询)。
pub(crate) fn spawn_notify_chat_reply(
    pool: &PgPool,
    user_id: Uuid,
    character_name: &str,
    content: &str,
) {
    let pool = pool.clone();
    let character_name = character_name.to_string();
    let content = content.to_string();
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
        )
        .await;
    });
}

#[cfg(test)]
mod tests {
    use super::{BARK_URL_MAX_LEN, bark_push_payload, excerpt, split_bark_url};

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
        // 公网 172 段之外(172.32.x)应放行。
        assert!(split_bark_url("https://172.32.0.1/key").is_ok());
    }

    #[test]
    fn payload_carries_group_and_key() {
        let payload = bark_push_payload("k1", "标题", "正文");
        assert_eq!(payload["device_key"], "k1");
        assert_eq!(payload["title"], "标题");
        assert_eq!(payload["body"], "正文");
        assert_eq!(payload["group"], "BlackBox");
    }

    #[test]
    fn excerpt_trims_to_char_limit() {
        assert_eq!(excerpt("  hello  ", 60), "hello");
        let long = "字".repeat(80);
        assert_eq!(excerpt(&long, 60).chars().count(), 60);
        assert_eq!(excerpt("短句", 60), "短句");
    }
}
