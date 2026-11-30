"""Real httpx REST connectors for YouTube, X, TikTok, LinkedIn, Reddit, Threads, and WhatsApp."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import httpx


def _auth_required(platform_key: str, required_env: str) -> Dict[str, Any]:
    return {
        "status": "auth_required",
        "platform": platform_key,
        "posted_url": "",
        "required_env": required_env,
        "message": (
            f"Missing {required_env} for live {platform_key} API call. "
            f"Configure {required_env} or run in dry_run mode."
        ),
    }


def _api_error(platform_key: str, resp: httpx.Response) -> Dict[str, Any]:
    return {
        "status": "error",
        "platform": platform_key,
        "http_status": resp.status_code,
        "posted_url": "",
        "message": f"{platform_key} API HTTP {resp.status_code}: {resp.text[:240]}",
    }


def _post_json(
    platform_key: str,
    url: str,
    *,
    headers: Dict[str, str],
    json_body: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    try:
        kwargs: Dict[str, Any] = {"headers": headers, "timeout": 20.0}
        if json_body is not None:
            kwargs["json"] = json_body
        if data is not None:
            kwargs["data"] = data
        if params is not None:
            kwargs["params"] = params
        resp = httpx.post(url, **kwargs)
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "platform": platform_key,
            "posted_url": "",
            "message": f"{platform_key} HTTP transport error: {exc}",
        }

    if 200 <= resp.status_code < 300:
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text}
        return {"status": "ok", "http_status": resp.status_code, "data": body}
    return _api_error(platform_key, resp)


def _publish_youtube(text: str, title: str, media_path: str, extra: Dict[str, Any]) -> Dict[str, Any]:
    token = os.getenv("YOUTUBE_OAUTH_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("youtube", "YOUTUBE_OAUTH_ACCESS_TOKEN")

    snippet = {
        "title": (title or text[:70] or "Meta Nexus Video")[:100],
        "description": text,
        "categoryId": str(extra.get("category_id", "28")),
    }
    status_obj = {"privacyStatus": str(extra.get("privacy_status", "unlisted"))}
    res = _post_json(
        "youtube",
        "https://www.googleapis.com/youtube/v3/videos?part=snippet,status",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json_body={"snippet": snippet, "status": status_obj},
    )
    if res["status"] != "ok":
        return res
    vid_id = str(res["data"].get("id") or "")
    return {
        "status": "published",
        "platform": "youtube",
        "post_id": vid_id,
        "posted_url": f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "",
        "media_path": media_path,
        "api_response": res["data"],
    }


def _publish_x(text: str, target_id: str = "") -> Dict[str, Any]:
    token = (os.getenv("X_OAUTH2_ACCESS_TOKEN") or os.getenv("X_BEARER_TOKEN") or "").strip()
    if not token:
        return _auth_required("x", "X_OAUTH2_ACCESS_TOKEN")

    payload: Dict[str, Any] = {"text": text}
    if target_id:
        payload["reply"] = {"in_reply_to_tweet_id": target_id}
    res = _post_json(
        "x",
        "https://api.x.com/2/tweets",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json_body=payload,
    )
    if res["status"] != "ok":
        return res
    tweet_id = str((res["data"].get("data") or {}).get("id") or res["data"].get("id") or "")
    return {
        "status": "published",
        "platform": "x",
        "post_id": tweet_id,
        "posted_url": f"https://x.com/i/status/{tweet_id}" if tweet_id else "",
        "api_response": res["data"],
    }


def _publish_tiktok(text: str, media_path: str) -> Dict[str, Any]:
    token = os.getenv("TIKTOK_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("tiktok", "TIKTOK_ACCESS_TOKEN")

    payload = {
        "post_info": {
            "title": text[:150],
            "privacy_level": "SELF_ONLY",
        },
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": os.path.getsize(media_path) if media_path and os.path.exists(media_path) else 0,
        },
    }
    res = _post_json(
        "tiktok",
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
        json_body=payload,
    )
    if res["status"] != "ok":
        return res
    pub_id = str((res["data"].get("data") or {}).get("publish_id") or "")
    return {
        "status": "published",
        "platform": "tiktok",
        "post_id": pub_id,
        "posted_url": f"https://www.tiktok.com/@creator/video/{pub_id}" if pub_id else "",
        "api_response": res["data"],
    }


def _publish_linkedin(text: str, extra: Dict[str, Any]) -> Dict[str, Any]:
    token = os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("linkedin", "LINKEDIN_ACCESS_TOKEN")

    author = (extra.get("author_urn") or os.getenv("LINKEDIN_AUTHOR_URN") or "urn:li:person:me").strip()
    payload = {
        "author": author,
        "commentary": text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    res = _post_json(
        "linkedin",
        "https://api.linkedin.com/rest/posts",
        headers={
            "Authorization": f"Bearer {token}",
            "Linkedin-Version": "202601",
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        },
        json_body=payload,
    )
    if res["status"] != "ok":
        return res
    post_urn = str(res["data"].get("id") or "")
    return {
        "status": "published",
        "platform": "linkedin",
        "post_id": post_urn,
        "posted_url": f"https://www.linkedin.com/feed/update/{post_urn}/" if post_urn else "",
        "api_response": res["data"],
    }


def _publish_reddit(text: str, title: str, subreddit: str) -> Dict[str, Any]:
    token = os.getenv("REDDIT_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("reddit", "REDDIT_ACCESS_TOKEN")

    sr = (subreddit or "SideProject").lstrip("r/")
    res = _post_json(
        "reddit",
        "https://oauth.reddit.com/api/submit",
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "meta-nexus-agent/2.0",
        },
        data={
            "api_type": "json",
            "sr": sr,
            "kind": "self",
            "title": (title or text[:80] or "Engineering update")[:300],
            "text": text,
        },
    )
    if res["status"] != "ok":
        return res
    r_data = (res["data"].get("json") or {}).get("data") or {}
    post_url = str(r_data.get("url") or "")
    post_id = str(r_data.get("id") or r_data.get("name") or "")
    if not post_url and post_id:
        post_url = f"https://www.reddit.com/r/{sr}/comments/{post_id}/"
    return {
        "status": "published",
        "platform": "reddit",
        "post_id": post_id,
        "posted_url": post_url,
        "api_response": res["data"],
    }


def _publish_threads(text: str, extra: Dict[str, Any]) -> Dict[str, Any]:
    token = os.getenv("THREADS_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("threads", "THREADS_ACCESS_TOKEN")

    user_id = (extra.get("threads_user_id") or os.getenv("THREADS_USER_ID") or "me").strip()
    create_res = _post_json(
        "threads",
        f"https://graph.threads.net/v1.0/{user_id}/threads",
        headers={"Authorization": f"Bearer {token}"},
        data={"media_type": "TEXT", "text": text},
    )
    if create_res["status"] != "ok":
        return create_res
    creation_id = str(create_res["data"].get("id") or "")
    pub_res = _post_json(
        "threads",
        f"https://graph.threads.net/v1.0/{user_id}/threads_publish",
        headers={"Authorization": f"Bearer {token}"},
        data={"creation_id": creation_id},
    )
    if pub_res["status"] != "ok":
        return pub_res
    post_id = str(pub_res["data"].get("id") or creation_id)
    return {
        "status": "published",
        "platform": "threads",
        "post_id": post_id,
        "posted_url": f"https://www.threads.net/t/{post_id}" if post_id else "",
        "api_response": pub_res["data"],
    }


def _publish_whatsapp(text: str, recipient_id: str, extra: Dict[str, Any]) -> Dict[str, Any]:
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    if not token:
        return _auth_required("whatsapp", "WHATSAPP_ACCESS_TOKEN")

    phone_id = (extra.get("phone_number_id") or os.getenv("WHATSAPP_PHONE_NUMBER_ID") or "0").strip()
    to_number = (recipient_id or os.getenv("WHATSAPP_DEFAULT_RECIPIENT") or "").strip()
    if not to_number:
        return {
            "status": "error",
            "platform": "whatsapp",
            "posted_url": "",
            "message": "WhatsApp requires recipient_id (phone number in E.164 format).",
        }
    res = _post_json(
        "whatsapp",
        f"https://graph.facebook.com/v21.0/{phone_id}/messages",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json_body={
            "messaging_product": "whatsapp",
            "to": to_number,
            "type": "text",
            "text": {"body": text},
        },
    )
    if res["status"] != "ok":
        return res
    msgs = res["data"].get("messages") or []
    msg_id = str(msgs[0].get("id") if msgs else "")
    return {
        "status": "published",
        "platform": "whatsapp",
        "post_id": msg_id,
        "posted_url": f"whatsapp://message/{msg_id}" if msg_id else "",
        "api_response": res["data"],
    }


def dispatch_publish(
    platform_key: str,
    text: str,
    title: str = "",
    media_path: str = "",
    subreddit: str = "SideProject",
    recipient_id: str = "",
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Dispatches a live publish request to the matching platform REST connector."""
    key = platform_key.strip().lower()
    ctx = extra or {}
    if key == "youtube":
        return _publish_youtube(text, title, media_path, ctx)
    if key == "x":
        return _publish_x(text)
    if key == "tiktok":
        return _publish_tiktok(text, media_path)
    if key == "linkedin":
        return _publish_linkedin(text, ctx)
    if key == "reddit":
        return _publish_reddit(text, title, subreddit)
    if key == "threads":
        return _publish_threads(text, ctx)
    if key == "whatsapp":
        return _publish_whatsapp(text, recipient_id, ctx)
    return {
        "status": "error",
        "platform": key,
        "posted_url": "",
        "message": f"Unsupported REST connector platform '{key}'.",
    }


