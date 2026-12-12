
import asyncio
import json
import os
import html

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    InputMediaPhoto
)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode


# ================ SOZLAMALAR ================

TOKEN = os.getenv("9226727995:AAHvQUJr29I-M0M3FlHqluBbddTkimUF9YU")
ADMIN_ID = int(os.getenv("5368627954", "0"))

PHOTOS_FILE = "photos.json"
USERS_FILE = "users.json"
PAGE_SIZE = 10

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

dp = Dispatcher()
user_results = {}


# ================ JSON FAYLLAR ================

def load_json(filename, default):
    if not os.path.exists(filename):
        return default.copy()

    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data if isinstance(data, type(default)) else default.copy()

    except (json.JSONDecodeError, OSError):
        return default.copy()


def save_json(filename, data):
    temp = filename + ".tmp"

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    os.replace(temp, filename)


photos = load_json(PHOTOS_FILE, [])
users = load_json(USERS_FILE, {})

fixed_photos = []

for item in photos:
    if isinstance(item, str):
        fixed_photos.append({
            "file_id": item,
            "category": "♂️ O'g'il bola",
            "keywords": ""
        })

    elif isinstance(item, dict) and item.get("file_id"):
        fixed_photos.append({
            "file_id": item["file_id"],
            "category": item.get("category", "♂️ O'g'il bola"),
            "keywords": item.get("keywords", "")
        })

photos = fixed_photos
save_json(PHOTOS_FILE, photos)


def register_user(user_id):
    key = str(user_id)

    if key not in users or not isinstance(users[key], dict):
        users[key] = {"notifications": False}
    else:
        users[key].setdefault("notifications", False)

    save_json(USERS_FILE, users)


def notifications_enabled(user_id):
    item = users.get(str(user_id), {})
    return (
        isinstance(item, dict)
        and item.get("notifications") is True
    )


# ================ MENYU ================

def main_menu(is_admin=False):
    keyboard = [
        [
            KeyboardButton(text="♂️ O'g'il bola"),
            KeyboardButton(text="♀️ Qiz bola")
        ],
        [
            KeyboardButton(text="🔍 Rasm qidirish"),
            KeyboardButton(text="🔔 Bildirishnomalar")
        ],
        [
            KeyboardButton(text="🆘 Yordam so'rash"),
            KeyboardButton(text="📢 Shikoyat qilish")
        ]
    ]

    if is_admin:
        keyboard.append([
            KeyboardButton(text="📤 Rasm joylash")
        ])

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )


def back_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⬅️ Bekor qilish")]
        ],
        resize_keyboard=True
    )


def notification_menu(user_id):
    enabled = notifications_enabled(user_id)

    text = (
        "🔕 Bildirishnomalarni o'chirish"
        if enabled else
        "🔔 Bildirishnomalarni yoqish"
    )

    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=text,
                callback_data="toggle_notifications"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Asosiy menyu",
                callback_data="main_menu"
            )
        ]
    ])


# ================ HOLATLAR ================

class BotStates(StatesGroup):
    waiting_search = State()
    waiting_category = State()
    waiting_photo = State()
    waiting_keywords = State()
    waiting_suggestion = State()


# ================ RASM SAHIFALARI ================

def photo_keyboard(index, total):
    buttons = []
    nav = []

    if index > 0:
        nav.append(
            InlineKeyboardButton(
                text="⬅️ Oldingi",
                callback_data=f"photos:{max(0, index - PAGE_SIZE)}"
            )
        )

    if index + PAGE_SIZE < total:
        nav.append(
            InlineKeyboardButton(
                text="Keyingi ➡️",
                callback_data=f"photos:{index + PAGE_SIZE}"
            )
        )

    if nav:
        buttons.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def show_photos(message, results, index=0):
    total = len(results)

    if total == 0:
        await message.answer("😕 Hozircha mos rasmlar topilmadi.")
        return

    batch = results[index:index + PAGE_SIZE]

    if not batch:
        await message.answer("Rasmlar topilmadi.")
        return

    user_results[message.chat.id] = results

    await message.answer(
        f"📸 Rasmlar: {index + 1}–"
        f"{index + len(batch)} / {total}"
    )

    keyboard = photo_keyboard(index, total)

    if len(batch) == 1:
        await message.answer_photo(
            photo=batch[0]["file_id"],
            reply_markup=keyboard
        )
    else:
        media = [
            InputMediaPhoto(media=item["file_id"])
            for item in batch
        ]

        await message.answer_media_group(media=media)

        await message.answer(
            "📸 Keyingi rasmlarni ko'rish:",
            reply_markup=keyboard
        )


