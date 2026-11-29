"""
Revenue, Sponsor Discovery, Buyer-Intent Scoring, Upwork Webhook Filtering,
and Cold Email Hygiene Validators.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class SponsorReadExtraction:
    brand_domain: str
    promo_code: Optional[str]
    timestamp_sec: int
    source_video_id: str


@dataclass
class EnrichedContact:
    email: str
    source_step: str  # 'apollo', 'hunter', or 'press_page'
    verified: bool


@dataclass
class UpworkWebhookAlert:
    job_id: str
    title: str
    description: str
    client_payment_verified: bool
    client_hire_rate_pct: float
    client_total_spent_usd: float
    connects_required: int


_URL_DOMAIN_RE = re.compile(r"https?://(?:www\.)?([a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)+)(?:/([^\s\)\?#]+))?")
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
_EXCLUDED_SOCIAL_DOMAINS = {"youtube.com", "youtu.be", "instagram.com", "twitter.com", "x.com", "t.co"}
_SPONSOR_MARKERS = (
    "sponsored by",
    "thanks to",
    "brought to you by",
    "use code",
    "special thanks to",
)


def extract_sponsors_from_transcript(
    video_id: str,
    description_text: str,
    transcript_segments: List[Dict],
) -> List[SponsorReadExtraction]:
    """Extracts deduplicated active sponsor domains, promo codes, and read timestamps."""
    domains = _URL_DOMAIN_RE.findall(description_text or "")
    extractions: List[SponsorReadExtraction] = []
    seen_pairs: Set[Tuple[str, str]] = set()

    for seg in transcript_segments:
        text_lower = str(seg.get("text", "")).lower()
        if any(marker in text_lower for marker in _SPONSOR_MARKERS):
            for dom, path in domains:
                clean_dom = dom.lower()
                if clean_dom.startswith("www."):
                    clean_dom = clean_dom[4:]
                if clean_dom in _EXCLUDED_SOCIAL_DOMAINS:
                    continue
                pair = (clean_dom, video_id)
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                extractions.append(
                    SponsorReadExtraction(
                        brand_domain=clean_dom,
                        promo_code=path if path and len(path) <= 20 else None,
                        timestamp_sec=int(seg.get("start", 0)),
                        source_video_id=video_id,
                    )
                )
    return extractions


def draft_80_word_sponsor_pitch(
    brand_name: str,
    competitor_channel_name: str,
    trailing_30d_engaged_views: int,
    trailing_30d_ctr_pct: float,
    trailing_30d_avd_min: float,
    receipt_id: str,
    postal_address: str,
) -> str:
    """
    Drafts a plain-text 50-125 word sponsor pitch grounded in live trailing-30-day YouTube Analytics
    and Story Bank receipts, including mandatory postal address and plain opt-out.
    """
    return (
        f"Hi {brand_name} Partnerships team,\n\n"
        f"Saw your recent sponsorship integration on {competitor_channel_name}. "
        f"Over the past 30 days, our channel generated {trailing_30d_engaged_views:,} engagedViews "
        f"with a {trailing_30d_ctr_pct:.1f}% CTR and {trailing_30d_avd_min:.1f}-minute average view duration "
        f"[RECEIPT:{receipt_id}].\n\n"
        f"We have one 60-second mid-roll slot open next Thursday for a hands-on {brand_name} walkthrough. "
        f"Would you like me to send the 30-day audience geography breakdown?\n\n"
        f"Best,\nMeta Nexus Studio | {postal_address}\n"
        f"Reply 'stop' to opt out."
    )


def score_buyer_intent_icp(text: str, author_title: str) -> int:
    """
    Scores Reddit, X, and comment-mining leads 0-3 against an explicit ICP before enrichment spend.
    Only leads scoring >= 2 enter the 3-step enrichment waterfall.
    """
    lower = text.lower()
    if any(excl in lower for excl in ("homework", "free course", "pirated", "student project")):
        return 0

    score = 0
    if any(
        k in lower
        for k in (
            "looking for agency",
            "recommend a freelancer",
            "replacing our current tool",
            "need help automating",
        )
    ):
        score += 2
    if any(role in author_title.lower() for role in ("founder", "ceo", "vp", "head of growth", "cmo")):
        score += 1
    return min(3, score)


def filter_upwork_webhook_alert(alert: UpworkWebhookAlert) -> bool:
    """
    Filters inbound job-alert webhooks without polling Upwork's MCP server (complying with
    Upwork August 2026 Section 4.1 & 5.9 terms) to avoid wasting $0.15 Connects on ghost jobs.
    """
    if not alert.client_payment_verified:
        return False
    if alert.client_hire_rate_pct < 45.0:
        return False
    if alert.client_total_spent_usd < 1000.0:
        return False
    return True


def validate_cold_email_hygiene(
    sender_domain: str,
    primary_domain: str,
    recipient_email: str,
    body_text: str,
    recent_bounce_rate_pct: float,
    recent_spam_complaint_pct: float,
) -> List[str]:
    """
    Enforces late-2026 cold outreach hygiene before queuing a Tier 3 batch approval card.
    """
    errors: List[str] = []
    sender_clean = sender_domain.strip().lower()
    primary_clean = primary_domain.strip().lower()
    if sender_clean == primary_clean or sender_clean.endswith("." + primary_clean):
        errors.append("Never send cold email from primary domain or its subdomains; use a warmed secondary domain")

    email_clean = recipient_email.strip()
    if not _EMAIL_RE.match(email_clean):
        errors.append(f"Invalid recipient email syntax: '{recipient_email}'")
    else:
        local_part = email_clean.split("@", 1)[0].lower()
        if local_part in ("info", "sales", "support", "admin", "contact", "billing"):
            errors.append(f"Role address '{local_part}@' stripped to protect deliverability")

    if recent_bounce_rate_pct >= 2.0:
        errors.append(f"Domain paused: bounce rate {recent_bounce_rate_pct:.2f}% >= 2.0% ceiling")

    if recent_spam_complaint_pct >= 0.1:
        errors.append(
            f"Domain paused: spam complaint rate {recent_spam_complaint_pct:.2f}% >= 0.1% ceiling"
        )

    words = body_text.split()
    if not (50 <= len(words) <= 125):
        errors.append(f"Cold email length ({len(words)} words) must be between 50 and 125 words")

    links = re.findall(r"https?://", body_text)
    if len(links) > 1:
        errors.append(f"Cold email contains {len(links)} links (maximum 1 link allowed)")

    body_lower = body_text.lower()
    if "opt out" not in body_lower and "unsubscribe" not in body_lower:
        errors.append("Missing plain-text opt-out instruction (CAN-SPAM / GDPR / PECR)")

    return errors
