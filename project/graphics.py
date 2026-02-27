import os
import json
import calendar
import logging
from datetime import datetime, date, timedelta, time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
import asyncio
import threading
from telegram.error import TelegramError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATA_FILE = "users_data.json"

ADMIN_ID = 1829008025

MONTHS_UA = [
    "Січень","Лютий","Березень","Квітень","Травень","Червень",
    "Липень","Серпень","Вересень","Жовтень","Листопад","Грудень"
]

REMIND_MESSAGES_EVENING = [
    "🔔 Привіт, *{name}*! Сьогодні ще не відмічено робочий день.\nНе забудь поставити мітку! 👇",
    "⏰ *{name}*, день добігає кінця, а мітка за сьогодні ще не стоїть.\nЗаходь і відмічай! 👇",
    "📋 *{name}*, нагадуємо — сьогоднішній день ще не відмічено.\nЗайде 5 секунд! 👇",
    "🟩 *{name}*, не забудь відмітити свою зміну за сьогодні! 👇",
]

REMIND_MESSAGES_MORNING = [
    "☀️ Доброго ранку, *{name}*! Сьогодні {weekday}.\nГарного робочого дня! Після зміни не забудь відмітити. 📋",
    "🌅 *{name}*, новий день — нові можливості!\nПам'ятай відмітити зміну після роботи. 🟩",
    "⚡ *{name}*, гарного дня!\nПісля зміни зайди і постав мітку. Це займе 5 секунд 😊",
]

REMIND_MISSED_YESTERDAY = [
    "📅 *{name}*, ти забув відмітити вчорашній день ({yesterday})!\nМожна ще виправити — зайди в календар. 👇",
    "⚠️ *{name}*, вчора ({yesterday}) не стоїть мітка!\nЗаходь і відмітити, поки не забув. 👇",
]

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user(data, uid):
    return data.get(str(uid))

def ensure_user(data, uid, name=None):
    uid = str(uid)
    if uid not in data:
        data[uid] = {
            "name": name or "Без імені",
            "position": "",
            "created_at": str(date.today()),
            "work_days": {},
            "notifications": {
                "enabled": True,
                "morning": True,
                "morning_time": "08:00",
                "evening": True,
                "evening_time": "21:00",
                "missed_yesterday": True,
            }
        }
    return data[uid]

def get_user_notif(user):
    return user.get("notifications", {
        "enabled": True,
        "morning": True,
        "morning_time": "08:00",
        "evening": True,
        "evening_time": "21:00",
        "missed_yesterday": True,
    })

def get_main_keyboard():
    keyboard = [
        [KeyboardButton("📅 Календар"), KeyboardButton("👤 Профіль")],
        [KeyboardButton("📊 Статистика"), KeyboardButton("✏️ Відмітити день")],
        [KeyboardButton("🔔 Нагадування"), KeyboardButton("⚙️ Налаштування")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def day_label(day, work_days, year, month):
    key = f"{year}-{month:02d}-{day:02d}"
    today = date.today()
    is_today = (day == today.day and month == today.month and year == today.year)
    if key in work_days:
        h = work_days[key]
        if h == 12:
            return f"🟩{day}", key
        elif h == 8:
            return f"🟦{day}", key
        else:
            return f"🟨{day}", key
    elif is_today:
        return f"[{day}]", key
    return str(day), key

def build_calendar_keyboard(work_days, year, month):
    buttons = []
    today = date.today()
    is_current = (year == today.year and month == today.month)
    month_label = f"{'📍 ' if is_current else ''}{MONTHS_UA[month - 1]} {year}"

    buttons.append([
        InlineKeyboardButton("◀️", callback_data=f"CAL_PREV_{year}_{month}"),
        InlineKeyboardButton(month_label, callback_data="CAL_NOP"),
        InlineKeyboardButton("▶️", callback_data=f"CAL_NEXT_{year}_{month}")
    ])
    buttons.append([
        InlineKeyboardButton(d, callback_data="CAL_NOP")
        for d in ["Пн","Вт","Ср","Чт","Пт","Сб","Нд"]
    ])

    cal = calendar.monthcalendar(year, month)
    for week in cal:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(" ", callback_data="CAL_NOP"))
            else:
                label, key = day_label(day, work_days, year, month)
                row.append(InlineKeyboardButton(label, callback_data=f"CAL_DAY_{key}"))
        buttons.append(row)

    stats = build_month_mini_stats(work_days, year, month)
    buttons.append([InlineKeyboardButton(stats, callback_data="CAL_NOP")])
    buttons.append([
        InlineKeyboardButton("🟩 12год", callback_data="CAL_NOP"),
        InlineKeyboardButton("🟦 8год", callback_data="CAL_NOP"),
        InlineKeyboardButton("🟨 інше", callback_data="CAL_NOP"),
    ])
    return InlineKeyboardMarkup(buttons)

def build_month_mini_stats(work_days, year, month):
    days_12 = days_8 = days_other = total_hours = 0
    for key, h in work_days.items():
        try:
            d = datetime.strptime(key, "%Y-%m-%d").date()
        except:
            continue
        if d.year == year and d.month == month:
            total_hours += h
            if h == 12:
                days_12 += 1
            elif h == 8:
                days_8 += 1
            else:
                days_other += 1
    total_days = days_12 + days_8 + days_other
    return f"📆{total_days}дн  ⏱{total_hours}год  🟩{days_12} 🟦{days_8} 🟨{days_other}"

def build_day_mark_keyboard(date_str, year, month):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🟩 12 годин", callback_data=f"MARK_12_{date_str}"),
            InlineKeyboardButton("🟦 8 годин", callback_data=f"MARK_8_{date_str}")
        ],
        [InlineKeyboardButton("✏️ Інша кількість годин", callback_data=f"MARK_CUSTOM_{date_str}")],
        [InlineKeyboardButton("🗑 Видалити відмітку", callback_data=f"MARK_DEL_{date_str}")],
        [InlineKeyboardButton("⬅️ Назад до календаря", callback_data=f"CAL_GOTO_{year}_{month}")]
    ])

