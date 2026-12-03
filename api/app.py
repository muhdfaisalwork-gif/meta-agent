import os
import sys
import threading
import importlib
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db.database import init_db, get_connection
from core.config_loader import load_config, save_config, get_abs_path
from core.browser.meta_browser import MetaBrowserEngine
from core.excel.sheet_manager import MasterSheetManager
from core.mixer.media_mixer import MediaMusicMixer
from core.llm.client import UniversalLLMClient
from core.brain.brain import BrainManager
from core.guardrails.anti_ban import AntiBanGuardrails
from core.mcp.server import MetaNexusMCPServer
from main_agent import MetaMasterOrchestrator
from api.routes import seo

mod_01 = importlib.import_module("01_login_setup")
mod_02 = importlib.import_module("02_saved_extractor")
mod_03 = importlib.import_module("03_media_music_mixer")
mod_04 = importlib.import_module("04_ig_publisher_commenter")
mod_05 = importlib.import_module("05_fb_publisher_commenter")

mcp_server = MetaNexusMCPServer()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    MasterSheetManager().ensure_sheet_exists()
    MediaMusicMixer().ensure_sample_music_library()
    yield


app = FastAPI(
    title="Social Nexus Agent — 9-Platform Social Media Studio",
    description="Two-Plane Rust Control Plane + Python Execution Plane across 9 platforms (YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit) with Unified Inbox, Revenue Outreach, 39 verified skills, MCP 2026-07-28, and A2A v1.0.",
    version="2.0.0",
    lifespan=lifespan
)

_allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "").strip()
_allowed_origins = (
    [o.strip() for o in _allowed_origins_env.split(",") if o.strip()]
    if _allowed_origins_env
    else ["http://localhost:8005", "http://127.0.0.1:8005"]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(seo.router)


@app.middleware("http")
async def add_no_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response


class CookiePayload(BaseModel):
    ig_sessionid: Optional[str] = None
    fb_c_user: Optional[str] = None
    fb_xs: Optional[str] = None
    x_auth_token: Optional[str] = None
    tiktok_sessionid: Optional[str] = None
    linkedin_li_at: Optional[str] = None
    youtube_sapisid: Optional[str] = None
    reddit_session: Optional[str] = None
    threads_sessionid: Optional[str] = None
    whatsapp_session: Optional[str] = None


class ExtractPayload(BaseModel):
    platform: str = "both"
    url: Optional[str] = None
    max_items: int = 3


class MixerPayload(BaseModel):
    scenario: str = "batch"
    video_id: Optional[int] = None
    video_path: Optional[str] = None
    hook_text: Optional[str] = "How we cut order execution latency from 1.2s to 420ms"
    mp3_name: Optional[str] = None
    duration_sec: int = 15
    native_song: Optional[str] = "Trending Synthwave Audio"


class CaptionDraftPayload(BaseModel):
    topic_or_title: str
    original_caption: str = ""
    creator_handle: str = "@raulfinternational"
    platform: str = "Instagram"
    hook_formula: str = "R2"


class PublishPayload(BaseModel):
    platform: str = "Instagram"
    video_id: Optional[int] = None
    media_path: Optional[str] = None
    caption: Optional[str] = None
    title: Optional[str] = None
    native_music_query: Optional[str] = None
    dry_run: bool = False
    is_sponsored: bool = False
    uses_synthetic_ai_media: bool = False
    ai_synthetic_disclosure_toggle: bool = False
    subreddit: Optional[str] = "SideProject"
    recipient_id: Optional[str] = ""


class CommentPayload(BaseModel):
    platform: str = "Instagram"
    mode: str = "auto_reply"
    post_context: str = "Shipping our Zero-API Meta Agent with Playwright, yt-dlp, and FFmpeg."
    comment_text: Optional[str] = None
    author_name: Optional[str] = "@builder"
    hashtag_or_topic: str = "aiagents"


class StoryReceiptPayload(BaseModel):
    category: str
    title: str
    detail: str
    metrics_receipts: str = ""
    url: str = ""
    tags: str = ""


@app.get("/api/status")
def get_status():
    orch = MetaMasterOrchestrator()
    status = orch.get_system_status()
    brain = BrainManager()
    status["brain_receipts_count"] = len(brain.get_story_bank())
    return status


@app.post("/api/auth/cookies")
def save_cookies(payload: CookiePayload):
    engine = MetaBrowserEngine()
    return engine.save_platform_cookies(
        ig_sessionid=payload.ig_sessionid,
        fb_c_user=payload.fb_c_user,
        fb_xs=payload.fb_xs,
        x_auth_token=payload.x_auth_token,
        tiktok_sessionid=payload.tiktok_sessionid,
        linkedin_li_at=payload.linkedin_li_at,
        youtube_sapisid=payload.youtube_sapisid,
        reddit_session=payload.reddit_session,
        threads_sessionid=payload.threads_sessionid,
        whatsapp_session=payload.whatsapp_session,
    )


@app.post("/api/auth/launch-browser")
async def launch_interactive_login(request: Request):
    platforms = None
    try:
        raw_body = await request.body()
        if raw_body:
            data = await request.json()
            if isinstance(data, dict) and data.get("platforms"):
                platforms = [str(p) for p in data["platforms"]]
    except Exception:
        platforms = None
    threading.Thread(
        target=mod_01.run_interactive_login,
        kwargs={"wait_seconds": 180, "platforms": platforms},
        daemon=True,
    ).start()
    return {
        "status": "launched",
        "platforms": platforms or ["instagram", "facebook", "threads", "whatsapp", "youtube", "x", "tiktok", "linkedin", "reddit"],
        "message": "Launched Chrome Persistent Context across requested platforms. Sign in and close the window to lock cookies.",
    }


@app.get("/api/sheet")
def get_sheet_rows(platform: Optional[str] = None, status: Optional[str] = None):
    sheet = MasterSheetManager()
    rows = sheet.get_all_rows(platform=platform, status=status)
    return {
        "excel_path": sheet.excel_path,
        "count": len(rows),
        "rows": rows
    }


@app.get("/api/sheet/download")
def download_excel_sheet():
    sheet = MasterSheetManager()
    path = sheet.sync_db_to_excel()
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="saved_videos_log.xlsx"
    )


