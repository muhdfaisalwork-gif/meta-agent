import os
import re
import json
import time
import urllib.parse
import concurrent.futures
from typing import Dict, Any, List, Optional

from core.config_loader import load_config, get_abs_path, get_logger
from core.guardrails.anti_ban import AntiBanGuardrails

logger = get_logger("meta_browser")


class MetaBrowserEngine:
    """
    Persistent Chrome Session Engine for Instagram & Facebook:
    - Uses Playwright Persistent Context stored in G:\\Meta agent\\chrome_profile
    - Strips AutomationControlled blink flags
    - Supports both interactive manual login (01_login_setup.py) and <1s direct cookie injection
    - Exports Netscape cookies.txt so yt-dlp can download private/saved Reels without DPAPI locks
    """

    def __init__(self, headless: bool = False):
        self.headless = headless
        self.chrome_profile_dir = get_abs_path("chrome_profile")
        os.makedirs(self.chrome_profile_dir, exist_ok=True)
        self.storage_state_path = os.path.join(self.chrome_profile_dir, "storage_state.json")
        self.cookies_txt_path = os.path.join(self.chrome_profile_dir, "cookies.txt")
        self.guardrails = AntiBanGuardrails()

    def is_patchright_available(self) -> bool:
        try:
            import patchright  # type: ignore
            return True
        except ImportError:
            return False

    def is_playwright_available(self) -> bool:
        if self.is_patchright_available():
            return True
        try:
            import playwright
            return True
        except ImportError:
            return False

    def get_auth_status(self) -> Dict[str, Any]:
        """Checks authentication status across all 9 supported platforms in chrome_profile or env."""
        marker_map = {
            "youtube": (".youtube_authenticated", ("youtube.com", "google.com"), ("SAPISID", "SID"), ("YOUTUBE_OAUTH_ACCESS_TOKEN", "YOUTUBE_API_KEY")),
            "instagram": (".ig_authenticated", ("instagram.com",), ("sessionid",), ("IG_SESSIONID",)),
            "facebook": (".fb_authenticated", ("facebook.com",), ("c_user", "xs"), ("FB_C_USER",)),
            "threads": (".threads_authenticated", ("threads.net",), ("sessionid",), ("THREADS_ACCESS_TOKEN",)),
            "whatsapp": (".whatsapp_authenticated", ("whatsapp.com", "web.whatsapp.com"), ("wa_session", "wa_web_lang_pref"), ("WHATSAPP_ACCESS_TOKEN",)),
            "x": (".x_authenticated", ("x.com", "twitter.com"), ("auth_token", "ct0"), ("X_OAUTH2_ACCESS_TOKEN", "X_BEARER_TOKEN")),
            "tiktok": (".tiktok_authenticated", ("tiktok.com",), ("sessionid", "sid_tt"), ("TIKTOK_ACCESS_TOKEN",)),
            "linkedin": (".linkedin_authenticated", ("linkedin.com",), ("li_at",), ("LINKEDIN_ACCESS_TOKEN",)),
            "reddit": (".reddit_authenticated", ("reddit.com",), ("reddit_session", "token_v2"), ("REDDIT_ACCESS_TOKEN", "REDDIT_CLIENT_ID")),
        }

        platforms: Dict[str, Dict[str, Any]] = {}
        for key, (marker, _, _, env_vars) in marker_map.items():
            if os.path.exists(os.path.join(self.chrome_profile_dir, marker)):
                platforms[key] = {"authenticated": True, "method": "cookie_marker"}
            elif any(os.getenv(ev, "").strip() for ev in env_vars):
                platforms[key] = {"authenticated": True, "method": "api_env"}
            else:
                platforms[key] = {"authenticated": False, "method": "local_mode"}

        if os.path.exists(self.storage_state_path):
            try:
                with open(self.storage_state_path, "r", encoding="utf-8") as f:
                    cookies = json.load(f).get("cookies", [])
                for c in cookies:
                    domain = c.get("domain", "")
                    name = c.get("name", "")
                    val = str(c.get("value", ""))
                    if len(val) <= 4:
                        continue
                    for key, (_, doms, names, _) in marker_map.items():
                        if any(d in domain for d in doms) and name in names:
                            platforms[key] = {"authenticated": True, "method": "storage_state"}
            except Exception:
                pass

        for rel in [("Default", "Network", "Cookies"), ("Default", "Cookies")]:
            cpath = os.path.join(self.chrome_profile_dir, *rel)
            if os.path.exists(cpath) and os.path.getsize(cpath) > 1024:
                try:
                    with open(cpath, "rb") as bf:
                        raw = bf.read()
                    for key, (_, doms, names, _) in marker_map.items():
                        if any(d.encode("utf-8") in raw for d in doms) and any(
                            len(n) >= 3 and n.encode("utf-8") in raw for n in names
                        ):
                            platforms[key] = {"authenticated": True, "method": "chrome_profile"}
                except Exception:
                    pass

        return {
            "instagram_authenticated": platforms["instagram"]["authenticated"],
            "facebook_authenticated": platforms["facebook"]["authenticated"],
            "chrome_profile_dir": self.chrome_profile_dir,
            "cookies_txt_ready": os.path.exists(self.cookies_txt_path),
            "platforms": platforms,
        }

    def _run_in_worker_thread(self, fn, *args, timeout: int = 120, **kwargs) -> Any:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(fn, *args, **kwargs)
            try:
                return future.result(timeout=timeout)
            except concurrent.futures.TimeoutError:
                return {"status": "error", "message": f"Browser operation timed out after {timeout}s."}

    def launch_persistent_context(self, playwright_instance: Any, headless: Optional[bool] = None):
        use_headless = self.headless if headless is None else headless
        channels = ["chrome", "msedge", None]
        errors = []
        using_patchright = "patchright" in getattr(type(playwright_instance), "__module__", "")

        for ch in channels:
            try:
                if using_patchright:
                    kwargs: Dict[str, Any] = {
                        "user_data_dir": self.chrome_profile_dir,
                        "headless": use_headless,
                        "no_viewport": True,
                    }
                else:
                    kwargs = {
                        "user_data_dir": self.chrome_profile_dir,
                        "headless": use_headless,
                        "user_agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
                        ),
                        "ignore_default_args": ["--enable-automation"],
                        "args": [
                            "--disable-blink-features=AutomationControlled",
                            "--no-first-run",
                            "--no-default-browser-check",
                            "--disable-infobars"
                        ],
                        "viewport": {"width": 1366, "height": 860}
                    }
                if ch:
                    kwargs["channel"] = ch
                ctx = playwright_instance.chromium.launch_persistent_context(**kwargs)
                # Inject storage_state cookies if present
                if os.path.exists(self.storage_state_path):
                    try:
                        with open(self.storage_state_path, "r", encoding="utf-8") as f:
                            st = json.load(f)
                        if st.get("cookies"):
                            ctx.add_cookies(st["cookies"])
                    except Exception:
                        pass
                return ctx
            except Exception as e:
                errors.append(f"{ch or 'chromium'}: {e}")
                continue
        raise RuntimeError(f"Could not launch Chrome Persistent Context: {errors}")

    def export_cookies_for_ytdlp(self, cookies_list: List[Dict[str, Any]]) -> str:
        """Writes Netscape HTTP Cookie File (chrome_profile/cookies.txt) so yt-dlp can authenticate."""
        lines = [
            "# Netscape HTTP Cookie File",
            "# Generated by Meta Nexus Agent for yt-dlp",
            ""
        ]
        for c in cookies_list:
            domain = c.get("domain", "")
            if not domain:
                continue
            include_sub = "TRUE" if domain.startswith(".") else "FALSE"
            path = c.get("path", "/")
            secure = "TRUE" if c.get("secure", True) else "FALSE"
            expires = int(c.get("expires", int(time.time()) + 31536000))
            if expires < 0:
                expires = int(time.time()) + 31536000
            name = c.get("name", "")
            val = c.get("value", "")
            lines.append(f"{domain}\t{include_sub}\t{path}\t{secure}\t{expires}\t{name}\t{val}")

        with open(self.cookies_txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return self.cookies_txt_path

    def save_platform_cookies(
        self,
        ig_sessionid: Optional[str] = None,
        fb_c_user: Optional[str] = None,
        fb_xs: Optional[str] = None,
        x_auth_token: Optional[str] = None,
        tiktok_sessionid: Optional[str] = None,
        linkedin_li_at: Optional[str] = None,
        youtube_sapisid: Optional[str] = None,
        reddit_session: Optional[str] = None,
        threads_sessionid: Optional[str] = None,
        whatsapp_session: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Instant (<1s) cookie saver for all 9 supported platforms.
        Saves to storage_state.json AND exports Netscape cookies.txt for yt-dlp.
        """
        existing_cookies: List[Dict[str, Any]] = []
        if os.path.exists(self.storage_state_path):
            try:
                with open(self.storage_state_path, "r", encoding="utf-8") as f:
                    existing_cookies = json.load(f).get("cookies", [])
            except Exception:
                existing_cookies = []

        exp = int(time.time()) + (365 * 24 * 3600)

        def _upsert_cookie(domain: str, domain_match: str, name: str, raw_val: str, marker: str, http_only: bool = True):
            nonlocal existing_cookies
            clean_val = urllib.parse.unquote(raw_val.strip().strip('"').strip("'"))
            m = re.search(rf"{re.escape(name)}=([^;\s]+)", clean_val)
            if m:
                clean_val = m.group(1)
            existing_cookies = [
                c for c in existing_cookies
                if not (domain_match in c.get("domain", "") and c.get("name") == name)
            ]
            existing_cookies.append({
                "name": name,
                "value": clean_val,
                "domain": domain,
                "path": "/",
                "expires": exp,
                "httpOnly": http_only,
                "secure": True,
                "sameSite": "None",
            })
            with open(os.path.join(self.chrome_profile_dir, marker), "w", encoding="utf-8") as mf:
                mf.write(f"authenticated_at={time.time()}\n")

        if ig_sessionid:
            _upsert_cookie(".instagram.com", "instagram.com", "sessionid", ig_sessionid, ".ig_authenticated")

        if fb_c_user and fb_xs:
            _upsert_cookie(".facebook.com", "facebook.com", "c_user", fb_c_user, ".fb_authenticated", http_only=False)
            _upsert_cookie(".facebook.com", "facebook.com", "xs", fb_xs, ".fb_authenticated", http_only=True)

        single_cookie_specs = [
            (x_auth_token, ".x.com", "x.com", "auth_token", ".x_authenticated"),
            (tiktok_sessionid, ".tiktok.com", "tiktok.com", "sessionid", ".tiktok_authenticated"),
            (linkedin_li_at, ".linkedin.com", "linkedin.com", "li_at", ".linkedin_authenticated"),
            (youtube_sapisid, ".youtube.com", "youtube.com", "SAPISID", ".youtube_authenticated"),
            (reddit_session, ".reddit.com", "reddit.com", "reddit_session", ".reddit_authenticated"),
            (threads_sessionid, ".threads.net", "threads.net", "sessionid", ".threads_authenticated"),
            (whatsapp_session, ".whatsapp.com", "whatsapp.com", "wa_session", ".whatsapp_authenticated"),
        ]
        for raw, dom, dom_match, cname, marker in single_cookie_specs:
            if raw:
                _upsert_cookie(dom, dom_match, cname, raw, marker)

        with open(self.storage_state_path, "w", encoding="utf-8") as f:
            json.dump({"cookies": existing_cookies, "origins": []}, f, indent=2)

        self.export_cookies_for_ytdlp(existing_cookies)
        status = self.get_auth_status()
        return {
            "status": "success",
            "message": "Session cookies saved to chrome_profile and exported to cookies.txt for yt-dlp.",
            "auth": status
        }
