"""অবাক বিজ্ঞান স্টুডিও — একটা ভিডিওর পুরো প্রোডাকশন।

ব্যবহার:  python -m studio.main --kind short --category auto --topic "" --voice female
"""
import argparse
import os
import datetime as dt
import json
import random
import re
import shutil
import sys
import traceback
from pathlib import Path

from . import config, gemini, music, render, tts, visuals

STATE = config.ROOT / "state" / "used_topics.json"
TOPICS = config.ROOT / "topics.json"


def log(msg):
    print(msg, flush=True)


def load_used():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else []


BEST_SHORT = {}  # রবিবারের বড় ভিডিও যে Short-এর "পুরো গল্প", তার তথ্য


def best_short_of_week():
    """গত ৭ দিনের যে Short দর্শক সবচেয়ে বেশি শতাংশ দেখেছেন (খুব কম ভিউয়ের ভিডিও বাদ; না পেলে সবচেয়ে বেশি ভিউ)।
    আগে যেটার পুরো গল্প হয়ে গেছে সেটা বাদ।"""
    try:
        wk = json.loads(Path("state/insights.json").read_text(encoding="utf-8")).get("shorts_week", [])
    except Exception:
        return None
    done = " ".join(u for u in load_used() if "পুরো গল্প" in u)
    wk = [x for x in wk if x.get("topic") and x["topic"] not in done]
    good = [x for x in wk if x.get("retention") is not None and (x.get("views") or 0) >= 20]
    if good:
        return max(good, key=lambda x: (x["retention"], x.get("views") or 0))
    if wk:
        return max(wk, key=lambda x: x.get("views") or 0)
    return None


