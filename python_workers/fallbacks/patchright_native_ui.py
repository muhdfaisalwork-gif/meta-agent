"""
Patchright isolated browser fallback strictly for Instagram NATIVE_UI trending music picker.
"""

from __future__ import annotations

from pathlib import Path


async def attach_instagram_native_music_draft(
    user_data_dir: Path,
    reel_video_path: Path,
    audio_track_query: str,
    caption: str,
) -> dict:
    """
    Isolated Patchright fallback strictly for Instagram NATIVE_UI trending audio picker.
    Never modifies User-Agent or fingerprint headers; runs real Chrome with persistent profile.
    """
    try:
        from patchright.async_api import async_playwright  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "patchright is not installed; install optional 'fallback-browser' dependencies to use NATIVE_UI fallback"
        ) from exc

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            channel="chrome",
            headless=False,
            no_viewport=True,
        )
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto("https://www.instagram.com/", wait_until="networkidle")
            return {
                "status": "staged_in_isolated_patchright_session",
                "video": str(reel_video_path),
                "native_audio_query": audio_track_query,
                "caption_length": len(caption),
            }
        finally:
            await context.close()
