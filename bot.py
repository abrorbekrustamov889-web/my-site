from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Dict

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

from database import PlanDatabase, compare_with_previous
from simulation_engine import (
    CATEGORY_LABELS,
    ProjectPlan,
    apply_what_if,
    format_report,
    run_simulation,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SimulationStates(StatesGroup):
    waiting_category = State()
    waiting_title = State()
    waiting_budget = State()
    waiting_duration = State()
    waiting_complexity = State()
    waiting_experience = State()
    waiting_buffer = State()
    waiting_demand = State()


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Yangi simulyatsiya")],
            [KeyboardButton(text="Tarix"), KeyboardButton(text="Oldingi bilan solishtir")],
        ],
        resize_keyboard=True,
    )


def category_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=CATEGORY_LABELS["tech"], callback_data="cat:tech")],
            [InlineKeyboardButton(text=CATEGORY_LABELS["business"], callback_data="cat:business")],
            [InlineKeyboardButton(text=CATEGORY_LABELS["media"], callback_data="cat:media")],
            [InlineKeyboardButton(text=CATEGORY_LABELS["personal"], callback_data="cat:personal")],
        ]
    )


def complexity_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1", callback_data="comp:1"),
                InlineKeyboardButton(text="2", callback_data="comp:2"),
                InlineKeyboardButton(text="3", callback_data="comp:3"),
                InlineKeyboardButton(text="4", callback_data="comp:4"),
                InlineKeyboardButton(text="5", callback_data="comp:5"),
            ]
        ]
    )


def experience_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="1 — Boshlang'ich", callback_data="exp:1")],
            [InlineKeyboardButton(text="2 — O'rta", callback_data="exp:2")],
            [InlineKeyboardButton(text="3 — Tajribali", callback_data="exp:3")],
        ]
    )


def demand_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Ha, talab bor", callback_data="dem:yes"),
                InlineKeyboardButton(text="Yo'q / aniq emas", callback_data="dem:no"),
            ]
        ]
    )


def what_if_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Byudjet +20%", callback_data="if:budget_plus_20"),
                InlineKeyboardButton(text="Muddat +14 kun", callback_data="if:days_plus_14"),
            ],
            [
                InlineKeyboardButton(text="Zaxira +15%", callback_data="if:buffer_plus_15"),
                InlineKeyboardButton(text="Talab bor (+)", callback_data="if:demand_yes"),
            ],
            [
                InlineKeyboardButton(text="Murakkablik -1", callback_data="if:simpler_scope"),
                InlineKeyboardButton(text="Saqlash (Tarixga)", callback_data="if:save"),
            ],
        ]
    )


def _parse_positive_float(text: str) -> float | None:
    cleaned = text.replace(" ", "").replace(",", ".").strip()
    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _parse_positive_int(text: str, min_val: int = 1, max_val: int = 3650) -> int | None:
    cleaned = text.replace(" ", "").strip()
    if not cleaned.isdigit():
        return None
    val = int(cleaned)
    return val if min_val <= val <= max_val else None


async def start_new_simulation(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SimulationStates.waiting_category)
    await message.answer(
        "<b>RiskGuard — Loyiha va Reja Simulyatori</b>\n"
        "Rejangizdagi xavf, kechikish va byudjet bosimini oldindan hisoblaymiz.\n\n"
        "1/7. Loyiha yo'nalishini tanlang:",
        reply_markup=category_inline_keyboard(),
    )


