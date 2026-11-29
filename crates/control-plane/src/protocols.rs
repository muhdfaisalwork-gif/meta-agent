use axum::{
    extract::State,
    http::{header::AUTHORIZATION, HeaderMap, StatusCode},
    response::IntoResponse,
    Json,
};
use chrono::Utc;
use policy_core::{
    canonical_payload_sha256, ApprovalToken, IntegrityLevel, ProgentPolicyGate, RiskTier,
    TextScrubber82, ToolCallProposal,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashSet;
use std::sync::Arc;

use crate::restate_actors::RestateVirtualObjectHost;

pub struct AppState {
    pub policy_gate: ProgentPolicyGate,
    pub restate_host: Arc<RestateVirtualObjectHost>,
    pub scrubber: TextScrubber82,
    pub expected_audience: String,
    pub dev_mode: bool,
    pub expected_bearer_token: Option<String>,
}

// ============================================================================
// 1. Stateless MCP 2026-07-28 Endpoints
// ============================================================================

#[derive(Debug, Deserialize)]
pub struct McpRequest {
    pub jsonrpc: String,
    pub id: Value,
    pub method: String,
    #[serde(default)]
    pub params: Value,
}

/// RFC 9728 Protected Resource Metadata for OAuth 2.1 + PKCE + RFC 8707 Audience validation
pub async fn oauth_protected_resource_metadata(
    State(state): State<Arc<AppState>>,
) -> impl IntoResponse {
    Json(json!({
        "resource": state.expected_audience,
        "authorization_servers": ["https://auth.meta-nexus.internal"],
        "scopes_supported": ["mcp:read", "mcp:write:tier2", "mcp:write:tier3"],
        "bearer_methods_supported": ["header"],
        "mcp_spec_version": "2026-07-28"
    }))
}

fn validate_mcp_auth(state: &AppState, headers: &HeaderMap) -> Result<(), &'static str> {
    if !state.dev_mode {
        let audience = headers
            .get("X-OAuth-Audience")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("");
        if audience != state.expected_audience {
            return Err("RFC 8707 audience missing or mismatched");
        }
    } else if let Some(audience) = headers.get("X-OAuth-Audience").and_then(|v| v.to_str().ok()) {
        if !audience.is_empty() && audience != state.expected_audience {
            return Err("RFC 8707 audience mismatch");
        }
    }

    if let Some(expected_token) = &state.expected_bearer_token {
        use sha2::{Digest, Sha256};
        let auth_hdr = headers
            .get(AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .unwrap_or("");
        let expected_hdr = format!("Bearer {expected_token}");
        let d_got = Sha256::digest(auth_hdr.as_bytes());
        let d_exp = Sha256::digest(expected_hdr.as_bytes());
        let diff = d_got.iter().zip(d_exp.iter()).fold(0u8, |acc, (a, b)| acc | (a ^ b));
        if diff != 0 {
            return Err("Missing or invalid Bearer token");
        }
    }
    Ok(())
}

pub async fn mcp_2026_07_28_handler(
    State(state): State<Arc<AppState>>,
    headers: HeaderMap,
    Json(req): Json<McpRequest>,
) -> impl IntoResponse {
    if req.jsonrpc != "2.0" {
        return (
            StatusCode::BAD_REQUEST,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "error": { "code": -32600, "message": "Invalid JSON-RPC version" }
            })),
        );
    }

    // 1. Fail-closed OAuth/Audience validation BEFORE method dispatch
    if let Err(reason) = validate_mcp_auth(&state, &headers) {
        return (
            StatusCode::UNAUTHORIZED,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "error": { "code": -32001, "message": reason }
            })),
        );
    }

    // 2. MCP 2026-07-28 mandates Mcp-Method header on Streamable HTTP
    let header_method = headers
        .get("Mcp-Method")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("");
    if header_method != req.method {
        return (
            StatusCode::BAD_REQUEST,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "error": {
                    "code": -32600,
                    "message": "MCP 2026-07-28 violation: Mcp-Method HTTP header must match JSON-RPC method"
                }
            })),
        );
    }

    // 3. Extract W3C Trace Context from _meta
    let traceparent = req
        .params
        .get("_meta")
        .and_then(|m| m.get("traceparent"))
        .and_then(|t| t.as_str())
        .unwrap_or("00-00000000000000000000000000000000-0000000000000000-01");

    match req.method.as_str() {
        "server/discover" => (
            StatusCode::OK,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "result": {
                    "protocolVersion": "2026-07-28",
                    "stateless": true,
                    "serverInfo": { "name": "meta-nexus-rust-control-plane", "version": "2.0.0" },
                    "capabilities": {
                        "tools": { "cacheScope": "global", "ttlMs": 3600000 },
                        "mrtr": true
                    },
                    "_meta": { "traceparent": traceparent }
                }
            })),
        ),
        "tools/list" => (
            StatusCode::OK,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "result": {
                    "cacheScope": "global",
                    "ttlMs": 3600000,
                    "tools": [
                        {
                            "name": "publish_post",
                            "description": "Durably publish a scrubbed post across X, Threads, LinkedIn, or Instagram",
                            "inputSchema": {
                                "type": "object",
                                "required": ["platform", "text", "idempotency_key"],
                                "properties": {
                                    "platform": { "type": "string" },
                                    "text": { "type": "string" },
                                    "idempotency_key": { "type": "string" }
                                }
                            }
                        }
                    ]
                }
            })),
        ),
        "tools/call" => {
            let tool_name = req
                .params
                .get("name")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if let Some(mcp_name) = headers.get("Mcp-Name").and_then(|v| v.to_str().ok()) {
                if !mcp_name.is_empty() && mcp_name != tool_name {
                    return (
                        StatusCode::BAD_REQUEST,
                        Json(json!({
                            "jsonrpc": "2.0",
                            "id": req.id,
                            "error": { "code": -32600, "message": "Mcp-Name header does not match tool name" }
                        })),
                    );
                }
            }

            let args = req.params.get("arguments").cloned().unwrap_or(json!({}));
            let approval_token: Option<ApprovalToken> = req
                .params
                .get("_meta")
                .and_then(|m| m.get("approval_token"))
                .and_then(|v| serde_json::from_value(v.clone()).ok());

            let proposal = ToolCallProposal {
                tool_name: tool_name.to_string(),
                platform: args
                    .get("platform")
                    .and_then(|v| v.as_str())
                    .unwrap_or("x")
                    .to_string(),
                arguments: args.clone(),
                caller_integrity: IntegrityLevel::Trusted,
                is_sponsored: args
                    .get("is_sponsored")
                    .and_then(|v| v.as_bool())
                    .unwrap_or(false),
                uses_synthetic_ai_media: args
                    .get("uses_synthetic_ai_media")
                    .and_then(|v| v.as_bool())
                    .unwrap_or(false),
                approval_token: approval_token.clone(),
            };

            // Run hard policies FIRST so banned actions never prompt for approval
            let tier = match state.policy_gate.evaluate_hard_policies(&proposal) {
                Ok(t) => t,
                Err(e) => {
                    return (
                        StatusCode::FORBIDDEN,
                        Json(json!({
                            "jsonrpc": "2.0",
                            "id": req.id,
                            "error": { "code": -32003, "message": e.to_string() }
                        })),
                    );
                }
            };

            // If Tier 3/4 and no approval token is present, return MRTR InputRequiredResult
            if tier >= RiskTier::Tier3ExternalWrite && approval_token.is_none() {
                let frozen_sha256 = canonical_payload_sha256(&args);
                return (
                    StatusCode::OK,
                    Json(json!({
                        "jsonrpc": "2.0",
                        "id": req.id,
                        "result": {
                            "type": "InputRequiredResult",
                            "riskTier": format!("{tier:?}"),
                            "prompt": "Approve frozen Tier 3/4 external payload via signed HMAC token before execution",
                            "frozenPayloadSha256": frozen_sha256,
                            "frozenArguments": args,
                            "_meta": { "traceparent": traceparent }
                        }
                    })),
                );
            }

            let now_unix = Utc::now().timestamp();
            match state.policy_gate.evaluate_tool_call(&proposal, now_unix) {
                Ok(approved_tier) => {
                    if let Some(post_text) = args.get("text").and_then(|v| v.as_str()) {
                        let empty_receipts = HashSet::new();
                        let scrub = state.scrubber.scrub_four_pass(
                            post_text,
                            &empty_receipts,
                            &proposal.platform,
                        );
                        if !scrub.passed {
                            return (
                                StatusCode::UNPROCESSABLE_ENTITY,
                                Json(json!({
                                    "jsonrpc": "2.0",
                                    "id": req.id,
                                    "error": {
                                        "code": -32004,
                                        "message": "82-Rule Text Gate failed",
                                        "violations": scrub.violations
                                    }
                                })),
                            );
                        }
                    }
                    (
                        StatusCode::OK,
                        Json(json!({
                            "jsonrpc": "2.0",
                            "id": req.id,
                            "result": {
                                "status": "executed",
                                "riskTier": format!("{approved_tier:?}"),
                                "_meta": { "traceparent": traceparent }
                            }
                        })),
                    )
                }
                Err(e) => (
                    StatusCode::FORBIDDEN,
                    Json(json!({
                        "jsonrpc": "2.0",
                        "id": req.id,
                        "error": { "code": -32003, "message": e.to_string() }
                    })),
                ),
            }
        }
        _ => (
            StatusCode::NOT_FOUND,
            Json(json!({
                "jsonrpc": "2.0",
                "id": req.id,
                "error": { "code": -32601, "message": "Method not found" }
            })),
        ),
    }
}