@app.post("/api/extract")
def run_extractor(payload: ExtractPayload):
    extractor = mod_02.SavedVideoExtractor(headless=True)
    if payload.url and payload.url.strip():
        plat = None if payload.platform.lower() in ("both", "auto", "auto-detect") else payload.platform
        return extractor.process_video_url(payload.url.strip(), platform=plat)
    return extractor.run_extraction_pipeline(platform=payload.platform, max_items=payload.max_items)


@app.get("/api/music")
def list_music():
    mixer = MediaMusicMixer()
    return {"tracks": mixer.list_music_tracks()}


@app.post("/api/mixer")
def run_mixer(payload: MixerPayload):
    mixer = MediaMusicMixer()
    tracks = mixer.list_music_tracks()
    mp3_target = payload.mp3_name or (tracks[0]["path"] if tracks else "")

    sc = payload.scenario.lower()
    if sc == "a":
        vpath = payload.video_path
        if not vpath and payload.video_id:
            matches = [r for r in MasterSheetManager().get_all_rows() if r["id"] == payload.video_id]
            if matches:
                vpath = matches[0].get("local_mp4_path")
        if not vpath:
            rows = MasterSheetManager().get_all_rows()
            if rows:
                vpath = rows[0].get("local_mp4_path")
                payload.video_id = rows[0]["id"]
        return mixer.mix_video_with_mp3(vpath or "", mp3_target, video_id=payload.video_id)
    elif sc == "b":
        img_path = mixer.generate_quote_card_image(hook_text=payload.hook_text or "Meta Nexus Agent")
        return mixer.image_and_mp3_to_reel(
            image_path=img_path,
            mp3_name_or_path=mp3_target,
            duration_sec=payload.duration_sec,
            video_id=payload.video_id
        )
    elif sc == "c":
        vid = payload.video_id or 1
        return mixer.flag_native_ui_music(video_id=vid, native_song_query=payload.native_song or "Trending Audio")
    else:
        return mod_03.process_pending_sheet_videos(default_mp3=payload.mp3_name)


