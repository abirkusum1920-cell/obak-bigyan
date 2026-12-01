"""দৃশ্য জোগাড় — Pexels স্টক ভিডিও/ছবি, তারপর AI ছবি, শেষে নিরাপদ বিকল্প।"""
import random
import urllib.parse

import requests
from PIL import Image, ImageDraw, ImageFilter

from . import config

UA = {"User-Agent": "obak-bigyan-studio/1.0"}
CREDITS = []  # (ধরন, নাম, লিংক) — বর্ণনায় কৃতজ্ঞতা জানাতে
_used = set()


def _download(url, path, timeout=120):
    with requests.get(url, stream=True, timeout=timeout, headers=UA) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    return path


def pexels_video(query, w, h, path, min_dur):
    if not config.PEXELS_API_KEY:
        return None
    orient = "portrait" if h > w else "landscape"
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": config.PEXELS_API_KEY},
                     params={"query": query, "orientation": orient, "per_page": 15, "size": "medium"}, timeout=30)
    if r.status_code != 200:
        print(f"  [Pexels ভিডিও] HTTP {r.status_code}")
        return None
    vids = [v for v in r.json().get("videos", []) if v["id"] not in _used]
    vids.sort(key=lambda v: (v.get("duration", 0) < min_dur, random.random()))
    for v in vids[:6]:
        files = [f for f in v.get("video_files", []) if f.get("width") and f.get("height")
                 and f.get("file_type") == "video/mp4"]
        # প্রয়োজনের কাছাকাছি মাপ, কিন্তু খুব বড় নয় (দ্রুত ডাউনলোড)
        files.sort(key=lambda f: abs(min(f["width"], f["height"]) - min(w, h)))
        if not files:
            continue
        try:
            _download(files[0]["link"], path)
            _used.add(v["id"])
            CREDITS.append(("ভিডিও", v.get("user", {}).get("name", "Pexels"), v.get("url", "https://pexels.com")))
            return path
        except Exception as e:
            print(f"  [Pexels ভিডিও] ডাউনলোড ব্যর্থ: {e}")
    return None


def pexels_photo(query, w, h, path):
    if not config.PEXELS_API_KEY:
        return None
    orient = "portrait" if h > w else "landscape"
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": config.PEXELS_API_KEY},
                     params={"query": query, "orientation": orient, "per_page": 15}, timeout=30)
    if r.status_code != 200:
        return None
    photos = [p for p in r.json().get("photos", []) if p["id"] not in _used]
    random.shuffle(photos)
    for p in photos[:4]:
        try:
            _download(p["src"]["large2x"], path)
            _used.add(p["id"])
            CREDITS.append(("ছবি", p.get("photographer", "Pexels"), p.get("url", "https://pexels.com")))
            return path
        except Exception as e:
            print(f"  [Pexels ছবি] ডাউনলোড ব্যর্থ: {e}")
    return None


def ai_image(prompt, w, h, path):
    """Pollinations — বিনা চাবিতে ফ্রি AI ছবি (দৈনিক সীমা আছে, কখনো ধীর)।"""
    full = f"{prompt}, photorealistic, cinematic lighting, ultra detailed, 8k, documentary photo, no text, no watermark"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(full)
           + f"?width={w}&height={h}&nologo=true&model=flux&seed={random.randint(1, 99999)}")
    for i in range(2):
        try:
            _download(url, path, timeout=180)
            Image.open(path).verify()
            return path
        except Exception as e:
            print(f"  [AI ছবি] চেষ্টা {i + 1} ব্যর্থ: {e}")
    return None


def fallback_card(w, h, path, seed=0):
    """কিছুই না পেলে: মহাকাশের মতো সুন্দর পটভূমি।"""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), "#0a1238")
    d = ImageDraw.Draw(im)
    for i in range(0, h, 4):
        c = int(18 + 40 * (1 - abs(i - h * 0.45) / h))
        d.line([(0, i), (w, i)], fill=(c // 2, int(c * 0.7), c + 40))
    for _ in range(260):
        x, y, r = rnd.randrange(w), rnd.randrange(h), rnd.choice([1, 1, 2, 3])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
    glow = Image.new("RGB", (w, h), "black")
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w * 0.2, h * 0.3, w * 0.8, h * 0.3 + w * 0.6], fill=(60, 120, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(w // 6))
    im = Image.blend(im, glow, 0.35)
    im.save(path, quality=92)
    return path


def get_visual(scene, idx, w, h, workdir, min_dur):
    """ফেরত দেয় (path, 'video'|'image')।"""
    q = (scene.get("search_en") or "science").strip()
    want = scene.get("visual", "stock_video")
    base = workdir / f"v{idx:02d}"
    order = {
        "stock_video": ["video", "photo", "ai"],
        "stock_photo": ["photo", "video", "ai"],
        "ai_image": ["ai", "video", "photo"],
    }.get(want, ["video", "photo", "ai"])
    for kind in order:
        try:
            if kind == "video":
                p = pexels_video(q, w, h, base.with_suffix(".mp4"), min_dur)
                if p:
                    return p, "video"
            elif kind == "photo":
                p = pexels_photo(q, w, h, base.with_suffix(".jpg"))
                if p:
                    return p, "image"
            else:
                prompt = scene.get("image_prompt_en") or q
                p = ai_image(prompt, w, h, base.with_suffix(".ai.jpg"))
                if p:
                    if not scene.get("label"):
                        scene["label"] = "AI চিত্র"
                    return p, "image"
        except Exception as e:
            print(f"  [দৃশ্য {idx}] {kind} ব্যর্থ: {e}")
    print(f"  [দৃশ্য {idx}] কোনো দৃশ্য পাওয়া গেল না — বিকল্প পটভূমি")
    return fallback_card(w, h, base.with_suffix(".bg.jpg"), idx), "image"
