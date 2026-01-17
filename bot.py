import logging
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from handlers import (
    start,
    handle_document_schedule,
    handle_document_topics,
    handle_document_students,
    handle_document_attendance,
    handle_document_checked_hw,
    handle_document_submitted_hw
)

# Включаем логирование
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# Замените 'YOUR_TELEGRAM_BOT_TOKEN' на ваш реальный токен
BOT_TOKEN = "8595586286:AAHTOAuoyq0p_tjeuxghhEBu8cEc96_Au64"

def main():
    application = Application.builder().token(BOT_TOKEN).build()

    # Команды
    application.add_handler(CommandHandler("start", start))

    # Обработка документов с подписью (caption)
    application.add_handler(MessageHandler(
        filters.Document.FileExtension("xls") | filters.Document.FileExtension("xlsx"),
        route_document
    ))

    application.run_polling()

async def route_document(update, context):
    """Определяет, какой тип отчёта загружен, по подписи (caption) к файлу."""
    caption = update.message.caption
    document = update.message.document

    if not caption:
        await update.message.reply_text("Пожалуйста, укажите тип отчёта в подписи к файлу:\n"
                                        "• 'расписание'\n• 'темы'\n• 'студенты'\n• 'посещаемость'\n"
                                        "• 'проверка_дз'\n• 'сдача_дз'")
        return

    caption = caption.strip().lower()

    if caption == "расписание":
        await handle_document_schedule(update, context)
    elif caption == "темы":
        await handle_document_topics(update, context)
    elif caption == "студенты":
        await handle_document_students(update, context)
    elif caption == "посещаемость":
        await handle_document_attendance(update, context)
    elif caption == "проверка_дз":
        await handle_document_checked_hw(update, context)
    elif caption == "сдача_дз":
        await handle_document_submitted_hw(update, context)
    else:
        await update.message.reply_text("Неизвестный тип отчёта. Используйте одну из подсказок.")

if __name__ == "__main__":
    main()