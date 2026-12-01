"""এডিটিং — দৃশ্য, লেখা, সাবটাইটেল, কণ্ঠ আর মিউজিক জুড়ে MP4 তৈরি।"""
import os
import re
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from . import config

YELLOW = (255, 210, 31)
WHITE = (255, 255, 255)
CYAN = (51, 225, 255)


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg ব্যর্থ:\n" + " ".join(map(str, cmd))[:600] + "\n" + p.stderr[-1500:])
    return p


@lru_cache(None)
def font_path(bold=True):
    for name in (["Noto Sans Bengali:bold", "Noto Sans Bengali UI:bold"] if bold else
                 ["Noto Sans Bengali", "Noto Sans Bengali UI"]):
        try:
            f = subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True, text=True).stdout
            if f and "Bengali" in f:
                return f
        except FileNotFoundError:
            pass
    for f in ["/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf", "/usr/share/fonts/truetype/freefont/FreeSans.ttf"]:
        if os.path.exists(f):
            return f
    raise RuntimeError("বাংলা ফন্ট পাওয়া যায়নি")


def check_text_engine():
    ok = features.check("raqm")
    print(f"  [লেখা] বাংলা যুক্তাক্ষর ইঞ্জিন (raqm): {'চালু ✓' if ok else 'নেই ✗ — যুক্তাক্ষর ভাঙতে পারে'}")
    print(f"  [লেখা] ফন্ট: {font_path(True)}")
    return ok


@lru_cache(None)
def font(size, bold=True):
    kw = {"layout_engine": ImageFont.Layout.RAQM} if features.check("raqm") else {}
    return ImageFont.truetype(font_path(bold), size, **kw)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_block(img, text, fnt, center_x, top, max_w, fill, stroke=6, box=None, line_gap=1.22):
    d = ImageDraw.Draw(img)
    lines = wrap(d, text, fnt, max_w)
    lh = int(fnt.size * line_gap)
    if box:
        wmax = max(d.textlength(l, font=fnt) for l in lines) if lines else 0
        pad = int(fnt.size * 0.35)
        d.rounded_rectangle([center_x - wmax / 2 - pad, top - pad * 0.6,
                             center_x + wmax / 2 + pad, top + lh * len(lines) + pad * 0.4],
                            radius=pad, fill=box)
    y = top
    for l in lines:
        d.text((center_x, y), l, font=fnt, fill=fill, anchor="ma", stroke_width=stroke, stroke_fill=(0, 0, 0))
        y += lh
    return y


@lru_cache(None)
def logo(size):
    p = config.ASSETS / "logo.png"
    im = Image.open(p).convert("RGBA").resize((size, size))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
    im.putalpha(mask)
    return im


def gradient_layer(w, h, kind):
    g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    if kind == "short":
        for y in range(0, 620):
            d.line([(0, y), (w, y)], fill=(0, 0, 0, int(150 * (1 - y / 620))))
        for y in range(1150, h):
            d.line([(0, y), (w, y)], fill=(0, 0, 0, int(170 * (y - 1150) / (h - 1150))))
    else:
        for y in range(0, 260):
            d.line([(0, y), (w, y)], fill=(0, 0, 0, int(140 * (1 - y / 260))))
        for y in range(760, h):
            d.line([(0, y), (w, y)], fill=(0, 0, 0, int(170 * (y - 760) / (h - 760))))
    return g


