"""নিয়ন্ত্রণ কেন্দ্রের তথ্য তৈরি: docs/panel/data.json

state/videos.json (প্রতিটা রানের রেকর্ড) + YouTube থেকে এখনকার অবস্থা ও ভিউ।
কোনো গোপন চাবি বা ব্যক্তিগত তথ্য এখানে লেখা হয় না।
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from studio import youtube

IST = timezone(timedelta(hours=5, minutes=30))
OUT = Path("docs/panel/data.json")


def load(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def learn(runs):
    """কোন সিরিজে সবচেয়ে বেশি নতুন সাবস্ক্রাইবার/ভিউ আসছে — state/insights.json-এ লেখে।
    পরের ভিডিওর স্ক্রিপ্ট-লেখক এই ক্রম দেখে সিরিজ বাছে।"""
    from datetime import date
    subs = {}
    try:
        a = youtube.analytics((date.today() - timedelta(days=28)).isoformat(), date.today().isoformat(),
                              metrics="views,subscribersGained,averageViewPercentage", dimensions="video",
                              sort="-views", max_results=200)
        for row in a.get("rows") or []:
            subs[row[0]] = {"views": row[1], "subs": row[2], "retention": row[3]}
    except Exception as e:
        print("⚠️ ভিডিও-ভিত্তিক অ্যানালিটিক্স পাওয়া যায়নি:", e)
    agg = {}
    for r in runs:
        s = r.get("series")
        if not s or not (r.get("video_id") or r.get("fb_id") or r.get("ig_id")):
            continue
        st = subs.get(r.get("video_id"), {})
        g = agg.setdefault(s, {"n": 0, "subs": 0, "views": 0, "fb_plays": 0, "ig_views": 0})
        g["n"] += 1
        g["subs"] += st.get("subs", 0)
        g["views"] += st.get("views", r.get("views", 0) or 0)
        g["fb_plays"] += r.get("fb_plays", 0) or 0
        g["ig_views"] += r.get("ig_views", 0) or 0
    # কোন শুরু (হুক) আর কোন ধরন (আজকের ঘটনা / আজই কাজে লাগবে) দর্শক বেশি শেষ পর্যন্ত দেখছেন
    hooks, modes = [], {}
    for r in runs:
        st = subs.get(r.get("video_id"), {})
        if st.get("retention") is not None:
            r["retention"] = round(st["retention"], 1)
        if st.get("views", 0) >= 15 and st.get("retention") is not None:
            if r.get("hook"):
                hooks.append({"hook": r["hook"], "mode": r.get("mode", ""), "retention": st["retention"],
                              "views": st["views"]})
            m = modes.setdefault(r.get("mode") or "পুরোনো ধাঁচ", {"n": 0, "ret": 0.0, "views": 0})
            m["n"] += 1
            m["ret"] += st["retention"]
            m["views"] += st["views"]
    hooks.sort(key=lambda x: -x["retention"])
    # গত ৭ দিনের Short-এর হিসাব — রবিবারের বড় ভিডিও এর সেরাটার "পুরো গল্প" হয়
    week_ago = (datetime.now(IST) - timedelta(days=7)).strftime("%Y-%m-%d")
    shorts_week = []
    for r in runs:
        st = subs.get(r.get("video_id"), {})
        if r.get("kind") == "short" and r.get("video_id") and r.get("time", "") >= week_ago and r.get("topic"):
            shorts_week.append({"video_id": r["video_id"], "topic": r["topic"], "title": r.get("title", ""),
                                "mode": r.get("mode", ""), "series": r.get("series", ""),
                                "retention": st.get("retention"), "views": st.get("views", r.get("views", 0) or 0)})
    mode_scores = {k: {"n": v["n"], "retention_avg": round(v["ret"] / v["n"], 1), "views_avg": v["views"] // v["n"]}
                   for k, v in modes.items()}
    scores = {}
    for s, g in agg.items():
        n = max(1, g["n"])
        scores[s] = {"n": g["n"], "subs_avg": g["subs"] / n, "views_avg": g["views"] / n,
                     "fb_plays_avg": g["fb_plays"] / n, "ig_views_avg": g["ig_views"] / n,
                     "score": round((g["subs"] * 50 + g["views"] + (g["fb_plays"] + g["ig_views"]) * 0.5) / n, 1)}
    Path("state").mkdir(exist_ok=True)
    Path("state/insights.json").write_text(json.dumps(
        {"updated": datetime.now(IST).strftime("%Y-%m-%d %H:%M"), "series_scores": scores,
         "hooks": hooks[:10], "mode_scores": mode_scores, "shorts_week": shorts_week},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("🧠 সিরিজের ফলাফল:", json.dumps(scores, ensure_ascii=False))
    print("🧠 ধরন অনুযায়ী গড়ে কত % দেখেছে:", json.dumps(mode_scores, ensure_ascii=False))


def main():
    runs = load("state/videos.json", [])
    control = load("state/control.json", {"auto_upload": True})
    replied = load("state/replied.json", [])
    data = {"updated": datetime.now(IST).strftime("%Y-%m-%d %H:%M"),
            "auto_upload": control.get("auto_upload", True),
            "facebook": control.get("facebook", True),
            "instagram": control.get("instagram", True),
            "replied_comments": len(replied), "channel": None, "runs": runs[-200:],
            "yt_ok": True, "yt_error": ""}
    try:
        data["channel"] = youtube.my_channel()
        ids = [r["video_id"] for r in runs if r.get("video_id")]
        status = {}
        for k in range(0, len(ids), 50):
            j = youtube._check(youtube.requests.get(f"{youtube.API}/videos", headers=youtube._h(), timeout=30, params={
                "part": "status,statistics", "id": ",".join(ids[k:k + 50])}), "ভিডিও অবস্থা")
            for v in j.get("items", []):
                status[v["id"]] = v
        for r in data["runs"]:
            v = status.get(r.get("video_id"))
            if r.get("video_id") and not v:
                r["now"] = "YouTube-এ আর পাওয়া যাচ্ছে না (মুছে ফেলা/সরানো)"
                r["problem"] = True
                continue
            if not v:
                continue
            st, s = v.get("status", {}), v.get("statistics", {})
            r["privacy"] = st.get("privacyStatus", r.get("privacy"))
            r["views"] = int(s.get("viewCount", 0))
            r["likes"] = int(s.get("likeCount", 0))
            r["comments"] = int(s.get("commentCount", 0))
            up = st.get("uploadStatus")
            if up in ("rejected", "failed", "deleted"):
                r["now"] = f"YouTube বাতিল করেছে ({st.get('rejectionReason') or st.get('failureReason') or up})"
                r["problem"] = True
            elif r.get("asked_privacy") == "public" and r["privacy"] == "private":
                r["now"] = "Google Private-এ আটকে রেখেছে (Audit বাকি)"
                r["problem"] = True
            elif r["privacy"] == "public":
                r["now"] = "সবাই দেখতে পাচ্ছে (Public)"
            else:
                r["now"] = r["privacy"]
    except youtube.YTError as e:
        data["yt_ok"] = False
        data["yt_error"] = str(e)[:200]
    # Facebook-এর হিসাব (read_insights অনুমতি থাকলে plays/reach, না থাকলে likes/comments)
    try:
        import os
        if os.environ.get("FB_PAGE_TOKEN"):
            from studio import facebook
            pg = facebook.page()
            data["fb_page"] = {"name": pg.get("name"), "followers": pg.get("followers_count"),
                               "link": pg.get("link")}
            for r in data["runs"]:
                if r.get("fb_id"):
                    st = facebook.video_stats(r["fb_id"])
                    for k in ("plays", "reach", "likes", "comments", "shares"):
                        if k in st:
                            r["fb_" + k] = st[k]
                    if "_err" not in st and not st.get("_metrics"):
                        data["fb_insights_missing"] = True
    except Exception as e:
        data["fb_error"] = str(e)[:200]
    # Instagram-এর হিসাব
    try:
        import os
        if os.environ.get("FB_PAGE_TOKEN"):
            from studio import instagram
            ig = instagram.account()
            data["ig"] = {"username": ig.get("username"), "followers": ig.get("followers_count"),
                          "posts": ig.get("media_count")}
            for r in data["runs"]:
                if r.get("ig_id"):
                    st = instagram.media_stats(r["ig_id"])
                    for k in ("views", "reach", "likes", "comments", "shares", "saved"):
                        if k in st:
                            r["ig_" + k] = st[k]
    except Exception as e:
        data["ig_error"] = str(e)[:200]
    # Gemini-র আজকের ফ্রি সীমা (এজেন্টের নিজের গোনা)
    try:
        from studio import config, quota, tts
        names = {"gemini-3.1-flash-tts-preview": "Gemini 3.1", "gemini-2.5-flash-preview-tts": "Gemini 2.5 preview",
                 "gemini-2.5-flash-tts": "Gemini 2.5"}
        defaults = {}
        for i, m in enumerate(tts.TTS_MODELS):
            role = "প্রথম পছন্দ" if i == 0 else "ব্যাকআপ " + "০১২৩৪৫৬৭৮৯"[i]
            defaults[m] = (f"🎙️ কণ্ঠ · {names.get(m, m)} ({role})", 10)
        for i, m in enumerate(config.GEMINI_MODELS):
            role = "প্রথম পছন্দ" if i == 0 else "ব্যাকআপ " + "০১২৩৪৫৬৭৮৯"[i]
            defaults[m] = (f"✍️ স্ক্রিপ্ট/উত্তর · {m} ({role})", 20)
        data["quota"] = {"items": quota.summary(defaults), "reset_ist": quota.reset_ist(), "day": quota.pacific_day()}
    except Exception as e:
        data["quota_error"] = str(e)[:200]
    # সিরিজের ভিডিও Playlist-এ না উঠে থাকলে এখন তোলা (আগে কোনো কারণে ব্যর্থ হলে)
    try:
        if data.get("yt_ok"):
            pls = load("state/playlists.json", {})
            members = {}
            for r in data["runs"]:
                s, vid = r.get("series"), r.get("video_id")
                if not (s and vid and s in pls) or r.get("problem"):
                    continue
                if s not in members:
                    members[s] = youtube.playlist_video_ids(pls[s])
                if vid not in members[s]:
                    youtube.add_to_playlist(pls[s], vid)
                    members[s].add(vid)
                    print(f"📂 Playlist-এ তোলা হল: {r.get('title', vid)[:60]}")
    except Exception as e:
        print("⚠️ Playlist মেলানো গেল না:", e)
    learn(data["runs"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ নিয়ন্ত্রণ কেন্দ্রের তথ্য তৈরি:", len(data["runs"]), "টা রেকর্ড")


if __name__ == "__main__":
    main()
