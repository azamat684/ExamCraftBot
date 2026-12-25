import html
import logging

from aiogram import Router, types
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from data.config import ADMINS
from loader import db, bot
from states.test import ChatStates
from .encoding_links import encode_id, decode_id

router = Router()
logger = logging.getLogger(__name__)

# Cached once so we don't call bot.get_me() on every /start
_BOT_USERNAME: str | None = None


async def get_bot_username() -> str:
    global _BOT_USERNAME
    if _BOT_USERNAME is None:
        me = await bot.get_me()
        _BOT_USERNAME = me.username
    return _BOT_USERNAME


async def notify_admins(telegram_id: int, full_name: str, is_new: bool) -> None:
    safe_name = html.escape(full_name)
    user_link = f'<a href="tg://user?id={telegram_id}">{safe_name}</a>'

    if is_new:
        count = await db.count_users()
        msg = (
            f"🆕 {user_link} bazaga qo'shildi.\n"
            f"📊 Bazada <b>{count}</b> ta foydalanuvchi bor."
        )
    else:
        msg = f"🔄 {user_link} bazaga oldin qo'shilgan."

    for admin in ADMINS:
        try:
            await bot.send_message(
                chat_id=admin,
                text=msg,
                parse_mode=ParseMode.HTML,
            )
        except Exception as error:
            logger.warning(f"Failed to notify admin {admin}: {error}")


@router.message(CommandStart())
async def do_start(message: types.Message, command: CommandObject, state: FSMContext):
    # Reset any old unfinished chat state
    await state.clear()

    telegram_id = message.from_user.id
    full_name = message.from_user.full_name
    username = message.from_user.username
    args = command.args

    # 1. Save user in DB & notify admins
    user = None
    try:
        user = await db.add_user(
            telegram_id=telegram_id,
            full_name=full_name,
            username=username,
        )
    except Exception as error:
        logger.error(f"DB error for {telegram_id}: {error}")

    await notify_admins(
        telegram_id=telegram_id,
        full_name=user["full_name"] if user else full_name,
        is_new=bool(user),
    )

    # 2. If user clicked someone's anonymous link
    if args:
        receiver_id = decode_id(args)

        if receiver_id and receiver_id != telegram_id:
            await state.update_data(sending_to=receiver_id)
            await state.set_state(ChatStates.writing_message)
            return await message.answer(
                "🤫 <b>Send an anonymous message!</b>\n"
                "Everything you write here will be delivered secretly. "
                "You can send text, photos, or voice messages.",
                parse_mode=ParseMode.HTML,
            )

        if receiver_id == telegram_id:
            return await message.answer(
                "⚠️ You can't send an anonymous message to yourself!",
                parse_mode=ParseMode.HTML,
            )

    # 3. Otherwise, show the user's own secret link
    masked_code = encode_id(telegram_id)
    bot_username = await get_bot_username()
    link = f"https://t.me/{bot_username}?start={masked_code}"

    share_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📤 Share Link",
                    url=f"https://t.me/share/url?url={link}&text=Send%20me%20an%20anonymous%20message!%20%F0%9F%A4%AB",
                )
            ]
        ]
    )

    await message.answer(
        "🔗 <b>Here is your personal anonymous link:</b>\n\n"
        f"<code>{link}</code>\n\n"
        "Tap the link to copy it, or share it in your bio/story to receive secret messages!",
        parse_mode=ParseMode.HTML,
        reply_markup=share_kb,
    )