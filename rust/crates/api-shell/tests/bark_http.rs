//! Real TLS/HTTP parsing with test-only DNS and trust injection; no device delivery.
use blackbox_api_shell::social_notifications::{
    BarkDeliveryPort, DeliveryOutcome, HttpBarkDelivery,
};
use futures_util::FutureExt;
use serde_json::{Value, json};
use std::{
    net::{IpAddr, Ipv4Addr, SocketAddr},
    panic::AssertUnwindSafe,
    process::Stdio,
    time::Duration,
};
use tokio::{
    io::{AsyncBufReadExt, BufReader},
    process::Command,
};
use uuid::Uuid;

#[tokio::test]
#[ignore = "requires Node.js and OpenSSL for a local HTTPS fixture"]
async fn bark_https_preserves_payload_and_distinguishes_acceptance_rejection_and_uncertainty() {
    let directory = std::env::temp_dir().join(format!("blackbox-bark-http-{}", Uuid::new_v4()));
    let mut server = Command::new("node")
        .arg(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/tests/fixtures/bark-https.cjs"
        ))
        .arg(&directory)
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .kill_on_drop(true)
        .spawn()
        .unwrap();
    let mut lines = BufReader::new(server.stdout.take().unwrap()).lines();
    let result = AssertUnwindSafe(async {
        let ready = tokio::time::timeout(Duration::from_secs(10), lines.next_line()).await.unwrap().unwrap().unwrap();
        let port = serde_json::from_str::<Value>(&ready).unwrap()["port"].as_u64().unwrap() as u16;
        let certificate = reqwest::Certificate::from_pem(&std::fs::read(directory.join("cert.pem")).unwrap()).unwrap();
        let client = reqwest::Client::builder().no_proxy()
            .add_root_certificate(certificate)
            .resolve("bark-test.example.com", SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), port))
            .redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_millis(500)).build().unwrap();
        let delivery = HttpBarkDelivery { client: &client };
        let probe = client.post(format!("https://bark-test.example.com:{port}/push"))
            .json(&json!({"device_key":"accepted"})).send().await.expect("fixture TLS must connect");
        assert_eq!(probe.status(), reqwest::StatusCode::OK);
        lines.next_line().await.unwrap().unwrap();
        let deep_link = "blackbox://diary/11111111-2222-3333-4444-555555555555/2026-12-07";
        for mode in ["accepted", "rejected", "mismatch", "gateway", "bad-json", "wrong-success", "redirect", "disconnect", "timeout"] {
            let outcome = delivery.deliver(&format!("https://bark-test.example.com:{port}/{mode}"), "小禾的日记", "已经保存的内容", Some(deep_link)).await;
            match (mode, outcome) {
                ("accepted", DeliveryOutcome::Accepted) => {},
                ("rejected", DeliveryOutcome::Rejected { code: "bark_rejected", .. }) => {},
                ("accepted" | "rejected", _) => panic!("wrong result for {mode}"),
                (_, DeliveryOutcome::Unknown) => {},
                _ => panic!("unconfirmed delivery must stay unknown: {mode}"),
            }
            let raw = tokio::time::timeout(Duration::from_secs(2), lines.next_line()).await.unwrap().unwrap().unwrap();
            let request: Value = serde_json::from_str(&raw).unwrap();
            assert_eq!(request, json!({"method":"POST","path":"/push","body":{
                "device_key":mode,"title":"小禾的日记","body":"已经保存的内容","group":"BlackBox","url":deep_link
            }}));
        }
        for invalid in ["http://bark-test.example.com/key", "https://127.0.0.1/key", "https://name:secret@bark-test.example.com/key"] {
            assert!(matches!(delivery.deliver(invalid,"title","body",None).await,
                DeliveryOutcome::Rejected { code:"bark_configuration_invalid", .. }));
        }
        assert!(tokio::time::timeout(Duration::from_millis(100), lines.next_line()).await.is_err(),
            "invalid destinations and redirects must not produce another request");
    }).catch_unwind().await;
    server.kill().await.unwrap();
    std::fs::remove_dir_all(directory).unwrap();
    if let Err(error) = result {
        std::panic::resume_unwind(error);
    }
}

#[tokio::test]
async fn bark_http_client_builder_refuses_to_follow_307_redirect_to_local_target() {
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
    let target_hits_route = Arc::clone(&target_hits);
    let target_router = Router::new().fallback(any(move || {
        let hits = Arc::clone(&target_hits_route);
        async move {
            hits.fetch_add(1, Ordering::SeqCst);
            StatusCode::OK
        }
    }));
    let target_listener = TcpListener::bind("127.0.0.1:0").await.expect("bind target");
    let target_addr = target_listener.local_addr().expect("target addr");
    let target_task = tokio::spawn(async move {
        let _ = axum::serve(target_listener, target_router).await;
    });

    let redirect_location = format!("http://{target_addr}/internal-secret");
    let redirect_router = Router::new().fallback(any(move || {
        let location = redirect_location.clone();
        async move {
            (
                StatusCode::TEMPORARY_REDIRECT,
                [(
                    header::LOCATION,
                    HeaderValue::from_str(&location).expect("valid location"),
                )],
            )
                .into_response()
        }
    }));
    let redirect_listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind redirect");
    let redirect_addr = redirect_listener.local_addr().expect("redirect addr");
    let redirect_task = tokio::spawn(async move {
        let _ = axum::serve(redirect_listener, redirect_router).await;
    });

    let client = blackbox_api_shell::notify::bark_http_client_builder()
        .no_proxy()
        .build()
        .expect("build hardened bark client");
    let response = client
        .post(format!("http://{redirect_addr}/push"))
        .json(&json!({"device_key": "k1", "title": "t", "body": "b", "group": "BlackBox"}))
        .send()
        .await
        .expect("redirect response should not error");

    redirect_task.abort();
    target_task.abort();

    assert_eq!(response.status(), reqwest::StatusCode::TEMPORARY_REDIRECT);
    assert_eq!(
        target_hits.load(Ordering::SeqCst),
        0,
        "Bark client must not follow HTTP redirects to another host"
    );
}
