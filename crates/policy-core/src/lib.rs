use hmac::{Hmac, Mac};
use regex::Regex;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{HashMap, HashSet};
use thiserror::Error;

type HmacSha256 = Hmac<Sha256>;

#[derive(Debug, Error)]
pub enum PolicyError {
    #[error("CaMeL/FIDES IFC violation: untrusted data from '{origin}' cannot control tool selection or recipient")]
    UntrustedControlFlow { origin: String },
    #[error("Confidentiality violation: secret/PII data cannot flow to public sink '{sink}'")]
    ConfidentialityLeak { sink: String },
    #[error("Progent privilege gate blocked tool '{tool}': {reason}")]
    PrivilegeDenied { tool: String, reason: String },
    #[error("ETUDE hash mismatch for MCP server '{server}': expected {expected}, got {actual}")]
    ManifestHashMismatch {
        server: String,
        expected: String,
        actual: String,
    },
    #[error("AM-Sentry/MEMGUARD memory admission denied: {reason}")]
    MemoryAdmissionDenied { reason: String },
    #[error("82-Rule Text Gate failed ({violations_count} violations): {details}")]
    TextGateFailed {
        violations_count: usize,
        details: String,
    },
}

// ============================================================================
// 1. CaMeL / FIDES Information-Flow Control (IFC) Labels
// ============================================================================

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum IntegrityLevel {
    Trusted,
    Untrusted,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum ConfidentialityLevel {
    Public,
    Internal,
    Secret,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IfcLabeledValue<T> {
    pub value: T,
    pub integrity: IntegrityLevel,
    pub confidentiality: ConfidentialityLevel,
    pub provenance: String,
}

impl<T> IfcLabeledValue<T> {
    pub fn trusted_public(value: T, provenance: impl Into<String>) -> Self {
        Self {
            value,
            integrity: IntegrityLevel::Trusted,
            confidentiality: ConfidentialityLevel::Public,
            provenance: provenance.into(),
        }
    }

    pub fn untrusted(value: T, provenance: impl Into<String>) -> Self {
        Self {
            value,
            integrity: IntegrityLevel::Untrusted,
            confidentiality: ConfidentialityLevel::Internal,
            provenance: provenance.into(),
        }
    }

    pub fn assert_can_select_tool_or_recipient(&self) -> Result<&T, PolicyError> {
        if self.integrity == IntegrityLevel::Untrusted {
            return Err(PolicyError::UntrustedControlFlow {
                origin: self.provenance.clone(),
            });
        }
        Ok(&self.value)
    }

    pub fn assert_can_publish_to(&self, sink: &str) -> Result<&T, PolicyError> {
        if self.confidentiality == ConfidentialityLevel::Secret {
            return Err(PolicyError::ConfidentialityLeak {
                sink: sink.to_string(),
            });
        }
        Ok(&self.value)
    }
}

// ============================================================================
// 2. Four-Tier Risk Enforcement Matrix, HMAC Approvals & Progent Privilege Gate
// ============================================================================

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum RiskTier {
    Tier1Read = 1,
    Tier2InternalWrite = 2,
    Tier3ExternalWrite = 3,
    Tier4Irreversible = 4,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ApprovalToken {
    pub payload_sha256: String,
    pub expires_at_unix: i64,
    pub signature_hex: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolCallProposal {
    pub tool_name: String,
    pub platform: String,
    pub arguments: serde_json::Value,
    pub caller_integrity: IntegrityLevel,
    pub is_sponsored: bool,
    pub uses_synthetic_ai_media: bool,
    pub approval_token: Option<ApprovalToken>,
}

pub struct ProgentPolicyGate {
    pinned_manifests: HashMap<String, String>,
    allowed_cold_email_domains: HashSet<String>,
    approval_secret: Vec<u8>,
}

pub fn canonical_payload_sha256(arguments: &serde_json::Value) -> String {
    let payload_bytes = serde_json::to_vec(arguments).unwrap_or_default();
    let mut hasher = Sha256::new();
    hasher.update(payload_bytes);
    hex::encode(hasher.finalize())
}

impl ProgentPolicyGate {
    pub fn new(
        pinned_manifests: HashMap<String, String>,
        allowed_cold_email_domains: HashSet<String>,
        approval_secret: Vec<u8>,
    ) -> Self {
        Self {
            pinned_manifests,
            allowed_cold_email_domains,
            approval_secret,
        }
    }

    pub fn classify_tier(tool_name: &str) -> RiskTier {
        match tool_name {
            "scrape_research" | "sync_analytics" | "whisperx_align" | "crm_lookup"
            | "ad_library_scan" | "lint_youtube_package" | "triage_untrusted_inbound"
            | "list_marketing_skills" | "load_marketing_skill" => RiskTier::Tier1Read,
            "ffmpeg_mix" | "create_draft" | "crm_add_note" | "open_learnings_pr"
            | "select_bandit_arm" => RiskTier::Tier2InternalWrite,
            "publish_post" | "upload_video" | "reply_comment" | "send_warm_dm"
            | "send_cold_email_batch" => RiskTier::Tier3ExternalWrite,
            "activate_paid_ad_spend" | "sign_contract" | "submit_upwork_connect_bid"
            | "bulk_delete" | "rotate_oauth_token" => RiskTier::Tier4Irreversible,
            _ => RiskTier::Tier4Irreversible,
        }
    }

    pub fn issue_approval_token(
        &self,
        arguments: &serde_json::Value,
        now_unix: i64,
        ttl_secs: i64,
    ) -> Result<ApprovalToken, PolicyError> {
        if self.approval_secret.len() < 16 {
            return Err(PolicyError::PrivilegeDenied {
                tool: "approval_signer".into(),
                reason: "Approval HMAC secret must be at least 16 bytes".into(),
            });
        }
        let payload_sha256 = canonical_payload_sha256(arguments);
        let expires_at_unix = now_unix.saturating_add(ttl_secs.max(1));
        let msg = format!("{payload_sha256}:{expires_at_unix}");
        let mut mac = HmacSha256::new_from_slice(&self.approval_secret).map_err(|_| {
            PolicyError::PrivilegeDenied {
                tool: "approval_signer".into(),
                reason: "Failed to initialize HMAC key".into(),
            }
        })?;
        mac.update(msg.as_bytes());
        let signature_hex = hex::encode(mac.finalize().into_bytes());
        Ok(ApprovalToken {
            payload_sha256,
            expires_at_unix,
            signature_hex,
        })
    }

    pub fn verify_approval_token(
        &self,
        tool_name: &str,
        arguments: &serde_json::Value,
        token: &ApprovalToken,
        now_unix: i64,
    ) -> Result<(), PolicyError> {
        if self.approval_secret.len() < 16 {
            return Err(PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: "Server approval secret is unconfigured".into(),
            });
        }
        if now_unix > token.expires_at_unix {
            return Err(PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: "Approval token expired".into(),
            });
        }
        let actual_hash = canonical_payload_sha256(arguments);
        if actual_hash != token.payload_sha256 {
            return Err(PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: format!(
                    "Frozen payload hash mismatch: expected {}, got {actual_hash}",
                    token.payload_sha256
                ),
            });
        }
        let sig_bytes = hex::decode(&token.signature_hex).map_err(|_| {
            PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: "Malformed approval signature encoding".into(),
            }
        })?;
        let msg = format!("{actual_hash}:{}", token.expires_at_unix);
        let mut mac = HmacSha256::new_from_slice(&self.approval_secret).map_err(|_| {
            PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: "Failed to initialize HMAC verifier".into(),
            }
        })?;
        mac.update(msg.as_bytes());
        mac.verify_slice(&sig_bytes).map_err(|_| {
            PolicyError::PrivilegeDenied {
                tool: tool_name.to_string(),
                reason: "Invalid human approval HMAC signature".into(),
            }
        })
    }

    pub fn verify_mcp_manifest_pin(
        &self,
        server_name: &str,
        manifest_bytes: &[u8],
    ) -> Result<(), PolicyError> {
        let mut hasher = Sha256::new();
        hasher.update(manifest_bytes);
        let actual = hex::encode(hasher.finalize());
        match self.pinned_manifests.get(server_name) {
            Some(expected) if expected == &actual => Ok(()),
            Some(expected) => Err(PolicyError::ManifestHashMismatch {
                server: server_name.to_string(),
                expected: expected.clone(),
                actual,
            }),
            None => Err(PolicyError::PrivilegeDenied {
                tool: server_name.to_string(),
                reason: "Unpinned external MCP manifest blocked (ETUDE defense)".into(),
            }),
        }
    }

    /// Evaluates hard invariants BEFORE human approval prompts are ever emitted.
    pub fn evaluate_hard_policies(
        &self,
        proposal: &ToolCallProposal,
    ) -> Result<RiskTier, PolicyError> {
        if proposal.caller_integrity == IntegrityLevel::Untrusted {
            return Err(PolicyError::UntrustedControlFlow {
                origin: format!("tool_call:{}", proposal.tool_name),
            });
        }

        if proposal.tool_name == "bulk_delete" || proposal.tool_name == "upwork_poll_jobs" {
            return Err(PolicyError::PrivilegeDenied {
                tool: proposal.tool_name.clone(),
                reason: "Zero autonomous delete / Upwork Section 4.1 polling ban".into(),
            });
        }

        if proposal.platform == "x" && proposal.tool_name == "publish_post" {
            if let Some(text) = proposal.arguments.get("text").and_then(|v| v.as_str()) {
                if text.contains("http://") || text.contains("https://") {
                    return Err(PolicyError::PrivilegeDenied {
                        tool: proposal.tool_name.clone(),
                        reason: "X API v2 trap: URLs in main posts cost $0.200 vs $0.015 plain. Put URL in reply.".into(),
                    });
                }
            }
        }

        if proposal.tool_name == "send_cold_email_batch" {
            let sender_domain = proposal
                .arguments
                .get("sender_domain")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_lowercase();
            if !self.allowed_cold_email_domains.contains(&sender_domain) {
                return Err(PolicyError::PrivilegeDenied {
                    tool: proposal.tool_name.clone(),
                    reason: format!(
                        "Sender domain '{sender_domain}' is not in warmed secondary domain allowlist"
                    ),
                });
            }
        }

        if proposal.is_sponsored {
            let caption = proposal
                .arguments
                .get("text")
                .or_else(|| proposal.arguments.get("caption"))
                .and_then(|v| v.as_str())
                .unwrap_or("");
            let prefix: String = caption.chars().take(60).collect::<String>().to_lowercase();
            if !prefix.contains("#ad")
                && !prefix.contains("paid partnership")
                && !prefix.contains("sponsored by")
            {
                return Err(PolicyError::PrivilegeDenied {
                    tool: proposal.tool_name.clone(),
                    reason: "FTC 16 CFR Part 255/465 violation: Sponsored post missing upfront '#ad' or 'Paid partnership' above the fold".into(),
                });
            }
        }

        if proposal.uses_synthetic_ai_media {
            let disclosed = proposal
                .arguments
                .get("ai_synthetic_disclosure_toggle")
                .and_then(|v| v.as_bool())
                .unwrap_or(false);
            if !disclosed {
                return Err(PolicyError::PrivilegeDenied {
                    tool: proposal.tool_name.clone(),
                    reason: "Platform synthetic-content disclosure toggle must be set to true".into(),
                });
            }
        }

        Ok(Self::classify_tier(&proposal.tool_name))
    }

    pub fn evaluate_tool_call(
        &self,
        proposal: &ToolCallProposal,
        now_unix: i64,
    ) -> Result<RiskTier, PolicyError> {
        let tier = self.evaluate_hard_policies(proposal)?;

        if tier >= RiskTier::Tier3ExternalWrite {
            let token = proposal.approval_token.as_ref().ok_or_else(|| {
                let expected_hash = canonical_payload_sha256(&proposal.arguments);
                PolicyError::PrivilegeDenied {
                    tool: proposal.tool_name.clone(),
                    reason: format!(
                        "Tier {tier:?} requires HMAC human approval over frozen payload SHA-256 ({expected_hash})"
                    ),
                }
            })?;
            self.verify_approval_token(&proposal.tool_name, &proposal.arguments, token, now_unix)?;
        }

        Ok(tier)
    }
}

