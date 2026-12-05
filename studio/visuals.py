"""দৃশ্য জোগাড় — Pexels স্টক ভিডিও/ছবি, তারপর AI ছবি, শেষে নিরাপদ বিকল্প।"""
import random
import urllib.parse

import requests
from PIL import Image, ImageDraw, ImageFilter

from . import config

UA = {"User-Agent": "obak-bigyan-studio/1.0 (https://github.com/abirkusum1920-cell/obak-bigyan)"}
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
            CREDITS.append(("ভিডিও", v.get("user", {}).get("name", "") + " (Pexels)", v.get("url", "https://pexels.com")))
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
            CREDITS.append(("ছবি", p.get("photographer", "") + " (Pexels)", p.get("url", "https://pexels.com")))
            return path
        except Exception as e:
            print(f"  [Pexels ছবি] ডাউনলোড ব্যর্থ: {e}")
    return None


GENERIC = {"photo", "image", "close", "closeup", "macro", "view", "scene", "with", "from", "under", "inside", "glowing",
           "blue", "red", "light", "dark", "background", "realistic", "underwater", "fast", "slow", "shot", "video",
           "footage", "cinematic", "the", "and", "into", "over", "near"}


def keywords(query):
    ks = [k for k in query.lower().split() if len(k) > 3 and k not in GENERIC]
    return ks or query.lower().split()


def relevance(tags, query):
    """কতগুলো খোঁজার-শব্দ ক্লিপের ট্যাগে মিলছে"""
    t = (tags or "").lower()
    return sum(1 for k in keywords(query) if k in t or k.rstrip("s") in t)


def relevant(tags, query):
    return relevance(tags, query) > 0


def pixabay_video(query, w, h, path, min_dur):
    """Pixabay — ফ্রি চলমান ভিডিও (বাণিজ্যিক ব্যবহারও বৈধ)।"""
    if not config.PIXABAY_API_KEY:
        return None
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": query[:90], "per_page": 20, "safesearch": "true"})
    if r.status_code != 200:
        print(f"  [Pixabay ভিডিও] HTTP {r.status_code}")
        return None
    hits = [v for v in r.json().get("hits", []) if ("pb", v["id"]) not in _used and relevant(v.get("tags"), query)]
    vertical = h > w
    # খাড়া ভিডিওর জন্য খাড়া ক্লিপ আগে, তারপর যথেষ্ট লম্বা ক্লিপ
    hits.sort(key=lambda v: (-relevance(v.get("tags"), query),  # বেশি শব্দ মেলা ক্লিপ আগে
                             ((v["videos"].get("medium") or {}).get("height", 0) >
                              (v["videos"].get("medium") or {}).get("width", 1)) != vertical,
                             v.get("duration", 0) < min_dur))
    for v in hits[:6]:
        vids = v.get("videos", {})
        f = next((vids[k] for k in ("large", "medium", "small") if vids.get(k, {}).get("url")
                  and min(vids[k].get("width", 0), vids[k].get("height", 0)) >= 540), None)
        if not f:
            continue
        try:
            _download(f["url"], path)
            _used.add(("pb", v["id"]))
            CREDITS.append(("ভিডিও", f"{v.get('user', '')} (Pixabay)", v.get("pageURL", "https://pixabay.com")))
            return path
        except Exception as e:
            print(f"  [Pixabay ভিডিও] ডাউনলোড ব্যর্থ: {e}")
    return None


def pixabay_photo(query, w, h, path):
    if not config.PIXABAY_API_KEY:
        return None
    r = requests.get("https://pixabay.com/api/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": query[:90], "image_type": "photo", "per_page": 20, "safesearch": "true",
        "orientation": "vertical" if h > w else "horizontal"})
    if r.status_code != 200:
        return None
    for p in [x for x in r.json().get("hits", []) if ("pbp", x["id"]) not in _used
              and relevant(x.get("tags"), query)][:4]:
        try:
            _download(p["largeImageURL"], path)
            _used.add(("pbp", p["id"]))
            CREDITS.append(("ছবি", f"{p.get('user', '')} (Pixabay)", p.get("pageURL", "https://pixabay.com")))
            return path
        except Exception as e:
            print(f"  [Pixabay ছবি] ডাউনলোড ব্যর্থ: {e}")
    return None


def _strip_html(t):
    import re
    return re.sub(r"<[^>]+>", "", t or "").strip()