@dp.callback_query(F.data.startswith("photos:"))
async def photo_page(callback: CallbackQuery):
    try:
        index = int(callback.data.split(":")[1])
        results = user_results.get(callback.message.chat.id)

        if results is None:
            await callback.answer(
                "Qaytadan qidiruv qiling.",
                show_alert=True
            )
            return

        if index < 0 or index >= len(results):
            await callback.answer("Bu sahifa mavjud emas.")
            return

        await callback.answer()

        await show_photos(
            callback.message,
            results,
            index
        )

    except (ValueError, AttributeError, IndexError):
        await callback.answer(
            "Sahifani ochishda xatolik.",
            show_alert=True
        )


# ================ BILDIRISHNOMALAR ================

async def broadcast_new_photo(photo):
    text = (
        "🆕 <b>Yangi rasm qo'shildi!</b>\n\n"
        f"📂 Bo'lim: {html.escape(photo['category'])}\n"
        f"🔎 Kalit so'zlar: "
        f"{html.escape(photo['keywords'] or 'Yo‘q')}"
    )

    targets = [
        uid for uid in list(users.keys())
        if notifications_enabled(uid)
    ]

    sent = 0
    failed = 0

    for uid in targets:
        try:
            await bot.send_photo(
                chat_id=int(uid),
                photo=photo["file_id"],
                caption=text
            )
            sent += 1
            await asyncio.sleep(0.05)

        except Exception as e:
            failed += 1
            print(f"Xabar yuborilmadi {uid}: {e}")

    print(
        f"Bildirishnomalar: {sent} ta yuborildi, "
        f"{failed} ta xatolik."
    )


# ================ START ================

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    register_user(message.from_user.id)

    await message.answer(
        "👋 Salom! Men "
        "<b>Rasmlar Tayyorlash Yordamchisi</b>man.\n\n"
        "😊 Qanday yordam bera olaman?\n"
        "📸 Rasmlar kerak bo'lsa, pastdagi bo'limni tanlang:",
        reply_markup=main_menu(
            message.from_user.id == ADMIN_ID
        )
    )


@dp.message(Command("id"))
async def get_id(message: Message):
    await message.answer(
        f"🆔 Telegram ID: "
        f"<code>{message.from_user.id}</code>"
    )


# ================ BEKOR QILISH ================

@dp.message(F.text == "⬅️ Bekor qilish")
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "❌ Amal bekor qilindi.",
        reply_markup=main_menu(
            message.from_user.id == ADMIN_ID
        )
    )


# ================ BILDIRISHNOMA MENYUSI ================

@dp.message(F.text == "🔔 Bildirishnomalar")
async def notifications(message: Message, state: FSMContext):
    await state.clear()
    register_user(message.from_user.id)

    enabled = notifications_enabled(message.from_user.id)

    status = (
        "Yoqilgan ✅"
        if enabled else
        "O'chirilgan 🔕"
    )

    await message.answer(
        f"🔔 <b>Bildirishnomalar</b>\n\n"
        f"Holati: {status}\n\n"
        "Yangi rasmlar joylanganda xabar olish uchun "
        "bildirishnomalarni yoqing.",
        reply_markup=notification_menu(message.from_user.id)
    )


@dp.callback_query(F.data == "toggle_notifications")
async def toggle_notifications(callback: CallbackQuery):
    user_id = callback.from_user.id

    register_user(user_id)

    users[str(user_id)]["notifications"] = (
        not notifications_enabled(user_id)
    )

    save_json(USERS_FILE, users)

    enabled = notifications_enabled(user_id)

    await callback.answer(
        "Yoqildi ✅" if enabled else "O'chirildi 🔕"
    )

    await callback.message.edit_text(
        "🔔 <b>Bildirishnomalar</b>\n\n"
        f"Holati: {'Yoqilgan ✅' if enabled else 'O‘chirilgan 🔕'}",
        reply_markup=notification_menu(user_id)
    )


@dp.callback_query(F.data == "main_menu")
async def return_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()

    await callback.message.answer(
        "🏠 Asosiy menyu:",
        reply_markup=main_menu(
            callback.from_user.id == ADMIN_ID
        )
    )


