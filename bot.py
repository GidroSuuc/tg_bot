import asyncio
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

BOT_TOKEN = "BOT_TOKEN_HERE"

ADMIN_ID = 0 # сюда вставляем свой ID

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "orders.db"

class Order(StatesGroup):
    waiting_text = State()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            text TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()

def save_order(user_id: int, username: str, text: str) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "INSERT INTO orders (user_id, username, text) VALUES (?, ?, ?)",
        (user_id, username, text),
    )
    conn.commit()
    order_id = cur.lastrowid
    conn.close()
    return order_id

def get_orders(limit: int = 10):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, username, text, created_at FROM orders ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return rows

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.set_state(Order.waiting_text)
    await message.answer(
        "Привет! 👋\n"
        "Опиши свою заявку одним сообщением — я сохраню её и передам администратору.\n\n"
        "Команды:\n"
        "/start — начать новую заявку\n"
        "/cancel — отменить\n"
        "/list — последние заявки (только для админа)"
    )

@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Отменено. Чтобы начать заново — /start")

@dp.message(Command("list"))
async def cmd_list(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("Команда доступна только администратору.")
        return
    orders = get_orders()
    if not orders:
        await message.answer("Заявок пока нет.")
        return
    lines = []
    for oid, username, text, created_at in orders:
        lines.append(f"#{oid} @{username or '—'} ({created_at}):\n{text}\n")
    await message.answer("\n".join(lines))

@dp.message(Order.waiting_text, F.text)
async def save_order_handler(message: Message, state: FSMContext):
    text = message.text.strip()
    if len(text) < 5:
        await message.answer("Слишком коротко. Опиши заявку подробнее (минимум 5 символов).")
        return
    if len(text) > 1000:
        await message.answer("Слишком длинно. Сократи до 1000 символов.")
        return
    order_id = save_order(message.from_user.id, message.from_user.username or "", text)
    await state.clear()
    await message.answer(
        f"Заявка #{order_id} сохранена ✅\n"
        "Администратор получит уведомление. Чтобы создать новую — /start"
    )
    await bot.send_message(
        ADMIN_ID,
        f"📥 Новая заявка #{order_id}\n"
        f"От: @{message.from_user.username or message.from_user.id}\n"
        f"Время: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
        f"{text}",
    )

@dp.message()
async def fallback(message: Message):
    await message.answer("Чтобы оставить заявку — /start")

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())