def compute_stats(user_data, year=None, month=None):
    work_days = user_data.get("work_days", {})
    total_days = total_hours = days_12 = days_8 = days_other = 0
    for key, hours in work_days.items():
        try:
            d = datetime.strptime(key, "%Y-%m-%d").date()
        except:
            continue
        if year and d.year != year:
            continue
        if month and d.month != month:
            continue
        total_days += 1
        total_hours += hours
        if hours == 12:
            days_12 += 1
        elif hours == 8:
            days_8 += 1
        else:
            days_other += 1
    avg = round(total_hours / total_days, 1) if total_days > 0 else 0
    return total_days, total_hours, days_12, days_8, days_other, avg

def format_stats_text(stats_tuple, label="Загальна"):
    td, th, d12, d8, do, avg = stats_tuple
    return (
        f"📊 *Статистика — {label}*\n\n"
        f"📆 Робочих днів: *{td}*\n"
        f"⏱ Всього годин: *{th}*\n"
        f"🟩 Змін по 12год: *{d12}*\n"
        f"🟦 Змін по 8год: *{d8}*\n"
        f"🟨 Інших змін: *{do}*\n"
        f"📈 Середня тривалість: *{avg} год*"
    )

def compute_current_streak(work_days):
    streak = 0
    current = date.today()
    while str(current) in work_days:
        streak += 1
        current -= timedelta(days=1)
    return streak

def build_notifications_menu(user):
    notif = get_user_notif(user)
    enabled = notif.get("enabled", True)
    morning = notif.get("morning", True)
    morning_time = notif.get("morning_time", "08:00")
    evening = notif.get("evening", True)
    evening_time = notif.get("evening_time", "21:00")
    missed = notif.get("missed_yesterday", True)

    def tog(val):
        return "✅" if val else "☑️"

    buttons = [
        [InlineKeyboardButton(
            f"{'🔔' if enabled else '🔕'} Нагадування: {'УВІМК' if enabled else 'ВИМК'}",
            callback_data="NOTIF_TOGGLE_MASTER"
        )],
        [InlineKeyboardButton(
            f"{tog(morning)} Ранкове нагадування ({morning_time})",
            callback_data="NOTIF_TOGGLE_MORNING"
        )],
        [
            InlineKeyboardButton("⏰ Час ранку", callback_data="NOTIF_SET_MORNING_TIME"),
        ],
        [InlineKeyboardButton(
            f"{tog(evening)} Вечірнє нагадування ({evening_time})",
            callback_data="NOTIF_TOGGLE_EVENING"
        )],
        [
            InlineKeyboardButton("⏰ Час вечора", callback_data="NOTIF_SET_EVENING_TIME"),
        ],
        [InlineKeyboardButton(
            f"{tog(missed)} Нагадування про вчорашній день",
            callback_data="NOTIF_TOGGLE_MISSED"
        )],
        [InlineKeyboardButton("🧪 Тест нагадування", callback_data="NOTIF_TEST")],
    ]
    return InlineKeyboardMarkup(buttons)