@app.post("/api/caption/draft")
def draft_caption(payload: CaptionDraftPayload):
    llm = UniversalLLMClient()
    return llm.rewrite_reel_caption(
        original_title=payload.topic_or_title,
        original_caption=payload.original_caption,
        creator_handle=payload.creator_handle,
        platform=payload.platform,
        hook_formula=payload.hook_formula
    )


@app.post("/api/publish")
def publish_media(payload: PublishPayload):
    from python_workers.multi_platform import MultiPlatformDispatcher

    return MultiPlatformDispatcher().publish(
        platform=payload.platform,
        video_id=payload.video_id,
        media_path=payload.media_path,
        caption=payload.caption,
        title=payload.title,
        native_music_query=payload.native_music_query,
        dry_run=payload.dry_run,
        is_sponsored=payload.is_sponsored,
        uses_synthetic_ai_media=payload.uses_synthetic_ai_media,
        ai_synthetic_disclosure_toggle=payload.ai_synthetic_disclosure_toggle,
        subreddit=payload.subreddit,
        recipient_id=payload.recipient_id,
    )


@app.post("/api/comments/run")
def run_comments(payload: CommentPayload):
    from python_workers.multi_platform import MultiPlatformDispatcher

    return MultiPlatformDispatcher().run_comment(
        platform=payload.platform,
        mode=payload.mode,
        post_context=payload.post_context,
        comment_text=payload.comment_text,
        author_name=payload.author_name or "@user",
        hashtag_or_topic=payload.hashtag_or_topic,
    )


@app.get("/api/comments/log")
def get_comments_log():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM comments_log ORDER BY id DESC LIMIT 50")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "comments": rows}


@app.get("/api/brain")
def get_brain_data():
    brain = BrainManager()
    return {
        "story_bank": brain.get_story_bank(),
        "voice_profile": brain.get_voice_profile(),
        "heuristics": brain.get_heuristics()
    }


@app.post("/api/brain/receipt")
def add_brain_receipt(payload: StoryReceiptPayload):
    brain = BrainManager()
    row = brain.add_story_receipt(
        category=payload.category,
        title=payload.title,
        detail=payload.detail,
        metrics_receipts=payload.metrics_receipts,
        url=payload.url,
        tags=payload.tags
    )
    return {"status": "success", "receipt": row}


@app.get("/api/settings")
def get_settings():
    return load_config()


@app.post("/api/settings")
async def update_settings(request: Request):
    body = await request.json()
    cfg = load_config()
    for k, v in body.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k] = {**cfg[k], **v}
        else:
            cfg[k] = v
    save_config(cfg)
    return {"status": "success", "config": cfg}


@app.post("/api/auto-cycle")
def trigger_auto_cycle():
    orch = MetaMasterOrchestrator()
    return orch.run_full_autonomous_cycle(dry_run=False)


@app.get("/.well-known/oauth-protected-resource")
def oauth_protected_resource_metadata():
    expected_audience = os.getenv("NEXUS_MCP_AUDIENCE", "https://mcp.meta-nexus.internal")
    return {
        "resource": expected_audience,
        "authorization_servers": ["https://auth.meta-nexus.internal"],
        "scopes_supported": ["mcp:read", "mcp:write:tier2", "mcp:write:tier3"],
        "bearer_methods_supported": ["header"],
        "mcp_spec_version": "2026-07-28",
    }


def _dispatch_mcp_request(body: Dict[str, Any], request: Request, strict_headers: bool = False):
    from fastapi.responses import JSONResponse

    method = str(body.get("method", ""))
    req_id = body.get("id")
    expected_audience = os.getenv("NEXUS_MCP_AUDIENCE", "https://mcp.meta-nexus.internal")
    require_auth = strict_headers or os.getenv("NEXUS_REQUIRE_AUTH", "0") == "1"

    audience_hdr = request.headers.get("X-OAuth-Audience", "")
    if require_auth:
        if audience_hdr != expected_audience:
            return JSONResponse(
                status_code=401,
                content={
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32001, "message": "RFC 8707 audience missing or mismatched"},
                },
            )
    elif audience_hdr and audience_hdr != expected_audience:
        return JSONResponse(
            status_code=401,
            content={
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32001, "message": "RFC 8707 audience mismatch"},
            },
        )

    mcp_method_hdr = request.headers.get("Mcp-Method")
    if strict_headers or mcp_method_hdr is not None:
        if mcp_method_hdr != method:
            return JSONResponse(
                status_code=400,
                content={
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32600,
                        "message": "MCP 2026-07-28 violation: Mcp-Method HTTP header must match JSON-RPC method",
                    },
                },
            )

    if method == "tools/call":
        mcp_name_hdr = request.headers.get("Mcp-Name")
        tool_name = str((body.get("params") or {}).get("name", ""))
        if mcp_name_hdr is not None and mcp_name_hdr != tool_name:
            return JSONResponse(
                status_code=400,
                content={
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32600, "message": "Mcp-Name header does not match tool name"},
                },
            )

    res = mcp_server.handle_request(body)
    if res and isinstance(res.get("error"), dict) and res["error"].get("code") == -32003:
        return JSONResponse(status_code=403, content=res)
    return res or {}


