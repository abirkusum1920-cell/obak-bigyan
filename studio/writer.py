"""গবেষণা → স্ক্রিপ্ট → তথ্য যাচাই।"""
import json
import re

from . import config
from .gemini import generate, parse_json


WIKI_UA = {"User-Agent": "obak-bigyan-studio/1.0 (https://github.com/abirkusum1920-cell/obak-bigyan)"}


def wikipedia(terms, lang="en", per_term=2, chars=5000):
    """Wikipedia থেকে প্রাসঙ্গিক লেখা আর লিংক — বিনা চাবিতে, নির্ভরযোগ্য সূত্র।"""
    import requests
    api = f"https://{lang}.wikipedia.org/w/api.php"
    texts, sources, seen = [], [], set()
    for term in terms:
        try:
            r = requests.get(api, headers=WIKI_UA, timeout=30, params={
                "action": "query", "list": "search", "srsearch": term, "srlimit": per_term, "format": "json"})
            titles = [x["title"] for x in r.json().get("query", {}).get("search", []) if x["title"] not in seen]
            if not titles:
                continue
            r = requests.get(api, headers=WIKI_UA, timeout=30, params={
                "action": "query", "prop": "extracts", "explaintext": 1, "exchars": chars,
                "titles": "|".join(titles), "format": "json"})
            for pg in r.json().get("query", {}).get("pages", {}).values():
                t, ex = pg.get("title"), (pg.get("extract") or "").strip()
                if t and ex and t not in seen:
                    seen.add(t)
                    texts.append(f"### {t}\n{ex}")
                    sources.append((f"Wikipedia — {t}", f"https://{lang}.wikipedia.org/wiki/" + t.replace(" ", "_")))
        except Exception as e:
            print(f"  [Wikipedia] '{term}' ব্যর্থ: {e}")
    return "\n\n".join(texts), sources


def research(topic, category, context="", mode=""):
    if mode == "myth":
        context = ""
    ctx = ""
    if mode == "myth":
        ctx += ("\nএটা 'পুরাণের কল্পনা ও আজকের বিজ্ঞান' ভিডিও: পুরাণের বর্ণনাটা কোন গ্রন্থে কীভাবে আছে (সংক্ষেপে, নির্ভুল) আর "
                "আজকের প্রমাণিত বিজ্ঞান/প্রযুক্তি — দুটো আলাদা অংশে লিখবে। প্রাচীন প্রযুক্তির দাবিকে প্রমাণ বলে ধরবে না।")
    if context:
        ctx += (f"\nএই বিষয়টা এসেছে সাম্প্রতিক এই খবর থেকে: \"{context}\" — খবরের মূল তথ্যটা (কী, কোথায়, কবে) সঠিক কি না "
                f"যাচাই করে আলাদা করে লিখবে, তারপর তার পেছনের বিজ্ঞান।")
    prompt = f"""তুমি একজন সতর্ক বিজ্ঞান-গবেষক। বিষয়: "{topic}" (বিভাগ: {config.CATEGORIES.get(category, category)})।{ctx}
অগ্রাধিকার দেওয়া উৎস: {config.TRUSTED_SOURCES}।

লিখবে (বাংলায়, সংক্ষেপে, বুলেট আকারে):
1. প্রমাণিত মূল তথ্য (৮–১৫টা), সংখ্যা/সাল/নাম থাকলে নির্ভুলভাবে।
2. সবচেয়ে চমকপ্রদ ৩টা তথ্য, যা সাধারণ মানুষ জানে না।
3. কোন অংশ এখনো অনুমান/বিতর্কিত — আলাদা করে লেখো।
4. প্রচলিত ভুল ধারণা থাকলে সেটা আর তার সঠিক ব্যাখ্যা।
বানিয়ে কিছু লিখবে না। নিশ্চিত না হলে "অনিশ্চিত" লিখবে।"""
    sources = []
    # ক) Google Search দিয়ে (ফ্রি সীমা থাকলে)
    try:
        notes, sources = generate(prompt, search=True, temperature=0.3)
        if sources:
            print(f"  [গবেষণা] Google Search থেকে {len(sources)}টা উৎস")
    except Exception as e:
        notes = ""
        print(f"  [গবেষণা] Google Search এখন পাওয়া গেল না — Wikipedia ব্যবহার করছি")
    # খ) Wikipedia (সবসময় — উৎস নিশ্চিত করতে)
    try:
        q, _ = generate(f'বিষয়: "{topic}"। এই বিষয়ের মূল তথ্য যে ইংরেজি Wikipedia প্রবন্ধগুলোতে আছে, তাদের '
                        '**সঠিক নাম** ৩–৪টা দাও — নির্দিষ্ট জিনিস/আবিষ্কার/গবেষণা/প্রক্রিয়ার নাম (যেমন "GraphCast", '
                        '"Numerical weather prediction", "Dry skin"), সাধারণ শব্দ নয় (যেমন "Analytics", "Future" নয়)। '
                        'শুধু JSON: {"terms": ["...", "..."]}', json_mode=True, temperature=0.2)
        terms = parse_json(q).get("terms", [])[:4]
    except Exception:
        terms = []
    wtext, wsrc = wikipedia(terms or [topic])
    print(f"  [গবেষণা] Wikipedia থেকে {len(wsrc)}টা প্রবন্ধ")
    if wtext:
        base = notes or "(Google Search পাওয়া যায়নি)"
        notes2, _ = generate(prompt + f"""

নিচে আগের গবেষণা-নোট আর Wikipedia-র লেখা দেওয়া হলো। দুটো মিলিয়ে একটা চূড়ান্ত নোট লেখো।
Wikipedia-র সঙ্গে না মিললে সেই তথ্য "অনিশ্চিত" চিহ্ন দেবে।
--- আগের নোট ---
{base}
--- Wikipedia ---
{wtext[:14000]}""", temperature=0.3)
        notes = notes2
        sources += wsrc
    if not notes:
        notes, _ = generate(prompt, temperature=0.3)
    seen, uniq = set(), []
    for t, u in sources:
        if u not in seen:
            seen.add(u)
            uniq.append((t, u))
    return notes, uniq