def build_notifications_text(user):
    notif = get_user_notif(user)
    enabled = notif.get("enabled", True)
    morning = notif.get("morning", True)
    morning_time = notif.get("morning_time", "08:00")
    evening = notif.get("evening", True)
    evening_time = notif.get("evening_time", "21:00")
    missed = notif.get("missed_yesterday", True)
    status = "🔔 УВІМКНЕНО" if enabled else "🔕 ВИМКНЕНО"
    return (
        f"🔔 *Налаштування нагадувань*\n\n"
        f"Статус: *{status}*\n\n"
        f"{'✅' if morning else '☑️'} *Ранкове* — {morning_time}\n"
        f"   Нагадує поставити мітку після зміни\n\n"
        f"{'✅' if evening else '☑️'} *Вечірнє* — {evening_time}\n"
        f"   Нагадує якщо день ще не відмічено\n\n"
        f"{'✅' if missed else '☑️'} *Вчорашній день* — зранку разом з ранковим\n"
        f"   Нагадує якщо вчора не відмічено\n\n"
        f"_Час вказується за UTC. Для України +2 або +3 (літній час)_"
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    uid = update.effective_user.id
    user = get_user(data, uid)
    if user is None:
        await update.message.reply_text(
            "👋 Ласкаво просимо!\n\nВведіть ваше ім'я та прізвище для реєстрації:"
        )
        context.user_data["awaiting"] = "register_name"
    else:
        await update.message.reply_text(
            f"👋 Вітаю, *{user['name']}*!\n\nОберіть дію:",
            parse_mode="Markdown",
            reply_markup=get_main_keyboard()
        )

async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Введіть ваше ім'я та прізвище:")
    context.user_data["awaiting"] = "register_name"

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    uid = update.effective_user.id
    data = load_data()
    awaiting = context.user_data.get("awaiting")

    if awaiting == "register_name":
        context.user_data["reg_name"] = text
        context.user_data["awaiting"] = "register_position"
        await update.message.reply_text("💼 Введіть вашу посаду:")
        return

    if awaiting == "register_position":
        name = context.user_data.get("reg_name", "Без імені")
        user = ensure_user(data, uid, name)
        user["position"] = text
        save_data(data)
        context.user_data["awaiting"] = None
        await update.message.reply_text(
            f"✅ Профіль створено!\n\n👤 *{name}*\n💼 {text}\n\n"
            f"🔔 Нагадування вже налаштовані:\n"
            f"  ☀️ Ранкове — 08:00 UTC\n"
            f"  🌙 Вечірнє — 21:00 UTC\n\n"
            f"_Налаштувати час: кнопка «🔔 Нагадування»_",
            parse_mode="Markdown",
            reply_markup=get_main_keyboard()
        )
        return

    if awaiting == "set_name":
        user = get_user(data, uid)
        if user:
            user["name"] = text
            save_data(data)
        context.user_data["awaiting"] = None
        await update.message.reply_text("✅ Ім'я оновлено!", reply_markup=get_main_keyboard())
        return

    if awaiting == "set_position":
        user = get_user(data, uid)
        if user:
            user["position"] = text
            save_data(data)
        context.user_data["awaiting"] = None
        await update.message.reply_text("✅ Посаду оновлено!", reply_markup=get_main_keyboard())
        return

    if awaiting == "mark_custom_hours":
        try:
            hours = int(text)
            if hours < 1 or hours > 24:
                raise ValueError
            mark_date = context.user_data.get("mark_date", str(date.today()))
            user = get_user(data, uid)
            if user:
                user["work_days"][mark_date] = hours
                save_data(data)
            context.user_data["awaiting"] = None
            d = datetime.strptime(mark_date, "%Y-%m-%d").date()
            user = get_user(data, uid)
            kb = build_calendar_keyboard(user["work_days"], d.year, d.month)
            await update.message.reply_text(
                f"✅ *{mark_date}* — 🟨 *{hours} год* збережено!\n\n📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
                parse_mode="Markdown",
                reply_markup=kb
            )
        except:
            await update.message.reply_text("❌ Введіть ціле число від 1 до 24:")
        return

    if awaiting == "delete_day":
        user = get_user(data, uid)
        if user and text in user["work_days"]:
            del user["work_days"][text]
            save_data(data)
            await update.message.reply_text(f"✅ День *{text}* видалено.", parse_mode="Markdown", reply_markup=get_main_keyboard())
        else:
            await update.message.reply_text("❌ Дата не знайдена. Формат: РРРР-ММ-ДД", reply_markup=get_main_keyboard())
        context.user_data["awaiting"] = None
        return

    if awaiting == "set_morning_time":
        try:
            t = datetime.strptime(text.strip(), "%H:%M")
            user = get_user(data, uid)
            if user:
                if "notifications" not in user:
                    user["notifications"] = get_user_notif(user)
                user["notifications"]["morning_time"] = text.strip()
                save_data(data)
            context.user_data["awaiting"] = None
            await update.message.reply_text(
                f"✅ Час ранкового нагадування встановлено: *{text.strip()} UTC*",
                parse_mode="Markdown",
                reply_markup=get_main_keyboard()
            )
        except:
            await update.message.reply_text("❌ Невірний формат. Введіть час у форматі ГГ:ХХ (наприклад 08:00):")
        return

    if awaiting == "set_evening_time":
        try:
            t = datetime.strptime(text.strip(), "%H:%M")
            user = get_user(data, uid)
            if user:
                if "notifications" not in user:
                    user["notifications"] = get_user_notif(user)
                user["notifications"]["evening_time"] = text.strip()
                save_data(data)
            context.user_data["awaiting"] = None
            await update.message.reply_text(
                f"✅ Час вечірнього нагадування встановлено: *{text.strip()} UTC*",
                parse_mode="Markdown",
                reply_markup=get_main_keyboard()
            )
        except:
            await update.message.reply_text("❌ Невірний формат. Введіть час у форматі ГГ:ХХ (наприклад 21:00):")
        return

    user = get_user(data, uid)
    if user is None:
        await update.message.reply_text("Спочатку зареєструйтесь: /start")
        return

    if text == "📅 Календар":
        now = date.today()
        kb = build_calendar_keyboard(user["work_days"], now.year, now.month)
        await update.message.reply_text(
            "📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
            parse_mode="Markdown",
            reply_markup=kb
        )

    elif text == "👤 Профіль":
        all_stats = compute_stats(user)
        now = date.today()
        month_stats = compute_stats(user, now.year, now.month)
        streak = compute_current_streak(user["work_days"])
        profile_text = (
            f"👤 *{user['name']}*\n"
            f"💼 {user.get('position', 'не вказано')}\n"
            f"📅 Зареєстровано: {user.get('created_at', '—')}\n\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🗓 *{MONTHS_UA[now.month-1]} {now.year}:*\n"
            f"  📆 Днів: *{month_stats[0]}*  |  ⏱ Годин: *{month_stats[1]}*\n"
            f"  🟩 ×{month_stats[2]}  🟦 ×{month_stats[3]}  🟨 ×{month_stats[4]}\n\n"
            f"📈 *За весь час:*\n"
            f"  📆 Днів: *{all_stats[0]}*  |  ⏱ Годин: *{all_stats[1]}*\n"
            f"  🟩 ×{all_stats[2]}  🟦 ×{all_stats[3]}  🟨 ×{all_stats[4]}\n"
            f"  📊 Середня зміна: *{all_stats[5]} год*\n\n"
            f"🔥 Поточна серія: *{streak} дн. підряд*"
        )
        await update.message.reply_text(profile_text, parse_mode="Markdown")

    elif text == "📊 Статистика":
        now = date.today()
        prev_month = now.month - 1 if now.month > 1 else 12
        prev_year = now.year if now.month > 1 else now.year - 1
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(f"{MONTHS_UA[now.month-1]} {now.year}", callback_data=f"STATS_MONTH_{now.year}_{now.month}"),
                InlineKeyboardButton(f"Рік {now.year}", callback_data=f"STATS_YEAR_{now.year}")
            ],
            [
                InlineKeyboardButton(f"{MONTHS_UA[prev_month-1]} {prev_year}", callback_data=f"STATS_MONTH_{prev_year}_{prev_month}"),
                InlineKeyboardButton("📊 Весь час", callback_data="STATS_ALL")
            ]
        ])
        await update.message.reply_text("📊 Оберіть період статистики:", reply_markup=kb)

    elif text == "✏️ Відмітити день":
        now = date.today()
        yesterday = now - timedelta(days=1)
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(f"📍 Сьогодні ({now.day}.{now.month:02d})", callback_data=f"CAL_DAY_{now}"),
                InlineKeyboardButton(f"Вчора ({yesterday.day}.{yesterday.month:02d})", callback_data=f"CAL_DAY_{yesterday}")
            ],
            [InlineKeyboardButton("📅 Відкрити календар", callback_data=f"CAL_GOTO_{now.year}_{now.month}")]
        ])
        await update.message.reply_text("✏️ Оберіть день для відмітки:", reply_markup=kb)

    elif text == "🔔 Нагадування":
        await update.message.reply_text(
            build_notifications_text(user),
            parse_mode="Markdown",
            reply_markup=build_notifications_menu(user)
        )

    elif text == "⚙️ Налаштування":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✏️ Змінити ім'я", callback_data="SET_NAME")],
            [InlineKeyboardButton("💼 Змінити посаду", callback_data="SET_POSITION")],
            [InlineKeyboardButton("🗑 Видалити відмітку дня", callback_data="SET_DEL_DAY")]
        ])
        await update.message.reply_text("⚙️ *Налаштування*", parse_mode="Markdown", reply_markup=kb)

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cb = query.data
    uid = query.from_user.id
    data = load_data()
    user = get_user(data, uid)

    if user is None:
        await query.message.reply_text("Спочатку зареєструйтесь: /start")
        return

    if cb == "CAL_NOP":
        return

    if cb.startswith("CAL_PREV_") or cb.startswith("CAL_NEXT_"):
        parts = cb.split("_")
        direction = parts[1]
        year = int(parts[2])
        month = int(parts[3])
        if direction == "PREV":
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        else:
            month += 1
            if month == 13:
                month = 1
                year += 1
        kb = build_calendar_keyboard(user["work_days"], year, month)
        await query.message.edit_reply_markup(reply_markup=kb)
        return

    if cb.startswith("CAL_GOTO_"):
        parts = cb.split("_")
        year = int(parts[2])
        month = int(parts[3])
        kb = build_calendar_keyboard(user["work_days"], year, month)
        try:
            await query.message.edit_text(
                "📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
                parse_mode="Markdown",
                reply_markup=kb
            )
        except:
            await query.message.reply_text(
                "📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
                parse_mode="Markdown",
                reply_markup=kb
            )
        return

    if cb.startswith("CAL_DAY_"):
        date_str = cb.replace("CAL_DAY_", "")
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        except:
            return
        context.user_data["mark_date"] = date_str
        existing = user["work_days"].get(date_str)
        weekdays = ["Понеділок","Вівторок","Середа","Четвер","П'ятниця","Субота","Неділя"]
        weekday = weekdays[d.weekday()]
        day_ua = d.strftime("%d.%m.%Y")
        header = f"📅 *{weekday}, {day_ua}*"
        if existing:
            icon = "🟩" if existing == 12 else ("🟦" if existing == 8 else "🟨")
            header += f"\n\n{icon} Вже відмічено: *{existing} год*\nОберіть нове значення або видаліть:"
        else:
            header += "\n\nОберіть тривалість зміни:"
        kb = build_day_mark_keyboard(date_str, d.year, d.month)
        try:
            await query.message.edit_text(header, parse_mode="Markdown", reply_markup=kb)
        except:
            await query.message.reply_text(header, parse_mode="Markdown", reply_markup=kb)
        return

    if cb.startswith("MARK_"):
        parts = cb.split("_", 2)
        action = parts[1]
        date_str = parts[2]
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        except:
            return

        if action == "DEL":
            if date_str in user["work_days"]:
                del user["work_days"][date_str]
                save_data(data)
            kb = build_calendar_keyboard(user["work_days"], d.year, d.month)
            await query.message.edit_text(
                f"🗑 *{date_str}* — відмітку видалено\n\n📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
                parse_mode="Markdown",
                reply_markup=kb
            )
            return

        if action == "CUSTOM":
            context.user_data["mark_date"] = date_str
            context.user_data["awaiting"] = "mark_custom_hours"
            await query.message.edit_text(f"✏️ Введіть кількість годин для *{date_str}* (1–24):", parse_mode="Markdown")
            return

        hours = int(action)
        user["work_days"][date_str] = hours
        save_data(data)
        icon = "🟩" if hours == 12 else "🟦"
        kb = build_calendar_keyboard(user["work_days"], d.year, d.month)
        await query.message.edit_text(
            f"✅ *{date_str}* — {icon} *{hours} год* збережено!\n\n📅 *Календар роботи*\n\nНатисніть на день щоб відмітити зміну:",
            parse_mode="Markdown",
            reply_markup=kb
        )
        return

    if cb.startswith("STATS_MONTH_"):
        parts = cb.split("_")
        year = int(parts[2])
        month = int(parts[3])
        if month == 0:
            month = 12
            year -= 1
        if month > 12:
            month = 1
            year += 1
        stats = compute_stats(user, year, month)
        prev_month = month - 1 if month > 1 else 12
        prev_year = year if month > 1 else year - 1
        next_month = month + 1 if month < 12 else 1
        next_year = year if month < 12 else year + 1
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("◀️", callback_data=f"STATS_MONTH_{prev_year}_{prev_month}"),
                InlineKeyboardButton(f"{MONTHS_UA[month-1]} {year}", callback_data="CAL_NOP"),
                InlineKeyboardButton("▶️", callback_data=f"STATS_MONTH_{next_year}_{next_month}")
            ],
            [InlineKeyboardButton("📅 Переглянути у календарі", callback_data=f"CAL_GOTO_{year}_{month}")]
        ])
        await query.message.edit_text(
            format_stats_text(stats, f"{MONTHS_UA[month-1]} {year}"),
            parse_mode="Markdown",
            reply_markup=kb
        )
        return

    if cb.startswith("STATS_YEAR_"):
        year = int(cb.split("_")[2])
        stats = compute_stats(user, year)
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("◀️", callback_data=f"STATS_YEAR_{year-1}"),
                InlineKeyboardButton(str(year), callback_data="CAL_NOP"),
                InlineKeyboardButton("▶️", callback_data=f"STATS_YEAR_{year+1}")
            ]
        ])
        await query.message.edit_text(format_stats_text(stats, f"Рік {year}"), parse_mode="Markdown", reply_markup=kb)
        return

    if cb == "STATS_ALL":
        stats = compute_stats(user)
        await query.message.edit_text(format_stats_text(stats, "Весь час"), parse_mode="Markdown")
        return

    if cb == "SET_NAME":
        context.user_data["awaiting"] = "set_name"
        await query.message.edit_text("✏️ Введіть нове ім'я:")
        return

    if cb == "SET_POSITION":
        context.user_data["awaiting"] = "set_position"
        await query.message.edit_text("💼 Введіть нову посаду:")
        return

    if cb == "SET_DEL_DAY":
        context.user_data["awaiting"] = "delete_day"
        await query.message.edit_text("🗑 Введіть дату для видалення (РРРР-ММ-ДД):")
        return

    if cb.startswith("NOTIF_"):
        action = cb.replace("NOTIF_", "")
        if "notifications" not in user:
            user["notifications"] = get_user_notif(user)
        notif = user["notifications"]

        if action == "TOGGLE_MASTER":
            notif["enabled"] = not notif.get("enabled", True)
        elif action == "TOGGLE_MORNING":
            notif["morning"] = not notif.get("morning", True)
        elif action == "TOGGLE_EVENING":
            notif["evening"] = not notif.get("evening", True)
        elif action == "TOGGLE_MISSED":
            notif["missed_yesterday"] = not notif.get("missed_yesterday", True)
        elif action == "SET_MORNING_TIME":
            context.user_data["awaiting"] = "set_morning_time"
            await query.message.edit_text(
                "⏰ Введіть час ранкового нагадування (UTC):\nФормат: ГГ:ХХ, наприклад *07:00*\n\n_Для України: UTC+2 (зима) або UTC+3 (літо)_\n_Тобто щоб отримати о 9:00 за Київом влітку — введіть 06:00_",
                parse_mode="Markdown"
            )
            return
        elif action == "SET_EVENING_TIME":
            context.user_data["awaiting"] = "set_evening_time"
            await query.message.edit_text(
                "⏰ Введіть час вечірнього нагадування (UTC):\nФормат: ГГ:ХХ, наприклад *19:00*\n\n_Для України: UTC+2 (зима) або UTC+3 (літо)_\n_Тобто щоб отримати о 21:00 за Київом влітку — введіть 18:00_",
                parse_mode="Markdown"
            )
            return
        elif action == "TEST":
            save_data(data)
            now = date.today()
            today_key = str(now)
            yesterday_key = str(now - timedelta(days=1))
            today_marked = today_key in user.get("work_days", {})
            yesterday_marked = yesterday_key in user.get("work_days", {})
            import random
            name = user.get("name", "")
            weekdays = ["Понеділок","Вівторок","Середа","Четвер","П'ятниця","Субота","Неділя"]
            weekday = weekdays[now.weekday()]
            test_lines = ["🧪 *Тест нагадувань*\n"]
            test_lines.append(f"Сьогодні відмічено: {'✅ Так' if today_marked else '❌ Ні'}")
            test_lines.append(f"Вчора відмічено: {'✅ Так' if yesterday_marked else '❌ Ні'}\n")
            if not today_marked:
                msg = random.choice(REMIND_MESSAGES_EVENING).format(name=name)
                test_lines.append("📨 *Вечірнє нагадування:*\n" + msg)
            else:
                test_lines.append("📨 Вечірнє: не потрібне (сьогодні вже відмічено ✅)")
            if not yesterday_marked:
                yest_str = (now - timedelta(days=1)).strftime("%d.%m.%Y")
                msg = random.choice(REMIND_MISSED_YESTERDAY).format(name=name, yesterday=yest_str)
                test_lines.append("\n📨 *Нагадування про вчора:*\n" + msg)
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Назад", callback_data="NOTIF_BACK")]])
            await query.message.edit_text("\n".join(test_lines), parse_mode="Markdown", reply_markup=kb)
            return
        elif action == "BACK":
            await query.message.edit_text(
                build_notifications_text(user),
                parse_mode="Markdown",
                reply_markup=build_notifications_menu(user)
            )
            return

        save_data(data)
        await query.message.edit_text(
            build_notifications_text(user),
            parse_mode="Markdown",
            reply_markup=build_notifications_menu(user)
        )
        return

