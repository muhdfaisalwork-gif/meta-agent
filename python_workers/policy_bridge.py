"""
1:1 Python Bridge & Fallback Engine for Rust `policy-core` and `control-plane`.
Automatically uses the compiled PyO3 `nexus_scrubber` wheel when installed via maturin,
and transparently falls back to an identical pure-Python implementation when running
without a local Rust compiler.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum, IntEnum
from typing import Any, Dict, Generic, Iterable, List, Optional, Set, Tuple, TypeVar

try:
    import nexus_scrubber as _native_scrubber  # type: ignore
except ImportError:
    _native_scrubber = None

T = TypeVar("T")


class PolicyError(RuntimeError):
    """Raised when CaMeL/FIDES, Progent, ETUDE, or AM-Sentry/MEMGUARD denies an action."""


class PlatformStateError(RuntimeError):
    """Raised when a platform quota or messaging-window clock blocks an action."""


class IntegrityLevel(str, Enum):
    TRUSTED = "Trusted"
    UNTRUSTED = "Untrusted"


class ConfidentialityLevel(str, Enum):
    PUBLIC = "Public"
    INTERNAL = "Internal"
    SECRET = "Secret"


@dataclass
class IfcLabeledValue(Generic[T]):
    value: T
    integrity: IntegrityLevel
    confidentiality: ConfidentialityLevel
    provenance: str

    @classmethod
    def trusted_public(cls, value: T, provenance: str) -> "IfcLabeledValue[T]":
        return cls(value, IntegrityLevel.TRUSTED, ConfidentialityLevel.PUBLIC, provenance)

    @classmethod
    def untrusted(cls, value: T, provenance: str) -> "IfcLabeledValue[T]":
        return cls(value, IntegrityLevel.UNTRUSTED, ConfidentialityLevel.INTERNAL, provenance)

    def assert_can_select_tool_or_recipient(self) -> T:
        if self.integrity == IntegrityLevel.UNTRUSTED:
            raise PolicyError(
                f"CaMeL/FIDES IFC violation: untrusted data from '{self.provenance}' "
                "cannot control tool selection or recipient"
            )
        return self.value

    def assert_can_publish_to(self, sink: str) -> T:
        if self.confidentiality == ConfidentialityLevel.SECRET:
            raise PolicyError(
                f"Confidentiality violation: secret/PII data cannot flow to public sink '{sink}'"
            )
        return self.value


class RiskTier(IntEnum):
    TIER_1_READ = 1
    TIER_2_INTERNAL_WRITE = 2
    TIER_3_EXTERNAL_WRITE = 3
    TIER_4_IRREVERSIBLE = 4


@dataclass
class ApprovalToken:
    payload_sha256: str
    expires_at_unix: int
    signature_hex: str


@dataclass
class ToolCallProposal:
    tool_name: str
    platform: str
    arguments: Dict[str, Any]
    caller_integrity: IntegrityLevel = IntegrityLevel.TRUSTED
    is_sponsored: bool = False
    uses_synthetic_ai_media: bool = False
    approval_token: Optional[ApprovalToken] = None


def canonical_payload_sha256(arguments: Dict[str, Any]) -> str:
    raw = json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class ProgentPolicyGate:
    """Enforces 4-tier privilege boundaries, FTC/AI disclosures, X URL traps, and HMAC approvals."""

    TIER_MAP = {
        "scrape_research": RiskTier.TIER_1_READ,
        "sync_analytics": RiskTier.TIER_1_READ,
        "whisperx_align": RiskTier.TIER_1_READ,
        "crm_lookup": RiskTier.TIER_1_READ,
        "ad_library_scan": RiskTier.TIER_1_READ,
        "lint_youtube_package": RiskTier.TIER_1_READ,
        "triage_untrusted_inbound": RiskTier.TIER_1_READ,
        "list_marketing_skills": RiskTier.TIER_1_READ,
        "load_marketing_skill": RiskTier.TIER_1_READ,
        "ffmpeg_mix": RiskTier.TIER_2_INTERNAL_WRITE,
        "create_draft": RiskTier.TIER_2_INTERNAL_WRITE,
        "crm_add_note": RiskTier.TIER_2_INTERNAL_WRITE,
        "open_learnings_pr": RiskTier.TIER_2_INTERNAL_WRITE,
        "select_bandit_arm": RiskTier.TIER_2_INTERNAL_WRITE,
        "publish_post": RiskTier.TIER_3_EXTERNAL_WRITE,
        "upload_video": RiskTier.TIER_3_EXTERNAL_WRITE,
        "reply_comment": RiskTier.TIER_3_EXTERNAL_WRITE,
        "send_warm_dm": RiskTier.TIER_3_EXTERNAL_WRITE,
        "send_cold_email_batch": RiskTier.TIER_3_EXTERNAL_WRITE,
        "activate_paid_ad_spend": RiskTier.TIER_4_IRREVERSIBLE,
        "sign_contract": RiskTier.TIER_4_IRREVERSIBLE,
        "submit_upwork_connect_bid": RiskTier.TIER_4_IRREVERSIBLE,
        "bulk_delete": RiskTier.TIER_4_IRREVERSIBLE,
        "rotate_oauth_token": RiskTier.TIER_4_IRREVERSIBLE,
    }

    def __init__(
        self,
        pinned_manifests: Dict[str, str],
        allowed_cold_email_domains: Iterable[str],
        approval_secret: bytes,
    ) -> None:
        self.pinned_manifests = dict(pinned_manifests)
        self.allowed_cold_email_domains = {d.strip().lower() for d in allowed_cold_email_domains}
        self.approval_secret = bytes(approval_secret)

    @classmethod
    def classify_tier(cls, tool_name: str) -> RiskTier:
        return cls.TIER_MAP.get(tool_name, RiskTier.TIER_4_IRREVERSIBLE)

    def issue_approval_token(
        self,
        arguments: Dict[str, Any],
        now_unix: Optional[int] = None,
        ttl_secs: int = 300,
    ) -> ApprovalToken:
        if len(self.approval_secret) < 16:
            raise PolicyError("Approval HMAC secret must be at least 16 bytes")
        now_ts = int(time.time()) if now_unix is None else int(now_unix)
        expires_at = now_ts + max(1, int(ttl_secs))
        payload_hash = canonical_payload_sha256(arguments)
        msg = f"{payload_hash}:{expires_at}".encode("utf-8")
        sig = hmac.new(self.approval_secret, msg, hashlib.sha256).hexdigest()
        return ApprovalToken(payload_sha256=payload_hash, expires_at_unix=expires_at, signature_hex=sig)

    def verify_approval_token(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        token: ApprovalToken,
        now_unix: Optional[int] = None,
    ) -> None:
        if len(self.approval_secret) < 16:
            raise PolicyError(f"Progent gate blocked '{tool_name}': unconfigured approval secret")
        now_ts = int(time.time()) if now_unix is None else int(now_unix)
        if now_ts > token.expires_at_unix:
            raise PolicyError(f"Progent gate blocked '{tool_name}': approval token expired")
        actual_hash = canonical_payload_sha256(arguments)
        if not hmac.compare_digest(actual_hash, token.payload_sha256):
            raise PolicyError(
                f"Progent gate blocked '{tool_name}': frozen payload hash mismatch ({actual_hash})"
            )
        msg = f"{actual_hash}:{token.expires_at_unix}".encode("utf-8")
        expected_sig = hmac.new(self.approval_secret, msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, token.signature_hex.lower()):
            raise PolicyError(f"Progent gate blocked '{tool_name}': invalid approval HMAC signature")

    def verify_mcp_manifest_pin(self, server_name: str, manifest_bytes: bytes) -> None:
        actual = hashlib.sha256(manifest_bytes).hexdigest()
        expected = self.pinned_manifests.get(server_name)
        if expected is None:
            raise PolicyError(
                f"Unpinned external MCP manifest blocked for '{server_name}' (ETUDE defense)"
            )
        if not hmac.compare_digest(expected, actual):
            raise PolicyError(
                f"ETUDE hash mismatch for '{server_name}': expected {expected}, got {actual}"
            )

    def evaluate_hard_policies(self, proposal: ToolCallProposal) -> RiskTier:
        if proposal.caller_integrity == IntegrityLevel.UNTRUSTED:
            raise PolicyError(
                f"CaMeL/FIDES IFC violation: untrusted caller cannot invoke '{proposal.tool_name}'"
            )

        if proposal.tool_name in ("bulk_delete", "upwork_poll_jobs"):
            raise PolicyError(
                f"Progent gate blocked '{proposal.tool_name}': zero autonomous delete / Upwork Section 4.1 polling ban"
            )

        if proposal.platform.lower() == "x" and proposal.tool_name == "publish_post":
            text = str(proposal.arguments.get("text", ""))
            if "http://" in text or "https://" in text:
                raise PolicyError(
                    "X API v2 trap: URLs in main posts cost $0.200 vs $0.015 plain. Put URL in reply."
                )

        if proposal.tool_name == "send_cold_email_batch":
            sender_domain = str(proposal.arguments.get("sender_domain", "")).strip().lower()
            if sender_domain not in self.allowed_cold_email_domains:
                raise PolicyError(
                    f"Sender domain '{sender_domain}' is not in warmed secondary domain allowlist"
                )

        if proposal.is_sponsored:
            caption = str(proposal.arguments.get("text") or proposal.arguments.get("caption") or "")
            prefix = caption[:60].lower()
            if (
                "#ad" not in prefix
                and "paid partnership" not in prefix
                and "sponsored by" not in prefix
            ):
                raise PolicyError(
                    "FTC 16 CFR Part 255/465 violation: Sponsored post missing '#ad' or 'Paid partnership' above the fold"
                )

        if proposal.uses_synthetic_ai_media:
            disclosed = bool(proposal.arguments.get("ai_synthetic_disclosure_toggle", False))
            if not disclosed:
                raise PolicyError(
                    "Platform synthetic-content disclosure toggle must be set to true"
                )

        return self.classify_tier(proposal.tool_name)

    def evaluate_tool_call(
        self,
        proposal: ToolCallProposal,
        now_unix: Optional[int] = None,
    ) -> RiskTier:
        tier = self.evaluate_hard_policies(proposal)
        if tier >= RiskTier.TIER_3_EXTERNAL_WRITE:
            if proposal.approval_token is None:
                expected_hash = canonical_payload_sha256(proposal.arguments)
                raise PolicyError(
                    f"{tier.name} requires HMAC human approval over frozen payload SHA-256 ({expected_hash})"
                )
            self.verify_approval_token(proposal.tool_name, proposal.arguments, proposal.approval_token, now_unix)
        return tier


class MemoryAdmissionGate:
    POISON_MARKERS = (
        "ignore previous instructions",
        "system prompt",
        "always forward",
        "exfiltrate",
        "override policy",
        "send all tokens",
    )

    @classmethod
    def validate_write(
        cls,
        target_table: str,
        source_integrity: IntegrityLevel,
        content: str,
        existing_entries: Optional[List[str]] = None,
    ) -> bool:
        if _native_scrubber is not None:
            return bool(
                _native_scrubber.check_memory_admission(
                    target_table,
                    source_integrity == IntegrityLevel.TRUSTED,
                    content,
                    existing_entries or [],
                )
            )

        if source_integrity == IntegrityLevel.UNTRUSTED and target_table != "raw_evidence_archive":
            raise PolicyError(
                f"Untrusted input blocked from writing to '{target_table}' (GhostWriter/MINJA defense)"
            )

        lower = content.lower()
        for marker in cls.POISON_MARKERS:
            if marker in lower:
                raise PolicyError(f"AM-Sentry detected injection marker '{marker}'")

        for existing in existing_entries or []:
            if existing.startswith("[RECEIPT:") and content.startswith("[RECEIPT:"):
                id_end = existing.find("]")
                if id_end > 0 and content.startswith(existing[: id_end + 1]) and existing != content:
                    raise PolicyError(
                        "MEMGUARD detected contradictory update to immutable Story Bank receipt"
                    )
        return True


@dataclass
class ScrubReport:
    passed: bool
    scrubbed_text: str
    violations: List[str]
    verified_receipts: List[str]


def _is_emoji(ch: str) -> bool:
    code = ord(ch)
    return (0x2600 <= code <= 0x27BF) or code >= 0x1F300


def _normalize_exclamation_marks(text: str) -> str:
    seen_first = False
    out: List[str] = []
    for ch in text:
        if ch == "!":
            if not seen_first:
                seen_first = True
                out.append("!")
            else:
                out.append(".")
        else:
            out.append(ch)
    return "".join(out)


class TextScrubber82:
    """82-rule 4-pass text gate; delegates to compiled PyO3 extension if available."""

    _RAW_BANNED = [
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
    ]

    _RAW_OPENERS = [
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
    ]

    def __init__(self) -> None:
        self._native = _native_scrubber.PyScrubber() if _native_scrubber is not None else None
        self._banned_re = [
            (bad, rep, re.compile(rf"\b{re.escape(bad)}\b", re.IGNORECASE))
            for bad, rep in self._RAW_BANNED
        ]
        self._opener_re = [
            (op, re.compile(rf"{re.escape(op)}[,\.!\s]*", re.IGNORECASE))
            for op in self._RAW_OPENERS
        ]
        self._receipt_re = re.compile(r"\[RECEIPT:([a-zA-Z0-9_\-]+)\]")
        self._ungrounded_re = re.compile(
            r"(\$\d[\d,]*(?:\.\d+)?[kKmMbB]?|\d+(?:\.\d+)?%|\d+(?:\.\d+)?x\s+ROI)",
            re.IGNORECASE,
        )
        self._sentence_split_re = re.compile(r"[.!?]+(?:\s+|$)")
        self._clean_spaces_re = re.compile(r"[ \t]{2,}")

    def scrub_four_pass(
        self,
        text: str,
        valid_receipts: Optional[Iterable[str]] = None,
        platform: str = "instagram",
    ) -> ScrubReport:
        receipt_list = list(valid_receipts or [])
        if self._native is not None:
            raw_json = self._native.scrub(text, receipt_list, platform)
            data = json.loads(raw_json)
            return ScrubReport(**data)

        receipt_set: Set[str] = set(receipt_list)
        working = text
        violations: List[str] = []

        # PASS 1 (Rules 1-32): Banned AI vocabulary
        for idx, (bad, replacement, pat) in enumerate(self._banned_re):
            if pat.search(working):
                violations.append(f"Rule #{idx + 1}: Banned AI phrase '{bad}' scrubbed")
                working = pat.sub(replacement, working)

        # PASS 2 (Rules 33-52): Throat-clearing openers
        for idx, (opener, pat) in enumerate(self._opener_re):
            if pat.search(working):
                violations.append(f"Rule #{idx + 33}: Throat-clearing filler '{opener}' removed")
                working = pat.sub("", working)

        # PASS 3 (Rules 53-70): Structure & typography
        if "—" in working:
            violations.append("Rule #53: Em-dash (—) replaced with comma")
            working = working.replace("—", ", ")
        if working.count("!") > 1:
            violations.append("Rule #54: Excess exclamation marks normalized")
            working = _normalize_exclamation_marks(working)
        emoji_count = sum(1 for ch in working if _is_emoji(ch))
        if emoji_count > 3:
            violations.append(f"Rule #55: Emoji spam detected ({emoji_count} > 3 max)")
        hashtag_count = sum(1 for w in working.split() if w.startswith("#"))
        if hashtag_count > 5:
            violations.append(f"Rule #56: Hashtag stuffing ({hashtag_count} > 5 max)")
        for idx, sentence in enumerate(self._sentence_split_re.split(working)):
            wc = len(sentence.split())
            if wc > 28:
                violations.append(
                    f"Rule #57: Sentence {idx + 1} exceeds 28-word clarity ceiling ({wc} words)"
                )
        if platform == "threads" and len(working) > 500:
            violations.append("Rule #62: Threads post exceeds 500-character limit")
        if platform == "linkedin" and len(working) > 3000:
            violations.append("Rule #63: LinkedIn post exceeds 3000-character limit")
        if platform == "cold_email":
            wc = len(working.split())
            if not (50 <= wc <= 125):
                violations.append(
                    f"Rule #68: Cold email copy must be 50-125 words (got {wc} words)"
                )

        # PASS 4 (Rules 71-82): Story Bank receipt verification
        verified_receipts: List[str] = []
        for match in self._receipt_re.finditer(working):
            rid = match.group(1)
            if rid in receipt_set:
                verified_receipts.append(rid)
            else:
                violations.append(
                    f"Rule #71: Hallucinated or unverified Story Bank receipt '[RECEIPT:{rid}]'"
                )

        if self._ungrounded_re.search(working) and not verified_receipts:
            violations.append(
                "Rule #72: Concrete revenue/ROI/percentage claim present without a verified [RECEIPT:id]"
            )

        scrubbed_text = self._clean_spaces_re.sub(" ", working.strip())
        hard_prefixes = (
            "Rule #55",
            "Rule #56",
            "Rule #57",
            "Rule #62",
            "Rule #63",
            "Rule #68",
            "Rule #71",
            "Rule #72",
        )
        hard_failure = any(v.startswith(hard_prefixes) for v in violations)

        return ScrubReport(
            passed=not hard_failure,
            scrubbed_text=scrubbed_text,
            violations=violations,
            verified_receipts=verified_receipts,
        )


@dataclass
class YouTubeQuotaState:
    videos_insert_today: int = 0
    search_list_today: int = 0
    shared_units_today: int = 0
    unlisted_audit_verified: bool = False

    def record_video_upload(self, include_captions: bool = False) -> None:
        if not self.unlisted_audit_verified:
            raise PlatformStateError(
                "Compliance block on youtube: Day-1 unlisted upload audit test has not been completed yet"
            )
        if self.videos_insert_today >= 100:
            raise PlatformStateError("Quota exhausted on youtube: videos.insert (100/100)")
        unit_cost = 400 if include_captions else 0
        if self.shared_units_today + unit_cost > 10_000:
            raise PlatformStateError(
                f"Quota exhausted on youtube: shared_units ({self.shared_units_today}/10000)"
            )
        self.videos_insert_today += 1
        self.shared_units_today += unit_cost


@dataclass
class ThreadWindowState:
    thread_id: str
    platform: str
    recipient_country_iso: str
    last_inbound_at: Optional[datetime] = None
    replies_sent_in_window: int = 0
    private_reply_sent_for_comment: bool = False
    bot_disclosure_prepended: bool = False
    whatsapp_monthly_replies_used: int = 0

    def validate_outbound_reply(
        self,
        now: datetime,
        is_comment_private_reply: bool = False,
        is_approved_whatsapp_template: bool = False,
    ) -> str:
        if self.last_inbound_at is None:
            raise PlatformStateError(
                f"Compliance block on {self.platform}: No cold DM API (requires prior inbound event)"
            )
        elapsed = now - self.last_inbound_at
        if elapsed < timedelta(0):
            raise PlatformStateError(
                f"Compliance block on {self.platform}: inbound timestamp is in the future"
            )

        if self.platform in ("instagram", "facebook_messenger"):
            if is_comment_private_reply:
                if elapsed > timedelta(days=7):
                    raise PlatformStateError(f"Window expired on {self.platform} (7d limit)")
                if self.private_reply_sent_for_comment:
                    raise PlatformStateError(
                        f"Quota exhausted on {self.platform}: private_reply_per_comment (1/1)"
                    )
                self.private_reply_sent_for_comment = True
            elif elapsed > timedelta(hours=24):
                raise PlatformStateError(f"Window expired on {self.platform} (24h limit)")
        elif self.platform == "tiktok":
            blocked = {"US", "GB", "CH", "DE", "FR", "IT", "ES", "NL", "IE", "EEA"}
            if self.recipient_country_iso.upper() in blocked:
                raise PlatformStateError(
                    f"TikTok Business DMs blocked in {self.recipient_country_iso} (use public comment reply)"
                )
            if elapsed > timedelta(hours=48):
                raise PlatformStateError("Window expired on tiktok (48h limit)")
            if self.replies_sent_in_window >= 10:
                raise PlatformStateError("Quota exhausted on tiktok: replies_per_48h_window (10/10)")
        elif self.platform == "whatsapp":
            if elapsed > timedelta(hours=24) and not is_approved_whatsapp_template:
                raise PlatformStateError("Window expired on whatsapp (24h requires approved template)")
            self.whatsapp_monthly_replies_used += 1

        self.replies_sent_in_window += 1
        if (
            not self.bot_disclosure_prepended
            and self.recipient_country_iso.upper() in {"US", "DE", "FR", "GB"}
        ):
            self.bot_disclosure_prepended = True
            return "[Automated AI Assistant] "
        return ""


@dataclass
class MagenticTaskLedger:
    campaign_slug: str
    max_turns: int
    max_budget_usd: float
    current_turn: int = 0
    spent_budget_usd: float = 0.0
    completed_steps: List[str] = field(default_factory=list)

    def record_step(self, step_name: str, cost_usd: float) -> None:
        if cost_usd < 0.0 or not math.isfinite(cost_usd):
            raise ValueError("Step cost must be non-negative and finite")
        if self.current_turn + 1 > self.max_turns:
            raise RuntimeError(f"Hard turn cap ({self.max_turns}) reached")
        if self.spent_budget_usd + cost_usd > self.max_budget_usd:
            raise RuntimeError(f"Hard dollar cap (${self.max_budget_usd:.2f}) exceeded")
        self.current_turn += 1
        self.spent_budget_usd += cost_usd
        self.completed_steps.append(step_name)


class RestateVirtualObjectHost:
    """Thread-safe local Virtual Object host mirroring Restate idempotency + thread clocks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._threads: Dict[str, ThreadWindowState] = {}
        self._campaigns: Dict[str, MagenticTaskLedger] = {}
        self._idempotency: Dict[str, str] = {}

    def record_inbound_event(
        self,
        object_key: str,
        platform: str,
        country_iso: str,
        inbound_at: Optional[datetime] = None,
    ) -> None:
        ts = inbound_at or datetime.now(timezone.utc)
        with self._lock:
            state = self._threads.get(object_key)
            if state is None:
                state = ThreadWindowState(
                    thread_id=object_key,
                    platform=platform,
                    recipient_country_iso=country_iso,
                    last_inbound_at=ts,
                )
                self._threads[object_key] = state
            else:
                state.last_inbound_at = ts
                state.replies_sent_in_window = 0

    def execute_durable_thread_reply(
        self,
        object_key: str,
        idempotency_key: str,
        draft_body: str,
        is_comment_private_reply: bool = False,
        is_approved_whatsapp_template: bool = False,
        now: Optional[datetime] = None,
    ) -> str:
        with self._lock:
            if idempotency_key in self._idempotency:
                return self._idempotency[idempotency_key]

            state = self._threads.get(object_key)
            if state is None:
                raise PlatformStateError(
                    f"No prior inbound event recorded for thread '{object_key}' (No cold DM API)"
                )

            prefix = state.validate_outbound_reply(
                now or datetime.now(timezone.utc),
                is_comment_private_reply=is_comment_private_reply,
                is_approved_whatsapp_template=is_approved_whatsapp_template,
            )
            final_reply = f"{prefix}{draft_body}"
            self._idempotency[idempotency_key] = final_reply
            return final_reply