// ============================================================================
// 2. Linux Foundation A2A v1.0 Agent Card & Task Endpoint
// ============================================================================

pub async fn a2a_agent_card() -> impl IntoResponse {
    Json(json!({
        "a2aVersion": "1.0",
        "name": "meta-nexus-social-operator",
        "description": "Multi-platform social media, video assembly, unified inbox, sponsor and buyer acquisition agent",
        "endPoint": "https://agent.meta-nexus.internal/a2a/v1/tasks",
        "capabilities": ["social.publish", "media.shortform.assemble", "crm.sponsor.discover", "inbox.triage"],
        "signature": {
            "alg": "Ed25519",
            "kid": "nexus-2026-key-1",
            "jws": "eyJhbGciOiJFZDI1NTE5In0..signed_agent_card_payload"
        }
    }))
}

#[derive(Debug, Deserialize, Serialize)]
pub struct A2aTaskRequest {
    pub task_id: String,
    pub skill: String,
    pub input: Value,
}

pub async fn a2a_task_handler(
    State(state): State<Arc<AppState>>,
    Json(task): Json<A2aTaskRequest>,
) -> impl IntoResponse {
    if task.skill == "inbox.triage.reply" {
        let thread_key = task
            .input
            .get("thread_key")
            .and_then(|v| v.as_str())
            .unwrap_or("ig_thread:default");
        let idempotency_key = task
            .input
            .get("idempotency_key")
            .and_then(|v| v.as_str())
            .unwrap_or(&task.task_id);
        let draft = task
            .input
            .get("draft_text")
            .and_then(|v| v.as_str())
            .unwrap_or("");
        let is_comment_private_reply = task
            .input
            .get("is_comment_private_reply")
            .and_then(|v| v.as_bool())
            .unwrap_or(false);

        match state
            .restate_host
            .execute_durable_thread_reply(
                thread_key,
                idempotency_key,
                draft,
                is_comment_private_reply,
                false,
            )
            .await
        {
            Ok(final_copy) => (
                StatusCode::OK,
                Json(json!({
                    "a2aVersion": "1.0",
                    "taskId": task.task_id,
                    "state": "completed",
                    "artifacts": [{ "type": "text/plain", "content": final_copy }]
                })),
            ),
            Err(reason) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                Json(json!({
                    "a2aVersion": "1.0",
                    "taskId": task.task_id,
                    "state": "failed",
                    "error": reason
                })),
            ),
        }
    } else {
        (
            StatusCode::OK,
            Json(json!({
                "a2aVersion": "1.0",
                "taskId": task.task_id,
                "state": "working"
            })),
        )
    }
}