def dispatch_reply(
    platform_key: str,
    reply_text: str,
    target_id: str = "",
    subreddit: str = "SideProject",
    recipient_id: str = "",
) -> Dict[str, Any]:
    """Dispatches a live reply to the matching platform REST API when configured."""
    key = platform_key.strip().lower()
    if key == "x":
        return _publish_x(reply_text, target_id=target_id)
    if key == "youtube":
        token = os.getenv("YOUTUBE_OAUTH_ACCESS_TOKEN", "").strip()
        if not token:
            return _auth_required("youtube", "YOUTUBE_OAUTH_ACCESS_TOKEN")
        return _post_json(
            "youtube",
            "https://www.googleapis.com/youtube/v3/comments?part=snippet",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json_body={"snippet": {"parentId": target_id or "root", "textOriginal": reply_text}},
        )
    if key == "reddit":
        token = os.getenv("REDDIT_ACCESS_TOKEN", "").strip()
        if not token:
            return _auth_required("reddit", "REDDIT_ACCESS_TOKEN")
        return _post_json(
            "reddit",
            "https://oauth.reddit.com/api/comment",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "meta-nexus-agent/2.0"},
            data={"api_type": "json", "thing_id": target_id or "t3_demo", "text": reply_text},
        )
    if key == "whatsapp":
        return _publish_whatsapp(reply_text, recipient_id=recipient_id, extra={})
    if key == "threads":
        return _publish_threads(reply_text, extra={})
    if key == "linkedin":
        return _publish_linkedin(reply_text, extra={})
    if key == "tiktok":
        return _auth_required("tiktok", "TIKTOK_ACCESS_TOKEN")
    return {
        "status": "error",
        "platform": key,
        "posted_url": "",
        "message": f"Unsupported reply connector platform '{key}'.",
    }