def pick_topic(kind, category, topic, use_trends=False):
    if topic:
        return topic.strip(), (category if category != "auto" else "science")
    if kind == "long" and use_trends and os.environ.get("IN_MODE", "auto") in ("", "auto"):
        b = best_short_of_week()
        if b and (b.get("views") or 0) >= 50:
            BEST_SHORT.clear()
            BEST_SHORT.update(b)
            ai_words = ("AI", "এআই", "ChatGPT", "Gemini", "রোবট", "কম্পিউটার")
            cat = "ai" if any(w in b["topic"] for w in ai_words) else "science"
            print(f"  [বড় ভিডিও] সেরা Short-এর পুরো গল্প: {b['topic']} "
                  f"(গড়ে {b.get('retention') or '?'}% দেখেছে, {b.get('views', 0)} ভিউ)")
            return f"{b['topic']} — পুরো গল্প", cat
    data = json.loads(TOPICS.read_text(encoding="utf-8"))
    if use_trends:
        # পালা: আগের ভিডিওর উল্টো বিভাগ (রোজ ১টা বিজ্ঞান, ১টা AI)
        want = category
        if category == "auto":
            last = load_used()[-1:] or [""]
            ai_words = ("AI", "এআই", "ChatGPT", "Gemini", "রোবট", "কম্পিউটার")
            was_ai = any(w in last[0] for w in ai_words)
            want = "science" if was_ai else "ai"
        from . import trends
        # দুটো মিশিয়ে: সকালের Short = "আজই কাজে লাগবে", বিকেলের Short = "আজকের ঘটনার বিজ্ঞান";
        # বড় ভিডিও সপ্তাহ বদলে বদলে
        now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
        if kind == "short":
            # সকাল = চিরকালের অবাক তথ্য, সন্ধ্যা = রোজকার কাজে লাগা বিজ্ঞান; খবর শুধু রবিবার সন্ধ্যায়
            mode = "wonder" if now.hour < 12 else ("news" if now.weekday() == 6 else "useful")
            # সপ্তাহে একবার করে বিশেষ তাক: বুধবার সকাল = বিজ্ঞানীদের কাহিনি, শনিবার বিকেল = পুরাণের কল্পনা ও বিজ্ঞান
            if now.weekday() == 2 and now.hour < 12:
                mode, want = "scientist", "science"
            elif now.weekday() == 5 and now.hour >= 12:
                mode, want = "myth", "science"
        else:
            # রোজের বড় ভিডিও: সপ্তাহের দিন ধরে পালা (সোম খবর, মঙ্গল কাজের, বুধ বিজ্ঞানী, বৃহঃ খবর, শুক্র কাজের, শনি পুরাণ, রবি খবর)
            mode = ["wonder", "useful", "scientist", "wonder", "useful", "myth", "news"][now.weekday()]
            if mode in ("scientist", "myth"):
                want = "science"
        if os.environ.get("IN_MODE", "auto") not in ("", "auto"):
            mode = os.environ["IN_MODE"]
            if mode in ("scientist", "myth"):
                want = "science"
        # আগের Short-এ দর্শককে যে "পরের পর্ব"-এর কথা দেওয়া হয়েছিল — আগে সেটা রাখা
        # (সকালে রোজকার সিরিজের, সন্ধ্যায় খবর/AI সিরিজের, বুধবারে বিজ্ঞানীর, শনিবারে পুরাণের)
        if kind == "short":
            slot = {"scientist": "wed", "myth": "sat", "wonder": "morning", "useful": "evening",
                    "news": "evening"}.get(mode)
            q = [x for x in load_next() if x.get("slot") == slot] if slot else []
            if q:
                item = q[0]
                load_next().remove(item)
                NEXT_UP["fulfilling"] = item
                trends.LAST.clear()
                trends.LAST.update({"mode": mode if mode in ("scientist", "myth", "wonder") else "useful", "promised": True,
                                    "series": item["series"], "trend": ""})
                ai_series = config.SERIES.get("ai", [])
                cat = "ai" if item["series"] in ai_series else "science"
                print(f"  [কথা রাখা] আগের পর্বে বলা হয়েছিল: {item['topic']} ({item['series']})")
                return item["topic"], cat
        t = trends.pick(kind, want, load_used(), mode=mode)
        if t:
            return t, want
    used = set(load_used())
    pool = [t for t in data[kind] if t["topic"] not in used and (category == "auto" or t["category"] == category)]
    if not pool:
        pool = [t for t in data[kind] if category == "auto" or t["category"] == category]
    if category == "auto" and kind == "short":
        # রোজ ১টা বিজ্ঞান + ১টা AI — আগের ভিডিওর উল্টো বিভাগ বাছে
        last = load_used()[-1:] or [""]
        last_cat = next((t["category"] for t in data[kind] if t["topic"] == last[0]), "science")
        want = "science" if last_cat == "ai" else "ai"
        pool = [t for t in pool if (t["category"] == "ai") == (want == "ai")] or pool
    t = pool[0]
    return t["topic"], t["category"]


NEXT_FILE = config.ROOT / "state" / "next_up.json"
NEXT_UP = {"queue": None, "fulfilling": None}  # দর্শককে কথা দেওয়া "পরের পর্ব"-এর তালিকা


def load_next():
    if NEXT_UP["queue"] is None:
        try:
            NEXT_UP["queue"] = json.loads(NEXT_FILE.read_text(encoding="utf-8"))
        except Exception:
            NEXT_UP["queue"] = []
    return NEXT_UP["queue"]


EVENING_SERIES = {"আজকের খবরের বিজ্ঞান", "মহাকাশের রহস্য", "অবাক আবিষ্কার"}


def slot_of(series):
    """কোন পালায় এই সিরিজের পরের পর্ব আসবে: সকাল = রোজকার কাজে লাগা, সন্ধ্যা = খবর/AI/আবিষ্কার"""
    special = {"বিজ্ঞানীদের অবাক কাহিনি": "wed", "পুরাণের কল্পনা, আজকের বিজ্ঞান": "sat"}
    if series in special:
        return special[series]
    if series in EVENING_SERIES or series in config.SERIES.get("ai", []):
        return "evening"
    return "morning"


def save_next():
    if NEXT_UP["queue"] is not None:
        NEXT_FILE.parent.mkdir(exist_ok=True)
        NEXT_FILE.write_text(json.dumps(NEXT_UP["queue"], ensure_ascii=False, indent=1), encoding="utf-8")