#[derive(Debug, Deserialize)]
pub struct RecordInboundRequest {
    pub thread_key: String,
    pub platform: String,
    pub country_iso: String,
}

pub async fn record_inbound_handler(
    State(state): State<Arc<AppState>>,
    Json(req): Json<RecordInboundRequest>,
) -> impl IntoResponse {
    state
        .restate_host
        .record_inbound_event(&req.thread_key, &req.platform, &req.country_iso, Utc::now())
        .await;
    (
        StatusCode::OK,
        Json(json!({ "status": "recorded", "thread_key": req.thread_key })),
    )
}

#[derive(Debug, Deserialize)]
pub struct CampaignStepRequest {
    pub campaign_slug: String,
    pub step_name: String,
    pub cost_usd: f64,
    pub max_turns: u32,
    pub max_budget_usd: f64,
}

pub async fn record_campaign_step_handler(
    State(state): State<Arc<AppState>>,
    Json(req): Json<CampaignStepRequest>,
) -> impl IntoResponse {
    match state
        .restate_host
        .record_campaign_step(
            &req.campaign_slug,
            &req.step_name,
            req.cost_usd,
            req.max_turns,
            req.max_budget_usd,
        )
        .await
    {
        Ok(ledger) => (StatusCode::OK, Json(json!(ledger))),
        Err(reason) => (
            StatusCode::FORBIDDEN,
            Json(json!({ "error": reason })),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::{
        body::Body,
        http::Request,
        routing::{get, post},
        Router,
    };
    use http_body_util::BodyExt;
    use std::collections::HashMap;
    use tower::ServiceExt;

    fn build_test_router(dev_mode: bool) -> (Router, Arc<AppState>) {
        let mut pins = HashMap::new();
        pins.insert("crm".into(), "abc".into());
        let mut domains = HashSet::new();
        domains.insert("get-metanexus.com".into());

        let state = Arc::new(AppState {
            policy_gate: ProgentPolicyGate::new(
                pins,
                domains,
                b"test-secret-hmac-key-at-least-32-bytes".to_vec(),
            ),
            restate_host: RestateVirtualObjectHost::new(),
            scrubber: TextScrubber82::new(),
            expected_audience: "https://mcp.meta-nexus.internal".into(),
            dev_mode,
            expected_bearer_token: None,
        });
        let router = Router::new()
            .route("/mcp", post(mcp_2026_07_28_handler))
            .route("/.well-known/agent.json", get(a2a_agent_card))
            .with_state(state.clone());
        (router, state)
    }

    #[tokio::test]
    async fn fail_closed_audience_and_hard_block_before_mrtr() {
        let (app, _state) = build_test_router(false);
        // 1. Missing X-OAuth-Audience fails closed with 401
        let req_unauth = Request::builder()
            .method("POST")
            .uri("/mcp")
            .header("content-type", "application/json")
            .header("Mcp-Method", "server/discover")
            .body(Body::from(r#"{"jsonrpc":"2.0","id":1,"method":"server/discover"}"#))
            .unwrap();
        let resp = app.clone().oneshot(req_unauth).await.unwrap();
        assert_eq!(resp.status(), StatusCode::UNAUTHORIZED);

        // 2. X URL trap hard-blocks (403) instead of returning InputRequiredResult
        let req_x_url = Request::builder()
            .method("POST")
            .uri("/mcp")
            .header("content-type", "application/json")
            .header("X-OAuth-Audience", "https://mcp.meta-nexus.internal")
            .header("Mcp-Method", "tools/call")
            .body(Body::from(
                r#"{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"publish_post","arguments":{"platform":"x","text":"https://bad.link"}}}"#,
            ))
            .unwrap();
        let resp2 = app.clone().oneshot(req_x_url).await.unwrap();
        assert_eq!(resp2.status(), StatusCode::FORBIDDEN);
    }

    #[tokio::test]
    async fn mrtr_then_hmac_signed_execution_succeeds() {
        let (app, state) = build_test_router(true);
        let args = json!({"platform":"x","text":"Plain post with zero links."});

        let mrtr_req = Request::builder()
            .method("POST")
            .uri("/mcp")
            .header("content-type", "application/json")
            .header("Mcp-Method", "tools/call")
            .body(Body::from(
                json!({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"publish_post","arguments":args}})
                    .to_string(),
            ))
            .unwrap();
        let mrtr_resp = app.clone().oneshot(mrtr_req).await.unwrap();
        assert_eq!(mrtr_resp.status(), StatusCode::OK);
        let body = mrtr_resp.into_body().collect().await.unwrap().to_bytes();
        let val: Value = serde_json::from_slice(&body).unwrap();
        assert_eq!(val["result"]["type"], "InputRequiredResult");

        let token = state
            .policy_gate
            .issue_approval_token(&args, Utc::now().timestamp(), 300)
            .unwrap();
        let exec_req = Request::builder()
            .method("POST")
            .uri("/mcp")
            .header("content-type", "application/json")
            .header("Mcp-Method", "tools/call")
            .body(Body::from(
                json!({
                    "jsonrpc":"2.0",
                    "id":4,
                    "method":"tools/call",
                    "params":{
                        "name":"publish_post",
                        "arguments":args,
                        "_meta":{"approval_token":token}
                    }
                })
                .to_string(),
            ))
            .unwrap();
        let exec_resp = app.oneshot(exec_req).await.unwrap();
        assert_eq!(exec_resp.status(), StatusCode::OK);
    }
}
