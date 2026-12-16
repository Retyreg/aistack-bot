import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import get_settings
from services import promo

logger = logging.getLogger(__name__)
router = Router(name="promo")

# Единая цена курса и подписочная скидка: промокод даёт −50% (1 450 ₽).
COURSE_PRICE = "2 900 ₽"
PROMO_PRICE = "1 450 ₽"


@router.message(Command("promo"))
async def cmd_promo(message: Message) -> None:
    """Слэш-команда из меню бота: показать курс и промокод для подписчиков."""
    if message.from_user is None or message.chat.type != "private":
        return
    await show_promo(message)


def promo_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Подписаться на @aistackca", url=promo.CHANNEL_URL))
    builder.row(InlineKeyboardButton(text="Я подписался — проверить", callback_data="promo_check"))
    return builder.as_markup()


def course_kb(url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Открыть курс на Stepik", url=url))
    return builder.as_markup()


async def show_promo(message: Message) -> None:
    """Курс — 2 900 ₽; подписчикам канала AI Stack — промокод на −50% (1 450 ₽)."""
    await message.answer(
        f"🎄 Новый год — время запустить свой продукт!\n\n"
        f"Курс «AI вместо штата» — {COURSE_PRICE}.\n\n"
        f"❄️ Подписчикам Telegram-канала AI Stack (@aistackca) — новогодний "
        f"промокод на −50%: цена с промокодом {PROMO_PRICE}.\n\n"
        "1. Подпишись на канал @aistackca\n"
        "2. Вернись сюда и нажми «Я подписался — проверить»\n"
        "3. Получишь промокод и введёшь его на Stepik при оплате\n\n"
        "Первые 7 дней — гарантия возврата.",
        reply_markup=promo_kb(),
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
    """Проверяем подписку на канал; подписчику — промокод на −50%."""
    if call.message is None or call.message.chat.type != "private":
        await call.answer("Открой бота в личных сообщениях.", show_alert=True)
        return

    settings = get_settings()
    if not settings.subscriber_promo_code or not settings.subscriber_promo_url:
        logger.error("Subscriber promo code or URL is not configured")
        await call.message.answer(
            "Не удалось выдать промокод. Попробуй позже или напиши @vatyutov.",
            reply_markup=course_kb(promo.COURSE_URL),
        )
        await call.answer()
        return

    try:
        member = await call.bot.get_chat_member(chat_id=promo.CHANNEL, user_id=call.from_user.id)
    except TelegramAPIError:
        logger.exception("Could not check promo channel membership")
        await call.message.answer(
            "Не удалось проверить подписку. Попробуй позже или напиши @vatyutov.",
            reply_markup=promo_kb(),
        )
        await call.answer()
        return

    if member.status in ("creator", "administrator", "member") or (
        member.status == "restricted" and member.is_member
    ):
        await call.message.answer(
            f"Подписка подтверждена ✅ Твой промокод на −50% (цена {PROMO_PRICE} вместо {COURSE_PRICE}):\n\n"
            f"<b>{settings.subscriber_promo_code}</b>\n\n"
            "Введи его на Stepik при оплате и проверь итоговую цену до подтверждения:",
            reply_markup=course_kb(settings.subscriber_promo_url),
        )
    else:
        await call.message.answer(
            "Пока не вижу подписку на @aistackca. Подпишись и нажми «Я подписался — проверить» ещё раз.",
            reply_markup=promo_kb(),
        )
    await call.answer()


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
