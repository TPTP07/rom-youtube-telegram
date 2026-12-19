# YouTube -> Telegram notifier for Rhythm of Myanmar.
# Reads the channel's public RSS feed, posts new videos (Long + Shorts) to the Telegram channel,
# and remembers which videos were already posted in seen.json.
import json, os, re, sys, urllib.request, urllib.parse, xml.etree.ElementTree as ET

CHANNEL_ID = "UC60K_sSaf3GCZSBcPU6WfVg"          # YouTube channel: @rhythmmyanmar
CHAT = os.environ.get("TELEGRAM_CHAT", "@rhythmmyanmar")
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]          # from GitHub Secrets
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
STATE = "seen.json"

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def send(text):
    data = urllib.parse.urlencode({
        "chat_id": CHAT, "text": text, "parse_mode": "HTML",
        "link_preview_options": json.dumps({"is_disabled": False, "prefer_large_media": True}),
    }).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=30) as r:
        res = json.load(r)
    if not res.get("ok"):
        sys.exit(f"Telegram error: {res}")

req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0"})
import time
for attempt in range(6):                              # YouTube feed sometimes returns 503: wait and retry
    try:
        root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        break
    except Exception as err:
        print(f"Feed error (try {attempt + 1}/6): {err}")
        if attempt == 5:
            raise
        time.sleep(60)
videos = []
for e in root.findall("a:entry", NS):
    vid = e.find("yt:videoId", NS).text
    link = e.find("a:link", NS)
    url = link.get("href") if link is not None else f"https://www.youtube.com/watch?v={vid}"
    videos.append((vid, e.find("a:title", NS).text or "", e.find("a:published", NS).text, url))
videos.sort(key=lambda v: v[2])                     # oldest first

first_run = not os.path.exists(STATE)
seen = set() if first_run else set(json.load(open(STATE)))
new = [v for v in videos if v[0] not in seen]

if first_run:
    print(f"First run: remembering {len(new)} existing videos without posting.")
else:
    for vid, title, _, url in new:
        if "/shorts/" in url:
            head = "🎬 Short အသစ်! ကြည့်ပြီး ခန့်မှန်းကြည့်ပါနော် 🤔"
        else:
            # Telegram makes no preview card for youtube.com/watch links right now,
            # but it does for /shorts/<id> (YouTube opens it as a normal video).
            head = f"📺 ဗီဒီယိုအသစ် တင်ပြီးပါပြီ!\n<b>{esc(title)}</b>"
            url = f"https://www.youtube.com/shorts/{vid}"
        send(f"{head}\n▶️ {url}")
        print("Posted:", title)

seen |= {v[0] for v in new}
json.dump(sorted(seen), open(STATE, "w"), indent=0)
print("Done. New:", 0 if first_run else len(new))
