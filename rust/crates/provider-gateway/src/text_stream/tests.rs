use std::io;
use std::time::Duration;

use futures_util::{StreamExt, TryStreamExt, stream};
use serde_json::json;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use tokio::sync::oneshot;
use uuid::Uuid;

use super::*;
use crate::model_policy::Pricing;
use crate::text_runtime::TextRuntimePricing;

fn test_client() -> Client {
    Client::builder().no_proxy().build().expect("test client")
}

fn event(value: Value) -> String {
    format!("data: {value}\n\n")
}

fn openai_delta(text: &str) -> String {
    event(json!({"choices":[{"index":0,"delta":{"content":text},"finish_reason":null}]}))
}

fn openai_end() -> String {
    event(json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]})) + "data: [DONE]\n\n"
}

#[tokio::test]
async fn responses_stream_decodes_text_and_usage() {
    let input = event(json!({"type":"response.output_text.delta","delta":"Hello"}))
        + &event(json!({"type":"response.output_text.delta","delta":" world"}))
        + &event(
            json!({"type":"response.completed","response":{"status":"completed","usage":{"input_tokens":12,"output_tokens":7,"total_tokens":19}}}),
        );
    let events = fixture(AdapterKind::OpenAiResponses, input)
        .try_collect::<Vec<_>>()
        .await
        .unwrap();
    assert!(events.contains(&TextStreamEvent::ContentDelta("Hello".into())));
    assert!(events.contains(&TextStreamEvent::ContentDelta(" world".into())));
    assert!(events.contains(&TextStreamEvent::Usage(TextRuntimeUsage {
        prompt_tokens: 12,
        cache_write_prompt_tokens: 0,
        cache_read_prompt_tokens: 0,
        completion_tokens: 7,
        total_tokens: 19
    })));
    assert!(events.contains(&TextStreamEvent::Finished {
        reason: "stop".into()
    }));
}

fn fixture(
    adapter: AdapterKind,
    text: String,
) -> BoxStream<'static, Result<TextStreamEvent, TextRuntimeError>> {
    decode_text_stream(
        adapter,
        stream::iter([Ok::<_, io::Error>(Bytes::from(text))]),
    )
}

fn resolved(adapter: AdapterKind, base_url: Option<String>) -> ResolvedTextRuntime {
    ResolvedTextRuntime {
        adapter_kind: adapter,
        provider: adapter.as_str().to_owned(),
        model: "test-model".to_owned(),
        base_url,
        api_key: "test-only-key".to_owned(),
        pricing: TextRuntimePricing {
            model_preset_id: Uuid::nil(),
            pricing: Pricing {
                input_price_per_million: 1.0,
                cache_write_input_price_per_million: 1.0,
                cache_read_input_price_per_million: 1.0,
                output_price_per_million: 1.0,
            },
        },
    }
}

fn options() -> TextRuntimeGenerationOptions<'static> {
    TextRuntimeGenerationOptions {
        max_tokens: 512,
        temperature: Some(0.7),
        top_p: Some(0.9),
        presence_penalty: None,
        frequency_penalty: None,
        seed: None,
        top_k: None,
        reasoning_budget: None,
        reasoning_enabled: None,
        response_format: None,
        parallel_tool_calls: None,
        interleaved_field: None,
        reasoning_effort: None,
        thinking_mode: "auto",
    }
}

#[tokio::test]
async fn openai_preserves_multiple_deltas_and_final_usage() {
    let transcript = openai_delta("你好")
        + &openai_delta("，世界👋")
        + &event(json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}))
        + &event(
            json!({"choices":[],"usage":{"prompt_tokens":20,"completion_tokens":7,"total_tokens":27,"prompt_tokens_details":{"cached_tokens":5}}}),
        )
        + "data: [DONE]\n\n";
    for adapter in [
        AdapterKind::OfficialOpenAi,
        AdapterKind::OpenAiCompat,
        AdapterKind::OpenAiCompatLiteLlm,
    ] {
        let output = fixture(adapter, transcript.clone())
            .try_collect::<Vec<_>>()
            .await
            .unwrap();
        assert_eq!(
            output,
            vec![
                TextStreamEvent::ContentDelta("你好".into()),
                TextStreamEvent::ContentDelta("，世界👋".into()),
                TextStreamEvent::Usage(TextRuntimeUsage {
                    prompt_tokens: 20,
                    cache_write_prompt_tokens: 0,
                    cache_read_prompt_tokens: 5,
                    completion_tokens: 7,
                    total_tokens: 27,
                }),
                TextStreamEvent::Finished {
                    reason: "stop".into()
                },
            ]
        );
    }
}

