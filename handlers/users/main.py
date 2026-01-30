from aiogram import Router, types, Bot, F
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder
from .encoding_links import encode_id
from states.test import ChatStates

router = Router()

# Instead of filtering for text, we handle any message that matches the state
@router.message(ChatStates.writing_message)
async def handle_anonymous_media(message: types.Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    receiver_id = data.get("sending_to")
    sender_id = message.from_user.id
    
    # 1. Create the reply buttons
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="✉️ Reply", 
        callback_data=f"reply_{encode_id(sender_id)}")
    )
    builder.row(types.InlineKeyboardButton(
        text="👤 Who is this?", 
        callback_data=f"who_{encode_id(sender_id)}")
    )

    try:
        # 2. Inform the receiver that an anonymous message is coming
        await bot.send_message(
            chat_id=receiver_id,
            text="✉️ **New Anonymous Media received:**",
            parse_mode="Markdown"
        )

        # 3. Use send_copy to send the EXACT same message (Photo, GIF, Video, etc.)
        # This keeps captions, file types, and formatting intact.
        await message.send_copy(
            chat_id=receiver_id,
            reply_markup=builder.as_markup()
        )

        await message.answer("✅ Your text has been sent anonymously!")
        await state.clear()
        
    except Exception as e:
        await message.answer("❌ Error: Could not deliver the message. The user might have blocked the bot.")
        print(f"Error: {e}")