async def job_morning(app):
    import random
    data = load_data()
    now = date.today()
    yesterday = now - timedelta(days=1)
    yesterday_str = str(yesterday)
    weekdays = ["Понеділок","Вівторок","Середа","Четвер","П'ятниця","Субота","Неділя"]
    weekday = weekdays[now.weekday()]

    current_hour_minute = datetime.utcnow().strftime("%H:%M")

    for uid, user in data.items():
        notif = get_user_notif(user)
        if not notif.get("enabled", True):
            continue
        if not notif.get("morning", True):
            continue
        if notif.get("morning_time", "08:00") != current_hour_minute:
            continue
        name = user.get("name", "")
        messages = []
        msg = random.choice(REMIND_MESSAGES_MORNING).format(name=name, weekday=weekday)
        messages.append(msg)
        if notif.get("missed_yesterday", True) and yesterday_str not in user.get("work_days", {}):
            yest_display = yesterday.strftime("%d.%m.%Y")
            missed_msg = random.choice(REMIND_MISSED_YESTERDAY).format(name=name, yesterday=yest_display)
            messages.append(missed_msg)

        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✏️ Відмітити зараз", callback_data=f"CAL_DAY_{now}")
        ]])
        try:
            await app.bot.send_message(
                chat_id=int(uid),
                text="\n\n".join(messages),
                parse_mode="Markdown",
                reply_markup=kb
            )
        except TelegramError as e:
            logger.warning(f"Morning push failed for {uid}: {e}")