async def main() -> None:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN topilmadi. .env faylini tekshiring.")

    db_path = os.getenv("DB_PATH", "riskguard.db").strip() or "riskguard.db"
    db = PlanDatabase(db_path=db_path)

    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())

    active_plans: Dict[int, ProjectPlan] = {}

    @dp.message(CommandStart())
    async def cmd_start(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(
            "Assalomu alaykum! Men <b>RiskGuard</b> simulyator botiman.\n"
            "Rejangizdagi zaif nuqtalar, ssenariylar va <b>\"Agar-chi?\"</b> o'zgarishlarini hisoblayman.\n\n"
            "Boshlash uchun pastdagi <b>Yangi simulyatsiya</b> tugmasini bosing.",
            reply_markup=main_menu_keyboard(),
        )

    @dp.message(F.text == "Yangi simulyatsiya")
    async def on_new_sim(message: Message, state: FSMContext) -> None:
        await start_new_simulation(message, state)

    @dp.message(F.text == "Tarix")
    async def on_history(message: Message) -> None:
        user_id = message.from_user.id if message.from_user else 0
        rows = db.get_recent_simulations(user_id=user_id, limit=5)
        if not rows:
            await message.answer("Hali saqlangan simulyatsiyalar yo'q.", reply_markup=main_menu_keyboard())
            return

        lines = ["<b>Oxirgi saqlangan simulyatsiyalar:</b>"]
        for idx, r in enumerate(rows, start=1):
            lines.append(
                f"{idx}. <b>{r['title']}</b> — Xavf: <b>{r['risk_score']}/100</b> "
                f"({r['duration_days']} kun, zaxira {r['buffer_pct']}%)"
            )
        await message.answer("\n".join(lines), reply_markup=main_menu_keyboard())

    @dp.message(F.text == "Oldingi bilan solishtir")
    async def on_compare(message: Message) -> None:
        user_id = message.from_user.id if message.from_user else 0
        current_plan = active_plans.get(user_id)
        prev_pair = db.get_previous_simulation(user_id=user_id)

        if current_plan is None or prev_pair is None:
            await message.answer(
                "Solishtirish uchun kamida bitta saqlangan avvalgi reja va bitta joriy reja kerak. "
                "Avval <b>Saqlash (Tarixga)</b> tugmasidan foydalaning.",
                reply_markup=main_menu_keyboard(),
            )
            return

        prev_plan, _ = prev_pair
        text = compare_with_previous(current_plan=current_plan, prev_plan=prev_plan)
        await message.answer(text, reply_markup=main_menu_keyboard())

    @dp.callback_query(SimulationStates.waiting_category, F.data.startswith("cat:"))
    async def on_category(callback: CallbackQuery, state: FSMContext) -> None:
        cat_code = callback.data.split(":", 1)[1]
        if cat_code not in CATEGORY_LABELS:
            await callback.answer("Noto'g'ri tanlov", show_alert=True)
            return

        await state.update_data(category=cat_code)
        await state.set_state(SimulationStates.waiting_title)
        await callback.message.edit_text(
            f"Yo'nalish: <b>{CATEGORY_LABELS[cat_code]}</b>\n\n"
            "2/7. Loyiha yoki reja nomini qisqa yozing (masalan: <i>Onlayn buyurtma boti</i>):"
        )
        await callback.answer()

    @dp.message(SimulationStates.waiting_title)
    async def on_title(message: Message, state: FSMContext) -> None:
        title = (message.text or "").strip()
        if len(title) < 2:
            await message.answer("Nom kamida 2 ta belgidan iborat bo'lsin. Qayta yozing:")
            return

        await state.update_data(title=title[:80])
        await state.set_state(SimulationStates.waiting_budget)
        await message.answer("3/7. Rejalashtirilgan <b>byudjet</b>ni kiriting (faqat musbat son, masalan: <code>5000000</code>):")

    @dp.message(SimulationStates.waiting_budget)
    async def on_budget(message: Message, state: FSMContext) -> None:
        budget = _parse_positive_float(message.text or "")
        if budget is None:
            await message.answer("Iltimos, noldan katta to'g'ri son kiriting (masalan: <code>3000000</code>):")
            return

        await state.update_data(budget=budget)
        await state.set_state(SimulationStates.waiting_duration)
        await message.answer("4/7. Rejalashtirilgan <b>muddat</b>ni kunda kiriting (masalan: <code>21</code>):")

    @dp.message(SimulationStates.waiting_duration)
    async def on_duration(message: Message, state: FSMContext) -> None:
        days = _parse_positive_int(message.text or "", min_val=1, max_val=1825)
        if days is None:
            await message.answer("Iltimos, 1 dan 1825 gacha bo'lgan butun kun sonini kiriting:")
            return

        await state.update_data(duration_days=days)
        await state.set_state(SimulationStates.waiting_complexity)
        await message.answer(
            "5/7. Loyiha <b>murakkablik darajasi</b>ni tanlang (1 — engil, 5 — juda murakkab):",
            reply_markup=complexity_inline_keyboard(),
        )

    @dp.callback_query(SimulationStates.waiting_complexity, F.data.startswith("comp:"))
    async def on_complexity(callback: CallbackQuery, state: FSMContext) -> None:
        comp = int(callback.data.split(":", 1)[1])
        await state.update_data(complexity=comp)
        await state.set_state(SimulationStates.waiting_experience)
        await callback.message.edit_text(
            f"Murakkablik: <b>{comp}/5</b>\n\n6/7. Ushbu yo'nalishdagi <b>tajriba darajangiz</b>ni tanlang:",
            reply_markup=experience_inline_keyboard(),
        )
        await callback.answer()

    @dp.callback_query(SimulationStates.waiting_experience, F.data.startswith("exp:"))
    async def on_experience(callback: CallbackQuery, state: FSMContext) -> None:
        exp = int(callback.data.split(":", 1)[1])
        await state.update_data(experience=exp)
        await state.set_state(SimulationStates.waiting_buffer)
        await callback.message.edit_text(
            "7/7. Kutilmagan xarajatlar uchun <b>byudjet zaxirasi</b> necha foiz (0 dan 100 gacha)?\n"
            "Masalan: <code>20</code>"
        )
        await callback.answer()

    @dp.message(SimulationStates.waiting_buffer)
    async def on_buffer(message: Message, state: FSMContext) -> None:
        buf = _parse_positive_int(message.text or "", min_val=0, max_val=100)
        if buf is None:
            await message.answer("Iltimos, 0 dan 100 gacha butun foiz sonini kiriting (masalan: <code>15</code>):")
            return

        await state.update_data(buffer_pct=buf)
        await state.set_state(SimulationStates.waiting_demand)
        await message.answer(
            "Oxirgi savol: Ushbu loyiha/yechimga <b>oldindan tekshirilgan talab</b> yoki aniq foydalanuvchi bormi?",
            reply_markup=demand_inline_keyboard(),
        )

    @dp.callback_query(SimulationStates.waiting_demand, F.data.startswith("dem:"))
    async def on_demand(callback: CallbackQuery, state: FSMContext) -> None:
        has_demand = callback.data.split(":", 1)[1] == "yes"
        data: Dict[str, Any] = await state.get_data()
        await state.clear()

        plan = ProjectPlan(
            category=data["category"],
            title=data["title"],
            budget=float(data["budget"]),
            duration_days=int(data["duration_days"]),
            complexity=int(data["complexity"]),
            experience=int(data["experience"]),
            buffer_pct=int(data["buffer_pct"]),
            has_demand=has_demand,
        )

        user_id = callback.from_user.id if callback.from_user else 0
        active_plans[user_id] = plan

        report = run_simulation(plan)
        formatted = format_report(plan, report)

        await callback.message.edit_text(formatted, reply_markup=what_if_keyboard())
        await callback.answer("Simulyatsiya tayyor")

    @dp.callback_query(F.data.startswith("if:"))
    async def on_what_if(callback: CallbackQuery) -> None:
        user_id = callback.from_user.id if callback.from_user else 0
        current_plan = active_plans.get(user_id)
        if current_plan is None:
            await callback.answer("Avval yangi simulyatsiya boshlang.", show_alert=True)
            return

        action = callback.data.split(":", 1)[1]
        if action == "save":
            current_report = run_simulation(current_plan)
            rec_id = db.save_simulation(
                user_id=user_id,
                plan=current_plan,
                risk_score=current_report.risk_score,
            )
            await callback.answer(f"Tarixga saqlandi (#{rec_id})", show_alert=True)
            return

        updated_plan = apply_what_if(current_plan, action)
        active_plans[user_id] = updated_plan
        updated_report = run_simulation(updated_plan)
        formatted = format_report(updated_plan, updated_report)

        await callback.message.edit_text(formatted, reply_markup=what_if_keyboard())
        await callback.answer("Parametr yangilandi")

    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")