SCRIPT_SCHEMA = """{
  "title": "ভিডিওর ভেতরের শিরোনাম (বাংলা, ছোট)",
  "scenes": [
    {
      "narration": "এই দৃশ্যে কণ্ঠে যা বলা হবে (স্বাভাবিক কথ্য বাংলা, ১–৩টা ছোট বাক্য)",
      "on_screen": "পর্দার ওপরে বড় করে লেখা ২–৫ শব্দ (বাংলা)",
      "visual": "stock_video | stock_photo | ai_image | fact_card",
      "card": "শুধু visual = fact_card হলে: {\"big\": \"বড় করে ১–৪ শব্দ/সংখ্যা (যেমন ৩টে হৃৎপিণ্ড)\", \"line\": \"নিচে ছোট এক লাইন (≤৮ শব্দ)\"} অথবা তুলনা হলে {\"left\": \"লাল\", \"left_label\": \"মানুষের রক্ত\", \"right\": \"নীল\", \"right_label\": \"অক্টোপাসের রক্ত\"}",
      "search_en": "স্টক ফুটেজ খোঁজার ইংরেজি কিওয়ার্ড, ২–৪ শব্দ, বাস্তব দৃশ্য (যেমন: octopus underwater)",
      "image_prompt_en": "photorealistic ইংরেজি ছবির বর্ণনা, cinematic lighting, high detail, no text",
      "label": "দৃশ্যটা AI-চিত্র বা সিমুলেশন হলে 'AI চিত্র' বা 'সিমুলেশন', নইলে খালি",
      "mood": "এই দৃশ্যের ব্যাকগ্রাউন্ড মিউজিকের মেজাজ — শুধু একটা: mystery (রহস্য/টানটান প্রশ্ন), wonder (বিস্ময়/মহাকাশ/সৌন্দর্য), epic (জোরালো চমক/বিশাল তথ্য), fun (মজার/হালকা), calm (শেষে অনুপ্রেরণা/উপসংহার)"
    }
  ],
  "end_question": "শেষে দর্শকের জন্য কমেন্ট টানার প্রশ্ন (বাংলা)",
  "series": "নিচে দেওয়া সিরিজ-তালিকা থেকে এই ভিডিওর সঙ্গে সবচেয়ে মানানসই একটা নাম, হুবহু",
  "next_topic": "এই সিরিজের পরের পর্বের বিষয় — এক লাইনে, যেটা সত্যিই পরে বানানো হবে (খবর নয়, যেকোনো দিন বানানো যায় এমন বিষয়)",
  "next_tease": "পরের পর্বের লোভনীয় ইঙ্গিত, 'পরের পর্বে …' বাক্যের বাকি অংশ হিসেবে (যেমন: 'কোন প্রাণী ঘুমিয়েও সাঁতার কাটে') — ৬ শব্দের মধ্যে",
  "title_options": ["৩টে আলাদা ধরনের টাইটেল: (ক) প্রশ্ন, (খ) চমকে দেওয়া সংখ্যা/তথ্য, (গ) 'আপনি জানতেন না' ধাঁচের"],
  "thumbnail_text": "থাম্বনেইলের ২–৪ শব্দের বড় লেখা (বাংলা) — সবচেয়ে কৌতূহল জাগানো",
  "seo": {
    "title": "YouTube টাইটেল (বাংলা, আকর্ষণীয়, ৭০ অক্ষরের মধ্যে, সত্যি)",
    "description": "SEO বর্ণনা (বাংলা, ৩–৬ লাইন)",
    "hashtags": ["#অবাকবিজ্ঞান", "..."],
    "keywords": ["...", "..."],
    "pinned_comment": "পিন করার মতো কমেন্ট (বাংলা)"
  },
  "facts_used": ["স্ক্রিপ্টে ব্যবহৃত প্রতিটা তথ্য এক লাইনে"]
}"""