async def job_evening(app):
    import random
    data = load_data()
    now = date.today()
    today_str = str(now)
    current_hour_minute = datetime.utcnow().strftime("%H:%M")

    for uid, user in data.items():
        notif = get_user_notif(user)
        if not notif.get("enabled", True):
            continue
        if not notif.get("evening", True):
            continue
        if notif.get("evening_time", "21:00") != current_hour_minute:
            continue
        if today_str in user.get("work_days", {}):
            continue
        name = user.get("name", "")
        msg = random.choice(REMIND_MESSAGES_EVENING).format(name=name)
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🟩 12 год", callback_data=f"MARK_12_{today_str}"),
                InlineKeyboardButton("🟦 8 год", callback_data=f"MARK_8_{today_str}")
            ],
            [InlineKeyboardButton("📅 Відкрити календар", callback_data=f"CAL_GOTO_{now.year}_{now.month}")]
        ])
        try:
            await app.bot.send_message(
                chat_id=int(uid),
                text=msg,
                parse_mode="Markdown",
                reply_markup=kb
            )
        except TelegramError as e:
            logger.warning(f"Evening push failed for {uid}: {e}")

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ Невідома команда.")
        return
    data = load_data()
    total_users = len(data)
    total_days = sum(len(u.get("work_days", {})) for u in data.values())
    total_hours = sum(sum(u.get("work_days", {}).values()) for u in data.values())
    now = date.today()
    active_month = sum(
        1 for u in data.values()
        for k in u.get("work_days", {})
        if k.startswith(f"{now.year}-{now.month:02d}")
    )
    notif_enabled = sum(1 for u in data.values() if get_user_notif(u).get("enabled", True))
    lines = [
        "🛡 *АДМІН-ПАНЕЛЬ*\n",
        f"👥 Всього користувачів: *{total_users}*",
        f"📆 Всього відмічених днів: *{total_days}*",
        f"⏱ Всього годин у базі: *{total_hours}*",
        f"📍 Активних записів цього місяця: *{active_month}*",
        f"🔔 З увімкненими нагадуваннями: *{notif_enabled}*\n",
        "━━━━━━━━━━━━━━━━━━",
        "*Список користувачів:*\n"
    ]
    for i, (user_id, user) in enumerate(data.items(), 1):
        td, th, *_ = compute_stats(user)
        month_td, month_th, *_ = compute_stats(user, now.year, now.month)
        notif = get_user_notif(user)
        notif_status = "🔔" if notif.get("enabled", True) else "🔕"
        lines.append(
            f"{i}. {notif_status} 👤 *{user.get('name', '—')}*\n"
            f"   💼 {user.get('position', '—')}\n"
            f"   🆔 `{user_id}`\n"
            f"   📅 З: {user.get('created_at', '—')}\n"
            f"   📊 Всього: {td}дн / {th}год  |  Цей місяць: {month_td}дн / {month_th}год\n"
        )
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def admin_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ Невідома команда.")
        return
    if not context.args:
        await update.message.reply_text("Використання: /auser <telegram_id>")
        return
    data = load_data()
    target_id = context.args[0]
    user = data.get(target_id)
    if not user:
        await update.message.reply_text(f"❌ Користувача з ID {target_id} не знайдено.")
        return
    td, th, d12, d8, do, avg = compute_stats(user)
    now = date.today()
    month_td, month_th, *_ = compute_stats(user, now.year, now.month)
    recent = sorted(user.get("work_days", {}).items(), reverse=True)[:10]
    recent_lines = "\n".join(f"  {k} — {v} год" for k, v in recent)
    notif = get_user_notif(user)
    text = (
        f"👤 *{user.get('name', '—')}*\n"
        f"💼 {user.get('position', '—')}\n"
        f"🆔 {target_id}\n"
        f"📅 Зареєстровано: {user.get('created_at', '—')}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📊 *Загальна статистика:*\n"
        f"  📆 Днів: *{td}*  |  ⏱ Годин: *{th}*\n"
        f"  🟩 ×{d12}  🟦 ×{d8}  🟨 ×{do}  |  сер. {avg}год\n\n"
        f"🗓 *{MONTHS_UA[now.month-1]} {now.year}:*\n"
        f"  📆 Днів: *{month_td}*  |  ⏱ Годин: *{month_th}*\n\n"
        f"🔔 *Нагадування:* {'увімк' if notif.get('enabled') else 'вимк'}\n"
        f"  ☀️ Ранкове: {notif.get('morning_time','08:00')} UTC\n"
        f"  🌙 Вечірнє: {notif.get('evening_time','21:00')} UTC\n\n"
        f"🕐 *Останні 10 записів:*\n{recent_lines}"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_push(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text("❌ Невідома команда.")
        return
    if not context.args:
        await update.message.reply_text("Використання: /apush <повідомлення>")
        return
    msg_text = " ".join(context.args)
    data = load_data()
    sent = 0
    failed = 0
    for user_id, user in data.items():
        try:
            await app.bot.send_message(
                chat_id=int(user_id),
                text=f"📢 *Повідомлення від адміністратора:*\n\n{msg_text}",
                parse_mode="Markdown"
            )
            sent += 1
        except TelegramError:
            failed += 1
    await update.message.reply_text(f"✅ Надіслано: {sent}\n❌ Помилок: {failed}")

async def scheduler_loop(app):
    while True:
        await asyncio.gather(
            job_morning(app),
            job_evening(app)
        )
        await asyncio.sleep(60)

def main():
    TOKEN = "8545710245:AAGsk1f5yPxf7YnIiwIPvVEsfiNyYpK39lo"
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("register", register))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("auser", admin_user))
    app.add_handler(CommandHandler("apush", admin_push))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("✅ Бот запущено з push-нагадуваннями...")

    async def post_init(application):
        asyncio.create_task(scheduler_loop(application))

    app.post_init = post_init
    app.run_polling()

if __name__ == "__main__":
    main()