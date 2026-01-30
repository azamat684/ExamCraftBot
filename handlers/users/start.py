from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.enums.parse_mode import ParseMode
from aiogram.client.session.middlewares.request_logging import logger
from loader import db, bot
from data.config import ADMINS
from utils.extra_datas import make_title
from aiogram.filters import CommandStart, CommandObject
from aiogram.utils.deep_linking import create_deep_link
from states.test import ChatStates

from .encoding_links import encode_id, decode_id

router = Router()


@router.message(CommandStart())
async def do_start(message: types.Message, command: CommandObject, state):
    telegram_id = message.from_user.id
    full_name = message.from_user.full_name
    username = message.from_user.username
    user = None
    args = command.args
    
    try:
        user = await db.add_user(telegram_id=telegram_id, full_name=full_name, username=username)
    except Exception as error:
        logger.info(error)
    if user:
        count = await db.count_users()
        msg = (f"[{make_title(user['full_name'])}](tg://user?id={user['telegram_id']}) bazaga qo'shildi\.\nBazada {count} ta foydalanuvchi bor\.")
    else:
        msg = f"[{make_title(full_name)}](tg://user?id={telegram_id}) bazaga oldin qo'shilgan"
       
    for admin in ADMINS:
        try:
            await bot.send_message(
                chat_id=admin,
                text=msg,
                parse_mode=ParseMode.MARKDOWN_V2
            )
        except Exception as error:
            logger.info(f"Data did not send to admin: {admin}. Error: {error}")

    
    
    if args:
        # Decode the masked ID back to the real Telegram ID
        receiver_id = decode_id(args)
        if receiver_id and receiver_id != message.from_user.id:
            await state.update_data(sending_to=receiver_id)
            await state.set_state(ChatStates.writing_message)
            return await message.answer("🤫 Type your anonymous message:")
        elif receiver_id == message.from_user.id:
            return await message.answer("You can't message yourself!")

    # Generate a masked link
    masked_code = encode_id(message.from_user.id)
    bot_info = await message.bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={masked_code}"
    
    await message.answer(f"Your secret link:\n`{link}`", parse_mode="Markdown")

