use super::*;
use std::process::Command;

/// Owns only this test's container. Cleanup also runs when an assertion fails.
struct ProxyContainer {
    name: String,
}
impl Drop for ProxyContainer {
    fn drop(&mut self) {
        let result = Command::new("docker")
            .args(["rm", "-f", &self.name])
            .output();
        if !result.is_ok_and(|output| output.status.success()) {
            eprintln!("test proxy cleanup failed for {}", self.name);
        }
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL and the local nginx:1.27-alpine Docker image"]
async fn production_nginx_forwards_first_text_before_generation_finishes() {
    tokio::time::timeout(Duration::from_secs(60), async {
        let mut fixture = ApiFixture::new().await;
        let auth = blackbox_auth::AuthTokenSettings::hs256("isolated-proxy-test-only", 1, 1);
        let token = blackbox_auth::create_access_token(&fixture.identity.user_id.to_string(), "user", &auth).unwrap();
        fixture.state.auth_settings = Some(auth);
        let router = crate::app::build_production_router(fixture.state.clone());
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let api_port = listener.local_addr().unwrap().port();
        let server = tokio::spawn(async move { axum::serve(listener, router).await.unwrap(); });
        let name = format!("blackbox-stream-proxy-test-{}", Uuid::new_v4());
        let proxy = ProxyContainer { name: name.clone() };
        let config = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../nginx.conf").canonicalize().unwrap();
        let image = "nginx:1.27-alpine";
        let exists = Command::new("docker").args(["image", "inspect", image]).output().unwrap();
        assert!(exists.status.success(), "the pinned Nginx image must already be installed");
        let start = Command::new("docker").args([
            "run", "--detach", "--name", &name, "--publish", "127.0.0.1::3000",
            "--volume", &format!("{}:/test/nginx.conf:ro", config.display()),
            "--env", &format!("RUST_API_UPSTREAM=host.docker.internal:{api_port}"),
            "--env", "FRONTEND_UPSTREAM=127.0.0.1:9",
            image, "sh", "-c",
            "envsubst '${RUST_API_UPSTREAM} ${FRONTEND_UPSTREAM}' < /test/nginx.conf > /etc/nginx/nginx.conf && exec nginx -g 'daemon off;'",
        ]).output().unwrap();
        assert!(start.status.success(), "proxy failed to start: {}", String::from_utf8_lossy(&start.stderr));
        let binding = Command::new("docker").args(["port", &name, "3000/tcp"]).output().unwrap();
        assert!(binding.status.success());
        let base = format!("http://{}", std::str::from_utf8(&binding.stdout).unwrap().trim());
        let client = reqwest::Client::new();
        loop {
            if client.get(format!("{base}/healthz")).send().await.is_ok_and(|response| response.status().is_success()) { break; }
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
        let url = format!("{base}/api/v1/conversations/{}/runs", fixture.identity.conversation_id);
        let payload = json!({
            "user_message_id":fixture.identity.user_message_id,
            "assistant_message_id":fixture.identity.assistant_message_id,
            "parts":[{"type":"text","text":"hello"}],
        });
        let response = client.post(&url).bearer_auth(&token).header("Idempotency-Key", &fixture.identity.key)
            .json(&payload).send().await.unwrap();
        assert_eq!(response.status(), StatusCode::OK, "real route and auth must accept the test request");
        assert!(response.headers()["content-type"].to_str().unwrap().starts_with("text/event-stream"));
        let mut body = response.bytes_stream();
        let mut prefix = Vec::new();
        let needle = "第一段👋".as_bytes();
        while !prefix.windows(needle.len()).any(|window| window == needle) {
            prefix.extend(body.next().await.expect("proxy ended before first text").unwrap());
        }
        assert!(!String::from_utf8_lossy(&prefix).contains("event: done"));
        assert_eq!(fixture.requests.load(Ordering::SeqCst), 1);
        // The provider is still awaiting this signal. First text has already
        // crossed real JWT auth, Axum HTTP, Nginx, and the HTTP client.
        fixture.release.take().unwrap().send(successful_tail()).unwrap();
        let rest = body.try_collect::<Vec<_>>().await.unwrap();
        for chunk in rest { prefix.extend(chunk); }
        let transcript = String::from_utf8(prefix).unwrap();
        assert_eq!(transcript.matches("event: content_chunk").count(), 2);
        assert_eq!(transcript.matches("event: done").count(), 1);
        let replay = client.post(&url).bearer_auth(&token).header("Idempotency-Key", &fixture.identity.key)
            .json(&payload).send().await.unwrap().text().await.unwrap();
        assert_eq!(replay, transcript);
        assert_eq!(fixture.requests.load(Ordering::SeqCst), 1);
        assert_eq!(message(&fixture.pool, &fixture.identity).await, ("complete".into(), "第一段👋第二段".into()));
        server.abort();
        drop(proxy);
        fixture.finish().await;
    }).await.expect("proxy integration must finish within 60s");
}
