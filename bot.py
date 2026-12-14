import asyncio
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

# Sizning tokeningiz va admin ID raqamingiz
TOKEN = "8544967216:AAF8KyAEMDebF4Aj4eFOq7VvFUDdvaK9aGQ"
ADMIN_ID = 8342900782

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()


class OrderState(StatesGroup):
    waiting_for_phone = State()
    waiting_for_address = State()


user_carts = {}

main_menu = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🤵 Erkaklar kiyimlari", callback_data="cat_men"
            ),
            InlineKeyboardButton(
                text="👗 Ayollar kiyimlari", callback_data="cat_women"
            ),
        ],
        [
            InlineKeyboardButton(text="🛒 Savatcha", callback_data="view_cart"),
            InlineKeyboardButton(
                text="📞 Biz bilan bog'lanish", callback_data="contact"
            ),
        ],
    ]
)


@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "✨ **Luxury Store**ga xush kelibsiz!\n\nEng sara erkaklar va ayollar kiyimlarini tanlang:",
        reply_markup=main_menu,
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "cat_men")
async def show_men_clothes(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Kostyum-shim (450,000 so'm)", callback_data="buy_men_1"
                )
            ],
            [
                InlineKeyboardButton(
                    text="Klassik Ko'ylak (180,000 so'm)", callback_data="buy_men_2"
                )
            ],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_main")],
        ]
    )
    await callback.message.edit_text(
        "🤵 **Erkaklar uchun kiyimlar:**",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "cat_women")
async def show_women_clothes(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Kecha libosi (600,000 so'm)", callback_data="buy_women_1"
                )
            ],
            [
                InlineKeyboardButton(
                    text="Bluzka va Yubka (320,000 so'm)",
                    callback_data="buy_women_2",
                )
            ],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_main")],
        ]
    )
    await callback.message.edit_text(
        "👗 **Ayollar uchun kiyimlar:**",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("buy_"))
async def add_to_cart(callback: CallbackQuery):
    user_id = callback.from_user.id
    item_id = callback.data

    items_dict = {
        "buy_men_1": ("Kostyum-shim", 450000),
        "buy_men_2": ("Klassik Ko'ylak", 180000),
        "buy_women_1": ("Kecha libosi", 600000),
        "buy_women_2": ("Bluzka va Yubka", 320000),
    }

    item_name, item_price = items_dict.get(item_id, ("Noma'lum", 0))

    if user_id not in user_carts:
        user_carts[user_id] = []

    user_carts[user_id].append({"name": item_name, "price": item_price})

    await callback.answer(
        f"✅ {item_name} savatchaga qo'shildi!", show_alert=True
    )


@router.callback_query(F.data == "view_cart")
async def view_cart(callback: CallbackQuery):
    user_id = callback.from_user.id
    cart = user_carts.get(user_id, [])

    if not cart:
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_main")]
            ]
        )
        await callback.message.edit_text(
            "🛒 Savatchangiz bo'sh.", reply_markup=keyboard
        )
        return

    text = "🛒 **Sizning savatchangiz:**\n\n"
    total = 0
    for idx, item in enumerate(cart, 1):
        text += f"{idx}. {item['name']} - {item['price']} so'm\n"
        total += item["price"]

    text += f"\nJami: **{total} so'm**"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Buyurtma berish", callback_data="checkout")],
            [
                InlineKeyboardButton(
                    text="🗑 Savatchani tozalash", callback_data="clear_cart"
                )
            ],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_main")],
        ]
    )
    await callback.message.edit_text(
        text, reply_markup=keyboard, parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "clear_cart")
async def clear_cart(callback: CallbackQuery):
    user_id = callback.from_user.id
    user_carts[user_id] = []
    await callback.answer("Savatcha tozalandi!")
    await view_cart(callback)


@router.callback_query(F.data == "back_main")
async def back_main(callback: CallbackQuery):
    await callback.message.edit_text(
        "✨ **Luxury Store**ga xush kelibsiz!\n\nEng sara erkaklar va ayollar kiyimlarini tanlang:",
        reply_markup=main_menu,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "checkout")
async def checkout(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "📞 Bog'lanish uchun telefon raqamingizni yuboring (masalan: +998901234567):"
    )
    await state.set_state(OrderState.waiting_for_phone)
    await callback.answer()


@router.message(OrderState.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await message.answer(
        "📍 Yetkazib berish manzilini yuboring (shahar, ko'cha, uy):"
    )
    await state.set_state(OrderState.waiting_for_address)


@router.message(OrderState.waiting_for_address)
async def process_address(message: Message, state: FSMContext):
    user_data = await state.get_data()
    phone = user_data.get("phone")
    address = message.text
    user_id = message.from_user.id
    cart = user_carts.get(user_id, [])

    total = sum(item["price"] for item in cart)
    items_list = "\n".join([f"- {i['name']} ({i['price']} so'm)" for i in cart])

    admin_text = (
        f"🚨 **Yangi buyurtma!**\n\n"
        f"👤 Mijoz: @{message.from_user.username} (ID: {user_id})\n"
        f"📞 Tel: {phone}\n"
        f"📍 Manzil: {address}\n\n"
        f"🛍 Mahsulotlar:\n{items_list}\n\n"
        f"💰 Jami: {total} so'm"
    )

    await bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")

    await message.answer(
        "✅ Buyurtmangiz qabul qilindi! Tez orada operatorlarimiz siz bilan bog'lanishadi.",
        reply_markup=main_menu,
    )
    user_carts[user_id] = []
    await state.clear()


@router.callback_query(F.data == "contact")
async def contact_us(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_main")]
        ]
    )
    await callback.message.edit_text(
        "📞 Murojaat uchun: +998 (90) 123-45-67\nTelegram admin: @admin_username",
        reply_markup=keyboard,
    )
    await callback.answer()


async def main():
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())