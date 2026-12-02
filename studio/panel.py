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


def main():
    runs = load("state/videos.json", [])
    control = load("state/control.json", {"auto_upload": True})
    replied = load("state/replied.json", [])
    data = {"updated": datetime.now(IST).strftime("%Y-%m-%d %H:%M"),
            "auto_upload": control.get("auto_upload", True),
            "facebook": control.get("facebook", True),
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
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ নিয়ন্ত্রণ কেন্দ্রের তথ্য তৈরি:", len(data["runs"]), "টা রেকর্ড")


if __name__ == "__main__":
    main()
