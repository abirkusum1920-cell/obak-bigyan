"""কম-দেখা ভিডিওর শিরোনাম বদলে আরেকবার সুযোগ দেওয়া — আর বদলে কাজ হলো কি না মাপা।

- ৪৮ ঘণ্টা থেকে ৭ দিন বয়সী YouTube ভিডিও, যার ভিউ একই ধরনের (Short/বড়) ভিডিওর মাঝামাঝি ভিউয়ের
  অর্ধেকেরও কম — তার শিরোনাম বদলে দেয় স্ক্রিপ্ট লেখার সময় তৈরি বিকল্প শিরোনাম দিয়ে (Gemini লাগে না)।
- প্রতিটা ভিডিওর শিরোনাম একবারই বদলায়; প্রতিবার সর্বোচ্চ ২টা।
- ৩ দিন পর দেখে নেয় বদলের পর ভিউ কত বাড়ল (state/title_refresh.json) — সাপ্তাহিক রিপোর্টে যায়।
"""
import datetime as dt
import json
import os
import re
import statistics
from pathlib import Path

import requests

from studio import youtube

STATE = Path("state/title_refresh.json")
VIDEOS = Path("state/videos.json")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MAX_PER_RUN = 2


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def stats(ids):
    out = {}
    for i in range(0, len(ids), 50):
        j = youtube._check(requests.get(f"{youtube.API}/videos", headers=youtube._h(), timeout=30, params={
            "part": "statistics,snippet", "id": ",".join(ids[i:i + 50])}), "ভিডিওর হিসাব")
        for it in j.get("items", []):
            out[it["id"]] = it
    return out


def alternatives(release):
    repo = os.environ.get("GITHUB_REPOSITORY", "abirkusum1920-cell/obak-bigyan")
    try:
        r = requests.get(f"https://github.com/{repo}/releases/download/{release}/seo_bn.txt", timeout=30)
        if r.status_code != 200:
            return []
        m = re.search(r"🔁 বিকল্প টাইটেল:\n((?:- .*\n?)+)", r.text)
        return [x[2:].strip() for x in (m.group(1).splitlines() if m else []) if x.startswith("- ") and x[2:].strip()]
    except Exception:
        return []


def main():
    now = dt.datetime.now(IST)
    vids = [v for v in load(VIDEOS, []) if v.get("video_id") and not v.get("replaced") and v.get("time")]
    state = load(STATE, [])
    done_ids = {x["video_id"] for x in state}
    for v in vids:
        v["_age"] = (now - dt.datetime.strptime(v["time"], "%Y-%m-%d %H:%M").replace(tzinfo=IST)).total_seconds() / 3600
    st = stats([v["video_id"] for v in vids if v["_age"] < 24 * 30])
    log = []

    # ক) আগের বদলগুলোর ফল মাপা (৩ দিন পর)
    for x in state:
        if "views_after" not in x:
            at = dt.datetime.fromisoformat(x["at"])
            if (now - at).total_seconds() >= 72 * 3600 and x["video_id"] in st:
                x["views_after"] = int(st[x["video_id"]]["statistics"].get("viewCount", 0))
                x["gain"] = x["views_after"] - x["views_before"]
                log.append(f"- 📈 \"{x['new'][:50]}\": বদলের ৩ দিনে +{x['gain']} ভিউ")

    # খ) নতুন করে কম-দেখা ভিডিও খোঁজা
    changed = 0
    for kind in ("short", "long"):
        pool = [v for v in vids if v.get("kind") == kind and v["_age"] >= 48 and v["video_id"] in st]
        views = {v["video_id"]: int(st[v["video_id"]]["statistics"].get("viewCount", 0)) for v in pool}
        if len(views) < 3:
            continue
        med = statistics.median(views.values())
        bar = max(10, med * 0.5)
        for v in sorted(pool, key=lambda v: views[v["video_id"]]):
            if changed >= MAX_PER_RUN:
                break
            vid = v["video_id"]
            if vid in done_ids or v["_age"] > 24 * 7 or views[vid] >= bar or not v.get("release"):
                continue
            sn = st[vid]["snippet"]
            cur = sn["title"]
            suffix = cur[cur.index(" | "):] if " | " in cur else ""
            base = cur[: len(cur) - len(suffix)] if suffix else cur
            alts = [a for a in alternatives(v["release"]) if a.strip() != base.strip()]
            if not alts:
                continue
            new = alts[0] + suffix if len(alts[0] + suffix) <= 100 else alts[0][:100]
            body = {"id": vid, "snippet": {"title": new, "categoryId": sn.get("categoryId", "28"),
                                           "description": sn.get("description", ""), "tags": sn.get("tags", []),
                                           "defaultLanguage": sn.get("defaultLanguage", "bn"),
                                           "defaultAudioLanguage": sn.get("defaultAudioLanguage", "bn")}}
            try:
                youtube._check(requests.put(f"{youtube.API}/videos", params={"part": "snippet"}, timeout=30,
                                            headers=youtube._h({"Content-Type": "application/json"}), json=body),
                               "শিরোনাম বদল")
            except Exception as e:
                print("⚠️ শিরোনাম বদল হলো না:", e)
                continue
            state.append({"video_id": vid, "kind": kind, "old": cur, "new": new, "views_before": views[vid],
                          "median": med, "at": now.isoformat(timespec="minutes")})
            done_ids.add(vid)
            changed += 1
            log.append(f"- ✏️ {views[vid]} ভিউ (সাধারণত {med:.0f}) — \"{cur[:45]}\" → \"{new[:45]}\"")

    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    msg = "### ✏️ কম-দেখা ভিডিওর শিরোনাম\n" + ("\n".join(log) or "- এবার কিছু বদলানোর দরকার হয়নি")
    print(msg)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(msg + "\n")


if __name__ == "__main__":
    main()
