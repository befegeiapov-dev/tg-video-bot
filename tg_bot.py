import os, tempfile, asyncio, threading, shutil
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
    await update.message.reply_text("Downloading...")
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