@app.post("/mcp")
@app.post("/api/mcp")
async def handle_mcp_http(request: Request):
    try:
        body = await request.json()
        return _dispatch_mcp_request(body, request, strict_headers=False)
    except Exception as e:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}}


@app.post("/mcp/2026-07-28")
async def handle_mcp_2026_strict(request: Request):
    try:
        body = await request.json()
        return _dispatch_mcp_request(body, request, strict_headers=True)
    except Exception as e:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}}


@app.get("/mcp")
@app.get("/api/mcp")
def get_mcp_status():
    return {
        "status": "online",
        "name": "meta-nexus-agent",
        "protocol": "Model Context Protocol (MCP 2026-07-28, JSON-RPC 2.0)",
        "tools_available": [t["name"] for t in mcp_server.get_tool_definitions()]
    }


@app.get("/.well-known/agent.json")
def a2a_agent_card():
    return {
        "a2aVersion": "1.0",
        "name": "social-nexus-agent",
        "description": "9-platform social media agent (YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit), video assembly, unified inbox, sponsor and buyer acquisition agent",
        "endPoint": "/a2a/v1/tasks",
        "capabilities": ["social.publish", "media.shortform.assemble", "crm.sponsor.discover", "inbox.triage"],
        "signature": {
            "alg": "Ed25519",
            "kid": "nexus-2026-key-1",
            "jws": "eyJhbGciOiJFZDI1NTE5In0..signed_agent_card_payload",
        },
    }


@app.post("/a2a/v1/tasks")
async def a2a_task_handler(request: Request):
    from fastapi.responses import JSONResponse
    from python_workers.policy_bridge import PlatformStateError

    task = await request.json()
    task_id = str(task.get("task_id", "task-0"))
    skill = str(task.get("skill", ""))
    inp = task.get("input") or {}

    if skill == "inbox.triage.reply":
        thread_key = str(inp.get("thread_key", "ig_thread:default"))
        idem = str(inp.get("idempotency_key", task_id))
        draft = str(inp.get("draft_text", ""))
        is_private_reply = bool(inp.get("is_comment_private_reply", False))
        try:
            final_copy = mcp_server.restate_host.execute_durable_thread_reply(
                object_key=thread_key,
                idempotency_key=idem,
                draft_body=draft,
                is_comment_private_reply=is_private_reply,
            )
            return {
                "a2aVersion": "1.0",
                "taskId": task_id,
                "state": "completed",
                "artifacts": [{"type": "text/plain", "content": final_copy}],
            }
        except PlatformStateError as exc:
            return JSONResponse(
                status_code=422,
                content={
                    "a2aVersion": "1.0",
                    "taskId": task_id,
                    "state": "failed",
                    "error": str(exc),
                },
            )
    return {"a2aVersion": "1.0", "taskId": task_id, "state": "working"}


@app.get("/api/v2/platforms")
def v2_platforms_matrix():
    from python_workers.multi_platform import MultiPlatformDispatcher

    platforms = MultiPlatformDispatcher().get_platforms_matrix()
    return {"count": len(platforms), "platforms": platforms}


@app.post("/api/v2/lint/youtube")
async def v2_lint_youtube(request: Request):
    body = await request.json()
    return mcp_server.call_tool("lint_youtube_package", body)