#[tokio::test]
async fn utf8_bom_crlf_and_multiline_frames_survive_single_byte_chunks() {
    let transcript = format!(
        "\u{feff}: keepalive\r\n\r\n{}{}",
        openai_delta("中👋文"),
        openai_end()
    );
    let bytes = transcript
        .as_bytes()
        .iter()
        .map(|byte| Ok::<_, io::Error>(Bytes::from(vec![*byte])))
        .collect::<Vec<_>>();
    let output = decode_text_stream(AdapterKind::OpenAiCompat, stream::iter(bytes))
        .try_collect::<Vec<_>>()
        .await
        .unwrap();
    assert_eq!(output[0], TextStreamEvent::ContentDelta("中👋文".into()));

    let multiline = "event: ignored\r\ndata: {\"choices\":\r\ndata: [{\"index\":0,\"delta\":{\"content\":\"first\"},\"finish_reason\":null}]}\r\n\r\n";
    let output = fixture(
        AdapterKind::OpenAiCompat,
        multiline.to_owned() + &openai_end(),
    )
    .try_collect::<Vec<_>>()
    .await
    .unwrap();
    assert_eq!(output[0], TextStreamEvent::ContentDelta("first".into()));
}

#[tokio::test]
async fn missing_usage_is_not_reported_as_zero() {
    let output = fixture(
        AdapterKind::OpenAiCompat,
        openai_delta("answer") + &openai_end(),
    )
    .try_collect::<Vec<_>>()
    .await
    .unwrap();
    assert_eq!(output.len(), 2);
    assert!(
        !output
            .iter()
            .any(|event| matches!(event, TextStreamEvent::Usage(_)))
    );
}

#[tokio::test]
async fn claude_uses_text_blocks_and_final_cumulative_usage() {
    let transcript = [
        json!({"type":"message_start","message":{"usage":{"input_tokens":20,"output_tokens":1,"cache_creation_input_tokens":2,"cache_read_input_tokens":4}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"not reply text"}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"not reply text"}}),
        json!({"type":"content_block_start","index":1,"content_block":{"type":"text","text":"Hi"}}),
        json!({"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":" there"}}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":7}}),
        json!({"type":"message_stop"}),
    ].into_iter().map(event).collect::<String>();
    let output = fixture(AdapterKind::Claude, transcript)
        .try_collect::<Vec<_>>()
        .await
        .unwrap();
    assert_eq!(
        output,
        vec![
            TextStreamEvent::ContentDelta("Hi".into()),
            TextStreamEvent::ContentDelta(" there".into()),
            TextStreamEvent::Usage(TextRuntimeUsage {
                prompt_tokens: 26,
                cache_write_prompt_tokens: 2,
                cache_read_prompt_tokens: 4,
                completion_tokens: 7,
                total_tokens: 33,
            }),
            TextStreamEvent::Finished {
                reason: "stop".into()
            },
        ]
    );
}

#[tokio::test]
async fn gemini_keeps_thoughts_separate_and_uses_final_usage() {
    let transcript = [
        json!({"candidates":[{"content":{"parts":[{"text":"internal","thought":true},{"text":"Hello"}]}}],"usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":1,"totalTokenCount":21}}),
        json!({"candidates":[{"content":{"parts":[{"text":" world"}]},"finishReason":"STOP"}],"usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":7,"thoughtsTokenCount":3,"totalTokenCount":30,"cachedContentTokenCount":5}}),
    ].into_iter().map(event).collect::<String>();
    let output = fixture(AdapterKind::Gemini, transcript)
        .try_collect::<Vec<_>>()
        .await
        .unwrap();
    assert_eq!(
        output,
        vec![
            TextStreamEvent::ContentDelta("Hello".into()),
            TextStreamEvent::ContentDelta(" world".into()),
            TextStreamEvent::Usage(TextRuntimeUsage {
                prompt_tokens: 20,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 5,
                completion_tokens: 10,
                total_tokens: 30,
            }),
            TextStreamEvent::Finished {
                reason: "stop".into()
            },
        ]
    );
}

#[tokio::test]
async fn incomplete_streams_never_emit_success() {
    let fixtures = [
        (AdapterKind::OpenAiCompat, openai_delta("partial")),
        (
            AdapterKind::Claude,
            event(json!({"type":"message_start","message":{}}))
                + &event(
                    json!({"type":"content_block_delta","delta":{"type":"text_delta","text":"partial"}}),
                ),
        ),
        (
            AdapterKind::Gemini,
            event(json!({"candidates":[{"content":{"parts":[{"text":"partial"}]}}]})),
        ),
    ];
    for (adapter, transcript) in fixtures {
        let output = fixture(adapter, transcript).collect::<Vec<_>>().await;
        assert_eq!(
            output[0].as_ref().unwrap(),
            &TextStreamEvent::ContentDelta("partial".into())
        );
        assert!(matches!(
            output.last(),
            Some(Err(TextRuntimeError::UnexpectedStreamEnd))
        ));
        assert!(
            !output
                .iter()
                .any(|event| matches!(event, Ok(TextStreamEvent::Finished { .. })))
        );
    }
}

