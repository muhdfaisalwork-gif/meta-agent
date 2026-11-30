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
    html = res.text

    for required_id in (
        'id="tab-skills"',
        'id="tab-youtube"',
        'id="tab-scrubber"',
        'id="tab-approvals"',
        'id="tab-sheet"',
        'id="tab-seo"',
        "MULTI-PLATFORM v2.0",
    ):
        assert required_id in html, f"Missing multi-platform dashboard element: {required_id}"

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
    assert "Multi-Platform Social Media Agent" in status_res.json()["project"]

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
    assert "Multi-Platform Social Media Agent" in readme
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