def commons_image(query, w, h, path):
    """Wikimedia Commons — বিনা চাবিতে আসল ছবি (মুক্ত লাইসেন্স, কৃতজ্ঞতা বর্ণনায় দেওয়া হয়)।"""
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
        "gsrsearch": f"filetype:bitmap {query}", "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime", "iiurlwidth": max(w, h)})
    if r.status_code != 200:
        return None
    pages = list((r.json().get("query") or {}).get("pages", {}).values())
    pages.sort(key=lambda p: p.get("index", 99))
    # প্রাসঙ্গিকতা: ছবির নামে খোঁজার মূল শব্দ থাকতেই হবে; বই/জার্নাল/জাহাজ ইত্যাদি বাদ
    generic = {"photo", "image", "close", "closeup", "macro", "view", "scene", "with", "from", "under", "inside",
               "glowing", "blue", "red", "light", "dark", "background", "realistic", "underwater", "fast", "slow"}
    keys = [k for k in query.lower().split() if len(k) > 3 and k not in generic] or query.lower().split()
    bad = ("cover", "journal", "book", "magazine", "logo", "map", "flag", "stamp", "yacht", "ship", "poster", "page")
    pages = [p for p in pages if any(k in p["title"].lower() for k in keys)
             and not any(b in p["title"].lower() for b in bad)]
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png") or min(ii.get("width", 0), ii.get("height", 0)) < 700:
            continue
        if pg["title"] in _used:
            continue
        meta = ii.get("extmetadata", {})
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        if lic and not any(k in lic for k in ("CC", "Public domain", "PD", "GFDL")):
            continue
        try:
            _download(ii.get("thumburl") or ii["url"], path)
            Image.open(path).verify()
            _used.add(pg["title"])
            artist = _strip_html((meta.get("Artist") or {}).get("value", ""))[:60] or "Wikimedia Commons"
            CREDITS.append(("ছবি", f"{artist} ({lic or 'Wikimedia'})", ii.get("descriptionurl", "")))
            return path
        except Exception as e:
            print(f"  [Commons] ডাউনলোড ব্যর্থ: {e}")
    return None


def nasa_image(query, w, h, path):
    """NASA ছবির ভাণ্ডার — মহাকাশের আসল ছবি, বিনা চাবিতে।"""
    r = requests.get("https://images-api.nasa.gov/search", headers=UA, timeout=30,
                     params={"q": query, "media_type": "image", "page_size": 15})
    if r.status_code != 200:
        return None
    for it in r.json().get("collection", {}).get("items", [])[:10]:
        data = (it.get("data") or [{}])[0]
        nid = data.get("nasa_id")
        if not nid or nid in _used:
            continue
        try:
            a = requests.get(f"https://images-api.nasa.gov/asset/{nid}", headers=UA, timeout=30).json()
            urls = [x["href"] for x in a.get("collection", {}).get("items", [])]
            best = next((u for u in urls if "~large" in u), None) or next((u for u in urls if "~orig.jpg" in u), None)
            if not best:
                continue
            _download(best.replace("http://", "https://"), path)
            Image.open(path).verify()
            _used.add(nid)
            CREDITS.append(("ছবি", "NASA", f"https://images.nasa.gov/details/{nid}"))
            return path
        except Exception as e:
            print(f"  [NASA] ব্যর্থ: {e}")
    return None


SPACE_WORDS = ("space", "planet", "galaxy", "black hole", "moon", "mars", "star", "nebula", "earth from",
               "astronaut", "rocket", "sun ", "solar", "orbit", "universe", "comet", "satellite", "jupiter", "saturn")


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
    spacey = any(k in q.lower() for k in SPACE_WORDS)
    order = {
        "stock_video": ["video", "photo", "commons", "ai"],
        "stock_photo": ["photo", "video", "commons", "ai"],
        "ai_image": ["ai", "video", "photo", "commons"],
    }.get(want, ["video", "photo", "commons", "ai"])
    if spacey:
        order.insert(order.index("commons"), "nasa")
    def done(p, k, ai=False):
        if not ai:
            scene["label"] = ""  # আসল ফুটেজ/ছবি — "AI চিত্র" লেখা লাগবে না
        return p, k

    for kind in order:
        try:
            if kind == "video":
                p = (pixabay_video(q, w, h, base.with_suffix(".mp4"), min_dur)
                     or pexels_video(q, w, h, base.with_suffix(".mp4"), min_dur))
                if not p and len(q.split()) > 2:  # কম শব্দে আবার খোঁজ
                    p = pixabay_video(" ".join(q.split()[:2]), w, h, base.with_suffix(".mp4"), min_dur)
                if p:
                    return done(p, "video")
            elif kind == "photo":
                p = pixabay_photo(q, w, h, base.with_suffix(".jpg")) or pexels_photo(q, w, h, base.with_suffix(".jpg"))
                if p:
                    return done(p, "image")
            elif kind == "commons":
                p = commons_image(q, w, h, base.with_suffix(".wm.jpg"))
                if not p and len(q.split()) > 2:  # কম শব্দে আবার খোঁজ
                    p = commons_image(" ".join(q.split()[:2]), w, h, base.with_suffix(".wm.jpg"))
                if p:
                    return done(p, "image")
            elif kind == "nasa":
                p = nasa_image(q, w, h, base.with_suffix(".nasa.jpg"))
                if p:
                    return done(p, "image")
            else:
                prompt = scene.get("image_prompt_en") or q
                p = ai_image(prompt, w, h, base.with_suffix(".ai.jpg"))
                if p:
                    if not scene.get("label"):
                        scene["label"] = "AI চিত্র"
                    return done(p, "image", ai=True)
        except Exception as e:
            print(f"  [দৃশ্য {idx}] {kind} ব্যর্থ: {e}")
    print(f"  [দৃশ্য {idx}] কোনো দৃশ্য পাওয়া গেল না — বিকল্প পটভূমি")
    return fallback_card(w, h, base.with_suffix(".bg.jpg"), idx), "image"