def lessons(kind):
    """মালিকের শেখানো পাঠ (knowledge/lessons.md) — Short হলে সব নিয়ম, বড় ভিডিওতে [Short] লেখা নিয়ম বাদ"""
    try:
        txt = (config.ROOT / "knowledge" / "lessons.md").read_text(encoding="utf-8")
    except Exception:
        return ""
    out, skip = [], False
    for line in txt.splitlines():
        if line.startswith("#"):
            skip = False
            continue
        if (kind != "short" and re.match(r"\s*\d+\.\s*\[Short\]", line)) or \
                (kind == "short" and re.match(r"\s*\d+\.\s*\[বড়\]", line)):
            skip = True
            continue
        if skip and line.startswith("   "):
            continue
        skip = False
        out.append(line)
    body = "\n".join(out).strip()
    return f"\n--- মালিকের শেখানো পাঠ (অবশ্যই মেনে চলবে; অন্য নিয়মের সঙ্গে না মিললে এটাই আগে) ---\n{body}\n--- পাঠ শেষ ---\n" if body else ""


def series_hint(category):
    """কোন সিরিজে সবচেয়ে বেশি নতুন ফলোয়ার এসেছে (state/insights.json থেকে) — সেই ক্রমে সাজানো তালিকা।"""
    names = list(config.SERIES.get(category, config.SERIES["science"]))
    try:
        sc = json.load(open("state/insights.json", encoding="utf-8")).get("series_scores", {})
        names.sort(key=lambda n: -sc.get(n, {}).get("score", 0))
        best = [f"{n} (গড়ে {sc[n]['subs_avg']:.1f} নতুন সাবস্ক্রাইবার)" for n in names if n in sc][:2]
        return names, ("এখন পর্যন্ত সবচেয়ে বেশি ফলোয়ার এনেছে: " + ", ".join(best)) if best else ""
    except Exception:
        return names, ""


def recent_hooks(n=10):
    """আগের ভিডিওগুলোর শুরুর লেখা — নতুন ভিডিও যেন এগুলোর মতো করে শুরু না হয়"""
    try:
        v = json.load(open(config.ROOT / "state" / "videos.json", encoding="utf-8"))
    except Exception:
        return []
    return [x["hook"] for x in v[::-1] if x.get("hook")][:n]


def best_hooks(n=4):
    """আগের ভিডিওগুলোর মধ্যে যেগুলো দর্শক সবচেয়ে বেশি শতাংশ দেখেছেন, তাদের শুরুর লেখা (state/insights.json)"""
    try:
        h = json.load(open("state/insights.json", encoding="utf-8")).get("hooks", [])
        return [x for x in h if x.get("retention")][:n]
    except Exception:
        return []