def mark_used(topic):
    used = load_used()
    used.append(topic)
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(used, ensure_ascii=False, indent=1), encoding="utf-8")


def slugify(s):
    s = re.sub(r"[^\wঀ-৿]+", "-", s).strip("-")
    return s[:40] or "video"


def chapters(scenes, durs, every=90):
    """বড় ভিডিওর বিবরণে অধ্যায় (YouTube Chapters): ০:০০ থেকে শুরু, অন্তত ৩টে, প্রতিটা ≥১০ সেকেন্ড"""
    def ts(t):
        t = int(t)
        return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"
    marks, t, last = [], 0.0, -999.0
    for s, d in zip(scenes, durs):
        if not marks or (t - last >= every):
            name = (s.get("on_screen") or " ".join((s.get("narration") or "").split()[:6])).strip(" .!?।")
            if name:
                marks.append((t, name[:60]))
                last = t
        t += d
    if len(marks) < 3 or marks[0][0] != 0:
        return ""
    return "\n\n⏱️ অধ্যায়:\n" + "\n".join(f"{ts(a)} {n}" for a, n in marks)


def produce(kind, category, topic, voice, dry=False, script_file=""):
    f = config.FORMATS[kind]
    special = None
    brief = {}
    if script_file:
        # বিশেষ ভিডিও (যেমন চ্যানেল-পরিচিতি): তৈরি করা স্ক্রিপ্ট, গবেষণা/সিরিজ/বিষয়-তালিকা বাদ
        special = json.loads(Path(script_file).read_text(encoding="utf-8"))
        topic, category = special["topic"], special.get("category", "science")
    else:
        topic, category = pick_topic(kind, category, topic, use_trends=not dry)
    log(f"\n🎬 বিষয়: {topic}  |  ধরন: {kind}  |  বিভাগ: {category}")
    stamp = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y%m%d-%H%M")
    outdir = config.OUT / f"{stamp}-{kind}-{slugify(topic)}"
    work = outdir / "work"
    work.mkdir(parents=True, exist_ok=True)
    render.check_text_engine()

    # ১–৩. গবেষণা, স্ক্রিপ্ট, তথ্য যাচাই
    if special:
        notes, script, problems = "(বিশেষ ভিডিও — হাতে লেখা যাচাই-করা স্ক্রিপ্ট)", special["script"], []
        sources = [tuple(x) for x in special.get("sources", [])]
    elif dry:
        from .testdata import fake_script
        notes, sources, script, problems = "পরীক্ষা", [("উদাহরণ", "https://example.org")], fake_script(kind), []
    else:
        from . import writer
        log("🔍 ধাপ ১: গবেষণা চলছে...")
        from . import trends
        brief = dict(trends.LAST)
        if os.environ.get("IN_MODE", "auto") not in ("", "auto") and not brief.get("mode"):
            brief["mode"] = os.environ["IN_MODE"]
        brief.setdefault("topic", topic)
        if kind == "long" and BEST_SHORT:
            brief = {"mode": BEST_SHORT.get("mode", ""), "from_short": f"https://youtu.be/{BEST_SHORT['video_id']}",
                     "trend": ""}
        notes, sources = writer.research(topic, category, context=brief.get("trend", ""), mode=brief.get("mode", ""))
        log(f"   উৎস পাওয়া গেছে: {len(sources)}টা")
        log("✍️ ধাপ ২: স্ক্রিপ্ট লেখা হচ্ছে...")
        script = writer.write_script(topic, category, kind, notes, brief=brief)
        log("🧪 ধাপ ৩: তথ্য যাচাই...")
        script, problems = writer.fact_check(script, notes, kind)
        log(f"   সংশোধন: {len(problems)}টা")
        if kind == "long":
            for _ in range(2):
                if writer.count_words(script) >= 1200:
                    break
                log(f"   বড় ভিডিওর জন্য কথা কম ({writer.count_words(script)} শব্দ) — আরও তথ্য যোগ হচ্ছে...")
                before = writer.count_words(script)
                script = writer.expand(script, notes, 1400)
                if writer.count_words(script) > before:
                    script, more = writer.fact_check(script, notes, kind)  # নতুন যোগ করা অংশও যাচাই
                    problems = list(problems or []) + list(more or [])
        limit = 85 if kind == "short" else 2000
        for _ in range(2):
            n = writer.count_words(script)
            if n <= limit:
                break
            log(f"   কথা বেশি লম্বা ({n} শব্দ) — ছোট করা হচ্ছে...")
            script = writer.shorten(script, limit - 10)
    scenes = [s for s in script.get("scenes", []) if (s.get("narration") or "").strip()]
    if not scenes:
        raise RuntimeError("স্ক্রিপ্টে কোনো দৃশ্য নেই")
    # শেষ প্রশ্ন শেষ দৃশ্যে না থাকলে যোগ করা
    q = (script.get("end_question") or "").strip()
    if q and q not in scenes[-1]["narration"]:
        if kind == "short":  # লম্বা বিদায়-কথা নয় — শেষ চমকের পরেই এক লাইনের প্রশ্ন (ফলো-বার্তা পর্দায় থাকে)
            scenes[-1]["narration"] = scenes[-1]["narration"].rstrip() + " " + q
        else:
            scenes.append({"narration": f"{q} কমেন্টে লিখে জানান, আর এমন অবাক করা তথ্যের জন্য ফলো করুন অবাক বিজ্ঞান!",
                           "on_screen": "কমেন্টে জানান 👇", "visual": "stock_video",
                           "search_en": scenes[-1].get("search_en", "science"), "label": ""})

    # সিরিজ ও পর্ব নম্বর (দর্শক পরের পর্বের জন্য ফলো করে)
    names = config.SERIES.get(category, config.SERIES["science"])
    series = script.get("series") if script.get("series") in names else names[0]
    forced = {"scientist": "বিজ্ঞানীদের অবাক কাহিনি", "myth": "পুরাণের কল্পনা, আজকের বিজ্ঞান"}.get(brief.get("mode"))
    if NEXT_UP.get("fulfilling"):
        forced = NEXT_UP["fulfilling"]["series"]
    if forced:
        series = forced
    sstate = Path("state/series.json")
    try:
        counts = json.loads(sstate.read_text(encoding="utf-8"))
    except Exception:
        counts = {}
    episode = counts.get(series, 0) + 1
    ep_bn = str(episode).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    log(f"   সিরিজ: {series} · পর্ব {ep_bn}")

    # Short-এর শেষে কণ্ঠে: পরের পর্বের কথা + ফলো করার ডাক।
    # পরের পর্বের নির্দিষ্ট কথা শুধু তখনই দেওয়া হয় যখন সেটা সত্যিই রাখা যাবে (তালিকায় জায়গা আছে)।
    tease_line = ""
    if kind == "short" and not dry:
        nt, tz = (script.get("next_topic") or "").strip(), (script.get("next_tease") or "").strip().rstrip("।!.")
        slot = slot_of(series)
        cap = 2 if slot in ("morning", "evening") else 1
        if nt and tz and not special and sum(1 for x in load_next() if x.get("slot") == slot) < cap:
            load_next().append({"series": series, "topic": nt, "tease": tz, "slot": slot,
                                "made": dt.date.today().isoformat()})
            tz = tz if tz.startswith("পরের পর্বে") else f"পরের পর্বে {tz}"
            tz = " ".join(tz.split()[:9])  # ছোট রাখা: পুরো ফলো-ডাক ৩–৪ সেকেন্ডে
            tease_line = tz + " —"
            when = {"wed": " (পরের বুধবার)", "sat": " (পরের শনিবার)"}.get(slot, "")
            log(f"   পরের পর্বের কথা দেওয়া হল{when}: {nt}")
        else:
            tease_line = "কাল আরও এক অবাক তথ্য —"
        follow = "ফলো করুন অবাক বিজ্ঞান!"
        scenes[-1]["narration"] = scenes[-1]["narration"].rstrip() + " " + tease_line + " " + follow
        script["next_tease"] = (tease_line[len("পরের পর্বে"):].strip(" :!—") if tease_line.startswith("পরের পর্বে") else "")

    # ৪. কণ্ঠ
    log("🎙️ ধাপ ৪: বাংলা কণ্ঠ তৈরি...")
    pad = 0.35 if kind == "short" else 0.6
    texts = [s["narration"] for s in scenes]
    if dry:
        from .testdata import fake_voice
        voice_files = [work / f"voice{i:02d}.mp3" for i in range(len(texts))]
        speech = [fake_voice(t, vf) for t, vf in zip(texts, voice_files)]
    else:
        voice_files, speech = tts.speak_all(texts, voice, work, chunk=9 if kind == "short" else 12)
    durs = [sd + pad for sd in speech]
    total = sum(durs)
    log(f"   মোট দৈর্ঘ্য: {total:.1f} সেকেন্ড")

    # ৫–৬. দৃশ্য + লেখা + সাবটাইটেল
    log("🎞️ ধাপ ৫: দৃশ্য জোগাড় আর এডিটিং...")
    clips, srt, t0, first_frame_src = [], [], 0.0, None
    theme = random.randrange(1000)  # প্রতি ভিডিওতে তথ্য-কার্ডের রং/ধাঁচ আলাদা
    for s_ in scenes:
        s_["_theme"] = theme
    for i, (s, d, sd) in enumerate(zip(scenes, durs, speech)):
        if dry:
            src, sk = visuals.fallback_card(f["w"], f["h"], work / f"v{i:02d}.jpg", i), "image"
        else:
            visuals.LAST_SOURCE.clear()
            src, sk = visuals.get_visual(s, i, f["w"], f["h"], work, d)
            s["_source"] = dict(visuals.LAST_SOURCE) or ({"name": "নিজস্ব তথ্য-কার্ড"} if str(src).endswith(".card.jpg")
                                                         else {"name": "নিজস্ব/AI"})
        if first_frame_src is None and sk == "image":
            first_frame_src = src
        chunks = render.time_subs(render.split_subs(s["narration"], kind), sd)
        ovs = []
        for j, (txt, a, b) in enumerate(chunks):
            png = render.overlay_png(work / f"o{i:02d}_{j:02d}.png", kind,
                                      "" if (i > 0 and s.get("visual") == "fact_card" and str(src).endswith(".card.jpg"))
                                      else s.get("on_screen", ""), txt, s.get("label", ""))
            ovs.append((png, a, (b if j < len(chunks) - 1 else d) + 0.02))
            srt.append((txt, t0 + a, t0 + b))
        if i == 0 and not special:
            ovs.append((render.badge_png(work / "badge_series.png", kind, f"{series} · পর্ব {ep_bn}", "top"),
                        0.0, min(d, 4.0)))
        if i == len(scenes) - 1:
            ovs.append((render.badge_png(work / "badge_follow.png", kind, "ফলো করুন · রোজ নতুন অবাক তথ্য", "bottom"),
                        max(0.0, d - 3.0), d + 0.02))
        clip = render.scene_clip(src, sk, d, kind, ovs, work / f"c{i:02d}.mp4", i)
        clips.append(clip)
        if first_frame_src is None:
            fr = work / "thumb_src.jpg"
            render.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(src), "-frames:v", "1", str(fr)])
            first_frame_src = fr
        t0 += d
        log(f"   দৃশ্য {i + 1}/{len(scenes)} ✓ ({sk})")

    # ৭. মিউজিক ও শব্দ
    log("🎵 ধাপ ৬: মিউজিক আর সাউন্ড এফেক্ট...")
    starts = [sum(durs[:i]) for i in range(1, len(durs))]
    user_track = music.pick_user_track()
    music_names = []
    mpath = user_track
    if not mpath and not dry:
        from . import music_library
        moods = [music_library.norm_mood(s.get("mood", "wonder")) for s in scenes]
        # জোরালো রাখা: শুরু রহস্য/এপিক, মাঝে অন্তত একটা এপিক, শেষটা এপিক (শান্ত সুর শুধু বড় ভিডিওর মাঝে)
        if moods[0] not in ("mystery", "epic"):
            moods[0] = "mystery"
        if kind == "short":
            moods = [m if m in ("mystery", "epic", "fun") else "epic" for m in moods]
            if "epic" not in moods[1:]:
                moods[len(moods) // 2] = "epic"
        moods[-1] = "epic"
        mpath, music_names = music_library.build(moods, durs, work / "music_real.wav",
                                                 max_segments=3 if kind == "short" else 10)
    if not mpath:
        mpath = music.make(total + 1, starts, work / "music.wav", seed=random.randint(0, 10 ** 6))
    audio = render.build_audio(voice_files, durs, mpath, work / "audio.m4a", work)

    # ৮. চূড়ান্ত MP4
    log("📦 ধাপ ৭: চূড়ান্ত ভিডিও জোড়া...")
    final = render.concat_video(clips, audio, outdir / "video.mp4", work)

    # ৯. থাম্বনেইল, স্ক্রিপ্ট, সাবটাইটেল, SEO, উৎস, ঘোষণা
    log("🖼️ ধাপ ৮: থাম্বনেইল আর SEO প্যাকেট...")
    render.thumbnail(first_frame_src, script.get("thumbnail_text") or script.get("title") or topic, outdir / "thumbnail.jpg",
                     vertical=(kind == "short"))
    try:  # Story-তে প্রচারের ছোট ঝলক/ছবি
        from studio import stories
        stories.build(outdir, kind)
    except Exception as e:
        print("  [Story] ঝলক তৈরি হলো না:", e)
    (outdir / "subtitles_bn.srt").write_text("".join(
        f"{n}\n{render.srt_time(a)} --> {render.srt_time(b)}\n{txt}\n\n" for n, (txt, a, b) in enumerate(srt, 1)),
        encoding="utf-8")
    seo = script.get("seo", {})
    ai_used = any(s.get("label") for s in scenes)
    credits = sorted(set(visuals.CREDITS))
    script_md = [f"# {script.get('title', topic)}\n", f"বিষয়: {topic}\n"]
    for i, s in enumerate(scenes, 1):
        so = s.get("_source") or {}
        st = sum(durs[:i - 1])
        script_md.append(f"\n## দৃশ্য {i}  ({durs[i - 1]:.1f} সে.) · শুরু {int(st // 60)}:{int(st % 60):02d}\n"
                         f"**পর্দায়:** {s.get('on_screen', '')}\n"
                         f"**দৃশ্যের উৎস:** {so.get('name', '')} {so.get('url', '')}\n\n{s['narration']}\n")
    (outdir / "script_bn.md").write_text("".join(script_md), encoding="utf-8")
    src_lines = [f"- {t or u}: {u}" for t, u in sources] or ["- (এই ভিডিওর উৎস স্বয়ংক্রিয়ভাবে পাওয়া যায়নি — প্রকাশের আগে যাচাই করুন)"]
    disclosure = ("এই ভিডিওর কিছু দৃশ্য AI দিয়ে তৈরি চিত্র বা সিমুলেশন (পর্দায় চিহ্নিত)। কণ্ঠ AI-তৈরি।"
                  if ai_used else "এই ভিডিওর কণ্ঠ AI-তৈরি। দৃশ্য স্টক ফুটেজ থেকে নেওয়া।")
    from_short = (f"\n\n🎬 এই ভিডিওর শুরু আমাদের এই Short থেকে: {brief['from_short']}" if brief.get("from_short") else "")
    chap = chapters(scenes, durs) if kind == "long" else ""
    ncred = 45
    while True:  # YouTube-এর ৫০০০ অক্ষরের সীমায় রাখতে দরকারে কৃতজ্ঞতা-তালিকা ছোট
        desc = (seo.get("description", "") + from_short + chap + "\n\n📚 তথ্যসূত্র:\n" + "\n".join(src_lines)
                + "\n\n🎥 দৃশ্য ও ছবির কৃতজ্ঞতা:\n" + ("\n".join(f"- {n}: {u}" for _, n, u in credits[:ncred]) or "- স্টক/AI")
                + (("\n\n" + __import__("studio.music_library", fromlist=["x"]).credit_line(music_names)) if music_names else "")
                + f"\n\nℹ️ {disclosure}\n\n" + " ".join(seo.get("hashtags", [])[:3]))
        if len(desc) <= 4800 or ncred <= 8:
            break
        ncred -= 5
    opts = [t for t in script.get("title_options", []) if t]
    pack = (f"🎬 টাইটেল:\n{seo.get('title', script.get('title', topic))}\n\n"
            + (("🔁 বিকল্প টাইটেল:\n" + "\n".join(f"- {t}" for t in opts) + "\n\n") if opts else "")
            + 
            f"📝 বর্ণনা (কপি করে YouTube-এ দিন):\n{desc}\n\n"
            f"🔑 কিওয়ার্ড:\n{', '.join(seo.get('keywords', []))}\n\n"
            f"📌 পিন করার কমেন্ট:\n{seo.get('pinned_comment', '')}\n\n"
            f"⚠️ YouTube-এ আপলোডের সময় \"AI use\" প্রশ্নে: "
            f"{'Yes বাছুন (এই ভিডিওতে AI দিয়ে বানানো বাস্তবের মতো ছবি আছে)' if ai_used else 'No বাছুন (ফুটেজ আসল, কণ্ঠ কাউকে নকল করে না)'}।\n\n"
            f"🧪 তথ্য যাচাইয়ে যা ঠিক করা হয়েছে:\n" + ("\n".join(f"- {p}" for p in problems) or "- কিছু পাওয়া যায়নি") + "\n")
    (outdir / "seo_bn.txt").write_text(pack, encoding="utf-8")
    (outdir / "sources.txt").write_text("\n".join(src_lines), encoding="utf-8")
    (outdir / "research_notes.md").write_text(notes, encoding="utf-8")
    (outdir / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    if not dry and not special:
        mark_used(topic)
    base_title = seo.get("title") or script.get("title") or topic
    base_title = re.sub(r"\s*#\S+", "", base_title).strip() or topic  # শিরোনামে হ্যাশট্যাগ নয়
    ep_tag = "" if special else f" | {series} পর্ব {ep_bn}"
    full_title = base_title + ep_tag if len(base_title + ep_tag) <= 100 else base_title
    if not dry and not special:
        counts[series] = episode
        sstate.parent.mkdir(exist_ok=True)
        sstate.write_text(json.dumps(counts, ensure_ascii=False, indent=1), encoding="utf-8")
        save_next()
    info = {"title": full_title, "topic": topic, "kind": kind, "series": None if special else series,
            "episode": None if special else episode,
            "next_tease": script.get("next_tease", ""), "end_question": script.get("end_question", ""),
            "seconds": round(total, 1), "dir": str(outdir),
            "description": desc, "tags": list(seo.get("keywords", [])) + [h.lstrip("#") for h in seo.get("hashtags", [])],
            "ai_synthetic": bool(ai_used), "pinned_comment": seo.get("pinned_comment", ""),
            "voice_used": tts.LAST_VOICE,
            "mode": brief.get("mode", ""),
            "hook": (scenes[0].get("on_screen") or "") if scenes else ""}
    (outdir / "info.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    log(f"\n✅ সম্পন্ন: {info['title']} ({total:.0f} সেকেন্ড)\n   {outdir}")
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="short", choices=["short", "long"])
    ap.add_argument("--category", default="auto")
    ap.add_argument("--topic", default="")
    ap.add_argument("--voice", default="male")
    ap.add_argument("--dry", action="store_true", help="ইন্টারনেট ছাড়া পরীক্ষা")
    ap.add_argument("--script", default="", help="তৈরি করা স্ক্রিপ্টের JSON (বিশেষ ভিডিও)")
    a = ap.parse_args()
    gemini.BUSY_WAITS = [300, 600, 900]  # ভিড় থাকলে ৫, ১০, ১৫ মিনিট পরে আবার
    try:
        produce(a.kind, a.category, a.topic, a.voice, a.dry, a.script)
    except Exception:
        traceback.print_exc()
        print("\n❌ ভিডিও তৈরি হয়নি — ওপরের লেখায় কারণ আছে।")
        sys.exit(1)


if __name__ == "__main__":
    main()
