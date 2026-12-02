"""Facebook পেজে (অবাক বিজ্ঞান) ভিডিও পোস্ট।

গোপন চাবি: FB_PAGE_TOKEN (পেজের long-lived token)
Short (খাড়া, ৯০ সেকেন্ডের কম) → Reel; বড় ভিডিও → সাধারণ ভিডিও পোস্ট।
"""
import json
import os
import sys
import time
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/v21.0"


class FBError(RuntimeError):
    pass


def token():
    t = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not t:
        raise FBError("GitHub secret FB_PAGE_TOKEN নেই")
    return t


def _ok(r, what):
    try:
        j = r.json()
    except Exception:
        j = {"raw": r.text[:300]}
    if r.status_code >= 300 or (isinstance(j, dict) and j.get("error")):
        err = j.get("error", {}) if isinstance(j, dict) else {}
        raise FBError(f"{what} ব্যর্থ ({r.status_code}): {err.get('message') or str(j)[:300]}")
    return j


def page():
    j = _ok(requests.get(f"{GRAPH}/me", params={"fields": "id,name,fan_count,followers_count,link",
                                                 "access_token": token()}, timeout=30), "পেজ তথ্য")
    return j


def post_reel(video_path, description):
    pg = page()
    pid = pg["id"]
    start = _ok(requests.post(f"{GRAPH}/{pid}/video_reels", timeout=60,
                              data={"upload_phase": "start", "access_token": token()}), "Reel শুরু")
    vid, url = start["video_id"], start["upload_url"]
    size = Path(video_path).stat().st_size
    with open(video_path, "rb") as f:
        _ok(requests.post(url, data=f, timeout=900, headers={
            "Authorization": f"OAuth {token()}", "offset": "0", "file_size": str(size)}), "Reel আপলোড")
    _ok(requests.post(f"{GRAPH}/{pid}/video_reels", timeout=60, data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": description[:2200], "access_token": token()}), "Reel প্রকাশ")
    return {"type": "reel", "video_id": vid, "page": pg["name"],
            "url": f"https://www.facebook.com/reel/{vid}"}


def post_video(video_path, title, description):
    pg = page()
    with open(video_path, "rb") as f:
        j = _ok(requests.post(f"https://graph-video.facebook.com/v21.0/{pg['id']}/videos", timeout=1800,
                              data={"title": title[:250], "description": description[:5000],
                                    "access_token": token()},
                              files={"source": ("video.mp4", f, "video/mp4")}), "ভিডিও আপলোড")
    return {"type": "video", "video_id": j.get("id"), "page": pg["name"],
            "url": f"https://www.facebook.com/{pg['id']}/videos/{j.get('id')}"}


def status(video_id):
    j = _ok(requests.get(f"{GRAPH}/{video_id}", timeout=30, params={
        "fields": "status,permalink_url", "access_token": token()}), "অবস্থা")
    return j


def caption(info, yt_url=""):
    desc = info.get("description", "")
    parts = [info.get("title", "")]
    if yt_url:
        parts.append(f"▶️ YouTube-এ দেখুন: {yt_url}")
    parts.append(desc)
    return "\n\n".join(p for p in parts if p)


def publish(folder):
    d = Path(folder)
    info = json.loads((d / "info.json").read_text(encoding="utf-8"))
    yt = {}
    if (d / "youtube.json").exists():
        yt = json.loads((d / "youtube.json").read_text(encoding="utf-8"))
    cap = caption(info, yt.get("url", ""))
    if info.get("kind") == "short" and (info.get("seconds") or 0) <= 90:
        res = post_reel(d / "video.mp4", cap)
    else:
        res = post_video(d / "video.mp4", info.get("title", ""), cap)
    time.sleep(15)
    try:
        st = status(res["video_id"])
        res["permalink"] = st.get("permalink_url", "")
        if res["permalink"] and not res["permalink"].startswith("http"):
            res["permalink"] = "https://www.facebook.com" + res["permalink"]
        res["fb_status"] = (st.get("status") or {}).get("video_status", "")
    except FBError:
        pass
    (d / "facebook.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    msg = f"### 📘 Facebook-এ পোস্ট হয়েছে ({res['page']})\nলিংক: {res.get('permalink') or res['url']}"
    print(msg)
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    return res


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1 and sys.argv[1] != "check":
            publish(sys.argv[1])
        else:
            p = page()
            print(f"✅ Facebook সংযোগ ঠিক — পেজ: {p.get('name')} (ID {p.get('id')}) · ফলোয়ার: {p.get('followers_count')}")
            print("   পেজের লিংক:", p.get("link"))
            vid = os.environ.get("FB_VIDEO_ID", "").strip()
            if vid:
                try:
                    print("   ভিডিও অবস্থা:", json.dumps(_ok(requests.get(f"{GRAPH}/{vid}", timeout=30, params={
                        "fields": "status,permalink_url,published,length", "access_token": token()}), "ভিডিও"), ensure_ascii=False))
                except FBError as e:
                    print("   ভিডিও অবস্থা দেখা গেল না:", e)
            try:
                dt = requests.get(f"{GRAPH}/debug_token", timeout=30, params={
                    "input_token": token(), "access_token": token()}).json().get("data", {})
                exp = dt.get("expires_at")
                print("✅ চাবির মেয়াদ: কখনো শেষ হবে না" if exp == 0 else f"⚠️ চাবির মেয়াদ শেষ হবে: {exp}")
                print("   অনুমতি:", ", ".join(dt.get("scopes", [])))
            except Exception as e:
                print("⚠️ মেয়াদ দেখা গেল না:", e)
    except FBError as e:
        print("❌", e)
        s = os.environ.get("GITHUB_STEP_SUMMARY")
        if s:
            with open(s, "a", encoding="utf-8") as f:
                f.write(f"### ❌ Facebook পোস্ট হয়নি\n{e}\n")
        sys.exit(1)
