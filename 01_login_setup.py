#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Phase 1: Persistent Session Setup (01_login_setup.py)
- Launches Chrome with user_data_dir="G:\\Meta agent\\chrome_profile" and --disable-blink-features=AutomationControlled
- Opens instagram.com in Tab 1 and facebook.com in Tab 2
- Log in manually once and click "Save Login Info"
- Closes browser cleanly to lock cookies into chrome_profile + cookies.txt for yt-dlp
"""

import os
import sys
import json
import time
import argparse
from typing import Dict, Any, Optional, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.browser.meta_browser import MetaBrowserEngine
from core.config_loader import get_logger

logger = get_logger("01_login_setup")

PLATFORM_LOGIN_URLS: Dict[str, str] = {
    "instagram": "https://www.instagram.com/",
    "facebook": "https://www.facebook.com/",
    "threads": "https://www.threads.net/login",
    "whatsapp": "https://web.whatsapp.com/",
    "youtube": "https://studio.youtube.com/",
    "x": "https://x.com/i/flow/login",
    "tiktok": "https://www.tiktok.com/login",
    "linkedin": "https://www.linkedin.com/login",
    "reddit": "https://www.reddit.com/login/",
}


def run_interactive_login(wait_seconds: int = 180, platforms: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Launches headed Chrome with persistent profile and opens tabs for the requested
    platforms (defaulting to all 9 supported social platforms) so the user can log in once.
    """
    engine = MetaBrowserEngine(headless=False)
    if not engine.is_playwright_available():
        return {"status": "error", "message": "Playwright is not installed. Run: pip install playwright && playwright install chromium"}

    target_platforms = [
        p.lower() for p in (platforms or ["instagram", "facebook", "threads", "whatsapp", "youtube", "x", "tiktok", "linkedin", "reddit"])
        if p.lower() in PLATFORM_LOGIN_URLS
    ]
    if not target_platforms:
        target_platforms = ["instagram", "facebook"]

    print("=" * 70)
    print("  META NEXUS AGENT - PHASE 1: PERSISTENT LOGIN SETUP")
    print(f"  Profile Directory: {engine.chrome_profile_dir}")
    print(f"  Platforms        : {', '.join(target_platforms)}")
    print("=" * 70)
    print("\n[1/3] Launching Chrome with --disable-blink-features=AutomationControlled...")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        context = engine.launch_persistent_context(p, headless=False)
        pages = context.pages
        opened_tabs = []
        for idx, plat_key in enumerate(target_platforms):
            tab = pages[0] if (idx == 0 and pages) else context.new_page()
            opened_tabs.append((plat_key, tab))

        print(f"[2/3] Opening {len(opened_tabs)} platform login tabs...")
        for plat_key, tab in opened_tabs:
            try:
                tab.goto(PLATFORM_LOGIN_URLS[plat_key], timeout=45000)
            except Exception as e:
                logger.warning(f"{plat_key} load warning: {e}")

        print("\n>>> ACTION REQUIRED:")
        print("    1. Sign in across the opened platform tabs and save login info.")
        print(f"    2. Close the browser window when done (or wait up to {wait_seconds}s).\n")

        start_t = time.time()
        while time.time() - start_t < wait_seconds:
            try:
                if len(context.pages) == 0:
                    break
                cookies = context.cookies()
                # Check if logged in on either platform and persist cookies live
                if cookies:
                    with open(engine.storage_state_path, "w", encoding="utf-8") as f:
                        json.dump({"cookies": cookies, "origins": []}, f, indent=2)
                    engine.export_cookies_for_ytdlp(cookies)
                time.sleep(2.0)
            except Exception:
                break

        try:
            cookies = context.cookies()
            if cookies:
                with open(engine.storage_state_path, "w", encoding="utf-8") as f:
                    json.dump({"cookies": cookies, "origins": []}, f, indent=2)
                engine.export_cookies_for_ytdlp(cookies)
            context.close()
        except Exception:
            pass

    status = engine.get_auth_status()
    print("[3/3] Browser closed cleanly. Session state locked into chrome_profile!")
    print(f"      Instagram Authenticated: {status['instagram_authenticated']}")
    print(f"      Facebook Authenticated : {status['facebook_authenticated']}")
    print(f"      yt-dlp cookies.txt     : {status['cookies_txt_ready']}")
    return {"status": "success", "auth": status}


def main():
    parser = argparse.ArgumentParser(description="Phase 1: Persistent Login Setup for Instagram & Facebook")
    parser.add_argument("--ig-sessionid", type=str, help="Directly inject Instagram sessionid cookie")
    parser.add_argument("--fb-c-user", type=str, help="Directly inject Facebook c_user cookie")
    parser.add_argument("--fb-xs", type=str, help="Directly inject Facebook xs cookie")
    parser.add_argument("--status", action="store_true", help="Check current authentication status")
    parser.add_argument("--timeout", type=int, default=180, help="Max seconds to wait for manual login")
    args = parser.parse_args()

    engine = MetaBrowserEngine()
    if args.status:
        print(json.dumps(engine.get_auth_status(), indent=2))
        return

    if args.ig_sessionid or (args.fb_c_user and args.fb_xs):
        res = engine.save_platform_cookies(
            ig_sessionid=args.ig_sessionid,
            fb_c_user=args.fb_c_user,
            fb_xs=args.fb_xs
        )
        print(json.dumps(res, indent=2))
        return

    run_interactive_login(wait_seconds=args.timeout)


if __name__ == "__main__":
    main()
