import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from openai import OpenAI

# ❗ ВСТАВЬ СВОИ КЛЮЧИ
BOT_TOKEN = "8328675568:AAENdoW5jmStiVOxRgiPYYwGE_Sv8c1w96A"
OPENROUTER_KEY = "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"

# ------------ OpenRouter клиент ---------------
client = OpenAI(
    api_key=OPENROUTER_KEY,
    base_url="https://openrouter.ai/api/v1"
)

# ------------ Инициализация бота -------------
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ------------ База данных --------------------
def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            question TEXT,
            answer TEXT,
            timestamp TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            lives INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def save_history(user_id, question, answer):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO history (user_id, question, answer, timestamp)
        VALUES (?, ?, ?, ?)
    """, (user_id, question, answer, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def load_history(user_id, limit=10):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        SELECT question, answer, timestamp
        FROM history
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT ?
    """, (user_id, limit))
    rows = cur.fetchall()
    conn.close()
    return rows

# ------------ Жизни --------------------------
def add_lives(user_id, points=5):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("SELECT lives FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row:
        new_lives = row[0] + points
        cur.execute("UPDATE users SET lives = ? WHERE user_id = ?", (new_lives, user_id))
    else:
        cur.execute("INSERT INTO users (user_id, lives) VALUES (?, ?)", (user_id, points))
    conn.commit()
    conn.close()

def get_lives(user_id):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("SELECT lives FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else 0

def remove_life(user_id, points=1):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("SELECT lives FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row and row[0] > 0:
        new_lives = max(row[0] - points, 0)
        cur.execute("UPDATE users SET lives = ? WHERE user_id = ?", (new_lives, user_id))
        conn.commit()
    conn.close()

init_db()

# ------------ FSM ----------------------------
class Form(StatesGroup):
    school_class = State()
    subject = State()
    author = State()
    paragraph = State()
    question = State()

# ------------ /start -------------------------
@dp.message(CommandStart())
async def start(message: types.Message, state: FSMContext):
    kb = ReplyKeyboardBuilder()
    kb.button(text="Начать")
    kb.button(text="История")
    kb.button(text="Играть")
    kb.adjust(2)

    await message.answer(
        "Привет! Я бот, который отвечает на вопросы по учебникам.\n"
        "Нажмите кнопку чтобы начать или играть в игру Mario.",
        reply_markup=kb.as_markup(resize_keyboard=True)
    )

# ------------ История ------------------------
@dp.message(lambda m: m.text == "История")
async def history(message: types.Message):
    user_id = message.from_user.id
    rows = load_history(user_id)
    if not rows:
        await message.answer("История пуста.")
        return
    text = "📚 *Последние вопросы:*\n\n"
    for q, a, t in rows:
        text += f"🕒 `{t}`\n❓ *{q}*\n💬 {a[:200]}...\n\n"
    await message.answer(text, parse_mode="Markdown")

# ------------ Играть -------------------------
@dp.message(lambda m: m.text == "Играть")
async def play_game(message: types.Message):
    user_id = message.from_user.id
    lives = get_lives(user_id)
    if lives <= 0:
        await message.answer("💀 У вас нет жизней! Игра недоступна.")
        return
    await message.answer(
        f"🎮 Начинаем игру! Жизни: {lives}\n"
        f"[Играть в Mario](http://feresr.com/smb/smb-.html)",
        parse_mode="Markdown"
    )

# ------------ Диалог -------------------------
@dp.message(lambda m: m.text == "Начать")
async def choose_class(message: types.Message, state: FSMContext):
    kb = ReplyKeyboardBuilder()
    for i in range(1, 12):
        kb.button(text=str(i))
    kb.adjust(4)
    kb.button(text="История")
    kb.button(text="Играть")
    await message.answer("Выберите класс:", reply_markup=kb.as_markup(resize_keyboard=True))
    await state.set_state(Form.school_class)

@dp.message(Form.school_class)
async def choose_subject(message: types.Message, state: FSMContext):
    await state.update_data(school_class=message.text)
    subjects = ["Математика", "Русский язык", "Литература", "История",
                "Физика", "География", "Биология", "Химия", "Английский язык"]
    kb = ReplyKeyboardBuilder()
    for s in subjects:
        kb.button(text=s)
    kb.adjust(2)
    await message.answer("Выберите предмет:", reply_markup=kb.as_markup(resize_keyboard=True))
    await state.set_state(Form.subject)

@dp.message(Form.subject)
async def ask_author(message: types.Message, state: FSMContext):
    await state.update_data(subject=message.text)
    await message.answer("Введите автора учебника:", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(Form.author)

@dp.message(Form.author)
async def ask_paragraph(message: types.Message, state: FSMContext):
    await state.update_data(author=message.text)
    await message.answer("Введите номер параграфа:")
    await state.set_state(Form.paragraph)

@dp.message(Form.paragraph)
async def ask_question(message: types.Message, state: FSMContext):
    await state.update_data(paragraph=message.text)
    await message.answer("Введите ваш вопрос:")
    await state.set_state(Form.question)

# ------------ Обработка вопроса -------------
@dp.message(Form.question)
async def process_question(message: types.Message, state: FSMContext):
    await state.update_data(question=message.text)
    data = await state.get_data()

    prompt = f"""
Ты — ИИ, который помогает с учебниками.

Класс: {data['school_class']}
Предмет: {data['subject']}
Автор: {data['author']}
Параграф: {data['paragraph']}
Вопрос: {data['question']}

Сформируй ясный, простой и точный ответ.
"""
    await message.answer("⏳ Ищу ответ, пожалуйста подождите...")
    try:
        response = client.chat.completions.create(
            model="allenai/molmo-2-8b:free",#"allenai/molmo-2-8b:free"
            messages=[{"role": "user", "content": prompt}]
        )
        answer = response.choices[0].message.content
    except Exception as e:
        answer = f"Ошибка ИИ: {e}"

    save_history(user_id=message.from_user.id, question=data["question"], answer=answer)

    # Добавляем 5 жизней за вопрос
    add_lives(message.from_user.id, 5)
    lives = get_lives(message.from_user.id)

    kb = ReplyKeyboardBuilder()
    kb.button(text="Начать")
    kb.button(text="История")
    kb.button(text="Играть")
    kb.adjust(2)

    await message.answer(f"{answer}\n\n✅ Вы получили 5 жизней. Текущие жизни: {lives}",
                         reply_markup=kb.as_markup(resize_keyboard=True))
    await state.clear()

# ------------ Запуск -------------------------
if __name__ == "__main__":
    print("Бот запущен...")
    dp.run_polling(bot)
