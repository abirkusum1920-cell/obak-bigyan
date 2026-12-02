"""গবেষণা → স্ক্রিপ্ট → তথ্য যাচাই।"""
import json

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


def research(topic, category):
    prompt = f"""তুমি একজন সতর্ক বিজ্ঞান-গবেষক। বিষয়: "{topic}" (বিভাগ: {config.CATEGORIES.get(category, category)})।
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
        q, _ = generate(f'বিষয়: "{topic}"। এই বিষয়ে ইংরেজি Wikipedia-তে খোঁজার জন্য ২–৩টা ছোট ইংরেজি সার্চ-শব্দ দাও। '
                        'শুধু JSON: {"terms": ["...", "..."]}', json_mode=True, temperature=0.2)
        terms = parse_json(q).get("terms", [])[:3]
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
      "visual": "stock_video | stock_photo | ai_image",
      "search_en": "স্টক ফুটেজ খোঁজার ইংরেজি কিওয়ার্ড, ২–৪ শব্দ, বাস্তব দৃশ্য (যেমন: octopus underwater)",
      "image_prompt_en": "photorealistic ইংরেজি ছবির বর্ণনা, cinematic lighting, high detail, no text",
      "label": "দৃশ্যটা AI-চিত্র বা সিমুলেশন হলে 'AI চিত্র' বা 'সিমুলেশন', নইলে খালি",
      "mood": "এই দৃশ্যের ব্যাকগ্রাউন্ড মিউজিকের মেজাজ — শুধু একটা: mystery (রহস্য/টানটান প্রশ্ন), wonder (বিস্ময়/মহাকাশ/সৌন্দর্য), epic (জোরালো চমক/বিশাল তথ্য), fun (মজার/হালকা), calm (শেষে অনুপ্রেরণা/উপসংহার)"
    }
  ],
  "end_question": "শেষে দর্শকের জন্য কমেন্ট টানার প্রশ্ন (বাংলা)",
  "series": "নিচে দেওয়া সিরিজ-তালিকা থেকে এই ভিডিওর সঙ্গে সবচেয়ে মানানসই একটা নাম, হুবহু",
  "next_tease": "পরের পর্বে কী আসছে — এক লাইনের লোভনীয় ইঙ্গিত (বাংলা)",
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


def write_script(topic, category, kind, notes):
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

লেখার নিয়ম:
- পশ্চিমবঙ্গের চলিত কথ্য বাংলা, গল্প বলার ঢঙে, মজা করে, স্কুল-বইয়ের মতো একঘেয়ে নয়।
- কঠিন ইংরেজি শব্দ লাগলে সহজ করে বুঝিয়ে দেবে। সংখ্যা বাংলা অঙ্কে লিখবে।
- প্রথম দৃশ্যের narration-ই হুক: প্রথম ২ সেকেন্ডে এমন কিছু যা না শুনে দর্শক সরতে পারবে না — একটা অবিশ্বাস্য সংখ্যা,
  একটা অদ্ভুত প্রশ্ন, বা "যা জানতেন সেটা ভুল" ধাঁচের কথা। "আজ আমরা জানব..." জাতীয় একঘেয়ে শুরু নিষেধ।
- মাঝে একবার "কিন্তু আসল চমকটা এখনো বাকি..." ধরনের টান রাখবে, যাতে দর্শক শেষ পর্যন্ত দেখে।
- শেষ দৃশ্যে end_question জিজ্ঞেস করবে, আর স্বাভাবিকভাবে ফলো করতে বলবে — সঙ্গে পরের পর্বের ছোট্ট একটা লোভনীয়
  ইঙ্গিত দেবে (যেমন "পরের পর্বে জানাব কোন প্রাণী ঘুমিয়েই সাঁতার কাটে!"), যাতে দর্শক ফিরে আসে।
- ফলোয়ার বাড়ানোর নিয়ম (খুব জরুরি):
  ক) প্রথম দৃশ্যের on_screen হবে ৩–৬ শব্দের চমকে দেওয়া প্রশ্ন বা দাবি — স্ক্রল থামানোর মতো।
  খ) শেষ দৃশ্যের narration-এ এই ক্রমে: end_question (কমেন্টে উত্তর দিতে বলা) → next_tease → একবার ছোট করে
     "এমন আরও অবাক তথ্যের জন্য ফলো করে রাখুন" জাতীয় কথা। বারবার অনুরোধ বা জোরাজুরি নয়।
  গ) {'শেষ বাক্যটা এমনভাবে লিখবে যাতে ভিডিও আবার শুরু হলে প্রথম বাক্যের সঙ্গে স্বাভাবিকভাবে জুড়ে যায় (loop), দর্শক আবার দেখে।' if kind == 'short' else 'মাঝে একবার কমেন্টে মতামত জানাতে বলবে।'}
  ঘ) series: এই তালিকা থেকে একটা বাছবে: {json.dumps(series_names, ensure_ascii=False)}। {series_note}
     বিষয়ের সঙ্গে মানানসই হলে আগে দেওয়া (বেশি ফলোয়ার আনা) সিরিজকে অগ্রাধিকার দেবে।
- seo.title হবে title_options-এর মধ্যে সবচেয়ে জোরালোটা (সত্যি থেকে, ক্লিকবেট-মিথ্যা নয়)।
- প্রতিটা দৃশ্যের mood গল্পের ওঠানামা মেনে দেবে: সাধারণত শুরু mystery বা epic, মাঝে wonder/epic, শেষ calm বা epic।
- যেখানে বাস্তব ফুটেজ পাওয়া সম্ভব (প্রাণী, প্রকৃতি, মহাকাশের ছবি, ল্যাব, শহর, মানুষ) সেখানে visual = stock_video।
  যা ক্যামেরায় তোলা সম্ভব নয় (পরমাণুর ভেতর, ব্ল্যাক হোলের কাছে, ভবিষ্যৎ) সেখানে ai_image আর label দেবে।
- search_en সবসময় সহজ, সাধারণ ইংরেজি শব্দে (স্টক লাইব্রেরিতে পাওয়া যায় এমন)।

শুধু এই JSON দেবে:
{SCRIPT_SCHEMA}"""
    text, _ = generate(prompt, json_mode=True, temperature=0.9)
    return parse_json(text)


