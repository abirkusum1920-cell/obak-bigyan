"""নতুন ভিডিও এলেই Instagram আর Facebook-এর Story-তে প্রচার — পুরোনো দর্শক যেন ফিরে আসেন।

- Short: ভিডিওর প্রথম ১৫ সেকেন্ডের খাড়া ঝলক (story.mp4)
- বড় ভিডিও: থাম্বনেইল দিয়ে খাড়া ছবি (story.jpg)
ফাইল Release-এ থাকে, সেখানকার সর্বজনীন লিংক দিয়ে Instagram/Facebook নিজেরাই নিয়ে নেয়।

ব্যবহার:
  python -m studio.stories build <folder>        # ভিডিও তৈরির সময়
  python -m studio.stories post <folder>         # পোস্টের পরে (RELEASE_TAG লাগে)
  python -m studio.stories release <TAG>         # পুরোনো Release থেকে Story (পরীক্ষা/হাতে)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

from studio import facebook, instagram

STORY_SECONDS = 15


def build(folder, kind=None):
    d = Path(folder)
    if kind is None:
        kind = json.loads((d / "info.json").read_text(encoding="utf-8")).get("kind", "short")
    if kind == "short" and (d / "video.mp4").exists():
        out = d / "story.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(d / "video.mp4"), "-t", str(STORY_SECONDS),
                        "-vf", f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
                               f"fade=t=out:st={STORY_SECONDS - 0.8}:d=0.8",
                        "-af", f"afade=t=out:st={STORY_SECONDS - 1}:d=1",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)], check=True)
        return out
    if (d / "thumbnail.jpg").exists():
        out = d / "story.jpg"
        # খাড়া পটভূমি: ঝাপসা বড় থাম্বনেইল, মাঝখানে আসল থাম্বনেইল
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(d / "thumbnail.jpg"), "-filter_complex",
                        "[0]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:3,"
                        "eq=brightness=-0.15[bg];[0]scale=1000:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2",
                        "-q:v", "3", str(out)], check=True)
        return out
    return None


def _ig_story(url, is_video):
    ig = instagram.account()
    data = {"media_type": "STORIES", "access_token": instagram.token()}
    data["video_url" if is_video else "image_url"] = url
    cid = instagram._ok(requests.post(f"{instagram.GRAPH}/{ig['id']}/media", timeout=60, data=data),
                        "Instagram Story তৈরি")["id"]
    if is_video:
        instagram._wait(cid)
    else:
        time.sleep(5)
    pub = instagram._ok(requests.post(f"{instagram.GRAPH}/{ig['id']}/media_publish", timeout=60, data={
        "creation_id": cid, "access_token": instagram.token()}), "Instagram Story প্রকাশ")
    return pub.get("id")


def _fb_story(url, is_video):
    G, P, t = facebook.GRAPH, facebook.PAGE_ID, facebook.token()
    if not is_video:
        ph = facebook._ok(requests.post(f"{G}/{P}/photos", timeout=60, data={
            "url": url, "published": "false", "access_token": t}), "Facebook Story ছবি তোলা")
        j = facebook._ok(requests.post(f"{G}/{P}/photo_stories", timeout=60, data={
            "photo_id": ph["id"], "access_token": t}), "Facebook Story প্রকাশ")
        return j.get("post_id") or j.get("id")
    st = facebook._ok(requests.post(f"{G}/{P}/video_stories", timeout=60, data={
        "upload_phase": "start", "access_token": t}), "Facebook Story শুরু")
    vid, up = st["video_id"], st["upload_url"]
    facebook._ok(requests.post(up, timeout=120, headers={"Authorization": f"OAuth {t}", "file_url": url}),
                 "Facebook Story ভিডিও পাঠানো")
    for _ in range(3):
        try:
            j = facebook._ok(requests.post(f"{G}/{P}/video_stories", timeout=60, data={
                "upload_phase": "finish", "video_id": vid, "access_token": t}), "Facebook Story প্রকাশ")
            return j.get("post_id") or vid
        except facebook.FBError as e:
            last = e
            time.sleep(20)  # ভিডিও তখনো প্রসেস হচ্ছে
    raise last


def post_urls(url, is_video):
    res = {}
    for name, fn in (("instagram", _ig_story), ("facebook", _fb_story)):
        try:
            res[name] = {"ok": True, "id": fn(url, is_video)}
            print(f"✅ {name} Story পোস্ট হয়েছে")
        except Exception as e:
            res[name] = {"ok": False, "error": str(e)[:300]}
            print(f"⚠️ {name} Story হলো না: {str(e)[:300]}")
    return res


def post(folder):
    d = Path(folder)
    tag, repo = os.environ.get("RELEASE_TAG", ""), os.environ.get("GITHUB_REPOSITORY", "")
    f = next((p for p in (d / "story.mp4", d / "story.jpg") if p.exists()), None)
    if not (f and tag and repo):
        print("ℹ️ Story-র ফাইল বা Release নেই — বাদ")
        return {}
    url = f"https://github.com/{repo}/releases/download/{tag}/{tag}-story{f.suffix}"
    res = post_urls(url, f.suffix == ".mp4")
    (d / "stories.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a", encoding="utf-8") as fh:
            fh.write("### 📣 Story: " + " · ".join(f"{k} {'✅' if v.get('ok') else '⚠️'}" for k, v in res.items()) + "\n")
    return res


def from_release(tag):
    """পুরোনো Release-এর ভিডিও থেকে Story বানিয়ে Release-এ রেখে পোস্ট করা"""
    repo = os.environ["GITHUB_REPOSITORY"]
    d = Path("story_tmp")
    d.mkdir(exist_ok=True)
    subprocess.run(["gh", "release", "download", tag, "-R", repo, "-D", str(d), "-p", f"{tag}.mp4", "-p",
                    "thumbnail.jpg", "--clobber"], check=True)
    (d / f"{tag}.mp4").rename(d / "video.mp4")
    h = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(d / "video.mp4")], capture_output=True, text=True).stdout.strip()
    w, hh = (int(x) for x in h.split(",")[:2])
    f = build(d, "short" if hh > w else "long")
    asset = d / f"{tag}-story{f.suffix}"
    f.rename(asset)
    subprocess.run(["gh", "release", "upload", tag, str(asset), "-R", repo, "--clobber"], check=True)
    os.environ["RELEASE_TAG"] = tag
    f2 = d / f"story{asset.suffix}"
    asset.rename(f2)
    return post(d)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "build":
        print(build(sys.argv[2]))
    elif cmd == "post":
        post(sys.argv[2])
    elif cmd == "release":
        from_release(sys.argv[2])
    else:
        print(__doc__)
