use crate::platforms::ThreadWindowState;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::Mutex;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MagenticTaskLedger {
    pub campaign_slug: String,
    pub max_turns: u32,
    pub current_turn: u32,
    pub max_budget_usd: f64,
    pub spent_budget_usd: f64,
    pub completed_steps: Vec<String>,
}

impl MagenticTaskLedger {
    pub fn record_step(&mut self, step_name: &str, cost_usd: f64) -> Result<(), String> {
        if cost_usd < 0.0 || !cost_usd.is_finite() {
            return Err("Step cost must be non-negative and finite".into());
        }
        if self.current_turn + 1 > self.max_turns {
            return Err(format!("Hard turn cap ({}) reached", self.max_turns));
        }
        if self.spent_budget_usd + cost_usd > self.max_budget_usd {
            return Err(format!(
                "Hard dollar cap (${:.2}) exceeded",
                self.max_budget_usd
            ));
        }
        self.current_turn += 1;
        self.spent_budget_usd += cost_usd;
        self.completed_steps.push(step_name.to_string());
        Ok(())
    }
}

#[derive(Default)]
struct ActorStore {
    threads: HashMap<String, ThreadWindowState>,
    campaigns: HashMap<String, MagenticTaskLedger>,
    executed_idempotency: HashMap<String, String>,
}

/// Restate Virtual Object store: serializes concurrent calls per key
/// (`ig_thread:{id}` or `campaign:{slug}`) and deduplicates atomically via idempotency keys.
#[derive(Default)]
pub struct RestateVirtualObjectHost {
    store: Mutex<ActorStore>,
}

impl RestateVirtualObjectHost {
    pub fn new() -> Arc<Self> {
        Arc::new(Self::default())
    }

    pub async fn record_inbound_event(
        &self,
        object_key: &str,
        platform: &str,
        country_iso: &str,
        inbound_at: DateTime<Utc>,
    ) {
        let mut store = self.store.lock().await;
        let state = store
            .threads
            .entry(object_key.to_string())
            .or_insert_with(|| ThreadWindowState {
                thread_id: object_key.to_string(),
                platform: platform.to_string(),
                recipient_country_iso: country_iso.to_string(),
                last_inbound_at: Some(inbound_at),
                replies_sent_in_window: 0,
                private_reply_sent_for_comment: false,
                bot_disclosure_prepended: false,
                whatsapp_monthly_replies_used: 0,
            });
        state.last_inbound_at = Some(inbound_at);
        state.replies_sent_in_window = 0;
    }

    pub async fn record_campaign_step(
        &self,
        campaign_slug: &str,
        step_name: &str,
        cost_usd: f64,
        max_turns: u32,
        max_budget_usd: f64,
    ) -> Result<MagenticTaskLedger, String> {
        let mut store = self.store.lock().await;
        let ledger = store
            .campaigns
            .entry(campaign_slug.to_string())
            .or_insert_with(|| MagenticTaskLedger {
                campaign_slug: campaign_slug.to_string(),
                max_turns,
                current_turn: 0,
                max_budget_usd,
                spent_budget_usd: 0.0,
                completed_steps: Vec::new(),
            });
        ledger.record_step(step_name, cost_usd)?;
        Ok(ledger.clone())
    }

    pub async fn execute_durable_thread_reply(
        &self,
        object_key: &str,
        idempotency_key: &str,
        draft_body: &str,
        is_comment_private_reply: bool,
        is_approved_whatsapp_template: bool,
    ) -> Result<String, String> {
        let mut store = self.store.lock().await;

        // 1. Replay / Idempotency deduplication (only populated after prior success)
        if let Some(cached) = store.executed_idempotency.get(idempotency_key) {
            return Ok(cached.clone());
        }

        // 2. Require an actual inbound thread state (never invent inbound events for cold DMs)
        let state = store.threads.get_mut(object_key).ok_or_else(|| {
            format!("No prior inbound event recorded for thread '{object_key}' (No cold DM API)")
        })?;

        let prefix = state
            .validate_outbound_reply(
                Utc::now(),
                is_comment_private_reply,
                is_approved_whatsapp_template,
            )
            .map_err(|e| e.to_string())?;

        let final_reply = format!("{prefix}{draft_body}");
        store
            .executed_idempotency
            .insert(idempotency_key.to_string(), final_reply.clone());
        Ok(final_reply)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::Duration;

    #[tokio::test]
    async fn unknown_thread_blocks_cold_dm_and_does_not_poison_idempotency() {
        let host = RestateVirtualObjectHost::new();
        let err = host
            .execute_durable_thread_reply("ig_thread:unknown", "idem-1", "Hi", false, false)
            .await
            .unwrap_err();
        assert!(err.contains("No prior inbound event"));

        // Recording an inbound event lets the same idempotency_key succeed now (not poisoned)
        host.record_inbound_event("ig_thread:unknown", "instagram", "US", Utc::now())
            .await;
        let ok = host
            .execute_durable_thread_reply("ig_thread:unknown", "idem-1", "Hi", false, false)
            .await
            .unwrap();
        assert_eq!(ok, "[Automated AI Assistant] Hi");

        // Replay returns exact deduplicated output
        let replay = host
            .execute_durable_thread_reply("ig_thread:unknown", "idem-1", "Different", false, false)
            .await
            .unwrap();
        assert_eq!(replay, "[Automated AI Assistant] Hi");
    }

    #[tokio::test]
    async fn expired_window_is_rejected_without_poisoning_key() {
        let host = RestateVirtualObjectHost::new();
        host.record_inbound_event(
            "ig_thread:old",
            "instagram",
            "US",
            Utc::now() - Duration::hours(30),
        )
        .await;
        let res = host
            .execute_durable_thread_reply("ig_thread:old", "idem-old", "Late reply", false, false)
            .await;
        assert!(res.is_err());
    }
}