def fact_check(script, notes):
    prompt = f"""তুমি একজন কড়া বিজ্ঞান-সম্পাদক। নিচের স্ক্রিপ্টের প্রতিটা দাবি গবেষণা-নোটের সঙ্গে মিলিয়ে দেখো।
--- গবেষণা-নোট ---
{notes}
--- স্ক্রিপ্ট (JSON) ---
{json.dumps(script, ensure_ascii=False)}
---
নিয়ম: নোটে নেই, ভুল, অতিরঞ্জিত বা অনুমানকে সত্য বলে দেখানো যেকোনো লাইন ঠিক করো (অথবা নরম করো, যেমন "বিজ্ঞানীদের ধারণা...")।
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


def shorten(script, max_words):
    """Shorts-এর জন্য কথা বেশি লম্বা হলে ছোট করা।"""
    prompt = f"""নিচের YouTube Shorts স্ক্রিপ্টের মোট narration এখন {count_words(script)} শব্দ।
এটাকে সর্বোচ্চ {max_words} শব্দে নামাও। হুক, মজা, তথ্যের নির্ভুলতা, দৃশ্যের গঠন আর বাকি সব ঘর একই রাখবে —
শুধু narration ছোট করবে (দরকার হলে কম গুরুত্বের একটা দৃশ্য বাদ দিতে পারো)।
শুধু সংশোধিত পুরো JSON দেবে:
{json.dumps(script, ensure_ascii=False)}"""
    text, _ = generate(prompt, json_mode=True, temperature=0.4)
    out = parse_json(text)
    return out if out.get("scenes") else script