# ================ RASM BO'LIMLARI ================

@dp.message(StateFilter(None), F.text.in_({
    "♂️ O'g'il bola",
    "♀️ Qiz bola"
}))
async def category(message: Message, state: FSMContext):
    category_name = message.text

    results = [
        p for p in photos
        if p.get("category") == category_name
    ]

    await show_photos(message, results)


# ================ QIDIRUV ================

@dp.message(F.text == "🔍 Rasm qidirish")
async def search_start(message: Message, state: FSMContext):
    await state.set_state(BotStates.waiting_search)

    await message.answer(
        "🔍 Rasm nomi yoki kalit so'zini yozing:",
        reply_markup=back_keyboard()
    )


@dp.message(BotStates.waiting_search, F.text)
async def search_photos(message: Message, state: FSMContext):
    query = message.text.lower().strip()

    results = [
        p for p in photos
        if query in p.get("keywords", "").lower()
        or query in p.get("category", "").lower()
    ]

    await state.clear()

    await message.answer(
        "🔍 Qidiruv yakunlandi.",
        reply_markup=main_menu(
            message.from_user.id == ADMIN_ID
        )
    )

    await show_photos(message, results)


# ================ YORDAM / SOS ================

@dp.message(F.text == "🆘 Yordam so'rash")
async def help_menu(message: Message, state: FSMContext):
    await state.clear()

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✨ Foydalanish qo'llanmasi",
                callback_data="guide"
            )
        ],
        [
            InlineKeyboardButton(
                text="💡 Taklif yuborish",
                callback_data="suggest"
            )
        ],
        [
            InlineKeyboardButton(
                text="📩 Adminga yozish",
                url="https://t.me/Mr_kir7"
            )
        ]
    ])

    await message.answer(
        "🆘 <b>Yordam bo'limi</b>\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=keyboard
    )


@dp.callback_query(F.data == "guide")
async def guide(callback: CallbackQuery):
    await callback.answer()

    await callback.message.answer(
        "✨ <b>Foydalanish qo'llanmasi</b>\n\n"
        "1. Kerakli rasm bo'limini tanlang.\n"
        "2. Qidiruv orqali kalit so'z yozing.\n"
        "3. Rasmlarni oldingi va keyingi tugmalari bilan ko'ring.\n"
        "4. Yangi rasmlar haqida xabar olish uchun "
        "bildirishnomalarni yoqing.\n\n"
        "Muammo bo'lsa, adminga murojaat qiling."
    )


@dp.callback_query(F.data == "suggest")
async def suggestion_start(
    callback: CallbackQuery,
    state: FSMContext
):
    await state.set_state(BotStates.waiting_suggestion)
    await callback.answer()

    await callback.message.answer(
        "💡 Taklifingizni yozib yuboring:",
        reply_markup=back_keyboard()
    )


@dp.message(BotStates.waiting_suggestion, F.text)
async def suggestion_send(
    message: Message,
    state: FSMContext
):
    try:
        await bot.send_message(
            ADMIN_ID,
            "💡 <b>Yangi taklif!</b>\n\n"
            f"👤 Foydalanuvchi: "
            f"<code>{message.from_user.id}</code>\n"
            f"📝 Taklif: {html.escape(message.text)}"
        )

        await state.clear()

        await message.answer(
            "✅ Taklifingiz adminga yuborildi!",
            reply_markup=main_menu(
                message.from_user.id == ADMIN_ID
            )
        )

    except Exception as e:
        print("Taklif xatosi:", e)

        await message.answer(
            "❌ Taklifni yuborishda xatolik yuz berdi."
        )


# ================ SHIKOYAT ================

@dp.message(F.text == "📢 Shikoyat qilish")
async def complaint(message: Message, state: FSMContext):
    await state.clear()

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📩 Adminga yozish",
                url="https://t.me/Mr_kir7"
            )
        ]
    ])

    await message.answer(
        "📢 <b>Shikoyat qilish</b>\n\n"
        "Bot bilan bog'liq muammo yoki shikoyatingiz bo'lsa, "
        "quyidagi tugma orqali adminga yozing.",
        reply_markup=keyboard
    )


# ================ ADMIN RASM JOYLASH ================