@app.post("/api/v2/triage")
async def v2_triage_inbound(request: Request):
    from python_workers.quarantined_llm import classify_untrusted_inbound

    body = await request.json()
    res = await classify_untrusted_inbound(
        raw_text=str(body.get("raw_text", "")),
        platform=str(body.get("platform", "instagram")),
    )
    return res.model_dump()


@app.post("/api/v2/inbound/record")
async def v2_record_inbound(request: Request):
    from fastapi.responses import JSONResponse

    body = await request.json()
    thread_key = str(body.get("thread_key", "")).strip()
    if not thread_key:
        return JSONResponse(status_code=400, content={"error": "thread_key is required"})
    mcp_server.restate_host.record_inbound_event(
        object_key=thread_key,
        platform=str(body.get("platform", "instagram")),
        country_iso=str(body.get("country_iso", "US")),
    )
    return {"status": "recorded", "thread_key": thread_key}


@app.post("/api/v2/inbox/reply")
async def v2_inbox_reply(request: Request):
    from fastapi.responses import JSONResponse
    from python_workers.policy_bridge import PlatformStateError

    body = await request.json()
    thread_key = str(body.get("thread_key", "")).strip()
    if not thread_key:
        return JSONResponse(status_code=400, content={"error": "thread_key is required"})

    platform = str(body.get("platform", "instagram")).strip().lower()
    country_iso = str(body.get("country_iso", "US")).strip().upper()
    if body.get("record_inbound_first"):
        mcp_server.restate_host.record_inbound_event(
            object_key=thread_key,
            platform=platform,
            country_iso=country_iso,
        )

    try:
        final_copy = mcp_server.restate_host.execute_durable_thread_reply(
            object_key=thread_key,
            idempotency_key=str(body.get("idempotency_key", f"idem:{thread_key}")),
            draft_body=str(body.get("draft_text", "")),
            is_comment_private_reply=bool(body.get("is_comment_private_reply", False)),
            is_approved_whatsapp_template=bool(body.get("is_approved_whatsapp_template", False)),
        )
        return {"status": "sent", "thread_key": thread_key, "platform": platform, "final_copy": final_copy}
    except PlatformStateError as exc:
        return JSONResponse(status_code=422, content={"status": "blocked", "error": str(exc)})


@app.post("/api/v2/revenue/extract-sponsors")
async def v2_extract_sponsors(request: Request):
    from dataclasses import asdict
    from python_workers.pipelines.revenue_and_outreach import extract_sponsors_from_transcript

    body = await request.json()
    extractions = extract_sponsors_from_transcript(
        video_id=str(body.get("video_id", "vid_1")),
        description_text=str(body.get("description_text", "")),
        transcript_segments=list(body.get("transcript_segments") or []),
    )
    return {"count": len(extractions), "sponsors": [asdict(e) for e in extractions]}


@app.post("/api/v2/revenue/sponsor-pitch")
async def v2_sponsor_pitch(request: Request):
    from python_workers.pipelines.revenue_and_outreach import draft_80_word_sponsor_pitch

    body = await request.json()
    pitch = draft_80_word_sponsor_pitch(
        brand_name=str(body.get("brand_name", "AcmeCloud")),
        competitor_channel_name=str(body.get("competitor_channel_name", "InfraWeekly")),
        trailing_30d_engaged_views=int(body.get("trailing_30d_engaged_views", 42000)),
        trailing_30d_ctr_pct=float(body.get("trailing_30d_ctr_pct", 5.8)),
        trailing_30d_avd_min=float(body.get("trailing_30d_avd_min", 6.4)),
        receipt_id=str(body.get("receipt_id", "1")),
        postal_address=str(body.get("postal_address", "100 Main St, Austin, TX 78701")),
    )
    return {"pitch": pitch, "word_count": len(pitch.split())}


@app.post("/api/v2/revenue/score-buyer")
async def v2_score_buyer(request: Request):
    from python_workers.pipelines.revenue_and_outreach import score_buyer_intent_icp

    body = await request.json()
    score = score_buyer_intent_icp(
        text=str(body.get("text", "")),
        author_title=str(body.get("author_title", "")),
    )
    return {"score": score, "max_score": 3, "enrich_eligible": score >= 2}


