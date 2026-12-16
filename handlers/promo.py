import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services import promo

logger = logging.getLogger(__name__)
router = Router(name="promo")


@router.message(Command("promo"))
async def cmd_promo(message: Message) -> None:
    """Слэш-команда из меню бота: показать акцию для подписчиков."""
    if message.from_user is None or message.chat.type != "private":
        return
    await show_promo(message)


def promo_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Подписаться на AI Stack", url=promo.CHANNEL_URL))
    builder.row(InlineKeyboardButton(text="Проверить подписку", callback_data="promo_check"))
    return builder.as_markup()


def course_kb(url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Открыть курс на Stepik", url=url))
    return builder.as_markup()


async def show_promo(message: Message) -> None:
    """Единая цена курса — 2 900 ₽, покупка сразу на Stepik.

    Промо-акция подписчикам (скидка) больше не действует: цена одна для всех.
    """
    await message.answer(
        "Курс «AI вместо штата» — 2 900 ₽.\n\n"
        "Оплата прямо на Stepik: жми кнопку ниже, промокод не нужен. "
        "Первые 7 дней — гарантия возврата.",
        reply_markup=course_kb(promo.COURSE_URL),
    )


@router.callback_query(F.data == "promo_open")
async def open_promo(call: CallbackQuery) -> None:
    if call.message is None or call.message.chat.type != "private":
        await call.answer("Открой бота в личных сообщениях.", show_alert=True)
        return
    await show_promo(call.message)
    await call.answer()


@router.callback_query(F.data == "promo_check")
async def check_promo(call: CallbackQuery) -> None:
    """Единая цена — подписка больше не проверяется, показываем покупку."""
    if call.message is None or call.message.chat.type != "private":
        await call.answer("Открой бота в личных сообщениях.", show_alert=True)
        return
    await show_promo(call.message)
    await call.answer()
