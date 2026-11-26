import re, json, os, tempfile, asyncio, threading, shutil, httpx
from curl_cffi import requests as cffi_requests

def scrape_tiktok_photos(url):
    r = cffi_requests.get(url, impersonate="chrome", timeout=30)
    html = r.text
    m = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        m = re.search(r'window\["SIGI_STATE"\]\s*=\s*(\{.*?\});', html, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    # find image urls
    imgs = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "imagePost" and isinstance(v, dict):
                    for im in v.get("images", []):
                        urls = im.get("imageURL", {}).get("urlList", [])
                        if urls:
                            imgs.append(urls[0])
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(data)
    return imgs
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN", "")
PORT = int(os.getenv("PORT", "10000"))

app = Flask(__name__)
@app.route("/")
def health():
    return "OK", 200

def run_web():
    app.run(host="0.0.0.0", port=PORT)

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Send a link and I'll send the media.")

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not url.startswith("http"):
        await update.message.reply_text("Please send a link.")
        return
    if "tiktok.com" in url and "/photo/" in url:
        await update.message.reply_text("Downloading photos...")
        try:
            imgs = scrape_tiktok_photos(url)
            if not imgs:
                await update.message.reply_text("No images found.")
                return
            async with httpx.AsyncClient(timeout=120, headers={"User-Agent": "Mozilla/5.0"}) as client:
                for i, img_url in enumerate(imgs):
                    resp = await client.get(img_url)
                    with open(os.path.join(tempfile.gettempdir(), f"img{i}.jpg"), "wb") as f:
                        f.write(resp.content)
                    with open(os.path.join(tempfile.gettempdir(), f"img{i}.jpg"), "rb") as f:
                        await update.message.reply_photo(photo=f)
            return
        except Exception as e:
            await update.message.reply_text(f"Error: {str(e)[:500]}")
            return
    loop = asyncio.get_event_loop()
    try:
        with tempfile.TemporaryDirectory() as d:
            opts = {
                "format": None,
                "outtmpl": os.path.join(d, "%(id)s_%(autonumber)s.%(ext)s"),
                "merge_output_format": "mp4",
                "noplaylist": False,
                "quiet": False,
                "no_warnings": False,
                "socket_timeout": 30,
                "retries": 3,
                "fragment_retries": 3,
                "impersonate": "chrome",
                "writethumbnail": True,
            }
            deno = shutil.which("deno")
            if deno:
                opts["js_runtimes"] = {"deno": {"path": deno}}
            await loop.run_in_executor(None, lambda: yt_dlp.YoutubeDL(opts).download([url]))
            sent = False
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                with open(p, "rb") as fh:
                    if f.lower().endswith((".jpg",".jpeg",".png",".webp")):
                        await update.message.reply_photo(photo=fh)
                    elif f.lower().endswith((".mp3",".m4a",".opus")):
                        await update.message.reply_audio(audio=fh)
                    else:
                        await update.message.reply_video(video=fh)
                sent = True
            if not sent:
                await update.message.reply_text("No media found.")
    except Exception as e:
        await update.message.reply_text(f"Error: {str(e)[:500]}")

def main():
    threading.Thread(target=run_web, daemon=True).start()
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    application.run_polling()

if __name__ == "__main__":
    main()
