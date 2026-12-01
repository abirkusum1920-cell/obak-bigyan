"""বাংলা কণ্ঠ — Microsoft Edge-এর ফ্রি নিউরাল কণ্ঠ (edge-tts)।"""
import asyncio
import subprocess


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.strip()
    return float(out or 0)


async def _speak(text, voice, path, rate):
    import edge_tts
    com = edge_tts.Communicate(text, voice, rate=rate)
    await com.save(str(path))


def speak(text, voice, path, rate="+6%", retries=3):
    last = None
    for i in range(retries):
        try:
            asyncio.run(_speak(text, voice, path, rate))
            if duration(path) > 0.3:
                return duration(path)
        except Exception as e:  # নেটওয়ার্ক সমস্যা হলে আবার চেষ্টা
            last = e
            print(f"  [কণ্ঠ] চেষ্টা {i + 1} ব্যর্থ: {e}")
    raise RuntimeError(f"কণ্ঠ তৈরি হলো না: {last}")
