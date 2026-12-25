import html
import logging

from aiogram import Router, F, Bot, types
from aiogram.enums import ParseMode
from aiogram.types import LabeledPrice, PreCheckoutQuery

from .encoding_links import decode_id

router = Router()
logger = logging.getLogger(__name__)

# Set your price in Telegram Stars (1 Star = 1 XTR)
REVEAL_PRICE_STARS = 1


# --- STEP 1: User taps "Who is this?" -> Send Stars Invoice ---
@router.callback_query(F.data.startswith("who_"))
async def send_reveal_invoice(call: types.CallbackQuery):
    encoded_sender = call.data.removeprefix("who_")
    sender_id = decode_id(encoded_sender)

    if not sender_id:
        return await call.answer(
            "❌ Could not identify this sender anymore.",
            show_alert=True,
        )

    await call.answer()

    await call.message.answer_invoice(
        title="Reveal Sender Identity",
        description="Unlock the name, username, and profile link of the person who sent this anonymous message.",
        payload=f"reveal:{encoded_sender}",  # Stored safely and returned after payment
        provider_token="",  # Must be empty string for Telegram Stars
        currency="XTR",     # XTR = Telegram Stars
        prices=[
            LabeledPrice(label="Reveal Sender", amount=REVEAL_PRICE_STARS)
        ],
    )


# --- STEP 2: Confirm the checkout BEFORE Telegram charges the user ---
@router.pre_checkout_query()
async def approve_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    if pre_checkout_query.invoice_payload.startswith("reveal:"):
        await pre_checkout_query.answer(ok=True)
    else:
        await pre_checkout_query.answer(
            ok=False,
            error_message="Invalid payment payload. Please try again.",
        )


# --- STEP 3: Payment succeeded -> Reveal the sender! ---
@router.message(F.successful_payment)
async def on_successful_payment(message: types.Message, bot: Bot):
    payment = message.successful_payment
    payload = payment.invoice_payload

    if not payload.startswith("reveal:"):
        return

    encoded_sender = payload.removeprefix("reveal:")
    sender_id = decode_id(encoded_sender)

    if not sender_id:
        return await message.answer(
            "⚠️ Payment received, but the sender could not be decoded. "
            "Please contact support."
        )

    try:
        # Fetch the sender's current Telegram profile
        chat = await bot.get_chat(sender_id)
        full_name = html.escape(chat.full_name or "Unknown User")
        username_text = f"@{chat.username}" if chat.username else "No username set"
        profile_link = f'<a href="tg://user?id={sender_id}">{full_name}</a>'

        await message.answer(
            "🔓 <b>Sender Revealed!</b>\n\n"
            f"👤 <b>Name:</b> {profile_link}\n"
            f"🔗 <b>Username:</b> {username_text}\n"
            f"🆔 <b>ID:</b> <code>{sender_id}</code>",
            parse_mode=ParseMode.HTML,
        )
    except Exception as error:
        logger.error(f"Failed to fetch sender {sender_id} after payment: {error}")
        await message.answer(
            "🔓 <b>Sender Revealed!</b>\n\n"
            f"👤 <b>Profile:</b> <a href=\"tg://user?id={sender_id}\">Open Profile</a>\n"
            f"🆔 <b>ID:</b> <code>{sender_id}</code>",
            parse_mode=ParseMode.HTML,
        )