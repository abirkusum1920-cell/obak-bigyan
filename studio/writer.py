"""গবেষণা → স্ক্রিপ্ট → তথ্য যাচাই।"""
import json

from . import config
from .gemini import generate, parse_json


def research(topic, category):
    prompt = f"""তুমি একজন সতর্ক বিজ্ঞান-গবেষক। বিষয়: "{topic}" (বিভাগ: {config.CATEGORIES.get(category, category)})।

Google Search ব্যবহার করে নির্ভরযোগ্য উৎস থেকে গবেষণা করো। অগ্রাধিকার: {config.TRUSTED_SOURCES}।

লিখবে (বাংলায়, সংক্ষেপে, বুলেট আকারে):
1. প্রমাণিত মূল তথ্য (৮–১৫টা), প্রতিটার পাশে সংখ্যা/সাল/নাম থাকলে নির্ভুলভাবে।
2. সবচেয়ে চমকপ্রদ ৩টা তথ্য, যা সাধারণ মানুষ জানে না।
3. কোন অংশ এখনো অনুমান/বিতর্কিত — আলাদা করে লেখো।
4. প্রচলিত ভুল ধারণা থাকলে সেটা আর তার সঠিক ব্যাখ্যা।
বানিয়ে কিছু লিখবে না। নিশ্চিত না হলে "অনিশ্চিত" লিখবে।"""
    try:
        notes, sources = generate(prompt, search=True, temperature=0.3)
    except Exception as e:
        print(f"  [গবেষণা] Google Search ছাড়া চেষ্টা করছি: {e}")
        notes, sources = generate(prompt, temperature=0.3)
        sources = []
    # ডুপ্লিকেট বাদ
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
      "label": "দৃশ্যটা AI-চিত্র বা সিমুলেশন হলে 'AI চিত্র' বা 'সিমুলেশন', নইলে খালি"
    }
  ],
  "end_question": "শেষে দর্শকের জন্য কমেন্ট টানার প্রশ্ন (বাংলা)",
  "thumbnail_text": "থাম্বনেইলের ২–৪ শব্দের বড় লেখা (বাংলা)",
  "seo": {
    "title": "YouTube টাইটেল (বাংলা, আকর্ষণীয়, ৭০ অক্ষরের মধ্যে, সত্যি)",
    "description": "SEO বর্ণনা (বাংলা, ৩–৬ লাইন)",
    "hashtags": ["#অবাকবিজ্ঞান", "..."],
    "keywords": ["...", "..."],
    "pinned_comment": "পিন করার মতো কমেন্ট (বাংলা)"
  },
  "facts_used": ["স্ক্রিপ্টে ব্যবহৃত প্রতিটা তথ্য এক লাইনে"]
}"""


def write_script(topic, category, kind, notes):
    f = config.FORMATS[kind]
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
- প্রথম দৃশ্যের narration-ই হুক। শেষ দৃশ্যে end_question জিজ্ঞেস করবে আর ফলো করতে বলবে।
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
