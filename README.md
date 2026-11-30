# Meta Nexus Agent — Multi-Platform Social Media Agent

<p align="center">
  <a href="https://github.com/muhdfaisalwork-gif/meta-agent/actions"><img src="https://img.shields.io/badge/Tests-Passing-brightgreen?logo=github-actions&logoColor=white" alt="Tests"></a>
  <a href="https://modelcontextprotocol.io/"><img src="https://img.shields.io/badge/MCP-2026--07--28%20%2B%20A2A%20v1.0-blue?logo=anthropic&logoColor=white" alt="MCP Server"></a>
  <a href="https://www.rust-lang.org/"><img src="https://img.shields.io/badge/Control%20Plane-Rust%20%2B%20Wasmtime-orange?logo=rust&logoColor=white" alt="Rust Control Plane"></a>
  <a href="https://ollama.com/"><img src="https://img.shields.io/badge/Ollama%20%2B%20Bifrost-100%25%20Local%20Ready-black?logo=ollama&logoColor=white" alt="Ollama Local"></a>
  <a href="https://github.com/yt-dlp/yt-dlp"><img src="https://img.shields.io/badge/yt--dlp-Saved%20Media%20Extractor-red?logo=youtube&logoColor=white" alt="yt-dlp"></a>
  <a href="https://ffmpeg.org/"><img src="https://img.shields.io/badge/FFmpeg-Audio%20%26%20Video%20Studio-007808?logo=ffmpeg&logoColor=white" alt="FFmpeg"></a>
  <a href="https://playwright.dev/"><img src="https://img.shields.io/badge/Patchright%20%2F%20Playwright-Persistent%20Browser-2EAD33?logo=playwright&logoColor=white" alt="Playwright"></a>
  <a href="#license"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License"></a>
</p>

<p align="center">
  <b>Open-source, local-first multi-platform social media automation across YouTube, Instagram, Facebook, X, TikTok, LinkedIn, Reddit, and GitHub.</b><br>
  Separates a deterministic <b>Rust Control Plane</b> (CaMeL/FIDES information-flow checks, Progent tier gates, HMAC-SHA256 approvals, Restate virtual objects, Wasmtime, stateless <b>MCP 2026-07-28</b>, and <b>A2A v1.0</b>) from a <b>Python Execution Plane</b> (<b>Playwright</b>, <b>yt-dlp</b>, <b>FFmpeg</b>, <b>6 YouTube Linters</b>, <b>82-Rule Humanizer</b>, <b>LinUCB Bandits</b>, <b>39 Verified Marketing Skills</b>, <b>Bifrost</b>, and local <b>Ollama</b>).
</p>

---

## Why Meta Nexus Agent?

Cloud social media tools lock teams into monthly per-seat subscriptions, brittle official APIs, and generic AI phrasing that readers ignore. Meta Nexus Agent runs locally under an open-source MIT license with zero required cloud fees:

1. **Multi-Platform Publishing & Verified Skills (`core/skills/marketing/`)**: Ships 39 SHA-256 pinned Markdown skills (18 strategy/copywriting/ad skills, 12 platform/paid-ads skills for YouTube, TikTok, X, LinkedIn, Reddit, and GitHub, plus 9 Instagram skills) verified fail-closed by `python_workers/skills_registry.py` and grounded by `voice.md` plus `MEMGUARD` Story Bank receipts.
2. **Rust Control Plane & Security Gates (`crates/policy-core/`)**: Enforces CaMeL/FIDES origin tagging, Progent 3-tier tool privileges, HMAC-SHA256 Tier-3 approval tokens, and quarantined inbound DM/comment triage so untrusted replies cannot trigger privileged writes.
3. **YouTube & Cross-Platform Linters (`python_workers/linters/`)**: Validates titles, thumbnails, first-20-second hooks, chapters, LUFS audio loudness, and 82-rule 4-pass humanizer scrubbing before anything publishes.
4. **Persistent Browser & `yt-dlp` Extraction (`01_login_setup.py`, `02_saved_extractor.py`)**: Reuses a local Chrome profile or `< 1s` cookie injection, exports decrypted Netscape `cookies.txt` for `yt-dlp`, downloads saved Reels/videos, and syncs state bidirectionally with `saved_videos_log.xlsx` and SQLite.
5. **FFmpeg Audio & Vertical Video Studio (`03_media_music_mixer.py`)**: Duck/mix background `.mp3` tracks (`20%` original / `85%` music), render `1080x1920` quote cards into `15s` vertical videos, or flag `NATIVE_UI:<song>` rows for native audio selection.
6. **Human-Paced Publishers & Auto-Repliers (`04_ig`, `05_fb`, Restate workers)**: Types at `50-90ms` per character with `3.5s-9.2s` jitter, watches Reels for `5-8s`, and avoids duplicate replies with Restate idempotency keys.

