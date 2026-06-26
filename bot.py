import os
import json
import logging
from datetime import datetime, date, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("BOT_TOKEN", "")

# ── TASK DEFINITIONS ──
TASKS = {
    "namaz": {
        "label": "🕌 নামাজ — পবিত্র মিশন",
        "color": "gold",
        "items": [
            {"id": "fajr",    "name": "ফজর",    "xp": 10},
            {"id": "dhuhr",   "name": "যোহর",   "xp": 10},
            {"id": "asr",     "name": "আসর",    "xp": 10},
            {"id": "maghrib", "name": "মাগরিব", "xp": 10},
            {"id": "isha",    "name": "ইশা",    "xp": 10},
        ]
    },
    "workout": {
        "label": "💪 শক্তি বৃদ্ধি — Jin-Woo Protocol",
        "color": "green",
        "items": [
            {"id": "squat",    "name": "Squats ১০০টা",   "xp": 15},
            {"id": "pushup",   "name": "Push-ups ১০০টা", "xp": 15},
            {"id": "situp",    "name": "Sit-ups ১০০টা",  "xp": 15},
            {"id": "run",      "name": "Running ৩০ মিনিট","xp": 20},
        ]
    },
    "youtube": {
        "label": "🎬 YouTube মিশন",
        "color": "red",
        "items": [
            {"id": "yt_script", "name": "স্ক্রিপ্ট লেখা",  "xp": 20},
            {"id": "yt_voice",  "name": "ভয়েস রেকর্ড",    "xp": 20},
            {"id": "yt_edit",   "name": "ভিডিও এডিট",     "xp": 20},
            {"id": "yt_thumb",  "name": "Thumbnail বানানো","xp": 10},
            {"id": "yt_upload", "name": "ভিডিও আপলোড",    "xp": 15},
        ]
    },
    "rest": {
        "label": "😴 রিকভারি",
        "color": "purple",
        "items": [
            {"id": "sleep",  "name": "ঠিকমতো ঘুম",         "xp": 10},
            {"id": "family", "name": "পরিবারের সাথে সময়", "xp": 10},
        ]
    }
}

ALL_TASKS = []
for cat_data in TASKS.values():
    ALL_TASKS.extend(cat_data["items"])

TOTAL_XP = sum(t["xp"] for t in ALL_TASKS)

DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def today_key():
    return date.today().isoformat()

def get_user_today(user_id):
    data = load_data()
    uid = str(user_id)
    key = today_key()
    if uid not in data:
        data[uid] = {}
    if key not in data[uid]:
        data[uid][key] = {}
    return data, uid, key

def get_done_tasks(user_id):
    data = load_data()
    uid = str(user_id)
    key = today_key()
    if uid not in data or key not in data[uid]:
        return {}
    return data[uid][key]

def calc_xp(done_tasks):
    xp = 0
    for t in ALL_TASKS:
        if done_tasks.get(t["id"]):
            xp += t["xp"]
    return xp

def get_rank(pct):
    if pct >= 100: return "S-RANK ⭐⭐⭐"
    if pct >= 80:  return "A-RANK ⭐⭐"
    if pct >= 60:  return "B-RANK ⭐"
    if pct >= 40:  return "C-RANK"
    if pct >= 20:  return "D-RANK"
    return "E-RANK"

def calc_streak(user_id):
    data = load_data()
    uid = str(user_id)
    if uid not in data:
        return 0
    streak = 0
    for i in range(365):
        d = (date.today() - timedelta(days=i)).isoformat()
        day_data = data[uid].get(d, {})
        done = sum(1 for t in ALL_TASKS if day_data.get(t["id"]))
        if done == len(ALL_TASKS):
            streak += 1
        elif i > 0:
            break
    return streak