#[tokio::test]
async fn stream_error_after_content_stays_a_failure() {
    let transcript =
        openai_delta("partial") + &event(json!({"error":{"message":"provider overloaded"}}));
    let output = fixture(AdapterKind::OpenAiCompat, transcript)
        .collect::<Vec<_>>()
        .await;
    assert!(matches!(output[0], Ok(TextStreamEvent::ContentDelta(_))));
    assert!(matches!(
        output[1],
        Err(TextRuntimeError::StreamProtocol(_))
    ));
    assert_eq!(output.len(), 2);
}

#[test]
fn streaming_and_complete_requests_share_model_settings_and_images() {
    let client = test_client();
    let images = [TextRuntimeImage {
        media_type: "image/png".into(),
        data: "AQID".into(),
    }];
    for adapter in [
        AdapterKind::OfficialOpenAi,
        AdapterKind::OpenAiCompat,
        AdapterKind::OpenAiCompatLiteLlm,
        AdapterKind::Claude,
        AdapterKind::Gemini,
    ] {
        let runtime = resolved(adapter, None);
        let complete = text_generation_request(
            &client,
            &runtime,
            "prompt",
            &images,
            options(),
            TextResponseMode::Complete,
        )
        .unwrap()
        .build()
        .unwrap();
        let streamed = text_generation_request(
            &client,
            &runtime,
            "prompt",
            &images,
            options(),
            TextResponseMode::Stream,
        )
        .unwrap()
        .build()
        .unwrap();
        let complete_body: Value =
            serde_json::from_slice(complete.body().unwrap().as_bytes().unwrap()).unwrap();
        let mut stream_body: Value =
            serde_json::from_slice(streamed.body().unwrap().as_bytes().unwrap()).unwrap();
        if adapter == AdapterKind::Gemini {
            assert!(streamed.url().path().ends_with(":streamGenerateContent"));
            assert_eq!(streamed.url().query(), Some("alt=sse"));
        } else {
            assert_eq!(stream_body["stream"], true);
            stream_body.as_object_mut().unwrap().remove("stream");
            stream_body
                .as_object_mut()
                .unwrap()
                .remove("stream_options");
        }
        assert_eq!(stream_body, complete_body);
        assert_eq!(streamed.headers(), complete.headers());
    }
}

#[tokio::test]
async fn real_http_path_yields_content_before_provider_finishes() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let (release, released) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.unwrap();
        let mut request = Vec::new();
        let mut buffer = [0u8; 4096];
        loop {
            let count = socket.read(&mut buffer).await.unwrap();
            assert_ne!(count, 0);
            request.extend_from_slice(&buffer[..count]);
            if let Some(end) = request.windows(4).position(|bytes| bytes == b"\r\n\r\n") {
                let headers = std::str::from_utf8(&request[..end]).unwrap();
                let length: usize = headers
                    .lines()
                    .find_map(|line| {
                        line.to_ascii_lowercase()
                            .strip_prefix("content-length:")
                            .map(|value| value.trim().parse().unwrap())
                    })
                    .unwrap();
                if request.len() >= end + 4 + length {
                    let payload: Value =
                        serde_json::from_slice(&request[end + 4..end + 4 + length]).unwrap();
                    assert_eq!(payload["stream"], true);
                    assert_eq!(payload["stream_options"]["include_usage"], true);
                    break;
                }
            }
        }
        socket.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\n\r\n").await.unwrap();
        let first = openai_delta("first");
        socket
            .write_all(format!("{:x}\r\n{first}\r\n", first.len()).as_bytes())
            .await
            .unwrap();
        released.await.unwrap();
        let last = openai_delta(" last") + &openai_end();
        socket
            .write_all(format!("{:x}\r\n{last}\r\n0\r\n\r\n", last.len()).as_bytes())
            .await
            .unwrap();
    });
    let mut stream = execute_text_runtime_stream(
        &test_client(),
        resolved(AdapterKind::OpenAiCompat, Some(format!("http://{address}"))),
        "prompt",
        &[],
        options(),
    )
    .await
    .unwrap();
    let first = tokio::time::timeout(Duration::from_secs(5), stream.events.next())
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    assert_eq!(first, TextStreamEvent::ContentDelta("first".into()));
    assert!(
        !server.is_finished(),
        "upstream is still waiting for permission to finish"
    );
    release.send(()).unwrap();
    let remaining = stream.events.try_collect::<Vec<_>>().await.unwrap();
    assert_eq!(
        remaining,
        vec![
            TextStreamEvent::ContentDelta(" last".into()),
            TextStreamEvent::Finished {
                reason: "stop".into()
            },
        ]
    );
    server.await.unwrap();
}