ACTS = {
    # প্রতিটা ধাঁচের ৪ ধাপের গল্প: (গল্প দিয়ে শুরু, আসল বিজ্ঞান, তুলনা/মিল, শেষ বার্তা)
    "myth": ("পুরাণের কাহিনি — গল্পের মতো, দৃশ্য এঁকে (কে, কেন, কী ঘটতে চলেছে, কী সতর্কবাণী) — কোন গ্রন্থের তা বলবে",
             "\"হাজার হাজার বছর পর…\" — আজকের বিজ্ঞানের আসল, প্রমাণিত গল্প: কোন বিজ্ঞানী, কোন সাল, কী আবিষ্কার, কী ঘটল। "
             "এই অংশটাই প্রধান ও সবচেয়ে বিস্তারিত — কারণ এটা প্রমাণিত সত্য",
             "পাশাপাশি তুলনা: কোথায় আশ্চর্য মিল, আর মূল পার্থক্য — একটা মহাকাব্যের কল্পনা, অন্যটা প্রমাণিত বিজ্ঞান",
             "বার্তা: কল্পনা না থাকলে বাস্তব জন্মায় না — মানুষ যা আগে কল্পনা করেছে, বিজ্ঞান একদিন তাকে সত্যি করেছে; "
             "সঙ্গে দায়িত্বের কথা"),
    "scientist": ("বিজ্ঞানীর জীবনের নাটকীয় মুহূর্ত — নাম না বলে (\"এক তরুণ…\"), গল্পের মতো দৃশ্য এঁকে",
                  "তিনি আসলে কী আবিষ্কার করলেন, কীভাবে, কোন বাধা পেরিয়ে — নির্ভুল সাল ও তথ্য",
                  "সেই আবিষ্কার আজ আপনার জীবনে কোথায় কোথায় কাজ করছে (ফোন, আলো, চিকিৎসা…)",
                  "নাম প্রকাশ + তাঁর জীবন থেকে একটা অনুপ্রেরণার বার্তা"),
    "news": ("আজকের ঘটনাটা — দর্শক যা দেখছেন/শুনছেন, ছোট দৃশ্য এঁকে",
             "তার পেছনের প্রমাণিত বিজ্ঞান, ধাপে ধাপে",
             "আগে কখনো এমন হয়েছে কি? বা আমাদের রোজকার কোন জিনিসের সঙ্গে এর মিল",
             "আপনার জীবনে এর মানে / কী মনে রাখবেন"),
    "wonder": ("সবচেয়ে অবাক করা তথ্যটা সরাসরি (প্রাণী, শরীর, প্রকৃতি, মহাকাশের এমন সত্যি যা শুনে মানুষ থমকে যায়)",
               "কেন বা কীভাবে এমন হয় — প্রমাণিত বিজ্ঞান, সহজ উদাহরণে",
               "দর্শকের নিজের সঙ্গে এক লাইনের তুলনা (যেমন \"আমাদের রক্ত লাল, ওদের নীল\")",
               "আরেকটা ছোট চমক বা মনে রাখার মতো এক লাইন"),
    "useful": ("দর্শকের রোজকার একটা চেনা মুহূর্ত — ছোট গল্পের মতো (\"সকালে উঠে আপনি…\")",
               "তার পেছনের অবাক করা বিজ্ঞান, ধাপে ধাপে",
               "অন্য কোথায় একই বিজ্ঞান কাজ করে (একটা চমকপ্রদ মিল)",
               "আজ থেকেই করতে পারেন এমন নিরাপদ একটা কাজের টিপ (চিকিৎসা-পরামর্শ নয়)"),
}


def mode_note(brief):
    mode = (brief or {}).get("mode", "")
    m = ""
    if mode == "myth":
        m = ("শ্রদ্ধার সঙ্গে বলবে। স্পষ্ট বলবে কোনটা পুরাণের বর্ণনা আর কোনটা প্রমাণিত বিজ্ঞান। \"প্রাচীনকালে এই প্রযুক্তি "
             "ছিল\" দাবি করবে না, ঠাট্টা বা বিশ্বাসের বিচার করবে না। দৃশ্যে (visual/ai_prompt/search_en) UFO, এলিয়েন, "
             "\"প্রাচীন মহাকাশচারী\" বা পিরামিডের রহস্য ধরনের ছবি একদম নয় — মন্দির-শিল্প, পুঁথি, প্রাচীন ভারতীয় চিত্রকলা, "
             "আকাশ, আজকের বিমান/রকেট/বিজ্ঞানাগার/ইতিহাসের ছবি।")
    if any(w in ((brief or {}).get("topic", "") + str(brief)) for w in ("বোম", "অস্ত্র", "পরমাণু", "বিস্ফোরক")):
        m += (" অস্ত্র নিয়ে হলে: তৈরির কোনো কারিগরি খুঁটিনাটি (নকশা, উপাদানের পরিমাণ, পদ্ধতি) একদম বলবে না — শুধু "
              "সাধারণ বিজ্ঞান (যেমন E=mc², পরমাণু ভাঙার ধারণা সহজ উদাহরণে), ইতিহাস, মানুষের ওপর ভয়াবহ প্রভাব, আর "
              "শান্তিপূর্ণ ব্যবহার (বিদ্যুৎ, চিকিৎসা)। সুর হবে শান্তি ও দায়িত্বের।")
    return m.strip()


