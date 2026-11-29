use chrono::{DateTime, Duration, Utc};
use serde::{Deserialize, Serialize};
use thiserror::Error;

#[allow(dead_code)]
#[derive(Debug, Error)]
pub enum PlatformStateError {
    #[error("Quota exhausted on {platform}: {metric} ({current}/{limit})")]
    QuotaExhausted {
        platform: String,
        metric: String,
        current: u32,
        limit: u32,
    },
    #[error("Messaging window expired on {platform}: last inbound message was at {last_inbound}, limit is {window_hours}h")]
    WindowExpired {
        platform: String,
        last_inbound: DateTime<Utc>,
        window_hours: i64,
    },
    #[error("Platform geo/compliance block on {platform}: {reason}")]
    ComplianceBlock { platform: String, reason: String },
}

#[allow(dead_code)]
#[derive(Debug, Default, Clone, Serialize, Deserialize)]
pub struct YouTubeQuotaState {
    pub videos_insert_today: u32,      // Cap: 100/day separate bucket (June 1, 2026)
    pub search_list_today: u32,        // Cap: 100/day separate bucket
    pub shared_units_today: u32,       // Cap: 10,000 units/day (resets midnight PT)
    pub unlisted_audit_verified: bool, // Day-one unlisted upload verification flag
}

