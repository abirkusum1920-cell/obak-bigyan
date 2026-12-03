"""পুরোনো ভিডিও লুকোনো (মোছা নয়): YouTube-এ Private + Playlist থেকে সরানো, Facebook-এ শুধু-আমি / টাইমলাইন থেকে লুকোনো।
ব্যবহার: YT_ID=... FB_ID=... python -m studio.hide"""
import os
import requests
from studio import youtube, facebook

API = youtube.API


def yt_private(vid):
    v = youtube.video_status(vid)
    if not v:
        print(f"⚠️ YouTube ভিডিও {vid} পাওয়া গেল না")
        return
    sn = v["snippet"]
    body = {"id": vid, "snippet": {"title": sn["title"], "categoryId": sn.get("categoryId", "28"),
                                   "description": sn.get("description", ""), "tags": sn.get("tags", []),
                                   "defaultLanguage": sn.get("defaultLanguage", "bn")},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}
    r = requests.put(f"{API}/videos", params={"part": "snippet,status"}, timeout=30,
                     headers=youtube._h({"Content-Type": "application/json"}), json=body)
    youtube._check(r, "Private করা")
    print(f"✅ YouTube {vid} এখন Private")
    # সব Playlist থেকে সরানো
    j = youtube._check(requests.get(f"{API}/playlists", headers=youtube._h(), timeout=30, params={
        "part": "id", "mine": "true", "maxResults": 50}), "Playlist তালিকা")
    for p in j.get("items", []):
        items = youtube._check(requests.get(f"{API}/playlistItems", headers=youtube._h(), timeout=30, params={
            "part": "id,contentDetails", "playlistId": p["id"], "maxResults": 50}), "Playlist পড়া")
        for it in items.get("items", []):
            if it["contentDetails"]["videoId"] == vid:
                youtube._check(requests.delete(f"{API}/playlistItems", headers=youtube._h(), timeout=30,
                                               params={"id": it["id"]}), "Playlist থেকে সরানো")
                print(f"✅ Playlist {p['id']} থেকে সরানো হলো")


def fb_hide(fid):
    G, t = facebook.GRAPH, facebook.token()
    r = requests.post(f"{G}/{fid}", timeout=30, data={"privacy": '{"value":"SELF"}', "access_token": t})
    if r.ok and r.json().get("success", True):
        print(f"✅ Facebook {fid} এখন শুধু-আমি (লুকোনো)")
        return
    print(f"   privacy বদল হলো না: {r.text[:300]}")
    j = requests.get(f"{G}/{fid}", timeout=30, params={"fields": "post_id", "access_token": t}).json()
    pid = j.get("post_id") or f"{facebook.PAGE_ID}_{fid}"
    r = requests.post(f"{G}/{pid}", timeout=30, data={"is_hidden": "true", "access_token": t})
    if r.ok:
        print(f"✅ Facebook পোস্ট {pid} পেজের টাইমলাইন থেকে লুকোনো হলো")
    else:
        print(f"❌ Facebook-এ লুকোনো গেল না (কিছু মোছা হয়নি): {r.text[:300]}")


if __name__ == "__main__":
    if os.environ.get("YT_ID"):
        yt_private(os.environ["YT_ID"])
    if os.environ.get("FB_ID"):
        fb_hide(os.environ["FB_ID"])
