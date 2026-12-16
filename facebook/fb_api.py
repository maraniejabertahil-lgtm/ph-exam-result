"""Direct Facebook Graph API publisher (replaces Make.com webhooks).

Required secret:
  FB_PAGE_TOKEN          Page Access Token with pages_manage_posts & pages_read_engagement

Optional env/vars:
  FB_PAGE_ID             Target Facebook Page ID (default: 1536691572851783)
  FB_PLACE_ID            Location tag Place ID (default: 104081596294838 for Philippines; "" disables)
  FB_FIRST_COMMENT       Set to "true" to post the optional first comment after publishing
  FB_GRAPH_VERSION       Graph API version (default: v21.0)
"""
import json
import os
import requests

DEFAULT_PAGE_ID = "1536691572851783"
DEFAULT_PLACE_ID = "104081596294838"
DEFAULT_GRAPH_VERSION = "v21.0"


def _graph_base():
    ver = (os.environ.get("FB_GRAPH_VERSION") or DEFAULT_GRAPH_VERSION).strip() or DEFAULT_GRAPH_VERSION
    return f"https://graph.facebook.com/{ver}"


def get_config():
    token = (os.environ.get("FB_PAGE_TOKEN") or os.environ.get("FB_PAGE_ACCESS_TOKEN") or "").strip()
    page_id = (os.environ.get("FB_PAGE_ID") or DEFAULT_PAGE_ID).strip() or DEFAULT_PAGE_ID
    raw_place = os.environ.get("FB_PLACE_ID")
    place_id = DEFAULT_PLACE_ID if raw_place is None else raw_place.strip()
    return token, page_id, place_id


def has_credentials():
    token, page_id, _ = get_config()
    return bool(token and page_id)


def _format_error(resp):
    try:
        err = resp.json().get("error") or {}
        if err:
            code = err.get("code", resp.status_code)
            msg = err.get("message") or resp.text[:160]
            return f"HTTP {resp.status_code} (#{code}) {msg}"
    except ValueError:
        pass
    return f"HTTP {resp.status_code} {resp.text[:160]}"


def publish_photos(message, image_urls, place_id=None, comment=None):
    """Publish 1 or more photo URLs to the Facebook Page via Graph API.

    - 1 photo:   POST /{page_id}/photos
    - >1 photos: upload each with published=false, then POST /{page_id}/feed with attached_media
    - Retries automatically without `place` if Meta rejects the location tag.
    - Posts optional `comment` only when FB_FIRST_COMMENT == "true"; comment failure never fails the post.
    Returns dict: {"ok": bool, "post_id": str, "comment_ok": bool, "error": str}
    """
    token, page_id, default_place = get_config()
    if not token:
        return {"ok": False, "post_id": "", "comment_ok": False, "error": "FB_PAGE_TOKEN secret is missing"}
    if not page_id:
        return {"ok": False, "post_id": "", "comment_ok": False, "error": "FB_PAGE_ID is missing"}

    if isinstance(image_urls, str):
        urls = [image_urls.strip()] if image_urls.strip() else []
    else:
        urls = [str(u).strip() for u in (image_urls or []) if str(u).strip()]

    base = _graph_base()
    effective_place = default_place if place_id is None else str(place_id).strip()
    post_id = ""

    try:
        if len(urls) == 0:
            def _post_text(use_place):
                data = {"message": message, "access_token": token}
                if use_place:
                    data["place"] = use_place
                return requests.post(f"{base}/{page_id}/feed", data=data, timeout=45)

            r = _post_text(effective_place)
            if not r.ok and effective_place:
                print(f"FB feed post with place={effective_place} failed ({_format_error(r)}); retrying without place...")
                r = _post_text("")
            if not r.ok:
                return {"ok": False, "post_id": "", "comment_ok": False, "error": _format_error(r)}
            post_id = str(r.json().get("id") or "")

        elif len(urls) == 1:
            def _post_single(use_place):
                data = {"url": urls[0], "message": message, "access_token": token}
                if use_place:
                    data["place"] = use_place
                return requests.post(f"{base}/{page_id}/photos", data=data, timeout=45)

            r = _post_single(effective_place)
            if not r.ok and effective_place:
                print(f"FB photo post with place={effective_place} failed ({_format_error(r)}); retrying without place...")
                r = _post_single("")
            if not r.ok:
                return {"ok": False, "post_id": "", "comment_ok": False, "error": _format_error(r)}
            body = r.json()
            post_id = str(body.get("post_id") or body.get("id") or "")

        else:
            media_ids = []
            for idx, url in enumerate(urls, start=1):
                up = requests.post(
                    f"{base}/{page_id}/photos",
                    data={"url": url, "published": "false", "access_token": token},
                    timeout=45,
                )
                if not up.ok:
                    return {
                        "ok": False,
                        "post_id": "",
                        "comment_ok": False,
                        "error": f"photo {idx}/{len(urls)} upload failed: {_format_error(up)}",
                    }
                fid = up.json().get("id")
                if not fid:
                    return {
                        "ok": False,
                        "post_id": "",
                        "comment_ok": False,
                        "error": f"photo {idx}/{len(urls)} upload returned no media id",
                    }
                media_ids.append(fid)

            def _post_multi(use_place):
                data = {"message": message, "access_token": token}
                for i, fid in enumerate(media_ids):
                    data[f"attached_media[{i}]"] = json.dumps({"media_fbid": fid})
                if use_place:
                    data["place"] = use_place
                return requests.post(f"{base}/{page_id}/feed", data=data, timeout=45)

            r = _post_multi(effective_place)
            if not r.ok and effective_place:
                print(f"FB multi-photo post with place={effective_place} failed ({_format_error(r)}); retrying without place...")
                r = _post_multi("")
            if not r.ok:
                return {"ok": False, "post_id": "", "comment_ok": False, "error": _format_error(r)}
            post_id = str(r.json().get("id") or "")

    except requests.RequestException as ex:
        return {"ok": False, "post_id": "", "comment_ok": False, "error": str(ex)[:180]}
    except ValueError as ex:
        return {"ok": False, "post_id": "", "comment_ok": False, "error": f"invalid JSON from Meta: {ex}"}

    comment_ok = False
    if os.environ.get("FB_FIRST_COMMENT") == "true" and comment and post_id:
        try:
            cr = requests.post(
                f"{base}/{post_id}/comments",
                data={"message": comment, "access_token": token},
                timeout=30,
            )
            if cr.ok:
                comment_ok = True
            else:
                print(f"FB first-comment warning (post {post_id} is live): {_format_error(cr)}")
        except requests.RequestException as ex:
            print(f"FB first-comment warning (post {post_id} is live): {ex}")

    return {"ok": True, "post_id": post_id, "comment_ok": comment_ok, "error": ""}
