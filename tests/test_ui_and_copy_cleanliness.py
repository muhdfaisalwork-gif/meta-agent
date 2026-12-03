"""Cleanliness, Multi-Platform UI, and Human-Natural Copy regression tests."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import app
from core.seo.github_seo import MetaNexusGitHubSEO


REPO_ROOT = Path(__file__).resolve().parent.parent


def test_dashboard_exposes_multiplatform_v2_tabs_and_no_ui_slop():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "no-cache" in res.headers.get("cache-control", "").lower()
    html = res.text

    for required_id in (
        'id="tab-overview"',
        'id="tab-btn-overview"',
        'id="tab-inbox"',
        'id="tab-btn-inbox"',
        'id="tab-revenue"',
        'id="tab-btn-revenue"',
        'id="tab-skills"',
        'id="tab-youtube"',
        'id="tab-scrubber"',
        'id="tab-approvals"',
        'id="tab-sheet"',
        'id="tab-seo"',
        "Social Nexus Agent",
        "MULTI-PLATFORM v2.0",
    ):
        assert required_id in html, f"Missing multi-platform dashboard element: {required_id}"

    # Overview hub is active by default (not hidden), while sheet is hidden
    assert 'id="tab-overview" class="tab-pane ' in html
    assert 'id="tab-overview" class="tab-pane hidden' not in html
    assert 'id="tab-sheet" class="tab-pane hidden' in html

    for platform_name in ("YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"):
        assert f'value="{platform_name}"' in html, f"Missing platform option: {platform_name}"

    for banned_ui in (
        "from-pink-600",
        "via-purple-600",
        "shadow-purple-500/20",
        "ZERO-API FB & IG STUDIO",
        "Viral Multi-Channel",
        "Run Full Autonomous Cycle",
        "seamlessly",
    ):
        assert banned_ui not in html, f"Found banned UI AI slop in index.html: {banned_ui}"


def test_status_and_scrubber_v2_rest_endpoint():
    client = TestClient(app)
    status_res = client.get("/api/status")
    assert status_res.status_code == 200
    proj = status_res.json()["project"]
    assert "Social Nexus Agent" in proj
    assert "Multi-Platform Social Media Agent" in proj

    scrub_res = client.post(
        "/api/v2/scrubber/check",
        json={
            "platform": "x",
            "text": "In today's fast-paced digital landscape, our 1.2% gain is seamless [RECEIPT:1].",
            "valid_receipts": ["1"],
        },
    )
    assert scrub_res.status_code == 200
    payload = scrub_res.json()
    assert payload["passed"] is True
    assert "1.2%" in payload["scrubbed_text"]
    assert "seamless" not in payload["scrubbed_text"].lower()


def test_readme_scores_100_and_avoids_ai_slop():
    seo_engine = MetaNexusGitHubSEO(repo_dir=str(REPO_ROOT))
    audit = seo_engine.audit_repository()
    assert audit["score"] == 100
    assert audit["grade"] == "A+"

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Social Nexus Agent" in readme
    assert "9-Platform Social Media Agent" in readme
    assert "G:\\Meta agent" not in readme
    assert "social_connectors.py" in readme
    assert "/api/v2/inbox/reply" in readme
    for platform_name in ("YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"):
        assert platform_name in readme, f"Missing platform {platform_name} in README.md"
    lower = readme.lower()

    for phrase in (
        "the #1 free",
        "viral multi-channel",
        "delve",
        "tapestry",
        "pivotal",
        "game-changer",
        "revolutionary",
        "seamless",
    ):
        assert not re.search(rf"\b{re.escape(phrase)}\b", lower), (
            f"Found AI slop cliché '{phrase}' in README.md"
        )


def test_dashboard_dom_ids_and_handlers_match_js():
    html = (REPO_ROOT / "static" / "index.html").read_text(encoding="utf-8")
    js = (REPO_ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

    ids_html = set(re.findall(r'id="([^"]+)"', html))
    ids_js = set(re.findall(r'getElementById\([\'"]([^\'"]+)[\'"]\)', js))
    assert not (ids_js - ids_html)

    tabs_js = set(re.findall(r'switchTab\([\'"]([^\'"]+)[\'"]\)', html + js))
    for t in tabs_js:
        assert f"tab-{t}" in ids_html
        assert f"tab-btn-{t}" in ids_html

    onclicks_html = set(re.findall(r'onclick="([a-zA-Z0-9_]+)\(', html))
    fns_js = set(re.findall(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(', js))
    assert not (onclicks_html - fns_js)


def test_nine_platform_matrix_dispatch_and_ytdlp_detection():
    from core.ytdlp.extractor import YtDlpExtractor

    client = TestClient(app)
    res = client.get("/api/v2/platforms")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] == 9
    names = [p["name"] for p in data["platforms"]]
    assert names == ["YouTube", "Instagram", "Facebook", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"]
    assert all(p.get("skill_slug") for p in data["platforms"])

    ext = YtDlpExtractor()
    assert ext.detect_platform("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "YouTube"
    assert ext.detect_platform("https://youtu.be/dQw4w9WgXcQ") == "YouTube"
    assert ext.detect_platform("https://www.threads.net/@dev/post/C9Test") == "Threads"
    assert ext.detect_platform("https://www.tiktok.com/@dev/video/7123456") == "TikTok"
    assert ext.detect_platform("https://x.com/builder/status/12345") == "X"
    assert ext.detect_platform("https://www.linkedin.com/posts/builder_123") == "LinkedIn"
    assert ext.detect_platform("https://www.reddit.com/r/LocalLLaMA/comments/abc123/test/") == "Reddit"
    assert ext.detect_platform("https://www.facebook.com/reel/999/") == "Facebook"
    assert ext.detect_platform("https://www.instagram.com/reel/C8Test/") == "Instagram"

    for plat in ("YouTube", "Threads", "WhatsApp", "X", "TikTok", "LinkedIn", "Reddit"):
        pub = client.post(
            "/api/publish",
            json={
                "platform": plat,
                "title": "How we cut retry latency to 420ms",
                "caption": "Benchmarked our local queue at 420ms p95 [RECEIPT:1].",
                "dry_run": True,
            },
        )
        assert pub.status_code == 200
        pub_json = pub.json()
        assert pub_json["status"] == "success"
        assert pub_json["platform"] == plat
        assert pub_json["dry_run"] is True

        com = client.post(
            "/api/comments/run",
            json={
                "platform": plat,
                "mode": "auto_reply",
                "author_name": "@builder",
                "comment_text": "How does your SQLite receipt check handle retries?",
                "hashtag_or_topic": "aiagents",
            },
        )
        assert com.status_code == 200
        com_json = com.json()
        assert com_json["status"] == "success"
        assert com_json["platform"] == plat
        assert com_json["reply_text"]


def test_real_connectors_auth_required_and_mocked_publish(monkeypatch):
    from unittest.mock import MagicMock
    from python_workers.connectors import social_connectors

    client = TestClient(app)

    # Clear env tokens so live publish returns truthful auth_required instead of fake URLs
    for var in (
        "X_OAUTH2_ACCESS_TOKEN",
        "X_BEARER_TOKEN",
        "YOUTUBE_OAUTH_ACCESS_TOKEN",
        "THREADS_ACCESS_TOKEN",
        "WHATSAPP_ACCESS_TOKEN",
        "TIKTOK_ACCESS_TOKEN",
        "LINKEDIN_ACCESS_TOKEN",
        "REDDIT_ACCESS_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)

    no_auth_res = client.post(
        "/api/publish",
        json={
            "platform": "X",
            "caption": "Local SQLite queue benchmark at 420ms [RECEIPT:1].",
            "dry_run": False,
        },
    )
    assert no_auth_res.status_code == 200
    assert no_auth_res.json()["status"] == "auth_required"
    assert no_auth_res.json()["posted_url"] == ""

    # Progent Policy Gate enforces FTC #ad on sponsored posts
    ftc_blocked = client.post(
        "/api/publish",
        json={
            "platform": "LinkedIn",
            "caption": "Check out AcmeCloud today [RECEIPT:1].",
            "is_sponsored": True,
            "dry_run": True,
        },
    )
    assert ftc_blocked.status_code == 200
    assert ftc_blocked.json()["status"] == "blocked_by_policy_gate"

    # Mocked real REST publish across non-Meta platforms
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "id": "real_99",
        "data": {"id": "tweet_99", "publish_id": "tt_99"},
        "messages": [{"id": "wamid.99"}],
        "json": {"data": {"id": "rd_99", "url": "https://www.reddit.com/r/SideProject/comments/rd_99/"}},
    }
    monkeypatch.setattr(social_connectors.httpx, "post", lambda *args, **kwargs: fake_resp)

    monkeypatch.setenv("X_OAUTH2_ACCESS_TOKEN", "tok_x")
    x_live = social_connectors.dispatch_publish("x", "Local queue p95 420ms")
    assert x_live["status"] == "published"
    assert x_live["posted_url"] == "https://x.com/i/status/tweet_99"

    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "tok_th")
    th_live = social_connectors.dispatch_publish("threads", "Threads 2-step post")
    assert th_live["status"] == "published"
    assert th_live["posted_url"] == "https://www.threads.net/t/real_99"

    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "tok_wa")
    wa_live = social_connectors.dispatch_publish("whatsapp", "Order update", recipient_id="+15551234567")
    assert wa_live["status"] == "published"
    assert wa_live["posted_url"] == "whatsapp://message/wamid.99"


def test_binary_cookie_scan_no_single_byte_x_false_positive(tmp_path, monkeypatch):
    from core.browser.meta_browser import MetaBrowserEngine

    monkeypatch.delenv("X_OAUTH2_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("X_BEARER_TOKEN", raising=False)
    engine = MetaBrowserEngine(headless=True)
    engine.chrome_profile_dir = str(tmp_path)
    engine.storage_state_path = str(tmp_path / "storage_state.json")
    engine.cookies_txt_path = str(tmp_path / "cookies.txt")

    cookies_dir = tmp_path / "Default" / "Network"
    cookies_dir.mkdir(parents=True)
    # Write a binary file containing 'x' and 'auth_token' text but NOT domain 'x.com' or 'twitter.com'
    (cookies_dir / "Cookies").write_bytes(b"SQLite format 3\x00" + b"x" * 2048 + b"auth_token")

    status = engine.get_auth_status()
    assert status["platforms"]["x"]["authenticated"] is False


def test_inbox_and_revenue_v2_endpoints():
    client = TestClient(app)

    # 1. Unified Inbox: TikTok US DM must be blocked by 422 compliance rule
    tt_blocked = client.post(
        "/api/v2/inbox/reply",
        json={
            "platform": "tiktok",
            "country_iso": "US",
            "thread_key": "tt_us:1",
            "draft_text": "Hey there [RECEIPT:1]",
            "record_inbound_first": True,
        },
    )
    assert tt_blocked.status_code == 422

    # 2. Unified Inbox: Instagram reply after inbound succeeds with US disclosure
    ig_ok = client.post(
        "/api/v2/inbox/reply",
        json={
            "platform": "instagram",
            "country_iso": "US",
            "thread_key": "ig_inbox:99",
            "draft_text": "Local queue hits 420ms [RECEIPT:1].",
            "record_inbound_first": True,
        },
    )
    assert ig_ok.status_code == 200
    assert ig_ok.json()["status"] == "sent"
    assert "[Automated AI Assistant]" in ig_ok.json()["final_copy"]

    # 3. Revenue ICP Scorer + Pitch + Cold Email Hygiene
    score_res = client.post(
        "/api/v2/revenue/score-buyer",
        json={"author_title": "Founder", "text": "Looking for agency help replacing our current tool"},
    )
    assert score_res.status_code == 200
    assert score_res.json()["score"] == 3
    assert score_res.json()["enrich_eligible"] is True

    pitch_res = client.post("/api/v2/revenue/sponsor-pitch", json={"brand_name": "TestBrand"})
    assert pitch_res.status_code == 200
    assert "[RECEIPT:1]" in pitch_res.json()["pitch"]

    hygiene_res = client.post(
        "/api/v2/revenue/cold-email-check",
        json={
            "sender_domain": "get-metanexus.com",
            "primary_domain": "metanexus.ai",
            "recipient_email": "alex@acme.io",
            "body_text": pitch_res.json()["pitch"],
        },
    )
    assert hygiene_res.status_code == 200
    assert hygiene_res.json()["passed"] is True