@dp.message(F.text == "📤 Rasm joylash")
async def upload_start(
    message: Message,
    state: FSMContext
):
    if message.from_user.id != ADMIN_ID:
        await message.answer(
            "⛔ Bu funksiya faqat admin uchun."
        )
        return

    await state.clear()
    await state.set_state(BotStates.waiting_category)

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="♂️ O'g'il bola")],
            [KeyboardButton(text="♀️ Qiz bola")],
            [KeyboardButton(text="⬅️ Bekor qilish")]
        ],
        resize_keyboard=True
    )

    await message.answer(
        "📂 Rasm qaysi bo'limga joylanadi?",
        reply_markup=keyboard
    )


@dp.message(BotStates.waiting_category)
async def upload_category(
    message: Message,
    state: FSMContext
):
    if message.from_user.id != ADMIN_ID:
        return

    if message.text not in {
        "♂️ O'g'il bola",
        "♀️ Qiz bola"
    }:
        await message.answer(
            "⚠️ Iltimos, bo'limni tugma orqali tanlang."
        )
        return

    await state.update_data(category=message.text)
    await state.set_state(BotStates.waiting_photo)

    await message.answer(
        "📸 Endi rasmni yuboring.",
        reply_markup=back_keyboard()
    )


# ================ RASM QABUL QILISH ================

@dp.message(BotStates.waiting_photo)
async def upload_photo(
    message: Message,
    state: FSMContext
):
    if message.from_user.id != ADMIN_ID:
        return

    try:
        if message.photo:
            file_id = message.photo[-1].file_id

        elif (
            message.document
            and message.document.mime_type
            and message.document.mime_type.startswith("image/")
        ):
            file_id = message.document.file_id

        else:
            await message.answer(
                "⚠️ Rasm aniqlanmadi!\n\n"
                "Iltimos, galereyadan rasm yuboring."
            )
            return

        await state.update_data(file_id=file_id)
        await state.set_state(BotStates.waiting_keywords)

        await message.answer(
            "✅ Rasm qabul qilindi!\n\n"
            "🔎 Endi kalit so'zlarni vergul bilan ajratib yozing.\n\n"
            "Masalan: mushuk, ko'k fon, avatar",
            reply_markup=back_keyboard()
        )

    except Exception as e:
        print("RASM QABUL QILISH XATOSI:", repr(e))

        await message.answer(
            "❌ Rasmni qabul qilishda xatolik yuz berdi."
        )


# ================ KALIT SO'ZLAR ================

@dp.message(BotStates.waiting_keywords)
async def upload_keywords(
    message: Message,
    state: FSMContext
):
    if message.from_user.id != ADMIN_ID:
        return

    if not message.text or not message.text.strip():
        await message.answer(
            "⚠️ Kalit so'zlarni matn ko'rinishida yuboring."
        )
        return

    data = await state.get_data()

    if not data.get("file_id") or not data.get("category"):
        await state.clear()

        await message.answer(
            "❌ Rasm ma'lumotlari topilmadi. Qaytadan boshlang.",
            reply_markup=main_menu(True)
        )
        return

    photo = {
        "file_id": data["file_id"],
        "category": data["category"],
        "keywords": message.text.strip()
    }

    photos.append(photo)

    try:
        save_json(PHOTOS_FILE, photos)

    except OSError as e:
        photos.pop()
        await state.clear()

        print("Rasmni saqlash xatosi:", e)

        await message.answer(
            "❌ Rasmni saqlashda xatolik yuz berdi.\n"
            "Pydroid 3 fayl ruxsatlarini tekshiring.",
            reply_markup=main_menu(True)
        )
        return

    await state.clear()

    await message.answer(
        "✅ <b>Rasm muvaffaqiyatli saqlandi!</b>\n\n"
        f"📂 Bo'lim: {html.escape(photo['category'])}\n"
        f"🔎 Kalit so'zlar: {html.escape(photo['keywords'])}\n\n"
        "🔔 Bildirishnomalar yuborilmoqda...",
        reply_markup=main_menu(True)
    )

    await broadcast_new_photo(photo)


# ================ XATOLARNI USHLASH ================

@dp.errors()
async def handle_errors(event):
    print("BOT XATOSI:", event.exception)
    return True


# ================ ISHGA TUSHIRISH ================

async def main():
    print("Bot ishga tushdi...")

    try:
        await dp.start_polling(bot)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
