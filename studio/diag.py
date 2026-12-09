"""শুধু-পড়ার তদন্ত: কয়েকটা ভিডিওর সব উপলব্ধ YouTube তথ্য পাশাপাশি।

এই ফাইল কিছু আপলোড, বদল বা মোছে না — শুধু GET দিয়ে পড়ে।
ব্যবহার: VIDEO_IDS="id1,id2" python -m studio.diag
ফলাফল: diag.json + GitHub Step Summary
"""
import json
import os
from datetime import date

import requests

from studio import youtube

PARTS = "snippet,contentDetails,status,statistics,topicDetails,processingDetails,fileDetails,suggestions"


def get_video(vid):
    r = requests.get(f"{youtube.API}/videos", headers=youtube._h(), timeout=30, params={"part": PARTS, "id": vid})
    if r.status_code != 200:
        return {"_error": f"{r.status_code}: {r.text[:300]}"}
    items = r.json().get("items") or []
    return items[0] if items else {"_error": "ভিডিও পাওয়া যায়নি"}


def report(vid, start, metrics, dimensions=None, sort=None):
    p = {"ids": "channel==MINE", "startDate": start, "endDate": date.today().isoformat(),
         "metrics": metrics, "filters": f"video=={vid}"}
    if dimensions:
        p["dimensions"] = dimensions
    if sort:
        p["sort"] = sort
    r = requests.get(youtube.ANALYTICS, headers=youtube._h(), params=p, timeout=30)
    if r.status_code != 200:
        return {"_error": f"{r.status_code}: {r.text[:300]}"}
    j = r.json()
    cols = [c["name"] for c in j.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in j.get("rows", []) or []]


def one(vid):
    v = get_video(vid)
    out = {"video_id": vid, "raw": v}
    if "_error" in v:
        return out
    start = v["snippet"]["publishedAt"][:10]
    out["totals"] = report(vid, start, "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                                       "subscribersGained,likes,shares,comments")
    out["traffic"] = report(vid, start, "views,estimatedMinutesWatched", "insightTrafficSourceType", "-views")
    out["content_type"] = report(vid, start, "views", "creatorContentType")
    out["retention_curve"] = report(vid, start, "audienceWatchRatio,relativeRetentionPerformance",
                                    "elapsedVideoTimeRatio")
    out["by_day"] = report(vid, start, "views", "day", "day")
    out["country"] = report(vid, start, "views", "country", "-views")
    return out


def brief(d):
    v = d.get("raw", {})
    if "_error" in v:
        return {"error": v["_error"]}
    sn, st, cd, fd, pd = (v.get(k, {}) for k in ("snippet", "status", "contentDetails", "fileDetails",
                                                   "processingDetails"))
    vs = (fd.get("videoStreams") or [{}])[0]
    curve = d.get("retention_curve") if isinstance(d.get("retention_curve"), list) else []
    pick = {round(r["elapsedVideoTimeRatio"], 2): round(r["audienceWatchRatio"], 2) for r in curve
            if round(r["elapsedVideoTimeRatio"], 2) in (0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 1.0)}
    return {
        "শিরোনাম": sn.get("title"), "প্রকাশ": sn.get("publishedAt"), "Category": sn.get("categoryId"),
        "ভাষা": f"{sn.get('defaultLanguage')} / অডিও {sn.get('defaultAudioLanguage')}",
        "ট্যাগ সংখ্যা": len(sn.get("tags") or []), "বিবরণ দৈর্ঘ্য": len(sn.get("description") or ""),
        "বিবরণে #Shorts": "#shorts" in (sn.get("description") or "").lower(),
        "privacy": st.get("privacyStatus"), "uploadStatus": st.get("uploadStatus"),
        "rejection/failure": st.get("rejectionReason") or st.get("failureReason"),
        "madeForKids (YouTube-এর সিদ্ধান্ত)": st.get("madeForKids"),
        "selfDeclaredMadeForKids": st.get("selfDeclaredMadeForKids"),
        "containsSyntheticMedia": st.get("containsSyntheticMedia"), "license": st.get("license"),
        "embeddable": st.get("embeddable"), "publicStatsViewable": st.get("publicStatsViewable"),
        "দৈর্ঘ্য": cd.get("duration"), "মাপ (API)": f"{vs.get('widthPixels')}x{vs.get('heightPixels')}",
        "dimension/definition": f"{cd.get('dimension')}/{cd.get('definition')}",
        "licensedContent (কপিরাইট-দাবি করা কনটেন্ট)": cd.get("licensedContent"),
        "contentRating (বয়স-সীমা)": cd.get("contentRating"), "regionRestriction": cd.get("regionRestriction"),
        "processing": pd.get("processingStatus"), "processingFailure": pd.get("processingFailureReason"),
        "fileDetails ফাইল": f"{fd.get('fileName')} · {fd.get('fileType')} · {fd.get('container')}",
        "suggestions (YouTube-এর পরামর্শ/সতর্কতা)": v.get("suggestions") or "নেই/পাওয়া যায়নি",
        "topic": (v.get("topicDetails") or {}).get("topicCategories"),
        "statistics": v.get("statistics"),
        "Analytics মোট": d.get("totals"), "ট্রাফিক উৎস": d.get("traffic"),
        "কনটেন্ট ধরন (Analytics)": d.get("content_type"),
        "ধরে রাখা (ভিডিওর অংশ → দর্শক অনুপাত)": pick or d.get("retention_curve"),
        "দিন অনুযায়ী ভিউ": d.get("by_day"), "দেশ": d.get("country"),
    }


def main():
    ids = [x.strip() for x in os.environ.get("VIDEO_IDS", "").split(",") if x.strip()]
    full = [one(v) for v in ids]
    json.dump(full, open("diag.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lines = ["### 🔎 শুধু-পড়ার তদন্ত (কিছু বদলানো হয়নি)"]
    for d in full:
        lines.append(f"\n#### 🎬 {d['video_id']}")
        for k, val in brief(d).items():
            lines.append(f"- **{k}**: {json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val}")
    text = "\n".join(lines)
    print(text)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
