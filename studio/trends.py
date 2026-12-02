"""ট্রেন্ড দেখে বিষয় বাছাই — Google Trends (ভারত) আর Google News থেকে এখন কী চলছে।"""
import json
import re
import xml.etree.ElementTree as ET

import requests

from . import config
from .gemini import generate, parse_json

UA = {"User-Agent": "Mozilla/5.0 (obak-bigyan-studio)"}
FEEDS = [
    "https://trends.google.com/trending/rss?geo=IN",
    "https://news.google.com/rss/search?q=science+discovery+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=artificial+intelligence+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=NASA+OR+ISRO+OR+space+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=%E0%A6%AC%E0%A6%BF%E0%A6%9C%E0%A7%8D%E0%A6%9E%E0%A6%BE%E0%A6%A8+when:7d&hl=bn&gl=IN&ceid=IN:bn",
]


def headlines(limit=60):
    out = []
    for url in FEEDS:
        try:
            r = requests.get(url, headers=UA, timeout=20)
            root = ET.fromstring(r.content)
            for it in root.iter("item"):
                t = (it.findtext("title") or "").strip()
                if t:
                    out.append(re.sub(r"\s+-\s+[^-]+$", "", t))  # শেষে খবরের কাগজের নাম বাদ
        except Exception as e:
            print(f"  [ট্রেন্ড] {url[:50]}... পাওয়া গেল না: {e}")
    seen, uniq = set(), []
    for t in out:
        if t.lower() not in seen:
            seen.add(t.lower())
            uniq.append(t)
    return uniq[:limit]


def pick(kind, want_category, used):
    """ট্রেন্ড থেকে একটা বিষয় বাছে। না পারলে None (তখন তালিকা থেকে নেওয়া হবে)।"""
    hs = headlines()
    if len(hs) < 5:
        return None
    cat_desc = config.CATEGORIES.get(want_category, "AI বা মজার বিজ্ঞান")
    series_note = ""
    try:
        from .writer import series_hint
        names, note = series_hint(want_category)
        series_note = f"চ্যানেলের সিরিজগুলো (বেশি ফলোয়ার আনা আগে): {', '.join(names)}। {note} এমন বিষয় বাছো যা এর কোনো একটায় মানায়।"
    except Exception:
        pass
    prompt = f"""তুমি "অবাক বিজ্ঞান" বাংলা YouTube চ্যানেলের কনটেন্ট-প্ল্যানার। চ্যানেলের লক্ষ্য: মজার, অবাক করা, কিন্তু
একদম বিজ্ঞানসম্মত তথ্য দিয়ে দর্শক বাড়ানো। এখন ভারতে আর বিশ্বে যা চলছে তার শিরোনাম:
{json.dumps(hs, ensure_ascii=False)}

আগে যে বিষয়গুলো হয়ে গেছে (এগুলো বা এর খুব কাছাকাছি বাছবে না):
{json.dumps(used[-40:], ensure_ascii=False)}

কাজ: এই ট্রেন্ড থেকে অনুপ্রাণিত হয়ে "{cat_desc}" বিভাগে একটা {'৩০–৬০ সেকেন্ডের Shorts' if kind == 'short' else '৫–১০ মিনিটের বড় ভিডিও'}-এর
বিষয় বাছো, যেটা এখন মানুষ খুঁজছে বা জানতে চাইবে, আর যার পেছনের বিজ্ঞান নির্ভরযোগ্য সূত্রে যাচাই করা যায়।
{series_note}
নিয়ম: রাজনীতি, ধর্ম, দুর্ঘটনা/মৃত্যু, গুজব, স্বাস্থ্য-চিকিৎসার পরামর্শ, শেয়ার-বাজার — এগুলো বাদ। শুধু খবর নয়, খবরের
পেছনের "অবাক করা বিজ্ঞান" বলবে। কোনো ট্রেন্ড মানানসই না হলে "topic" খালি রাখবে।
শুধু JSON: {{"topic": "বাংলায় বিষয় (আকর্ষণীয়, এক লাইনে)", "why": "কেন এখন চলবে", "trend": "কোন শিরোনাম থেকে"}}"""
    try:
        text, _ = generate(prompt, json_mode=True, temperature=0.7)
        out = parse_json(text)
        t = (out.get("topic") or "").strip()
        if t:
            print(f"  [ট্রেন্ড] বাছা হলো: {t}  (কারণ: {out.get('why', '')[:120]})")
            return t
    except Exception as e:
        print(f"  [ট্রেন্ড] বাছাই ব্যর্থ: {e}")
    return None
