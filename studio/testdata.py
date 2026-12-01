"""ইন্টারনেট ছাড়া পরীক্ষার জন্য নমুনা স্ক্রিপ্ট আর শব্দ।"""
import subprocess


def fake_script(kind):
    scenes = [
        {"narration": "জানেন কি? অক্টোপাসের হৃৎপিণ্ড একটা নয়, তিনটে!", "on_screen": "৩টে হৃৎপিণ্ড!", "label": ""},
        {"narration": "দুটো হৃৎপিণ্ড রক্ত পাঠায় ফুলকায়, আর একটা পাঠায় সারা শরীরে।", "on_screen": "কোনটা কী করে?", "label": "AI চিত্র"},
        {"narration": "আর ওদের রক্তের রং লাল নয়, নীল! কারণ রক্তে লোহার বদলে থাকে তামা।", "on_screen": "নীল রক্ত 💙", "label": ""},
    ]
    if kind == "long":
        scenes = scenes * 2
    return {"title": "অক্টোপাসের ৩টে হৃৎপিণ্ড", "scenes": scenes, "end_question": "আপনি কি এটা আগে জানতেন?",
            "thumbnail_text": "অক্টোপাসের ৩টে হৃৎপিণ্ড!",
            "seo": {"title": "অক্টোপাসের ৩টে হৃৎপিণ্ড আর নীল রক্ত! 🐙", "description": "পরীক্ষামূলক বর্ণনা।",
                    "hashtags": ["#অবাকবিজ্ঞান", "#Shorts"], "keywords": ["অক্টোপাস"], "pinned_comment": "আপনি জানতেন?"}}


def fake_voice(text, path):
    dur = max(1.5, len(text) / 14)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"sine=frequency=220:duration={dur:.2f}", "-af", "volume=0.2", str(path)], check=True)
    return dur
