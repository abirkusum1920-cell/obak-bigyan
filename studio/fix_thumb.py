"""পুরোনো Short-এর থাম্বনেইল নতুন খাড়া নিয়মে বদলানো।
ব্যবহার: python -m studio.fix_thumb <video.mp4> <শিরোনাম> <YouTube video id বা ->"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageFilter

from studio import render, youtube


def main(mp4, title, vid):
    fr = Path("thumb_frame.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2", "-i", mp4, "-frames:v", "1", str(fr)], check=True)
    # ভিডিওর ফ্রেমে আগে থেকেই লেখা থাকে, তাই ঝাপসা করে পটভূমি বানানো
    Image.open(fr).convert("RGB").filter(ImageFilter.GaussianBlur(10)).save(fr, quality=92)
    out = render.thumbnail(fr, title, "thumbnail_new.jpg", vertical=True)
    print("✅ নতুন থাম্বনেইল তৈরি:", out)
    if vid and vid != "-":
        youtube.set_thumbnail(vid, out)
        print("✅ YouTube-এ বসানো হয়েছে:", vid)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "-")
