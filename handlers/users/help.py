from aiogram import Router, types
from aiogram.filters.command import Command

router = Router()


@router.message(Command('admin'))
async def bot_help(message: types.Message):
#     text = ("Buyruqlar: ",
#             "/start - Botni ishga tushirish",
#             "/help - Yordam")
#     msg = f"Shikoyat/Murojatlaringizni [Azamat](tg://user?id=2003490906)ga yuboring!"
    await message.answer(text=f"{msg}", parse_mode="Markdown")  