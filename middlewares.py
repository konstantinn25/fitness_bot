import logging
from aiogram import BaseMiddleware
from aiogram.types import Message


logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: Message, data: dict):
        if event.text and event.text.startswith("/"):
            command = event.text.split()[0]
            logger.info("Получена команда: %s", command)

        return await handler(event, data)