def story_rules(brief, kind):
    """গল্পের ৪ ধাপের কাঠামো — Short-এ ছোট করে, বড় ভিডিওতে বিস্তারে"""
    mode = (brief or {}).get("mode", "") or "useful"
    a = ACTS.get(mode, ACTS["useful"])
    if kind == "short":
        t = ("প্রথম বাক্যেই (১–২ সেকেন্ড) সবচেয়ে অবাক তথ্য/প্রশ্ন — মোট ৫–৮ সেকেন্ড (১–২টা দৃশ্য)",
             "১২–২০ সেকেন্ড (২টা দৃশ্য)", "৪–৭ সেকেন্ড (১টা দৃশ্য)",
             "৩–৬ সেকেন্ড (শেষ দৃশ্য)")
    else:
        t = ("প্রায় ২–৩ মিনিট (৭–১০টা দৃশ্য)", "প্রায় ৫–৭ মিনিট (১৫–২০টা দৃশ্য) — সবচেয়ে বড় অংশ",
             "প্রায় ২–৩ মিনিট (৬–৮টা দৃশ্য)", "প্রায় ১ মিনিট (৩–৪টা দৃশ্য)")
    extra = ""
    if brief and brief.get("hook_idea"):
        extra = (f"\nপরিকল্পনাকারীর ভাবনা (মানানসই হলে ব্যবহার করবে): হুক: \"{brief.get('hook_idea', '')}\" · "
                 f"রহস্য: \"{brief.get('mystery', '')}\" · দর্শক যা নিয়ে যাবেন: \"{brief.get('takeaway', '')}\"")
    hooks = best_hooks() if kind == "short" else []
    hk = ""
    if hooks:
        hk = "\nআগের যে শুরুগুলো দর্শক সবচেয়ে বেশি শেষ পর্যন্ত দেখেছেন (ধাঁচ থেকে শেখো, নকল নয়): " + \
             "; ".join(f"\"{x['hook']}\" ({x['retention']:.0f}% দেখেছে)" for x in hooks)
    note = mode_note(brief)
    rh = recent_hooks()
    if rh:
        hk += ("\nআগের ভিডিওগুলো যেভাবে শুরু হয়েছিল (এগুলোর মতো একই শব্দ বা একই ধাঁচে শুরু করবে না — প্রশ্ন, অবাক সংখ্যা, "
               "\"আপনি কি…\", সরাসরি দাবি — পালা করে বদলাবে; \"জানেন কি\" দিয়ে প্রতিবার নয়): " + " | ".join(rh))
    return f"""
গল্প বলার নিয়ম (সবচেয়ে জরুরি — তথ্যের তালিকা নয়, একটা জমজমাট গল্প চাই):
এই ভিডিওটা ৪টে ধাপে একটা গল্পের মতো এগোবে:
 ১) {'চমক, তারপর গল্প' if kind == 'short' else 'গল্প দিয়ে শুরু'} [{t[0]}]: {a[0]}। প্রথম বাক্যেই টান — {'ভূমিকা বা পটভূমি দিয়ে নয়, সবচেয়ে অবাক কথাটা আগে;' if kind == 'short' else ''} দর্শক যেন গল্পে ঢুকে যান।
 ২) আসল বিজ্ঞান [{t[1]}]: {a[1]}।
 ৩) তুলনা/মিল [{t[2]}]: {a[2]}।
 ৪) শেষ বার্তা ও চমক [{t[3]}]: {a[3]}।
{('বিশেষ সতর্কতা: ' + note) if note else ''}{extra}{hk}
- বলার ঢঙ: নাটকীয়, জমজমাট, বন্ধুর মতো — দৃশ্য এঁকে বলা ("কল্পনা করুন…", "ঠিক সেই মুহূর্তে…"), মাঝে মাঝে ছোট বিরতি,
  তারপর চমক। দর্শককে "আপনি" বলবে। ছোট-মাঝারি বাক্য। "আজ আমরা জানব", "চলুন দেখি" নিষেধ।
- এক ধাপ থেকে পরের ধাপে যাওয়ার সময় একটা টান রাখবে (যেমন "কিন্তু গল্পের আসল চমক তখনও বাকি…"), তবে শুধু ওই কথা
  দিয়ে আলাদা দৃশ্য নয় — প্রতিটা দৃশ্যে নতুন কিছু বলতেই হবে।
- দৃশ্য ১-এর on_screen: চমকে দেওয়া প্রশ্ন/দাবি ৩–৬ শব্দে।
- শেষ ধাপে বার্তাটা **পুরো, পরিষ্কার বাক্যে** — অর্ধেক বাক্যে ("কারণ…") কখনো শেষ নয়। তারপর end_question এক লাইনে।
  {'"পরের পর্বে…" আর "ফলো করুন…" narration-এ লিখবে না — সিস্টেম নিজে জুড়ে দেবে; শুধু JSON-এ next_topic আর next_tease দেবে।' if kind == 'short' else ''}
- কোনো ঘটনার কারণ নিয়ে বিজ্ঞানীরা নিশ্চিত না হলে নিশ্চিত দাবি করবে না — "বিজ্ঞানীদের মতে একটা বড় কারণ হতে পারে…"।
- সব তথ্য গবেষণা-নোট থেকে; বানানো সাল, নাম, সংখ্যা বা উদ্ধৃতি একদম নয়।
"""


