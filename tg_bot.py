import os, tempfile, asyncio, threading, httpx
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN", "")
PORT = int(os.getenv("PORT", "10000"))

app = Flask(__name__)
@app.route("/")
def health():
    return "OK", 200

def run_web():
    app.run(host="0.0.0.0", port=PORT)

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Send a TikTok or YouTube link and I'll send the video.")

async def download_cobalt(url, d):
    async with httpx.AsyncClient(timeout=120, headers={"User-Agent": "Mozilla/5.0"}) as client:
        r = await client.post("https://api.cobalt.tools/api/json", json={"url": url})
        try:
            data = r.json()
        except Exception:
            raise Exception(f"cobalt non-json: {r.text[:200]}")
        if data.get("status") not in ("redirect", "tunnel", "picker"):
            raise Exception(data.get("text", data.get("error", "cobalt error")))
        dl_url = data.get("url") or (data.get("picker", [{}])[0].get("url") if data.get("picker") else None)
        if not dl_url:
            raise Exception("no download url")
        resp = await client.get(dl_url)
        path = os.path.join(d, "video.mp4")
        with open(path, "wb") as f:
            f.write(resp.content)
        return path

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not ("tiktok.com" in url or "youtube.com" in url or "youtu.be" in url):
        await update.message.reply_text("Please send a TikTok or YouTube link.")
        return
    await update.message.reply_text("Downloading...")
    try:
        with tempfile.TemporaryDirectory() as d:
            path = await download_cobalt(url, d)
            with open(path, "rb") as f:
                await update.message.reply_video(video=f)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

def main():
    threading.Thread(target=run_web, daemon=True).start()
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    application.run_polling()

if __name__ == "__main__":
    main()
