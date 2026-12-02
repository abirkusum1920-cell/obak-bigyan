"""বিশেষ ভিডিও সামনে রাখা: YouTube-এ চ্যানেল ট্রেলার (নতুন দর্শকের জন্য), Facebook-এ পেজের ওপরে pin।"""
import os
import sys

import requests

from studio import facebook, youtube


def yt_trailer(video_id):
    j = youtube._check(requests.get(f"{youtube.API}/channels", headers=youtube._h(), timeout=30,
                                    params={"part": "brandingSettings", "mine": "true"}), "চ্যানেল সেটিং")
    ch = j["items"][0]
    b = ch.get("brandingSettings", {})
    b.setdefault("channel", {})["unsubscribedTrailer"] = video_id
    youtube._check(requests.put(f"{youtube.API}/channels", params={"part": "brandingSettings"}, timeout=30,
                                headers=youtube._h({"Content-Type": "application/json"}),
                                json={"id": ch["id"], "brandingSettings": b}), "ট্রেলার বসানো")
    print("✅ YouTube: চ্যানেল ট্রেলার বসানো হয়েছে (যারা এখনো সাবস্ক্রাইব করেননি, চ্যানেলে ঢুকলে প্রথমে এটা দেখবেন)")


def fb_pin(video_id):
    t = facebook.token()
    v = requests.get(f"{facebook.GRAPH}/{video_id}", params={"fields": "post_id", "access_token": t}, timeout=30).json()
    pg = facebook.page()
    post = v.get("post_id")
    tries = [f"{pg['id']}_{post}"] if post else []
    tries.append(video_id)
    for pid in tries:
        r = requests.post(f"{facebook.GRAPH}/{pid}", data={"is_pinned": "true", "access_token": t}, timeout=30)
        print("   চেষ্টা", pid, r.status_code, r.text[:200])
        if r.status_code == 200 and "error" not in r.text:
            print("✅ Facebook: পেজের ওপরে pin হয়েছে")
            return True
    print("⚠️ Facebook: API দিয়ে pin করা গেল না — অ্যাপ থেকে হাতে করতে হবে")
    return False


if __name__ == "__main__":
    yt, fb = (sys.argv[1:] + ["", ""])[:2]
    if yt:
        try:
            yt_trailer(yt)
        except Exception as e:
            print("⚠️ YouTube ট্রেলার:", str(e)[:300])
    if fb:
        fb_pin(fb)
