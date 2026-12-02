"""কণ্ঠের নমুনা — কয়েকটা পুরুষ কণ্ঠে একই লাইন, শুনে বেছে নেওয়ার জন্য।"""
from . import config, tts

TEXT = ("জানেন কি? অক্টোপাসের হৃৎপিণ্ড একটা নয়, তিনটে! আর ওদের রক্তের রং লাল নয়, একদম নীল! "
        "কেন জানেন? চলুন, আজ সেই অবাক করা রহস্যটা খুলে বলি। এমন আরও মজার তথ্যের জন্য ফলো করুন অবাক বিজ্ঞান!")

GEMINI_MALE = ["Charon", "Fenrir", "Puck", "Orus", "Sadachbia", "Iapetus"]

if __name__ == "__main__":
    out = config.OUT / "voice-samples"
    out.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(GEMINI_MALE, 1):
        try:
            d = tts.gemini_speak(TEXT, name, out / f"{i}-gemini-{name}.mp3")
            print(f"✓ {i}. Gemini {name}: {d:.1f} সেকেন্ড")
        except Exception as e:
            print(f"✗ {i}. Gemini {name}: {e}")
    d = tts.edge_speak(TEXT, "bn-IN-BashkarNeural", out / f"{len(GEMINI_MALE) + 1}-edge-Bashkar.mp3")
    print(f"✓ {len(GEMINI_MALE) + 1}. Edge Bashkar (আগের ধরনের কণ্ঠ): {d:.1f} সেকেন্ড")
