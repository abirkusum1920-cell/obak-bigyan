"""বাস্তব বাদ্যযন্ত্রের মিউজিক — Kevin MacLeod (incompetech.com), Creative Commons BY 4.0।
প্রতিটা ট্র্যাক মেজাজ অনুযায়ী ভাগ করা। ব্যবহার করলে বর্ণনায় কৃতজ্ঞতা দিতে হয় (সিস্টেম নিজেই দেয়)।"""
import os
import random
import urllib.parse
from pathlib import Path

import requests

BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"
CACHE = Path(os.environ.get("MUSIC_CACHE", Path.home() / ".cache" / "obak-music"))
LICENSE = ("Licensed under Creative Commons: By Attribution 4.0 License "
           "http://creativecommons.org/licenses/by/4.0/")

MOODS = {
    # রহস্য / টানটান
    "mystery": ["Investigations", "Hitman", "Darkest Child", "Echoes of Time v2", "Mistake the Getaway",
                "Long Note Four", "Unseen Horrors", "Ossuary 6 - Air", "The Path of the Goblin King"],
    # বিস্ময় / মহাকাশ / স্বপ্নময়
    "wonder": ["Lightless Dawn", "Floating Cities", "Dreamy Flashback", "Interloper", "Bathed in the Light",
               "Ethereal Relaxation", "Spacial Winds", "Comfortable Mystery 4", "Dream Culture"],
    # জোরালো / এপিক / চমক
    "epic": ["Volatile Reaction", "Movement Proposition", "Five Armies", "Heroic Age", "Impact Prelude",
             "Impact Moderato", "Clash Defiant", "Prelude and Action", "Exhilarate", "Killers", "Achilles"],
    # মজা / চনমনে
    "fun": ["Sneaky Snitch", "Fluffing a Duck", "Monkeys Spinning Monkeys", "Life of Riley", "Carefree",
            "Pixel Peeker Polka - faster", "Cipher", "Funk Game Loop", "Wallpaper"],
    # শান্ত / অনুপ্রেরণা / শেষ
    "calm": ["Inspired", "Wholesome", "Fearless First", "Heartwarming", "Easy Lemon", "Healing",
             "Local Forecast - Elevator", "Dreams Become Real"],
}
ALIASES = {"suspense": "mystery", "curious": "mystery", "space": "wonder", "awe": "wonder", "amazing": "wonder",
           "action": "epic", "shock": "epic", "intense": "epic", "powerful": "epic", "happy": "fun",
           "playful": "fun", "inspiring": "calm", "hopeful": "calm", "ending": "calm", "sad": "calm"}


def norm_mood(m):
    m = (m or "").strip().lower()
    return m if m in MOODS else ALIASES.get(m, "wonder")


def fetch(name):
    """ট্র্যাক ডাউনলোড (একবার নামালে ক্যাশে থাকে)। না পেলে None।"""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (name.replace("/", "_") + ".mp3")
    if path.exists() and path.stat().st_size > 200_000:
        return path
    url = BASE + urllib.parse.quote(name) + ".mp3"
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0 (obak-bigyan-studio)"})
        if r.status_code == 200 and len(r.content) > 200_000 and r.content[:3] in (b"ID3", b"\xff\xfb", b"\xff\xf3"):
            path.write_bytes(r.content)
            return path
        print(f"  [মিউজিক] '{name}' পাওয়া গেল না (HTTP {r.status_code})")
    except Exception as e:
        print(f"  [মিউজিক] '{name}' ডাউনলোড ব্যর্থ: {e}")
    return None


def pick(mood, avoid=()):
    names = [n for n in MOODS[norm_mood(mood)] if n not in avoid]
    random.shuffle(names)
    for n in names:
        p = fetch(n)
        if p:
            return n, p
    return None, None


def credit_line(names):
    names = sorted(set(n for n in names if n))
    if not names:
        return ""
    return ("🎵 মিউজিক: " + ", ".join(f'"{n}"' for n in names)
            + " — Kevin MacLeod (incompetech.com). " + LICENSE)


if __name__ == "__main__":  # সব ট্র্যাক যাচাই
    ok = 0
    for mood, names in MOODS.items():
        for n in names:
            p = fetch(n)
            print(("✓" if p else "✗"), mood, n)
            ok += bool(p)
    print(f"মোট পাওয়া গেছে: {ok}")