def short_rules(brief):
    return story_rules(brief, "short")


def long_rules(brief):
    return story_rules(brief, "long")


def write_script(topic, category, kind, notes, brief=None):
    f = config.FORMATS[kind]
    series_names, series_note = series_hint(category)
    style = ("YouTube Shorts: প্রথম ২ সেকেন্ডেই চমকে দেওয়া হুক (প্রশ্ন বা অবিশ্বাস্য তথ্য), দ্রুত দৃশ্য বদল, "
             "প্রতিটা দৃশ্য ৩–৭ সেকেন্ড।" if kind == "short" else
             "সিনেমাটিক ডকুমেন্টারি: শুরুতে ২০ সেকেন্ডের জোরালো হুক, তারপর ধাপে ধাপে গল্প, মাঝে মাঝে "
             "'কিন্তু আসল চমক এখনো বাকি' ধরনের টান, শেষে শক্তিশালী উপসংহার। প্রতিটা দৃশ্য ১০–২০ সেকেন্ড।")
    prompt = f"""তুমি "অবাক বিজ্ঞান" বাংলা YouTube চ্যানেলের প্রধান স্ক্রিপ্ট-লেখক ও ভিডিও পরিচালক।
বিষয়: "{topic}"
ধরন: {style}
মোট দৃশ্য: {f['scenes']}টা। মোট কথার দৈর্ঘ্য: {f['words']} শব্দ (ভিডিও {f['min_sec']}–{f['max_sec']} সেকেন্ড)।

নিচের গবেষণা-নোট থেকেই শুধু তথ্য নেবে। নোটে নেই এমন তথ্য বানাবে না। অনুমানকে প্রমাণিত সত্য বলবে না।
--- গবেষণা-নোট ---
{notes}
--- শেষ ---
{short_rules(brief) if kind == "short" else long_rules(brief)}
{lessons(kind)}
লেখার নিয়ম:
- পশ্চিমবঙ্গের চলিত কথ্য বাংলা, গল্প বলার ঢঙে, মজা করে, স্কুল-বইয়ের মতো একঘেয়ে নয়।
- কঠিন ইংরেজি শব্দ লাগলে সহজ করে বুঝিয়ে দেবে। সংখ্যা বাংলা অঙ্কে লিখবে।
- প্রথম দৃশ্যের narration-ই হুক: প্রথম ২ সেকেন্ডে এমন কিছু যা না শুনে দর্শক সরতে পারবে না — একটা অবিশ্বাস্য সংখ্যা,
  একটা অদ্ভুত প্রশ্ন, বা "যা জানতেন সেটা ভুল" ধাঁচের কথা। "আজ আমরা জানব..." জাতীয় একঘেয়ে শুরু নিষেধ।
- {'(টান রাখার নিয়ম ওপরে Shorts অংশে)' if kind == 'short' else 'মাঝে একবার "কিন্তু আসল চমকটা এখনো বাকি..." ধরনের টান রাখবে, যাতে দর্শক শেষ পর্যন্ত দেখে।'}
- {'(Shorts: শেষ দৃশ্যের নিয়ম ওপরে দেওয়া আছে — সেটাই মানবে।)' if kind == 'short' else 'শেষ দৃশ্যে end_question জিজ্ঞেস করবে, আর স্বাভাবিকভাবে ফলো করতে বলবে — সঙ্গে পরের পর্বের ছোট্ট একটা লোভনীয় ইঙ্গিত দেবে, যাতে দর্শক ফিরে আসে।'}
- ফলোয়ার বাড়ানোর নিয়ম (খুব জরুরি):
  ক) প্রথম দৃশ্যের on_screen হবে ৩–৬ শব্দের চমকে দেওয়া প্রশ্ন বা দাবি — স্ক্রল থামানোর মতো।
  খ) {'Shorts-এ শেষ দৃশ্য: punchline → এক লাইন → end_question; পরের পর্ব ও ফলো-কথা সিস্টেম জুড়বে।' if kind == 'short' else 'শেষ দৃশ্যের narration-এ এই ক্রমে: end_question (কমেন্টে উত্তর দিতে বলা) → next_tease → একবার ছোট করে "এমন আরও অবাক তথ্যের জন্য ফলো করে রাখুন" জাতীয় কথা। বারবার অনুরোধ বা জোরাজুরি নয়।'}
  গ) {'শেষ প্রশ্নটা পারলে এমন হবে যাতে ভিডিও আবার শুরু হলে প্রথম বাক্যের সঙ্গে স্বাভাবিকভাবে মেলে (loop) — কিন্তু জোর করে নয়, উত্তর পুরো দেওয়ার পরে।' if kind == 'short' else 'মাঝে একবার কমেন্টে মতামত জানাতে বলবে।'}
  ঘ) series: এই তালিকা থেকে একটা বাছবে: {json.dumps(series_names, ensure_ascii=False)}। {series_note}
     বিষয়ের সঙ্গে মানানসই হলে আগে দেওয়া (বেশি ফলোয়ার আনা) সিরিজকে অগ্রাধিকার দেবে।
- seo.title হবে title_options-এর মধ্যে সবচেয়ে জোরালোটা (সত্যি থেকে, ক্লিকবেট-মিথ্যা নয়)।
- প্রতিটা দৃশ্যের mood গল্পের ওঠানামা মেনে দেবে: সাধারণত শুরু mystery বা epic, মাঝে wonder/epic, শেষ calm বা epic।
- নিজস্বতার জন্য আমাদের নিজের "তথ্য-কার্ড" (visual = fact_card, সঙ্গে card): {'Short-এ ১–২টা দৃশ্য' if kind == 'short' else 'প্রতি ৬–৮টা দৃশ্যে একটা'} —
  ভিডিওর সবচেয়ে অবাক সংখ্যা বা দুই জিনিসের তুলনা যেখানে বলা হচ্ছে ঠিক সেই দৃশ্যে (কার্ডের লেখা আর narration এক কথা বলবে)।
  Short-এর প্রথম দৃশ্য কার্ড হবে না — প্রথম দৃশ্যে সবচেয়ে নজরকাড়া আসল ফুটেজ।
- যেখানে বাস্তব ফুটেজ পাওয়া সম্ভব (প্রাণী, প্রকৃতি, মহাকাশের ছবি, ল্যাব, শহর, মানুষ) সেখানে visual = stock_video।
  যা ক্যামেরায় তোলা সম্ভব নয় (পরমাণুর ভেতর, ব্ল্যাক হোলের কাছে, ভবিষ্যৎ) সেখানে ai_image আর label দেবে।
- search_en সবসময় সহজ, সাধারণ ইংরেজি শব্দে (স্টক লাইব্রেরিতে পাওয়া যায় এমন), আর ওই দৃশ্যে **যা বলা হচ্ছে তার
  চোখে-দেখা আক্ষরিক জিনিস** — যেমন আবহাওয়ার পূর্বাভাসে "weather radar map" বা "storm clouds satellite", গবেষণার কথায়
  "scientist computer data", ডেটার কথায় "data center servers"। বিমূর্ত শব্দ (fate, future, destiny, probability,
  concept, idea, mystery) বা কাব্যিক দৃশ্য (lighthouse, sunset, silhouette) একদম নয় — দর্শক যেন দৃশ্য দেখেই কথাটা বোঝেন।

শুধু এই JSON দেবে:
{SCRIPT_SCHEMA}"""
    text, _ = generate(prompt, json_mode=True, temperature=0.9)
    return parse_json(text)


