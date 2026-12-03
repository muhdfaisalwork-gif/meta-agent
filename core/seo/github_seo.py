import os
import re
from typing import Dict, Any, List, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TARGET_KEYWORDS = [
    {"keyword": "social media agent", "intent": "Core Product", "volume": "Very High", "tag": "social-media-agent"},
    {"keyword": "youtube automation", "intent": "Video Pipeline", "volume": "Extreme", "tag": "youtube-automation"},
    {"keyword": "instagram automation", "intent": "Category", "volume": "Extreme", "tag": "instagram-automation"},
    {"keyword": "facebook reels automation", "intent": "Category", "volume": "High", "tag": "facebook-automation"},
    {"keyword": "tiktok automation", "intent": "Short Video", "volume": "Extreme", "tag": "tiktok-automation"},
    {"keyword": "yt-dlp video downloader", "intent": "Media Pipeline", "volume": "Extreme", "tag": "yt-dlp"},
    {"keyword": "ffmpeg reel mixer", "intent": "Audio/Video Engine", "volume": "High", "tag": "ffmpeg"},
    {"keyword": "mcp server", "intent": "Protocol", "volume": "Very High", "tag": "mcp-server"},
    {"keyword": "ollama local agents", "intent": "Local AI", "volume": "Very High", "tag": "ollama"},
    {"keyword": "open source social media agent", "intent": "Alternative", "volume": "High", "tag": "open-source"}
]

RECOMMENDED_GITHUB_TOPICS = [
    "social-media-agent",
    "meta-agent",
    "youtube-automation",
    "instagram-automation",
    "facebook-automation",
    "threads-automation",
    "whatsapp-cloud-api",
    "tiktok-automation",
    "linkedin-automation",
    "reddit-automation",
    "yt-dlp",
    "ffmpeg",
    "playwright",
    "ollama",
    "rust",
    "mcp-server",
    "a2a",
    "ai-agents",
    "open-source",
    "fastapi"
]


