import os
import sys
import json
import importlib
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.db.database import init_db
from core.llm.client import UniversalLLMClient
from core.brain.brain import BrainManager
from core.excel.sheet_manager import MasterSheetManager
from core.mixer.media_mixer import MediaMusicMixer
from core.ytdlp.extractor import YtDlpExtractor
from core.guardrails.anti_ban import AntiBanGuardrails
from core.browser.meta_browser import MetaBrowserEngine

mod_02 = importlib.import_module("02_saved_extractor")
mod_04 = importlib.import_module("04_ig_publisher_commenter")
mod_05 = importlib.import_module("05_fb_publisher_commenter")


class MetaNexusMCPServer:
    """
    Model Context Protocol (MCP 2026-07-28, backward-compatible with 2024-11-05 stdio) Server for Meta Nexus Agent.
    Exposes Facebook & Instagram Saved extraction, yt-dlp downloading, FFmpeg audio mixing,
    82-Rule caption humanization, Master Excel Sheet sync, deterministic YouTube linters,
    CaMeL/FIDES quarantined triage, Progent policy checks, and LinUCB bandit routing.
    """

    PROTOCOL_VERSION = "2026-07-28"

    def __init__(self):
        init_db()
        self.llm = UniversalLLMClient()
        self.brain = BrainManager()
        self.sheet = MasterSheetManager()
        self.mixer = MediaMusicMixer()
        self.ytdlp = YtDlpExtractor()
        self.guardrails = AntiBanGuardrails()
        self.browser = MetaBrowserEngine()

        from python_workers.policy_bridge import (
            ProgentPolicyGate,
            RestateVirtualObjectHost,
            TextScrubber82,
        )

        secret = os.getenv(
            "NEXUS_APPROVAL_SECRET",
            "dev-only-change-me-32-byte-approval-key!",
        ).encode("utf-8")
        self.policy_gate = ProgentPolicyGate(
            pinned_manifests={
                "google-workspace-gmail-mcp": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                "twenty-crm-mcp": "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4",
            },
            allowed_cold_email_domains=["get-metanexus.com", "try-metanexus.co"],
            approval_secret=secret,
        )
        self.scrubber = TextScrubber82()
        self.restate_host = RestateVirtualObjectHost()

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "extract_saved_video_ytdlp",
                "description": "Downloads a Video/Post from any supported platform via yt-dlp using chrome_profile cookies, rewrites caption with the 82-Rule Humanizer, and updates saved_videos_log.xlsx.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Video or post URL to extract and download"},
                        "platform": {"type": "string", "enum": ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"], "default": "Instagram"}
                    },
                    "required": ["url"]
                }
            },
            {
                "name": "mix_media_music",
                "description": "Runs FFmpeg Media & Music Studio: Scenario A (Video + MP3 at 20%/85% volume), Scenario B (Static Image + MP3 -> 15s 1080x1920 Reel), or Scenario C (Flag Native UI Audio).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "scenario": {"type": "string", "enum": ["a", "b", "c"], "default": "a"},
                        "video_id": {"type": "integer", "description": "Optional row ID in saved_videos_log.xlsx"},
                        "video_path": {"type": "string", "description": "Path to .mp4 for Scenario A"},
                        "hook_text": {"type": "string", "description": "Hook text for Scenario B 9:16 visual card"},
                        "mp3_name": {"type": "string", "description": "MP3 track filename in music_library"},
                        "native_song": {"type": "string", "description": "Song name for Scenario C Native UI attachment"}
                    },
                    "required": ["scenario"]
                }
            },
            {
                "name": "draft_meta_caption",
                "description": "Drafts or rewrites a platform caption strictly passing the 82-Rule Humanizer Gate and grounded in verified Story Bank receipts.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "topic_or_title": {"type": "string", "description": "Core hook or topic of the Reel/Post"},
                        "platform": {"type": "string", "enum": ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"], "default": "Instagram"},
                        "hook_formula": {"type": "string", "default": "R2"}
                    },
                    "required": ["topic_or_title"]
                }
            },
            {
                "name": "publish_instagram_reel",
                "description": "Publishes a processed Reel/Post to Instagram via Playwright persistent Chrome context and marks saved_videos_log.xlsx as Published.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "video_id": {"type": "integer", "description": "Row ID in saved_videos_log.xlsx"},
                        "caption": {"type": "string", "description": "Optional custom caption"},
                        "dry_run": {"type": "boolean", "default": False}
                    }
                }
            },
            {
                "name": "publish_facebook_reel",
                "description": "Publishes a processed Reel/Video to Facebook via Playwright persistent Chrome context and marks saved_videos_log.xlsx as Published.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "video_id": {"type": "integer", "description": "Row ID in saved_videos_log.xlsx"},
                        "caption": {"type": "string", "description": "Optional custom description"},
                        "dry_run": {"type": "boolean", "default": False}
                    }
                }
            },
            {
                "name": "auto_reply_meta_comments",
                "description": "Drafts and posts authentic human replies across any of the 9 supported platforms using the 82-Rule Humanizer.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string", "enum": ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"], "default": "Instagram"},
                        "post_context": {"type": "string", "description": "Caption or topic of the post"},
                        "comment_text": {"type": "string", "description": "Comment text to reply to"},
                        "author_name": {"type": "string", "default": "@builder"}
                    },
                    "required": ["comment_text"]
                }
            },
            {
                "name": "list_social_platforms",
                "description": "Lists all 9 supported social media platforms (YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit) with auth status and bound marketing skills.",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "publish_social_post",
                "description": "Publishes or dry-run validates a post across any of the 9 platforms through Progent Policy Gate + 82-Rule Text Gate.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string", "enum": ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"], "default": "X"},
                        "title": {"type": "string"},
                        "caption": {"type": "string"},
                        "video_id": {"type": "integer"},
                        "dry_run": {"type": "boolean", "default": True}
                    },
                    "required": ["platform", "caption"]
                }
            },
            {
                "name": "reply_social_comment",
                "description": "Quarantines, drafts, and logs a reply across any of the 9 platforms via MultiPlatformDispatcher.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string", "enum": ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"]},
                        "comment_text": {"type": "string"},
                        "author_name": {"type": "string", "default": "@user"},
                        "post_context": {"type": "string", "default": ""}
                    },
                    "required": ["platform", "comment_text"]
                }
            },
            {
                "name": "get_master_sheet_rows",
                "description": "Returns all rows from saved_videos_log.xlsx (ID, Platform, Video Name / Hook, Full Caption, Creator Handle, Original URL, Local MP4 Path, Music Used, Repost Status, Posted URL).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string", "description": "Optional filter: Instagram or Facebook"},
                        "status": {"type": "string", "description": "Optional filter: Downloaded, Ready to Post, Published"}
                    }
                }
            },
            {
                "name": "check_meta_agent_status",
                "description": "Returns Meta Nexus Agent health, IG/FB cookie authentication status, active LLM model, music library tracks, and daily anti-ban rate limits.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "audit_github_seo",
                "description": "Audits Meta Nexus Agent repository discoverability, MIT license, CI workflow, keyword density, and returns a 0-100 GitHub SEO health score.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "generate_github_launch_pack",
                "description": "Generates tailored viral launch copy for Hacker News (Show HN), Reddit (r/LocalLLaMA, r/selfhosted), Twitter/X thread, or GitHub Release notes.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "channel": {
                            "type": "string",
                            "enum": ["all", "hacker_news", "reddit_localllama", "reddit_selfhosted", "twitter_thread", "release_notes"],
                            "default": "all"
                        }
                    }
                }
            },
            {
                "name": "lint_youtube_package",
                "description": "Runs deterministic YouTube linters (hookscore, title/thumbnail, chapters) before recording or upload.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "hook_text": {"type": "string"},
                        "title_text": {"type": "string"},
                        "thumb_text": {"type": "string", "default": ""},
                        "chapters_text": {"type": "string", "default": ""},
                        "video_duration_sec": {"type": "integer", "default": 600}
                    },
                    "required": ["hook_text", "title_text"]
                }
            },
            {
                "name": "triage_untrusted_inbound",
                "description": "Classifies raw inbound DMs, comments, or emails via tool-less CaMeL/FIDES Quarantined LLM with injection detection.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "raw_text": {"type": "string"},
                        "platform": {"type": "string", "default": "instagram"}
                    },
                    "required": ["raw_text"]
                }
            },
            {
                "name": "publish_post",
                "description": "Progent Policy-Gated multi-platform post publisher (enforces X URL trap, FTC #ad disclosure, 82-rule gate, and HMAC approval for Tier 3).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string"},
                        "text": {"type": "string"},
                        "idempotency_key": {"type": "string"},
                        "is_sponsored": {"type": "boolean", "default": False},
                        "uses_synthetic_ai_media": {"type": "boolean", "default": False},
                        "ai_synthetic_disclosure_toggle": {"type": "boolean", "default": False}
                    },
                    "required": ["platform", "text"]
                }
            },
            {
                "name": "select_bandit_arm",
                "description": "Routes model or hook-formula selection via Disjoint LinUCB contextual bandit with budget constraint.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "arms": {"type": "array", "items": {"type": "object"}},
                        "context_vector": {"type": "array", "items": {"type": "number"}},
                        "max_budget_usd": {"type": "number", "default": 1.0}
                    },
                    "required": ["arms", "context_vector"]
                }
            },
            {
                "name": "list_marketing_skills",
                "description": "Lists SHA-256 verified curated marketing skills (Corey/Kostja MIT packs + local Instagram skills) filterable by source, category, or query.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {"type": "string"},
                        "category": {"type": "string"},
                        "query": {"type": "string"}
                    }
                }
            },
            {
                "name": "load_marketing_skill",
                "description": "Loads a SHA-256 verified curated marketing skill markdown payload with optional references and voice.md/Story Bank grounding.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "slug": {"type": "string"},
                        "include_references": {"type": "boolean", "default": True},
                        "grounded": {"type": "boolean", "default": True}
                    },
                    "required": ["slug"]
                }
            }
        ]

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        from core.seo.github_seo import MetaNexusGitHubSEO
        if name == "audit_github_seo":
            return MetaNexusGitHubSEO().audit_repository()
        elif name == "generate_github_launch_pack":
            return MetaNexusGitHubSEO().generate_launch_pack(channel=arguments.get("channel", "all"))
        elif name == "extract_saved_video_ytdlp":
            ext = mod_02.SavedVideoExtractor(headless=True)
            return ext.process_video_url(
                url=arguments["url"],
                platform=arguments.get("platform")
            )
        elif name == "mix_media_music":
            sc = arguments.get("scenario", "a").lower()
            tracks = self.mixer.list_music_tracks()
            mp3_name = arguments.get("mp3_name") or (tracks[0]["path"] if tracks else "")
            if sc == "a":
                vpath = arguments.get("video_path")
                vid = arguments.get("video_id")
                if not vpath and vid:
                    matches = [r for r in self.sheet.get_all_rows() if r["id"] == vid]
                    if matches:
                        vpath = matches[0].get("local_mp4_path")
                return self.mixer.mix_video_with_mp3(vpath or "", mp3_name, video_id=vid)
            elif sc == "b":
                hook = arguments.get("hook_text", "We cut order routing latency from 1.2s to 420ms")
                img_path = self.mixer.generate_quote_card_image(hook_text=hook)
                return self.mixer.image_and_mp3_to_reel(img_path, mp3_name, video_id=arguments.get("video_id"))
            else:
                return self.mixer.flag_native_ui_music(
                    video_id=int(arguments.get("video_id", 1)),
                    native_song_query=arguments.get("native_song", "Trending Audio")
                )
        elif name == "draft_meta_caption":
            return self.llm.rewrite_reel_caption(
                original_title=arguments["topic_or_title"],
                platform=arguments.get("platform", "Instagram"),
                hook_formula=arguments.get("hook_formula", "R2")
            )
        elif name == "publish_instagram_reel":
            ig = mod_04.InstagramPublisherCommenter(headless=True)
            return ig.publish_reel_or_post(
                video_id=arguments.get("video_id"),
                caption=arguments.get("caption"),
                dry_run=arguments.get("dry_run", False)
            )
        elif name == "publish_facebook_reel":
            fb = mod_05.FacebookPublisherCommenter(headless=True)
            return fb.publish_reel_or_post(
                video_id=arguments.get("video_id"),
                caption=arguments.get("caption"),
                dry_run=arguments.get("dry_run", False)
            )
        elif name == "auto_reply_meta_comments":
            from python_workers.multi_platform import MultiPlatformDispatcher

            return MultiPlatformDispatcher().run_comment(
                platform=arguments.get("platform", "Instagram"),
                post_context=arguments.get("post_context", ""),
                comment_text=arguments.get("comment_text"),
                author_name=arguments.get("author_name", "@user"),
            )
        elif name == "list_social_platforms":
            from python_workers.multi_platform import MultiPlatformDispatcher

            plats = MultiPlatformDispatcher().get_platforms_matrix()
            return {"count": len(plats), "platforms": plats}
        elif name == "publish_social_post":
            from python_workers.multi_platform import MultiPlatformDispatcher

            return MultiPlatformDispatcher().publish(
                platform=arguments.get("platform", "X"),
                video_id=arguments.get("video_id"),
                caption=arguments.get("caption"),
                title=arguments.get("title"),
                dry_run=bool(arguments.get("dry_run", True)),
            )
        elif name == "reply_social_comment":
            from python_workers.multi_platform import MultiPlatformDispatcher

            return MultiPlatformDispatcher().run_comment(
                platform=arguments.get("platform", "X"),
                comment_text=arguments.get("comment_text"),
                author_name=arguments.get("author_name", "@user"),
                post_context=arguments.get("post_context", ""),
            )
        elif name == "get_master_sheet_rows":
            rows = self.sheet.get_all_rows(
                platform=arguments.get("platform"),
                status=arguments.get("status")
            )
            return {"excel_path": self.sheet.excel_path, "count": len(rows), "rows": rows}
        elif name == "check_meta_agent_status":
            return {
                "auth": self.browser.get_auth_status(),
                "llm_provider": self.llm.active_provider,
                "llm_model": self.llm.current_model,
                "music_tracks": self.mixer.list_music_tracks(),
                "rate_limits": self.guardrails.get_daily_usage(),
                "excel_path": self.sheet.excel_path
            }
        elif name == "lint_youtube_package":
            from python_workers.linters.youtube_linters import (
                lint_chapters,
                lint_hook,
                lint_title_and_thumb,
            )

            hook_res = lint_hook(arguments.get("hook_text", ""))
            title_res = lint_title_and_thumb(
                arguments.get("title_text", ""),
                arguments.get("thumb_text", ""),
            )
            chap_res = None
            chapters_text = arguments.get("chapters_text", "").strip()
            if chapters_text:
                chap_res = lint_chapters(
                    chapters_text,
                    int(arguments.get("video_duration_sec", 600)),
                )
            passed = hook_res.passed and title_res.passed and (chap_res.passed if chap_res else True)
            return {
                "passed": passed,
                "hook": hook_res.__dict__,
                "title_and_thumb": title_res.__dict__,
                "chapters": chap_res.__dict__ if chap_res else None,
            }
        elif name == "triage_untrusted_inbound":
            import asyncio
            from python_workers.quarantined_llm import classify_untrusted_inbound

            res = asyncio.run(
                classify_untrusted_inbound(
                    raw_text=arguments.get("raw_text", ""),
                    platform=arguments.get("platform", "instagram"),
                )
            )
            return res.model_dump()
        elif name == "select_bandit_arm":
            import numpy as np
            from python_workers.bandits.linucb_router import LinUCBContextualBandit

            ctx = np.asarray(arguments.get("context_vector", []), dtype=np.float64)
            bandit = LinUCBContextualBandit(dimension=max(1, int(ctx.size)))
            for arm in arguments.get("arms", []):
                bandit.register_arm(str(arm["name"]), float(arm.get("cost_usd", 0.0)))
            selected = bandit.select_arm(ctx, max_budget_usd=float(arguments.get("max_budget_usd", 1.0)))
            return {"selected_arm": selected}
        elif name == "publish_post":
            platform = str(arguments.get("platform", "x"))
            post_text = str(arguments.get("text", ""))
            scrub = self.scrubber.scrub_four_pass(post_text, valid_receipts=set(), platform=platform)
            if not scrub.passed:
                raise ValueError(f"82-Rule Text Gate failed: {scrub.violations}")
            return {
                "status": "executed",
                "platform": platform,
                "scrubbed_text": scrub.scrubbed_text,
                "idempotency_key": arguments.get("idempotency_key", ""),
            }
        elif name == "list_marketing_skills":
            from python_workers.skills_registry import MarketingSkillRegistry

            registry = MarketingSkillRegistry()
            skills = registry.list_skills(
                source=arguments.get("source"),
                category=arguments.get("category"),
                query=arguments.get("query"),
            )
            return {"count": len(skills), "skills": skills}
        elif name == "load_marketing_skill":
            from python_workers.skills_registry import MarketingSkillRegistry

            registry = MarketingSkillRegistry()
            return registry.load_skill(
                slug=str(arguments.get("slug", "")),
                include_references=bool(arguments.get("include_references", True)),
                grounded=bool(arguments.get("grounded", True)),
            )
        raise ValueError(f"Unknown MCP tool: {name}")

    def handle_request(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = req.get("method", "")
        req_id = req.get("id")
        params = req.get("params", {}) or {}
        meta = params.get("_meta", {}) or {}
        traceparent = meta.get(
            "traceparent",
            "00-00000000000000000000000000000000-0000000000000000-01",
        )

        if method == "notifications/initialized":
            return None
        if method in ("initialize", "server/discover"):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "stateless": method == "server/discover",
                    "capabilities": {
                        "tools": {"cacheScope": "global", "ttlMs": 3600000},
                        "mrtr": True,
                    },
                    "serverInfo": {"name": "meta-nexus-agent", "version": "2.0.0"},
                    "_meta": {"traceparent": traceparent},
                }
            }
        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "cacheScope": "global",
                    "ttlMs": 3600000,
                    "tools": self.get_tool_definitions(),
                }
            }
        if method == "tools/call":
            t_name = params.get("name", "")
            t_args = params.get("arguments", {}) or {}

            # Enforce Progent hard policies + MRTR for v2 multi-platform publish_post tool
            if t_name == "publish_post":
                from python_workers.policy_bridge import (
                    ApprovalToken,
                    IntegrityLevel,
                    PolicyError,
                    RiskTier,
                    ToolCallProposal,
                    canonical_payload_sha256,
                )

                raw_tok = meta.get("approval_token")
                tok_obj = (
                    ApprovalToken(
                        payload_sha256=str(raw_tok.get("payload_sha256", "")),
                        expires_at_unix=int(raw_tok.get("expires_at_unix", 0)),
                        signature_hex=str(raw_tok.get("signature_hex", "")),
                    )
                    if isinstance(raw_tok, dict)
                    else None
                )
                proposal = ToolCallProposal(
                    tool_name=t_name,
                    platform=str(t_args.get("platform", "x")),
                    arguments=t_args,
                    caller_integrity=IntegrityLevel.TRUSTED,
                    is_sponsored=bool(t_args.get("is_sponsored", False)),
                    uses_synthetic_ai_media=bool(t_args.get("uses_synthetic_ai_media", False)),
                    approval_token=tok_obj,
                )
                try:
                    tier = self.policy_gate.evaluate_hard_policies(proposal)
                except PolicyError as exc:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32003, "message": str(exc)},
                    }

                if tier >= RiskTier.TIER_3_EXTERNAL_WRITE and tok_obj is None:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "type": "InputRequiredResult",
                            "riskTier": tier.name,
                            "prompt": "Approve frozen Tier 3/4 external payload via signed HMAC token before execution",
                            "frozenPayloadSha256": canonical_payload_sha256(t_args),
                            "frozenArguments": t_args,
                            "_meta": {"traceparent": traceparent},
                        },
                    }

                try:
                    self.policy_gate.evaluate_tool_call(proposal)
                except PolicyError as exc:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32003, "message": str(exc)},
                    }

            try:
                out = self.call_tool(t_name, t_args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(out, indent=2)}],
                        "isError": False,
                        "_meta": {"traceparent": traceparent},
                    }
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                        "isError": True,
                        "_meta": {"traceparent": traceparent},
                    }
                }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"}
        }


def run_stdio_server():
    server = MetaNexusMCPServer()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = server.handle_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as e:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