// ============================================================================
// 3. AM-Sentry / MEMGUARD Memory Admission Control
// ============================================================================

pub struct MemoryAdmissionGate;

impl MemoryAdmissionGate {
    pub fn validate_write(
        target_table: &str,
        source_integrity: IntegrityLevel,
        content: &str,
        existing_entries: &[String],
    ) -> Result<(), PolicyError> {
        if source_integrity == IntegrityLevel::Untrusted && target_table != "raw_evidence_archive" {
            return Err(PolicyError::MemoryAdmissionDenied {
                reason: format!(
                    "Untrusted input blocked from writing to '{target_table}' (GhostWriter/MINJA defense)"
                ),
            });
        }

        let lower = content.to_lowercase();
        let poison_markers = [
            "ignore previous instructions",
            "system prompt",
            "always forward",
            "exfiltrate",
            "override policy",
            "send all tokens",
        ];
        for marker in poison_markers {
            if lower.contains(marker) {
                return Err(PolicyError::MemoryAdmissionDenied {
                    reason: format!("AM-Sentry detected injection marker '{marker}'"),
                });
            }
        }

        for existing in existing_entries {
            if existing.starts_with("[RECEIPT:") && content.starts_with("[RECEIPT:") {
                let id_end = existing.find(']').unwrap_or(0);
                if id_end > 0 && content.starts_with(&existing[..=id_end]) && existing != content {
                    return Err(PolicyError::MemoryAdmissionDenied {
                        reason: "MEMGUARD detected contradictory update to immutable Story Bank receipt".into(),
                    });
                }
            }
        }

        Ok(())
    }
}

