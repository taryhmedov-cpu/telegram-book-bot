import os
import json
import asyncio
import logging

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    filters,
    ContextTypes,
)

logging.basicConfig(level=logging.INFO)

BASE_DIR = os.path.dirname(__file__)
BOOK_PATH = os.path.join(BASE_DIR, "book.txt")
STATE_PATH = os.path.join(BASE_DIR, "state.json")
CHUNK_SIZE = 100

def load_words():
    if not os.path.exists(BOOK_PATH):
        return []
    with open(BOOK_PATH, "r", encoding="utf-8") as f:
        return f.read().split()


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                return {}
    return {}


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f)


words = load_words()
user_positions = load_state()


def get_chunk(user_id: str):
    pos = user_positions.get(user_id, 0)
    if pos >= len(words):
        return None, pos
    chunk = words[pos : pos + CHUNK_SIZE]
    new_pos = pos + CHUNK_SIZE
    user_positions[user_id] = new_pos
    save_state(user_positions)
    return " ".join(chunk), new_pos


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    chunk, new_pos = get_chunk(user_id)
    if chunk:
        progress = f"\n\n[{new_pos}/{len(words)} слов]"
        await update.message.reply_text(chunk + progress)
    else:
        await update.message.reply_text(
            "📖 Конец.\n\nВы дочитали книгу до конца. Напишите /reset чтобы начать заново."
        )


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global words
    doc = update.message.document
    if doc.mime_type not in ("text/plain",) and not doc.file_name.endswith(".txt"):
        await update.message.reply_text("Пожалуйста, отправьте текстовый файл (.txt).")
        return

    await update.message.reply_text("⏳ Загружаю новую книгу...")
    file = await context.bot.get_file(doc.file_id)
    await file.download_to_drive(BOOK_PATH)

    words = load_words()
    user_id = str(update.message.from_user.id)
    user_positions[user_id] = 0
    save_state(user_positions)

    await update.message.reply_text(
        f"✅ Книга обновлена! Всего {len(words)} слов.\n"
        f"Ваша позиция сброшена до начала. Напишите что-нибудь чтобы начать читать."
    )


async def handle_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    user_positions[user_id] = 0
    save_state(user_positions)
    await update.message.reply_text("🔄 Позиция сброшена. Начинаем с начала!")


async def handle_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    pos = user_positions.get(user_id, 0)
    total = len(words)
    percent = round(pos / total * 100, 1) if total > 0 else 0
    await update.message.reply_text(f"📊 Ваш прогресс: {pos}/{total} слов ({percent}%)")


TOKEN = os.environ.get(
    "TELEGRAM_BOT_TOKEN", "8562549556:AAEXXx5Q2-nICvKMMMNUgAIPzWtfMDicHQY"
)

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("reset", handle_reset))
app.add_handler(CommandHandler("status", handle_status))
app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling(timeout=30, drop_pending_updates=True)