#[test]
fn provider_error_redaction_preserves_the_error_but_not_the_credential() {
    for error in [
        TextRuntimeError::HttpStatus {
            status: 401,
            body: "Invalid integration-secret credential".into(),
        },
        TextRuntimeError::StreamProtocol("upstream error: integration-secret was rejected".into()),
    ] {
        let displayed = error.redact("integration-secret").to_string();
        assert!(!displayed.contains("integration-secret"));
        assert!(displayed.contains("[redacted]"));
    }
}

#[tokio::test]
async fn gemini_complete_response_matches_streaming_thought_and_usage_semantics() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.unwrap();
        let mut buffer = [0; 8192];
        let count = socket.read(&mut buffer).await.unwrap();
        assert!(count > 0);
        let body = json!({
            "candidates": [{"content": {"parts": [{"thought":true,"text":"internal"},{"text":"Visible answer"}]}}],
            "usageMetadata": {"promptTokenCount":20,"candidatesTokenCount":7,"thoughtsTokenCount":3,"totalTokenCount":30}
        }).to_string();
        socket.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len()).as_bytes()).await.unwrap();
    });
    let execution = crate::text_runtime::execute_text_runtime_with_images(
        &test_client(),
        resolved(AdapterKind::Gemini, Some(format!("http://{address}"))),
        "prompt",
        &[],
        options(),
    )
    .await
    .unwrap();
    assert_eq!(execution.response.content, "Visible answer");
    assert_eq!(execution.response.completion_tokens, 10);
    assert_eq!(execution.response.total_tokens, 30);
    server.await.unwrap();
}

#[tokio::test]
async fn openai_compat_litellm_streams_over_http_via_openai_compat_path() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.unwrap();
        let mut buffer = [0u8; 8192];
        let count = socket.read(&mut buffer).await.unwrap();
        assert!(count > 0);
        let body = openai_delta("LiteLLM ") + &openai_delta("stream") + &openai_end();
        socket
            .write_all(
                format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                )
                .as_bytes(),
            )
            .await
            .unwrap();
    });

    let stream = execute_text_runtime_stream(
        &test_client(),
        resolved(
            AdapterKind::OpenAiCompatLiteLlm,
            Some(format!("http://{address}")),
        ),
        "prompt",
        &[],
        options(),
    )
    .await
    .expect("OpenAiCompatLiteLlm streaming request must succeed");

    let events = stream.events.try_collect::<Vec<_>>().await.unwrap();
    assert_eq!(
        events,
        vec![
            TextStreamEvent::ContentDelta("LiteLLM ".into()),
            TextStreamEvent::ContentDelta("stream".into()),
            TextStreamEvent::Finished {
                reason: "stop".into()
            },
        ]
    );
    server.await.unwrap();
}

#[tokio::test]
async fn sse_decoder_rejects_oversized_frame_exceeding_limit() {
    let oversized_len = MAX_SSE_EVENT_BYTES + 64;
    let mut payload = Vec::with_capacity(oversized_len + 16);
    payload.extend_from_slice(b"data: ");
    payload.resize(payload.len() + oversized_len, b'a');
    payload.extend_from_slice(b"\n\n");

    let events = decode_text_stream(
        AdapterKind::OpenAiCompat,
        stream::iter([Ok::<_, io::Error>(Bytes::from(payload))]),
    )
    .collect::<Vec<_>>()
    .await;

    assert!(matches!(
        events.first(),
        Some(Err(TextRuntimeError::StreamProtocol(_)))
    ));
}

#[tokio::test]
async fn stream_transport_error_redacts_api_key_and_strips_url() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let closed_address = listener.local_addr().unwrap();
    drop(listener);

    let sentinel_key = "sk-stream-sentinel-secret-999";
    let mut runtime = resolved(
        AdapterKind::OpenAiCompat,
        Some(format!("http://{closed_address}/v1?token={sentinel_key}")),
    );
    runtime.api_key = sentinel_key.to_owned();

    let err = match execute_text_runtime_stream(&test_client(), runtime, "prompt", &[], options())
        .await
    {
        Ok(_) => panic!("closed loopback port must fail"),
        Err(err) => err,
    };

    let displayed = err.to_string();
    assert!(!displayed.contains(sentinel_key));
    assert!(!displayed.contains("?token="));
}
