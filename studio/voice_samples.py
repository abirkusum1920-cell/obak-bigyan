"""কণ্ঠের নমুনা — দুটো বাংলা কণ্ঠ শুনে বেছে নেওয়ার জন্য।"""
from pathlib import Path
from . import config, tts

TEXT = ("জানেন কি? অক্টোপাসের হৃৎপিণ্ড একটা নয়, তিনটে! আর ওদের রক্তের রং লাল নয়, নীল! "
        "এমন অবাক করা তথ্যের জন্য ফলো করুন অবাক বিজ্ঞান।")

if __name__ == "__main__":
    out = config.OUT / "voice-samples"
    out.mkdir(parents=True, exist_ok=True)
    for key, name in config.VOICES.items():
        p = out / f"voice-{key}.mp3"
        d = tts.speak(TEXT, name, p)
        print(f"✓ {key} ({name}): {d:.1f} সেকেন্ড")
