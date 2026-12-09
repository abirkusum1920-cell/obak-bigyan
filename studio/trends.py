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
    "https://news.google.com/rss?hl=bn&gl=IN&ceid=IN:bn",
    "https://news.google.com/rss/search?q=West+Bengal+OR+Kolkata+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=weather+OR+cold+wave+OR+fog+OR+cyclone+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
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


LAST = {}  # শেষ বাছাইয়ের বিস্তারিত (mode, hook_idea, takeaway, trend) — স্ক্রিপ্ট-লেখক ব্যবহার করে


def season_bn(month):
    return {12: "শীত", 1: "শীত", 2: "শীতের শেষ/বসন্ত", 3: "গ্রীষ্মের শুরু", 4: "গ্রীষ্ম", 5: "গ্রীষ্ম/কালবৈশাখী",
            6: "বর্ষা", 7: "বর্ষা", 8: "বর্ষা", 9: "বর্ষা/পুজোর মরসুম", 10: "শরৎ/উৎসবের মরসুম",
            11: "হেমন্ত/শীতের শুরু"}[month]


def pick(kind, want_category, used, mode="news"):
    """বিষয় বাছে। mode = "news" (আজকের খবর/ঘটনার পেছনের বিজ্ঞান) বা "useful" (আজই কাজে লাগবে এমন
    রোজকার জীবনের বিজ্ঞান)। না পারলে None (তখন তালিকা থেকে নেওয়া হবে)।"""
    from datetime import datetime, timedelta, timezone
    LAST.clear()
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    hs = headlines()
    if mode == "news" and len(hs) < 5:
        mode = "useful"
    cat_desc = config.CATEGORIES.get(want_category, "AI বা মজার বিজ্ঞান")
    series_note = ""
    try:
        from .writer import series_hint
        names, note = series_hint(want_category)
        series_note = f"চ্যানেলের সিরিজগুলো (বেশি ফলোয়ার আনা আগে): {', '.join(names)}। {note} এমন বিষয় বাছো যা এর কোনো একটায় মানায়।"
    except Exception:
        pass
    length = '৩৫–৫৫ সেকেন্ডের Shorts' if kind == 'short' else '১০–১৫ মিনিটের বড় ভিডিও'
    if mode == "scientist":
        task = """ধরন: **বিজ্ঞানীদের অবাক কাহিনি** — পৃথিবীর যেকোনো দেশের একজন বিজ্ঞানী (ভারতীয়/বাঙালি বিজ্ঞানীরাও, যেমন
জগদীশচন্দ্র বসু, সত্যেন্দ্রনাথ বসু, মেঘনাদ সাহা, সি ভি রমন, রামানুজন, আর্যভট্ট, কালাম — আবার নিউটন, আইনস্টাইন,
মারি কুরি, টেসলা, গ্যালিলিও, ফ্যারাডে ইত্যাদি)। তাঁর জীবনের বা আবিষ্কারের একটা **অবাক, কম-জানা মুহূর্ত** বাছো
যা একটা ছোট গল্পে বলা যায়। আগে যাঁদের নিয়ে হয়ে গেছে তাঁদের বাদ দাও। আজকের তারিখে কারও জন্ম/মৃত্যু/আবিষ্কারের
বার্ষিকী থাকলে তাঁকে অগ্রাধিকার দাও (নিশ্চিত হলে তবেই)।"""
    elif mode == "myth":
        task = """ধরন: **পুরাণের কল্পনা, আজকের বিজ্ঞান** — ভারতীয় পুরাণ/মহাকাব্যের (রামায়ণ, মহাভারত, পুরাণ) একটা সুপরিচিত
বর্ণনা (যেমন পুষ্পক রথ, সঞ্জয়ের দিব্যদৃষ্টি, ব্রহ্মাস্ত্র, সুদর্শন চক্র, অদৃশ্য হওয়া, কুম্ভকর্ণের লম্বা ঘুম, অক্ষয় পাত্র)
বাছো, আর আজকের কোন প্রমাণিত বিজ্ঞান/প্রযুক্তি সেই কল্পনার কাছাকাছি কাজ সত্যি করেছে সেটা বলো।
খুব জরুরি: "প্রাচীনকালে সত্যিই এই প্রযুক্তি ছিল" এমন দাবি করবে না; কোনো ধর্ম বা বিশ্বাসকে ছোট/ঠাট্টা করবে না;
বিশ্বাস সত্যি-মিথ্যা বিচার করবে না। শুধু শ্রদ্ধার সঙ্গে: মানুষের কল্পনা কত আগে এগিয়ে ছিল, আর বিজ্ঞান কীভাবে
সেটা বাস্তব করল।"""
    elif mode == "wonder":
        part = ["প্রাণীর অদ্ভুত শরীর বা ক্ষমতা", "মহাকাশ ও মহাবিশ্বের রহস্য", "মানুষের শরীরের অবাক কাণ্ড",
                "ঘরে বসেই দেখা যায় এমন বিজ্ঞান (আগুন, বাতাসের চাপ, জল, আলো)", "গভীর সমুদ্র ও তার প্রাণী"][now.timetuple().tm_yday % 5]
        task = f"""আজকের ভাগ: **{part}** — এই ভাগ থেকেই বাছবে।
ধরন: **চিরকালের অবাক তথ্য** — খবর নয়, এমন একটা সত্যি যা শুনে মানুষ থমকে যায় আর বন্ধুকে বলে:
প্রাণীর অদ্ভুত শরীর/ক্ষমতা, মানুষের শরীরের অবাক কাণ্ড, প্রকৃতির চমক, মহাকাশের রহস্য, অবাক আবিষ্কার।
**একটাই** পরিষ্কার চমক (যেমন "অক্টোপাসের ৩টে হৃৎপিণ্ড আর নীল রক্ত"), যা দর্শকের চেনা জিনিসের সঙ্গে তুলনা করা যায়।
বিষয়ের নামেই চমকটা থাকবে। আজকের শিরোনাম লাগবে না।"""
    elif mode == "news":
        task = f"""ধরন: **আজকের খবর/ঘটনার পেছনের বিজ্ঞান**। নিচের শিরোনাম থেকে গত ২–৩ দিনের এমন একটা ঘটনা বাছো
যা নিয়ে পশ্চিমবঙ্গ/ভারতের সাধারণ মানুষ এখন কথা বলছে বা নিজে টের পাচ্ছেন (যেমন হঠাৎ ঠান্ডা/কুয়াশা, ঝড়, কোনো
ভাইরাল ঘটনা, খেলা, মহাকাশ অভিযান, নতুন প্রযুক্তি), আর তার পেছনের অবাক করা বিজ্ঞানটা বলো।
বিষয়ের নামেই ঘটনাটা বোঝা যাবে।"""
    else:
        task = f"""ধরন: **আজই কাজে লাগবে** — রোজকার জীবনের এমন একটা জিনিস (রান্নাঘর, ফোন, ঘর, আবহাওয়া, রাস্তা,
অভ্যাস, শরীরের সাধারণ কাণ্ড, {('AI/প্রযুক্তি ব্যবহারের ফাঁদ ও কৌশল' if want_category in ('ai', 'future') else 'প্রকৃতি')})
যা দর্শক আজই নিজের চোখে দেখবেন বা কাজে লাগাবেন, আর যার পেছনে একটা অবাক করা বিজ্ঞান আছে। এখনকার ঋতু ({season_bn(now.month)})
আর সময়ের সঙ্গে মানানসই হলে ভালো। শেষে দর্শক একটা নিরাপদ, কাজের টিপ পাবেন (চিকিৎসা-পরামর্শ নয়)।
শিরোনামগুলো শুধু আজকের পরিবেশ বোঝার জন্য।"""
    prompt = f"""তুমি "অবাক বিজ্ঞান" বাংলা YouTube/Instagram চ্যানেলের কনটেন্ট-প্ল্যানার। আজ {now:%d %B %Y} (ভারতীয় সময়)।
লক্ষ্য: এমন বিষয় যা দেখে মানুষ স্ক্রল থামাবে, শেষ পর্যন্ত দেখবে, আর বন্ধুকে পাঠাবে — কিন্তু একদম বিজ্ঞানসম্মত।
বিভাগ: "{cat_desc}" · ভিডিও: {length}
{task}

এখনকার শিরোনাম:
{json.dumps(hs, ensure_ascii=False)}

আগে যে বিষয়গুলো হয়ে গেছে (এগুলো বা এর খুব কাছাকাছি বাছবে না):
{json.dumps(used[-40:], ensure_ascii=False)}
{series_note}
নিয়ম: রাজনীতি, {'ধর্মীয় তর্ক' if mode == 'myth' else 'ধর্ম'}, দুর্ঘটনা/মৃত্যু/অপরাধ, গুজব, চিকিৎসা-পরামর্শ, শেয়ার-বাজার — বাদ। পেছনের বিজ্ঞান নির্ভরযোগ্য সূত্রে
যাচাই করা যায় এমন হতে হবে। কিছুই মানানসই না হলে "topic" খালি রাখবে।
শুধু JSON: {{"topic": "বাংলায় বিষয় (এক লাইনে, কৌতূহল জাগানো)", "mode": "{mode}",
"hook_idea": "প্রথম ২ সেকেন্ডে দর্শককে সরাসরি বলার মতো চমকে দেওয়া এক লাইন (আপনি… দিয়ে হলে ভালো)",
"mystery": "যে প্রশ্নের উত্তর একদম শেষে দেওয়া হবে", "takeaway": "দর্শক আজ কী নতুন জানবেন/করবেন (এক লাইন)",
"why": "কেন এখন চলবে", "trend": "কোন শিরোনাম থেকে (না হলে খালি)"}}"""
    try:
        text, _ = generate(prompt, json_mode=True, temperature=0.8)
        out = parse_json(text)
        t = (out.get("topic") or "").strip()
        if t:
            out["mode"] = mode
            LAST.update(out)
            label = {"wonder": "অবাক তথ্য", "news": "আজকের ঘটনা", "useful": "আজই কাজে লাগবে", "scientist": "বিজ্ঞানীদের কাহিনি",
                     "myth": "পুরাণের কল্পনা ও বিজ্ঞান"}.get(mode, mode)
            print(f"  [ট্রেন্ড] ({label}) বাছা হলো: {t}  "
                  f"(কারণ: {out.get('why', '')[:120]})")
            return t
    except Exception as e:
        print(f"  [ট্রেন্ড] বাছাই ব্যর্থ: {e}")
    return None
