"""নমুনা স্ক্রিপ্ট (কোনো ভিডিও বানানো বা পোস্ট হয় না) — নতুন লেখার ধাঁচ যাচাইয়ের জন্য।
python -m studio.script_preview news|useful science|ai"""
import json
import sys

from . import trends, writer

mode = sys.argv[1] if len(sys.argv) > 1 else "useful"
cat = sys.argv[2] if len(sys.argv) > 2 else "science"
try:
    used = json.load(open("state/used_topics.json", encoding="utf-8"))
except Exception:
    used = []
t = trends.pick("short", cat, used, mode=mode)
if not t:
    sys.exit("বিষয় বাছা গেল না")
brief = dict(trends.LAST)
print("\n=== বিষয় ===\n", json.dumps(brief, ensure_ascii=False, indent=1))
notes, src = writer.research(t, cat, context=brief.get("trend", ""))
sc = writer.write_script(t, cat, "short", notes, brief=brief)
sc, probs = writer.fact_check(sc, notes)
out = [f"## {sc.get('seo', {}).get('title', t)}", f"ধরন: {mode} · সিরিজ: {sc.get('series')} · শব্দ: {writer.count_words(sc)}"]
for i, s in enumerate(sc.get("scenes", []), 1):
    out.append(f"\n**দৃশ্য {i}** — পর্দায়: {s.get('on_screen', '')}\n🎙️ {s.get('narration', '')}")
out.append(f"\n❓ শেষ প্রশ্ন: {sc.get('end_question', '')}")
out.append("\nউৎস: " + ", ".join(u for _, u in src[:4]))
txt = "\n".join(out)
print(txt)
open(f"preview-{mode}.md", "w", encoding="utf-8").write(txt)
