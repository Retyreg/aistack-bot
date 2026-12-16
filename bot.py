import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, ErrorEvent
from aiohttp import web
from sqlalchemy import select

from config import get_settings
from db.models import Event, Lead
from db.session import SessionLocal
from handlers import admin, audit, audit_admin, booking, common, diagnostic, offer, promo, start, webinar
from services.scheduler import start_scheduler
from services.web import create_app as create_web_app


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
    )


async def main() -> None:
    setup_logging()
    settings = get_settings()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # admin.router перед остальными — admin-команды не должны попасть в FSM-фильтры.
    # audit_admin сразу за ним: там админ набирает текст вердикта свободным
    # сообщением, и его не должен перехватить пользовательский FSM.
    dp.include_router(admin.router)
    dp.include_router(audit_admin.router)
    dp.include_router(start.router)
    dp.include_router(promo.router)
    dp.include_router(diagnostic.router)
    dp.include_router(audit.router)
    dp.include_router(webinar.router)
    dp.include_router(offer.router)
    dp.include_router(booking.router)
    # /menu живёт в common (там же /stop и fallback) — регистрируем последним
    dp.include_router(common.router)

    @dp.error()
    async def on_error(event: ErrorEvent) -> bool:
        """Глобальный хендлер ошибок. TelegramForbiddenError (юзер заблокировал
        бота во время отправки) → пометить лид unsubscribed; остальные —
        залогировать и пропустить, чтобы polling не падал.
        """
        exc = event.exception
        if isinstance(exc, TelegramForbiddenError):
            upd = event.update
            user = None
            if upd.message is not None:
                user = upd.message.from_user
            elif upd.callback_query is not None:
                user = upd.callback_query.from_user
            if user is not None:
                async with SessionLocal() as session:
                    res = await session.execute(
                        select(Lead).where(Lead.telegram_id == user.id)
                    )
                    lead = res.scalar_one_or_none()
                    if lead is not None and lead.is_subscribed:
                        lead.is_subscribed = False
                        session.add(
                            Event(
                                telegram_id=user.id,
                                event_type="unsubscribed",
                                meta={"reason": "blocked_during_handler"},
                            )
                        )
                        await session.commit()
            return True
        logging.getLogger(__name__).exception("Unhandled error", exc_info=exc)
        return True

    logging.getLogger(__name__).info("Bot starting")
    await bot.delete_webhook(drop_pending_updates=True)

    # Меню команд: синяя кнопка "Menu" слева от поля ввода.
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="🚀 Начать заново"),
            BotCommand(command="menu", description="📋 Меню бота"),
            BotCommand(command="promo", description="🎓 Промокод −50% для подписчиков канала"),
            BotCommand(command="stop", description="🔕 Отписаться от сообщений"),
        ]
    )

    scheduler = start_scheduler(bot)

    # HTTP-эндпоинт /api/lead — приём заявок с лендинга.
    web_app = create_web_app(bot)
    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", settings.webhook_port)
    await site.start()
    logging.getLogger(__name__).info(
        "Web endpoint listening on 0.0.0.0:%s", settings.webhook_port
    )

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