# ── SYSTEM NOTIFICATION MESSAGE ──
def build_notification(task_name, xp_earned, total_xp, rank):
    pct = int(total_xp / TOTAL_XP * 100)
    bar_filled = int(pct / 10)
    bar = "█" * bar_filled + "░" * (10 - bar_filled)
    return (
        f"╔══════════════════════╗\n"
        f"║  【 SYSTEM 】         ║\n"
        f"╚══════════════════════╝\n"
        f"\n"
        f"✦ QUEST COMPLETE ✦\n"
        f"\n"
        f"『 {task_name} 』\n"
        f"— OBJECTIVE ACHIEVED —\n"
        f"\n"
        f"┌─────────────────────┐\n"
        f"│ + {xp_earned} XP অর্জিত        │\n"
        f"│ Total: {total_xp}/{TOTAL_XP} XP     │\n"
        f"│ [{bar}] {pct}%│\n"
        f"│ Rank: {rank:<15}│\n"
        f"└─────────────────────┘\n"
        f"\n"
        f"[ চালিয়ে যাও, Hunter ]"
    )

# ── QUEST BOARD ──
def build_quest_board(done_tasks):
    xp = calc_xp(done_tasks)
    pct = int(xp / TOTAL_XP * 100) if TOTAL_XP > 0 else 0
    bar_filled = int(pct / 10)
    bar = "█" * bar_filled + "░" * (10 - bar_filled)
    rank = get_rank(pct)
    done_count = sum(1 for t in ALL_TASKS if done_tasks.get(t["id"]))
    total_count = len(ALL_TASKS)

    text = (
        f"╔══════════════════════╗\n"
        f"║  DAILY QUEST BOARD   ║\n"
        f"╚══════════════════════╝\n"
        f"\n"
        f"🧑‍💻 Player: আল আমিন\n"
        f"⚔️  Rank: {rank}\n"
        f"✅ Progress: {done_count}/{total_count} tasks\n"
        f"⚡ XP: [{bar}] {pct}%\n"
        f"\n"
    )

    for cat_key, cat_data in TASKS.items():
        done_in_cat = sum(1 for t in cat_data["items"] if done_tasks.get(t["id"]))
        total_in_cat = len(cat_data["items"])
        text += f"{cat_data['label']}  ({done_in_cat}/{total_in_cat})\n"
        for t in cat_data["items"]:
            mark = "✓" if done_tasks.get(t["id"]) else "○"
            text += f"  {mark} {t['name']}\n"
        text += "\n"

    if done_count == total_count:
        text += "✦ ALL QUESTS COMPLETE — S-RANK ACHIEVED ✦\n"
    else:
        text += f"[ {total_count - done_count} টা quest বাকি আছে ]"

    return text

def build_keyboard(done_tasks):
    keyboard = []
    for cat_key, cat_data in TASKS.items():
        keyboard.append([InlineKeyboardButton(f"── {cat_data['label']} ──", callback_data="noop")])
        row = []
        for i, t in enumerate(cat_data["items"]):
            mark = "✅" if done_tasks.get(t["id"]) else "⬜"
            btn = InlineKeyboardButton(f"{mark} {t['name']}", callback_data=f"toggle_{t['id']}")
            row.append(btn)
            if len(row) == 2 or i == len(cat_data["items"]) - 1:
                keyboard.append(row)
                row = []

    keyboard.append([
        InlineKeyboardButton("📊 আজকের Review", callback_data="review"),
        InlineKeyboardButton("📜 History", callback_data="history"),
    ])
    keyboard.append([
        InlineKeyboardButton("🔄 নতুন দিন", callback_data="reset"),
    ])
    return InlineKeyboardMarkup(keyboard)

# ── HANDLERS ──
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    done_tasks = get_done_tasks(update.effective_user.id)
    text = (
        "╔══════════════════════╗\n"
        "║   SYSTEM ACTIVATED   ║\n"
        "╚══════════════════════╝\n"
        "\n"
        "『 আল আমিন 』\n"
        "তোমার Daily Quest System\n"
        "চালু হয়েছে।\n"
        "\n"
        "[ ARISE ] 🗡️\n"
    )
    await update.message.reply_text(text)
    board = build_quest_board(done_tasks)
    keyboard = build_keyboard(done_tasks)
    await update.message.reply_text(board, reply_markup=keyboard)