impl YouTubeQuotaState {
    #[allow(dead_code)]
    pub fn record_video_upload(&mut self, include_captions: bool) -> Result<(), PlatformStateError> {
        if !self.unlisted_audit_verified {
            return Err(PlatformStateError::ComplianceBlock {
                platform: "youtube".into(),
                reason: "Day-1 unlisted upload audit test has not been completed yet".into(),
            });
        }
        if self.videos_insert_today >= 100 {
            return Err(PlatformStateError::QuotaExhausted {
                platform: "youtube".into(),
                metric: "videos.insert".into(),
                current: self.videos_insert_today,
                limit: 100,
            });
        }
        let unit_cost = if include_captions { 400 } else { 0 };
        if self.shared_units_today + unit_cost > 10_000 {
            return Err(PlatformStateError::QuotaExhausted {
                platform: "youtube".into(),
                metric: "shared_units (HTTP 403 quotaExceeded)".into(),
                current: self.shared_units_today,
                limit: 10_000,
            });
        }
        self.videos_insert_today += 1;
        self.shared_units_today += unit_cost;
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ThreadWindowState {
    pub thread_id: String,
    pub platform: String, // instagram, facebook_messenger, whatsapp, tiktok, threads, x, linkedin
    pub recipient_country_iso: String,
    pub last_inbound_at: Option<DateTime<Utc>>,
    pub replies_sent_in_window: u32,
    pub private_reply_sent_for_comment: bool,
    pub bot_disclosure_prepended: bool,
    pub whatsapp_monthly_replies_used: u32,
}

impl ThreadWindowState {
    pub fn validate_outbound_reply(
        &mut self,
        now: DateTime<Utc>,
        is_comment_private_reply: bool,
        is_approved_whatsapp_template: bool,
    ) -> Result<String, PlatformStateError> {
        let last_inbound = self.last_inbound_at.ok_or_else(|| {
            PlatformStateError::ComplianceBlock {
                platform: self.platform.clone(),
                reason: "No cold DM API: outbound DM requires a prior inbound event".into(),
            }
        })?;

        let elapsed = now - last_inbound;
        if elapsed < Duration::zero() {
            return Err(PlatformStateError::ComplianceBlock {
                platform: self.platform.clone(),
                reason: "Inbound timestamp cannot be in the future relative to clock".into(),
            });
        }

        match self.platform.as_str() {
            "instagram" | "facebook_messenger" => {
                if is_comment_private_reply {
                    if elapsed > Duration::days(7) {
                        return Err(PlatformStateError::WindowExpired {
                            platform: self.platform.clone(),
                            last_inbound,
                            window_hours: 24 * 7,
                        });
                    }
                    if self.private_reply_sent_for_comment {
                        return Err(PlatformStateError::QuotaExhausted {
                            platform: self.platform.clone(),
                            metric: "private_reply_per_comment".into(),
                            current: 1,
                            limit: 1,
                        });
                    }
                    self.private_reply_sent_for_comment = true;
                } else if elapsed > Duration::hours(24) {
                    return Err(PlatformStateError::WindowExpired {
                        platform: self.platform.clone(),
                        last_inbound,
                        window_hours: 24,
                    });
                }
            }
            "tiktok" => {
                let blocked_regions = ["US", "GB", "CH", "DE", "FR", "IT", "ES", "NL", "IE", "EEA"];
                if blocked_regions.contains(&self.recipient_country_iso.as_str()) {
                    return Err(PlatformStateError::ComplianceBlock {
                        platform: "tiktok".into(),
                        reason: format!(
                            "TikTok Business DMs blocked in {} (fall back to public comment reply)",
                            self.recipient_country_iso
                        ),
                    });
                }
                if elapsed > Duration::hours(48) {
                    return Err(PlatformStateError::WindowExpired {
                        platform: "tiktok".into(),
                        last_inbound,
                        window_hours: 48,
                    });
                }
                if self.replies_sent_in_window >= 10 {
                    return Err(PlatformStateError::QuotaExhausted {
                        platform: "tiktok".into(),
                        metric: "replies_per_48h_window".into(),
                        current: self.replies_sent_in_window,
                        limit: 10,
                    });
                }
            }
            "whatsapp" => {
                if elapsed > Duration::hours(24) && !is_approved_whatsapp_template {
                    return Err(PlatformStateError::WindowExpired {
                        platform: "whatsapp".into(),
                        last_inbound,
                        window_hours: 24,
                    });
                }
                self.whatsapp_monthly_replies_used += 1;
            }
            _ => {}
        }

        self.replies_sent_in_window += 1;

        let disclosure_prefix = if !self.bot_disclosure_prepended
            && ["US", "DE", "FR", "GB"].contains(&self.recipient_country_iso.as_str())
        {
            self.bot_disclosure_prepended = true;
            "[Automated AI Assistant] "
        } else {
            ""
        };

        Ok(disclosure_prefix.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn youtube_requires_audit_and_caps_buckets() {
        let mut yt = YouTubeQuotaState::default();
        assert!(yt.record_video_upload(false).is_err());
        yt.unlisted_audit_verified = true;
        assert!(yt.record_video_upload(true).is_ok());
        assert_eq!(yt.videos_insert_today, 1);
        assert_eq!(yt.shared_units_today, 400);
    }

    #[test]
    fn tiktok_blocks_us_dm_and_caps_48h_replies() {
        let now = Utc::now();
        let mut us_thread = ThreadWindowState {
            thread_id: "tt:1".into(),
            platform: "tiktok".into(),
            recipient_country_iso: "US".into(),
            last_inbound_at: Some(now),
            replies_sent_in_window: 0,
            private_reply_sent_for_comment: false,
            bot_disclosure_prepended: false,
            whatsapp_monthly_replies_used: 0,
        };
        assert!(us_thread.validate_outbound_reply(now, false, false).is_err());

        let mut sg_thread = ThreadWindowState {
            recipient_country_iso: "SG".into(),
            ..us_thread
        };
        assert!(sg_thread.validate_outbound_reply(now, false, false).is_ok());
    }

    #[test]
    fn instagram_single_private_reply_within_7d() {
        let now = Utc::now();
        let mut ig = ThreadWindowState {
            thread_id: "ig:1".into(),
            platform: "instagram".into(),
            recipient_country_iso: "US".into(),
            last_inbound_at: Some(now - Duration::days(2)),
            replies_sent_in_window: 0,
            private_reply_sent_for_comment: false,
            bot_disclosure_prepended: false,
            whatsapp_monthly_replies_used: 0,
        };
        let first = ig.validate_outbound_reply(now, true, false).unwrap();
        assert_eq!(first, "[Automated AI Assistant] ");
        assert!(ig.validate_outbound_reply(now, true, false).is_err());
    }
}
