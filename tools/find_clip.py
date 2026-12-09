"""শুধু-পড়ার খোঁজ: ভিডিওর একটা সময়ের দৃশ্য কোন Pixabay/Pexels ক্লিপ থেকে এসেছে — ছবির মিল দেখে।
কিছু আপলোড, বদল বা মোছে না।
ব্যবহার: python tools/find_clip.py <video.mp4> <সেকেন্ড,সেকেন্ড,...> "<খোঁজার শব্দ|শব্দ|...>" "<id,id,...>"
"""
import io
import os
import subprocess
import sys

import requests
from PIL import Image

PB = os.environ.get("PIXABAY_API_KEY", "")
PX = os.environ.get("PEXELS_API_KEY", "")


def dhash(im, n=16):
    g = im.convert("L").resize((n + 1, n))
    px = list(g.getdata())
    return [px[r * (n + 1) + c] > px[r * (n + 1) + c + 1] for r in range(n) for c in range(n)]


def dist(a, b):
    return sum(x != y for x, y in zip(a, b))


def frame(video, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1", "-f", "image2pipe",
                          "-vcodec", "png", "-"], capture_output=True).stdout
    return Image.open(io.BytesIO(out))


def crop_center(im, ratio):
    """আমাদের ভিডিওতে ক্লিপ কেটে বসানো হয় — তুলনার আগে একই অনুপাতে মাঝখান কাটা"""
    w, h = im.size
    if w / h > ratio:
        nw = int(h * ratio)
        return im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    nh = int(w / ratio)
    return im.crop((0, (h - nh) // 2, w, (h + nh) // 2))


def candidates(queries, ids):
    seen = {}
    for q in queries:
        if PB:
            r = requests.get("https://pixabay.com/api/videos/", params={"key": PB, "q": q, "per_page": 100}, timeout=30)
            for v in r.json().get("hits", []) if r.ok else []:
                seen[v["pageURL"]] = v["videos"].get("tiny", {}).get("thumbnail") or v["videos"].get("small", {}).get("thumbnail")
        if PX:
            r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": PX},
                             params={"query": q, "per_page": 80}, timeout=30)
            for v in r.json().get("videos", []) if r.ok else []:
                seen[v["url"]] = v.get("image")
    for i in ids:
        if PB and i:
            r = requests.get("https://pixabay.com/api/videos/", params={"key": PB, "id": i}, timeout=30)
            for v in r.json().get("hits", []) if r.ok else []:
                seen[v["pageURL"]] = v["videos"].get("tiny", {}).get("thumbnail") or v["videos"].get("small", {}).get("thumbnail")
    return {k: v for k, v in seen.items() if v}


def main():
    video, times, queries, ids = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else ""
    frames = [frame(video, float(t)) for t in times.split(",")]
    cands = candidates([q for q in queries.split("|") if q], [i for i in ids.split(",") if i.strip()])
    print(f"মোট {len(cands)}টা সম্ভাব্য ক্লিপ মিলিয়ে দেখা হচ্ছে…")
    scores = []
    for url, thumb in cands.items():
        try:
            im = Image.open(io.BytesIO(requests.get(thumb, timeout=20).content)).convert("RGB")
        except Exception:
            continue
        best = 999
        for f in frames:
            fr = f.convert("RGB")
            a = dhash(crop_center(im, fr.size[0] / fr.size[1]))
            best = min(best, dist(a, dhash(fr)))
        scores.append((best, url))
    scores.sort()
    lines = ["### 🔎 ছবির মিল (কম সংখ্যা = বেশি মিল; ০–৫০ হলে প্রায় নিশ্চিত, ৯০+ মানে মেলেনি)"]
    lines += [f"- {d} · {u}" for d, u in scores[:12]]
    text = "\n".join(lines)
    print(text)
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        open(s, "a", encoding="utf-8").write(text + "\n")


if __name__ == "__main__":
    main()