async def quest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    done_tasks = get_done_tasks(update.effective_user.id)
    board = build_quest_board(done_tasks)
    keyboard = build_keyboard(done_tasks)
    await update.message.reply_text(board, reply_markup=keyboard)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data_cb = query.data

    if data_cb == "noop":
        return

    if data_cb.startswith("toggle_"):
        task_id = data_cb.replace("toggle_", "")
        data, uid, key = get_user_today(user_id)
        was_done = data[uid][key].get(task_id, False)
        data[uid][key][task_id] = not was_done
        save_data(data)

        done_tasks = data[uid][key]
        board = build_quest_board(done_tasks)
        keyboard = build_keyboard(done_tasks)

        if not was_done:
            # Find task info
            task_info = next((t for t in ALL_TASKS if t["id"] == task_id), None)
            if task_info:
                xp_now = calc_xp(done_tasks)
                rank = get_rank(int(xp_now / TOTAL_XP * 100) if TOTAL_XP > 0 else 0)
                notif = build_notification(task_info["name"], task_info["xp"], xp_now, rank)
                await context.bot.send_message(chat_id=query.message.chat_id, text=notif)

        try:
            await query.edit_message_text(board, reply_markup=keyboard)
        except Exception:
            pass

    elif data_cb == "review":
        done_tasks = get_done_tasks(user_id)
        xp = calc_xp(done_tasks)
        pct = int(xp / TOTAL_XP * 100) if TOTAL_XP > 0 else 0
        done_count = sum(1 for t in ALL_TASKS if done_tasks.get(t["id"]))
        rank = get_rank(pct)
        streak = calc_streak(user_id)

        msg = (
            f"╔══════════════════════╗\n"
            f"║   DAILY REPORT       ║\n"
            f"╚══════════════════════╝\n"
            f"\n"
            f"📅 {today_key()}\n"
            f"⚔️  Rank: {rank}\n"
            f"✅ Done: {done_count}/{len(ALL_TASKS)}\n"
            f"⚡ XP: {xp}/{TOTAL_XP}\n"
            f"🔥 Streak: {streak} দিন\n"
            f"\n"
        )
        for cat_key, cat_data in TASKS.items():
            done_in_cat = sum(1 for t in cat_data["items"] if done_tasks.get(t["id"]))
            total_in_cat = len(cat_data["items"])
            status = "✓" if done_in_cat == total_in_cat else f"{done_in_cat}/{total_in_cat}"
            msg += f"{cat_data['label']}: {status}\n"

        if pct == 100:
            msg += "\n✦ PERFECT DAY — S-RANK ACHIEVED ✦"
        elif pct >= 60:
            msg += "\n[ ভালো চলছে, Hunter! ]"
        else:
            msg += "\n[ আরও পারবে তুমি! ]"

        await context.bot.send_message(chat_id=query.message.chat_id, text=msg)

    elif data_cb == "history":
        data = load_data()
        uid = str(user_id)
        if uid not in data:
            await context.bot.send_message(chat_id=query.message.chat_id, text="কোনো history নেই এখনো।")
            return

        user_data = data[uid]
        sorted_days = sorted(user_data.keys(), reverse=True)[:7]
        streak = calc_streak(user_id)

        msg = (
            f"╔══════════════════════╗\n"
            f"║   QUEST HISTORY      ║\n"
            f"╚══════════════════════╝\n"
            f"\n"
            f"🔥 Streak: {streak} দিন\n"
            f"\n"
            f"[ Last 7 Days ]\n\n"
        )
        for day in sorted_days:
            day_data = user_data[day]
            done = sum(1 for t in ALL_TASKS if day_data.get(t["id"]))
            total = len(ALL_TASKS)
            pct = int(done / total * 100) if total > 0 else 0
            bar_f = int(pct / 10)
            bar = "█" * bar_f + "░" * (10 - bar_f)
            rank = get_rank(pct)
            msg += f"📅 {day}\n"
            msg += f"   [{bar}] {pct}%\n"
            msg += f"   {done}/{total} tasks — {rank}\n\n"

        await context.bot.send_message(chat_id=query.message.chat_id, text=msg)

    elif data_cb == "reset":
        data, uid, key = get_user_today(user_id)
        data[uid][key] = {}
        save_data(data)
        done_tasks = {}
        board = build_quest_board(done_tasks)
        keyboard = build_keyboard(done_tasks)
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="🔄 নতুন দিন শুরু হয়েছে!\n\n[ ARISE AGAIN ] 🗡️"
        )
        try:
            await query.edit_message_text(board, reply_markup=keyboard)
        except Exception:
            pass

# ── MAIN ──
def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("quest", quest))
    app.add_handler(CallbackQueryHandler(button_handler))
    logger.info("Bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