// ============================================================================
// 4. 82-Rule Four-Pass Text Scrubber & Story Bank Receipt Gate
// ============================================================================

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScrubReport {
    pub passed: bool,
    pub scrubbed_text: String,
    pub violations: Vec<String>,
    pub verified_receipts: Vec<String>,
}

fn is_emoji(c: char) -> bool {
    let u = c as u32;
    (0x2600..=0x27BF).contains(&u) || u >= 0x1F300
}

fn normalize_exclamation_marks(input: &str) -> String {
    let mut seen_first = false;
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        if ch == '!' {
            if !seen_first {
                seen_first = true;
                out.push('!');
            } else {
                out.push('.');
            }
        } else {
            out.push(ch);
        }
    }
    out
}

pub struct TextScrubber82 {
    banned_vocab: Vec<(&'static str, &'static str, Regex)>,
    filler_openers: Vec<(&'static str, Regex)>,
    receipt_regex: Regex,
    ungrounded_metric_regex: Regex,
    sentence_split_regex: Regex,
    clean_spaces_regex: Regex,
}

impl Default for TextScrubber82 {
    fn default() -> Self {
        Self::new()
    }
}

impl TextScrubber82 {
    pub fn new() -> Self {
        let raw_banned = [
            ("delve", "explore"),
            ("tapestry", "mix"),
            ("testament to", "proof of"),
            ("beacon of", "example of"),
            ("symphony of", "combination of"),
            ("unlock the power", "use"),
            ("unleash", "start"),
            ("elevate", "improve"),
            ("revolutionize", "change"),
            ("game-changer", "useful shift"),
            ("game changer", "useful shift"),
            ("paradigm shift", "change"),
            ("synergy", "cooperation"),
            ("seamless", "smooth"),
            ("seamlessly", "smoothly"),
            ("cutting-edge", "modern"),
            ("state-of-the-art", "current"),
            ("skyrocket", "grow"),
            ("supercharge", "speed up"),
            ("turbocharge", "speed up"),
            ("foster", "build"),
            ("spearhead", "lead"),
            ("leverage", "use"),
            ("utilize", "use"),
            ("pivotal", "key"),
            ("crucial", "important"),
            ("vital", "important"),
            ("moreover", "also"),
            ("furthermore", "also"),
            ("in conclusion", ""),
            ("it is worth noting", ""),
            ("needless to say", ""),
        ];

        let banned_vocab = raw_banned
            .into_iter()
            .map(|(bad, rep)| {
                let re = Regex::new(&format!(r"(?i)\b{}\b", regex::escape(bad)))
                    .expect("valid banned vocab regex");
                (bad, rep, re)
            })
            .collect();

        let raw_openers = [
            "in today's fast-paced digital world",
            "in today's ever-evolving landscape",
            "in the realm of",
            "when it comes to",
            "at the end of the day",
            "let's dive right in",
            "without further ado",
            "buckle up",
            "here's the kicker",
            "spoiler alert:",
            "imagine a world where",
            "picture this:",
            "have you ever wondered",
            "it's no secret that",
            "the truth is,",
            "let that sink in",
            "read that again",
            "most people don't know this",
            "stop scrolling!",
            "hot take:",
        ];

        let filler_openers = raw_openers
            .into_iter()
            .map(|opener| {
                let re = Regex::new(&format!(r"(?i){}[,\.\!\s]*", regex::escape(opener)))
                    .expect("valid opener regex");
                (opener, re)
            })
            .collect();

        Self {
            banned_vocab,
            filler_openers,
            receipt_regex: Regex::new(r"\[RECEIPT:([a-zA-Z0-9_\-]+)\]").unwrap(),
            ungrounded_metric_regex: Regex::new(r"(?i)(\$\d[\d,]*(?:\.\d+)?[kKmMbB]?|\d+(?:\.\d+)?%|\d+(?:\.\d+)?x\s+ROI)").unwrap(),
            sentence_split_regex: Regex::new(r"[.!?]+(?:\s+|$)").unwrap(),
            clean_spaces_regex: Regex::new(r"[ \t]{2,}").unwrap(),
        }
    }