def overlay_png(path, kind, on_screen, sub, label):
    f = config.FORMATS[kind]
    w, h = f["w"], f["h"]
    img = gradient_layer(w, h, kind)
    d = ImageDraw.Draw(img)
    if kind == "short":
        if on_screen:
            draw_block(img, on_screen, font(92), w // 2, 230, w - 140, YELLOW, stroke=7)
        if sub:
            draw_block(img, sub, font(70), w // 2, 1320, w - 160, WHITE, stroke=5, box=(0, 0, 0, 120))
        lg = logo(78)
        img.alpha_composite(lg, (w // 2 - 330, 1760))
        d.text((w // 2 - 236, 1799), f"{config.CHANNEL_NAME} · {config.CHANNEL_HANDLE}", font=font(42),
               fill=WHITE, anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0))
        if label:
            fl = font(36)
            tw = d.textlength(label, font=fl)
            d.rounded_rectangle([w - tw - 90, 92, w - 40, 152], radius=28, fill=(0, 0, 0, 150), outline=CYAN, width=3)
            d.text((w - 65 - tw / 2, 122), label, font=fl, fill=CYAN, anchor="mm")
    else:
        if on_screen:
            draw_block(img, on_screen, font(68), w // 2, 60, w - 400, YELLOW, stroke=6)
        if sub:
            draw_block(img, sub, font(50), w // 2, 900, w - 360, WHITE, stroke=4, box=(0, 0, 0, 120))
        img.alpha_composite(logo(70), (40, 30))
        if label:
            fl = font(32)
            tw = d.textlength(label, font=fl)
            d.rounded_rectangle([w - tw - 90, 40, w - 40, 96], radius=26, fill=(0, 0, 0, 150), outline=CYAN, width=3)
            d.text((w - 65 - tw / 2, 68), label, font=fl, fill=CYAN, anchor="mm")
    img.save(path)
    return path


def split_subs(text, kind):
    """কথাকে ছোট ছোট সাবটাইটেল টুকরোয় ভাগ করে।"""
    max_words = 5 if kind == "short" else 8
    parts = [p.strip() for p in re.split(r"(?<=[।!?,;:])\s+", text) if p.strip()]
    chunks = []
    for p in parts:
        ws = p.split()
        n = max(1, -(-len(ws) // max_words))
        size = -(-len(ws) // n)
        for i in range(0, len(ws), size):
            chunks.append(" ".join(ws[i:i + size]))
    return chunks or [text]


def time_subs(chunks, speech_dur, start_pad=0.05):
    total = sum(max(1, len(c)) for c in chunks)
    t, out = start_pad, []
    for c in chunks:
        dur = speech_dur * max(1, len(c)) / total
        out.append((c, t, t + dur))
        t += dur
    return out


def scene_clip(src, src_kind, dur, kind, overlays, out_path, idx):
    """একটা দৃশ্যের ভিডিও (শব্দ ছাড়া)। overlays = [(png, start, end), ...]"""
    f = config.FORMATS[kind]
    w, h, fps = f["w"], f["h"], config.FPS
    frames = int(round(dur * fps))
    if src_kind == "video":
        base = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps},"
                f"trim=duration={dur:.3f},setpts=PTS-STARTPTS,eq=saturation=1.08:contrast=1.04")
        inputs = ["-stream_loop", "-1", "-i", str(src)]
    else:
        zin = idx % 2 == 0  # পালা করে জুম-ইন / জুম-আউট
        z = f"'min(1.0+0.12*on/{frames},1.12)'" if zin else f"'max(1.12-0.12*on/{frames},1.0)'"
        base = (f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
                f"zoompan=z={z}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps},"
                f"setsar=1,trim=duration={dur:.3f},setpts=PTS-STARTPTS")
        inputs = ["-i", str(src)]
    chain = f"[0:v]{base},fade=t=in:st=0:d=0.18[b0]"
    last = "b0"
    for i, (png, a, b) in enumerate(overlays, start=1):
        inputs += ["-i", str(png)]
        chain += f";[{last}][{i}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[b{i}]"
        last = f"b{i}"
    tmp = str(out_path) + ".tmp.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", f"[{last}]",
         "-t", f"{dur:.3f}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-an", tmp])
    os.replace(tmp, out_path)
    return out_path


def build_audio(voice_files, durations, music_path, out_path, workdir):
    padded = []
    for i, (vf, d) in enumerate(zip(voice_files, durations)):
        p = workdir / f"a{i:02d}.wav"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vf), "-af", f"apad=whole_dur={d:.3f}",
             "-t", f"{d:.3f}", "-ar", "44100", "-ac", "2", str(p)])
        padded.append(p)
    lst = workdir / "voice_list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in padded))
    voice = workdir / "voice.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(voice)])
    # মিউজিক কণ্ঠের নিচে নিচু থাকবে (ducking), শেষে জোর সমান করা
    fc = ("[0:a]asplit=2[v][sc];[1:a]volume=0.32[m];"
          "[m][sc]sidechaincompress=threshold=0.025:ratio=9:attack=15:release=350[md];"
          "[v][md]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-stream_loop", "-1", "-i", str(music_path),
         "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", str(out_path)])
    return out_path


def concat_video(clips, audio, out_path, workdir):
    lst = workdir / "clips.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
    silent = workdir / "video_silent.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    tmp = str(out_path) + ".tmp.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", tmp])
    os.replace(tmp, out_path)
    return out_path


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def thumbnail(src_frame, text, out_path):
    W, H = 1280, 720
    im = Image.open(src_frame).convert("RGB")
    r = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1))
    left, top = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H)).convert("RGBA")
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for x in range(W):
        sd.line([(x, 0), (x, H)], fill=(5, 10, 40, int(200 * max(0, 1 - x / (W * 0.75)))))
    im.alpha_composite(shade)
    d = ImageDraw.Draw(im)
    size = 120
    fnt = font(size)
    lines = wrap(d, text, fnt, 760)
    while len(lines) > 3 and size > 70:
        size -= 10
        fnt = font(size)
        lines = wrap(d, text, fnt, 760)
    y = (H - len(lines) * size * 1.2) / 2
    for i, l in enumerate(lines):
        d.text((60, y), l, font=fnt, fill=YELLOW if i % 2 == 0 else WHITE, stroke_width=10, stroke_fill=(0, 0, 0))
        y += size * 1.2
    im.alpha_composite(logo(130), (W - 160, 30))
    im.convert("RGB").save(out_path, quality=92)
    return out_path