def fact_check(script, notes, kind="short"):
    prompt = f"""তুমি একজন কড়া বিজ্ঞান-সম্পাদক। নিচের স্ক্রিপ্টের প্রতিটা দাবি গবেষণা-নোটের সঙ্গে মিলিয়ে দেখো।
--- গবেষণা-নোট ---
{notes}
--- স্ক্রিপ্ট (JSON) ---
{json.dumps(script, ensure_ascii=False)}
---
নিয়ম: নোটে নেই, ভুল, অতিরঞ্জিত বা অনুমানকে সত্য বলে দেখানো যেকোনো লাইন ঠিক করো (অথবা নরম করো, যেমন "বিজ্ঞানীদের ধারণা...")।
এছাড়া মিলিয়ে দেখো ও দরকারে ঠিক করো:
- title, title_options, seo.title, seo.description-এর প্রথম দুই লাইন আর thumbnail_text-এ এমন কোনো দাবি বা শব্দ যেন না থাকে
  যা narration-এ বলা হয়নি; শিরোনামের মূল বিষয় যেন প্রথম দু'টো দৃশ্যের narration-এ থাকে।
- স্বাস্থ্য বা টাকা নিয়ে "সেরে যাবে", "নিশ্চিত", ওষুধ/চিকিৎসার সুপারিশ ধরনের কথা থাকলে সরিয়ে প্রমাণিত, নিরাপদ কথায় বদলাও;
  অসুখের বিষয় হলে একবার "সমস্যা হলে ডাক্তারের পরামর্শ নিন" থাকবে।
- on_screen-এ গালি, ঘৃণা বা ভয়-দেখানো শব্দ থাকলে বদলাও।
{lessons(kind)}
স্ক্রিপ্টের গঠন, দৃশ্যের সংখ্যা আর মজার ঢং একই রাখবে।
শুধু এই JSON দেবে:
{{"problems": ["কী কী সমস্যা পেলে, বাংলায়"], "script": <সংশোধিত পুরো স্ক্রিপ্ট, একই গঠনে>}}"""
    text, _ = generate(prompt, json_mode=True, temperature=0.2)
    out = parse_json(text)
    fixed = out.get("script") or script
    if not fixed.get("scenes"):
        fixed = script
    return fixed, out.get("problems", [])


