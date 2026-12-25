import time
import logging

from aiogram import Router, types, Bot, F
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from states.test import ChatStates
from .encoding_links import encode_id, decode_id

router = Router()
logger = logging.getLogger(__name__)

# Simple in-memory cooldown tracker: {sender_id: last_sent_timestamp}
_LAST_SENT: dict[int, float] = {}
COOLDOWN_SECONDS = 10


@router.message(ChatStates.writing_message)
async def handle_anonymous_message(message: types.Message, state: FSMContext, bot: Bot):
    sender_id = message.from_user.id
    now = time.monotonic()

    # 1. Anti-spam cooldown check
    last_time = _LAST_SENT.get(sender_id, 0)
    remaining = int(COOLDOWN_SECONDS - (now - last_time))
    if remaining > 0:
        return await message.answer(
            f"⏳ Please wait <b>{remaining}s</b> before sending another message.",
            parse_mode=ParseMode.HTML,
        )

    data = await state.get_data()
    receiver_id = data.get("sending_to")

    if not receiver_id:
        await state.clear()
        return await message.answer(
            "⚠️ Session expired. Please open the anonymous link again."
        )

    # 2. Action buttons for the receiver
    encoded_sender = encode_id(sender_id)
    receiver_kb = InlineKeyboardBuilder()
    receiver_kb.button(text="✉️ Reply", callback_data=f"reply_{encoded_sender}")
    receiver_kb.button(text="👤 Who is this?", callback_data=f"who_{encoded_sender}")
    receiver_kb.adjust(2)

    try:
        await bot.send_message(
            chat_id=receiver_id,
            text="🤫 <b>You received a new anonymous message!</b>",
            parse_mode=ParseMode.HTML,
        )
        await message.send_copy(
            chat_id=receiver_id,
            reply_markup=receiver_kb.as_markup(),
        )

        # Update cooldown timestamp after successful send
        _LAST_SENT[sender_id] = now

        # 3. "Send again" button for the sender
        encoded_receiver = encode_id(receiver_id)
        again_kb = InlineKeyboardBuilder()
        again_kb.button(
            text="🔁 Send another message",
            callback_data=f"send_again_{encoded_receiver}",
        )

        await message.answer(
            "✅ <b>Your anonymous message has been sent!</b>",
            reply_markup=again_kb.as_markup(),
            parse_mode=ParseMode.HTML,
        )
        await state.clear()

    except TelegramForbiddenError:
        await state.clear()
        await message.answer(
            "❌ Could not deliver the message. The user has blocked the bot."
        )
    except TelegramBadRequest as error:
        logger.warning(f"Bad request sending to {receiver_id}: {error}")
        await message.answer(
            "❌ This message type couldn't be sent. Try text, a photo, or a voice message."
        )
    except Exception as error:
        logger.error(f"Unexpected error sending from {sender_id} to {receiver_id}: {error}")
        await message.answer(
            "❌ Something went wrong while delivering your message. Please try again."
        )


# --- HANDLE "SEND ANOTHER MESSAGE" BUTTON ---
import math
import time

from aiogram import F, types
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext

from states.test import ChatStates
from .encoding_links import decode_id

# Keep using the same dict and cooldown you already have
_LAST_SENT: dict[int, float] = {}
COOLDOWN_SECONDS = 10  # e.g., 60 for 1 minute, 120 for 2 minutes, etc.


def format_remaining_time(seconds_left: float) -> str:
    total_sec = math.ceil(seconds_left)
    minutes, seconds = divmod(total_sec, 60)

    if minutes > 0 and seconds > 0:
        return f"{minutes}m {seconds}s"
    if minutes > 0:
        return f"{minutes}m"
    return f"{seconds}s"


@router.callback_query(F.data.startswith("send_again_"))
async def handle_send_again(call: types.CallbackQuery, state: FSMContext):
    sender_id = call.from_user.id
    now = time.monotonic()

    # Check cooldown BEFORE letting them type
    last_time = _LAST_SENT.get(sender_id, 0)
    remaining = COOLDOWN_SECONDS - (now - last_time)

    if remaining > 0:
        wait_text = format_remaining_time(remaining)
        return await call.answer(
            f"⏳ You can write again in {wait_text}.",
            show_alert=True,
        )

    encoded_receiver = call.data.removeprefix("send_again_")
    receiver_id = decode_id(encoded_receiver)

    if not receiver_id:
        return await call.answer(
            "❌ This link is no longer valid.",
            show_alert=True,
        )

    await state.update_data(sending_to=receiver_id)
    await state.set_state(ChatStates.writing_message)
    await call.answer()
    await call.message.answer(
        "🤫 <b>Type your next anonymous message:</b>",
        parse_mode=ParseMode.HTML,
    )