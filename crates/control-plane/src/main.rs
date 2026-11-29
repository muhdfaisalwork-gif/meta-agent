mod platforms;
mod protocols;
mod restate_actors;
mod wasm_host;

use axum::{
    routing::{get, post},
    Router,
};
use policy_core::{ProgentPolicyGate, TextScrubber82};
use protocols::{
    a2a_agent_card, a2a_task_handler, mcp_2026_07_28_handler, oauth_protected_resource_metadata,
    record_campaign_step_handler, record_inbound_handler, AppState,
};
use restate_actors::RestateVirtualObjectHost;
use std::collections::{HashMap, HashSet};
use std::sync::Arc;
use tracing::info;

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt().with_env_filter("info").init();

    let mut pinned_manifests = HashMap::new();
    pinned_manifests.insert(
        "google-workspace-gmail-mcp".to_string(),
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855".to_string(),
    );
    pinned_manifests.insert(
        "twenty-crm-mcp".to_string(),
        "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4".to_string(),
    );

    let mut allowed_cold_domains = HashSet::new();
    allowed_cold_domains.insert("get-metanexus.com".to_string());
    allowed_cold_domains.insert("try-metanexus.co".to_string());

    let dev_mode = std::env::var("NEXUS_DEV_MODE")
        .map(|v| v == "1" || v.eq_ignore_ascii_case("true"))
        .unwrap_or(false);
    let approval_secret = std::env::var("NEXUS_APPROVAL_SECRET")
        .unwrap_or_else(|_| "dev-only-change-me-32-byte-approval-key!".to_string())
        .into_bytes();
    let expected_bearer_token = std::env::var("NEXUS_MCP_BEARER_TOKEN").ok();

    let state = Arc::new(AppState {
        policy_gate: ProgentPolicyGate::new(pinned_manifests, allowed_cold_domains, approval_secret),
        restate_host: RestateVirtualObjectHost::new(),
        scrubber: TextScrubber82::new(),
        expected_audience: std::env::var("NEXUS_MCP_AUDIENCE")
            .unwrap_or_else(|_| "https://mcp.meta-nexus.internal".to_string()),
        dev_mode,
        expected_bearer_token,
    });

    let wasm = wasm_host::WasmPluginSandbox::new(10_000).expect("Failed to initialize Wasmtime");
    let wat = r#"(module (func (export "run_plugin") (param i32 i32) (result i32) local.get 0 local.get 1 i32.add))"#;
    let sum = wasm
        .execute_metered_wat(wat, 40, 2)
        .expect("Wasmtime smoke check failed");
    info!(
        "Wasmtime fuel-metered plugin sandbox verified (40 + 2 = {})",
        sum
    );

    let app = Router::new()
        .route(
            "/.well-known/oauth-protected-resource",
            get(oauth_protected_resource_metadata),
        )
        .route("/mcp", post(mcp_2026_07_28_handler))
        .route("/.well-known/agent.json", get(a2a_agent_card))
        .route("/a2a/v1/tasks", post(a2a_task_handler))
        .route("/api/v2/inbound/record", post(record_inbound_handler))
        .route("/api/v2/campaign/step", post(record_campaign_step_handler))
        .with_state(state);

    let addr = std::env::var("BIND_ADDR").unwrap_or_else(|_| "127.0.0.1:8090".to_string());
    info!(
        "Meta-Nexus Rust Control Plane listening on {} (MCP 2026-07-28 + A2A v1.0)",
        addr
    );
    let listener = tokio::net::TcpListener::bind(&addr).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}
