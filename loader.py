from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.client.bot import DefaultBotProperties
from utils.db.postgres import Database
from data.config import BOT_TOKEN

db = Database()

bot = Bot(token=BOT_TOKEN)