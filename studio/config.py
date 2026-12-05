"""অবাক বিজ্ঞান — সাধারণ সেটিংস।"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "out"

CHANNEL_NAME = "অবাক বিজ্ঞান"
CHANNEL_HANDLE = "@obakbigyan"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()

# Gemini মডেল — প্রথমটা না চললে পরেরটা চেষ্টা করবে
GEMINI_MODELS = [m.strip() for m in os.environ.get(
    "GEMINI_MODELS", "gemini-flash-latest,gemini-3.5-flash,gemini-flash-lite-latest,gemini-3.5-flash-lite").split(",") if m.strip()]

# বাংলা কণ্ঠ (Microsoft Edge-এর ফ্রি নিউরাল কণ্ঠ)
# প্রতিটা কণ্ঠের জন্য: আগে Gemini-TTS, না চললে Edge কণ্ঠ
MALE_VOICE = os.environ.get("MALE_VOICE", "Charon").strip() or "Charon"
VOICES = {
    "male": [("gemini", MALE_VOICE), ("edge", "bn-IN-BashkarNeural")],
    "female": [("gemini", "Kore"), ("edge", "bn-IN-TanishaaNeural")],
}

FPS = 30
FORMATS = {
    # Shorts: খাড়া ভিডিও
    "short": {"w": 1080, "h": 1920, "min_sec": 60, "max_sec": 90, "scenes": "6 থেকে 9", "words": "105 থেকে 125 (শেষের পরের-পর্ব ও ফলো-কথা বাদে, সেটা আলাদা যোগ হবে)"},
    # বড় ভিডিও: চওড়া
    "long": {"w": 1920, "h": 1080, "min_sec": 600, "max_sec": 900, "scenes": "35 থেকে 50", "words": "1300 থেকে 1900"},
}

# ধারাবাহিক সিরিজ — দর্শক পরের পর্ব দেখতে ফলো করে
SERIES = {
    "science": ["রোজকার বিজ্ঞান", "আজকের খবরের বিজ্ঞান", "বিজ্ঞানীদের অবাক কাহিনি", "পুরাণের কল্পনা, আজকের বিজ্ঞান",
                "অবাক প্রাণী", "মহাকাশের রহস্য", "শরীরের অবাক কাণ্ড",
                "প্রকৃতির চমক", "অবাক আবিষ্কার"],
    "ai": ["AI-এর অবাক কাণ্ড", "AI সাবধান!", "AI-এর গোপন কৌশল", "ভবিষ্যতের প্রযুক্তি"],
}
SERIES["experiment"] = SERIES["science"]
SERIES["future"] = SERIES["ai"]

CATEGORIES = {
    "ai": "Artificial Intelligence — AI কীভাবে কাজ করে, অজানা ক্ষমতা, সীমাবদ্ধতা, hallucination, বাস্তব ব্যবহারের লুকোনো কৌশল",
    "science": "Amazing Science — মহাকাশ, মানব শরীর ও মস্তিষ্ক, প্রাণী, প্রকৃতির বিস্ময়কর ঘটনা",
    "experiment": "Scientific Experiments — সহজ পরীক্ষা, দৈনন্দিন জীবনের বিজ্ঞান, প্রচলিত ভুল ধারণা যাচাই",
    "future": "Future Technology — কোয়ান্টাম কম্পিউটিং, রোবটিক্স, মহাকাশ প্রযুক্তি, বায়োটেকনোলজি",
}

TRUSTED_SOURCES = ("NASA, ESA, MIT, Stanford, Nature, Science, Scientific American, "
                   "Google DeepMind, OpenAI research, Microsoft Research, IEEE, Britannica, "
                   "Smithsonian, National Geographic, WHO, ISRO")