---

## Comparison: Meta Nexus Agent vs. Paid SaaS

| Feature | **Meta Nexus Agent** | **Hootsuite / Buffer** | **Later** | **ManyChat** |
| :--- | :---: | :---: | :---: | :---: |
| **Price** | **$0 / month (Open Source MIT)** | $99 – $249 / mo | $25 – $80 / mo | $15 – $145 / mo |
| **Platforms Covered** | **YouTube, IG, FB, X, TikTok, LinkedIn, Reddit, GitHub** | Multi-social | Visual social | IG / FB / WhatsApp |
| **Zero-API Cookie + Persistent Browser** | **Yes (`chrome_profile/cookies.txt` + `yt-dlp`)** | Cloud OAuth | Cloud OAuth | Cloud Webhooks |
| **FFmpeg Mixing & Vertical Card Renderer** | **Yes (Scenarios A, B & C)** | No | No | No |
| **Local Offline AI (`Ollama`)** | **Yes (`qwen2.5` / `llama3.2` / `deepseek-r1`)** | Cloud only | Cloud only | Cloud only |
| **82-Rule Anti-Slop Humanizer + Receipts** | **Yes (4-Pass Scrubber + `MEMGUARD`)** | Generic AI | Generic AI | Static flows |
| **Two-Plane Rust Security + `MCP 2026-07-28`** | **Yes (HMAC Tier-3 + `A2A v1.0`)** | No | No | No |

---

## System Architecture

```mermaid
flowchart TD
    subgraph Interfaces ["Control & Operator Interfaces"]
        UI["Multi-Platform Studio (:8005)"]
        CLI["Master CLI (main_agent.py)"]
        MCP["MCP 2026-07-28 & A2A v1.0"]
        Excel["Master Sheet (saved_videos_log.xlsx)"]
    end

    subgraph ControlPlane ["Rust Control Plane (crates/policy-core)"]
        Gate["Progent Tier-1/2/3 Gate + HMAC Tokens"]
        IFC["CaMeL / FIDES Origin & Taint Checks"]
        ScrubRust["Fast 82-Rule Text Scrubber"]
    end

    subgraph ExecutionPlane ["Python Execution Plane"]
        Skills["39 Hash-Pinned Skills + voice.md"]
        Linters["6 YouTube Linters + Quarantined Triage"]
        Media["Playwright + yt-dlp + FFmpeg Studio"]
        LLM["Ollama / Bifrost + LinUCB Bandit"]
    end

    Interfaces --> ControlPlane
    ControlPlane --> ExecutionPlane
    ExecutionPlane <--> Excel
```

---

## Directory Architecture

