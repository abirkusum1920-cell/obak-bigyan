"""সাপ্তাহিক হিসাব: গত ৭ দিনের ভিউ, দেখার সময়, সাবস্ক্রাইবার, সেরা ভিডিও,
আর কোন সময়ে পোস্ট করা ভিডিও বেশি চলছে (সকাল বনাম সন্ধ্যা)।
ফলাফল report.md-তে লেখে; workflow সেটা GitHub Issue হিসেবে খোলে।"""
import json
import os
from datetime import date, datetime, timedelta, timezone

import requests

from studio import youtube

IST = timezone(timedelta(hours=5, minutes=30))


def my_videos(channel_id, limit=50):
    j = youtube._check(requests.get(f"{youtube.API}/search", headers=youtube._h(), timeout=30, params={
        "part": "id", "forMine": "true", "type": "video", "maxResults": limit, "order": "date"}), "ভিডিও তালিকা")
    ids = [i["id"]["videoId"] for i in j.get("items", [])]
    out = []
    for k in range(0, len(ids), 50):
        v = youtube._check(requests.get(f"{youtube.API}/videos", headers=youtube._h(), timeout=30, params={
            "part": "snippet,statistics,status,contentDetails", "id": ",".join(ids[k:k + 50])}), "ভিডিও তথ্য")
        out += v.get("items", [])
    return out


def slot(published):
    t = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(IST)
    h = t.hour
    return "সকাল (৫–১১টা)" if 5 <= h < 12 else "দুপুর–বিকেল (১২–৫টা)" if 12 <= h < 18 else "সন্ধ্যা–রাত"


