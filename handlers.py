import io
import re
from collections import Counter
from telegram import Update
from telegram.ext import ContextTypes
import pandas as pd


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Отправьте Excel-файл с подписью (caption), указывающей тип отчёта:\n"
        "• 'расписание' — отчёт по расписанию\n"
        "• 'темы' — отчёт по темам занятий\n"
        "• 'студенты' — студенты с низкой успеваемостью\n"
        "• 'посещаемость' — преподаватели с низкой посещаемостью\n"
        "• 'проверка_дз' — преподаватели с низким % проверки ДЗ\n"
        "• 'сдача_дз' — студенты с низким % сдачи ДЗ"
    )


# --- 1. Расписание ---
async def handle_document_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes), header=1)  # пропускаем первую строку

    disciplines = []
    for col in df.columns:
        if col not in ['Группа', 'Пара', 'Время']:
            for cell in df[col].dropna():
                if isinstance(cell, str) and "Предмет:" in cell:
                    try:
                        disc = cell.split("Предмет: ", 1)[1].split("\n")[0].strip()
                        disciplines.append(disc)
                    except IndexError:
                        continue

    if not disciplines:
        await update.message.reply_text("Не найдено ни одной дисциплины в расписании.")
        return

    counts = Counter(disciplines)
    msg = "📊 Отчёт по расписанию:\n"
    for disc, cnt in counts.items():
        msg += f"• {disc}: {cnt} пар(а/ы)\n"
    await update.message.reply_text(msg)


# --- 2. Темы занятий ---
# --- 2. Темы занятий ---
async def handle_document_topics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes))

    # Попытка найти столбец с темами
    theme_col = None
    for col in df.columns:
        if isinstance(col, str) and "Тема" in col:
            theme_col = col
            break
    if not theme_col and 'Тема урока' in df.columns:
        theme_col = 'Тема урока'
    if not theme_col:
        await update.message.reply_text("Ошибка: не найден столбец с темами ('Тема' или 'Тема урока').")
        return

    topics = df[theme_col]
    invalid = []

    # Регулярное выражение:
    # - начинается с "Урок"
    # - затем может быть пробел, "№", "#", цифры (возможно с пробелами)
    # - затем обязательно "Тема:" и дальше любой непустой текст
    pattern = re.compile(r"^Урок\s*(?:№|#|\s)*\d+\s*\.?\s*Тема:\s*.+", re.IGNORECASE)

    for idx, topic in enumerate(topics, start=2):  # Excel rows start from 2 (header + data)
        if pd.isna(topic) or not isinstance(topic, str):
            invalid.append(f"Строка {idx}: пусто или не строка")
            continue

        topic_clean = topic.strip()
        if not pattern.match(topic_clean):
            invalid.append(f"Строка {idx}: '{topic_clean}'")

    if invalid:
        msg = "⚠️ Найдены некорректные темы (должен быть формат: *«Урок № X. Тема: ...»*):\n"
        # Ограничим вывод до 30 строк, чтобы не превысить лимит Telegram (~4096 символов)
        msg += "\n".join(invalid[:30])
        if len(invalid) > 30:
            msg += f"\n... и ещё {len(invalid) - 30} строк(а)"
        await update.message.reply_text(msg)
    else:
        await update.message.reply_text("✅ Все темы соответствуют формату!")

# --- 3. Студенты с низкой успеваемостью ---
async def handle_document_students(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes))

    required_cols = ['FIO', 'Homework', 'Classroom']
    if not all(col in df.columns for col in required_cols):
        await update.message.reply_text("Ошибка: требуемые столбцы: 'FIO', 'Homework', 'Classroom'.")
        return

    df['Homework'] = pd.to_numeric(df['Homework'], errors='coerce')
    df['Classroom'] = pd.to_numeric(df['Classroom'], errors='coerce')

    filtered = df[
        (df['Homework'] == 1) &
        (df['Classroom'] < 3)
    ]

    if filtered.empty:
        await update.message.reply_text("Нет студентов с ДР=1 и КР<3.")
    else:
        students = filtered['FIO'].dropna().tolist()
        msg = "📋 Студенты с ДР=1 и КР<3:\n• " + "\n• ".join(students)
        await update.message.reply_text(msg)


# --- 4. Посещаемость преподавателей ---
async def handle_document_attendance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes))

    if 'ФИО преподавателя' not in df.columns or 'Средняя посещаемость' not in df.columns:
        await update.message.reply_text("Ошибка: нужны столбцы 'ФИО преподавателя' и 'Средняя посещаемость'.")
        return

    df = df[df['ФИО преподавателя'] != 'Всего']

    def parse_pct(val):
        if pd.isna(val):
            return None
        s = str(val).replace('%', '').strip()
        try:
            return float(s)
        except ValueError:
            return None

    df['Посещаемость_%'] = df['Средняя посещаемость'].apply(parse_pct)
    low_attendance = df[df['Посещаемость_%'] < 40]

    if low_attendance.empty:
        await update.message.reply_text("Все преподаватели имеют посещаемость ≥40%.")
    else:
        teachers = low_attendance['ФИО преподавателя'].dropna().tolist()
        msg = "📉 Преподаватели с посещаемостью <40%:\n• " + "\n• ".join(teachers)
        await update.message.reply_text(msg)


# --- 5. Проверка домашних заданий (преподаватели) ---
async def handle_document_checked_hw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes))

    if 'ФИО преподавателя' not in df.columns or 'Получено' not in df.columns or 'Проверено' not in df.columns:
        await update.message.reply_text("Ошибка: нужны столбцы 'ФИО преподавателя', 'Получено', 'Проверено'.")
        return

    df['Получено'] = pd.to_numeric(df['Получено'], errors='coerce')
    df['Проверено'] = pd.to_numeric(df['Проверено'], errors='coerce')

    df['Процент'] = df.apply(
        lambda row: (row['Проверено'] / row['Получено'] * 100) if row['Получено'] > 0 else 0,
        axis=1
    )

    low_check = df[df['Процент'] < 70]

    if low_check.empty:
        await update.message.reply_text("Все преподаватели проверяют ≥70% ДЗ.")
    else:
        teachers = low_check['ФИО преподавателя'].dropna().tolist()
        msg = "❗ Преподаватели с проверкой ДЗ <70%:\n• " + "\n• ".join(teachers)
        await update.message.reply_text(msg)


# --- 6. Сдача домашних заданий (студенты) ---
async def handle_document_submitted_hw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()
    df = pd.read_excel(io.BytesIO(file_bytes))

    # Ищем столбец с процентом сдачи
    perc_col = None
    for col in df.columns:
        if 'Percentage Homework' in str(col):
            perc_col = col
            break

    if not perc_col or 'FIO' not in df.columns:
        await update.message.reply_text("Ошибка: нужны столбцы 'FIO' и 'Percentage Homework'.")
        return

    df['Процент'] = pd.to_numeric(df[perc_col], errors='coerce')
    low_submit = df[df['Процент'] < 70]

    if low_submit.empty:
        await update.message.reply_text("Все студенты сдают ≥70% ДЗ.")
    else:
        students = low_submit['FIO'].dropna().tolist()
        msg = "📉 Студенты со сдачей ДЗ <70%:\n• " + "\n• ".join(students)
        await update.message.reply_text(msg)