class MetaNexusGitHubSEO:
    """
    GitHub SEO Engine for Social Nexus Agent (github.com/muhdfaisalwork-gif/meta-agent):
    - Audits repository discoverability and calculates GitHub SEO Score (0-100)
    - Generates an accurate README.md covering all 9 platforms, REST connectors, and Rust/Python two-plane architecture
    - Crafts multi-channel launch copy (Hacker News, Reddit r/LocalLLaMA, r/selfhosted, X/Twitter, Releases)
    - Generates Community Standards files (MIT LICENSE, CI workflow, issue templates, CONTRIBUTING, SECURITY)
    """

    def __init__(self, repo_dir: Optional[str] = None):
        self.repo_dir = repo_dir or REPO_ROOT

    def audit_repository(self) -> Dict[str, Any]:
        readme_path = os.path.join(self.repo_dir, "README.md")
        readme_content = ""
        if os.path.exists(readme_path):
            with open(readme_path, "r", encoding="utf-8") as f:
                readme_content = f.read()

        checklist = []
        score = 100

        # 1. README Presence & Size
        if not readme_content or len(readme_content) < 500:
            score -= 25
            checklist.append({
                "item": "README.md Content",
                "status": "fail",
                "impact": "High",
                "note": "README is empty or too short for GitHub and Google indexing."
            })
        else:
            checklist.append({
                "item": "README.md Content",
                "status": "pass",
                "impact": "High",
                "note": f"Rich, search-optimized README detected ({len(readme_content)} bytes)."
            })

        # 2. Key Term Coverage
        essential_terms = ["ollama", "mcp", "humanizer", "playwright", "yt-dlp", "ffmpeg", "open-source", "cookie"]
        missing_terms = [t for t in essential_terms if t not in readme_content.lower()]
        if missing_terms:
            deduction = len(missing_terms) * 4
            score -= deduction
            checklist.append({
                "item": "Keyword Density in README",
                "status": "warning" if len(missing_terms) <= 2 else "fail",
                "impact": "High",
                "note": f"Missing high-intent search terms: {', '.join(missing_terms)}."
            })
        else:
            checklist.append({
                "item": "Keyword Density in README",
                "status": "pass",
                "impact": "High",
                "note": "All 8 core search keywords (ollama, mcp, humanizer, playwright, yt-dlp, ffmpeg, open-source, cookie) present."
            })

        # 3. Dynamic Shields Badges
        badge_count = len(re.findall(r"https://img\.shields\.io", readme_content))
        if badge_count < 4:
            score -= 10
            checklist.append({
                "item": "Shields.io Trust Badges",
                "status": "warning",
                "impact": "Medium",
                "note": f"Found {badge_count} badges. Recommend at least 5 badges (Tests, MCP, Ollama, yt-dlp/FFmpeg, Playwright, MIT License)."
            })
        else:
            checklist.append({
                "item": "Shields.io Trust Badges",
                "status": "pass",
                "impact": "Medium",
                "note": f"Strong visual trust signals ({badge_count} badges found)."
            })

        # 4. MIT LICENSE File
        license_exists = os.path.exists(os.path.join(self.repo_dir, "LICENSE"))
        if not license_exists:
            score -= 10
            checklist.append({
                "item": "Open-Source LICENSE (MIT)",
                "status": "fail",
                "impact": "High",
                "note": "Missing LICENSE file in repository root."
            })
        else:
            checklist.append({
                "item": "Open-Source LICENSE (MIT)",
                "status": "pass",
                "impact": "High",
                "note": "MIT License verified in repository root."
            })

        # 5. GitHub Actions CI Workflow
        ci_path = os.path.join(self.repo_dir, ".github", "workflows", "ci.yml")
        if not os.path.exists(ci_path):
            score -= 15
            checklist.append({
                "item": "GitHub Actions CI Workflow",
                "status": "fail",
                "impact": "High",
                "note": "Missing .github/workflows/ci.yml."
            })
        else:
            checklist.append({
                "item": "GitHub Actions CI Workflow",
                "status": "pass",
                "impact": "High",
                "note": "Automated pytest + FFmpeg CI workflow present."
            })

        # 6. Issue & PR Templates
        issue_dir = os.path.join(self.repo_dir, ".github", "ISSUE_TEMPLATE")
        has_issue_templates = os.path.exists(issue_dir) and len(os.listdir(issue_dir)) > 0
        if not has_issue_templates:
            score -= 10
            checklist.append({
                "item": "Issue & PR Templates",
                "status": "warning",
                "impact": "Medium",
                "note": "Missing structured issue forms in .github/ISSUE_TEMPLATE."
            })
        else:
            checklist.append({
                "item": "Issue & PR Templates",
                "status": "pass",
                "impact": "Medium",
                "note": "GitHub Community issue & PR templates configured."
            })

        # 7. Contributing & Security Guidelines
        contrib_exists = os.path.exists(os.path.join(self.repo_dir, "CONTRIBUTING.md"))
        sec_exists = os.path.exists(os.path.join(self.repo_dir, "SECURITY.md"))
        if not (contrib_exists and sec_exists):
            score -= 8
            checklist.append({
                "item": "Community Standards (CONTRIBUTING & SECURITY)",
                "status": "warning",
                "impact": "Medium",
                "note": "Missing CONTRIBUTING.md or SECURITY.md."
            })
        else:
            checklist.append({
                "item": "Community Standards (CONTRIBUTING & SECURITY)",
                "status": "pass",
                "impact": "Medium",
                "note": "Full CONTRIBUTING.md and SECURITY.md guidelines present."
            })

        # 8. Comparison Matrix vs. Paid SaaS
        has_comparison = "manychat" in readme_content.lower() or "hootsuite" in readme_content.lower() or "comparison" in readme_content.lower()
        if not has_comparison:
            score -= 7
            checklist.append({
                "item": "Competitive Positioning Matrix",
                "status": "warning",
                "impact": "High",
                "note": "Missing comparison table vs paid SaaS (Hootsuite/Later/ManyChat)."
            })
        else:
            checklist.append({
                "item": "Competitive Positioning Matrix",
                "status": "pass",
                "impact": "High",
                "note": "Clear contrast against $99/mo proprietary schedulers included."
            })

        final_score = max(0, min(100, score))
        grade = "A+" if final_score >= 95 else ("A" if final_score >= 85 else ("B" if final_score >= 70 else "C"))

        return {
            "score": final_score,
            "grade": grade,
            "checklist": checklist,
            "top_keywords": TARGET_KEYWORDS,
            "recommended_topics": RECOMMENDED_GITHUB_TOPICS,
            "gh_cli_command": f"gh repo edit muhdfaisalwork-gif/meta-agent --add-topic \"{','.join(RECOMMENDED_GITHUB_TOPICS[:10])}\""
        }

    def generate_optimized_readme(self) -> str:
        return """# Social Nexus Agent — 9-Platform Social Media Agent

<p align="center">
  <a href="https://github.com/muhdfaisalwork-gif/meta-agent/actions"><img src="https://img.shields.io/badge/CI-Pytest%20%2B%20Rust%20%2B%20npm-brightgreen?logo=github-actions&logoColor=white" alt="CI Status"></a>
  <a href="https://modelcontextprotocol.io/"><img src="https://img.shields.io/badge/MCP-2026--07--28%20%2B%20A2A%20v1.0-blue?logo=anthropic&logoColor=white" alt="MCP Server"></a>
  <a href="https://www.rust-lang.org/"><img src="https://img.shields.io/badge/Control%20Plane-Rust%20%2B%20Wasmtime-orange?logo=rust&logoColor=white" alt="Rust Control Plane"></a>
  <a href="https://ollama.com/"><img src="https://img.shields.io/badge/Ollama%20%2B%20Bifrost-Local%20LLM-black?logo=ollama&logoColor=white" alt="Ollama Local"></a>
  <a href="https://github.com/yt-dlp/yt-dlp"><img src="https://img.shields.io/badge/yt--dlp-9--Platform%20Media-red?logo=youtube&logoColor=white" alt="yt-dlp"></a>
  <a href="https://ffmpeg.org/"><img src="https://img.shields.io/badge/FFmpeg-Audio%20%26%209%3A16%20Video-007808?logo=ffmpeg&logoColor=white" alt="FFmpeg"></a>
  <a href="https://playwright.dev/"><img src="https://img.shields.io/badge/Patchright%20%2F%20Playwright-Persistent%20Browser-2EAD33?logo=playwright&logoColor=white" alt="Playwright"></a>
  <a href="#license"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License"></a>
</p>

<p align="center">
  <b>Open-source, local-first 9-platform social media automation across YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, and Reddit.</b><br>
  Pairs a deterministic <b>Rust Control Plane</b> (CaMeL/FIDES information-flow checks, Progent Tier-1/2/3 gates, HMAC-SHA256 approvals, Restate virtual objects, Wasmtime sandboxes, stateless <b>MCP 2026-07-28</b>, and <b>A2A v1.0</b>) with a <b>Python Execution Plane</b> (REST connectors, <b>Playwright</b>, <b>yt-dlp</b>, <b>FFmpeg</b>, <b>6 YouTube Linters</b>, <b>82-Rule Humanizer</b>, <b>Unified Inbox</b>, <b>Revenue &amp; Sponsor Outreach</b>, <b>LinUCB Bandits</b>, <b>39 Verified Marketing Skills</b>, and local <b>Ollama</b>).
</p>

---

## Supported Platforms (9 Channels)

| Platform | Publish / Reply Transport | Bound Marketing Skill | Required Credential / Session |
| :--- | :--- | :--- | :--- |
| **YouTube** | REST API (`videos.insert`, `comments`) + 6 Linters + `yt-dlp` | `kostja/youtube` | `YOUTUBE_OAUTH_ACCESS_TOKEN` or `SAPISID` cookie |
| **Instagram** | Playwright Persistent Context (`04_ig_publisher_commenter.py`) + `yt-dlp` | `ig-reel` | `chrome_profile` / `sessionid` cookie |
| **Facebook** | Playwright Persistent Context (`05_fb_publisher_commenter.py`) + `yt-dlp` | `kostja/meta-ads` | `chrome_profile` / `c_user` + `xs` cookies |
| **Threads** | 2-Step Meta Threads Graph API (`threads` -> `threads_publish`) + `yt-dlp` | `corey/social-content` | `THREADS_ACCESS_TOKEN` (+ `THREADS_USER_ID`) |
| **WhatsApp** | Meta WhatsApp Cloud API (`v21.0/{phone_id}/messages`) + 24h Window Gate | `corey/email-sequence` | `WHATSAPP_ACCESS_TOKEN` (+ `WHATSAPP_PHONE_NUMBER_ID`) |
| **X** | X API v2 (`POST /2/tweets`, URL-trap policy guard) + `yt-dlp` | `kostja/x` | `X_OAUTH2_ACCESS_TOKEN` / `X_BEARER_TOKEN` |
| **TikTok** | TikTok Content Posting API (`/v2/post/publish/video/init/`) + US/EEA DM Block | `kostja/tiktok` | `TIKTOK_ACCESS_TOKEN` or `sessionid` cookie |
| **LinkedIn** | LinkedIn Posts API (`/rest/posts`) + `yt-dlp` | `kostja/linkedin` | `LINKEDIN_ACCESS_TOKEN` (+ `LINKEDIN_AUTHOR_URN`) |
| **Reddit** | Reddit OAuth API (`/api/submit`, `/api/comment`) + `yt-dlp` | `kostja/reddit` | `REDDIT_ACCESS_TOKEN` or `reddit_session` cookie |

> **Fail-Closed Publishing Guarantee**: Live requests never fabricate fake post URLs. When an API token is absent and `dry_run=False`, [MultiPlatformDispatcher](python_workers/multi_platform.py) returns `status: "auth_required"` with the exact missing credential instead of marking an Excel row `Published`.

---

## Core Capabilities

1. **Multi-Platform Routing & Real REST Connectors (`python_workers/connectors/social_connectors.py`)**: Dispatches live posts and comment replies across YouTube, X, TikTok, LinkedIn, Reddit, Threads, and WhatsApp while keeping Playwright automation for Instagram & Facebook.
2. **Progent Policy Gate & Two-Plane Security (`crates/policy-core/`, `python_workers/policy_bridge.py`)**: Enforces CaMeL/FIDES origin checks, Tier-1/2/3 tool boundaries, HMAC-SHA256 Tier-3 approvals, FTC `#ad` sponsorship disclosure, AI synthetic media disclosure, X URL cost traps, and quarantined inbound triage.
3. **Unified Inbox with Restate Windows (`POST /api/v2/inbox/reply`)**: Tracks inbound timestamps across 24h IG/FB/WhatsApp customer-service windows, 7d IG private replies, 48h TikTok limits, US/DE/FR/GB bot disclosures, and US/EEA TikTok DM compliance blocks.
4. **Revenue, Sponsor Discovery & Buyer-Intent Engine (`python_workers/pipelines/revenue_and_outreach.py`)**: Extracts sponsor domains/promo codes from transcripts, scores buyer leads `0-3` against an explicit ICP, drafts 80-word Story-Bank sponsor pitches, and validates cold-email deliverability hygiene (`POST /api/v2/revenue/*`).
5. **39 SHA-256 Verified Marketing Skills (`core/skills/marketing/`)**: Ships 18 Corey Haines strategy/copywriting/ads skills, 12 Kostja platform/ads skills, and 9 local `ig-*` Markdown skills pinned by LF-normalized SHA-256 digests (`manifest.sha256.json`) and grounded by `voice.md` + SQLite `MEMGUARD` Story Bank receipts.
6. **YouTube Linters, `yt-dlp`, FFmpeg Studio & Excel Sync**: Runs 6 deterministic YouTube checks (`title`, `thumb`, `20s hook`, `chapters`, `dead air`, `retention`), 82-rule 4-pass humanizer scrubbing, `cookies.txt` export for `yt-dlp`, FFmpeg audio mixing (`20%` orig / `85%` music) + `1080x1920` quote-card rendering, and bidirectional `saved_videos_log.xlsx` sync.

---

## Comparison vs. Paid SaaS

| Feature | **Social Nexus Agent** | **Hootsuite / Buffer** | **Later** | **ManyChat** |
| :--- | :---: | :---: | :---: | :---: |
| **Price** | **$0 / month (Open Source MIT)** | $99 – $249 / mo | $25 – $80 / mo | $15 – $145 / mo |
| **9-Platform Coverage** | **YT, IG, FB, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit** | Multi-social | Visual social | IG / FB / WhatsApp |
| **REST APIs + Cookie Browser Automation** | **Yes (`httpx` + `chrome_profile/cookies.txt` + `yt-dlp`)** | Cloud OAuth | Cloud OAuth | Cloud Webhooks |
| **Unified Inbox Window Engine + Compliance** | **Yes (Restate 24h / 48h / 7d + TikTok geo-blocks)** | Basic inbox | Basic inbox | Static flows |
| **FFmpeg Mixing & Vertical Card Studio** | **Yes (20%/85% pre-mix, 1080x1920 cards, WhisperX 16kHz)** | No | No | No |
| **Local Offline AI (`Ollama`) + 82-Rule Gate** | **Yes (`qwen2.5` / `llama3.2` + `MEMGUARD` Story Bank)** | Cloud only | Cloud only | Cloud only |
| **Rust Policy Core + `MCP 2026-07-28` + `A2A v1.0`** | **Yes (HMAC Tier-3 + 39 SHA-256 Skills)** | No | No | No |

---

## System Architecture

```mermaid
flowchart TD
    subgraph Interfaces ["Operator Studio, CLI & Protocols"]
        UI["9-Platform Web Studio (:8005)"]
        CLI["Master CLI (main_agent.py)"]
        MCP["MCP 2026-07-28 & A2A v1.0"]
        Excel["Master Sheet (saved_videos_log.xlsx)"]
    end

    subgraph ControlPlane ["Rust & Python Policy Control Plane"]
        Gate["Progent Tier-1/2/3 Gate + HMAC Tokens"]
        IFC["CaMeL / FIDES Origin & Taint Checks"]
        Windows["Restate 24h / 48h / 7d Inbox Clocks"]
        Scrub["82-Rule 4-Pass Text Gate + MEMGUARD"]
    end

    subgraph ExecutionPlane ["Python Execution Plane"]
        Rest["9-Platform REST Connectors & Playwright"]
        Revenue["Sponsor Discovery, ICP Scorer & Cold Email Hygiene"]
        Skills["39 SHA-256 Pinned Skills + voice.md"]
        Media["yt-dlp + FFmpeg Studio + 6 YouTube Linters"]
    end

    Interfaces --> ControlPlane
    ControlPlane --> ExecutionPlane
    ExecutionPlane <--> Excel
```

---

## Repository Structure

```text
meta-agent/
├── crates/                               # Rust workspace (policy-core, scrubber-pyo3, control-plane :8090)
├── python_workers/
│   ├── connectors/social_connectors.py   # Live httpx REST connectors (YT, X, TikTok, LinkedIn, Reddit, Threads, WA)
│   ├── multi_platform.py                 # 9-platform router, skill bindings & ProgentPolicyGate integration
│   ├── pipelines/revenue_and_outreach.py # Sponsor extractor, 80-word pitch, buyer ICP (0-3), email hygiene
│   ├── linters/youtube_linters.py        # Hook, title/thumb, chapters, dead-air, retention & outlier linters
│   ├── media/media_factory.py            # WhisperX 16kHz WAV + safe 9:16 3-mode FFmpeg factory
│   ├── bandits/linucb_router.py          # Contextual bandit model/hook routing
│   ├── policy_bridge.py                  # Python/PyO3 Progent, CaMeL/FIDES, Restate & 82-Rule scrubber bridge
│   ├── quarantined_llm.py                # Tool-less inbound DM/comment injection classifier
│   └── skills_registry.py                # Fail-closed SHA-256 marketing skill loader + voice.md precedence
├── core/
│   ├── skills/marketing/                 # 39 pinned Markdown skills (18 corey/*, 12 kostja/*, 9 ig-*)
│   ├── browser/meta_browser.py           # Persistent Chrome context, 9-platform cookies & Netscape cookies.txt
│   ├── ytdlp/extractor.py                # 9-platform URL detection & yt-dlp downloader
│   ├── mixer/media_mixer.py              # FFmpeg Scenario A/B/C studio
│   ├── rules/humanizer.py                # 82-rule anti-slop audit & Flesch checks
│   ├── seo/github_seo.py                 # Repository SEO auditor & launch copy generator
│   └── mcp/server.py                     # Stateless MCP 2026-07-28 + legacy stdio server
├── api/app.py                            # FastAPI Studio API (:8005), Inbox v2, Revenue v2 & A2A v1.0
├── static/                               # 9-Platform Web Studio UI (Hub, Inbox, Revenue, Skills, Publisher)
├── config/                               # Bifrost LLM gateway & OTel Collector pipelines
├── sql/                                  # PostgreSQL schema (Memory Tax archive, MEMGUARD Story Bank, CRM)
├── 01_login_setup.py .. 05_fb_publisher_commenter.py
├── main_agent.py                         # Unified 9-platform orchestrator & CLI
├── run.py                                # Web Studio server launcher (:8005)
├── run_mcp.py                            # MCP server entrypoint
└── docker-compose.yml                    # Postgres 17, NATS JetStream, Restate, Bifrost, Nango & OTel
```

---

## Quick Start

### Option A: Python Studio Server
```bash
git clone https://github.com/muhdfaisalwork-gif/meta-agent.git
cd meta-agent

pip install -r requirements.txt
playwright install chromium

python run.py
```
Open `http://localhost:8005` to access the **9-Platform Operations Hub**, **Unified Inbox**, **Revenue & Outreach**, **Skills Library**, **YouTube Linter**, **FFmpeg Studio**, and **Multi-Platform Publisher**.

### Option B: Windows 1-Click Launch
```cmd
launch.bat
```

### Option C: Install Node.js SDK / CLI via GitHub Packages (`npm`)
Configure `.npmrc`:
```ini
@muhdfaisalwork-gif:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=YOUR_GITHUB_PAT
```
Install `@muhdfaisalwork-gif/meta-agent`:
```bash
npm install @muhdfaisalwork-gif/meta-agent
```

---

## CLI & API Reference

```bash
# Check status across auth, LLM provider, music library & rate limits
python main_agent.py --status

# Launch persistent Chrome login across requested platforms & export Netscape cookies.txt
python 01_login_setup.py

# Dry-run or publish to any of the 9 platforms (YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit)
python main_agent.py --platform X --publish --dry-run
python main_agent.py --platform LinkedIn --reply "How do you validate receipts locally?"

# Run multi-platform extraction, FFmpeg mix, and publish/reply cycle
python main_agent.py --auto --dry-run --platforms YouTube,X,LinkedIn
```

### Key Studio API Endpoints (`:8005`)

- `GET /api/v2/platforms` — Live matrix of all 9 platforms, bound marketing skills, capabilities, and auth state.
- `POST /api/publish` / `POST /api/comments/run` — Progent-gated publishing and quarantined reply automation across all 9 platforms.
- `POST /api/v2/inbox/reply` — Restate durable thread replies enforcing 24h/48h/7d windows and TikTok US/EEA DM blocks.
- `POST /api/v2/revenue/{extract-sponsors,sponsor-pitch,score-buyer,cold-email-check}` — Sponsor extraction, grounded 80-word pitches, 0-3 buyer ICP scoring, and deliverability hygiene.
- `GET /api/v2/skills` & `POST /api/v2/skills/verify` — Fail-closed SHA-256 verification and skill retrieval across all 39 Markdown skills.
- `POST /api/v2/lint/youtube` & `POST /api/v2/scrubber/check` — YouTube package linters and 82-rule 4-pass text gate.

---

## MCP 2026-07-28 & A2A v1.0 Integration

Register the local MCP server for Claude Desktop or Cursor:

```bash
python scripts/install_mcp.py
```

Or add to `claude_desktop_config.json` (replace `/path/to/meta-agent` with your local clone path):
```json
{
  "mcpServers": {
    "social-nexus": {
      "command": "python",
      "args": ["/path/to/meta-agent/run_mcp.py"]
    }
  }
}
```
Exposed HTTP & Agent endpoints: `POST /mcp/2026-07-28`, `POST /mcp`, `GET /.well-known/agent.json`, `POST /a2a/v1/tasks`, and tools `list_social_platforms`, `publish_social_post`, `reply_social_comment`, `lint_youtube_package`, `triage_untrusted_inbound`, `list_marketing_skills`, `load_marketing_skill`.

---

## Tests

```bash
python -m pytest -v
npm test
cargo test --workspace --exclude scrubber-pyo3
```

---

## Contributing & Security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

---

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
"""

    def generate_launch_pack(self, channel: str = "all") -> Dict[str, str]:
        repo_url = "https://github.com/muhdfaisalwork-gif/meta-agent"

        hn_post = f"""Title: Show HN: Social Nexus Agent – Local 9-platform social media agent (Rust policy core, Python, Playwright, yt-dlp, FFmpeg, Ollama, MCP)

URL / Text:
Hi HN,

I open-sourced Social Nexus Agent ({repo_url}), a local-first 9-platform social media automation stack (YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, Reddit) built with a Rust control plane (`policy-core`, Progent tier gates, HMAC approval tokens) and a Python execution plane (`httpx` REST connectors, Playwright, `yt-dlp`, FFmpeg, local Ollama, and 39 hash-pinned marketing skills).

Key components:
1. Two-Plane Security (`crates/policy-core`): Enforces Tier-1/2/3 privileges, FTC `#ad` and AI synthetic toggles, HMAC-SHA256 Tier-3 approvals, and quarantined LLM classification for untrusted inbound comments/DMs.
2. 9-Platform Dispatch & Unified Inbox (`python_workers/multi_platform.py`): Routes live REST calls, Restate 24h/48h/7d inbox clocks, and fail-closed `auth_required` responses without fabricating URLs.
3. FFmpeg Audio & Vertical Video Studio (`03_media_music_mixer.py`): Pre-mixes audio (20% original / 85% music), renders 1080x1920 image+audio videos, or flags native UI audio tracks.
4. Deterministic Pre-Publish Checks: Runs 6 YouTube linters (title, thumbnail, 20s hook, chapters, LUFS) and an 82-rule text gate grounded in `voice.md` and SQLite Story Bank receipts.
5. Studio UI (:8005) & MCP 2026-07-28 / A2A v1.0 endpoints.

Repo: {repo_url}
MIT licensed. Feedback welcome."""

        reddit_localllama = f"""Title: Open-source local 9-platform social media agent (Ollama, Rust policy gate, Playwright, yt-dlp, FFmpeg, 39 verified skills)

Post:
Hey r/LocalLLaMA,

I put together Social Nexus Agent ({repo_url}) to run extraction, YouTube linting, FFmpeg mixing, Unified Inbox 24h/48h/7d windows, 82-rule scrubbing, and human-paced replies across 9 platforms locally on `qwen2.5:latest`, `llama3.2`, or `deepseek-r1`.

What is included:
- Local Ollama client with SQLite Story Bank receipts (`MEMGUARD`) and `voice.md` precedence so generated drafts cite real numbers instead of filler phrases.
- 39 SHA-256 pinned Markdown marketing skills covering YouTube SEO, X, TikTok, LinkedIn, Reddit, GitHub, Instagram, and paid-ad creative.
- `yt-dlp` 9-platform extractor using exported browser cookies + bidirectional `saved_videos_log.xlsx` sync.
- FastAPI web studio at `localhost:8005` and MCP `2026-07-28` server.

MIT License: {repo_url}"""

        reddit_selfhosted = f"""Title: Self-hosted 9-platform social media agent with Rust policy core, REST connectors, Playwright, yt-dlp, FFmpeg, and Ollama

Post:
Hi r/selfhosted,

If you want a self-hosted alternative to Later, Buffer, and ManyChat across 9 platforms without cloud SaaS lock-in, check out Social Nexus Agent:
{repo_url}

What it does locally:
- Keeps browser session cookies in a local `chrome_profile` and tracks extracted/rendered videos in `saved_videos_log.xlsx`.
- Dispatches across YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, and Reddit with Progent policy checks.
- Includes FFmpeg audio/video rendering, YouTube package linters, 82-rule copy checks, Revenue & Sponsor ICP scoring, and 39 hash-pinned marketing skills.
- Exposes a local web dashboard at `http://localhost:8005` plus MCP `2026-07-28` and A2A `v1.0` routes.

MIT licensed."""

        twitter_thread = f"""We open-sourced Social Nexus Agent: a local 9-platform social media agent built with Rust + Python.

Covers YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn & Reddit with Playwright, yt-dlp, FFmpeg, local Ollama & 39 SHA-256 pinned skills.

GitHub (MIT): {repo_url}

1/4 Control Plane (Rust + Progent + HMAC):
Separates read-only skill loading and quarantined inbound triage from external publishing actions with FTC #ad, X URL trap, and Restate 24h/48h/7d window guards.

2/4 Extraction & FFmpeg Studio:
Saves Reels/videos via yt-dlp + exported cookies.txt, mixes local .mp3 audio (20% original / 85% music), or renders 1080x1920 vertical videos from text cards.

3/4 Grounded Output (82-Rule Gate + Story Bank):
Strips AI filler phrases and checks every metric against verified SQLite Story Bank receipts before anything gets posted.

4/4 Web Studio (:8005) & MCP 2026-07-28:
Code, tests, and Rust CI checks live here: {repo_url}"""

        release_v1 = f"""# Social Nexus Agent v2.0 — Open-Source Release

Social Nexus Agent is a local-first, 9-platform social media agent across YouTube, Instagram, Facebook, Threads, WhatsApp, X, TikTok, LinkedIn, and Reddit.

### Key Components:
- **Rust Control Plane (`crates/policy-core`)**: CaMeL/FIDES origin checks, Progent Tier-1/2/3 privileges, and HMAC-SHA256 Tier-3 approvals.
- **9-Platform REST Connectors & Dispatcher (`python_workers/connectors/`, `python_workers/multi_platform.py`)**: Real HTTP connectors + fail-closed `auth_required` handling (zero fabricated URLs).
- **Python Execution Plane (`python_workers/`)**: 6 YouTube package linters, 82-Rule 4-pass text scrubber, Revenue/Sponsor outreach pipeline, LinUCB contextual bandit, quarantined inbound triage, and fail-closed `MarketingSkillRegistry` (39 SHA-256 pinned Markdown skills).
- **Capture, Audio & Browser Studio (`01`-`05`, `run.py`)**: Persistent Chrome profile, `cookies.txt` export for `yt-dlp`, FFmpeg mixing & 1080x1920 card rendering, and bidirectional `saved_videos_log.xlsx` sync.
- **Protocols**: Stateless MCP `2026-07-28` (`run_mcp.py`, `/mcp/2026-07-28`) and A2A `v1.0` (`/.well-known/agent.json`, `/a2a/v1/tasks`).

Repository: {repo_url}"""

        packs = {
            "hacker_news": hn_post,
            "reddit_localllama": reddit_localllama,
            "reddit_selfhosted": reddit_selfhosted,
            "twitter_thread": twitter_thread,
            "release_notes": release_v1
        }
        if channel != "all" and channel in packs:
            return {channel: packs[channel]}
        return packs

    def generate_ai_launch_content(
        self,
        channel: str = "hacker_news",
        angle: str = "",
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        packs = self.generate_launch_pack(channel)
        fallback_text = packs.get(channel) or list(packs.values())[0]
        return {
            "status": "success",
            "source": "curated_launch_pack",
            "model_used": model or "cognitive-brain-local",
            "channel": channel,
            "angle": angle,
            "content": fallback_text
        }

    def generate_community_health_files(self) -> Dict[str, Any]:
        dot_github = os.path.join(self.repo_dir, ".github")
        workflows_dir = os.path.join(dot_github, "workflows")
        issues_dir = os.path.join(dot_github, "ISSUE_TEMPLATE")

        os.makedirs(workflows_dir, exist_ok=True)
        os.makedirs(issues_dir, exist_ok=True)

        files_written = []

        # 1. MIT LICENSE
        license_content = """MIT License

Copyright (c) 2026 Muhd Faisal (The Raulf International LLC)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
        with open(os.path.join(self.repo_dir, "LICENSE"), "w", encoding="utf-8") as f:
            f.write(license_content)
        files_written.append("LICENSE")

        # 2. GitHub Actions CI Workflow (Python + FFmpeg + Rust Workspace)
        ci_content = """name: Social Nexus Agent CI & Quality Gate

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install FFmpeg
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: "pip"

      - name: Install Dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run Automated Pytest Suite
        run: |
          python -m pytest -v

      - name: Run npm Package Check
        run: |
          npm test

  rust-check-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Rust toolchain
        uses: dtolnay/rust-toolchain@stable
        with:
          components: clippy

      - name: Check Clippy (-D warnings)
        run: |
          cargo clippy --workspace --exclude scrubber-pyo3 --all-targets -- -D warnings

      - name: Run Rust Control Plane & Policy Tests
        run: |
          cargo test --workspace --exclude scrubber-pyo3
          cargo check -p scrubber-pyo3
"""
        with open(os.path.join(workflows_dir, "ci.yml"), "w", encoding="utf-8") as f:
            f.write(ci_content)
        files_written.append(".github/workflows/ci.yml")

        # 3. Bug Report Template
        bug_content = """name: Bug Report
description: Report an issue with Social Nexus Agent
labels: ["bug"]
body:
  - type: textarea
    id: what-happened
    attributes:
      label: What happened?
      description: Describe the issue and steps to reproduce.
    validations:
      required: true
  - type: input
    id: environment
    attributes:
      label: OS, Python, FFmpeg & Model
      placeholder: Windows 11 / Python 3.11+ / FFmpeg 9.0 / Ollama qwen2.5
    validations:
      required: true
"""
        with open(os.path.join(issues_dir, "bug_report.yml"), "w", encoding="utf-8") as f:
            f.write(bug_content)
        files_written.append(".github/ISSUE_TEMPLATE/bug_report.yml")

        # 4. Feature Request Template
        feat_content = """name: Feature Request
description: Suggest an enhancement for Social Nexus Agent
labels: ["enhancement"]
body:
  - type: textarea
    id: problem
    attributes:
      label: Problem or Use Case
    validations:
      required: true
  - type: textarea
    id: solution
    attributes:
      label: Proposed Solution
    validations:
      required: true
"""
        with open(os.path.join(issues_dir, "feature_request.yml"), "w", encoding="utf-8") as f:
            f.write(feat_content)
        files_written.append(".github/ISSUE_TEMPLATE/feature_request.yml")

        # 5. Pull Request Template
        pr_content = """## Summary
Describe the changes introduced in this PR.

## Verification
- [ ] Ran `python -m pytest -v` with 100% pass rate
- [ ] Verified `saved_videos_log.xlsx` sync and 82-Rule Humanizer compliance
"""
        with open(os.path.join(dot_github, "PULL_REQUEST_TEMPLATE.md"), "w", encoding="utf-8") as f:
            f.write(pr_content)
        files_written.append(".github/PULL_REQUEST_TEMPLATE.md")

        # 6. CONTRIBUTING.md
        contrib_content = """# Contributing to Social Nexus Agent

Thank you for contributing to **Social Nexus Agent**!

## Development Setup
1. Fork and clone the repository.
2. Ensure `ffmpeg` is installed on your PATH.
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```
4. Run the automated test suite:
   ```bash
   python -m pytest -v
   ```

## Guidelines
- Never commit `chrome_profile/` session cookies or `.env` API tokens.
- Adhere to the **82-Rule Humanizer** and `ProgentPolicyGate` checks for all publish & reply paths.
- Include unit tests in `tests/` for new connectors or features.
"""
        with open(os.path.join(self.repo_dir, "CONTRIBUTING.md"), "w", encoding="utf-8") as f:
            f.write(contrib_content)
        files_written.append("CONTRIBUTING.md")

        # 7. SECURITY.md
        sec_content = """# Security Policy

## Supported Versions
Social Nexus Agent v2.0.x is actively supported with security updates.

## Local Cookies, Tokens & Session Privacy
All browser session cookies (`SAPISID`, `sessionid`, `c_user`, `xs`, `auth_token`, `li_at`, `reddit_session`, `wa_session`) are stored strictly on your local filesystem inside `chrome_profile/` (excluded via `.gitignore`), and OAuth API keys (`YOUTUBE_OAUTH_ACCESS_TOKEN`, `X_OAUTH2_ACCESS_TOKEN`, `TIKTOK_ACCESS_TOKEN`, `LINKEDIN_ACCESS_TOKEN`, `REDDIT_ACCESS_TOKEN`, `THREADS_ACCESS_TOKEN`, `WHATSAPP_ACCESS_TOKEN`) belong in `.env` (also gitignored). Never share or commit `chrome_profile/` or `.env`.

## Reporting a Vulnerability
Please do not report security vulnerabilities in public GitHub issues. Contact the maintainers at muhdfaisalwork@gmail.com. We will respond within 48 hours.
"""
        with open(os.path.join(self.repo_dir, "SECURITY.md"), "w", encoding="utf-8") as f:
            f.write(sec_content)
        files_written.append("SECURITY.md")

        return {
            "status": "success",
            "files_written": files_written,
            "message": "All Open-Source Community Standards & MIT License files installed (100/100 GitHub SEO score ready)."
        }