def facebook_section(start, end):
    """Facebook পেজের হিসাব আর কোন সময়ের Reel বেশি চলছে।"""
    import json
    import os
    out = ["# 📘 Facebook পেজ"]
    if not os.environ.get("FB_PAGE_TOKEN"):
        return out + ["Facebook চাবি পাওয়া যায়নি।"]
    try:
        from studio import facebook
        pg = facebook.page()
        out.append(f"**ফলোয়ার:** {pg.get('followers_count', 0)}")
        try:
            runs = json.load(open("state/videos.json", encoding="utf-8"))
        except Exception:
            runs = []
        fb_runs = [r for r in runs if r.get("fb_id")]
        week = [r for r in fb_runs if r.get("time", "")[:10] >= start.isoformat()]
        groups, no_plays = {}, False
        out.append(f"\n## এই সপ্তাহের Reel/ভিডিও ({len(week)}টা)")
        for r in fb_runs:
            st = facebook.video_stats(r["fb_id"])
            r["_fb"] = st
            if "plays" not in st:
                no_plays = True
        for r in sorted(week, key=lambda x: -(x["_fb"].get("plays") or 0))[:10]:
            st = r["_fb"]
            pl = f"▶️ {st['plays']} বার" if "plays" in st else ""
            out.append(f"- {pl} 👍{st.get('likes', 0)} 💬{st.get('comments', 0)} — "
                       f"[{r.get('title', '')[:60]}]({r.get('fb_url', '')}) ({r.get('time', '')})")
        recent = [r for r in fb_runs if r.get("time", "")[:10] >= (end - timedelta(days=30)).isoformat()]
        for r in recent:
            h = int(r["time"][11:13])
            k = "সকাল (৫–১১টা)" if 5 <= h < 12 else "দুপুর–বিকেল (১২–৫টা)" if 12 <= h < 18 else "সন্ধ্যা–রাত"
            groups.setdefault(k, []).append(r["_fb"].get("plays", r["_fb"].get("likes", 0)) or 0)
        out.append("\n## ⏰ Facebook-এ কোন সময়ে বেশি চলছে (গত ৩০ দিন)")
        if no_plays:
            out.append("⚠️ Reel কতবার চলেছে তা দেখার অনুমতি (read_insights) চাবিতে নেই — এখন লাইক দিয়ে তুলনা হচ্ছে।")
        if sum(len(x) for x in groups.values()) < 6:
            out.append("এখনো যথেষ্ট Reel নেই — ২–৩ সপ্তাহ পরে সঠিক তুলনা হবে।")
        else:
            for k, xs in sorted(groups.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
                out.append(f"- {k}: {len(xs)}টা, গড়ে **{sum(xs) // len(xs)}**")
    except Exception as e:
        out.append(f"⚠️ Facebook-এর হিসাব আনা যায়নি: {str(e)[:150]}")
    return out


def instagram_section(start, end):
    out = ["", "# 📸 Instagram"]
    if not os.environ.get("FB_PAGE_TOKEN"):
        return out + ["(Instagram-এর চাবি পাওয়া যায়নি)"]
    try:
        from studio import instagram
        ig = instagram.account()
        out.append(f"**@{ig.get('username')}** · **ফলোয়ার:** {ig.get('followers_count')} · **মোট পোস্ট:** {ig.get('media_count')}")
        runs = [r for r in json.loads(open("state/videos.json", encoding="utf-8").read()) if r.get("ig_id")]
        week = [r for r in runs if r.get("time", "")[:10] >= start.isoformat()]
        out.append(f"\n## এই সপ্তাহের Reel ({len(week)}টা)")
        rows = []
        for r in week:
            st = instagram.media_stats(r["ig_id"])
            rows.append((st.get("views", 0) or 0, st, r))
        for v, st, r in sorted(rows, key=lambda x: -x[0])[:10]:
            out.append(f"- 👁️ {st.get('views', '?')} · 👥 {st.get('reach', '?')} · ❤️ {st.get('likes', 0)} · "
                       f"💬 {st.get('comments', 0)} · 🔖 {st.get('saved', 0)} — [{r.get('title', '')[:60]}]({r.get('ig_url', '')})")
        if not week:
            out.append("এই সপ্তাহে Instagram-এ কোনো Reel যায়নি।")

        # কোন সময়ের Reel বেশি চলছে (গত ৩০ দিন, আমাদের পোস্টের সময় ধরে)
        month = [r for r in runs if r.get("time", "")[:10] >= (end - timedelta(days=30)).isoformat()]
        groups = {}
        for r in month:
            st = instagram.media_stats(r["ig_id"])
            h = int(r["time"][11:13])
            k = "সকাল (৫–১১টা)" if 5 <= h < 12 else "দুপুর–বিকেল (১২–৫টা)" if 12 <= h < 18 else "সন্ধ্যা–রাত"
            groups.setdefault(k, []).append(st.get("views", st.get("reach", st.get("likes", 0))) or 0)
        out.append("\n## ⏰ Instagram-এ কোন সময়ের Reel বেশি চলছে (গত ৩০ দিন)")
        if sum(len(x) for x in groups.values()) < 6:
            out.append("এখনো যথেষ্ট Reel নেই — ২–৩ সপ্তাহ পরে সঠিক তুলনা হবে।")
        else:
            for k, xs in sorted(groups.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
                out.append(f"- {k}: {len(xs)}টা, গড়ে **{sum(xs) // len(xs)}** ভিউ")

        # ফলোয়াররা কখন অনলাইন (Instagram দেয় ১০০+ ফলোয়ার হলে)
        out.append("\n## 👥 আপনার Instagram ফলোয়াররা কখন বেশি অনলাইন (ভারতীয় সময়)")
        oh = {}
        try:
            oh = instagram.online_hours()
        except Exception as e:
            print("online_followers:", e)
        if not oh:
            n = ig.get("followers_count") or 0
            out.append(f"Instagram এই তথ্য দেয় ১০০ জন ফলোয়ার হলে — এখন {n} জন। ততদিন এজেন্ট চেষ্টা চালিয়ে যাবে।")
        else:
            top = sorted(oh.items(), key=lambda kv: -kv[1])[:4]
            out.append("সবচেয়ে বেশি অনলাইন: " + ", ".join(f"**{h}টা** (গড়ে {int(v)} জন)" for h, v in top))
            ours = {6: oh.get(6, 0), 16: oh.get(16, 0)}
            best_h, best_v = top[0]
            if best_h not in (5, 6, 7, 15, 16, 17) and best_v > 1.2 * max(ours.values() or [0]):
                out.append(f"\n💡 **পরামর্শ:** এখন Reel যায় সকাল ৭:৪৫ আর সন্ধ্যা ৭টায়, কিন্তু আপনার ফলোয়াররা "
                           f"সবচেয়ে বেশি থাকেন **{best_h}টায়**। Instagram-এর পোস্ট ওই সময়ে সরাতে চাইলে Claude-কে বলুন "
                           f"(নিজে থেকে বদলানো হয়নি)।")
            else:
                out.append("✅ এখনকার পোস্টের সময় (সকাল ৭:৪৫, সন্ধ্যা ৭টা) ফলোয়ারদের অনলাইন থাকার সময়ের সাথে মোটামুটি মিলছে।")
    except Exception as e:
        out.append(f"⚠️ Instagram-এর হিসাব আনা যায়নি: {str(e)[:150]}")
    return out


def main():
    ch = youtube.my_channel()
    end = date.today()
    start = end - timedelta(days=7)
    lines = [f"# 📊 অবাক বিজ্ঞান — সাপ্তাহিক হিসাব ({start:%d/%m} থেকে {end:%d/%m})", "",
             "# ▶️ YouTube", f"**মোট সাবস্ক্রাইবার:** {ch['subscribers']} · **মোট ভিউ:** {ch['views']} · **মোট ভিডিও:** {ch['videos']}", ""]
    try:
        a = youtube.analytics(start.isoformat(), end.isoformat())
        row = (a.get("rows") or [[0] * 6])[0]
        lines += ["## এই সপ্তাহে",
                  f"- 👁️ ভিউ: **{row[0]}**",
                  f"- ⏱️ মোট দেখার সময়: **{row[1]} মিনিট**",
                  f"- 📏 গড়ে একজন দেখেছেন: **{row[2]} সেকেন্ড**",
                  f"- ➕ নতুন সাবস্ক্রাইবার: **{row[3]}**",
                  f"- 👍 লাইক: {row[4]} · 💬 কমেন্ট: {row[5]}", ""]
    except youtube.YTError as e:
        lines += [f"⚠️ অ্যানালিটিক্স পড়া যায়নি: {e}", ""]

    vids = my_videos(ch["id"])
    week = [v for v in vids if v["snippet"]["publishedAt"][:10] >= start.isoformat()]
    public = [v for v in week if v["status"]["privacyStatus"] == "public"]
    lines += [f"## ভিডিও ({len(week)}টা এই সপ্তাহে, তার মধ্যে Public {len(public)}টা)"]
    if len(public) < len(week):
        lines.append(f"⚠️ {len(week) - len(public)}টা ভিডিও Private আছে — Google Audit পাস না হওয়া পর্যন্ত এগুলো কেউ দেখতে পায় না।")
    top = sorted(week, key=lambda v: int(v["statistics"].get("viewCount", 0)), reverse=True)
    for v in top[:10]:
        s = v["statistics"]
        lines.append(f"- {s.get('viewCount', 0)} ভিউ · 👍{s.get('likeCount', 0)} — "
                     f"[{v['snippet']['title'][:70]}](https://youtu.be/{v['id']}) ({v['status']['privacyStatus']})")
    lines.append("")

    # কোন সময়ের ভিডিও বেশি চলছে (শুধু Public, গত ৩০ দিনের)
    month = [v for v in vids if v["status"]["privacyStatus"] == "public"
             and v["snippet"]["publishedAt"][:10] >= (end - timedelta(days=30)).isoformat()]
    groups = {}
    for v in month:
        groups.setdefault(slot(v["snippet"]["publishedAt"]), []).append(int(v["statistics"].get("viewCount", 0)))
    lines.append("## ⏰ কোন সময়ে পোস্ট করলে বেশি ভিউ (গত ৩০ দিন)")
    if sum(len(x) for x in groups.values()) < 6:
        lines.append("এখনো যথেষ্ট Public ভিডিও নেই — অন্তত ২–৩ সপ্তাহের তথ্য জমলে সঠিক তুলনা করা যাবে।")
    else:
        for k, xs in sorted(groups.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
            lines.append(f"- {k}: {len(xs)}টা ভিডিও, গড়ে **{sum(xs) // len(xs)}** ভিউ")
    try:
        ms = json.load(open("state/insights.json", encoding="utf-8")).get("mode_scores", {})
        if ms:
            lines.append("\n## 🎯 কোন ধরনের Short দর্শক বেশি শেষ পর্যন্ত দেখছেন")
            names = {"wonder": "🤯 চিরকালের অবাক তথ্য", "news": "📰 আজকের ঘটনার বিজ্ঞান", "useful": "💡 আজই কাজে লাগবে",
                     "scientist": "👩‍🔬 বিজ্ঞানীদের কাহিনি", "myth": "🏛️ পুরাণের কল্পনা, আজকের বিজ্ঞান"}
            for k, v in sorted(ms.items(), key=lambda kv: -kv[1]["retention_avg"]):
                lines.append(f"- {names.get(k, k)}: {v['n']}টা ভিডিও, গড়ে **{v['retention_avg']}%** দেখেছে, গড় ভিউ {v['views_avg']}")
    except Exception:
        pass
    lines += [""] + facebook_section(start, end)
    lines += instagram_section(start, end)
    try:  # কম-দেখা ভিডিওর শিরোনাম বদল আর তার ফল
        tr = json.load(open("state/title_refresh.json", encoding="utf-8"))
        if tr:
            lines += ["", "## ✏️ শিরোনাম বদলে আরেকবার সুযোগ"]
            for x in tr[-8:]:
                res = f"বদলের ৩ দিনে **+{x['gain']}** ভিউ" if "gain" in x else "ফল দেখা হবে ৩ দিন পর"
                lines.append(f"- \"{x['old'][:45]}\" → \"{x['new'][:45]}\" · আগে {x['views_before']} ভিউ · {res}")
            g = [x["gain"] for x in tr if "gain" in x]
            if g:
                lines.append(f"- মোট {len(g)}টা বদলে গড়ে +{sum(g) / len(g):.0f} ভিউ এসেছে")
    except Exception:
        pass
    lines.append("\n_এই হিসাব প্রতি রবিবার রাতে নিজে থেকে তৈরি হয়।_")
    text = "\n".join(lines)
    open("report.md", "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    main()