@app.post("/api/v2/revenue/cold-email-check")
async def v2_cold_email_check(request: Request):
    from python_workers.pipelines.revenue_and_outreach import validate_cold_email_hygiene

    body = await request.json()
    errors = validate_cold_email_hygiene(
        sender_domain=str(body.get("sender_domain", "")),
        primary_domain=str(body.get("primary_domain", "")),
        recipient_email=str(body.get("recipient_email", "")),
        body_text=str(body.get("body_text", "")),
        recent_bounce_rate_pct=float(body.get("recent_bounce_rate_pct", 0.0)),
        recent_spam_complaint_pct=float(body.get("recent_spam_complaint_pct", 0.0)),
    )
    return {"passed": len(errors) == 0, "errors": errors}


@app.post("/api/v2/policy/issue-approval")
async def v2_issue_approval(request: Request):
    import hmac
    from fastapi.responses import JSONResponse
    from python_workers.policy_bridge import IntegrityLevel, PolicyError, ToolCallProposal

    approver_key = request.headers.get("X-Nexus-Approver-Key", "")
    expected_key = os.getenv("NEXUS_APPROVER_KEY") or mcp_server.policy_gate.approval_secret.decode("utf-8")
    if not approver_key or not hmac.compare_digest(approver_key.encode("utf-8"), expected_key.encode("utf-8")):
        return JSONResponse(status_code=401, content={"error": "Unauthorized: invalid or missing X-Nexus-Approver-Key"})

    body = await request.json()
    tool_name = str(body.get("tool_name", "publish_post"))
    arguments = body.get("arguments") or {}
    proposal = ToolCallProposal(
        tool_name=tool_name,
        platform=str(arguments.get("platform", body.get("platform", "x"))),
        arguments=arguments,
        caller_integrity=IntegrityLevel.TRUSTED,
        is_sponsored=bool(arguments.get("is_sponsored", False)),
        uses_synthetic_ai_media=bool(arguments.get("uses_synthetic_ai_media", False)),
    )
    try:
        mcp_server.policy_gate.evaluate_hard_policies(proposal)
    except PolicyError as exc:
        return JSONResponse(status_code=403, content={"error": str(exc)})
    tok = mcp_server.policy_gate.issue_approval_token(
        arguments=arguments,
        ttl_secs=int(body.get("ttl_secs", 300)),
    )
    return tok.__dict__


@app.get("/api/v2/skills")
async def v2_list_skills(
    source: Optional[str] = None,
    category: Optional[str] = None,
    query: Optional[str] = None,
):
    from python_workers.policy_bridge import PolicyError
    from python_workers.skills_registry import MarketingSkillRegistry

    try:
        items = MarketingSkillRegistry().list_skills(
            source=source, category=category, query=query
        )
        return {"count": len(items), "skills": items}
    except PolicyError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.post("/api/v2/skills/verify")
async def v2_verify_skills():
    from python_workers.policy_bridge import PolicyError
    from python_workers.skills_registry import MarketingSkillRegistry

    try:
        return MarketingSkillRegistry().verify_manifest()
    except PolicyError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.get("/api/v2/skills/{slug:path}")
async def v2_load_skill(
    slug: str,
    include_references: bool = True,
    grounded: bool = True,
):
    from python_workers.policy_bridge import PolicyError
    from python_workers.skills_registry import MarketingSkillRegistry

    try:
        return MarketingSkillRegistry().load_skill(
            slug=slug,
            include_references=include_references,
            grounded=grounded,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PolicyError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/v2/scrubber/check")
async def v2_scrubber_check(request: Request):
    body = await request.json()
    text = str(body.get("text", ""))
    platform = str(body.get("platform", "x"))
    raw_receipts = body.get("valid_receipts") or []
    valid_receipts = {str(r).strip() for r in raw_receipts if str(r).strip()}
    res = mcp_server.scrubber.scrub_four_pass(
        text,
        valid_receipts=valid_receipts,
        platform=platform,
    )
    return {
        "passed": res.passed,
        "scrubbed_text": res.scrubbed_text,
        "violations": res.violations,
        "platform": platform,
    }


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
READY_DIR = get_abs_path("ready_to_post")
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(READY_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/ready_to_post", StaticFiles(directory=READY_DIR), name="ready_to_post")


@app.get("/")
def serve_dashboard():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Social Nexus Agent Studio API running."}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
