"""প্রতিটা ভিডিও-রানের ফলাফল state/videos.json-এ লিখে রাখে (নিয়ন্ত্রণ কেন্দ্রের জন্য)।

ব্যবহার (workflow-এর শেষ ধাপে, সবসময় চলে):
  python -m studio.runlog --status success|failure --log run.log
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE = Path("state/videos.json")
IST = timezone(timedelta(hours=5, minutes=30))

# ব্যর্থতার কারণ সহজ বাংলায়
REASONS = [
    ("exceeded your current quota", "Gemini-এর আজকের বিনামূল্যের সীমা শেষ"),
    ("RESOURCE_EXHAUSTED", "Gemini-এর আজকের বিনামূল্যের সীমা শেষ"),
    ("quotaExceeded", "YouTube-এর আজকের আপলোড সীমা শেষ"),
    ("uploadLimitExceeded", "YouTube-এর আজকের আপলোড সীমা শেষ"),
    ("invalid_grant", "YouTube-এর অনুমতি বাতিল হয়ে গেছে — নতুন চাবি লাগবে"),
    ("টোকেন পাওয়া যায়নি", "YouTube-এর অনুমতি সমস্যা — নতুন চাবি লাগতে পারে"),
    ("আপলোড", "YouTube-এ আপলোড ব্যর্থ"),
    ("high demand", "Gemini সার্ভারে খুব ভিড় ছিল"),
    ("GEMINI_API_KEY", "Gemini চাবি পাওয়া যায়নি"),
    ("ffmpeg", "ভিডিও জোড়া লাগাতে সমস্যা (ffmpeg)"),
    ("Timeout", "ইন্টারনেট/সার্ভার সাড়া দেয়নি"),
]


def load():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save(items):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(items[-500:], ensure_ascii=False, indent=1), encoding="utf-8")


def reason_from(log_text):
    tail = log_text[-6000:]
    # কোডের ভুলে থামলে (Traceback) সেটাই আসল কারণ — আগের কোনো সাময়িক Gemini সতর্কবার্তা নয়
    if "Traceback (most recent call last)" in tail:
        last = [l.strip() for l in tail.split("Traceback (most recent call last)")[-1].splitlines() if l.strip()]
        err = next((l for l in reversed(last) if "Error" in l or "Exception" in l), last[-1] if last else "")
        if "ভিড়" in err or "HTTP 503" in err or "high demand" in err:
            return "Google সার্ভারে খুব ভিড় ছিল"
        if "RESOURCE_EXHAUSTED" in err or "HTTP 429" in err:
            return "Gemini-এর আজকের বিনামূল্যের সীমা শেষ"
        if "সব মডেল ব্যর্থ" in err:
            return "Gemini সাড়া দেয়নি: " + err[:160]
        return "কোডে সমস্যা: " + err[:160]
    for needle, bn in REASONS:
        if needle in tail:
            return bn
    lines = [l.strip() for l in tail.splitlines() if l.strip()]
    return ("অজানা সমস্যা: " + lines[-1][:160]) if lines else "অজানা সমস্যা"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", default="failure")
    ap.add_argument("--log", default="run.log")
    a = ap.parse_args()

    out = sorted(Path("out").glob("*/info.json")) if Path("out").exists() else []
    info = json.loads(out[-1].read_text(encoding="utf-8")) if out else {}
    d = out[-1].parent if out else None
    yt = {}
    if d and (d / "youtube.json").exists():
        yt = json.loads((d / "youtube.json").read_text(encoding="utf-8"))
    fb = {}
    if d and (d / "facebook.json").exists():
        fb = json.loads((d / "facebook.json").read_text(encoding="utf-8"))
    ig = {}
    if d and (d / "instagram.json").exists():
        ig = json.loads((d / "instagram.json").read_text(encoding="utf-8"))
    ig_log = Path("ig.log").read_text(encoding="utf-8", errors="ignore") if Path("ig.log").exists() else ""
    fb_log = Path("fb.log").read_text(encoding="utf-8", errors="ignore") if Path("fb.log").exists() else ""
    log_text = Path(a.log).read_text(encoding="utf-8", errors="ignore") if Path(a.log).exists() else ""

    rec = {
        "time": datetime.now(IST).strftime("%Y-%m-%d %H:%M"),
        "trigger": "নিজে থেকে" if (os.environ.get("GITHUB_EVENT_NAME") == "schedule"
                                   or os.environ.get("IN_TRIGGER") == "auto") else "হাতে চালানো",
        "kind": info.get("kind") or os.environ.get("RUN_KIND", "short"),
        "title": info.get("title", ""),
        "series": info.get("series", ""),
        "episode": info.get("episode"),
        "topic": info.get("topic", ""),
        "seconds": info.get("seconds"),
        "release": os.environ.get("RELEASE_TAG", ""),
        "run_url": f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}",
        "video_id": yt.get("video_id", ""),
        "asked_privacy": yt.get("asked_privacy", ""),
        "privacy": yt.get("actual_privacy", ""),
        "upload_paused": bool(os.environ.get("UPLOAD_PAUSED") == "1"),
        "fb_id": fb.get("video_id", ""),
        "fb_url": fb.get("permalink") or fb.get("url", ""),
        "voice": info.get("voice_used", ""),
        "mode": info.get("mode", ""),
        "hook": info.get("hook", ""),
        "ig_id": ig.get("media_id", ""),
        "ig_url": ig.get("url", "") if ig.get("media_id") else "",
    }
    if info and not ig.get("media_id"):
        if ig.get("skipped"):
            rec["ig_note"] = ig["skipped"]
        elif os.environ.get("IG_PAUSED") == "1":
            rec["ig_note"] = "Instagram পোস্ট বন্ধ ছিল"
        elif "❌" in ig_log:
            rec["ig_note"] = "Instagram-এ পোস্ট হয়নি: " + ig_log.split("❌", 1)[1].strip()[:160]
    if info and not fb.get("video_id"):
        if os.environ.get("FB_PAUSED") == "1":
            rec["fb_note"] = "Facebook পোস্ট বন্ধ ছিল"
        elif "❌" in fb_log:
            rec["fb_note"] = "Facebook-এ পোস্ট হয়নি: " + fb_log.split("❌", 1)[1].strip()[:160]
    if not info:
        rec["stage"] = "তৈরি ব্যর্থ"
    elif yt.get("video_id"):
        rec["stage"] = "আপলোড হয়েছে"
    elif rec["upload_paused"]:
        rec["stage"] = "তৈরি হয়েছে (অটো পোস্ট বন্ধ ছিল)"
    elif a.status == "success":
        rec["stage"] = "তৈরি হয়েছে"
    else:
        rec["stage"] = "আপলোড ব্যর্থ"
    if a.status != "success" or rec["stage"] in ("তৈরি ব্যর্থ", "আপলোড ব্যর্থ"):
        rec["error"] = reason_from(log_text)
    items = load()
    items.append(rec)
    save(items)
    print(json.dumps(rec, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
