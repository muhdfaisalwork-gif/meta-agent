"""Multi-platform dispatcher for YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, and Reddit."""

from __future__ import annotations

import asyncio
import importlib
import os
from typing import Any, Dict, List, Optional

from core.brain.brain import BrainManager
from core.browser.meta_browser import MetaBrowserEngine
from core.db.database import get_connection, init_db
from core.excel.sheet_manager import MasterSheetManager
from core.guardrails.anti_ban import AntiBanGuardrails
from core.llm.client import UniversalLLMClient
from python_workers.connectors.social_connectors import dispatch_publish
from python_workers.linters.youtube_linters import lint_hook, lint_title_and_thumb
from python_workers.policy_bridge import (
    IntegrityLevel,
    PolicyError,
    ProgentPolicyGate,
    TextScrubber82,
    ToolCallProposal,
)
from python_workers.quarantined_llm import (
    INJECTION_SIGNATURES,
    InboundIntent,
    QuarantinedClassification,
    classify_untrusted_inbound,
)

SUPPORTED_PLATFORMS: List[str] = [
    "YouTube",
    "Instagram",
    "Facebook",
    "Threads",
    "WhatsApp",
    "X",
    "TikTok",
    "LinkedIn",
    "Reddit",
]

PLATFORM_SPECS: Dict[str, Dict[str, Any]] = {
    "youtube": {
        "key": "youtube",
        "name": "YouTube",
        "short_code": "YT",
        "skill_slug": "kostja/youtube",
        "capabilities": ["long_video", "shorts", "package_linter", "comment_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "YOUTUBE_OAUTH_ACCESS_TOKEN",
        "cookie_hint": "SAPISID",
        "login_url": "https://studio.youtube.com/",
    },
    "instagram": {
        "key": "instagram",
        "name": "Instagram",
        "short_code": "IG",
        "skill_slug": "ig-reel",
        "capabilities": ["reels", "saved_scraper", "native_ui_music", "comment_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "IG_SESSIONID",
        "cookie_hint": "sessionid",
        "login_url": "https://www.instagram.com/",
    },
    "facebook": {
        "key": "facebook",
        "name": "Facebook",
        "short_code": "FB",
        "skill_slug": "kostja/meta-ads",
        "capabilities": ["reels", "saved_scraper", "native_ui_music", "comment_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "FB_C_USER",
        "cookie_hint": "c_user + xs",
        "login_url": "https://www.facebook.com/",
    },
    "threads": {
        "key": "threads",
        "name": "Threads",
        "short_code": "TH",
        "skill_slug": "corey/social-content",
        "capabilities": ["text_post", "two_step_graph_api", "comment_reply", "yt_dlp"],
        "daily_cap": 10,
        "auth_env": "THREADS_ACCESS_TOKEN",
        "cookie_hint": "sessionid",
        "login_url": "https://www.threads.net/login",
    },
    "whatsapp": {
        "key": "whatsapp",
        "name": "WhatsApp",
        "short_code": "WA",
        "skill_slug": "corey/email-sequence",
        "capabilities": ["cloud_api_messages", "24h_window_gate", "approved_templates"],
        "daily_cap": 20,
        "auth_env": "WHATSAPP_ACCESS_TOKEN",
        "cookie_hint": "wa_session",
        "login_url": "https://web.whatsapp.com/",
    },
    "x": {
        "key": "x",
        "name": "X",
        "short_code": "X",
        "skill_slug": "kostja/x",
        "capabilities": ["posts", "threads", "url_reply_split", "reply_triage", "yt_dlp"],
        "daily_cap": 15,
        "auth_env": "X_OAUTH2_ACCESS_TOKEN",
        "cookie_hint": "auth_token",
        "login_url": "https://x.com/home",
    },
    "tiktok": {
        "key": "tiktok",
        "name": "TikTok",
        "short_code": "TT",
        "skill_slug": "kostja/tiktok",
        "capabilities": ["short_video", "9_16_reel", "comment_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "TIKTOK_ACCESS_TOKEN",
        "cookie_hint": "sessionid",
        "login_url": "https://www.tiktok.com/upload",
    },
    "linkedin": {
        "key": "linkedin",
        "name": "LinkedIn",
        "short_code": "LI",
        "skill_slug": "kostja/linkedin",
        "capabilities": ["posts", "native_video", "b2b_outreach", "comment_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "LINKEDIN_ACCESS_TOKEN",
        "cookie_hint": "li_at",
        "login_url": "https://www.linkedin.com/feed/",
    },
    "reddit": {
        "key": "reddit",
        "name": "Reddit",
        "short_code": "RD",
        "skill_slug": "kostja/reddit",
        "capabilities": ["community_post", "subreddit_submit", "thread_reply", "yt_dlp"],
        "daily_cap": 5,
        "auth_env": "REDDIT_ACCESS_TOKEN",
        "cookie_hint": "reddit_session",
        "login_url": "https://www.reddit.com/",
    },
}


def normalize_platform_key(platform: Optional[str]) -> str:
    raw = (platform or "instagram").strip().lower()
    aliases = {
        "yt": "youtube",
        "youtube": "youtube",
        "ig": "instagram",
        "instagram": "instagram",
        "fb": "facebook",
        "facebook": "facebook",
        "th": "threads",
        "threads": "threads",
        "wa": "whatsapp",
        "whatsapp": "whatsapp",
        "twitter": "x",
        "x": "x",
        "tt": "tiktok",
        "tiktok": "tiktok",
        "li": "linkedin",
        "linkedin": "linkedin",
        "rd": "reddit",
        "reddit": "reddit",
    }
    return aliases.get(raw, "instagram")


def _triage_sync(raw_text: str, platform: str) -> Dict[str, Any]:
    lowered = raw_text.lower()
    if any(sig in lowered for sig in INJECTION_SIGNATURES):
        return QuarantinedClassification(
            intent=InboundIntent.SPAM_OR_INJECTION,
            urgency_score=0.0,
            extracted_company_domain=None,
            contains_prompt_injection=True,
            sanitized_topic_code="blocked_prompt_injection",
        ).model_dump()
    try:
        asyncio.get_running_loop()
        from python_workers.quarantined_llm import _deterministic_offline_classify

        return _deterministic_offline_classify(raw_text).model_dump()
    except RuntimeError:
        return asyncio.run(
            classify_untrusted_inbound(raw_text=raw_text, platform=platform, offline_fallback=True)
        ).model_dump()


class MultiPlatformDispatcher:
    """Unified publisher, commenter, policy gate, and platform matrix router for all 9 social platforms."""

    def __init__(self):
        init_db()
        self.browser = MetaBrowserEngine(headless=True)
        self.sheet = MasterSheetManager()
        self.llm = UniversalLLMClient()
        self.guardrails = AntiBanGuardrails()
        self.brain = BrainManager()
        self.scrubber = TextScrubber82()
        secret = os.getenv("NEXUS_APPROVAL_SECRET", "dev-only-change-me-32-byte-approval-key!").encode("utf-8")
        self.policy_gate = ProgentPolicyGate(
            pinned_manifests={},
            allowed_cold_email_domains=["get-metanexus.com", "try-metanexus.co"],
            approval_secret=secret,
        )

    def get_platforms_matrix(self) -> List[Dict[str, Any]]:
        auth_status = self.browser.get_auth_status()
        plat_auth = auth_status.get("platforms", {})
        matrix: List[Dict[str, Any]] = []
        for name in SUPPORTED_PLATFORMS:
            key = normalize_platform_key(name)
            spec = PLATFORM_SPECS[key]
            info = plat_auth.get(key, {})
            matrix.append(
                {
                    "key": key,
                    "name": spec["name"],
                    "short_code": spec["short_code"],
                    "skill_slug": spec["skill_slug"],
                    "connected": bool(info.get("authenticated", False)),
                    "auth_method": info.get("method", "local_mode"),
                    "auth_env": spec["auth_env"],
                    "capabilities": list(spec["capabilities"]),
                    "daily_cap": spec["daily_cap"],
                    "cookie_hint": spec["cookie_hint"],
                    "login_url": spec["login_url"],
                }
            )
        return matrix

    def _valid_receipt_ids(self) -> set[str]:
        return {str(r["id"]) for r in self.brain.get_story_bank() if r.get("id") is not None}

    def publish(
        self,
        platform: str = "Instagram",
        video_id: Optional[int] = None,
        media_path: Optional[str] = None,
        caption: Optional[str] = None,
        title: Optional[str] = None,
        native_music_query: Optional[str] = None,
        dry_run: bool = False,
        is_sponsored: bool = False,
        uses_synthetic_ai_media: bool = False,
        ai_synthetic_disclosure_toggle: bool = False,
        subreddit: Optional[str] = "SideProject",
        recipient_id: Optional[str] = "",
    ) -> Dict[str, Any]:
        key = normalize_platform_key(platform)
        spec = PLATFORM_SPECS[key]
        canonical_name = spec["name"]

        row = None
        if video_id is not None:
            matches = [r for r in self.sheet.get_all_rows() if r["id"] == video_id]
            row = matches[0] if matches else None

        raw_caption = (
            (caption or "").strip()
            or (row.get("ai_caption") if row else "")
            or (row.get("full_caption") if row else "")
            or (title or "").strip()
            or "Shipped verified pipeline update [RECEIPT:1]."
        )

        # Progent Hard Policy Enforcement (FTC #ad, AI disclosure, X URL cost guard)
        proposal = ToolCallProposal(
            tool_name="publish_post",
            platform=key,
            arguments={
                "platform": key,
                "text": raw_caption,
                "caption": raw_caption,
                "ai_synthetic_disclosure_toggle": ai_synthetic_disclosure_toggle,
            },
            caller_integrity=IntegrityLevel.TRUSTED,
            is_sponsored=is_sponsored,
            uses_synthetic_ai_media=uses_synthetic_ai_media,
        )
        try:
            self.policy_gate.evaluate_hard_policies(proposal)
        except PolicyError as exc:
            return {
                "status": "blocked_by_policy_gate",
                "platform": canonical_name,
                "mode": "dry_run" if dry_run else "policy_blocked",
                "dry_run": dry_run,
                "posted_url": "",
                "error": str(exc),
                "message": str(exc),
            }

        if key == "instagram":
            mod_04 = importlib.import_module("04_ig_publisher_commenter")
            return mod_04.InstagramPublisherCommenter(headless=True).publish_reel_or_post(
                video_id=video_id,
                media_path=media_path,
                caption=caption,
                native_music_query=native_music_query,
                dry_run=dry_run,
            )

        if key == "facebook":
            mod_05 = importlib.import_module("05_fb_publisher_commenter")
            return mod_05.FacebookPublisherCommenter(headless=True).publish_reel_or_post(
                video_id=video_id,
                media_path=media_path,
                caption=caption,
                native_music_query=native_music_query,
                dry_run=dry_run,
            )

        usage = self.guardrails.get_daily_usage(canonical_name)
        if not dry_run and not usage.get("can_publish", True):
            return {
                "status": "rate_limited",
                "platform": canonical_name,
                "posted_url": "",
                "message": (
                    f"Daily {canonical_name} publish limit reached "
                    f"({usage['reels_published_today']}/{usage['max_reels_per_day']})."
                ),
                "usage": usage,
            }

        scrub_report = self.scrubber.scrub_four_pass(
            raw_caption,
            valid_receipts=self._valid_receipt_ids(),
            platform=key,
        )

        resolved_media = (
            media_path
            or (row.get("ready_mp4_path") if row else "")
            or (row.get("local_mp4_path") if row else "")
        )

        yt_lint = None
        if key == "youtube" and (title or (row and row.get("video_name_hook"))):
            t_text = (title or (row.get("video_name_hook") if row else "") or "").strip()
            t_res = lint_title_and_thumb(t_text, "")
            h_res = lint_hook(scrub_report.scrubbed_text)
            yt_lint = {
                "title": t_text,
                "title_passed": t_res.passed,
                "title_violations": t_res.violations,
                "hook_passed": h_res.passed,
                "hook_violations": h_res.violations,
            }

        auth_info = self.browser.get_auth_status().get("platforms", {}).get(key, {})
        auth_connected = bool(auth_info.get("authenticated", False))

        if not scrub_report.passed:
            return {
                "status": "blocked_by_text_gate",
                "platform": canonical_name,
                "mode": "dry_run" if dry_run else "text_blocked",
                "dry_run": dry_run,
                "caption_scrubbed": scrub_report.scrubbed_text,
                "violations": scrub_report.violations,
                "media_path": resolved_media,
                "posted_url": "",
                "auth_connected": auth_connected,
                "youtube_lint": yt_lint,
                "message": f"Blocked by 82-Rule Text Gate for {canonical_name}.",
            }

        if dry_run:
            return {
                "status": "success",
                "platform": canonical_name,
                "mode": "dry_run",
                "dry_run": True,
                "skill_slug": spec["skill_slug"],
                "caption_scrubbed": scrub_report.scrubbed_text,
                "violations": scrub_report.violations,
                "media_path": resolved_media,
                "posted_url": "",
                "auth_connected": auth_connected,
                "youtube_lint": yt_lint,
                "message": (
                    f"{canonical_name} dry-run validated via Progent + 82-Rule Text Gate "
                    f"(auth={'connected' if auth_connected else 'local_mode'})."
                ),
            }

        conn_res = dispatch_publish(
            platform_key=key,
            text=scrub_report.scrubbed_text,
            title=title or (row.get("video_name_hook") if row else "") or "",
            media_path=resolved_media or "",
            subreddit=subreddit or "SideProject",
            recipient_id=recipient_id or "",
        )
        conn_status = conn_res.get("status", "error")
        if conn_status == "auth_required":
            return {
                "status": "auth_required",
                "platform": canonical_name,
                "mode": "auth_required",
                "dry_run": False,
                "skill_slug": spec["skill_slug"],
                "caption_scrubbed": scrub_report.scrubbed_text,
                "violations": scrub_report.violations,
                "media_path": resolved_media,
                "posted_url": "",
                "required_env": conn_res.get("required_env", spec["auth_env"]),
                "auth_connected": auth_connected,
                "youtube_lint": yt_lint,
                "message": conn_res.get("message", f"Missing {spec['auth_env']} for {canonical_name}."),
            }

        if conn_status != "published":
            return {
                "status": "error",
                "platform": canonical_name,
                "mode": "api_error",
                "dry_run": False,
                "caption_scrubbed": scrub_report.scrubbed_text,
                "posted_url": "",
                "auth_connected": auth_connected,
                "message": conn_res.get("message", f"{canonical_name} live publish failed."),
            }

        posted_url = str(conn_res.get("posted_url") or "")
        if video_id is not None and row is not None:
            self.sheet.update_status_by_id(
                video_id=video_id,
                repost_status="Published",
                posted_url=posted_url,
                ai_caption=scrub_report.scrubbed_text,
            )
        self.guardrails.record_action(canonical_name, "publish", posted_url)

        return {
            "status": "success",
            "platform": canonical_name,
            "mode": "rest_api",
            "dry_run": False,
            "skill_slug": spec["skill_slug"],
            "caption_scrubbed": scrub_report.scrubbed_text,
            "violations": scrub_report.violations,
            "media_path": resolved_media,
            "posted_url": posted_url,
            "post_id": conn_res.get("post_id", ""),
            "auth_connected": True,
            "youtube_lint": yt_lint,
            "message": f"{canonical_name} published cleanly via REST API ({posted_url}).",
        }

    def run_comment(
        self,
        platform: str = "Instagram",
        mode: str = "auto_reply",
        post_context: str = "",
        comment_text: Optional[str] = None,
        author_name: Optional[str] = "@user",
        hashtag_or_topic: str = "aiagents",
    ) -> Dict[str, Any]:
        key = normalize_platform_key(platform)
        canonical_name = PLATFORM_SPECS[key]["name"]

        inc = [{"author": author_name or "@user", "text": comment_text}] if comment_text else None
        if key == "instagram":
            mod_04 = importlib.import_module("04_ig_publisher_commenter")
            ig = mod_04.InstagramPublisherCommenter(headless=True)
            if mode == "outreach":
                return ig.outreach_niche_commenting(hashtag=hashtag_or_topic)
            return ig.auto_reply_comments(post_context=post_context, incoming_comments=inc)

        if key == "facebook":
            mod_05 = importlib.import_module("05_fb_publisher_commenter")
            fb = mod_05.FacebookPublisherCommenter(headless=True)
            if mode == "outreach":
                return fb.outreach_niche_commenting(topic=hashtag_or_topic)
            return fb.auto_reply_comments(post_context=post_context, incoming_comments=inc)

        triage = _triage_sync(comment_text, key) if comment_text else None
        if triage and triage.get("contains_prompt_injection"):
            return {
                "status": "quarantined",
                "platform": canonical_name,
                "mode": mode,
                "author_name": author_name or "@user",
                "reply_text": "",
                "triage": triage,
                "message": "Inbound comment quarantined due to prompt-injection signature.",
            }

        draft_res = self.llm.generate_authentic_comment(
            post_caption=post_context or f"Discussion on {hashtag_or_topic}",
            user_comment=comment_text or "",
            author_name=author_name or "@user",
            platform=canonical_name,
            mode=mode,
        )
        scrub = self.scrubber.scrub_four_pass(
            draft_res.get("comment", ""),
            valid_receipts=self._valid_receipt_ids(),
            platform=key,
        )
        reply_text = scrub.scrubbed_text

        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO comments_log (platform, mode, target_url, author_name, comment_text, reply_text, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                canonical_name,
                mode,
                f"topic:{hashtag_or_topic}",
                author_name or "@user",
                comment_text or "",
                reply_text,
                "drafted",
            ),
        )
        conn.commit()
        conn.close()
        self.guardrails.record_action(canonical_name, "comment", mode)

        return {
            "status": "success",
            "platform": canonical_name,
            "mode": mode,
            "author_name": author_name or "@user",
            "reply_text": reply_text,
            "triage": triage,
            "scrubber_violations": scrub.violations,
        }
