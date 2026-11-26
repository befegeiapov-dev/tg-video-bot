import os, base64, tempfile, asyncio, threading
# Optional cookies for YouTube (base64-encoded cookies.txt in COOKIES env var)
cookies_path = None
cookies_b64 = os.getenv("COOKIES")
if cookies_b64:
    cookies_path = "/tmp/cookies.txt"
    with open(cookies_path, "wb") as f:
        f.write(base64.b64decode(cookies_b64))
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN", "")
PORT = int(os.getenv("PORT", "10000"))

# Health endpoint for Render web service
app = Flask(__name__)
@app.route("/")
def health():
    return "OK", 200

def run_web():
    app.run(host="0.0.0.0", port=PORT)

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Send a TikTok or YouTube link and I'll send the video.")

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not ("tiktok.com" in url or "youtube.com" in url or "youtu.be" in url):
        await update.message.reply_text("Please send a TikTok or YouTube link.")
        return
    await update.message.reply_text("Downloading...")
    loop = asyncio.get_event_loop()
    try:
        with tempfile.TemporaryDirectory() as d:
            opts = {"outtmpl": os.path.join(d, "%(id)s.%(ext)s"), "format": "best[ext=mp4]/best", "quiet": True, "nocheckcertificate": True, "http_headers": {"User-Agent": "Mozilla/5.0"}, "extractor_args": {"youtube": {"player_client": ["android", "ios", "web"]}}}
            if cookies_path:
                opts["cookiefile"] = cookies_path
            info = await loop.run_in_executor(None, lambda: yt_dlp.YoutubeDL(opts).extract_info(url, download=True))
            fname = yt_dlp.YoutubeDL(opts).prepare_filename(info)
            with open(fname, "rb") as f:
                await update.message.reply_video(video=f, caption=info.get("title", ""))
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

def keep_alive():
    import urllib.request, time
    url = os.getenv("RENDER_EXTERNAL_URL", "http://localhost:" + str(PORT))
    while True:
        try:
            urllib.request.urlopen(url + "/", timeout=10)
        except Exception:
            pass
        time.sleep(300)
threading.Thread(target=keep_alive, daemon=True).start()
    threading.Thread(target=run_web, daemon=True).start()
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    application.run_polling()

if __name__ == "__main__":
    main()
