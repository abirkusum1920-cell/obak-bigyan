"""নতুন কমেন্টের বাংলায় ভদ্র উত্তর দেওয়া।

- চ্যানেলের নিজের কমেন্ট, স্প্যাম, গালিগালাজ, লিংক-ভরা কমেন্টে উত্তর দেয় না।
- একবার যে কমেন্টের উত্তর দেওয়া হয়েছে, সেটা state/replied.json-এ মনে রাখে।
- নিশ্চিত না হলে উত্তর দেয় না (ভুল তথ্য দেওয়ার চেয়ে চুপ থাকা ভালো)।
"""
import json
import os
from pathlib import Path

from studio import gemini, youtube

STATE = Path("state/replied.json")
MAX_PER_RUN = int(os.environ.get("MAX_REPLIES", "25"))

PROMPT = """তুমি "অবাক বিজ্ঞান" (@obakbigyan) নামের বাংলা বিজ্ঞান YouTube চ্যানেলের পক্ষ থেকে দর্শকের কমেন্টের উত্তর দিচ্ছ।

ভিডিওর নাম: {title}
দর্শকের নাম: {author}
দর্শকের কমেন্ট: {text}

নিয়ম:
- সহজ, উষ্ণ, সম্মানজনক কলকাতার চলিত বাংলায় ১–৩ বাক্যে উত্তর দাও। দর্শক ইংরেজি/হিন্দিতে লিখলে সেই ভাষায় দাও।
- প্রশ্ন থাকলে শুধু নিশ্চিত, প্রতিষ্ঠিত বিজ্ঞানের তথ্য দিয়ে উত্তর দাও। নিশ্চিত না হলে সৎভাবে বলো যে এটা নিয়ে ভবিষ্যতে ভিডিও করার চেষ্টা হবে।
- মিথ্যা প্রতিশ্রুতি, চিকিৎসা/আর্থিক পরামর্শ, রাজনীতি, ধর্ম নিয়ে মত দেবে না।
- উপযুক্ত হলে স্বাভাবিকভাবে পরের ভিডিওর জন্য চ্যানেলে থাকতে বলতে পারো, কিন্তু প্রতিবার "সাবস্ক্রাইব করুন" বলবে না।
- সর্বোচ্চ ১টা ইমোজি।
- কমেন্ট যদি স্প্যাম, বিজ্ঞাপন, লিংক-প্রচার, গালিগালাজ, ঘৃণা, যৌন বা বিপজ্জনক কিছু হয়, অথবা অর্থহীন হয় — তাহলে উত্তর দেবে না।

শুধু এই JSON দাও: {{"reply": true বা false, "text": "উত্তর", "reason": "সংক্ষেপে কারণ"}}"""


def load_state():
    try:
        return set(json.loads(STATE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_state(done):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(sorted(done)[-3000:], ensure_ascii=False, indent=0), encoding="utf-8")


def main():
    ch = youtube.my_channel()
    my_id = ch["id"]
    done = load_state()
    threads = youtube.comment_threads(my_id, 100)
    titles = {}
    replied = skipped = 0
    log = []
    for t in threads:
        if replied >= MAX_PER_RUN:
            break
        tid = t["id"]
        top = t["snippet"]["topLevelComment"]["snippet"]
        if tid in done:
            continue
        if top.get("authorChannelId", {}).get("value") == my_id:
            done.add(tid)
            continue
        # আগেই চ্যানেল থেকে উত্তর দেওয়া থাকলে বাদ
        reps = (t.get("replies") or {}).get("comments", [])
        if any(r["snippet"].get("authorChannelId", {}).get("value") == my_id for r in reps):
            done.add(tid)
            continue
        vid = top.get("videoId") or t["snippet"].get("videoId")
        if vid and vid not in titles:
            v = youtube.video_status(vid) or {}
            titles[vid] = v.get("snippet", {}).get("title", "")
        text = (top.get("textOriginal") or top.get("textDisplay") or "").strip()
        if not text:
            done.add(tid)
            continue
        try:
            out, _ = gemini.generate(PROMPT.format(title=titles.get(vid, ""), author=top.get("authorDisplayName", ""),
                                                   text=text[:1500]), json_mode=True, temperature=0.6)
            ans = gemini.parse_json(out)
        except Exception as e:
            print("Gemini সমস্যা, পরে আবার চেষ্টা হবে:", e)
            continue
        if ans.get("reply") and ans.get("text", "").strip():
            youtube.reply(tid, ans["text"].strip()[:900])
            replied += 1
            log.append(f"- 💬 \"{text[:80]}\" → {ans['text'].strip()[:120]}")
        else:
            skipped += 1
            log.append(f"- ⏭️ বাদ: \"{text[:60]}\" ({ans.get('reason', '')[:60]})")
        done.add(tid)
    save_state(done)
    msg = f"### 💬 কমেন্ট: {replied}টার উত্তর দেওয়া হয়েছে, {skipped}টা বাদ\n" + "\n".join(log)
    print(msg)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(msg + "\n")


if __name__ == "__main__":
    main()