def count_words(script):
    return sum(len((sc.get("narration") or "").split()) for sc in script.get("scenes", []))


def expand(script, notes, min_words):
    """বড় ভিডিওর স্ক্রিপ্ট খুব ছোট হলে গবেষণা-নোট থেকে আরও দৃশ্য/তথ্য যোগ করে লম্বা করা।"""
    prompt = f"""নিচের YouTube বড় ভিডিওর (১০–১৫ মিনিট) স্ক্রিপ্টের narration এখন মাত্র {count_words(script)} শব্দ —
এটা কমপক্ষে {min_words} শব্দ (৩৫–৫০টা দৃশ্য) করতে হবে। নতুন দৃশ্য যোগ করবে শুধু গবেষণা-নোটের যাচাই করা তথ্য থেকে
(ইতিহাস, উদাহরণ, তুলনা, "কেন"-র গভীর ব্যাখ্যা, দর্শকের জীবনের সঙ্গে যোগ) — ৪ ধাপের গল্পের কাঠামো (গল্প → আসল বিজ্ঞান → তুলনা → শেষ বার্তা) বজায় রেখে, সবচেয়ে বেশি যোগ করবে "আসল বিজ্ঞান" অংশে — বানানো তথ্য নয়, একই কথা ঘুরিয়ে বলা নয়।
শুরু আর শেষ দৃশ্য, সুর, নিয়ম, JSON-এর সব ঘর একই রাখবে। নতুন দৃশ্যেও on_screen, visual, search_en ইত্যাদি দেবে।
--- গবেষণা-নোট ---
{notes[:9000]}
--- স্ক্রিপ্ট ---
{json.dumps(script, ensure_ascii=False)}
শুধু পুরো নতুন JSON ফেরত দাও।"""
    text, _ = generate(prompt, json_mode=True, temperature=0.6)
    out = parse_json(text)
    return out if out.get("scenes") and count_words(out) > count_words(script) else script


def shorten(script, max_words):
    """Shorts-এর জন্য কথা বেশি লম্বা হলে ছোট করা।"""
    prompt = f"""নিচের YouTube Shorts স্ক্রিপ্টের (৪ ধাপের গল্প — কাঠামো ভাঙবে না) মোট narration এখন {count_words(script)} শব্দ।
এটাকে সর্বোচ্চ {max_words} শব্দে নামাও। হুক, মজা, তথ্যের নির্ভুলতা, দৃশ্যের গঠন আর বাকি সব ঘর একই রাখবে —
শুধু narration ছোট করবে (দরকার হলে কম গুরুত্বের একটা দৃশ্য বাদ দিতে পারো)।
শুধু সংশোধিত পুরো JSON দেবে:
{json.dumps(script, ensure_ascii=False)}"""
    text, _ = generate(prompt, json_mode=True, temperature=0.4)
    out = parse_json(text)
    return out if out.get("scenes") else script
