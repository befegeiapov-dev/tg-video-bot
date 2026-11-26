import os, tempfile, asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN", "")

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
            opts = {"outtmpl": os.path.join(d, "%(id)s.%(ext)s"), "format": "best[ext=mp4]/best", "quiet": True}
            info = await loop.run_in_executor(None, lambda: yt_dlp.YoutubeDL(opts).extract_info(url, download=True))
            fname = yt_dlp.YoutubeDL(opts).prepare_filename(info)
            with open(fname, "rb") as f:
                await update.message.reply_video(video=f, caption=info.get("title", ""))
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    app.run_polling()

if __name__ == "__main__":
    main()