```text
G:\Meta agent\
│
├── crates\                      # Rust Control Plane (policy-core, scrubber-pyo3, control-plane :8090)
├── python_workers\              # Python Execution Plane (linters, FFmpeg factory, LinUCB, skills_registry, triage)
├── core\skills\marketing\      # 30 MIT hash-pinned marketing & platform skills (Corey + Kostja) + 9 ig-* skills
├── static\                      # Multi-Platform Web Studio UI (:8005)
├── api\                         # FastAPI routes, MCP 2026-07-28 JSON-RPC & A2A v1.0 task endpoints
├── config\                      # Bifrost LLM Gateway & OTel Collector secret-redacting pipelines
├── sql\                         # PostgreSQL Memory Tax archive + MEMGUARD Story Bank + bi-temporal CRM schema
│
├── 01_login_setup.py            # Persistent Chrome login + cookie injection + Netscape cookies.txt export
├── 02_saved_extractor.py        # Scrapes saved posts, downloads videos via yt-dlp, updates Excel sheet
├── 03_media_music_mixer.py      # FFmpeg audio mixer & 1080x1920 image-to-video renderer
├── 04_ig_publisher_commenter.py # Instagram publisher & commenter
├── 05_fb_publisher_commenter.py # Facebook publisher & commenter
├── saved_videos_log.xlsx        # Bidirectional Excel master workbook synced with SQLite
├── run.py                       # FastAPI Studio server launcher (:8005)
├── run_mcp.py                   # MCP 2026-07-28 server for Claude Desktop & Cursor
└── docker-compose.yml           # Postgres 17, NATS JetStream, Restate, Bifrost, Nango & OTel Collector
```

### Verified Marketing Skills (`core/skills/marketing/`)

- **39 Markdown Skills** (`30` imported MIT skills under `corey/*` and `kostja/*`, plus `9` local `ig-*` skills; zero executable scripts) pinned by LF-normalized SHA-256 digests (`core/skills/marketing/manifest.sha256.json`):
  - **18 Strategy, Copywriting, Ads & Outreach Skills** (`corey/*`): product-marketing, social, copywriting, copy-editing, ad-creative, ads, cold-email, emails, content-strategy, influencer-marketing, prospecting, launch, offers, lead-magnets, marketing-psychology, marketing-loops, marketing-council, and video.
  - **12 Platform & Paid-Ads Skills** (`kostja/*`): YouTube SEO, TikTok, X, LinkedIn, Reddit, GitHub, Meta/TikTok/YouTube/LinkedIn Ads, creator-program, and employee-generated-content.
  - **Fail-Closed Verification & Grounding**: `MarketingSkillRegistry` enforces SHA-256 parity, hidden-Unicode and prompt-injection blocking, and strict `voice.md` + `MEMGUARD` Story Bank receipt precedence across `/api/v2/skills` and MCP `2026-07-28` (`list_marketing_skills`, `load_marketing_skill`).

---

## Quick Start

### Option A: 1-Click Launch (Windows)
```cmd
launch.bat
```

### Option B: Terminal / Python
```bash
git clone https://github.com/muhdfaisalwork-gif/meta-agent.git
cd meta-agent

pip install -r requirements.txt
playwright install chromium

python run.py
```

### Option C: Install via GitHub Packages (`npm` Registry)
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

## CLI Pipeline Commands

```bash
# Phase 1: Log into Chrome profile once or sync cookies.txt
python 01_login_setup.py

# Phase 2: Scrape saved videos via yt-dlp & sync saved_videos_log.xlsx
python 02_saved_extractor.py --platform both --max 5

# Phase 3 (Scenario A): Mix downloaded Reels with local MP3s (20% original / 85% music)
python 03_media_music_mixer.py --scenario batch

# Phase 3 (Scenario B): Render 1080x1920 quote card + MP3 into a 15s vertical video
python 03_media_music_mixer.py --scenario b --hook-text "How we cut order execution latency from 1.2s to 420ms"

# Phase 4 & 5: Publish & auto-reply with human typing pacing
python 04_ig_publisher_commenter.py --action publish
python 04_ig_publisher_commenter.py --action auto-reply
python 05_fb_publisher_commenter.py --action publish
python 05_fb_publisher_commenter.py --action auto-reply

# Run complete orchestration cycle
python main_agent.py --auto
```

---

## MCP 2026-07-28 & A2A v1.0 Integration

Install or register `run_mcp.py` for Claude Desktop or Cursor:

```bash
python scripts/install_mcp.py
```

Or add to `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "meta-nexus": {
      "command": "python",
      "args": ["G:\\Meta agent\\run_mcp.py"]
    }
  }
}
```

---

## Tests

```bash
python -m pytest -v
```

---

## Contributing & Security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

---

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
