# Security Policy

## Supported Versions
Social Nexus Agent v2.0.x is actively supported with security updates.

## Local Cookies, Tokens & Session Privacy
All browser session cookies (`SAPISID`, `sessionid`, `c_user`, `xs`, `auth_token`, `li_at`, `reddit_session`, `wa_session`) are stored strictly on your local filesystem inside `chrome_profile/` (excluded via `.gitignore`), and OAuth API keys (`YOUTUBE_OAUTH_ACCESS_TOKEN`, `X_OAUTH2_ACCESS_TOKEN`, `TIKTOK_ACCESS_TOKEN`, `LINKEDIN_ACCESS_TOKEN`, `REDDIT_ACCESS_TOKEN`, `THREADS_ACCESS_TOKEN`, `WHATSAPP_ACCESS_TOKEN`) belong in `.env` (also gitignored). Never share or commit `chrome_profile/` or `.env`.

## Reporting a Vulnerability
Please do not report security vulnerabilities in public GitHub issues. Contact the maintainers at muhdfaisalwork@gmail.com. We will respond within 48 hours.
