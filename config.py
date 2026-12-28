import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
FOOD_API_KEY = os.getenv("FOOD_API_KEY")
DB_PATH = os.getenv(
    "DATABASE_PATH",
    str(Path(__file__).with_name("bot.db"))
)

if not TOKEN:
    raise ValueError("Не указан BOT_TOKEN")

if not FOOD_API_KEY:
    raise ValueError("Не указан FOOD_API_KEY")