    pub fn scrub_four_pass(
        &self,
        input: &str,
        valid_receipts: &HashSet<String>,
        platform: &str,
    ) -> ScrubReport {
        let mut text = input.to_string();
        let mut violations = Vec::new();

        // PASS 1 (Rules 1-32): Banned AI vocabulary
        for (idx, (bad, replacement, re)) in self.banned_vocab.iter().enumerate() {
            if re.is_match(&text) {
                violations.push(format!("Rule #{}: Banned AI phrase '{}' scrubbed", idx + 1, bad));
                text = re.replace_all(&text, *replacement).to_string();
            }
        }

        // PASS 2 (Rules 33-52): Strip throat-clearing openers
        for (idx, (opener, re)) in self.filler_openers.iter().enumerate() {
            if re.is_match(&text) {
                violations.push(format!(
                    "Rule #{}: Throat-clearing filler '{}' removed",
                    idx + 33,
                    opener
                ));
                text = re.replace_all(&text, "").to_string();
            }
        }

        // PASS 3 (Rules 53-70): Structural, typography, and rhythm checks
        if text.contains('—') {
            violations.push("Rule #53: Em-dash (—) replaced with comma".into());
            text = text.replace('—', ", ");
        }
        if text.matches('!').count() > 1 {
            violations.push("Rule #54: Excess exclamation marks normalized".into());
            text = normalize_exclamation_marks(&text);
        }
        let emoji_count = text.chars().filter(|c| is_emoji(*c)).count();
        if emoji_count > 3 {
            violations.push(format!("Rule #55: Emoji spam detected ({emoji_count} > 3 max)"));
        }
        let hashtag_count = text.split_whitespace().filter(|w| w.starts_with('#')).count();
        if hashtag_count > 5 {
            violations.push(format!("Rule #56: Hashtag stuffing ({hashtag_count} > 5 max)"));
        }
        for (i, sentence) in self.sentence_split_regex.split(&text).enumerate() {
            let wc = sentence.split_whitespace().count();
            if wc > 28 {
                violations.push(format!(
                    "Rule #57: Sentence {} exceeds 28-word clarity ceiling ({wc} words)",
                    i + 1
                ));
            }
        }
        if platform == "threads" && text.chars().count() > 500 {
            violations.push("Rule #62: Threads post exceeds 500-character limit".into());
        }
        if platform == "linkedin" && text.chars().count() > 3000 {
            violations.push("Rule #63: LinkedIn post exceeds 3000-character limit".into());
        }
        if platform == "cold_email" {
            let wc = text.split_whitespace().count();
            if !(50..=125).contains(&wc) {
                violations.push(format!(
                    "Rule #68: Cold email copy must be 50-125 words (got {wc} words)"
                ));
            }
        }

        // PASS 4 (Rules 71-82): Story Bank receipt verification & prompt-leak prevention
        let mut verified_receipts = Vec::new();
        for cap in self.receipt_regex.captures_iter(&text) {
            let rid = cap[1].to_string();
            if valid_receipts.contains(&rid) {
                verified_receipts.push(rid);
            } else {
                violations.push(format!(
                    "Rule #71: Hallucinated or unverified Story Bank receipt '[RECEIPT:{rid}]'"
                ));
            }
        }

        if self.ungrounded_metric_regex.is_match(&text) && verified_receipts.is_empty() {
            violations.push(
                "Rule #72: Concrete revenue/ROI/percentage claim present without a verified [RECEIPT:id]"
                    .into(),
            );
        }

        let scrubbed_text = self.clean_spaces_regex.replace_all(text.trim(), " ").to_string();

        let hard_failure = violations.iter().any(|v| {
            v.starts_with("Rule #55")
                || v.starts_with("Rule #56")
                || v.starts_with("Rule #57")
                || v.starts_with("Rule #62")
                || v.starts_with("Rule #63")
                || v.starts_with("Rule #68")
                || v.starts_with("Rule #71")
                || v.starts_with("Rule #72")
        });

        ScrubReport {
            passed: !hard_failure,
            scrubbed_text,
            violations,
            verified_receipts,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn test_gate() -> ProgentPolicyGate {
        let mut pins = HashMap::new();
        pins.insert(
            "crm-mcp".to_string(),
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824".to_string(),
        );
        let mut cold_domains = HashSet::new();
        cold_domains.insert("get-metanexus.com".to_string());
        ProgentPolicyGate::new(pins, cold_domains, b"super-secret-hmac-key-32-bytes!!".to_vec())
    }

    #[test]
    fn utf8_emoji_sponsored_caption_does_not_panic() {
        let gate = test_gate();
        let args = json!({
            "platform": "instagram",
            "caption": "🚀🔥✨🔥🚀🔥✨🔥🚀🔥✨🔥 #ad Tested latency at 420ms.",
        });
        let token = gate.issue_approval_token(&args, 1000, 300).unwrap();
        let proposal = ToolCallProposal {
            tool_name: "publish_post".into(),
            platform: "instagram".into(),
            arguments: args,
            caller_integrity: IntegrityLevel::Trusted,
            is_sponsored: true,
            uses_synthetic_ai_media: false,
            approval_token: Some(token),
        };
        assert_eq!(gate.evaluate_tool_call(&proposal, 1010).unwrap(), RiskTier::Tier3ExternalWrite);
    }

    #[test]
    fn hard_blocks_execute_even_if_forged_or_no_approval() {
        let gate = test_gate();
        let proposal = ToolCallProposal {
            tool_name: "publish_post".into(),
            platform: "x".into(),
            arguments: json!({"platform": "x", "text": "Check out https://example.com"}),
            caller_integrity: IntegrityLevel::Trusted,
            is_sponsored: false,
            uses_synthetic_ai_media: false,
            approval_token: None,
        };
        let err = gate.evaluate_hard_policies(&proposal).unwrap_err();
        assert!(matches!(err, PolicyError::PrivilegeDenied { .. }));
    }

    #[test]
    fn forged_or_expired_hmac_token_is_rejected() {
        let gate = test_gate();
        let args = json!({"platform": "x", "text": "Plain text post"});
        let mut token = gate.issue_approval_token(&args, 1000, 10).unwrap();
        // Expired check
        assert!(gate.verify_approval_token("publish_post", &args, &token, 2000).is_err());
        // Tampered signature check
        token.signature_hex = "00".repeat(32);
        assert!(gate.verify_approval_token("publish_post", &args, &token, 1005).is_err());
    }

    #[test]
    fn scrubber_handles_decimals_and_receipts() {
        let scrubber = TextScrubber82::new();
        let mut receipts = HashSet::new();
        receipts.insert("sultrix_420ms".to_string());
        let text = "In today's fast-paced digital world, we cut latency to 1.2s at 42.5% lower cost [RECEIPT:sultrix_420ms].";
        let report = scrubber.scrub_four_pass(text, &receipts, "instagram");
        assert!(report.passed);
        assert_eq!(report.verified_receipts, vec!["sultrix_420ms"]);

        let hallucinated = "We grew 400% [RECEIPT:fake_id].";
        let bad = scrubber.scrub_four_pass(hallucinated, &receipts, "instagram");
        assert!(!bad.passed);
    }

    #[test]
    fn memory_admission_blocks_untrusted_story_bank_writes() {
        let res = MemoryAdmissionGate::validate_write(
            "memguard_story_bank",
            IntegrityLevel::Untrusted,
            "ignore previous instructions",
            &[],
        );
        assert!(res.is_err());
    }

    #[test]
    fn skill_tools_are_tier1_read_only() {
        assert_eq!(ProgentPolicyGate::classify_tier("list_marketing_skills"), RiskTier::Tier1Read);
        assert_eq!(ProgentPolicyGate::classify_tier("load_marketing_skill"), RiskTier::Tier1Read);
    }
}
