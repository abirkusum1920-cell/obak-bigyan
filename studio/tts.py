"""বাংলা কণ্ঠ।
প্রথম পছন্দ: Gemini-TTS (মানুষের মতো স্বাভাবিক, ঢং নির্দেশ দেওয়া যায়) — একই Gemini চাবিতে চলে।
বিকল্প: Microsoft Edge নিউরাল কণ্ঠ (edge-tts)।"""
import asyncio
import base64
import os
import subprocess
import time

import requests

from . import config

TTS_MODELS = [m.strip() for m in os.environ.get(
    "GEMINI_TTS_MODELS", "gemini-3.1-flash-tts-preview,gemini-2.5-flash-preview-tts,gemini-2.5-flash-tts").split(",")
    if m.strip()]

STYLE = ("Read the following Bengali text aloud in natural West Bengal (Kolkata) Bengali, as a warm, energetic, "
         "curious male science storyteller talking to a friend — lively, amazed at the right moments, clear "
         "pronunciation, natural pauses, not robotic, not too fast:\n\n")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def gemini_speak(text, voice_name, path):
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY নেই")
    body = {
        "contents": [{"role": "user", "parts": [{"text": STYLE + text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}},
        },
    }
    last = None
    for model in TTS_MODELS:
        for attempt in range(4):
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": config.GEMINI_API_KEY}, json=body, timeout=180)
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"]["parts"]
                data = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                if not data:
                    last = f"{model}: শব্দ আসেনি"
                    break
                pcm = path.with_suffix(".pcm")
                pcm.write_bytes(base64.b64decode(data["data"]))
                rate = 24000
                mime = data.get("mimeType", "")
                if "rate=" in mime:
                    rate = int(mime.split("rate=")[1].split(";")[0])
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1",
                                "-i", str(pcm), "-af", "silenceremove=start_periods=1:start_threshold=-50dB,"
                                "areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
                                "-ar", "44100", "-b:a", "192k", str(path)], check=True)
                pcm.unlink(missing_ok=True)
                return duration(path)
            last = f"{model}: HTTP {r.status_code} {r.text[:200]}"
            if r.status_code == 429 or r.status_code >= 500:
                wait = 25 * (attempt + 1)
                print(f"  [কণ্ঠ] সীমা/ব্যস্ত — {wait} সেকেন্ড পরে আবার ({model})")
                time.sleep(wait)
                continue
            break  # মডেল নেই/অনুমতি নেই — পরের মডেল
    raise RuntimeError(f"Gemini কণ্ঠ ব্যর্থ: {last}")


async def _edge(text, voice, path, rate):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(str(path))


def edge_speak(text, voice, path, rate="+8%"):
    last = None
    for i in range(3):
        try:
            asyncio.run(_edge(text, voice, path, rate))
            if duration(path) > 0.3:
                return duration(path)
        except Exception as e:
            last = e
    raise RuntimeError(f"Edge কণ্ঠ ব্যর্থ: {last}")


def speak(text, voice, path):
    """voice: 'male' / 'female' / 'gemini:<নাম>' / 'edge:<নাম>'"""
    plan = config.VOICES.get(voice) or [tuple(voice.split(":", 1))]
    last = None
    for engine, name in plan:
        try:
            d = gemini_speak(text, name, path) if engine == "gemini" else edge_speak(text, name, path)
            if d > 0.3:
                return d
        except Exception as e:
            last = e
            print(f"  [কণ্ঠ] {engine}:{name} ব্যর্থ — বিকল্প চেষ্টা করছি ({str(e)[:150]})")
    raise RuntimeError(f"কণ্ঠ তৈরি হলো না: {last}")
